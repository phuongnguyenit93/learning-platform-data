# Delete record

## Learning Objectives

After this lesson, learners can:

- Explain what **Delete record** is in the data lifecycle, and how it differs from **UI hiding, soft delete, hard delete, anonymization, pseudonymization, crypto-erasure, retention expiry**, and **deleting copies** in related systems.
- Identify **the exact target and deletion scope** by subject, tenant, object ID, field, purpose, version, derived data, and relationships; avoiding accidentally deleting someone else's record or deleting only one row while the data still exists elsewhere.
- Distinguish **user-initiated deletion requests**, **scheduled retention deletions**, **overcollection remediation deletions**, **erroneous entry deletions**, **post-correction deletions**, and **incident-driven deletions**, with different authorization and processing conditions.
- Design the **eligibility decision** step based on purpose, retention trigger, valid obligations/holds, business state, policy version, and owner approval; not assuming "delete immediately" is always permitted or executable across all copies.
- Design a **state machine and deletion job** with authorization, idempotency, audit, retry, tombstone, transactional outbox, CDC, and downstream verification; understanding that **eventual consistency** does not mean complete erasure at the moment the API returns success.
- Apply **Spring Boot, SQL, YAML, JSON, and Mermaid** examples to delete within tenant/object scope, prevent mass deletion, and handle foreign keys, transactions, indexes/caches, and propagation workflows.
- Analyze **logs, tracing, search, analytics, queues/DLQs, object storage, exports, vendors, tests, archives, and backups/DR**, including the risk of **resurrecting deleted data during restore**.
- Evaluate when **cryptographic erasure** can be used and which assumptions must be proven; not treating deleting a key reference, key rotation, database encryption, or deleting a row as a guarantee that all plaintext/copies are removed.
- Build **deletion evidence** without storing the raw data that needed to be deleted, separating decision, execution, verification, and exceptions, each with its own owner/risk/retention.
- Test **happy paths, negative paths, concurrency, legal holds, partial failures, downstream lag, and restores**, completing the case study, hands-on exercise, and engineering checklist.

## 1. What is Delete record?

**Delete record** is the process of making a **record or piece of information within a defined scope** no longer exist, no longer available, or no longer processed in its previous form, in accordance with an **authorized lifecycle decision**.

In a simple system, deletion might be a `DELETE FROM ... WHERE id = ...` statement. However, in production systems, a record is often linked to:

- Primary tables, child tables, and relationships.
- Edit history, audit logs, and event stores.
- Caches, search indexes, and materialized views.
- Queues, retries, dead-letter queues (DLQs), outboxes, and CDC.
- Data warehouses, BI raw/derived datasets, and vector indexes.
- File exports, object storage, email attachments, and office documents.
- Logs, APM, tracing, incident evidence, and test data.
- Backups, snapshots, archives, and disaster recovery replicas.
- Data already transferred to recipients or partners.

Successfully deleting a row **only proves that the row is no longer at the checked location**. It does not automatically prove that copies, derived outputs, decryption keys, and recipient data have been handled.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, record deletion is part of **lifecycle-wide minimization**: only creating and retaining necessary data for the right purpose, then dispositioning it per policy when the purpose or retention condition no longer holds. It is closely tied to **classification, data inventory, access control, sharing minimization, retention, masking, encryption, logs, backups, and test data**.

> **Principle:** Proper deletion is not just "running a DELETE statement"; it is **deciding on the right record, under the right conditions, with the right scope, propagating the decision to relevant copies, and maintaining truthful evidence of the outcome**.

### 1.1. Short Example

A customer requests deletion of an old shipping address that is no longer needed. The system executes:

```sql
DELETE FROM shipping_address
WHERE address_ref = 'ADDR-TEST-007';
```

The command may return `1 row affected`. However, the old address still exists in:

- `shipment_export.csv` on object storage;
- the `OrderCreated` event in the broker;
- the search index supporting lookups;
- support tickets that copied the content;
- backup snapshots and test data.

Therefore, **"DB row deleted"** and **"data handled across the entire lifecycle scope"** are two different claims. You must determine which targets fall under current obligations/processing conditions, which targets remain within retention under an exception, and to what extent the deletion of each copy can be proven.

### 1.2. Protection Purpose vs. Business Purpose

Not every record can be deleted immediately upon request. Some records are still needed for transaction processing, reconciliation, dispute resolution, or defined obligations. However, the existence of a valid purpose for **some fields** does not automatically justify keeping **all information in the record** or granting every service read access.

For example, a transaction ID may still be permitted to be retained under one schedule, while a delivery phone number may already have exceeded its purpose. Designs should support **field-level deletion/minimization** rather than offering only two choices: "keep the entire order" or "delete the entire order."

### 1.3. Delete record Can Have Multiple Steps

A workflow may include:

1. **Receiving and verifying the request or trigger**.
2. **Identifying the record and related copies**.
3. **Making an eligibility decision** to retain or delete according to policy.
4. **Isolating or stopping out-of-purpose processing/sharing** while waiting.
5. **Deleting/removing/transforming data** at the source.
6. **Propagating the effect** to caches, indexes, event consumers, exports, and recipients.
7. **Reconciling backups/restores** and handling restored data.
8. **Verifying and auditing**, explicitly stating completed targets, pending targets, exceptions, and limitations.

Not every step applies to all data. However, a process lacking **scope, ownership, and evidence** easily leads to erroneous deletions or overstated claims.

## 2. Distinguishing Forms of "Deletion"

| Term | Essence | Benefits | Key Limitations |
|---|---|---|---|
| **Hard delete** | Removes row/object from logical storage | No longer queryable from the source table/location | MVCC, WAL, replicas, backups, and copies may still contain the data |
| **Soft delete** | Marks `deleted_at`/`is_deleted` | Easy rollback and preserves referential history | **Data still remains** and can be read by queries missing filters |
| **Tombstone** | Marker indicating an object was deleted/must not be recreated | Propagates deletion across events/CDC/replay | Marker requires versioning, scope, lifecycle, and is not plaintext deletion |
| **Anonymization** | Transforms data so it is no longer identifiable under an appropriate assessment | May preserve some statistical value | Difficult to prove with linked data; not all masking is anonymous |
| **Pseudonymization** | Replaces identifiers with tokens/codes that can be linked or re-identified with additional information | Reduces exposure to direct identifiers | Usually **not deletion**; mappings/keys may allow re-identification |
| **Masking** | Partially obscures data when viewing/returning it | Reduces exposure in UI/reports | Plaintext may still remain in DB, logs, or caches |
| **Crypto-erasure** | Renders the key required for decryption unavailable/destroyed under strict assumptions | Useful when ciphertext is distributed and key scope fits | Must prove no key/plaintext copies remain; easily impacts other records |
| **Retention expiry** | Reaches the milestone where data becomes eligible for disposition per policy | Creates a governance trigger | Not itself a delete command, and holds/exceptions may apply |
| **Access revocation** | Revokes permission to read/decrypt/receive data | Reduces future usability | Does not delete ciphertext, downloaded plaintext, or backups |
| **Archive** | Moves record to long-term storage | May fit obligations/needs | Not deletion; permissions/retention must still be governed |
| **Physical media sanitization** | Removes data from devices/media using an appropriate mechanism | Useful during device decommissioning | Does not replace object deletion across multiple systems |

### 2.1. Hard Delete Does Not Always Immediately Erase Physical Bytes

Databases may use **MVCC**, transaction logs, write-ahead logs, replication, or snapshots; after a `DELETE` statement, bytes may remain in storage until reclaimed/overwritten/removed by platform mechanisms.

Do not automatically conclude that `DELETE 1` means **all physical blocks have been securely overwritten**. Evaluate deletion goals against the threat model, storage engine, and backup/recovery procedures.

### 2.2. Soft Delete Does Not Replace Actual Deletion

`is_deleted=true` can be useful when a recovery window or business workflow is needed, but:

- Admins/SQL/backups can still access the data.
- Indexes, search, caches, exports, and analytics may ignore the flag.
- Foreign keys/references and event history still retain fields.
- Once retention expires and no valid exception exists, keeping soft-deleted data indefinitely fails minimization goals.

There must be a **hard deletion schedule or policy-compliant data disposition plan** after retention conditions expire.

### 2.3. Masking/Pseudonymization Differ from Deletion

Returning `***-***-1234` in an API only masks the display output. True deletion requires locating where the original phone number and mappings reside. A `hash(email)` may still be easy to look up or link, so it cannot automatically be considered anonymous.

### 2.4. When to Choose Which?

- Deleting an erroneously entered draft with no remaining purpose: usually requires **deleting the data and all in-scope copies**.
- Canceling an in-progress transaction: requires **proper business state**; unnecessary fields may be deleted while retaining required records.
- Terminating an account: may require **immediate deactivation**, followed by handling records per schedule/holds and recipients.
- Historical data in backups: may apply **backup retention combined with restore reconciliation** if individual snapshots cannot be modified directly; limitations must be clearly stated.
- Data needed to prove a deletion action: store **minimal audit metadata**, without re-storing the full payload.

## 3. Triggers for Delete record

| Trigger | Example | What Must Be Verified |
|---|---|---|
| **User-initiated deletion request** | Request to delete an old address | Identity, scope, record ownership, policy |
| **Retention expiry** | Delivery data no longer needed after approved milestone | Trigger/time, schedule version, holds |
| **Purpose completion** | Delivery workflow/case completed | Whether other purposes remain valid |
| **Data correction** | Old erroneous record needs removal or replacement | Which `oldValue` to delete, which evidence to retain |
| **Overcollection remediation** | Form discovered collecting unnecessary date of birth | Which sources copied the excess field |
| **Revocation/withdrawal** | Effective change in permission state or preference | Applicable scope and processing conditions |
| **Account closure** | Customer closes account | Linkage of records to account/transactions, exceptions |
| **Security incident** | Data copied into wrong log/warehouse | Containment, impact, and prior copies |
| **Contract/vendor offboarding** | Stop sharing with a recipient | Copies already received by recipient, onward sharing |
| **Application retirement** | Delete dataset when system is decommissioned | Backups, archives, owner, migration proof |
| **Test cleanup** | Delete synthetic run or production-derived fixture | Distinction between synthetic and real data; environment |
| **Tenant offboarding** | Remove data belonging to a tenant | Multi-tenant isolation, shared tables, downstream copies |

A trigger alone is **not sufficient to make a deletion decision**. **Eligibility rules** must be applied alongside policy version, owner, holds, data subject scope, transaction state, and other retention conditions.

### 3.1. Do Not Infer Retention Solely from `created_at`

For example, an order is created on day 1 but delivered on day 7. Policy may calculate retention from **delivery completion** or another event. Do not hardcode `DELETE WHERE created_at < NOW() - INTERVAL '30 days'` when the trigger may not be the creation date.

### 3.2. On-Demand Deletion and Scheduled Deletion Have Different Verification Levels

- **Individual request:** authenticate the requester, verify authority over the record, and enforce disclosure limits.
- **Scheduled job:** run with a scoped service identity, policy version, verifiable target list, and safeguards against mass deletion.
- **Incident response:** may require rapid containment and remediation, but must still track targets, evidence, and holds where applicable.

Do not let retention jobs run as superuser with unguarded statements just because they "run internally."

## 4. Identifying the Exact Record and Data Scope

### 4.1. Record Identity Is Not Always a Single ID

A customer may have:

- `customer_ref`;
- multiple `shipping_address_ref` values;
- `shipment_ref` and `order_ref`;
- support cases, export objects, and cache keys;
- analytics tokens/pseudonyms;
- records created by partners;
- one or more identity mappings.

A delete request might target **only one address**, not the entire account. If mapping from subject to record is wrong, another person's data may be deleted by mistake.

### 4.2. Scoping Dimensions

| Dimension | Question | How to Reduce Errors |
|---|---|---|
| **Tenant** | Which tenant owns the record? | Server-resolved tenant, row-level auth |
| **Subject** | Whose data is it / whom does it refer to? | Authorized identity/subject mapping |
| **Object** | Delete whole entity or a child record? | Explicit object reference |
| **Field** | Delete phone, address, or entire row? | Field-level contract, data map |
| **Purpose** | Which purpose's copy has expired? | Purpose registry; avoid deleting validly needed data |
| **Version** | Was the row/field modified since? | Optimistic locking, policy/version checks |
| **Recipient** | Which copies were shared with whom? | Export/recipient inventory |
| **Time** | Was data created after the request? | Watermarks / ongoing processing controls |
| **Derived** | Recompute output, delete tokens, aggregation? | Provenance and linkability |
| **Hold** | Which scope has an active valid hold? | Authorized hold registry |
| **Copy** | Which caches, indexes, logs, backups, and vendors? | Data map / copy inventory |

### 4.3. Do Not Use Email/Phone as the Sole Deletion Key

Emails and phone numbers can change, be shared, be normalized differently, or exist across multiple tenants. A query such as:

