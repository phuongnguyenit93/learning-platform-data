# Legal Hold: Substantiated Data Preservation Without Breaking Retention and Minimization

## Learning Objectives

After this lesson, learners can:

1. Explain **legal hold** (a request to preserve/hold data for legal purposes) and its role in **retention policy alignment** and **storage minimization**.
2. Distinguish legal hold from **retention schedules, archives, backups, immutable storage, incident preservation, access restrictions, and data subject erasure requests**.
3. Define **triggering events, basis, authority, data scope, custodians, release conditions, and review schedules** for a specific hold.
4. Design a **legal-hold lifecycle** with approvals, notifications, preservation, reconciliation, auditing, and release without suspending deletion policies system-wide.
5. Build rules handling **overlapping holds**, data retained for distinct purposes, conflicting states, and race conditions with deletion jobs.
6. Protect **integrity, provenance, accountability, and access permissions** for held data/evidence; recognize limits of snapshots, hashes, WORM, and audit logs.
7. Enforce holds across **databases, file/object storage, email/tickets, queues, logs, backups, warehouses, devices, test environments, and third parties** within enforceable scope.
8. Write example **YAML metadata, SQL, Java/Spring Boot-style pseudocode, Mermaid diagrams, and test suites** for implementation and verification.
9. Evaluate intersections with **privacy, processing purposes, minimization, retention/deletion, security incidents, and individual rights requests** without assuming a single legal exception applies universally.

> **Core principle:** A legal hold is a **substantiated, approved, and scoped retention exception**. It temporarily suspends routine deletion for **data requiring preservation**, yet **never grants permission to read, export, analyze, market with, or indefinitely retain** unrelated data.

This lesson belongs to the **Retention Policy Alignment** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes/sharing scopes; practicing masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

**Scope note:** Terminology, conditions triggering preservation duties, authorized roles, notice timing, and handling of deletion requests vary by law, matter type, industry, and contracts. This document presents **illustrative governance architecture and technical controls**, not legal advice for a specific case or jurisdiction.

## 1. What Is a Legal Hold?

A **legal hold** is a controlled process for **preserving documents, data, or records relevant** to an identified legal claim, matter, or obligation so they are not improperly deleted or altered while the preservation duty remains active.

Illustrative examples:

- A delivery dispute involving **a specific set of order IDs and a bounded timeframe**.
- A valid investigation or audit request requiring **access logs for a specific resource over a defined period**.
- An HR matter requiring preservation of **directly related messages, documents, or communications**.
- A situation with an electronic evidence preservation demand confirmed by an authorized department.

Data may be governed by normal retention rules. A hold directs systems **not to execute deletions that would destroy in-scope data**, while continuing minimization controls for unrelated data.

### 1.1. Two Independent Questions

**Retention question:** How long is data normally kept, for which purpose, and what happens upon expiry?

**Legal hold question:** Is there a valid preservation decision applying to **this exact record/field/version/asset**, and what does it require?

A row past its normal retention limit may be **temporarily withheld from deletion** if covered by an active hold. Records outside the hold must continue under normal retention policies.

### 1.2. Holds Do Not Replace Data Inventory

If an organization does not know where data lives, a hold might stop deletion only in the primary database while missing:

- Logs, tickets, and emails.
- BI copies.
- Export files and attachments.
- Caches, event archives, and queues.
- Snapshots, backups, and recovery environments.
- Recipient/partner systems.
- Unstructured documents, notes, or managed devices.

Therefore, a hold requires an appropriate **data map and copy scope**, not just a `HOLD` flag on a row.

## 2. Distinguishing Easily Confused Concepts

| Concept | Primary purpose | Replaces legal hold? |
|---|---|---|
| **Retention schedule** | Defines normal retention reasons/periods/actions | No; holds are exceptions linked to schedules |
| **Deletion policy** | Defines when and how to delete data | Must check holds before execution |
| **Legal hold** | Temporarily preserves relevant data for an obligation/matter | Not by itself a storage location or access grant |
| **Archive** | Stores infrequently accessed data for a purpose | No; archives still need bases and lifecycles |
| **Backup** | Restores operational capability | No; backups are not automatically an evidence store |
| **Immutable/WORM storage** | Restricts edits/deletes for a configured duration | Tooling supports holds, but creates neither basis nor scope |
| **Soft delete** | Hides or marks inactive | Guarantees neither integrity preservation nor true deletion |
| **Incident preservation** | Preserves data for incident investigation | May relate, yet is not necessarily an approved legal hold |
| **Access restriction** | Limits use to proper actors/purposes | Applied alongside holds, but does not replace preservation |
| **Anonymization** | Reduces identifiability per criteria | Can destroy required evidence if done before scoping |
| **Chain of custody** | Traces provenance and handling of evidence | Supports preservation trustworthiness; not a retention basis |
| **eDiscovery** | Process to locate, collect, review, and produce electronic records | Some steps consume held data; requires separate authorization |

### 2.1. A Hold Is Not Just a Very Long TTL

Hold duration depends on case conditions and authorized decisions; never replace it with a **100-year TTL** and forget to review. Record **review dates, release conditions, and owners**, even when exact end dates are unknown.

### 2.2. Moving to Archive Does Not Automatically Satisfy a Hold

An archive might have:

- Stripped original metadata.
- Compressed or transformed formats.
- Lost revision history.
- Omitted attachments.
- Allowed edits or overwrites.

If those attributes must be preserved per scope, design explicit preservation. On the other hand, **do not create new raw copies** solely to claim "archived" when adequate preservation can occur in place.

### 2.3. Encryption and WORM Are Complementary Controls

An encrypted or immutable snapshot alone does not prove:

- The right subjects' data was preserved.
- Provenance and timestamps are accurate.
- Unauthorized actors have not viewed the data.
- No other copies were altered.
- The hold period is substantiated.
- Decryption keys remain managed and validly accessible.

Examine **governance processes alongside technical configurations**.

## 3. How Legal Hold Connects to Retention Policy Alignment

**Retention policy alignment** keeps decisions across data, purposes, bases, timelines, systems, and copies **consistent** when an exceptional obligation arises.

### 3.1. Default Retention and Holds

~~~mermaid
flowchart TD
    A["Data + purpose + retention policy"] --> B["Calculate review / deletion eligibility"]
    B --> C{"Active valid hold applies to exact data?"}
    C -- "No" --> D["Apply normal retention / purge"]
    C -- "Yes" --> E["Preserve strictly scoped portion"]
    E --> F["Restrict access and purposes"]
    F --> G["Periodic / event-driven hold review"]
    G --> H{"Hold still active?"}
    H -- "Yes" --> E
    H -- "No" --> I["Release hold and re-evaluate all retention rules"]
    I --> B
~~~

This diagram shows **governance intent**. Production systems must add error states, multiple holds, concurrency, backups, approvals, and audits.

### 3.2. No Absolute Blanket Override for Every Situation

Never build a naive rule like:

~~~text
IF legal_hold=true THEN ignore every other policy forever
~~~

Instead:

- Holds must be created and maintained under **valid bases and decisions**.
- Suspend only **operations incompatible with preservation duties** for in-scope data.
- Continue **restricting other processing**, masking for personnel outside the matter, and enforcing strict security.
- Identify other potentially conflicting obligations and **escalate to authorized reviewers**, rather than deciding via one flag.

### 3.3. Multiple Purposes Still Matter

An order record may serve:

1. Delivery.
2. Complaint support.
3. Specific recordkeeping obligations.
4. Legal hold for a distinct dispute.
5. Aggregated reporting requiring no addresses.

When a hold activates, **never revive expired purposes**. Reporting purposes gain no right to read raw addresses simply because the record is held.

### 3.4. A Hold Is an Exception to Deletion, Not to Data Governance

Data catalogs must continue tracking categories, sensitivity, purposes, owners, recipients, retention policies, and lineage. Holds merely add a **scoped preservation obligation layer** and corresponding controls.

## 4. When to Evaluate Creating a Legal Hold

Triggers requiring **evaluation of whether preservation is needed** include:

- Formal dispute notice or legal demand.
- Preservation demand for data/evidence from an authorized authority.
- Legal proceedings or formal review confirmed by the organization.
- Credible notice of a likely preservation obligation in a specific context.
- Internal legal/compliance request carrying a matter reference.

**Not every complaint or incident automatically triggers an indefinite legal hold.** Prior to activation, follow a process verifying basis, scope, and authority.

### 4.1. Minimal Intake

| Question | Purpose |
|---|---|
| **Who requests it?** | Verify requester and authority |
| **Which matter?** | Case ID and need category |
| **What preservation basis?** | Reference to decision/assessment |
| **Which assets?** | Datasets, rows, fields, documents, versions |
| **What timeframe?** | Data window needing preservation |
| **Who manages it?** | Data owners, custodians, system owners |
| **Highly sensitive data involved?** | Appropriate access controls |
| **Recipients/partners involved?** | Data map and coordination |
| **Pending deletion jobs?** | Urgent preservation controls |
| **Who approves and reviews?** | Separate request, approval, and execution |