```sql
-- Dangerous example: deleting based on an insufficiently scoped value.
DELETE FROM customer_contact WHERE email = :email;
```

can affect records belonging to other tenants or other individuals. Prefer **opaque record refs, tenant predicates, object/subject authorization, and versions**; when lookup by identifier is necessary, verify the relationship and scope.

### 4.4. Do Not Accidentally Delete Records Related to Others

An order involves different sender and recipient individuals. A request to delete the recipient's address does not by default authorize deleting the entire transaction owned by the buyer.

This is a **multi-subject data** problem. Fields/records must be classified by subject and purpose, with local minimization options and relationship handling instead of unconditional cascades.

### 4.5. Mark Newly Arriving Data During Deletion

If a service continues receiving events that create contact copies while deletion is running, a **race** can occur: after cache deletion, an old consumer writes the cache again. Use a **deletion state/tombstone or deny-processing gate** and event ordering to prevent out-of-policy recreation.

## 5. Eligibility Decision: Delete, Retain with Limits, or Defer

Record deletion is a **governance decision**, not merely a database action.

### 5.1. Inputs to Eligibility

- Verified record/field/subject/tenant.
- Purpose and data category.
- Classification/sensitivity.
- Retention trigger, schedule, and version.
- Business status (active order, fulfilled shipment, open case).
- Legal/regulatory/contractual hold, if any, approved for the exact scope.
- Source/copy inventory.
- Actor/job authorized to request deletion.
- Other concurrent correction/deletion processes.
- Recipient restrictions or downstream obligations.

### 5.2. Sample Decision Matrix

| Situation | Decision to Consider | Explanation |
|---|---|---|
| Test draft with no real data, TTL expired | Delete | No remaining purpose to retain |
| Secondary address no longer needed, no hold | Delete field/record and related items | Minimize raw data |
| Active order in transit needs address | Defer/restrict per workflow | Immediate deletion would break an active purpose |
| Transaction ID still required, contact purpose ended | Partial delete / separate retention | Do not retain whole record because one field is still needed |
| Approved hold only for transaction evidence | Retain exact scope of hold | Do not extend hold to all contacts |
| Record created in wrong tenant | Incident/correction + owner-approved delete | Check prior mis-sharing |
| Vendor offboarding | Stop sharing + downstream request | Deleting source does not delete received copies |
| Backups cannot patch individual snapshots | Reviewed retention/restore reconciliation | Do not immediately claim "all backups deleted" |
| Request cannot verify subject | Verify, do not execute | Prevent unauthorized deletion |
| Job detects target count above threshold | Pause/review | Prevent mass deletion from filter bug |

### 5.3. Legal Hold Is Not a Client-Sent Flag

An input `legal_hold=true` or `retain_forever` does not establish authority. A hold requires an authoritative source, reason, scope, timestamp, owner, review, and release path. Nor should you assume "there is a hold" means keeping **every sensitive field** if the hold applies only to a subset of evidence.

### 5.4. Do Not Promise Fixed Legal Deadlines

Obligations for handling deletion requests, retention, and exceptions depend on jurisdiction, role, and context. This lesson does not prescribe universal day limits. Systems should rely on an **authoritative policy registry** and review process, rather than hardcoding a uniform deadline for all data types.

### 5.5. A Deletion Decision Can Consist of Multiple Per-Field Decisions

Example:

```text
Order #O-TEST-08:
  order_ref                 → retain as required by approved schedule
  transaction_ref           → retain within payment purpose
  recipient_phone           → delete when shipping purpose ends
  delivery_note             → delete when no longer needed
  support_case_metadata     → separately assess by case/retention
  BI weekly delivery count  → separately assess re-identification risk
```

Do not use `DELETE entire order` if it destroys data still legitimately needed; likewise, do not use `retain entire order` as an excuse to avoid designing selective deletion.

## 6. State Machine of a Deletion Request

A deletion workflow needs states with **real operational semantics** that can recover from failures.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> IDENTITY_VERIFIED: requester/target verified
    RECEIVED --> REJECTED: unauthorized/invalid
    IDENTITY_VERIFIED --> ELIGIBILITY_REVIEW
    ELIGIBILITY_REVIEW --> BLOCKED_BY_HOLD: authorized hold
    ELIGIBILITY_REVIEW --> DEFERRED: active valid purpose
    ELIGIBILITY_REVIEW --> APPROVED: eligible scope
    APPROVED --> PREPARING
    PREPARING --> SOURCE_DELETING
    SOURCE_DELETING --> DOWNSTREAM_PENDING
    DOWNSTREAM_PENDING --> VERIFYING
    VERIFYING --> COMPLETED: required targets verified
    VERIFYING --> PARTIAL: outstanding/unknown targets
    PARTIAL --> DOWNSTREAM_PENDING: retry/remediation
    BLOCKED_BY_HOLD --> ELIGIBILITY_REVIEW: hold released
    DEFERRED --> ELIGIBILITY_REVIEW: trigger reached
    REJECTED --> [*]
    COMPLETED --> [*]
```

### 6.1. Distinguishing Decision, Execution, and Verification

- `APPROVED`: eligible / scope confirmed, **not yet deleted**.
- `SOURCE_DELETED`: deleted at source as verified, **copies not yet finished**.
- `DOWNSTREAM_PENDING`: targets have jobs/acks, insufficient verification.
- `PARTIAL`: some targets succeeded, some failed/unconfirmed.
- `COMPLETED`: meets **predefined completion criteria** for in-scope targets, with evidence.
- `REJECTED` or `DEFERRED`: must never be reported as "successfully deleted."

### 6.2. Limits of COMPLETED

**COMPLETED does not mean absolute erasure of every byte in the universe.** Reports must state:

- In-scope targets and how they were verified.
- Indirectly handled locations (backups/DR) under schedules/reconciliation.
- Which recipient copies have which confirmations.
- Valid holds/exceptions and their status.
- Any gaps or unknowns lacking sufficient evidence.

### 6.3. Dedicated Idempotent Deletion Job ID

One deletion request can trigger many target actions. Assign an opaque `deletion_job_ref` with `object_ref`/`tenant_ref`/`scope_ref`/`policy_version` and **idempotency** so retries do not create unintended side effects.

Do not use phone/email as the primary key for jobs or metric labels.

## 7. Boundary-Based Delete record Architecture

```mermaid
flowchart TD
    R[User/Retention/Incident Trigger] --> A[Authenticated Deletion API]
    A --> B[Subject/tenant/object verification]
    B --> C[Eligibility + Hold + Retention Policy]
    C -->|Approved| D[Deletion Orchestrator]
    C -->|Deferred/Restricted| H[(Policy Decision Metadata)]
    D --> T[Source DB transaction + deletion marker]
    T --> O[(Transactional outbox)]
    O --> Q[Event broker / CDC]
    Q --> X[Cache invalidation]
    Q --> S[Search/index removal]
    Q --> W[Warehouse/derived data review]
    Q --> F[Object exports / file stores]
    Q --> V[Recipient/vendor workflow]
    D --> BAK[Backup/DR restore reconciliation]
    X --> Z[Status/Ack registry]
    S --> Z
    W --> Z
    F --> Z
    V --> Z
    BAK --> Z
    Z --> P[Verification + residual risk]
    P --> E[(Minimized deletion audit)]
    D --> E
```

This diagram is a **reference architecture**. Not every target has a per-record deletion API. Some backups rely on retention/restore reconciliation; some recipients only provide contractual attestations; some derived aggregates may not need removal if properly assessed. Limitations must be **explicitly stated**, not masked behind a single "deleted" event.

### 7.1. Source of Truth for Deletion Requests

You need a central place to govern job status and scope, such as a deletion registry:

- `job_ref`, `object_ref`, `tenant_ref` (opaque).
- `policy_ref`, `policy_version`, `trigger_ref`.
- `authorized_decision`, `deletion_scope`.
- `created_at`, `effective_at`, and deadline if defined by policy.
- `target_ref`, `target_state`, `attempt_count`, `verified_at`.
- `hold_ref` if present and verified.
- `final_status`, `unresolved_gaps`, and closure approver.

Do not store **raw addresses, phone numbers, full entities, wrapped DEKs, or client secrets** in the deletion registry; deletion auditing must not become a second customer database.

### 7.2. Practical Target Inventory Needed

```text
source DB
   ├── relational child tables
   ├── cache / session
   ├── search / indexes
   ├── event broker / outbox / DLQ
   ├── data warehouse / BI raw
   ├── derived outputs / embeddings
   ├── object storage / export
   ├── email / support cases / logs
   ├── partner / vendor
   ├── staging / test copies
   └── snapshot / backup / DR
```

This is a review checklist, not a mandate to delete an aggregate that has been genuinely assessed as unlinkable to the subject using the same strategy as raw data. Decisions must **classify targets**, match scope, and account for technical feasibility.

## 8. Secure Delete record API

### 8.1. Boundary API

Example:

```http
DELETE /api/tenants/{tenantRef}/shipping-addresses/{addressRef}
Authorization: Bearer <token>
If-Match: "<row-version-if-used>"
Idempotency-Key: <opaque-request-key>
```

This is a **protocol example**, not a live command. An API must authenticate, verify object/tenant authorization, and enforce `DELETE` or `POST /deletion-requests` semantics per contract.

For sensitive requests, you may choose to **create an asynchronous deletion job** and return an opaque `job_ref` for status polling. Deletion does not have to complete synchronously within the HTTP request when many downstream systems are involved.

### 8.2. Returning Accurate Statuses

| Situation | Design Response Direction | Warning |
|---|---|---|
| Valid job creation request | `202 Accepted` + job reference | Only means accepted for processing |
| Synchronous source deletion complete | `204 No Content` if contract fits | Does not automatically include downstream |
| Job processing | `PENDING`/`IN_PROGRESS` | Do not record COMPLETED |
| Unauthorized | Safe rejection (e.g., 403) | Do not leak existence of out-of-scope records |
| Record not found | Contract must define idempotent 404/204 | Avoid cross-tenant existence oracle |
| Retention/hold | `DEFERRED` or restricted status | Do not disclose sensitive hold details |
| Some targets unprocessed | `PARTIAL`/`PENDING_RETRY` | Name target class, do not return raw data |
| Source deleted, duplicate job | Return consistent status per scope | Do not emit unbounded events |
| Conflict with newer version | `409`/`412` per contract | Do not delete record modified after scope confirmation |

Specific HTTP codes depend on API design; `204` should not be interpreted as a certificate of ecosystem-wide deletion.

### 8.3. Do Not Trust Tenant or Target from URL Alone

A URL `/tenants/tenant-b/addresses/...` does not prove the caller is authorized for tenant B. The backend must resolve principal/tenant/object ownership and purpose, and must not trust client-provided claims such as `is_admin`, `delete_all=true`, or `legal_hold=false` to bypass controls.

### 8.4. Preventing Mass Assignment and Mass Deletion

Do not accept bodies like:

```json
{
  "tenant_ref": "ANY",
  "object_ref": "*",
  "ignore_legal_hold": true,
  "include_all_related_data": true,
  "force_delete": true
}
```

without dedicated policy/authority. Bulk deletion APIs must require an approved scope, dry-run/row count, batch limits, review when thresholds are exceeded, and separate auditing; they are not equivalent to a single-record delete endpoint.

### 8.5. Do Not Put Personal Data in URLs/Logs

Paths containing emails or phone numbers can be recorded in gateway/access logs, APM, and history. Prefer opaque IDs and metadata logging. Do not echo the full deleted record back just for user verification unless truly necessary and authorized.

## 9. Spring Boot: Controlled Tenant/Object Deletion

The examples below are **Java/Spring Boot-like pseudocode**: they illustrate validation, transaction, outbox, and metadata responsibilities. They are **not a complete compilable application**: repositories, authorization services, policy registries, and types must be implemented, tested, and reviewed.

### 9.1. Controller Receiving Object Reference

```java
@RestController
@RequestMapping("/api/shipping-addresses")
final class ShippingAddressDeletionController {
    private final AddressDeletionService service;

    ShippingAddressDeletionController(AddressDeletionService service) {
        this.service = service;
    }

    @DeleteMapping("/{addressRef}")
    ResponseEntity<DeletionRequestView> requestDelete(
            @PathVariable String addressRef,
            Authentication authentication,
            @RequestHeader(value = "Idempotency-Key",
                           required = false) String requestKey) {
        // TrustedActorResolver extracts identity from Spring Security.
        AuthenticatedActor actor = trustedActorResolver.resolve(authentication);
        DeletionRequestView view = service.requestDelete(
            actor, addressRef, requestKey);
        return ResponseEntity.accepted().body(view);
    }
}
```

The API returns `202` because downstream targets may remain. `addressRef` is an opaque ID; full request/body must not be logged. Do not use `@DeleteMapping` as a reason to skip purpose/hold/retention checks.

### 9.2. Service with Pre-Deletion Eligibility Check

```java
// Pseudocode: collaborator classes and domain types must be defined.
public DeletionRequestView requestDelete(
        AuthenticatedActor actor,
        String addressRef,
        String requestKey) {

    VerifiedRecordScope scope = authorization.requireDeleteAccess(
        actor, "shipping_address", addressRef);

    DeletionDecision decision = eligibilityPolicy.evaluate(
        scope.tenantRef(),
        scope.objectRef(),
        scope.dataCategories(),
        scope.purposeRefs(),
        scope.retentionPolicyRef()
    );

    if (!decision.isApproved()) {
        deletionAudit.recordDecisionMetadata(
            actor.actorRef(), scope.objectRef(),
            decision.code(), decision.policyVersion()
        );
        return DeletionRequestView.fromDecision(decision);
    }

    return deletionJobService.createIdempotentJob(
        actor.actorRef(),
        scope,
        decision.approvedScope(),
        decision.policyVersion(),
        requestKey
    );
}
```

**Important:** Do not automatically grant `APPROVED` just because a user has read permission. **Delete** permission and lifecycle conditions are required. If the business source changes between `evaluate` and `execute`, re-verify at the transaction boundary or use versioning/preconditions.

### 9.3. Deleting at Source and Emitting Marker via Outbox

```java
@Transactional
public SourceDeletionResult executeSourceDeletion(DeletionJob job) {
    // Verify job scope + policy version + allowed state + hold again
    // at the transaction boundary.
    DeletionScope scope = deletionGuard.requireExecutable(job);

    // Lock or use compare-and-swap to avoid deleting a changed record.
    LockedAddress row = addressRepository.lockByTenantAndRef(
        scope.tenantRef(), scope.objectRef());

    if (row == null) {
        return SourceDeletionResult.alreadyAbsent(job.jobRef());
    }

    deletionGuard.requireSameVersionAndScope(scope, row);

    // Remove only fields/rows covered by the deletion decision;
    // evaluate relational dependencies before implementation.
    int affected = addressRepository.deleteExact(
        scope.tenantRef(), scope.objectRef(), row.version());

    if (affected != 1) {
        throw new ConcurrentModificationException("Deletion scope changed");
    }

    deletionMarkerRepository.upsertVersionedTombstone(
        scope.tenantRef(), scope.objectRef(),
        job.jobRef(), scope.deletionVersion());

    outboxRepository.insertMetadataEvent(
        "DataRecordDeleted",
        job.jobRef(), scope.tenantRef(),
        scope.objectRef(), scope.deletionVersion());

    return SourceDeletionResult.deleted(job.jobRef());
}
```

A real implementation needs:

- `@Transactional` genuinely wrapping repository/marker/outbox in the same database transaction if that design is chosen.
- **Idempotency/unique constraints** for markers and outbox to prevent duplicate jobs or marker conflicts.
- Not writing "SUCCESS" to an external audit sink before commit without an appropriate compensation/status mechanism.
- Not sending full row/address/phone into the tombstone or outbox.
- Not accidentally deleting child records belonging to other transactions/subjects.
- Not treating `affected = 0` as success if the cause is wrong tenant or version.
- Avoiding leaking record existence to unauthorized callers.
- Handling transaction timeouts, publisher retries, and target failures.

### 9.4. Repository Security as Defense in Depth

A repository should include a **tenant + object + version** predicate or equivalent isolation mechanism, not just `DELETE BY id` if IDs could be referenced across tenants.

Do not rely solely on `securityService.check(...)` followed by an unscoped delete command if data permissions can change or races can occur. Enforce DB constraints/RLS as appropriate for the architecture.

### 9.5. Why Not Cascade All Relationships Automatically?

A `Shipment` may reference:

- Recipient address.
- Payment transaction metadata.
- Carrier assignment.
- Support case.
- Audit references.

If `CascadeType.REMOVE` is configured on every relationship, deleting an address could accidentally delete still-needed transactions or support cases. Define ownership and lifecycle per entity, and test FK cascades before enabling them.

### 9.6. Deleting in Spring Does Not Mean "All Copies Deleted"

After the transaction commits, search indexes, caches, analytic sinks, object exports, backups, and partners may still hold data. The controller must reflect **orchestrator status**, not promise immediate downstream completion.

## 10. SQL: Deleting the Right Record and Controlling Constraints

### 10.1. Delete with Tenant/Object Guard

```sql
-- PostgreSQL-style, illustrating logic.
DELETE FROM shipping_address
WHERE tenant_ref = :verified_tenant_ref
  AND address_ref = :verified_address_ref
  AND row_version = :expected_row_version
RETURNING address_ref;
```

`verified_tenant_ref` must come from the authenticated server context. For DBMSs that do not support `RETURNING`, use appropriate affected-row checks/transactions. Never treat a client-supplied parameter as a verified tenant.

### 10.2. Warning Against DELETE Without WHERE

```sql
-- NEVER use in a single-record deletion workflow.
DELETE FROM shipping_address;
```

For policy-based bulk cleanup, require a target allowlist, batch limits, transactions, snapshot/copy inventory, dry-run, and approval; never broaden single-record permissions to the entire table.

### 10.3. Foreign Keys and Dependent Data

| Relationship | Example | Decision Needing Review |
|---|---|---|
| **Owned child** | Draft note belonging only to one address | May be deleted with parent if eligible |
| **Shared reference** | Address linked by multiple shipments | Do not cascade if other shipments remain valid |
| **Transaction evidence** | Payment ref linked to order | Separate retention; only contact may be deletable |
| **Audit trail** | Event about delete/edit action | Minimal metadata, separate permissions and lifecycle |
| **Search projection** | Index containing phone/address | Delete/invalidate per object scope |
| **Attachment** | File containing scan or delivery instructions | Has its own object key and version/lifecycle |
| **Derived aggregate** | Weekly order totals | Evaluate identifiability and purpose |
| **Subject mapping** | Token↔identity | Mapping deletion may differ from source row |

**Do not attach `ON DELETE CASCADE` to every foreign key** without verifying data ownership and retention.

### 10.4. Soft Delete May Need a Separate Phase

```sql
UPDATE shipping_address
SET lifecycle_state = 'PENDING_DELETION',
    deletion_job_ref = :verified_job_ref,
    row_version = row_version + 1
WHERE tenant_ref = :verified_tenant_ref
  AND address_ref = :verified_address_ref
  AND lifecycle_state = 'ACTIVE'
  AND row_version = :expected_version;
```

This is an **intermediate business state**, not proof that data has vanished. Unauthorized read/export paths must be blocked while in `PENDING_DELETION`, followed by actual deletion per policy.

### 10.5. Do Not Store `oldValue` in Deletion Audit Tables

```sql
-- Illustrative metadata format; use platform-appropriate types.
CREATE TABLE deletion_job (
    job_ref                VARCHAR(128) PRIMARY KEY,
    tenant_ref             VARCHAR(128) NOT NULL,
    object_ref             VARCHAR(128) NOT NULL,
    scope_ref              VARCHAR(128) NOT NULL,
    policy_ref             VARCHAR(128) NOT NULL,
    policy_version         VARCHAR(64) NOT NULL,
    state                  VARCHAR(40) NOT NULL,
    requested_at           TIMESTAMP NOT NULL,
    verified_at            TIMESTAMP,
    outcome_code           VARCHAR(64)
);

CREATE TABLE deletion_target_status (
    job_ref                VARCHAR(128) NOT NULL,
    target_ref             VARCHAR(128) NOT NULL,
    state                  VARCHAR(40) NOT NULL,
    attempt_count          INTEGER NOT NULL DEFAULT 0,
    last_outcome_code      VARCHAR(64),
    verified_at            TIMESTAMP,
    PRIMARY KEY (job_ref, target_ref)
);
```

IDs can still link to people/data if mappings remain; classification, IAM, and retention are still required. Do not add `old_phone`, `old_address`, or `full_json_snapshot` to this table as "proof of deletion."

### 10.6. Vacuum/Compaction Is Not an Immediate Erasure Guarantee API

Some DBs have background cleanup, compaction, snapshots, or WAL. Running vacuum/compaction does not automatically make all copies/backups, exports, and storage blocks unrecoverable. **Physical sanitization** requirements must be evaluated separately per engine and threat model, not promised from a SQL transaction.

## 11. Soft Delete: When to Use, When Insufficient?

### 11.1. Conditional Benefits

Soft delete can support:

- A verification window before hard delete.
- Recovery if deleted by mistake while still valid.
- Preventing display in workflows undergoing state transition.
- Retaining a reference to prevent replay/resurrection.
- Orchestrating asynchronous multi-target deletion.

However, **soft delete is not final deletion**. Data remains in the DB and may still be accessible via admin tools, SQL, ORM, backups, or unfiltered code.

### 11.2. Common Mistakes

```java
// Query without filtering deleted status can accidentally return data.
List<ShippingAddress> all = repository.findAll();
```

If a system uses soft delete, repositories and all read paths (reporting, admin, exports, background jobs, security search) must enforce state/authorization. Do not just add `@Where` in the ORM while ignoring native SQL, analytics, and materialized views.

### 11.3. When to Hard Delete?

Once eligible under policy, apply hard delete, field overwrite/removal, record splitting, or other appropriate disposition. The choice depends on FKs, event sourcing, audit obligations, backups, and recoverability.

A long-lived soft-delete layer must not be used to evade deletion requirements when retention grounds no longer exist.

### 11.4. Do Not "Restore from Soft Delete" Without Authorization

Even if the row remains, permissions and purpose may have changed. A restore operation must **re-verify** the request, actor, legal/retention eligibility, and downstream consequences. Do not let an admin endpoint click "undelete" and reopen records already eligible for deletion.

## 12. Tombstones, Event Ordering, and Preventing Data Resurrection

### 12.1. What Is a Tombstone?

A **tombstone** is a marker indicating that an object/key has been deleted or must no longer be recreated. In event streams/CDC, it informs consumers that previously read/cached copies must be removed or stopped from use.

Example event metadata:

```json
{
  "event_id": "EVT-TEST-DEL-001",
  "event_type": "DataRecordDeleted",
  "schema_version": 2,
  "tenant_ref": "TENANT-TEST-A",
  "asset_ref": "orders.shipping_address",
  "object_ref": "ADDR-TEST-007",
  "deletion_ref": "DEL-TEST-009",
  "deletion_version": 12,
  "policy_ref": "shipping-address-retention-v3",
  "occurred_at": "2026-11-30T08:40:00Z"
}
```

These values are illustrative only. The event **does not contain phone numbers, addresses, or the full deleted row**. A tombstone can still link to a subject; it requires IAM, retention, and access scoping.

### 12.2. Do Not Recreate Data from Old Events

Suppose:

```text
t1: AddressCreated(version=10)
t2: AddressUpdated(version=11)
t3: AddressDeleted(version=12)
t4: a consumer replays AddressCreated(version=10)
```

If the consumer accepts the event at t4 without checking the deletion watermark, it can **resurrect the deleted record**.

Consumers must implement **version/order checking, tombstone lifecycle, deduplication, and policy reconciliation**. The action name `Created` in an event does not justify overriding a newer deletion state.

### 12.3. Tombstone Retention Has Trade-Offs

Keeping tombstones forever can create long-lived subject-level metadata; deleting tombstones too early can allow old archive data to be replayed. Balance:

- Event/backup replay horizon.
- Locations where old data could return from.
- Centralized version/watermark design.
- Ability to minimize subject refs while still blocking recreation.
- Tombstone retention and access policy.

There is no universal day limit for tombstones. Designs must account for **how long old data could still be re-ingested**.

### 12.4. A Delete Event Does Not Mean Targets Have Deleted

The publisher sends `DataRecordDeleted` to Kafka, but a consumer might be offline, a DLQ might be backlogged, or an adapter might fail. Global status must reflect **target acknowledgments/evidence**, not merely that an event was published.

## 13. Idempotency, Retries, and Concurrency of Deletion Jobs

### 13.1. Why Does Deletion Need Idempotency?

- User clicks delete twice.
- Client times out and retries.
- Retention scheduler re-runs the same batch.
- Broker redelivers an event.
- Consumer crashes after deleting but before acknowledging.
- A target returns 404 because the copy was already deleted earlier.
- Multiple requests target the same record with different scopes or policies.

These cases must be handled **semantically**, not by turning every retry into a job that deletes additional data.

### 13.2. Idempotency Keys Must Have Exact Scope

A key can be defined by:

```text
tenant + asset + object_ref + deletion_scope + policy_version + request_ref
```

This is a conceptual representation. Use opaque references, uniqueness constraints, and appropriate permissions; avoid phone/email in cache keys or logs. Reusing the same key with a **different scope** must trigger conflict/review, not silently reuse an old job as evidence.

### 13.3. Delete Exact vs. Already Absent

A target returning `NOT_FOUND` may mean:

- The record was genuinely deleted earlier under the same job.
- The caller looked in the wrong tenant and lacks permission to know about the record.
- Another process modified/deleted the record.
- The index/service is not yet synchronized.
- The object version no longer has the same meaning.

Do not automatically mark `SUCCESS_ALREADY_ABSENT` for every 404 without verifying scope/authorization and authoritative source state.

### 13.4. Races with Updates and Recreations

If a user just updated an address, an in-flight deletion job based on the old version must not delete the new out-of-scope version. Use **optimistic locking** or transaction validation, versioned events, and `PENDING_DELETION` state where needed.

If the business allows creating a new address for the same subject after deleting the old one, distinguish **record version/object ID**; do not use an overly broad email-only tombstone that permanently blocks valid new data.

### 13.5. Bounded Retries and Dead-Letter Handling

Target deletion failures can be retried, but require:

- Backoff and rate-limit handling.
- Idempotent consumers.
- Deadlines/owner review.
- DLQs that do not contain raw records.
- Alerts when thresholds are exceeded.
- Authorized manual remediation with evidence.
- Never transitioning a job to COMPLETED merely because N retries were exhausted.

A backlogged DLQ is still a **copy/metadata asset requiring lifecycle management**, not a place to "forget" deletion requests.

## 14. Outbox/CDC and Cross-Service Consistency

### 14.1. Why Use a Transactional Outbox?

Deleting a DB row and sending an event are two separate steps. If the DB commits but the event fails to publish, downstream still holds the data. If the event publishes before DB commit and the transaction rolls back, downstream deletes prematurely while the source remains.

A **transactional outbox** stores **the source change and event metadata in the same local transaction**. A publisher then emits the event. This reduces one class of inconsistency, but **does not guarantee exactly-once delivery or complete deletion across all consumers**.

### 14.2. Outbox Event Metadata, Not Deleted Payload

Do not include full phone/address in `DataRecordDeleted` "so consumers know what to delete" when `tenant_ref + object_ref + deletion_version + asset_ref` suffices. If a consumer indexed by email, design an **authorized mapping/token** or source record reference rather than broadcasting raw emails across topics.

### 14.3. CDC Can Expose Before-Image Values

Some CDC connectors emit full **before/after** rows or transaction logs. Deleting from the DB can accidentally broadcast sensitive contents of the deleted record to many subscribers.

Review:

- CDC payload contract for `DELETE`.
- Connector configuration and before-image behavior.
- Topic ACLs and consumers.
- Message retention, DLQ, and replay.
- Downstream stores retaining raw payloads.
- Emitting minimal markers instead of full rows where appropriate.

Do not treat a `DELETE` event as privacy-safe simply because the action is deletion.

### 14.4. Eventual Consistency Status Must Be Stated Clearly

A search index target may delete in seconds; a warehouse may require batch processing; a vendor may have a manual workflow. The API can return `202 Accepted` and let the requester track **meaningful statuses**.

Do not promise immediate global deletion if the system has propagation delays or targets cannot be verified instantaneously.

### 14.5. Retries and Out-of-Order Events

```text
CREATE v3 -> UPDATE v4 -> DELETE v5 -> late UPDATE v4
```

Consumers must prevent `UPDATE v4` from overwriting after `DELETE v5`. Require **monotonic versions, tombstones/watermarks, authorized replay policies, and idempotency**. Do not rely solely on message arrival time since networks can reorder deliveries.

## 15. Deleting Fields or Child Records Instead of the Whole Entity

### 15.1. One Record Can Serve Multiple Purposes

For example, an Order record contains:

| Field | Purpose | Illustrative Handling |
|---|---|---|
| `order_ref` | Tracking/reconciliation | Retain per approved schedule |
| `payment_transaction_ref` | Payment/settlement | Separate retention |
| `recipient_phone` | Delivery | Delete/remove when purpose ends and no exceptions remain |
| `delivery_address` | Delivery | Delete/remove per appropriate trigger |
| `delivery_note` | Delivery instructions | Remove early if unneeded |
| `marketing_preference` | Separate purpose if present | Do not force retention inside Order |
| `weekly_delivery_count` | BI aggregate | Assess re-identification; separate retention |
| `support_case_ref` | Support | Do not delete data of another case |

**One field still having a valid purpose does not justify retaining all remaining fields.**

### 15.2. Field-Level Delete with SQL

```sql
-- Illustrative: clearing operational delivery details,
-- only after eligibility and row/tenant/version checks PASS.
UPDATE orders
SET recipient_phone_ct = NULL,
    delivery_address_ct = NULL,
    delivery_note_ct = NULL,
    row_version = row_version + 1