### 4.2. Decisions Must Precede Policy Changes

An unverified helpdesk ticket must not halt the entire retention scheduler. Workflows can separate **REQUESTED** and **APPROVED** states, with authorized emergency preservation channels where needed.

### 4.3. Specific Legal Requirements Must Be Confirmed

Authority, when duties attach, and mandatory scope depend on the applicable framework. Workers, developers, and policy engines must never infer universal legal rules from the keyword "dispute."

## 5. Scope: Retaining Strictly What Is Needed

The most important step for minimization is **narrowing scope** sufficiently to meet the obligation without freezing the whole system.

### 5.1. Dimensions of a Hold

| Dimension | Illustrative example |
|---|---|
| **Case** | `DISPUTE_DEMO_2026_01` |
| **Asset/system** | `orders`, `delivery_events`, `support_tickets` |
| **Record identity** | Verified set of order IDs |
| **Field/category** | Delivery address, status, required vouchers |
| **Version** | State at delivery or relevant revision |
| **Time window** | Events within the approved window |
| **Custodian** | Personnel/units managing relevant info |
| **Recipient** | Assigned departments/authorities |
| **Copy location** | Primary, logs, archives, attachments, backups |
| **Purpose** | Evidence preservation for a specific case |
| **Access operations** | Preserve, view, review, export per permissions |
| **Review/release** | Re-assessment date and termination conditions |

### 5.2. Do Not Equate a Row with Evidence

An order row may contain:

~~~text
order_id
created_at
delivery_closed_at
recipient_name
shipping_address
payment_reference
customer_email
support_notes
marketing_preferences
~~~

A dispute over delivering a parcel may need **address, delivery timestamps, and delivery logs**, yet does not automatically require keeping **all `marketing_preferences`** or unrelated customer history.

However, excluding fields **must not distort required evidence**. Confirm scope with authorized roles before splitting or altering data of evidentiary significance.

### 5.3. Identity-Based Scope Must Be Stable

A filter like **`status = DELIVERED`** is overly broad and shifts over time. Use sets of records identified by reliable facts, case IDs, timestamps, versions, and approved scope-expansion rules.

### 5.4. Time-Window Holds Do Not Mean Keeping All Data in That Period

A window from the 1st to the 31st of a month is only one dimension. Pair it with **asset/record/custodian/content relevance** to avoid holding every customer's personal data.

### 5.5. Expanding Scope

If review identifies new relevant data, **amend** the scope with versioning, rationale, approver, and adapter impact. Never silently edit a query filter and pretend it was the original decision.

### 5.6. Narrowing Scope

When part of a matter ceases to be relevant, execute a **partial hold release** per authorized decision. Records still covered by other holds or retention policies must be handled properly rather than mass-deleted.

## 6. Legal Hold Records and Required Fields

A hold record typically needs:

~~~text
hold_id
case_reference
authority_reference
approved_purpose
approved_by
requested_by
effective_at
status
scope_version
asset_ids / record_selector_ref
data_categories
source_systems
known_copy_scope
custodian_ids
preservation_method
review_owner
next_review_at
release_conditions
release_decision_ref
created_at / modified_at
audit_reference
~~~

### 6.1. Separate Metadata from Evidentiary Content

The hold registry should store **references, scopes, policies, and states**, rather than duplicating raw emails, addresses, or record contents into every metadata row.

### 6.2. Protecting the Registry

The registry itself is sensitive because it reveals:

- Who or what objects are tied to a matter.
- Which document/evidence types are held.
- Investigation timeframes and scope.
- Approvers and participating units.

The registry needs access controls, audits, retention, and tamper protection like any sensitive asset.

### 6.3. Hold IDs Do Not Replace Substantiated Basis

A string like **`HOLD_DEMO_001`** is only an identifier. Real decisions must link to approved dossiers, conditions, and verifiable scope.

### 6.4. Do Not Set Fixed Hold End Dates Without Basis

**`next_review_at`** differs from **`auto_release_at`**. Periodic reviews may occur while preservation remains required; never auto-release a legal hold when the review date arrives without a decision.

## 7. Legal Hold Lifecycle

Overall workflow:

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B["Legal/compliance evaluation"]
    B --> C{"Approved?"}
    C -- "No" --> R["REJECTED / documented"]
    C -- "Yes" --> D["APPROVED + scope/version"]
    D --> E["PRESERVATION_IN_PROGRESS"]
    E --> F{"All required assets addressed?"}
    F -- "No" --> G["PARTIAL / FAILED + escalation"]
    G --> E
    F -- "Yes" --> H["ACTIVE + access restrictions"]
    H --> I["Review scope, custodians, copies"]
    I --> J{"Hold still required?"}
    J -- "Yes / amended" --> K["Update scope/version & preserve"]
    K --> H
    J -- "No / partial release" --> L["RELEASE_AUTHORIZED"]
    L --> M["Re-evaluate other holds and retention rules"]
    M --> N["RELEASED + evidence / lifecycle resume"]
~~~

### 7.1. REQUESTED

Intake and triage. Urgent requests may exist, yet no request equals final authorization. Per appropriate workflows, ensure evidence is not lost while evaluating substantiated demands; exact interim steps must be approved.

### 7.2. APPROVED

Record approver, purpose, scope, effective event, and handling policies.

### 7.3. PRESERVATION_IN_PROGRESS

Locate sources/copies, apply deletion blocks and integrity preservation. Track each target; never report full `ACTIVE` if only part of the assets was handled.

### 7.4. ACTIVE

Preserve within scope, enforce narrow access, audit, monitor related copies, and handle upstream/downstream changes.

### 7.5. REVIEW/AMEND

Check whether the case remains active, scope remains appropriate, new custodians/records appeared, or data lost relevance. Version changes without erasing decision history.

### 7.6. RELEASE

Authorized roles confirm which portion is released, whether other holds remain, and what normal retention requires. **Release does not automatically mean immediate deletion**, though it may render records eligible.

### 7.7. EVIDENCE

Record which technical steps ran, when, on which assets, by whom, and success/failure. Evidence must minimize raw payloads and protect integrity.

## 8. Multiple Overlapping Legal Holds

A record can fall under **two or more active holds**. Deleting or altering data must evaluate **the set of applicable holds**, not one boolean flag.

### 8.1. Example

- **`HOLD_A`**: preserves `order_001` for a delivery dispute.
- **`HOLD_B`**: preserves `order_001` and `order_002` for another obligation.
- **`HOLD_C`**: preserves an attachment of `order_001`.

When **`HOLD_A`** is released:

- `order_001` remains under `HOLD_B`.
- `order_001`'s attachment may remain under `HOLD_C`.
- `order_002` remains under `HOLD_B`.
- Other non-held data follows normal retention.

### 8.2. Conditional Logic

~~~text
canDelete(assetOrFragment):
    if any currently effective approved hold
       requires preservation of this exact asset/fragment/version:
        return false

    return normalRetentionAndOtherObligationsPermitDeletion(assetOrFragment)
~~~

This is a conceptual model; systems facing multiple obligation types or legal conflicts need **decision policies with authorized roles**, not just a boolean function.

### 8.3. Never Delete Just Because One Hold Ends

A **`release HOLD_A`** command must remove only the **`HOLD_A ↔ asset` association**, never directly delete every asset formerly under A.

### 8.4. Holds on the Same Record Covering Different Fields/Versions

`HOLD_A` may require the delivery version; `HOLD_B` may require a voucher copy. Record scopes granularly enough to preserve what is required without opening access or retaining the entire record out of scope for technical convenience.

### 8.5. An Overdue Hold Review Does Not Self-Expire

A passed review checkpoint is an **escalation signal**, not an automatic purge condition, unless procedures explicitly define authority and valid release conditions.

## 9. Retention State Machine Combined with Holds

To avoid ambiguous boolean flags, model distinct states:

| Data state | Condition | Action |
|---|---|---|
| `ACTIVE` | Business purpose active | Access per task |
| `LIMITED_USE` | Primary purpose ended while narrow retention basis remains | Restrict permissions and operations |
| `DELETION_ELIGIBLE` | No retention reason and no active hold remain | Enter lifecycle purge |
| `HOLD_PENDING_REVIEW` | New request needs urgent review per process | Temporary controls per authority |
| `HELD` | Approved hold actively scoped | Preserve and restrict use |
| `HOLD_RELEASED` | Specific hold released | Re-evaluate other holds/obligations |
| `PURGE_IN_PROGRESS` | Eligible to execute deletion | Idempotent workflow, retry/verification |
| `PURGED_OR_TRANSFORMED` | Policy action complete | Store minimal evidence where appropriate |

### 9.1. Do Not Overwrite a Single State Field