WHERE tenant_ref = :verified_tenant
  AND order_ref = :verified_order
  AND row_version = :expected_version;
```

Setting columns to `NULL` may be disallowed by schema/FKs and does not mean erasing all physical storage/backups/copies. It can also break features that still need the data, so **eligibility and transition state** must be verified first.

### 15.3. Data Models Should Support Differentiated Retention from the Start

If contact, transaction, and behavioral data all live in a single JSON blob, selective deletion becomes very difficult. Separating assets, fields/keys, and data products by lifecycle during data creation design reduces both deletion cost and over-retention risk.

### 15.4. Be Careful with Shared Entities

An address record may be referenced by two shipments, one of which is still active. Deleting the address row could break business operations. You may choose to store a reduced snapshot for the active shipment or design per-shipment addresses with independent lifecycles. **There is no single automatic answer**; clear record ownership, permissions, and purpose are required.

## 16. Caches, Search Indexes, and Materialized Views

### 16.1. Caches Can Retain Plaintext After DB Deletion

A record decrypted in the application and cached under `customer_id` or `address_ref` may still be served to users after source deletion. Check:

- **Cache key:** is it scoped accurately by tenant, asset, object, and purpose?
- **Cache value:** raw phone/address or minimal projection only?
- **TTL and invalidation:** does the deletion event clear the exact keys/cache replicas?
- **Authorization:** does a cache hit bypass permission/object-state checks?
- **Logging/metrics:** do cache keys contain PII or secrets?
- **Failure:** if invalidation fails, are stale reads still served from cache?

Deleting only by setting `is_deleted` in the DB while keeping cached DTOs is a common **propagation failure**.

### 16.2. Patterns for Controlling Stale Reads

Several design patterns can be combined:

1. Invalidate caches by opaque object reference after deletion.
2. Avoid caching raw data if the need is not strong enough.
3. Enforce a deletion-state check before returning sensitive data, even on cache hits.
4. Namespace keys by version/watermark where appropriate.
5. Keep TTLs short and limit replication.
6. Monitor cache invalidation acknowledgments.
7. Test cache hits before/after deletion and under delayed events.

Do not assume cache TTL immediately satisfies deletion requirements if the remaining lifetime violates policy. Nor should you claim "cache cleared" solely because a `CacheInvalidate` event was published.

### 16.3. Search Indexes

Search engines may retain:

- Document fields.
- Stored source bodies.
- Tokenized terms / inverted indexes.
- Snapshots/replicas.
- Query logs and search suggestions.

If users search by `recipient_phone` or `delivery_address`, delete the document for the exact object/tenant/version and evaluate related indexes/tokens/replicas.

Do not assume `DELETE /index/_doc/id` means all physical segments or snapshots have been overwritten. Verify engine semantics and actual deletion objectives.

### 16.4. Materialized Views and Read Models

An asynchronously updated `shipping_contact_search` table may retain raw data after the source row disappears. If the view is rebuilt from old event logs, **replay reconciliation** is required to avoid resurrecting deleted records.

### 16.5. Verification for Indirectly Queryable Targets

Some caches or search systems cannot prove immediate physical absence. You can verify at the level of **APIs/queries/read paths, invalidation outcomes, version watermarks, and retention processes**, while clearly documenting limitations. Do not claim higher assurance than the evidence supports.

## 17. Logs, Tracing, Audit, and the "Delete Then Re-Store" Incident

### 17.1. Debug Logging Can Recreate Data Meant to Be Deleted

A flawed workflow:

```java
log.info("Deleting address {}", addressEntity);
deleteService.delete(addressEntity);
log.info("Deleted old value {}", addressEntity.getFullAddress());
```

Immediately before and after deletion, the system **wrote plaintext to the log collector**, creating a new copy with different permissions/retention than the DB.

Better approach:

```java
log.info(
    "event=data_deletion_source_complete jobRef={} " +
    "assetRef={} outcome={}",
    safeJobRef, "orders.shipping_address", "SUCCESS"
);
```

`safeJobRef` must be a designed opaque ID containing no email/phone. If audit needs to know which record was affected, store an `object_ref` with appropriate permissions/retention, not the full address.

### 17.2. Deletion Requests Themselves Can Contain Sensitive Data

A request like "delete email abc@example..." or an uploaded list of records may pass through:

- API gateways and URL/query logs.
- Service logs and APM spans.
- Error reports.
- Support tickets.
- Workflow approvals.
- Task queues and retry payloads.
- Analytics events tracking the "Delete" button.

**Do not repeatedly capture raw identifiers/client bodies** along these paths. Receive opaque references over protected channels, verify identity, and use correlation codes and minimal metadata.

### 17.3. Audit Must Record Truthful Outcomes

Distinguish:

```text
DELETE_REQUEST_RECEIVED
IDENTITY_VERIFIED
ELIGIBILITY_APPROVED
SOURCE_DELETE_COMMITTED
TOMBSTONE_PUBLISHED
TARGET_ACK_RECEIVED
TARGET_VERIFIED
PARTIAL_WITH_GAPS
FINAL_CLOSURE_REVIEWED
```

Do not use `SOURCE_DELETE_COMMITTED` as evidence that vendors deleted their copies or backups have expired.

### 17.4. When Audit Must Retain Evidence Despite Subject Deletion Requests

Separate **minimal metadata about the deletion action** from the deleted personal content:

- `job_ref`, timestamp, asset class, policy version, outcome.
- Authorized actor/role or scoped actor ref when needed.
- Target statuses and evidence refs.
- Access-restricted hold/exception metadata.
- Do not retain `oldValue`, full JSON, ID photos, or raw addresses to "prove deletion."

This audit data may still be linkable to a subject; it requires its own policy/retention, IAM, and review of audit copies.

### 17.5. Incidents Caused by Legacy Raw Logs

If an application previously logged full phone numbers/addresses, deleting the primary DB record **does not delete data in log storage, indexes, archives, and third-party observability**. A dedicated incident/data-cleanup workflow is needed to assess scope, permissions, and deletion/retention capabilities per target.

## 18. Data Warehouses, Analytics, Derived, and ML Artifacts

### 18.1. Raw Data Warehouses Are Copies

Analytics may read CDC or events and create datasets such as:

```text
orders_raw
shipping_contact_daily
support_customer_join
behavioral_session_features
customer_embedding_index
weekly_delivery_aggregates
```

Not every asset has the same policy:

- `orders_raw` may contain raw PII and require deletion/correction per subject/record.
- `customer_embedding_index` may store subject-related sources and require review/deletion where appropriate.
- `weekly_delivery_aggregates` may no longer be identifiable if properly assessed, though this cannot be assumed solely from the word "aggregate."
- Datasets with separate retention purposes/obligations must still be evaluated against actual scope.

### 18.2. Delete Propagation Through Pipelines

```mermaid
flowchart LR
    A[Primary DB deletion] --> T[Versioned tombstone]
    T --> S[Streaming consumer]
    T --> B[Batch reconciliation]
    S --> R[(Raw analytics store)]
    S --> I[(Search / Feature index)]
    B --> R
    B --> D[Derived outputs review]
    R --> D
    I --> D
    D --> E[Recompute / remove / retain justified aggregate]
    E --> V[Verification status]
```

A pipeline should map `source_object_ref` to outputs/partitions/indexes sufficiently to process exact records. If data lineage does not exist, record a **coverage gap** and create a remediation plan rather than assuming downstream deletion simply because the ID is missing from a catalog.

### 18.3. Derived Data Does Not Automatically Disappear When Source Is Deleted

For example, a model computes `customer_delay_score`, storing outputs in a Feature Store. Deleting the raw address at the source may not alter the score or model artifact. Determine:

- Does the output contain/represent personal information or remain linkable?
- Is deletion/recomputation of the output required?
- Is the score still used for a valid current purpose?
- What copies exist in the feature index, caches, and training/evaluation datasets?
- What must be done with trained models, and what evidence/limitations can be verified?

Do not assume deleting a record from a training set means **the model has forgotten all influence** of that record. If handling model artifacts is required, use a separately reviewed approach; do not promise machine unlearning from SQL `DELETE` alone.

### 18.4. Materialized Aggregates and Small Groups

If weekly delivery counts include only one customer in a group, keeping the aggregate may allow inference. Assess group sizes, filter dimensions, auxiliary data, and linkability before concluding an aggregate requires no subject-level deletion handling.

### 18.5. BI Needs Data Minimization at the Source

Ideally, do not send raw contact details to BI when only shipment counts are needed. Reducing copies at the outset simplifies deletion scope, leaves fewer targets, and lowers data resurrection risk.

## 19. Object Storage, File Exports, and Documents

### 19.1. Exports Have Independent Lifecycles

A `shipping_export.csv` file generated for Carrier A may reside in:

- Primary object storage.
- Versioned object buckets.
- CDN/caches.
- Downloaded laptops.
- Browser Downloads.
- Shared drives or email.
- Partner systems.
- Object store backups.

Deleting a DB row does not automatically delete these copies. Deletion inventory must track **object reference, export purpose, recipient, scope, version, and retention**.

### 19.2. Deleting Versioned Objects

An object store may use **versioning**; deleting a key creates a delete marker while older versions remain. Understand lifecycle policies and authorized version-by-version deletion capabilities. Never record "purged all versions" simply because an API call succeeded for a delete marker.

### 19.3. Do Not Store PII in Object Keys

A key named `customers/email@example.com/exports/raw.csv` can expose the email in logs, metrics, URLs, and bucket listings even after the file is deleted. Use opaque IDs and controlled metadata.

### 19.4. Files Cannot Be Directly Row-Deleted

A CSV contains 500 records, only one of which is eligible for deletion. Deleting the whole file affects 499 valid records; keeping it unchanged retains excess data needing disposition.

Options to review:

- **Rebuild the file** with a filtered projection, a new version, and lifecycle management for the old version.
- Revoke download access to the old file, then delete object versions per policy.
- Stop generating raw exports and switch to recipient-specific APIs.
- If the file is with a recipient, request correction/deletion per agreement and technical capability.
- Design per-record/per-batch encryption/granularity where appropriate from the outset.

### 19.5. Temporary Files and Multipart Uploads

A failed export can still leave behind chunks/multipart uploads, temp files, or worker artifacts. Require cleanup jobs, owners, and retention—not just deleting successful objects after workflow completion.

## 20. Partner Sharing and Deleting Transferred Data

### 20.1. Senders Do Not Have Absolute Control Over Recipients

If Carrier A received a plaintext phone number for delivery, deleting the contact in the Order DB or revoking keys on the sender side **does not delete plaintext copies Carrier A already saved**.

Govern:

- Recipient identity, approved purpose, and permitted fields.
- Contractual/processor responsibilities where applicable.
- Retention and deletion/correction expectations.
- Onward sharing/subprocessors within permitted scope.
- How notices are sent and acknowledgments/evidence received.
- Offboarding when contracts/workflows end.
- Handling unresponsive or unverifiable recipients.

Never assume a partner deleted all data simply because an API returned `202 Accepted`.

### 20.2. Sample Recipient Processing Statuses

| Status | Meaning | What Must Not Be Inferred |
|---|---|---|
| `NOT_REQUIRED` | Target out of scope after review | No copies exist elsewhere |
| `REQUEST_NOT_SENT` | Request not yet sent | Recipient already knows |
| `REQUEST_SENT` | Sent to endpoint/contact | Deleted |
| `ACKNOWLEDGED` | Recipient confirmed receipt | Executed |
| `REPORTED_COMPLETED` | Recipient reported completion | Independent system-wide proof |
| `VERIFIED_TO_DEFINED_STANDARD` | Verified within agreed scope/tests | All backups, downstream, and devices deleted |
| `UNVERIFIED` | Lacks information/verification capability | Can be reported as COMPLETED |
| `EXCEPTION_RETAINED` | Retained for valid reason per policy/contract | May be used for new purposes |

Systems may choose different confidence/evidence tiers based on risk. State the **verification standard**, not just a status name.

### 20.3. Minimizing Shared Data Reduces Deletion Burden

If Carrier A only views the address of an active assigned order via a controlled API instead of downloading a file of all customers, the number of copies to govern and future deletion risks are reduced.

### 20.4. Revoking a Link Does Not Delete Downloaded Files

Revoking a pre-signed URL or permission prevents new downloads, but does not recall already-downloaded files. Manage recipients, endpoint copies, caches, and backups appropriately.

### 20.5. Partner Offboarding and Stop-Processing

Beyond deletion requests, it may be necessary to stop creating new copies, disable integrations, revoke credentials, rotate scoped keys, and check remaining exports. These steps do not replace disposition of already-received copies.

## 21. Backups, Snapshots, DR, and Restore Reconciliation

### 21.1. Why Do Backups Complicate Deletion?

Backups exist to **restore prior state**. If a record is deleted in production after a snapshot, that snapshot can still contain the record when restored.

Some systems can modify/delete individual records in backups; many cannot do so safely or simply. Distinguish **technical capability, backup retention schedules, restore permissions, encryption, and restore-time deletion reapplication**.

### 21.2. Do Not Delete Backups Indiscriminately

Deleting an entire snapshot for one record can destroy recovery capability for millions of records still legitimately retained. Evaluate:

- Which actual deletion requirements apply to backups and how to meet them?
- Which snapshots contain the record?
- Is selective deletion/rewriting feasible?
- Have backup retention and expiry been reviewed?
- How are backups protected via keys/access?
- Is data in use during DR restores/testing?
- Can out-of-purpose access to raw records from backups be prevented?
- Has restore reconciliation been tested?

Do not apply one universal strategy to every backup type.

### 21.3. What Is Restore Reconciliation?

When restoring an older backup, the system must **reapply deletion/correction/access-policy decisions newer than the snapshot** before opening normal serving traffic, if the architecture uses this model.

Example:

```mermaid
flowchart TD
    A[Select authorized backup] --> B[Restore to isolated environment]
    B --> C[Verify keys, integrity and policy versions]
    C --> D[Load trusted deletion/correction registry]
    D --> E[Reapply tombstones and retention decisions]
    E --> F[Rebuild caches/indexes/derived targets]
    F --> G[Verify target absence and access policy]
    G --> H{Verification PASS?}
    H -->|No| I[Keep isolated / remediate]
    H -->|Yes| J[Approve service re-entry]
    J --> K[Audit restore scope, gaps, owner]