If business state **`ACTIVE`** coexists with a hold, setting **`status=HELD`** erases the fact that the order is active. Better to separate:

- Business lifecycle.
- Retention eligibility.
- Effective hold associations.
- Access/purpose restrictions.
- Deletion workflow progress.

### 9.2. Effective History Matters

A hold created at T2 for data from T1 must clearly record **effective timestamps and retroactive data scope**. Never assume every historical record was preserved if it was validly deleted before the hold was received and applied.

### 9.3. Data Deleted Prior to Hold

Never promise every deleted record can be recovered. Assess surviving copies, backups/retention, and applicable obligations; where unrecoverable, **document limitations and handle per workflow** rather than fabricating substitute data as evidence.

## 10. Purpose Restriction and Least Privilege Under Holds

Preserved records **must not become an internal data lake open to every team**.

### 10.1. Roles Typically Requiring Separation

| Role | Task-appropriate permissions | Should not receive by default |
|---|---|---|
| Legal/compliance approver | Approve scope, review, release | Uncontrolled editing of raw evidence |
| Data owner | Identify assets, fields, data map | Self-approving all sensitive exports |
| Preservation operator | Execute preservation per approved scope | View all evidence or expand scope arbitrarily |
| Case reviewer | Read assigned evidence only | Bulk export entire repository |
| Security auditor | View needed metadata/audit | Read verbatim personal content unnecessarily |
| System/DB operator | Maintain service and enforce policies | Use backups to explore data |
| External recipient | Receive exact documents per decision | Onward sharing or keeping out of scope |
| Retention worker | Respect holds during purges | Override legal approvals or delete hold records |

### 10.2. Separate Operation Permissions

Being allowed to **`PRESERVE`** does not imply **`READ_RAW`**, **`EXPORT`**, **`MODIFY`**, **`DELETE`**, **`SHARE`**, or **`GRANT_ACCESS`**.

### 10.3. Just-in-Time and Two-Person Control

For downloading raw evidence or changing critical scopes, apply **temporary elevation, independent approval, session auditing, and expiry** proportional to risk.

### 10.4. Security Must Not Be Sacrificed Under Holds

You still need:

- Encryption at rest/in transit and key management.
- Task-based IAM.
- Tenant, record, and field controls.
- Suppression of raw payloads in logs.
- Audited access.
- DLP or export checks where appropriate.
- Audit/evidence retention.
- Controls on copies in other regions.

### 10.5. Revoking Reviewer Access

When a case transfers or someone leaves the organization, re-assess previously granted permissions. An active hold does not automatically prolong every human user's access.

## 11. Preserving Evidence and Integrity

**Preservation** must prevent improper alteration/loss while also proving **what data was collected and how it was handled**.

### 11.1. A Provenance Record May Include

- Asset/custodian/source system.
- Scope version and case reference.
- Collection timestamp, timezone, snapshot point.
- Executing person or workload.
- Capture method.
- Artifact hash/checksum where appropriate.
- Version metadata, format, and attachment links.
- Transfer/access log.
- Storage environment, access policy, and keys.
- Integrity check results after migration/restore.

### 11.2. What Does a Hash Prove?

A hash checks whether an artifact **changed compared to a previously computed reference**, provided hashing and reference protection are sound.

A hash **does not prove**:

- The artifact was collected properly.
- The source was untampered prior to hashing.
- The collector had authority.
- Timestamps are accurate.
- All versions/custodians are complete.
- No other copies were altered.

Thus chain of custody, controls, and context remain essential.

### 11.3. Chain of Custody

Each **capture, transfer, creation of a review copy, opening, export, or processing step** may require a trace:

~~~text
event_id
case_id
hold_id
artifact_reference
actor_reference
action
timestamp
source_location
destination_location
authorization_reference
integrity_check_reference
outcome
~~~

Audit metadata should provide accountability without storing unnecessary raw evidence.

### 11.4. Originals vs. Working Copies

If review requires searching/highlighting/redacting, distinguish:

- **Preserved original** or representation maintaining required integrity.
- **Working copy** used for review.
- **Disclosure/export copy** prepared per permissions and scope.

Never alter the original just to redact data for a recipient if doing so compromises preservation integrity.

### 11.5. Clocks Across Different Systems

Timestamps in logs, DBs, emails, and files may reflect different timezones and clock sources. When correlating events, track **event time, ingest time, timezone, and precision** rather than assuming all timestamps align perfectly.

## 12. Designing Legal Holds in Relational Databases

One approach separates a **hold registry** table from **hold–asset associations**.

### 12.1. Illustrative Schema

~~~sql
-- PostgreSQL-style illustrative DDL.
CREATE TABLE legal_hold (
    hold_id VARCHAR(80) PRIMARY KEY,
    case_reference VARCHAR(120) NOT NULL,
    scope_version INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL,
    approved_by VARCHAR(100),
    approved_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ,
    release_reference VARCHAR(120)
);

CREATE TABLE legal_hold_asset (
    hold_id VARCHAR(80) NOT NULL REFERENCES legal_hold(hold_id),
    asset_reference VARCHAR(160) NOT NULL,
    fragment_scope VARCHAR(120) NOT NULL,
    association_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (hold_id, asset_reference, fragment_scope)
);
~~~

**Not a complete production schema.** Production requires tenants, classification, immutable audits, referential integrity, encryption, access control, event versioning, and system-specific fields.

### 12.2. Never Rely on a Single `held=true` Flag

A single flag:

~~~text
orders.legal_hold = true
~~~

fails to tell you **which hold, why, who approved it, which fields are held, when to review, or whether other holds exist**. It causes wrongful deletion under overlapping holds or excessive scope expansion.

### 12.3. Query Checking Effective Holds

~~~sql
-- Logical intent: find active holds for a specific asset.
SELECT COUNT(*) AS active_hold_count
FROM legal_hold_asset ha
JOIN legal_hold h ON h.hold_id = ha.hold_id
WHERE ha.asset_reference = :asset_reference
  AND ha.association_state = 'ACTIVE'
  AND h.status = 'ACTIVE';
~~~

Illustrative query only; implementations must account for **fragment scope, tenant, policy version, time windows, preserving state, interim decisions, and races**.

### 12.4. Never Delete Using SQL Checking Only `expired_at`

Anti-pattern:

~~~sql
DELETE FROM orders
WHERE retention_eligible_at < CURRENT_TIMESTAMP;
~~~

This ignores holds and active retention duties. A safer pattern uses an **eligibility evaluator** rechecking inside appropriate transactions/locks, enforcing scope, and invoking lifecycle workflows.

### 12.5. Field-Level Retention

If a row stays for transaction status while **`shipping_address`** is held only for certain orders, jobs should not keep every field on every row by default. However, if a record must remain intact to protect evidentiary value, ensure **the preserved original is untouched** and handle business-serving views separately.

## 13. Object Storage, Documents, and Unstructured Data

Holds apply beyond structured rows to:

- Delivery-proof PDFs/images.
- Audio, video, or incident photos.
- Emails and attachments.
- Chat/ticket threads.
- Collaborative documents with revision history.
- Export files or reports.
- Relevant configs and technical logs.
- Notebooks or artifacts holding evidence.

### 13.1. Document Scope

For documents, examine:

- Original content.
- Revision history.
- Attachments and linked files.
- Author/timestamp metadata.
- Version info and access history.
- Unrelated documents bundled in the same folder.
- Links and onward sharing rights.

Never assume keeping only the file's latest content suffices for every matter.

### 13.2. Object Versioning

Buckets with versioning or object lock help preserve specific versions. However, verify:

- Delete/overwrite version permission policies.
- Retention durations and valid release mechanisms.
- Whether lifecycle cleanups skip held objects.
- Replicas or cross-region replication.
- Cost and technical limits when extending holds.
- Controlled export/download operations.

### 13.3. Never Arbitrarily Enable Unreleasable Retention

Enabling overly long immutable retention that cannot be shortened early can keep data beyond need after release. Configure durations and preservation modes **matched to legal requirements and technical capabilities**, rather than choosing "keep forever" because it is easy to configure.

### 13.4. Search/Indexes

Indexes may hold document excerpts or metadata. Preservation may require considering versions and reindex impacts; access minimization must stop search indexes from becoming an out-of-scope backdoor into held evidence.

## 14. Email, Logs, and Audits Under Legal Hold

### 14.1. Email and Collaboration

Holds may cover mailboxes or specific threads, yet do not grant blanket rights to read all personal/employee mail. Define **custodians, timeframes, scope, and preservation platform**, plus reviewer permissions.

### 14.2. How Much Logging Must Be Kept?

A matter may require **audit events for a resource or period**. That does not mean retaining every access log across the whole organization forever.

You can preserve:

~~~json
{
  "event_type": "ORDER_ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "order_reference": "DEMO_ORDER",
  "purpose_id": "PHYSICAL_DELIVERY",
  "decision": "ALLOW",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

This example uses no real personal info. Actor/order references remain linkable and require classification, access controls, and retention.

### 14.3. Never Duplicate Raw Evidence into Audits

Audits should record **artifact ID, operation, actor, timestamp, decision, and evidence reference**, rather than copying entire emails/addresses/tokens into logs every time a reviewer opens a file.

### 14.4. Logs Mis-Written Before a Hold

If past logs captured unneeded secrets or PII, do not unilaterally wipe them with a cleanup job once the logs fall under a hold. Classify the incident/risk and coordinate with authorized roles to **preserve exact scope while restricting access or generating redacted review copies**.

### 14.5. Can Audits Be Altered?

Critical audit records need integrity controls, edit/delete restrictions, and retention policies. However, an **append-only log** does not prove all events were recorded; monitor for dropped events and ingestion gaps.

## 15. eDiscovery, Review, and Sharing Evidence

**Preservation** and **disclosure/production** are two separate actions.

### 15.1. Typical Stages

1. Identify sources and scope.
2. Preserve data.
3. Collect or create appropriate representations.
4. Filter, search, and assess relevance.
5. Review sensitivity/privilege and confidential contents.
6. Produce an approved disclosure/export package.
7. Transfer via proper recipient and channel.
8. Record chain-of-custody/evidence and corresponding retention.

### 15.2. Review Copies Are Not Originals

Masking/redaction may be required in produced copies without altering preserved originals. Disclosure levels follow specific decisions and obligations; never assume every held document gets exported.

### 15.3. Controlling Data Exports

| Action | Controls to review |
|---|---|
| Search within case | Role/case permissions, query scope |
| View preview | Assigned viewer, masking where appropriate |
| Download working copy | Purpose and duration, watermarking if appropriate |
| Export evidence | Approval, manifest, encryption, recipient |
| External transfer | Secure channel, recipient verification, provenance |
| Onward sharing | Permitted scope and related obligations |
| Delete disclosure copy | Recipient copy retention and evidence |

### 15.4. Export Folder Risks

A ZIP archive of 100 documents can accidentally include 10 unrelated files due to an overly broad query. Require **manifests**, review of counts/files/types, and recipient verification prior to dispatch.

### 15.5. Do Not Confuse Search Capability with Viewing Rights

A reviewer may need to search by metadata without viewing all raw content. Apply field projections, restrict sensitive documents, or require additional approval for special groups.

### 15.6. Never Treat Legal Hold as a License for AI/Analytics

Feeding held evidence into an AI model or external analytics tool is a **processing flow and recipient** requiring independent review, never implicitly permitted simply because evidence is held.

## 16. Backups, Snapshots, and DR Under Legal Hold

Backups exist for **service recovery**, not as an automatic substitute for evidence repositories. Yet a hold may require considering existing backup copies.

### 16.1. Why Per-Record Deletion/Preservation in Backups Is Hard

A snapshot may:

- Contain millions of records in a single image.
- Be encrypted/compressed without single-record editability.
- Be locked against deletion prior to configured expiry.
- Rely on chained incremental backups.
- Replicate across regions under DR policies.
- Reintroduce deleted rows when restored.

Never promise **immediate per-record deletion across all snapshots**, yet never use backups as an excuse to retain copies indefinitely without assessment.

### 16.2. Two Distinct Scenarios

**A. Evidence only exists in a specific backup:** Make a substantiated decision on **which snapshot/version must be preserved**, permissions, cost, decryption keys, reviews, and eventual release.

**B. Routine operational backups happen to hold a held record:** Do not automatically convert the entire backup chain into an indefinite hold archive. Evaluate suitable preservation options and backup policies with authorized roles.

### 16.3. Restores Require Reconciliation

~~~mermaid
flowchart LR
    S["Backup T1 with data"] --> R["Controlled Restore"]
    H["Active hold + deletion policy T2"] --> V["Reconciliation gate"]
    R --> V
    V --> X["Preserve scoped held records"]
    V --> Y["Reapply deletion / restriction decisions"]
    X --> O["Open service only after checks"]
    Y --> O
~~~

If restoring brings back records purged at T2, enforce current lifecycle decisions before opening access. Conversely, **records under active valid holds must not be wiped by stale purge jobs** during recovery.

### 16.4. Backup Retention Has Its Own Scope

Backups carry dedicated policies, owners, lifecycles, and permissions. When a hold releases, evaluate:

- Which snapshots were kept solely for the hold?
- Do any snapshots face other obligations?
- Can they expire once no valid basis remains?
- Are there incremental chain dependencies?
- Have restore tests verified deleted data will not resurface?

### 16.5. Never Corrupt Evidence During Restores

Preserved evidence may require untouched versions; restored working databases may require data minimization/restrictions. **Distinguish preserved originals, operational recoveries, and review copies.**

## 17. Event Streams, CDC, Queues, and Replays

Event-driven systems may store data across:

- Event topics and broker logs.
- Consumer group offsets and replays.
- Retries/DLQs.
- CDC, changelogs, binlogs, WAL.
- Event archives in object storage.
- Search indexes and downstream warehouses.

### 17.1. Why Is a Hold More Than One Row?

A matter may require the sequence of events **before and after a state**, not only the row's current value—such as when delivery times changed, who modified status, or which version went to a partner.

### 17.2. Preserve Exact Event Scope

A hold does not automatically demand keeping every cluster topic. Define **topics/event types, keys/references, time windows, offsets, or artifacts** per decision.

### 17.3. CDC Is Not the Sole Source of Evidence

CDC may not capture every state or keep history forever; events may be compacted, deleted, or archived. Verify **actual mechanisms** rather than assuming topics let you recover every version.

### 17.4. Replay After Release/Deletion

~~~text
GIVEN order_A is eligible for deletion under current policy
WHEN an old OrderCreated event is replayed
THEN downstream consumers check lifecycle decisions
AND do not recreate raw fields that are no longer allowed
~~~

If `order_A` remains held, consumers must avoid **accidentally deleting preserved copies** while also not exposing raw fields broadly.

### 17.5. Minimal Event Payloads

Better not to emit raw contacts/locations into topics that only need `order_reference` and status. Holds cannot fully compensate for **architectures that over-replicate data everywhere**; source minimization remains essential.

## 18. Caches, Search Indexes, and Temporary Data

### 18.1. Do Caches Really Need Preservation?

Caches are usually performance copies. Often you can preserve the **authoritative original** without freezing every cache entry. If a specific cache/version/log is required evidence, assess it per scope.

**Never halt cleanup across an entire Redis cluster** for a legal hold on one order.

### 18.2. Search Indexes

Search indexes can contain:

- Excerpts from tickets.
- Derived metadata.
- Linked IDs.
- Cached search results.
- Index snapshots.

If a portion needs preservation, handle per policy; prevent unrelated search users from viewing held evidence.

### 18.3. Temporary Files and Notebooks

Working files can carry highly sensitive data. When retained for a matter, define **owner, storage location, permissions, evidence, and review time**; never leave files on personal laptops or uncontrolled shared folders.

### 18.4. After Release

Re-evaluate held caches, indexes, staging, and outputs. Purge per retention policy while avoiding deleting data still retained for another purpose or hold.

## 19. Third Parties, SaaS, and Partners

An organization may have shared data with:

- Delivery partners.
- Payment processors.
- Ticketing, collaboration, or email providers.
- Cloud storage/backup providers.
- Observability/analytics tools.
- AI tools or model providers.
- Investigation support vendors.

### 19.1. Holds May Involve External Systems

Ask:

- What data was sent?
- Which copies do vendors hold, in which regions, for how long?
- Do vendors support contractual preservation/holds?
- Do hold notices have valid basis, recipients, and exact scope?
- Under what permissions can copies be viewed/collected?
- How are preservation and release verified?

### 19.2. Do Not Assume Absolute Control

An internal API call **does not prove** a vendor preserved/deleted every copy accurately. Require evidence, confirmations, or verification processes appropriate to the relationship; explicitly note unverified limits.

### 19.3. Minimize Data Before Incidents Happen

If a partner only needs the address of an assigned order, sending entire customer profiles creates numerous copies affecting legal holds, retention, and incidents. **Upfront sharing minimization** keeps hold scopes manageable.

### 19.4. Hold Notices Must Be Controlled

Notices sent to vendors should carry no more sensitive data than needed to identify scope. Transmit case references and ID sets over secure channels to appropriate recipients.

### 19.5. Contract Termination Does Not Automatically Lift All Holds

Contract expiration may trigger deletion/return clauses; an active hold may create specific obligations. **Evaluate obligations concurrently** and plan access/retention termination per appropriate decisions.

## 20. Legal Holds and Data Subject Erasure Requests

### 20.1. An Intersection Requiring Authority

An individual requests data deletion while the data falls under a hold. Never hardcode:

~~~text
Legal hold always overrides every deletion request.
~~~

Nor hardcode:

~~~text
Every deletion request must immediately erase evidence on hold.
~~~

Decisions depend on law, circumstances, data types, specific bases, and active obligations.

### 20.2. Recommended Handling Process

1. Verify the request and requester per workflow.
2. Identify assets, fields, copies, and processing purposes.
3. Look up **all applicable holds**, scopes, and accountable owners.
4. Route conflicting portions to authorized roles for assessment.
5. Process fields **outside the hold** per applicable deletion rules.
6. For retained portions, apply **purpose restriction, narrow access, and review triggers**.
7. Record decisions, rationale, scope, and appropriate responses.
8. When the hold releases, re-evaluate the request and active obligations.

### 20.3. Do Not Duplicate Data into Request Dossiers

Tickets tracking erasure requests need not store entire disputed records. Use references and protected evidence metadata.

### 20.4. Preservation Differs from Reuse

If a record is held, never continue using it for recommendations, marketing, behavioral analytics, or AI training merely because it exists.

## 21. Legal Holds and Security Incidents

An incident may require preserving logs and evidence per response playbooks. Distinguish:

- **Incident evidence preservation:** preserving to investigate a technical/security incident.
- **Formal legal hold:** decision with substantiated basis, authority, and scope under applicable obligations.
- **Operational retention exception:** other approved temporary rules.

### 21.1. When Token Exposure Is Suspected

If an access token leaks in a log linked to a matter, balance:

- Preserving evidence per appropriate decisions.
- **Revoking/rotating the active token** to stop ongoing abuse.
- Restricting who can read raw logs.
- Not copying tokens into incident tickets/chats.
- Considering redacted review copies alongside separately preserved originals.

**A legal hold does not require keeping dangerous credentials valid and active.**

### 21.2. Contain Harm Without Destroying Evidence

Disable access, isolate systems, retain appropriate representations, and record chain of custody per approved workflows; never unilaterally alter or erase evidence needing preservation.

### 21.3. Incident Logs Also Have Retention

Never turn on indefinite global raw logging "just in case of investigation." Assign scope, purpose, owner, and review dates to supplemental logs.

## 22. Data Maps and Classification Under Legal Holds

### 22.1. Data Catalogs Do Not Vanish During Holds

A **`PERSONAL_LOCATION/CONFIDENTIAL`** field still needs controls even as evidence. Hold records should reference category, source, owner, and data lifecycle.

### 22.2. Illustrative Matrix

| Asset | Category | Retention purpose | Hold scope | Protection direction |
|---|---|---|---|---|
| Disputed order address | `PERSONAL_LOCATION` | `CASE_PRESERVATION` | Exact order IDs/versions | Restrict raw views and exports |
| Delivery status | `BUSINESS_OPERATIONAL` | `CASE_PRESERVATION` | Approved milestone events | Maintain provenance, audit |
| Support notes | `FREE_TEXT_POTENTIALLY_SENSITIVE` | `CASE_PRESERVATION` | Related tickets | Narrow access, review copies |
| Payment reference | `FINANCIAL_REFERENCE` | If matter genuinely needs | Field/transaction scope | Separate from unneeded users |
| Audit event | `TECHNICAL_AUDIT` | Prove operations | Actor/resource/time scope | Avoid raw bodies |
| Marketing preference | `PERSONAL_PREFERENCE` | No presumed relevance | Out of scope | Normal retention |
| Operational aggregate | `DERIVED_REPORT` | If separate decision exists | Metric/period scope | Disclosure review, separate retention |

Categories and decisions are illustrative; never apply blindly to a real matter.

### 22.3. Lineage Between Originals and Derivatives

~~~text
order source
  -> fulfillment event
  -> partner delivery response
  -> support attachment
  -> BI report
  -> snapshot/backup
  -> case review export
~~~

Lineage locates **potentially relevant** copies; it never proves every branch must be preserved. Distinguish **evidentiary copies, derived data, and unrelated data**.

### 22.4. Labels on Evidence Copies

An artifact containing the same raw data may require stricter protection once linked to a sensitive matter. Permissions and classifications should be reviewed in context rather than downgraded simply because data entered a "legal" store.

## 23. YAML: Expressing Legal Holds as Policy

Example metadata expressing scope, approvals, reviews, and enforcement points:

~~~yaml
hold_id: HOLD_DEMO_ORDER_DELIVERY_001
case_reference: CASE_DEMO_001
policy_version: "1.0"
state: NEEDS_APPROVAL
purpose_id: LEGAL_EVIDENCE_PRESERVATION
authority_reference: APPROVED_LEGAL_REVIEW_REQUIRED
requested_by: legal_requester_reference
approved_by: null
effective_at: null
scope:
  tenant_reference: DEMO_TENANT_A
  assets:
    - commerce.orders
    - commerce.delivery_events
    - commerce.support_tickets
  record_selector:
    type: APPROVED_ID_SET
    reference: CASE_DEMO_ORDER_IDS
  time_window:
    from: "2026-01-01T00:00:00Z"
    to_exclusive: "2026-02-01T00:00:00Z"
  field_scope:
    mode: PURPOSE_REVIEW_REQUIRED
    include_if_relevant:
      - order_status
      - delivery_destination
      - proof_of_delivery
  version_scope: REVIEW_REQUIRED
preservation:
  strategy_ref: PRESERVATION_WORKFLOW_V1
  preserve_original_where_required: true
  integrity_evidence_required: true
  copy_scope_review_required: true
access:
  raw_read: CASE_REVIEWER_WITH_APPROVED_SCOPE
  bulk_export: SEPARATE_APPROVAL
  other_purposes_allowed: false
  audit_required: true
review:
  owner: legal_compliance_owner
  next_review_at: null
  release_requires_approval: true
on_release:
  action: REEVALUATE_ALL_ACTIVE_HOLDS_AND_RETENTION
  direct_delete_all: false
evidence:
  require_adapter_results: true
  require_scope_version: true
  raw_values_in_audit: false
~~~

**Warning:** This is an **unapproved** illustrative configuration; `NEEDS_APPROVAL` cannot act as an effective legal hold. Timestamps and IDs are dummy values. Production systems must link valid basis references and active approvers.

### 23.1. Avoid Implicit Blanket Defaults

Never default to:

~~~yaml
if_uncertain: preserve_everything_forever
~~~

When scope is unclear, escalate to authorized decisions with temporary interim safeguards if workflows permit—never create system-wide indefinite retention.

### 23.2. Versioning and Change Control

When adding custodians, adjusting windows, or executing partial releases, create a new **scope version** and audit record. Avoid overwriting metadata in ways that erase what was preserved.

### 23.3. Policy-as-Code Does Not Self-Enforce

A YAML field `preserve_original: true` does nothing unless DB retention jobs, object lifecycles, and backup adapters read and enforce it. Test actual execution paths.

## 24. Decision Engine: Combining Holds and Retention

A decision engine can evaluate:

~~~text
function evaluateLifecycle(asset, fragment, now):
    policy = approvedRetentionPolicy(asset, fragment)
    reasons = validRetentionJustifications(asset, fragment, now)
    holds = effectiveApprovedHolds(asset, fragment, now)

    if holds are unknown because a required source is unavailable:
        return SAFE_DEFER_WITH_ESCALATION

    if holds is not empty:
        return PRESERVE_IN_SCOPE_AND_RESTRICT(
            activeHoldIds = holds.ids,
            permittedUses = scopeSpecificOperations(holds)
        )

    if reasons is not empty:
        return RETAIN_ONLY_REQUIRED_FIELDS_AND_PURPOSES(reasons)

    if policy.eligibleForDeletion(asset, fragment, now):
        return DELETE_ELIGIBLE_WITH_VERIFICATION

    return RETAIN_UNTIL_NEXT_APPROVED_REVIEW
~~~

This is a logical model, not a substitute for transactions, locking, basis validation, or authoritative conflict resolution.

### 24.1. Unknown Does Not Equal Approved Hold

When the registry fails, **never purge blindly** if holds might be unreachable. Safely defer candidates with alerts and retries, without letting prolonged errors justify unreviewed indefinite retention.

### 24.2. Never Judge Eligibility from Stale Cached Decisions

If a policy check at T1 found no hold, yet `HOLD_A` is approved at T2 before purge executes, jobs must handle the **race** via versions/transactions/locks or equivalent mechanisms.

### 24.3. Never Use Holds to Replace Other Retention Bases

A record may carry valid retention reasons even without holds; conversely, a narrow field hold does not keep all fields of the record available for every purpose.

### 24.4. Release Means Re-Evaluation

Never write:

~~~text
onHoldReleased -> deleteWholeRecord()
~~~

Always re-evaluate **other holds, active purposes, retention policies, and field/version scopes** before deletion.

## 25. Database Execution: Avoiding Races Between Holds and Purges

### 25.1. Race Scenario

1. Retention job identifies `order_001` as deletion-eligible.
2. Legal/compliance approves `HOLD_A` on `order_001`.
3. Deletion job runs using the stale decision.
4. Evidence requiring preservation may be lost.

Check-and-delete must therefore be **atomic or use equivalent synchronization** suited to the architecture.

### 25.2. Transaction Direction

~~~text
BEGIN transaction

  lock or version-check the asset lifecycle coordination record

  re-read effective hold associations from trusted current state
  re-read approved retention decision relevant to this fragment

  if active approved hold applies:
      mark PRESERVE/RESTRICT and do not purge
  else if any other retention justification remains:
      limit retained representation to required fields
  else:
      perform authorized lifecycle step for eligible data
      register downstream cleanup and evidence

COMMIT
~~~

Distributed systems cannot hold one shared transaction across DBs, Kafka, vendors, and backups. Use orchestration, idempotency, state/retry tracking, and per-adapter race safeguards.

### 25.3. SQL Candidate Query Is Only Step One

~~~sql
-- PostgreSQL-like syntax for preselection, not the final deletion.
SELECT order_id
FROM orders
WHERE retention_eligible_at <= CURRENT_TIMESTAMP
  AND lifecycle_state = 'ACTIVE'
ORDER BY retention_eligible_at
LIMIT :batch_size;
~~~

**Never delete immediately** just because a query returns rows. Check holds in a consistent operation bounded by fragment and tenant.

### 25.4. Choosing Synchronization Primitives

Options to consider:

- Row lock on a coordination record.
- Optimistic version check on lifecycle state.
- Transactional outbox for deletion commands.
- Compare-and-swap state transitions.
- Per-asset serialized event processing.
- Adapter-level gating on receiving delete commands.

No single primitive fits every database or distributed system. Prove safety with concurrency tests and failure injection.

### 25.5. What If Deletion Started Before the Hold Arrived?

Never assume commands can be reversed across every storage layer. Determine **decision timestamps, execution statuses, and where data remains**; handle via authorized procedures and state facts truthfully instead of claiming "hold applied" unverified.

## 26. Java/Spring Boot: Scoped Services and Permissions

The following is **Java/Spring-style pseudocode**, not a standalone runnable app or automatic concurrency guarantee.

### 26.1. Simple Model

~~~java
record HoldScope(
    String holdId,
    String caseReference,
    java.util.Set<String> assetReferences,
    String scopeVersion
) {}

enum LifecycleDecisionType {
    PRESERVE_AND_RESTRICT,
    RETAIN_FOR_APPROVED_PURPOSE,
    ELIGIBLE_FOR_DELETION,
    DEFER_AND_ESCALATE
}
~~~

### 26.2. Evaluation Service

~~~java
// Illustrative pseudocode. Implement transaction/version checks per DB.
public LifecycleDecisionType decideLifecycle(
        AuthenticatedWorkload worker,
        String assetRef,
        String fragmentRef,
        java.time.Instant now) {

    if (!worker.hasPermission("RUN_RETENTION_LIFECYCLE")) {
        throw new AccessDeniedException("Not authorized");
    }

    var policy = retentionRegistry.getEffectivePolicy(assetRef);
    var activeHolds = holdRegistry.findEffectiveApprovedHolds(
        assetRef, fragmentRef, now);

    if (!activeHolds.isAvailable() || policy == null) {
        alertOwner(assetRef, "RETENTION_POLICY_UNAVAILABLE");
        return LifecycleDecisionType.DEFER_AND_ESCALATE;
    }

    if (!activeHolds.value().isEmpty()) {
        return LifecycleDecisionType.PRESERVE_AND_RESTRICT;
    }

    if (policy.hasAnotherCurrentJustification(fragmentRef, now)) {
        return LifecycleDecisionType.RETAIN_FOR_APPROVED_PURPOSE;
    }

    if (policy.isDeletionEligible(fragmentRef, now)) {
        return LifecycleDecisionType.ELIGIBLE_FOR_DELETION;
    }

    return LifecycleDecisionType.RETAIN_FOR_APPROVED_PURPOSE;
}
~~~

**Limitations:** this returns a decision without locking, deleting, checking tenants, scope versions, adapter permissions, or handling races. Never deploy to production without designing and testing those layers.

### 26.3. Hold Creation API

An API proposing a hold must not allow arbitrary users to submit JSON and flip flags directly. Require:

- Authenticated requester.
- Approved workflow/authority.
- Validated scope.
- Separate approval identity where appropriate.
- Policy version.
- Audits and notifications.
- Permissions to edit/cancel/narrow scope.
- Anti-mass-assignment protections in DTOs.

### 26.4. Evidence Read Authorization API

Even for reviewers assigned to a case, services must check **case membership, artifact scope, action, and grant expiry**. Being named in a hold record does not grant blanket read access to all evidence.

### 26.5. Do Not Echo Denied Data

When a request asks for an out-of-scope artifact, error responses and logs must not print evidence contents or sensitive document lists.

## 27. Failures, Retries, and Consistency of Hold Propagation

### 27.1. Holds Must Reach Multiple Adapters

Example:

~~~text
Hold registry
  -> Orders DB adapter
  -> Document store adapter
  -> Email/ticket system adapter
  -> Object/archive adapter
  -> Backup policy coordination
  -> Partner notice (if required)
~~~

One target may fail. Never mark **`PRESERVATION_VERIFIED`** while critical assets remain unchecked.

### 27.2. Per-Destination States

| State | Meaning |
|---|---|
| `PENDING` | Not yet sent or executed |
| `SENT` | Request dispatched, awaiting acknowledgment |
| `ACKNOWLEDGED` | Recipient confirmed receipt |
| `APPLIED` | Target reports action applied |
| `VERIFIED` | Effectiveness verified within inspection scope |
| `FAILED` | Error needing retry/escalation |
| `NOT_APPLICABLE` | Verified scope is unrelated |
| `UNKNOWN` | Insufficient data; do not mark complete |

**`ACKNOWLEDGED` does not always equal `VERIFIED`.** With external partners, contractual confirmation may be all that is available; document that limitation.

### 27.3. Idempotent Propagation

~~~text
GIVEN HOLD_A with scope version 3 was already applied
WHEN the adapter receives the same command again
THEN it does not duplicate evidence or expand the scope
AND result remains consistent
~~~

### 27.4. Versioning When Scope Changes

If scope v4 is approved while v3 is in flight, adapters must handle ordering/versions so stale v3 never rolls back v4. Use command IDs and monotonic policy versions.

### 27.5. Never Hold Indefinitely Due to Network Errors

A failing adapter requires alerts, retries, an owner, and procedural handling—never blindly setting "hold active globally" or "never delete anything again" without review.

## 28. Testing Legal Holds and Retention Alignment

### 28.1. Do Not Delete Held Records

~~~text
GIVEN order_A is past its normal retention trigger
AND HOLD_A is approved, effective and applies to order_A
WHEN retention worker evaluates order_A
THEN no conflicting purge is executed for held fragments
AND preserve/restrict status is recorded
~~~

### 28.2. Unheld Records Still Proceed

~~~text
GIVEN order_A is held
AND order_B has no hold or other retention justification
AND order_B is eligible for deletion
WHEN lifecycle job runs
THEN order_B is not retained solely because order_A is held
~~~

### 28.3. Multiple Overlapping Holds

~~~text
GIVEN HOLD_A and HOLD_B both apply to order_A
WHEN HOLD_A is released
THEN order_A remains preserved for HOLD_B
AND access to unrelated data is not expanded
~~~

### 28.4. Final Release

~~~text
GIVEN the final active hold on a field is released
WHEN lifecycle policy is re-evaluated
THEN other valid retention justifications are checked
AND the field is deleted/restricted only if eligible
~~~

### 28.5. Field-Scoped Holds

~~~text
GIVEN HOLD_A applies to delivery evidence only
WHEN a different unrelated field reaches its deletion trigger
THEN that field follows approved retention policy
UNLESS preservation of the complete original is independently required
~~~

That final clause is crucial: never mutate a preserved original artifact just to achieve field minimization.

### 28.6. Wrong Scope and Cross-Tenant

~~~text
GIVEN hold request references tenant_A assets
WHEN an unauthorized actor tries to include tenant_B assets
THEN scope modification is denied
AND no tenant_B raw evidence is disclosed
~~~

### 28.7. Missing Approval

~~~text
GIVEN a hold request has state NEEDS_APPROVAL
WHEN a normal user tries to activate it directly
THEN activation is denied
AND the request enters an approved review workflow
~~~

If an emergency interim preservation workflow is permitted, it must carry **distinct state, permissions, and controls**, never treating `NEEDS_APPROVAL` as full approval.

### 28.8. Review Date Does Not Auto-Release

~~~text
GIVEN HOLD_A is still effective
AND its next_review_at has passed without a release decision
WHEN scheduler runs
THEN owner is alerted for review
AND no automatic purge occurs solely due to overdue review
~~~

### 28.9. Concurrency: Hold vs. Purge

~~~text
GIVEN a deletion candidate is selected at T1
WHEN a valid hold becomes effective before the deletion commit
THEN the deletion step re-checks synchronized state
AND does not purge evidence that must be preserved
~~~

### 28.10. Adapter Failure

~~~text
GIVEN DB preservation is verified
AND document-store preservation fails
WHEN orchestration reports status
THEN global preservation is not falsely VERIFIED
AND the failed adapter remains visible for retry/escalation
~~~

### 28.11. Backup Restore

~~~text
GIVEN snapshot T1 predates a hold and a deletion decision
WHEN a controlled restore is performed
THEN the current hold/deletion ledger is reconciled
AND held evidence is preserved while no-longer-allowed data is restricted
BEFORE normal service access resumes
~~~

### 28.12. Event Replay

~~~text
GIVEN an old event contains a field already purged under current policy
WHEN broker replays that event
THEN consumer does not resurrect raw value outside valid scope
~~~

### 28.13. Export Permissions

~~~text
GIVEN operator can apply hold but is not an authorized case reviewer
WHEN operator requests download of raw evidence
THEN the request is denied and audited without raw content
~~~

### 28.14. Chain of Custody

~~~text
GIVEN an approved artifact is captured
WHEN a copy is moved for review
THEN artifact reference, actor, timestamp, operation and integrity
     verification are recorded according to evidence policy
~~~

### 28.15. Partner Evidence

~~~text
GIVEN a vendor is in the known copy scope
WHEN a hold notice is sent
THEN status is not VERIFIED without the evidence type required
     by approved vendor coordination policy
~~~

### 28.16. Privacy Requests

~~~text
GIVEN a valid deletion request concerns a record with active scoped hold
WHEN privacy operations evaluates it
THEN the conflict is routed to authorized review
AND unrelated data follows its normal deletion obligations
AND held data is purpose-restricted pending decision
~~~

### 28.17. Distinguishing Tests from Compliance Proof

These cases are **test specifications**. Mark PASS only when executed against realistic environments, synthetic data, active policies, and in-scope adapters. Passing tests is neither legal advice nor proof the entire organization satisfies every obligation.

## 29. Metrics, Monitoring, and Evidence

| Metric | Purpose |
|---|---|
| **Active hold count** | Track active holds |
| **Hold asset/fragment coverage** | Degree to which in-scope assets are verified preserved |
| **Unverified preservation adapters** | Targets lacking full evidence |
| **Overdue review count** | Holds not re-evaluated on schedule |
| **Average review age** | Detect holds dragging on unchecked |
| **Hold scope growth** | Catch abnormal scope expansion |
| **Unrelated over-retention** | Data wrongly kept merely because a hold exists elsewhere |
| **Release-to-retention lag** | Time from release to re-evaluation/cleanup |
| **Multiple-hold conflicts** | Managing overlaps and safe releases |
| **Unauthorized evidence access** | Out-of-scope read/export attempts |
| **Restore reconciliation success** | Whether held and deleted records are handled properly post-restore |
| **Vendor confirmation status** | External copies awaiting or verified per workflow |
| **Evidence integrity failures** | Hash/provenance or manifest mismatches |
| **Policy drift** | Active retention/hold policy diverging from approved decisions |

### 29.1. Use the Right Denominator

Never report "100% holds protected" just because 10/10 database flags are set. Track **all assets/custodians/copy destinations within approved scope** and verification levels at each.

### 29.2. Minimal Evidence Without Raw Contents

Example:

~~~json
{
  "hold_reference": "HOLD_DEMO_001",
  "scope_version": "3",
  "asset_reference": "DEMO_ORDER_001",
  "adapter": "order_store",
  "action": "PRESERVE",
  "status": "VERIFIED",
  "evidence_reference": "DEMO_EVIDENCE_001",
  "checked_at": "2026-02-01T10:00:00Z"
}
~~~

Dummy IDs and timestamps contain no real personal data. Evidence can still be sensitive because it links to a matter; enforce dedicated IAM and retention.

### 29.3. Reviewing Exceptions on Time

Long-lived holds lacking reviews require escalation, never quietly treating "active" as exempt from periodic reassessment.

## 30. Case Study: Delivery Dispute with Multiple Copies

### 30.1. Context

Order Platform runs:

- Order Service and PostgreSQL.
- Fulfillment Service and `delivery_events`.
- Support tickets and attachments.
- Partner API.
- Redis cache.
- Kafka/DLQ and object event archive.
- BI/reporting warehouse.
- APM/logging.
- Scheduled backups.
- Test/staging using synthetic fixtures.

A dispute involves **`DEMO_ORDER_101` and `DEMO_ORDER_102`** within a defined window. The data owner learns an authorized role evaluated a delivery-evidence preservation demand. Meanwhile, the retention worker is about to purge several eligible fields.

### 30.2. Initial Risks

- Purge jobs do not check holds.
- Partner holds address copies outside Orders DB.
- Email/ticket attachments risk auto-deletion.
- Current order state omits intermediate status changes.
- BI exports raw addresses unneeded for reports.
- Backups hold older versions capable of restoring deleted data.
- Operators have DB roles permitting reading all evidence.

### 30.3. Designing the Hold Scope

| Item | Illustrative decision |
|---|---|
| Case | `CASE_DEMO_DELIVERY_001` |
| Orders | 101 and 102, necessary versions/states |
| Events | Delivery events within relevant period |
| Ticket | Directly linked support cases |
| Attachments | Relevant proof-of-delivery |
| Partner | Evidence copies per contract/decision scope |
| Warehouse | Do not auto-keep all raw BI rows; evaluate relevant subsets |
| Cache | Do not freeze all Redis if authoritative originals suffice |
| Backup | Review preservation needs and options separately |
| Access | Case reviewers within exact scope; operators lack default `READ_RAW` |
| Review | Milestones per case owner, not forever |
| Release | Approval, multi-hold check, retention re-evaluation |

This is a learning exercise; real scope must be approved per actual matter.

### 30.4. Execution Sequence

1. **Intake:** verify request, basis, case, and approver.
2. **Catalog lookup:** locate sources/fields/copies and sensitivity.
3. **Preservation plan:** select artifacts/versions/timestamps and method, clarifying unrelated items.
4. **Coordinate deletion:** protect in-scope data at race points with retention jobs.
5. **Propagate:** DB, document store, event archive, and vendors per decision.
6. **Verify:** record per-adapter outcomes, integrity/provenance, and errors.
7. **Restrict:** case review RBAC/ABAC; do not open BI/marketing access.
8. **Operate:** monitor new data, multiple holds, permissions, and reviews.
9. **Release:** decide released scope and effective timestamp.
10. **Resume lifecycle:** re-evaluate retention, purge/restrict unneeded data, update evidence.

### 30.5. A Timeline

~~~text
T1: Order 101 completes delivery; retention trigger recorded.
T2: Related dispute received for assessment.
T3: Hold approved for specific scope.
T4: Retention worker inspects; detects active hold and skips purging held portion.
T5: Partner/document adapters apply preservation; one adapter reports failure.
T6: Retry and escalation; confirm corresponding scope only once sufficient evidence arrives.
T7: Hold A released; Hold B on attachment remains active.
T8: Retention worker re-evaluates; skips attachment still under Hold B.
T9: Hold B released; data with no remaining retention basis is processed per policy.
~~~

### 30.6. Lessons from This Case

- Holds can arrive **after retention triggers**.
- Never use one DB-wide boolean.
- Copy scope matters, yet does not force preserving every copy.
- One failing adapter must never report false success.
- Multi-hold releases must account for overlaps.
- BI and partner access do not automatically expand.
- Evidence and retention policies must be re-evaluated post-release.

## 31. Common Mistakes

| Mistake | Why insufficient | Remediation |
|---|---|---|
| "Hold means keep everything forever" | Lacks scope/reviews | Basis, asset/field/time scope, and release |
| "Any complaint triggers legal hold" | Lacks authority verification | Intake and legal review |
| "Setting `held=true` on a row is enough" | Misses multiple holds and copies | Registry + associations |
| "Holds legitimize any processing" | Retention does not grant new purposes | Purpose/access restrictions |
| "Every legal staffer reads all evidence" | May be over-privileged | Case/role/field scope |
| "Archive = preserve" | May lose versions/provenance | Preservation plan and verification |
| "Backups definitely hold enough evidence" | May expire or miss records | Inventory, test restores, scoped preservation |
| "Hashes prove provenance" | Hashes verify neither source nor authority | Chain of custody and audits |
| "WORM equals compliance" | Technical immutability creates no basis | Owners, scope, and retention |
| "Releasing one hold deletes the row" | Other holds or purposes may remain | Re-evaluate effective holds and policies |
| "Review date = auto-release" | Lacks release decision | Escalation and authority |
| "Disable retention scheduler globally" | Over-retains unrelated data | Scope-specific exceptions |
| "Log full evidence into audits" | Duplicates sensitive raw data | Safe metadata |
| "Legal hold removes masking needs" | Different reviewers have different permissions | Raw original + redacted review copy |
| "Operator who preserves can also export" | Conflates operations | Separate permissions |
| "Sent notice to vendor means preserved" | Lacks execution evidence | Appropriate ACK/verification |
| "Old events can replay forever" | May recreate deleted data | Reconcile lifecycle policies |
| "Deletion jobs need not check holds" | Purges can destroy preserved data | Atomic checks/coordination |
| "Check holds once at candidate step" | Races before commit | Revalidation/versions/locks |
| "Field-scoped hold keeps whole DB" | Over-retention | Fragment/version scope |
| "Active hold means ignore data subject request" | Specific obligations need evaluation | Authorized conflict review |
| "No hold means delete immediately" | Other retention may apply | Normal retention re-evaluation |
| "Restore backup and serve immediately" | May undo deletion/hold decisions | Restore reconciliation |
| "Primary test PASS means all copies PASS" | Sinks have separate lifecycles | Per-adapter/scope tests |
| "Basis lives in the hold name" | Identifiers do not prove approval | Decision references |
| "YAML policy enforces itself" | Jobs/DB may ignore policy | Runtime tests and evidence |

## 32. Practical Exercise: Building a Legal Hold Lifecycle for Order Service

An organization uses:

~~~text
orders(
  order_id,
  customer_id,
  order_status,
  shipping_address,
  payment_reference,
  completed_at,
  deletion_eligible_at
)

delivery_events(
  event_id,
  order_id,
  event_type,
  event_time,
  metadata
)

support_tickets(
  ticket_id,
  order_id,
  note_body,
  attachment_reference,
  closed_at
)
~~~

Data flows further through caches, brokers, object storage, backups, BI, and shipping partners.

Assume:
- **`HOLD_A`** is approved for `order_101` and `order_102` regarding delivery.
- **`HOLD_B`** is approved for `order_101`'s attachment.
- Certain address fields reached normal retention milestones.
- A partner holds a copy of proof-of-delivery.
- An old backup still contains `order_101`.
- Support wants to use held records to train a ticket-summarization AI.
- An individual submits a data deletion request.

### 32.1. Tasks

1. Specify **purpose, scope, and legal review placeholders** for `HOLD_A`/`HOLD_B`.
2. Design minimal hold registry, association, and audit tables.
3. Propose distinct permissions for requester, approver, operator, reviewer, and auditor.
4. List sources/copies requiring **evaluation**, without defaulting to preserving everything.
5. Define how to distinguish originals, working copies, and disclosure copies.
6. Specify mechanisms preventing races between hold approval and purges.
7. Describe handling when a document adapter fails.
8. Describe releasing `HOLD_A` while `HOLD_B` remains active.
9. Describe retention re-evaluation upon releasing the final hold.
10. Design backup restore procedures preventing re-exposure of deleted data.
11. Analyze the individual's deletion request and where authorized review is needed.
12. Explain why **AI training is not automatically allowed** simply because tickets are held.
13. Design at least 8 tests covering denials, multiple holds, concurrent deletion, adapter failure, and restore.
14. Propose acceptance metrics and evidence.
15. Document residual risks and limits when a vendor provides only confirmation without technical verification.

### 32.2. Suggested Matrix

| Asset | `HOLD_A` | `HOLD_B` | Decision after A releases |
|---|---|---|---|
| `order_101` delivery fields | Yes | Per specific scope | Re-evaluate retention if no basis remains |
| `order_102` delivery fields | Yes | No | Re-evaluate retention |
| `order_101` attachment | Possibly per approved scope | Yes | Keep preserved due to B |
| Marketing preference | Not by default | No | Normal retention |
| BI aggregate | Evaluate separately | Not by default | Keep only under another purpose/obligation |
| Partner proof-of-delivery | Per scope/contract | Possibly per case | Check vendor/decision |
| Backup snapshot | Assess preservation strategy | Do not auto-keep entire backup | Follow backup/hold policy |

### 32.3. Sample Tests

~~~text
GIVEN HOLD_A is approved for order_101
WHEN the retention worker attempts a purge
THEN scoped evidence is preserved

GIVEN order_999 is not held
AND its retention policy marks it deletion eligible
WHEN the same worker runs
THEN order_999 is not retained solely because HOLD_A exists

GIVEN HOLD_A and HOLD_B protect an attachment
WHEN HOLD_A is released
THEN the attachment remains protected by HOLD_B

GIVEN a purge candidate was selected before HOLD_A became effective
WHEN deletion commit is attempted
THEN effective hold state is revalidated and scoped deletion is blocked

GIVEN a vendor preservation request is acknowledged but not verified
WHEN compliance dashboard reports status
THEN it does not claim a verified technical hold without evidence

GIVEN the last hold is released
WHEN lifecycle decision is recalculated
THEN other valid retention justifications are evaluated before deletion

GIVEN an old snapshot is restored
WHEN current hold/deletion ledger is reconciled
THEN held evidence remains protected and deleted data is not re-exposed

GIVEN an AI pipeline asks to reuse held support notes for training
WHEN purpose authorization is evaluated
THEN no automatic authorization is granted from hold status alone
~~~

### 32.4. Acceptance Evidence

- Hold approval/case/scope version.
- Source/copy inventory and custodian review.
- Per-adapter preservation results.
- Integrity/provenance/chain-of-custody references.
- Access/role and export audits.
- Multi-hold tests and release records.
- Retention re-evaluation results.
- Backup restore rehearsals.
- Vendor evidence and limitation notes.
- Monitoring for overdue reviews, failed adapters, and deletion lag.
- Conflict resolution decisions when erasure requests arrive.

Never use real customer records in exercises; all IDs are illustrative.

## 33. Legal Hold Implementation Checklist

- [ ] Intake captures clear requester, case, authority, and purpose.
- [ ] Authorized approvers exist; holds never auto-create from keywords.
- [ ] Hold scope specifies assets, records, fields, versions, timeframes, and custodians.
- [ ] Review dates and release conditions exist; never hold forever due to missed reviews.
- [ ] Hold registry tracks decision references and policy versions.
- [ ] Unnecessary raw evidence is excluded from registries/audits.
- [ ] Data catalogs and classification still apply to held data.
- [ ] `PRESERVE`, `READ`, `REVIEW`, `EXPORT`, and `RELEASE` permissions are properly separated.
- [ ] Case reviewers view only relevant evidence within approved scope.
- [ ] Chain-of-custody, provenance, and integrity evidence exist where needed.
- [ ] Originals and working/disclosure copies are separated.
- [ ] Preserved originals are never altered when generating masked review copies.
- [ ] All known copy locations are evaluated instead of defaulting to preserving everything.
- [ ] Backups, snapshots, and immutable objects follow preservation plans.
- [ ] Emails, logs, attachments, and unstructured data are inventoried.
- [ ] Queues/CDC/replays neither re-expose deleted data nor break preservation.
- [ ] Retention workers check active holds prior to purge with concurrency control.
- [ ] Unknown states fail safely with retries/escalation, never failing open.
- [ ] Multiple holds use association tables; releasing one never deletes mistakenly.
- [ ] Releases always trigger re-evaluation of remaining holds and retention/purposes.
- [ ] Out-of-scope purposes are blocked from reading/AI training/marketing.
- [ ] Individual erasure requests undergo review when conflicting with obligations.
- [ ] Partners/SaaS have aligned scope, notices, permissions, and evidence.
- [ ] Per-adapter statuses distinguish `SENT`, `ACK`, `APPLIED`, and `VERIFIED`.
- [ ] Retries/idempotency and scope versions are tested.
- [ ] Global success is never reported while critical adapters fail.
- [ ] Restore rehearsals reapply active hold/deletion/access decisions.
- [ ] Metrics track overdue reviews, over-retention, release lag, and access violations.
- [ ] Tests use synthetic data without copying real evidence into CI logs.
- [ ] Audits/evidence document who decided, who executed, and remaining gaps.
- [ ] Specific legal requirements are evaluated per jurisdiction/matter by authorized roles.
- [ ] Policies are verified at runtime, not just correct in docs or YAML.

**Remember:** A **legal hold** is a **substantiated, scoped preservation mechanism** aligned with retention policies rather than replacing data minimization. Systems must know **why data is kept, which parts, who has access, which copies are relevant, when to review, and who authorizes release**. Preserve evidence/integrity while preventing retention or reuse outside scope. Once a hold ends, **re-evaluate all remaining active holds, purposes, and obligations before resuming the lifecycle**, backed by tests and evidence spanning databases, logs, documents, backups, partners, and replays.