```

### 21.4. The Deletion Registry Also Needs Durable Recovery

If only the primary DB is backed up **without a reliable copy of newer deletion decisions/tombstones**, a restore may not know which records were deleted. The registry needs protection, access control, appropriate recovery, versioning, and retention commensurate with the replay/backup horizon.

### 21.5. Do Not Open Access Before Reconciliation

A snapshot restored in DR may contain deleted records, revoked roles, or old configs. Opening traffic immediately lets users read data no longer permitted to be kept/displayed. Enforce **isolated restore, integrity/version checks, and policy reconciliation** before serving per approved criteria.

### 21.6. Backup Immutability and Obligations

Immutable backups protect against tampering/unauthorized deletion, but create practical limits on selective deletion. Require appropriate governance and handling—never claim "immutable means all deletion obligations are waived" or "snapshots must be deleted immediately" without evaluating context.

### 21.7. Backup Deletion Evidence Must Be Truthful

You can record:

```text
Primary DB: verified absent
Search/cache: verified within defined controls
Backup snapshots: pending natural expiry per approved policy
DR restore: reconciliation runbook tested on synthetic fixture
Vendor copies: reported completed, not independently verified
```

This **describes the scope**; it does not claim all snapshots have been erased.

## 22. Cryptographic Erasure and Key Scope

### 22.1. The Idea of Crypto-Erasure

When data exists only as **properly algorithm-encrypted ciphertext** and the **sole key needed to decrypt it** is irreversibly destroyed, the data can become unreadable under defined assumptions. This is a useful technique, but conditions must be carefully evaluated.

### 22.2. Conditions to Review

- Data was properly encrypted with appropriate authenticated encryption.
- The key is scoped **to the exact object intended for deletion**.
- No plaintext keys remain in application memory/caches/dumps, secret stores, logs, or backups.
- No other key material/recovery material can decrypt it.
- No plaintext copies remain in file exports, caches, events, logs, vendors, or tests.
- Evidence confirms key destruction/disabling per actual KMS/HSM semantics.
- Snapshots, replicas, and other key versions are accounted for.
- Valid data of other objects is not affected.

### 22.3. When a KEK Is Shared, Do Not Destroy It to Delete One Record

For instance, one KEK wraps DEKs for 10,000 objects. Destroying that KEK renders **all** of them undecryptable, not just the target object.

If selective erasure is needed, design appropriate key hierarchy/DEK granularity and **key copy evidence** from the beginning. "Deleting the object's wrapped DEK" can help, but does not prove no wrapped DEKs remain in backups or plaintext DEKs elsewhere.

### 22.4. Revoke/Rotate Differ from Destroy

| Action | Primary Effect | What It Does Not Guarantee |
|---|---|---|
| Revoke IAM grant | Reduces permission to call KMS | Keys/ciphertext no longer exist |
| Disable key | Stops crypto operations in scope | No key backups/copies exist |
| Rotate KEK | Uses new key for wrapping/new encryption or migration | Old copies can no longer be decrypted |
| Rewrap DEK | Re-wraps DEK with new KEK | Exposed DEK is revoked |
| Re-encrypt with new DEK | Creates new ciphertext for still-needed data | Deletes previously exfiltrated plaintext copies |
| Destroy key material | Removes decryption capability if key is sole copy | All data copies have been deleted |

### 22.5. Encryption at Rest Does Not Resolve Transferred Plaintext

A CSV downloaded in plaintext by a partner will not disappear when the source key is destroyed. **Sharing/recipient lifecycle** management outside KMS is required.

### 22.6. Do Not Use Crypto-Erasure Instead of Data Minimization

If raw exports are never created and contacts are never logged in the first place, deletion has far fewer targets. Cryptography protects ciphertext that must be kept; it **does not legitimize unnecessary collection and sharing**.

## 23. Test Data, Staging, and Copies in Development Pipelines

### 23.1. Production Snapshots Copied to Test Are Copies

A team might spin up staging from a production backup to debug. When a user requests deletion in prod, the staging dump may still contain raw contacts. Production-derived copies require inventory, authorization, retention, and cleanup.

**Prefer synthetic data** for testing. If a real data sample is genuinely required under an approved process, enforce minimal scope, re-identification assessment, permissions, appropriate masking/pseudonymization, retention, and deletion propagation.

### 23.2. Fixtures Are Not Anonymous by Default

Replacing three characters of an email or hashing a phone number does not prove anonymization. Test fixtures may retain order IDs, timestamps, and addresses that remain linkable. Review datasets rather than relying on the name `anonymized_test_copy`.

### 23.3. Deletion Tests Do Not Use Real Data by Default

Use fake identifiers, synthetic records, and simulated sources/targets:

```json
{
  "tenant_ref": "TENANT-TEST-A",
  "object_ref": "ADDR-TEST-007",
  "recipient_phone": "0000000000",
  "delivery_address": "Synthetic Test Address",
  "classification_ref": "CONFIDENTIAL_TEST",
  "retention_policy_ref": "synthetic-policy"
}
```

These values are not real phone numbers or active addresses. The goal is to test **flow, authorization, propagation, and audit minimization**.

### 23.4. Create Dedicated Test Deletion Markers

A synthetic marker can appear in fake caches/search/exports before running deletion. Then verify the marker is no longer returned on supported read paths. Never write real markers into production logs, external telemetry, or uncontrolled test stores.

### 23.5. Test Cleanup Is Test Artifact Lifecycle

Temporary DBs, object stores, KMS test keys, snapshots, CI logs, test reports, and fixtures may contain synthetic or production-derived data. Enforce cleanup/TTL and access controls—do not treat test environments as outside the data inventory.

## 24. Audit, Telemetry, and Confirming Completion Levels

### 24.1. Deletion Audit Is Not a Copy of the Payload

A deletion event may record:

```json
{
  "event_ref": "AUD-TEST-DEL-001",
  "job_ref": "DEL-TEST-009",
  "event_type": "DELETION_SOURCE_COMMITTED",
  "asset_ref": "orders.shipping_address",
  "tenant_ref": "TENANT-TEST-A",
  "object_ref": "ADDR-TEST-007",
  "scope_ref": "shipping-contact-only",
  "trigger_type": "RETENTION_ELIGIBLE",
  "policy_ref": "shipping-address-retention-v3",
  "actor_role_ref": "deletion-worker",
  "authorization_decision": "PERMIT",
  "execution_outcome": "COMMITTED",
  "occurred_at": "2026-11-30T08:45:00Z"
}
```

All references are hypothetical. `object_ref` may be linkable, so the audit store still needs access/retention controls. Avoid logging raw addresses, phone numbers, DEKs, full SQL bind params, or file evidence in the same event.

### 24.2. Four Distinct Levels of "Deleted"

| Level | Valid Claim When Evidenced | Do Not Over-Infer |
|---|---|---|
| **Decision verified** | Job has valid scope and eligibility | Data has been deleted |
| **Source execution verified** | Source row/field absent per readback and commit status | Caches/vendors/backups handled |
| **Target propagation verified** | Listed targets acknowledged/verified to standard | Every unknown copy vanished |
| **Closure reviewed** | Policy completion criteria met, gaps documented | Completely unrecoverable in every environment |

### 24.3. Where Does Evidence Come From?

- Transaction outcome + affected row/version.
- Post-delete query/readback scoped by tenant/object.
- Target acks and verification queries.
- Cache/search invalidation tests.
- Data lineage / copy inventory.
- Restore reconciliation evidence.
- Vendor responses/acknowledgments within contractual scope.
- Audit/approval policy versions.
- Never use raw payloads as default criteria.

### 24.4. When Evidence Is Missing

Record `UNKNOWN`, `UNVERIFIED`, `PARTIAL`, or `EXCEPTION_RETAINED` with an owner. Do not force `COMPLETED` to close a ticket when a target lacks an API, returns errors, or has no verification record.

### 24.5. Metrics Must Avoid High Cardinality and PII

Example metrics:

```text
deletion_jobs_total{asset="shipping_address",outcome="completed"} 1
deletion_targets_pending{target_class="search_index"} 3
deletion_restore_reconciliation_failures_total{environment="dr"} 0
```

Never put emails, phone numbers, customer IDs, or full object paths in metric labels; dimensions and small groups also require linkability review.

### 24.6. When Is Human Review Needed?

Cases warranting review include: very large bulk deletes, hold conflicts, cross-tenant deletions, deletion of financial evidence, crypto-erasure of shared keys, unresponsive data vendors, restore inconsistencies, or severe risk from false deletion.

Not every single-row deletion needs manual approval; workflows should be proportional to risk.

## 25. Partial Failures, Incidents, and Recovery Plans

### 25.1. Distinguishing Delete Failure vs. Wrong Deletion

**Delete failure:** a target was not processed or could not be verified. Can be retried/remediated under the approved scope.

**Wrong deletion:** mistakenly deleted a record still legitimately needed or outside authorization. Requires an incident workflow, controlled recovery if appropriate, impact assessment, and control fixes.

**Incomplete deletion:** source deleted, but raw copies persist downstream.

**Data resurrection:** deleted data returns via replay/restore/sync.

Each form requires a different response.

### 25.2. Illustrative Failure Timeline

```text
08:00 Deletion eligible and job approved
08:01 Source row deleted, outbox event committed
08:02 Search invalidation success
08:03 Cache invalidation timed out
08:04 Warehouse consumer offline
08:05 Vendor request acknowledged (not yet executed)
08:06 Job status PARTIAL; user sees processing/pending
08:10 Cache retried and verified
Later Warehouse verified; vendor still unverified
Final closure requires criteria review and documented gaps
```

Do not record "deleted everywhere at 08:01" when only the source DB finished.

### 25.3. Safe Retries

- Preserve `job_ref` and scope/policy version.
- Re-evaluate if hold/purpose/state changed.
- Idempotent target deletion; avoid out-of-scope cascades.
- Deduplicated/monotonic tombstones.
- Backoff and rate limiting.
- Deadlines/owners for pending items.
- No raw payload logging.
- Do not skip verification when a target returns success.

### 25.4. When Wrongful Deletion Occurs

A restore action must be **decided per policy**; do not grab a backup containing many previously deleted records and restore them publicly. Actions may include:

1. Scoping the erroneously deleted records and versions.
2. Pausing automation that could cause further impact.
3. Identifying valid backup/recovery sources.
4. Restoring in an isolated zone and filtering exact records if approved.
5. Reconciling other deletion/correction states.
6. Verifying permissions/tenant/purpose of restored data.
7. Auditing the event and residual risk.
8. Implementing measures to reduce recurrence.

Do not treat "undelete" as always allowed for data that already met a valid deletion request.

### 25.5. When Deleting Due to a Leakage Incident

If data spread into logs, vendors, or external accounts, deleting at the source does not recall copied data. Coordinate **containment, access revocation, contextual notification/response, controlled evidence preservation, and downstream remediation**—do not declare the issue resolved just because `DELETE` succeeded.

## 26. Threat Modeling and Risk Register for Delete record

### 26.1. Scenarios to Review

| ID | Risk | Potential Weakness | Control to Verify |
|---|---|---|---|
| `D-01` | Delete tenant B record from tenant A | ID-only lookup, missing tenant/object auth | Verified tenant + object ownership |
| `D-02` | Full-table delete due to missing WHERE | Unguarded bulk job | Approved target set, row limits, dry-run |
| `D-03` | Client bypasses legal hold | Trusts `ignore_hold=true` | Authoritative hold registry |
| `D-04` | Delete data still needed for transaction | Ignores lifecycle/purpose | Eligibility policy + business state |
| `D-05` | Retain whole record because one field is needed | Retention not split by field | Field-level minimization, separate assets |
| `D-06` | Soft-deleted but API still returns row | Query missing filter/auth | Read-path policy tests |
| `D-07` | Cascade deletes payment evidence | Incorrect FK/ORM ownership | Dependency review + transaction tests |
| `D-08` | Retry deletes new object with same reference | Missing version guard | Optimistic locking and opaque IDs |
| `D-09` | Race between delete and update | Stale precondition | Transaction-time validation |
| `D-10` | Consumer replays old event | Missing tombstone/version watermark | Monotonic delete version + reconciliation |
| `D-11` | CDC delete carries full before-image | Payload overcollection | CDC contract review + topic ACLs |
| `D-12` | DLQ retains old raw events | Missing retention | DLQ cleanup, minimal event metadata |
| `D-13` | Cache retains phone after DB delete | Invalidation failed | Cache verification + fail-safe reads |
| `D-14` | Search index recreates record | Rebuilt from old snapshot | Replay/deletion reconciliation |
| `D-15` | BI warehouse retains raw contact | Insufficient copy inventory | Lineage + deletion propagation |
| `D-16` | Derived score remains linkable to subject | Only source row deleted | Derived data review/recomputation |
| `D-17` | Vendor still holds CSV | No partner lifecycle | Recipient request + evidence + exception |
| `D-18` | Pre-signed link revoked but file remains | Confuses revoke with delete | Object version/copy inventory |
| `D-19` | Backup restore resurrects record | Deletion ledger not applied | Isolated restore + reconciliation |
| `D-20` | Shared KEK destroyed to delete one record | Inappropriate key granularity | Crypto-erasure scope impact review |
| `D-21` | Deletion audit stores full oldValue | Evidence overcollection | Metadata-only audit + access review |
| `D-22` | API returns 204 while downstream pending | Ambiguous outcome semantics | Job status + target states |
| `D-23` | Wrong person's subject mapping deleted | Inaccurate identity linkage | Verified subject/object mapping |
| `D-24` | Multi-subject record deleted without authority | Scope ignores shared ownership | Multi-subject policy review |
| `D-25` | Staging copy holds prod-deleted data | Production-derived test data | Synthetic/default test isolation |
| `D-26` | Job loads wrong policy version | Registry drift | Versioned eligibility + reconcile |
| `D-27` | Key ref deleted without destroying key | Confuses metadata with crypto-erasure | KMS/key evidence and copy check |
| `D-28` | Job closed despite unresponsive vendor | No pending/unknown state | Evidence-based closure criteria |
| `D-29` | Erroneous deletion causes outage | No dependency analysis | Dry-run, FK tests, safe recovery plan |
| `D-30` | Lawfully deleted data mistakenly restored | Restore not filtered by ledger | Controlled restore and audit |
| `D-31` | Logs/metrics copy data during deletion | Raw object serialization | Structured safe logging |
| `D-32` | Tombstone kept indefinitely as PII | Unbounded metadata lifecycle | Pseudonymous refs/retention review |

This is a **sample threat model**, not a finding of vulnerabilities in any real system. Each risk requires an owner, contextual likelihood/impact, and verification evidence.

### 26.2. Illustrative Risk Register YAML

```yaml
risk_ref: DEL-TEST-RISK-017
scope:
  environment: production_example
  asset_ref: orders.shipping_address
  tenant_scope: verified_per_tenant
  data_categories:
    - delivery_contact
    - delivery_address
scenario:
  trigger: retention_eligible_deletion
  source_action: hard_delete
  downstream_target: search_index
  risk: stale_search_document_retains_contact_data
  trust_boundary: source_db_to_search_index
assumptions:
  - source_delete_is_atomic_with_outbox_marker
  - search_consumer_may_process_events_out_of_order
assessment:
  likelihood: needs_contextual_review
  impact: potentially_high
controls:
  preventive:
    - server_side_tenant_object_authorization
    - versioned_tombstone
    - read_path_deleted_state_filter
  detective:
    - post_delete_search_query_check
    - target_acknowledgment_monitor
  corrective:
    - idempotent_search_purge
    - controlled_reconciliation
evidence:
  test_ref: synthetic-delete-replay-case
  verification_state: NOT_YET_VERIFIED
  reviewed_policy_version: 3
owners:
  business: logistics
  technical: data_platform
  security: application_security
review_triggers:
  - schema_change
  - index_rebuild
  - retention_policy_change
  - backup_restore
  - new_downstream_consumer
```

This sample is not a deployed policy and does not verify real risk. `NOT_YET_VERIFIED` must be retained until test/runtime evidence exists; do not change it to `PASS` simply because YAML was written.

## 27. Phased Implementation of a Deletion Workflow

### 27.1. Phase 0 — Data Map and Scope

- Inventory assets and data categories.
- Establish record/object/subject/tenant mappings.
- List copies and recipients.
- Identify purposes, retention triggers, holds, and exceptions.
- Identify DB FKs, versioning, audit, CDC/outbox, and replay horizons.
- Assign an owner per target.
- Explicitly document where direct deletion permissions/capabilities do not exist.

**Do not start by writing a `DELETE FROM table` job** before knowing copies and business dependencies.

### 27.2. Phase 1 — Policy/Decision Design

- Define eligibility rules by asset/field/purpose.
- Define authority for requesters/retention workers.
- Design hold/review/exception handling.
- Define conditional `PENDING/DEFERRED/PARTIAL/COMPLETED` states.
- Design minimal responses avoiding record existence disclosure.
- Review retention policy versions and permissions when scope changes.

### 27.3. Phase 2 — Guarded Source Deletion

- API/service authenticates actor and target.
- Use transactions/unique constraints and version checks.
- Review FKs/cascades and record relationships.
- Do not log full `oldValue`.
- Persist deletion job and marker per contract.
- Test mass-delete guards, `404`/`409`/`412` semantics, and retries.

### 27.4. Phase 3 — Propagation and Reconciliation

- Emit versioned tombstones via outbox/CDC.
- Consumers delete/invalidate caches, search, and derived raw datasets.
- Handle file/export object versions/retention.
- Execute partner deletion/correction workflows per scope.
- Implement backup restore reconciliation.
- Block replays from resurrecting data.
- Track target statuses/evidence.

### 27.5. Phase 4 — Verification and Review

- Run post-delete read/query tests.
- Distinguish ACK from verified absent.
- Compare target inventory against actual job outcomes.
- Review pending/unknown/exception items and responsible owners.
- Maintain audit metadata with its own retention.
- Report realistically with limitations—do not mark "complete" until criteria are met.

### 27.6. Phase 5 — Maintenance

- Review when adding consumers, tables, indexes, caches, or vendors.
- Test when upgrading DB/CDC/queue/search/backup versions.
- Review schemas/retention/holds.
- Run restore drills in isolated environments.
- Monitor deletion job backlogs and duplicate/out-of-order events.
- Clean up historical raw copies discovered later.
- Update deletion maps when source export contracts change.

```mermaid
flowchart LR
    A[Inventory + purpose/hold review] --> B[Design scope and authorization]
    B --> C[Guarded source deletion]
    C --> D[Versioned outbox / tombstones]
    D --> E[Downstream target remediation]
    E --> F[Verification + closure review]
    F --> G[Monitoring, restore drills, new sources]
    G --> A
```

### 27.7. Practical Definition of Done

Do not use "HTTP returned 204" as a criterion. A DoD requires:

- Verified identity and target scope.
- Eligibility/holds matching policy version.
- Source action commit/absence verified.
- All required targets listed in inventory.
- Target statuses backed by evidence or explicit pending/exception notes.
- Replay, restore, and backups governed per approved plan.
- No raw copies created via audits, errors, or retries.
- Defined owners, metrics, risk acceptance, and reviews.

## 28. Case Study: Deleting an Old Shipping Address Across a Multi-Service System

### 28.1. Hypothetical Context

A commerce platform has:

- **Order Service** storing orders and transaction states.
- **Shipping Address Service** storing recipient name, phone number, and delivery address.
- **Support Service** managing cases.
- **Carrier Adapter** sending required fields to the delivery partner.
- **Cache/Search** serving queries.
- **Outbox/Kafka** transporting `AddressUpdated` and `AddressDeleted`.
- **BI Platform** aggregating order counts alongside an old raw dataset.
- **Object Storage** storing CSV exports.
- **Logs/APM/Backups/DR/Staging** creating copies.
- **Deletion Orchestrator** accepting requests and governing states.

A customer requests deletion of **old address `ADDR-TEST-007`**, no longer used for any active shipment. All test IDs here are **simulated**.

### 28.2. Flaws in the Initial Design

1. UI calls `DELETE /addresses/ADDR-TEST-007` and immediately gets `204`.
2. Repository only sets `is_deleted = true`, with no hard deletion policy.
3. Admin/export APIs fail to filter `is_deleted`.
4. Cache retains a DTO containing address/phone.
5. Search index holds a document with full address.
6. Kafka topic `AddressUpdated` retains raw history.
7. BI event consumer uses replay to restore contacts from the topic.
8. A CSV was previously downloaded by Carrier A.
9. Backup snapshots still contain the record.
10. A staging database was cloned from a production snapshot.
11. Logs contain `Deleted address=<raw address>`.
12. Audit only records `DELETE_SUCCESS`, with no target inventory.

Result: the UI stops displaying the address, but the system **cannot truthfully report that all related data has been handled**.

### 28.3. Step 1 — Verify Identity, Record, and Purpose

- Caller is authenticated with an account authorized for `ADDR-TEST-007`.
- Server resolves tenant/object relationship, without trusting client-sent tenant values.
- Address is not currently needed for an incomplete shipment.
- Review retention/hold on the record/fields and linkage to transaction evidence.
- Determine data to delete: phone/address fields, associated search/caches/raw copies; do not automatically delete payment references that still have a valid purpose.
- Capture record version to prevent races.

### 28.4. Step 2 — Eligibility Decision

Assume policy review shows **the old address is eligible for deletion** in source/contact assets, while order transaction refs continue on their separate schedule. Approved job:

```yaml
job_ref: DEL-TEST-009
scope:
  tenant_ref: TENANT-TEST-A
  asset_ref: orders.shipping_address
  object_ref: ADDR-TEST-007
  fields:
    - recipient_phone
    - delivery_address
  related_data:
    - cache_projection
    - search_document
    - raw_export_versions_where_present
policy:
  retention_ref: approved-shipping-retention-v3
  decision: DELETE_APPROVED
  hold_ref: none_verified_for_scope
  version: 3
state: APPROVED
expected_actions:
  - guarded_source_delete
  - publish_tombstone
  - downstream_reconciliation
  - recipient_review
  - restore_policy_review
```

This is a business description only, not real job-engine syntax; `hold_ref` must come from a trusted registry.

### 28.5. Step 3 — Source Transaction

- Verify `row_version` still matches.
- Delete/remove contact row/fields within exact scope.
- Write versioned tombstone/outbox in the same transaction.
- Do not log raw `oldValue`.
- Do not automatically delete Order/Payment transaction records outside the decision.

### 28.6. Step 4 — Downstream Propagation

| Target | Action | Verification |
|---|---|---|
| Source Address DB | Delete exact record/fields | Readback returns no record in scope |
| Cache | Invalidate all scoped keys | Cached API does not return old address |
| Search index | Remove matching document/fields | Search queries no longer display it |
| Kafka consumer | Apply tombstone/watermark | Replaying old events does not resurrect it |
| BI raw | Delete/migrate subject-linked rows | Target count/status evidence recorded |
| BI aggregate | Review linkability and necessity | Decision on whether data remains valid |
| Object export | Identify files/versions containing address | Delete/rebuild per scope and retention |
| Carrier A | Scoped request/acknowledgment | Do not confuse ACK with independent verification |
| Logs/APM | Review historical raw content | Remediation/retention per policy |
| Backup/DR | Snapshot policy, restore reconciliation | Synthetic restore drill and ledger |
| Staging | Review production-derived copies | Deletion/cleanup; prefer synthetic fixtures |

### 28.7. Step 5 — Preventing Data Resurrection

A Search Reindex job starts from an old snapshot. Without reading the deletion ledger or tombstones, it can re-ingest the newly deleted address. The workflow must enforce `deletion_version` and policy reconciliation before allowing the index/query path to serve.

### 28.8. Step 6 — Truthful Reporting

Suppose source/cache/search/BI raw are verified, while Carrier A has not yet provided evidence and backup snapshots remain under reviewed policy. Do not write `DELETED_EVERYWHERE`.

An internal status response:

```text
Deletion Job: DEL-TEST-009
Source scope: verified completed
Cache and search: verified completed
Raw analytics: verified completed
Partner: request acknowledged; execution not independently verified
Backup: remains under reviewed retention, restore reconciliation tested
Other copies: historical log scan pending
Overall: PARTIAL / awaiting defined closure criteria
Owner: data protection + logistics
No raw address/phone stored in deletion audit
```

This sample illustrates **truthful phrasing** and hypothetical statuses, not production data.

### 28.9. Improvements at Create Data Stage

- Do not emit raw addresses into general event topics.
- Have BI consume aggregates instead of raw contacts.
- Export by assigned carrier/field/row rather than generating all-customer CSVs.
- Prevent logging full DTOs.
- Use synthetic test data instead of production dumps.
- Separate contacts from transaction evidence with independent retention.
- Maintain a data map and deletion job registry from design time.

Reducing copies **before data is created and shared** makes subsequent deletion simpler, more reliable, and less expensive.

## 29. Delete record Test Matrix

A good test suite must verify **accurate scope, accurate authorization, accurate policy, accurate target outcomes**, and **no accidental creation of new copies**.

### 29.1. API, Authorization, and Database

| Test | Scenario | Expected Outcome |
|---|---|---|
| **DR-01** | Actor deletes record in own tenant under valid policy | Job scope accurate, source deleted per contract |
| **DR-02** | Tenant A requests deletion of Tenant B's object | Blocked, unauthorized object not disclosed |
| **DR-03** | Caller has read-only permission | Deletion denied |
| **DR-04** | Subject ownership cannot be proven | Not executed, review requested |
| **DR-05** | Client sends `force_delete=true` | Does not bypass eligibility |
| **DR-06** | Client sends `ignore_hold=true` | Does not bypass authoritative hold |
| **DR-07** | Record serves an active shipment | Deferred/partial per policy |
| **DR-08** | Contact purpose ended but payment ref still needed | Only in-scope fields deleted |
| **DR-09** | Record has multi-subject relationship | Does not cascade-delete out of scope |
| **DR-10** | Client sends `object_ref=*` | Mass delete not executed |
| **DR-11** | SQL DELETE missing WHERE in code review/test | Caught by guards/build checks |
| **DR-12** | FK shared reference | Linked business evidence not deleted by mistake |
| **DR-13** | Unexpected affected row count | Does not auto-report SUCCESS |
| **DR-14** | Row version changed after approval | Conflict/revalidation; newer record not deleted |
| **DR-15** | DB transaction rollback | Source deletion not recorded as complete |
| **DR-16** | Client timeout after commit | Idempotent retry, no duplicate effects |
| **DR-17** | Same job key with different scope | Conflict/review rather than returning old job |
| **DR-18** | Source row already absent for exact job/scope | Idempotent status with evidence |
| **DR-19** | Source returns 404 due to wrong tenant | Deletion not marked complete |
| **DR-20** | Hold released for exact scope | Reassess eligibility before executing |

### 29.2. Events, Cache, Search, and Derived Data

| Test | Scenario | Expected Outcome |
|---|---|---|
| **DR-21** | Source delete commits, outbox publisher fails | Event stays pending / controlled retry |
| **DR-22** | Delete event delivered twice | Consumer idempotent |
| **DR-23** | `UPDATE v4` arrives after `DELETE v5` | Data not resurrected |
| **DR-24** | Tombstone expires too early, old event replayed | Test detects resurrection risk |
| **DR-25** | CDC delete has full contact before-image | Inspect/remove out-of-contract raw payload |
| **DR-26** | DLQ contains old raw event | Appropriate lifecycle handling |
| **DR-27** | Cache hit after DB delete | Plaintext not returned from cache |
| **DR-28** | Cache invalidation fails | Job PARTIAL, retry/guarded read |
| **DR-29** | Search index replica still holds document | Query/target verification does not falsely PASS |
| **DR-30** | Search rebuilt from old snapshot | Deletion ledger reconciled |
| **DR-31** | Materialized view contains phone/address | Propagated per exact scope |
| **DR-32** | BI raw dataset stores subject-linked data | Targeted deletion/verification |
| **DR-33** | Small-group aggregate remains linkable | Reviewed prior to retention |
| **DR-34** | Feature store holds subject outputs | Deleted/recomputed per policy |
| **DR-35** | ML training dataset copied row | Inventoried/decided, not just DB delete |
| **DR-36** | Event archive replayed after account closure | Out-of-purpose data not recreated |
| **DR-37** | New consumer subscribed to topic | Does not gain read access to raw deleted content |
| **DR-38** | Request to recreate old object ID | Does not bypass tombstone/authorization |
| **DR-39** | Consumer acks without deleting data | Verification distinguishes ACK from done |
| **DR-40** | Target unavailable long-term | PARTIAL/UNKNOWN, owner and alert |

### 29.3. Files, Vendors, Backups, and Privacy

| Test | Scenario | Expected Outcome |
|---|---|---|
| **DR-41** | Versioned object key deleted | Versions/markers checked, no false purge claim |
| **DR-42** | CSV contains one deletable record | Object rebuilt/deleted per scope without harming others |
| **DR-43** | Export link revoked while file already downloaded | Downstream copy still accounted for |
| **DR-44** | Carrier receives deletion request | Recorded as ACK only, not auto-VERIFIED |
| **DR-45** | Carrier unresponsive | Target UNVERIFIED and escalated |
| **DR-46** | Partner offboarding | Stop new transfers and handle old copies |
| **DR-47** | Backup contains deleted record | Policy/retention and restore reconciliation correct |
| **DR-48** | DR restores old snapshot | Record not exposed to served state after reconciliation |
| **DR-49** | Deletion ledger fails to restore | Drill fails/alerts, old data not opened |
| **DR-50** | Crypto-erasure attempts to destroy shared KEK | Impact guard blocks out-of-scope destruction |
| **DR-51** | Only key reference deleted | Crypto-erasure not marked completed |
| **DR-52** | Key destroyed while vendor holds plaintext | Complete deletion not claimed |
| **DR-53** | Deletion event log records full phone | Privacy test detects and remediates |
| **DR-54** | Audit store has subject ID mapping | Access/retention checked |
| **DR-55** | Staging restores old production dump | Production-derived copy deleted/controlled |
| **DR-56** | Test fixture has "lightly masked" real data | Re-identification reviewed; synthetic preferred |
| **DR-57** | Metric label contains email/sensitive object key | Out-of-contract labels prevented |
| **DR-58** | Job reported COMPLETED while targets pending | Status verification test fails |
| **DR-59** | User deletes accidentally and requests restore | Controlled restore only per policy |
| **DR-60** | Deletion bug during data leak incident | Containment/copy remediation applied, not just source delete |

### 29.4. Distinguishing Test Types

- **Unit tests:** eligibility/state transitions, FK scope, tenant/role guards, idempotency.
- **Integration tests:** transactions/outbox/CDC, caches, search, object store.
- **Contract tests:** event/tombstone schemas, recipient identity, ACK semantics.
- **Security tests:** cross-tenant/subject, mass-delete, IAM, hold bypass.
- **Lifecycle tests:** triggers/retention, key scope, replay/restore, copy inventory.
- **Privacy tests:** synthetic markers not logged or placed into audits and metrics.
- **Operational tests:** backlogs, retries, partial failures, rollback/DR drills.
- **Verification tests:** expected target absence and status consistency.

### 29.5. Tests Must Not Check HTTP Status Alone

A `DELETE 204` can happen when the controller only updates `is_deleted`, while caches/search and vendors remain untouched. Test **post-delete visibility, internal target outcomes, tombstones/replay, object copies, backup strategy, and evidence**.

## 30. Hands-On Exercise: Designing Delete record for a Spring Boot Application

**Problem Statement:** A multi-tenant SaaS platform manages shipments, delivery contacts, reconciliation, and support. Data is stored in PostgreSQL, Redis, a search engine, Kafka, object storage, and a cloud data warehouse. Approved carriers receive export files. Production creates backups/DR, and staging previously used production snapshots. Currently, `DELETE /addresses/{id}` only sets `deleted=true` and always returns `204`.

### 30.1. Tasks

1. Write the **deletion purpose and scope** when a customer wants to remove an old address.
2. Build a **data inventory/copy graph** for source, cache, search, queues/DLQ, warehouse, exports, logs, staging, backups, and vendors.
3. Classify raw contacts, transaction evidence, derived metrics, audit/tombstones, and test data.
4. Design a **scope model** covering tenant, subject, object, field, purpose, version, and retention policy.
5. Build an **eligibility matrix**: active shipment, completed shipment, payment evidence, support case, legal hold.
6. Design an API accepting requests and returning job statuses, distinguishing `202` from final completion.
7. Write request/response DTOs that do not accept `force_delete` or `ignore_hold` from callers.
8. Write guarded SQL `DELETE WHERE tenant AND object AND version` or justified field-level updates.
9. Design transactions and unique constraints for idempotency, duplicate requests, and concurrent updates.
10. Draw a state machine with `DEFERRED`, `PARTIAL`, and `VERIFIED`/`COMPLETED` under clear criteria.
11. Design tombstone/outbox event metadata without phone numbers or addresses.
12. Design a consumer blocking out-of-order `UPDATE` arriving after `DELETE`.
13. Design invalidation and verification for Redis/search.
14. Design how to remove records from raw warehouse, derived outputs, and small-cell aggregates.
15. Propose handling for a CSV export containing 100 records where only one record is eligible for deletion.
16. Design recipient/vendor requests and statuses that do not confuse `ACK` with `VERIFIED`.
17. Design a backup/DR strategy, restore reconciliation, and conditions for reopening service.
18. Analyze why deleting a wrapped DEK/KEK does or does not meet crypto-erasure conditions.
19. Design deletion audit metadata, the lifecycle of audits/tombstones themselves, and privacy controls.
20. Write at least 20 tests including cross-tenant, hold bypass, retries, partial failures, replay, DR restore, and raw logging.
21. Propose metrics: target lag, source success, partial jobs, restore findings, unknown copies.
22. Design how to respond to requests when a record is still validly retained for another purpose.
23. Provide a runbook for mistakenly deleting data needed for delivery and for an uncooperative vendor.
24. State owners, verified evidence, pending gaps, and residual risk.
25. Propose changes in **Create/Share data** so future deletions have fewer targets.

### 30.2. Sample Approach

```text
REQUEST:
  Actor authenticated, tenant/object ownership verified
  Deletion scope is one old shipping address and its copies

POLICY:
  Retention/hold/purpose eligibility reviewed
  Active shipment dependency checked
  Payment transaction evidence handled separately

SOURCE:
  Guarded transaction with version check
  No full oldValue logs
  Tombstone + outbox event in same DB transaction

DOWNSTREAM:
  Cache/search invalidation
  Raw warehouse delete/reconcile
  File export versions and vendor request review
  Prevent CDC/event replay resurrection

RECOVERY:
  DR restore isolated
  Deletion/correction ledger replayed
  Policies revalidated before serving

EVIDENCE:
  Source commit + post-delete read
  Target-specific status/evidence
  Unknown/vendor/backup limits named explicitly

OUTCOME:
  COMPLETED only when defined closure criteria met
  PARTIAL when required target is unverified
  Never claim deletion of every unknown physical copy
```

### 30.3. Given/When/Then Test Case Example

```text
Given:
  Tenant A owns ADDR-TEST-007 and policy permits deletion.
  Redis/search/warehouse contain synthetic contact for that object.
  A delayed AddressUpdated(v4) and AddressDeleted(v5) exist.
  A DR snapshot predates the deletion.
When:
  Authorized actor requests deletion and job completes source stage.
  Downstream consumers receive deletion v5 and then late update v4.
  Disaster recovery test restores the old snapshot in isolation.
Then:
  Source row is absent for verified tenant and object.
  Late v4 cannot recreate the object.
  Cache/search/warehouse do not return the synthetic marker.
  Restore reconciliation prevents the old object being served.
  Vendor evidence remains pending until received and reviewed.
  Audit contains refs/status/policy version, not raw address/phone.
  Job state accurately reflects verified and unverified targets.
```

### 30.4. Sample Learning Verification Report

```text
Module: Data deletion / Delete record
Asset: orders.shipping_address
Scope: tenant-scoped address record deletion
Policy version: 3

Verified in synthetic test:
  Object/tenant authorization
  Guarded source deletion
  Versioned tombstone and outbox
  Cache/search negative read after deletion
  Out-of-order event does not resurrect record
  Audit logs do not include synthetic contact payload

Pending:
  Warehouse backfill/replay full coverage
  Vendor acknowledgment and execution verification
  Backup restoration across older snapshot versions
  Historical raw logs and staging-copy inventory

Limitations:
  "Source deleted" does not mean every copy was destroyed
  Snapshot expiry and crypto-erasure need separate evidence
  No claim of universal legal compliance

Owners:
  Data Owner, Application Security, Platform,
  Data Governance, DR, Vendor Relations
```

This is an **exercise template**, not a description of a real production run.

## 31. Common Mistakes

| Mistake | Why Incorrect or Dangerous | Remediation Direction |
|---|---|---|
| "Deleting 1 row means data vanished everywhere." | Caches/indexes/exports/backups/vendors remain | Copy inventory + per-target verification |
| "Soft delete is complete deletion." | Plaintext and SQL paths still remain | Appropriate hard deletion/retention transition |
| "Setting `deleted_at` requires no further work." | Copies remain unhandled | Tombstones, downstream lifecycle |
| "`204` means system-wide completion." | Downstream may be asynchronous | Accurate job states and `202`/statuses |
| "Any user with view access may delete." | Delete is a separate permission | Object/tenant delete authorization |
| "Using email in WHERE is enough." | Emails can be shared or changed | Verified object ref + tenant/version |
| "Client sending `ignore_hold` is acceptable." | Lacks authority | Hold registry and eligibility |
| "If one field has retention, keep the whole record." | Retains contacts past purpose | Field-level minimization |
| "Deleting an address should cascade all orders." | Can destroy valid transactions | FK/ownership review |
| "Retries do not affect deletion." | Can delete a newer version by mistake | Idempotency + version guards |
| "Zero target rows equals success." | Could be wrong tenant/404 | Evidence and scope validation |
| "Outbox guarantees exactly-once." | Retries and consumer duplicates still occur | Deduplication and reconciliation |
| "Publishing delete event means done." | Consumer may be offline | Ack + post-delete verification |
| "Keeping tombstones forever is good." | Over-retention of subject-linked metadata | Replay horizon/retention review |
| "Deleting tombstones immediately is good." | Replay can resurrect data | Version watermark and restore policy |
| "CDC DELETE contains no PII." | Before-image may be the full row | Connector/payload review |
| "Cache TTL suffices instead of deletion." | Data remains readable during TTL | Invalidation and read guards |
| "Search DELETE removes all snapshots." | Replicas/segments/index backups remain | Engine-specific verification |
| "Aggregates are definitely anonymous." | Small cells and joins allow inference | Re-identification review |
| "Deleting from training set makes model forget data." | Model artifact may retain influence | Scoped ML review/response |
| "Revoking URL deletes downloaded files." | Recipient still holds plaintext | Vendor/recipient lifecycle |
| "DELETE object key removes all versions." | Versioned buckets retain history | Version/lifecycle handling |
| "Deleting DB row cleans backups automatically." | Old snapshots remain | Retention + restore reconciliation |
| "Immutable backups mean deletion doesn't matter." | Scope/restore obligations still apply | Governance and residual risk |
| "Destroy shared KEK for one user." | Breaks access to thousands of records | Key granularity/impact assessment |
| "Deleting key ref is crypto-erasure." | Key material/copies still exist | Key destruction evidence |
| "Encrypting data eliminates need to delete." | Ciphertext/keys/plaintext copies remain | Purpose and lifecycle |
| "Audit must keep full old data." | Creates new raw copies | Metadata-only evidence |
| "Use superuser to delete fast." | High blast radius/risk | Scoped service identity |
| "No DLP event means no copies exist." | Uninstrumented channels remain | Data map and independent verification |
| "Deleting prod deletes staging automatically." | Out-of-policy dumps remain | Test-data inventory |
| "Vendor returning ACK means they deleted it." | Receipt differs from execution | Contract-based status/evidence |
| "On target error, just close the job." | Gaps go unhandled | PARTIAL/UNKNOWN + escalation |
| "Restoring backup is a safe rollback." | May resurrect other deleted records | Isolated restore and reconciliation |
| "No row means physical bytes are gone." | MVCC/WAL/storage copies remain | Engine/threat-model specific assurance |
| "Deleting data automatically means legal compliance." | Conditions vary by context | Authorized policy/legal review |

## 32. Delete record Implementation Checklist

- [ ] Defined **deletion purpose** and eligibility conditions per policy.
- [ ] Distinguished Delete record from soft delete, masking, archiving, revocation, and crypto-erasure.
- [ ] Inventoried records, fields, tenants, subjects, purposes, and related copies.
- [ ] Scope verified via opaque object ref, tenant, and object-level permissions.
- [ ] Never used email/phone or client-supplied raw IDs as sole authority.
- [ ] Enforced separate `DELETE` permission, never inferred from `READ`.
- [ ] Checked retention triggers, active business purposes, and authoritative holds.
- [ ] Never accepted `force_delete`, `ignore_hold`, or `retention_forever` as client authority.
- [ ] Handled partial field deletion when a record serves multiple purposes.
- [ ] Reviewed multi-subject/shared records and FK dependencies.
- [ ] Implemented a state machine distinguishing received/approved/source deleted/partial/completed.
- [ ] API does not claim global completion from `204`/`202` alone.
- [ ] Transactions enforce row/version guards and verify affected counts.
- [ ] Mass deletions enforce an approved target list, row limits, dry-run, and risk-based review.
- [ ] Implemented idempotency keys, safe retries, and conflict handling.
- [ ] Enforced optimistic locking/concurrency to avoid deleting newer records by mistake.
- [ ] Implemented transactional outbox or equivalent to prevent losing markers after commit.
- [ ] Tombstones/events carry minimal metadata, not full before-images/contacts.
- [ ] Consumers handle duplicates, out-of-order events, and replay against resurrection.
- [ ] Tombstones/ledgers have lifecycles aligned with replay/backup horizons.
- [ ] Cache invalidation is actively verified, not merely event-published.
- [ ] Search/read models no longer return deleted data across supported read paths.
- [ ] Analytics raw/derived/feature/vector stores classified and governed per scope.
- [ ] Aggregates evaluated for linkability before being treated as non-subject-level.
- [ ] Object exports have owners, scope, versions, temp files, and retention.
- [ ] Link revocation is not mistaken for deleting downloaded copies.
- [ ] Recipient/vendor statuses distinguish request/ack/verified/unknown.
- [ ] Backup/snapshot/DR policies and key recovery aligned.
- [ ] Restore reconciliation tested before reopening service.
- [ ] Crypto-erasure not used unless key scope/copies satisfy conditions.
- [ ] Shared KEKs/DEKs not destroyed in ways that harm validly needed records.
- [ ] Logs, APM, SQL bind parameters, and exceptions do not record raw deleted values.
- [ ] Deletion audits store minimal actor/job/policy/target outcomes, not full `oldValue`.
- [ ] Deletion registries, evidence, tombstones, and metrics have IAM, classification, and retention.
- [ ] Customer IDs/phones/emails not used as metric labels or full URLs.
- [ ] Tested cross-tenant, authorization, holds, cascade/FKs, and mass-delete guards.
- [ ] Tested retries, transaction rollbacks, concurrency, and duplicate/out-of-order events.
- [ ] Negative readback tests implemented for caches/search/warehouse and source.
- [ ] Tested object versions, export scope, vendor workflows, and DLQs.
- [ ] Ran DR restore drills with deletion ledger and policy reconciliation.
- [ ] Tests/staging prefer synthetic data rather than copying raw production data.
- [ ] `PARTIAL`/`UNVERIFIED` statuses used when evidence is insufficient.
- [ ] Incident runbooks exist for erroneous deletion, data resurrection, and residual leakage.
- [ ] Defined owners, target verification standards, policy versions, and review triggers.
- [ ] Minimized data at Create/Share to reduce future deletion targets.
- [ ] No claims of deleting all bytes/devices/recipients or full compliance without basis.

## 33. Summary: Delete record Is a Scoped, Evidenced Process

Remember **six questions**:

1. **What:** Which record/field/subject/tenant is requested for deletion and which version?
2. **Why and when:** Which retention rule, purpose, permission, hold, or trigger determines eligibility?
3. **Who:** Which actor/job is authorized to decide and execute?
4. **Where:** Which sources, caches, indexes, queues, warehouses, exports, vendors, tests, logs, and backups hold the data?
5. **How:** How are hard/partial deletion, tombstones, outbox/CDC, recipient workflows, and restore reconciliation handled?
6. **Proof:** What evidence exists per target, and what `PARTIAL`, `UNKNOWN`, or exception items remain?

**Key takeaway:** **Delete record does not end at a SQL statement, an `is_deleted` flag, or HTTP `204`.** Safe deletion requires **verifying exact scope and authority, retention/hold conditions, transactions/foreign keys, idempotency, anti-replay tombstones, propagation to copies, backup/restore testing, and minimal-metadata auditing**. An accurate conclusion must distinguish **source deleted, targets verified, exceptions, and residual gaps**. The most sustainable efficiency still begins with **not collecting, creating, or sharing unnecessary data**, so that records genuinely needing deletion have fewer propagation paths and can be handled across their entire lifecycle.
