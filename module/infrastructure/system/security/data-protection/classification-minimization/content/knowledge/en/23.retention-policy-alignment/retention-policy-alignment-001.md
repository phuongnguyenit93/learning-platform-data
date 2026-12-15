# Retention by Classification

## 1. What Is Retention by Classification?

**Retention by classification** is the practice of designing, enforcing, and verifying data retention periods while accounting for **classification labels, data categories, processing purposes, preservation obligations, business lifecycles, and derived copies**. Labels such as PUBLIC, INTERNAL, CONFIDENTIAL, or RESTRICTED can determine **protection levels, access conditions, storage methods, export restrictions, and disposal measures**; however, **they do not by themselves determine the number of days or years data must be retained**. Two assets with the same CONFIDENTIAL label may have different retention periods because one asset is a transaction record that must be retained to fulfill a valid obligation, whereas the other is merely a temporary data copy in a cache.

For example, a phone number used to coordinate delivery may no longer be needed for the **delivery contact purpose** once the order is completed and related issues have been resolved. Meanwhile, a **transaction record** may need to continue being retained for another approved purpose or applicable obligation. If both share the CONFIDENTIAL label and the system applies a blanket retention rule of "keep for 7 years," the phone number risks being retained longer than necessary. Conversely, arbitrarily setting "all RESTRICTED data is kept for only 24 hours" may cause the organization to accidentally delete documents subject to valid retention obligations.

The lesson **"Retention by Classification"** belongs to the **Retention Policy Alignment** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The scope of this module is designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; learners apply masking, collection restriction, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle. This lesson focuses on **properly aligning labels with retention**, turning keep/delete decisions into operational and verifiable rules rather than using a label as a simple day-counting clock.

### Learning Outcomes

After this lesson, learners can:

1. Explain the relationship and boundaries between **data classification**, **purpose limitation**, **storage limitation**, **records retention**, and **deletion**.
2. Determine retention by **record class, field, purpose, state, and business event**, rather than a single shared TTL per label.
3. Design a **retention matrix**, start-of-clock rules, termination points, retention exceptions, and policy precedence.
4. Apply labels and retention across databases, object storage, queues/DLQs, caches, search/indexes, logs, AI data, exports, staging, partners, and backups.
5. Handle **legal holds, disputes, immutable records, valid erasure requests, and restores** without arbitrarily deleting or over-retaining data.
6. Express policies in YAML and enforce them via policy-checking services and lifecycle jobs with dry-run mode and minimal auditing.
7. Build negative tests, monitoring metrics, and change governance plans across the entire pipeline.

## 2. Distinguishing Classification Labels from Retention Schedules

**Classification** answers: "If the data is disclosed, altered, lost, or misused, what level of protection is required?" **Retention** answers: "For what purpose or obligation is the data still needed, from when until when, where is it stored, and how is it handled once the reason for keeping it ends?" These two decisions are related, but **they do not replace one another**.

| Dimension | Classification | Retention |
| --- | --- | --- |
| Primary inputs | Sensitivity, data category, impact, context | Purpose, business operations, obligations, start/end events |
| Core question | Who may access it and what safeguards are needed? | When is there no longer a reason to retain the data? |
| Output | Label, category tags, access/handling controls | Duration/trigger, disposition, owner, hold, and evidence |
| Changes when | Content becomes more sensitive, downgrade is approved, recipients are added | Purpose ends, new obligation arises, dispute occurs, valid deletion request arrives |
| Copies | Labels and permissions must follow copies/derivatives | Each copy has its own appropriate purpose and retention schedule |
| Common mistake | Low label means everyone has access | High label means early deletion or always keeping long-term |
| Verification | ACL, DLP, encryption, sharing tests | TTL/jobs, data map, holds, delete/restore evidence |

### 2.1. Label Scales Are Internal Examples Only

PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED can be used for illustration. No fixed label scale automatically determines **retention obligations under every regulation**. PUBLIC content may still require version management and draft disposal; RESTRICTED data may consist of temporary data requiring early deletion or records requiring long-term preservation under a valid obligation.

### 2.2. Retention Does Not Mean Always Keeping Raw Data

If the business only needs a **verification result**, it is not necessarily required to keep the original document image for the same duration. If only aggregate counts are needed, an appropriate aggregate can be computed and the detailed records handled per policy. It is necessary to evaluate the **identifiability, purpose, and obligations** of derived copies, rather than automatically calling masked, tokenized, or aggregated data anonymous.

### 2.3. Encryption and Masking Do Not Replace Deletion Obligations

Encryption protects data during its lifetime. Masking can reduce visible data, but a value masked in the UI may still remain intact in the database, logs, backups, or model prompts. When the retention period ends, an **approved disposition** must be executed; "already encrypted" cannot be treated as a reason to keep all copies indefinitely.

## 3. A Multi-Dimensional Retention Decision Model

A retention decision should be based on a combination of factors:

**Retention decision = record class + active valid purpose + business event + applicable retention obligation + valid exception + rights-request status + storage location + policy version.**

Classification contributes **protection levels and controls during retention or disposal**, without replacing the remaining variables.

| Attribute | Meaning | Example |
| --- | --- | --- |
| **Record class** | Group of assets with similar obligations | Order, delivery contact, API log, support file |
| **Classification/category** | Impact label and specific data category | CONFIDENTIAL + personal_contact |
| **Purpose** | Permitted reason for processing/retention | Order fulfillment; handling complaints |
| **Source of record** | Authoritative store and version | ShipmentService v14 |
| **Retention anchor** | Event that starts the clock | Order completed, contract expired, ticket closed |
| **Duration/criteria** | Time period or termination criteria | Duration defined by approved policy |
| **Exception/hold** | Condition temporarily suspending disposal | Approved dispute, legal hold |
| **Disposition** | Disposal, deletion, verified anonymization, or archival transfer | Delete temporary copy; retain authorized record |
| **Storage tier** | Source, cache, index, archive, backup | Object store, DB, DLQ |
| **Recipient/processor** | Recipient/processor and responsibilities | Assigned shipping partner |
| **Owner/reviewer** | Person accountable for decisions and review | Data owner, records/privacy/legal |
| **Evidence** | Proof of approval and execution | Policy ID, job run ID, verification result |

**Do not select retention duration from a client-supplied field** such as label=PUBLIC or purpose=testing. Policies must rely on a verified, authorized, and versioned registry and state.

### 3.1. Units of Time and Timezones Must Be Explicit

A "90-day" rule must specify when counting starts, whether it uses **calendar days or a 90×24-hour duration**, whether the start day is included, the applicable timezone, and what happens when events arrive late. For obligations counted in years or fiscal period ends, calendar-based computation often differs from adding a fixed number of seconds. Never write code that arbitrarily adds a number of days without defining the semantics in policy.

### 3.2. Field-Level Deletion May Differ from Record-Level Deletion

An order may continue to exist to meet reconciliation obligations without needing to keep the **delivery-specific phone number** for that entire period. Where architecture allows, design **field-level retention** or split tables/assets by purpose; avoid locking all attributes of an entity to the longest duration merely because they sit in the same record.

## 4. Retention Matrix: Illustrative Example

The table below uses **assumptions for an e-commerce system** and does not prescribe legal retention years under any specific jurisdiction. Specific durations must be determined by business function, applicable obligations, and actual approval processes.

| Asset/record class | Example label/category | Purpose | Anchor | Disposition after retention conditions end |
| --- | --- | --- | --- | --- |
| Order delivery contact | CONFIDENTIAL / personal_contact | Delivery and resolving delivery issues | Order completion and end of related tasks | Delete or minimize unnecessary fields per policy |
| Transaction/reconciliation record | CONFIDENTIAL / financial_record | Proof and reconciliation of transactions | Transaction/cycle defined by policy | Retain for approved period; process when expired |
| Temporary document upload image | RESTRICTED / identity_document_possible | Verification for a single task | Verification complete or upload cancelled | Delete temp file and related thumbnails/OCR |
| Support ticket notes | CONFIDENTIAL or RESTRICTED by content | Ticket resolution | Ticket closed and related needs ended | Delete/minimize data per applicable conditions |
| Technical log without payload | INTERNAL or higher depending on linkability | Error diagnostics/security monitoring | Event recording time | Lifecycle TTL and exception controls |
| Raw error log with policy-violating PII | Possibly temporary RESTRICTED | No valid purpose to retain raw data | Incident detected | Restrict access, fix ingestion pipeline; clean backlog |
| Queue message | Per payload label/category | Asynchronous job processing | Message created/acked/retried | TTL, cleanup, and redrive limits |
| DLQ/poison message | Per content and risk | Error investigation within valid window | Message moved to DLQ | Dispose once no longer needed, never keep indefinitely |
| RAG chunk/embedding | Inherited/evaluated from source | Search within authorized scope | Source ingest/version | Delete/reindex when source expires or permissions change |
| Temporary CSV export | Per actual fields/records | Deliver file to authorized recipient | Job completed or cancelled | Expire link, delete temp file and cache |
| Backup/snapshot | Per data contained in copy | Recoverability | Snapshot date/backup cycle | Backup expiry, restore safeguards, and reapplying deletions |
| Synthetic test data | Per risk of containing real data/secrets | Functional testing | End of test session or environment | Clean up fixtures, avoid copying production |

**Reading the table correctly:** one label appearing in multiple rows can lead to **multiple different retention rules**. A single data row may also serve multiple purposes, but secondary purposes must be **validly reviewed** and must not be added ad hoc to keep data longer.

### 4.1. Example: Two Records Both Labeled CONFIDENTIAL

**ShipmentContact** holds a contact number for delivering an order. **InvoiceRecord** holds transaction amounts for accounting obligations or approved records. Once delivery finishes, delivery contact data can be disposed of earlier while the invoice remains retained. If any contact field on the invoice is genuinely still required, it must be determined separately. Do not keep the entire CustomerProfile just because "the order still has history."

### 4.2. Example: Two Records Both Labeled RESTRICTED

A temporary secret accidentally logged and an evidence file under a preservation requirement may both be rated RESTRICTED yet have different dispositions: **the secret requires incident handling/revocation and rapid backlog cleanup**, whereas the evidence file must be strictly protected throughout its valid retention window. A blanket TTL of "RESTRICTED = 1 day" or "RESTRICTED = 10 years" cannot be applied to both.

## 5. Designing Retention Anchors and Start/End Conditions

An **anchor** is the reference point for calculating duration or triggering a retention event. Choosing the wrong anchor can cause jobs to delete data prematurely or retain it longer than intended.

| Anchor type | Example | Risk if misdefined |
| --- | --- | --- |
| **Created at** | Temporary file created on upload | Pending uploads keep files alive too long if dates reset |
| **Last business activity** | Support task with new interaction | A technical ping extends TTL indefinitely |
| **Case closed** | Ticket completed | Reopening may alter the period if policy allows |
| **Order fulfilled** | Delivery finished | Relying on unverified delivery state or late events |
| **Contract terminated** | Contract expired | Multiple conflicting end dates across systems |
| **Verification completed** | Identity/document check done | Keeping raw documents long when only the result is needed |
| **Data subject request** | Verified valid deletion request | Confusing the request date with the required fulfillment deadline |
| **Regulatory event** | Period/report close per applicable obligation | Choosing wrong period or calendar unit |
| **Hold release** | Termination of a legal hold | Not defining how the underlying original rule resumes |

### 5.1. Do Not Misuse `last_updated_at`

If a job updates a `last_updated_at` column every day just to track synchronization, calculating retention from this column can **indefinitely reset the retention period**. A **meaningful business anchor** emitted by an authoritative source must be used, and unrelated technical updates must not extend retention.

### 5.2. When a Record Is Reopened

Reopening a ticket may resume an approved purpose, but it does not automatically extend all related data. Policies must specify **when an anchor changes**, which record classes are affected, and how to validate the reopen reason, permissions, and evidence. Do not resurrect already-deleted data just to reopen a task if no retention basis remains.

### 5.3. Criteria Instead of a Fixed Date

Rules may state "retain until delivery is complete and no open issues remain, then apply the approved additional period." This is **criteria-based retention**, requiring state-determination logic. Avoid leaving records in an "unconfirmed completion" state indefinitely due to missing events; monitor records with missing anchors or overdue evaluations.

## 6. Multiple Purposes and Conflicting Retention Periods

An asset may serve multiple valid purposes. For example, a transaction record serves both order fulfillment and required recordkeeping. Do not simply take the **longest retention of the entire object** when fields can be separated or purpose-specific records created.

### 6.1. Decision Process

1. Identify **all currently valid purposes** for each field/record class.
2. Identify the **retention rules and processing conditions** for each purpose.
3. Distinguish **authoritative business originals, secondary copies, exports, and derived data**.
4. Evaluate **preservation obligations, holds, and deletion/restriction requests**, with decisions from authorized roles.
5. If a valid retention purpose remains, **restrict access and data use strictly to that purpose**; never treat retention as permission for reuse.
6. For fields not needed by the remaining purpose, **remove or separate** them rather than retaining the full entity.
7. Once all retention reasons end and no applicable hold/exception exists, execute disposition and verify across related copies.

### 6.2. Retention Does Not Legitimize a New Purpose

"Still retained for accounting obligations" does not automatically permit using an invoice phone number for marketing, AI profiling, or sharing with a new analytics partner. **Allowed processing** is an independent decision from **allowed storage**. Conversely, the end of an operational purpose does not mean deleting all records when a valid retention obligation remains; **processing may be restricted** for the required period.

### 6.3. When Must Review Be Escalated?

Conflicts between deletion requests, preservation obligations, disclosure duties, disputes, and processing conditions require review by **Privacy/Legal/Records or an authorized role**. Engineering should not pick whichever rule is most convenient. Every exception must have a scope, rationale, review date, and owner.

## 7. What Does Classification Affect During Retention?

Classification guides **protection obligations** for as long as the data exists.

| Stage | Classification-linked control | Notes |
| --- | --- | --- |
| **At rest** | Encryption, storage isolation, key management, IAM | Encryption does not shorten retention |
| **Access** | Need-to-know, ABAC/RBAC, record/field scope | A label alone does not grant access |
| **Copying/sharing** | Restrictions on exports, recipients, channels, approvals | Copies have their own retention/owner |
| **Observability** | No raw PII/secrets in logs, scoped audit | Metadata can still be sensitive |
| **Archive** | Stricter access limits, restricted retrieval, integrity checks | Archive is still data retention, not deletion |
| **Legal hold** | Scoped disposition lock, narrow viewing rights | Hold is not a license for arbitrary uses |
| **Disposal** | Secure deletion suited to medium, key/media handling | Never claim all copies deleted without evidence |
| **Restore** | Reapply labels, ACLs, deletions, and retention | Old backups may hold outdated policies/labels |

A higher label may trigger **stricter disposal approval workflows or destruction evidence**, but it does not determine whether data lives longer or shorter. Downgrading a label must pass an evaluation of actual content, especially for redacted, aggregated, or derived copies.

## 8. Data Flow Map and Retention Control Points

~~~mermaid
flowchart TD
    INPUT[Purposeful collection point] --> VALIDATE[Field allowlist and classification]
    REG[Registry: purpose, owner, rule, legal hold] --> POLICY[Retention policy engine]
    VALIDATE --> SOURCE[(Labeled source store)]
    SOURCE --> API[Authorized APIs and consumers]
    SOURCE --> EVENT[Minimal message DTO]
    SOURCE --> FILES[(Files, previews, OCR)]
    SOURCE --> INDEX[(Search, vector, AI cache)]
    SOURCE --> BI[Aggregates and reports]
    API --> EXPORT[(Temporary export/download)]
    EVENT --> QUEUE[(Queue, retry, DLQ)]
    FILES --> POLICY
    INDEX --> POLICY
    BI --> POLICY
    EXPORT --> POLICY
    QUEUE --> POLICY
    SOURCE --> POLICY
    POLICY --> CHECK{Current policy, valid anchor, and no hold?}
    CHECK -->|Not yet| PROTECT[Limited retention and review]
    CHECK -->|Retention conditions ended| DISPOSE[Delete, minimize, archive per disposition]
    DISPOSE --> VERIFY[Verify and minimal evidence]
    SOURCE --> BACKUP[(Backup/snapshot)]
    BACKUP --> RESTORE[Restore process reconciling permissions and deletions]
    RESTORE --> POLICY
    API --> PARTNER[Contracted and scoped partner or SaaS]
    PARTNER --> VERIFY
~~~

This diagram represents a target architecture; not every system has all components. The goal is to identify **copy creation points**, owners, retention schedules, and verifiability. A CSV export, thumbnail, OCR transcript, or embedding is a **derived asset** and does not disappear when a source row is deleted unless a corresponding workflow handles it.

### 8.1. Minimize Before Storing

Even the best retention cannot fully fix over-collection at intake. If a service only needs to know whether an order was delivered, it should not store addresses and contact numbers in every message. If an AI model only needs a status, do not send a raw profile into the prompt. **Reducing fields and copies before creation** makes deletion simpler, cheaper, and less prone to lingering data.

### 8.2. Data Lineage for Deletion

Each asset should be able to answer: **where was it copied, what was extracted from it, who received it, and what versions currently exist?** References can be recorded instead of raw content; the catalog and lineage themselves require access controls and retention because metadata can still link to individuals.

## 9. Designing a Retention Policy Registry

A policy registry must define **rules**, not just a number-of-days column in a database. A policy record should include:

| Field | Role |
| --- | --- |
| Policy ID, version, effective_at | Distinguishes the active decision in effect |
| Record class, scope, and owner | Identifies which objects belong to the policy |
| Data classification/category | Protection level and exception screening |
| Purposes and processing review refs | Substantiates the need to retain |
| Anchor type/source | Identifies a trustworthy start event |
| Duration/criteria | Expiration formula or criteria |
| Timezone/calendar convention | Prevents date/time calculation errors |
| Disposition action | Delete, redact, verified anonymize, archive |
| Legal hold behavior | How to suspend and re-evaluate disposition |
| Downstream mapping | DB, cache, index, export, partner, backup |
| Minimum/maximum constraints | Approved bounds where applicable |
| Approver/decision record | Who holds decision authority |
| Change trigger | When re-evaluation is required |
| Evidence schema | Records verification details after job runs |

**A new policy `effective_at` does not automatically mean retroactively altering all historical records.** Migration rules are needed: which records created after what timestamp are covered, how legacy records transition, which obligations remain open, and what evidence is required. Never bulk-update TTLs from an unapproved YAML file.

## 10. Example YAML for Retention by Classification

The template below is a **hypothetical configuration for learning**, not a schema for a specific framework or a mandatory legal schedule. Durations use expression names or references rather than asserting a universal number of years for every organization.

~~~yaml
retention_policy_id: commerce-data-retention-v3
version: 3
status: APPROVED_POLICY
owner: commerce-data-governance
privacy_review_ref: reviewed-commerce-purpose-policy
records_review_ref: reviewed-records-schedule
effective_at: "2026-11-30T00:00:00Z"
timezone: Asia/Ho_Chi_Minh
classification_taxonomy:
  - PUBLIC
  - INTERNAL
  - CONFIDENTIAL
  - RESTRICTED
defaults:
  unknown_classification: REVIEW_REQUIRED
  unknown_purpose: DENY_SECONDARY_USE
  missing_anchor: QUARANTINE_FOR_OWNER_REVIEW
  missing_retention_rule: DENY_NEW_UNAPPROVED_COLLECTION
  on_policy_engine_unavailable: DO_NOT_DELETE_OR_BROADEN_ACCESS
records:
  - record_class: shipment.delivery_contact
    categories:
      - personal_contact
      - delivery_address
    expected_label: CONFIDENTIAL
    purpose_id: fulfill_assigned_shipment
    anchor:
      event_type: SHIPMENT_CLOSED
      trusted_source: shipment-service
    duration_rule_ref: approved-shipment-contact-window
    retention_scope: minimal_contact_fields
    disposition: DELETE_EXPIRED_CONTACT_FIELDS
    downstream:
      - shipment-api-cache
      - approved-carrier-contact-copy
      - operational-search-projection
    access_while_retained: assigned_shipment_only
  - record_class: order.transaction_evidence
    categories:
      - financial_record
    expected_label: CONFIDENTIAL
    purpose_id: approved-transaction-recordkeeping
    anchor:
      event_type: RECORDKEEPING_PERIOD_START
      trusted_source: accounting-system
    duration_rule_ref: approved-transaction-evidence-schedule
    retention_scope: evidence_fields_required_for_purpose
    disposition: REVIEW_THEN_DISPOSE
    downstream:
      - controlled-records-archive
  - record_class: support.temporary_attachment
    categories:
      - unstructured_personal_data_possible
    expected_label: RESTRICTED
    purpose_id: resolve_assigned_case
    anchor:
      event_type: TEMPORARY_PROCESSING_COMPLETE
      trusted_source: support-workflow
    duration_rule_ref: approved-temp-attachment-window
    disposition: DELETE_FILE_AND_DERIVED_PREVIEWS
    downstream:
      - object-preview-store
      - ocr-temp-store
  - record_class: messaging.dead_letter_payload
    categories:
      - may_contain_sensitive_fields
    expected_label: CONFIDENTIAL
    purpose_id: bounded-failure-investigation
    anchor:
      event_type: ENTERED_DLQ
      trusted_source: messaging-platform
    duration_rule_ref: approved-dlq-troubleshooting-window
    disposition: DELETE_MESSAGE_WHEN_NO_LONGER_NEEDED
    downstream:
      - messaging-retry-index
holds:
  registry_ref: trusted-hold-registry
  required_scope:
    - asset_or_record_class
    - reason_ref
    - authorized_owner
    - review_at
  hold_rule: PRESERVE_ONLY_ITEMS_WITH_ACTIVE_APPLICABLE_HOLD
backups:
  retention_rule_ref: approved-backup-lifecycle
  restore_must_reapply:
    - current_access_rules
    - approved_classification
    - deletion_or_rectification_ledger
evidence:
  record:
    - policy_version
    - asset_ref
    - action
    - disposition_reason_code
    - job_run_ref
    - verified_outcome
  prohibited:
    - raw_contact_value
    - raw_attachment_body
    - access_token
review_triggers:
  - new_record_class_or_field
  - changed_purpose_or_hold
  - changed_retention_obligation
  - new_recipient_or_storage_location
  - classification_or_category_change
  - new_ai_index_or_derived_copy
~~~

### 10.1. What YAML Alone Does Not Enforce

- Names containing **approved-** and **reviewed-** are illustrative references, **not actual proof of approval**.
- The **APPROVED_POLICY** value must be verified through an access-controlled and versioned registry; clients cannot self-assert it.
- **REVIEW_THEN_DISPOSE** requires an authoritative workflow and does not mean every single record requires manual review.
- **MISSING_ANCHOR** must not default to "keep forever"; it needs alerts, an owner, and a way to locate/repair the anchor.
- **DO_NOT_DELETE_OR_BROADEN_ACCESS** expresses fail-safe behavior when the engine errors: temporarily avoid accidental deletion, but include timeouts, escalation, and backlog tracking so prolonged errors do not turn into indefinite retention.
- **Retention rules** are more than TTLs: systems must accurately handle calendar/timezone rules, holds, derived data, exceptions, and execution outcomes.

## 11. Disposition Decision Logic and Precedence

Every system should evaluate decisions from **trusted sources**, rather than letting a cron job rely on a simplistic label-to-days lookup table.

~~~mermaid
flowchart TD
    START[Job checks asset and current policy] --> VALID{Are owner, class, purpose, anchor valid?}
    VALID -->|No| REVIEW[Quarantine / review with SLA and alerts]
    VALID -->|Yes| HOLD{Is an applicable valid hold active?}
    HOLD -->|Yes| PRESERVE[Preserve within scope, narrow access, review hold]
    HOLD -->|No| PURPOSE{Valid retention purpose/obligation remains?}
    PURPOSE -->|Yes| LIMIT[Retain minimal data for that purpose]
    PURPOSE -->|No| DUE{Disposition criteria reached?}
    DUE -->|No| WAIT[Wait for proper anchor and schedule]
    DUE -->|Yes| PLAN[Plan field/record/copy disposition]
    PLAN --> CHECK[Dry-run, conflict/version check, and approval if needed]
    CHECK --> EXEC[Execute at source and derived copies]
    EXEC --> VERIFY[Readback/reconcile and record minimal evidence]
    VERIFY --> DONE[Complete or escalate remaining items]
~~~

**Important:** the order above is a **suggested implementation model**. Applicable regulations may require specific actions or deadlines. Systems must include an authorized decision step for conflicting obligations, holds, and rights requests, rather than concluding automatically from a single `if/else`.

### 11.1. Legal Hold Is Not a Tenant-Wide Flag

A hold for a dispute should preserve only the **objects, time range, fields, and copies** actually in scope; do not default to holding **an entire tenant or all technical logs**. A hold must have a verified source, owner, basis, review date, and release process. Never allow consumers to set `legal_hold=true` to bypass TTLs.

### 11.2. Missing Rule Does Not Mean "Delete Immediately"

If a policy is missing, immediate deletion could destroy required records or evidence. Indefinite retention also violates minimization. The safe operational approach is **temporarily restricting access, requesting review, recording an UNKNOWN state, raising alerts, and resolving within an SLA**. Never treat UNKNOWN as policy compliance.

## 12. Pseudocode for Safe Retention Evaluation

The following Python-like pseudocode focuses on **pre-deletion decision-making**, protecting labels and permissions, time events, holds, multiple purposes, and minimal auditing.

~~~python
def evaluate_disposition(asset_ref, now, services):
    asset = services.catalog.get_current_with_version(asset_ref)
    if asset is None:
        return "REVIEW", "asset_not_found", None

    classification = services.labels.effective_verified_label(asset_ref)
    policy = services.retention_policy.current_for(
        record_class=asset.record_class,
        categories=asset.category_tags,
        purpose_scope=asset.registered_purposes,
    )
    if classification is None or policy is None:
        return "REVIEW", "classification_or_policy_missing", asset

    if not services.policy_integrity.is_trusted_and_active(policy):
        return "REVIEW", "policy_not_verified", asset

    anchor = services.business_events.authoritative_anchor(
        asset_id=asset.id,
        anchor_rule=policy.anchor,
    )
    if anchor is None:
        return "REVIEW", "missing_business_anchor", asset

    # Trusted hold with scope/owner/review date, never taken from client input.
    if services.holds.active_applicable_hold(asset, now):
        return "PRESERVE_RESTRICTED", "active_hold", asset

    if services.purposes.any_valid_retention_obligation(asset, now):
        fields = services.purposes.fields_needed_while_retained(asset)
        return "RETAIN_MINIMAL", "valid_remaining_purpose", (asset, fields)

    expiration = services.calendar.compute_expiry(
        anchor=anchor,
        duration_rule=policy.duration_rule,
        timezone=policy.timezone,
    )
    if not expiration.is_trusted:
        return "REVIEW", "unverified_expiry", asset
    if now < expiration.timestamp:
        return "RETAIN_MINIMAL", "not_due", asset

    # Build plan for source/derived copies; backups follow their own schedule.
    plan = services.lineage.build_disposition_plan(
        asset=asset,
        policy=policy,
        approved_action=policy.disposition,
    )
    if not services.guardrails.plan_safely_executable(plan):
        return "REVIEW", "unsafe_or_incomplete_plan", asset

    return "DISPOSE", "retention_expired", (asset, plan)


def execute_disposition(asset_ref, services):
    decision, reason, payload = evaluate_disposition(
        asset_ref, services.clock.trusted_now(), services
    )
    services.audit.metadata_only(asset_ref, decision, reason)

    if decision != "DISPOSE":
        return {"decision": decision, "reason": reason}

    asset, plan = payload
    # Do not delete directly if version/hold/permissions changed since evaluation.
    if not services.guardrails.revalidate_version_hold_and_scope(
        asset, plan
    ):
        return {"decision": "REVIEW", "reason": "state_changed"}

    run = services.disposition.create_idempotent_job(plan)
    services.disposition.execute_allowed_steps(run)
    status = services.disposition.verify_downstream_state(run)
    return {"decision": "DISPOSE", "status": status.safe_summary}
~~~

### 12.1. What Is Omitted from the Pseudocode

- It does not fully illustrate distributed transactions, idempotency, retries, concurrency, object versioning, hard/soft deletes, key management, external holds, or specific legal policies.
- **RETAIN_MINIMAL** must be genuinely enforced via field/record restrictions, scope, and review; this result code must not be used to keep all fields indefinitely.
- **DISPOSE** is not always immediate physical byte erasure: it may mean field deletion, object deletion, verified anonymization, secure erasure, or an approved records workflow depending on the asset.
- **Immutable backups** and partner copies must be handled under separate rules with accurate lag reporting. Never promise instant deletion in locations you do not control.
- Audit records must not contain raw PII, secrets, or entire records. Because an asset reference itself can link to an individual, it still requires access controls and retention.
- Production mode requires **dry-run, approval where mandatory, rate caps, circuit breakers, authorized rollback/recovery, error observability, and verification** before broad rollout.

## 13. Databases and Field-Level Retention

### 13.1. Avoid Storing Everything in One Table Under the Longest Period

A Customer or Order table may hold **delivery contact**, **payment reference**, **preferences**, **free text notes**, and analytics fields. If all attributes are only deleted when the entire record expires, temporary fields easily become over-retained.

Patterns to consider:

| Pattern | When appropriate | Trade-offs |
| --- | --- | --- |
| **Split tables by purpose** | Delivery contact and evidentiary records have different lifecycles | More complex joins/authorization |
| **Field-level deletion** | Main record is still needed while secondary fields have ended purpose | Migrations, nullable fields, indexes, and audit |
| **Minimal projection/materialized view** | Consumer only needs a subset of fields | Must refresh/delete when source changes |
| **Time-based partitioning** | Events or logs with uniform retention | Does not replace hold/exception checks |
| **Trusted TTL column** | Temporary data with a simple anchor | Prevent clients from arbitrarily setting `expires_at` |
| **Narrow-access archive** | Records must be kept but are no longer used in routine operations | Archive still needs lifecycle and restore checks |
| **Tokenized reference** | Consumer needs linkage without raw values | Mapping remains sensitive, needs permissions/retention |

### 13.2. Soft Delete Is Not Final Disposition

A `deleted=true` flag may hide data in the UI, yet raw data can remain in rows, indexes, binlogs, backups, and internal queries. Distinguish **deactivation, access restriction, soft deletion, hard deletion, and media/key disposal**. Which method applies depends on policy and verifiability; never mark COMPLETED simply because the UI hides the object.

### 13.3. Database Logs and CDC

Transaction logs, WAL/binlog, and CDC streams can contain old/new values. Retention of these artifacts must be addressed within the **backup/replication strategy** and recovery mechanisms. You cannot promise immediate per-record deletion inside every WAL segment; you must understand log age, backup chains, access controls, and destruction schedules. CDC connectors should not emit sensitive fields unnecessary for consumers.

## 14. Object Storage, Original Files, and Redacted Copies

PDFs, images, audio/video, DOCX/XLSX, or archives may contain **metadata, thumbnails, embedded objects, edit history, and third-party information**. When a file is classified RESTRICTED, you must know **whether it is an original or a derived copy** and its corresponding retention policy.

| Asset | Management conditions |
| --- | --- |
| **Original upload** | Source, purpose, permissions, version, retention |
| **Preview/thumbnail** | Derived label, TTL, and deletion when original no longer serves the purpose |
| **OCR/transcript** | New text data, searchable, separate retention |
| **Redacted export** | Verify text layer/metadata/embedded files removed; check residual linkability |
| **Archive** | Not a dumping ground; still requires access controls and disposal schedule |
| **Presigned download URL** | Link TTL does not equal object retention |
| **Object version/snapshot** | Deleting the current object may leave noncurrent versions |
| **Replica/cross-region copy** | Must be listed in data map with appropriate retention and permissions |

**Specifically:** a redacted file may be kept under a different purpose than the original; do not automatically downgrade its label or extend retention just because "data was masked." For PDFs, drawing black boxes does not guarantee the underlying text layer was removed. Evidentiary copies requiring verification integrity may need separate protection; minimized release copies do not necessarily replace evidentiary originals.

## 15. Queues, Event Streams, DLQs, and Retention

Message payloads can carry personal data or secrets and spawn multiple copies across **broker replicas, consumers, retry queues, dead-letter queues, outboxes, stream state stores, and logs**.

### 15.1. Message Retention Differs from Business Retention

A broker retaining events for a window for delivery/replay does not grant consumers the right to keep all event fields longer. A business transaction may require recordkeeping on a separate schedule; broker events should carry only **fields needed by consumers and within processing bounds**. Avoid using "full customer object" events as a default long-term store.

### 15.2. A DLQ Is Not an Indefinite Warehouse

A poison message may carry a hard-to-process payload and be routed to a DLQ. It needs an **owner, classification, debug access controls, handling window, retry policy, and disposition**. A high label does not automatically expire the message; workflows must define data reclamation once it is no longer needed for investigation.

### 15.3. Compaction and Tombstones

On brokers supporting log compaction, a tombstone is typically a **deletion signal within one mechanism**, not immediate proof that all old records have vanished from segments, replicas, archives, DLQs, and consumer storage. Physical timing depends on configuration and tooling. For valid deletion requests, **downstream copies and replay/restore** must be addressed; never report "everything deleted" merely because a null event was emitted.

## 16. Caches, Search, Analytics, and AI Have Separate Copy Retention

### 16.1. Caches Must Not Become Long-Term Raw Stores

Performance caches need **TTL/eviction**, partitioning by tenant/actor/purpose, and invalidation on deletion or label/permission changes. CDN or browser caches may persist differently from Redis/application caches. Cache keys themselves can contain PII if email or phone numbers are used directly.

### 16.2. Search and RAG

Document chunks, OCR, snippets, embeddings, and vector metadata can store sensitive information. They must have **document/version lineage**, pre-retrieval access checks, and retention rules. If a source file expires or is validly deleted, workflows must evaluate **deleting/reindexing chunks, embeddings, cached answers, and materialized snippets**. Never treat an embedding as anonymous simply because it is not plain text.

### 16.3. AI Inference, Feedback, and Fine-Tuning

An AI request can generate prompt/response logs, model traces, memory, feedback, or train/eval datasets. **Inference serving a ticket** and **fine-tuning to improve a model** can be two distinct purposes. Do not automatically feed all production prompts into train/eval just because they remain in logs; independently evaluate permissions, purpose, recipients, retention limits, and deletability.

### 16.4. BI and Aggregated Data

A monthly summary table may serve longer than raw events if the **aggregated content is genuinely needed and poses no uncontrolled re-identification risk**. When replacing raw data with aggregates, verify scope, small groups, joinability with other sources, and intended use. "No names" does not automatically mean "no personal data involvement."

## 17. Logs and Audits: Keep Evidence Without Keeping Excess Payload

Logs may be needed for security, operations, or proving a decision, but **should not be a copy of the database**. Retention rules by classification must distinguish metadata logs from logs containing sensitive payloads.

| Log needed for | Minimal usable evidence | Not needed by default |
| --- | --- | --- |
| Access investigation | Actor/ref, asset, action, decision, time, policy version | Document contents |
| Deletion job | Asset ref, rule, job ID, result, timestamp | Raw deleted values |
| API errors | Request ref, endpoint pattern, error code, latency | Tokens, full request/response |
| DLQ handling | Message ref, schema, reason, status, owner | Sensitive payload in dashboards |
| AI observability | Use case, model version, token count, latency, rule | Raw prompts, tool results, outputs |
| Retention reporting | Totals eligible, processed, failed, exceptions | Full PII listings in broad channels |

**Audit evidence also has its own retention and access controls.** Deletion logs cannot be kept indefinitely solely to prove "already deleted"; need, obligations, scope, and evidence retention periods must be defined. Retaining evidence for a valid period must not resurrect full deleted business data.

### 17.1. Most Common Data-Leaking Implementation Mistakes

- Debug statements printing record JSON right before deletion.
- Logging query strings containing presigned URLs or bearer tokens.
- Error tracking capturing entire payloads when a parser fails.
- Deletion jobs generating CSV reports with old/new values.
- AI/ETL traces retaining raw inputs even after the primary service deletes them.
- Test scripts copying production PII to reproduce retention bugs.

Prefer **logging event IDs, statuses, reason codes, and metrics**; if an investigation requires opening raw data, use an approved, time-bounded workflow.

## 18. Backups and Disaster Recovery: The Hard Spot of Retention

Backups exist to restore systems after failure. They can contain multiple versions and data deleted from the application after the snapshot timestamp. **Backup retention is typically managed at the snapshot/chain level**; you cannot assume deleting a product record immediately alters every immutable backup.

### 18.1. Required Controls

1. Backups have a **recovery purpose, approved retention schedule, owner, and access controls**.
2. Maintain a map of snapshots, replicas, archives, and storage locations; do not overlook cross-region copies.
3. Restrict using backups for analytics, testing, or out-of-process sharing.
4. Execute **backup expiration** on schedule with destruction mechanisms suited to the storage medium.
5. Maintain a **deletion/rectification/ACL/classification ledger** to reapply changes upon recovery.
6. During **restore drills**, before opening access, reapply revoked permissions, valid deletions, and updated labels/rules.
7. Record restore evidence and any time-bounded/owned exceptions; never claim "deleted from all backups" when only the source row was deleted.

### 18.2. Legal Holds and Immutable Backups

A hold may require protecting a specific dataset, but should not be used to automatically retain **all backups and all records** indefinitely. For immutable backups, assess the ability to identify targeted data, scope isolation, access restrictions, and review schedules. These decisions require record owners and authorized roles rather than letting jobs interpret the law.

### 18.3. Preventing Data "Resurrection" After Restore

If restoring a snapshot from before a valid deletion or rectification request, old values can reappear. Restore procedures must **reconcile against a ledger/timeline newer than the snapshot**, run reconciliation, and block consumers/exports from serving stale records until verified.

## 19. Legal Holds, Disputes, and Retention Exceptions

A **legal hold** or other preservation obligation is a substantiated decision to suspend disposition for **necessary assets/scope**. It is not equivalent to "stop all retention jobs for the entire organization," nor does it permit using the data for arbitrary purposes.

| Hold component | Information to control |
| --- | --- |
| Hold ID and owner | Who created/maintains it, authorized role |
| Reason ref and basis | Do not place raw case details in broad channels |
| Scope | Asset, record class, time period, fields, systems/recipients |
| Applied at and `review_at` | When it takes effect and when it is re-evaluated |
| Controls | Narrow access, integrity, encryption, audit |
| Release condition | Who decides release, when, and with what evidence |
| Relation to disposition | Which rules are paused, which rules still proceed |
| Partner notice when needed | Which parties must temporarily preserve data per contract/obligation |

### 19.1. When a Hold Is Released

Do not automatically start a new retention period **from the hold release date** unless policy permits. Recalculate the original anchor, duration, and remaining valid purposes; expired items may become **immediately due for processing after review**, or require a dedicated approved workflow. Hold changes must trigger re-evaluation.

### 19.2. When a Deletion Request Arrives During an Active Hold

A deletion request must be received and evaluated; if a valid preservation basis applies to part of the data, distinguish the **narrowly retained, restricted portion** from the **portion with no remaining retention basis**. Do not default to holding all fields or treating the deletion request as invalid. Scope, response duties, and processing timelines depend on applicable rules and authority.

## 20. Erasure Requests, Consent Withdrawal, and Individual Rights

Retention is **one part of governance** and does not replace transparency obligations or rights mechanisms under applicable law. Requests may cover erasure, rectification, processing restriction, objection, withdrawal of consent where applicable, and other rights; **not all requests have identical consequences**.

### 20.1. Distinguishing Events

| Event | Do not automatically infer | Actions to evaluate |
| --- | --- | --- |
| User deletes account | All retention obligations end immediately | Identify remaining valid purposes, minimize data, process deletions |
| User withdraws consent for purpose A | Data for purpose B must also be deleted | Stop processing in scope, review related data |
| A contract terminates | All transaction records are deleted | Calculate per anchor, obligations, holds, and other rules |
| Ticket closed | No dispute records or obligations remain | Apply policies for ticket, attachments, logs, reports |
| Valid erasure request | Backups disappeared instantly | Coordinate downstream, backups, and evidence |
| Data collected outside purpose detected | Adding a notice is enough | Stop improper processing path, assess backlog and remediate |

### 20.2. Evidence and Responses

It may be necessary to record **request reference, asset/purpose scope, status, policy/exception, decision, timestamps, and per-system outcomes**. Avoid keeping full identity documents or old record contents solely to prove a request was handled. Disputed or excluded cases require **substantiated reasons, authorized roles, and appropriate response handling**.

## 21. Data Retention Lifecycle in CI/CD and Operations

A rule approved in documentation **does not delete a single byte on its own**. The registry must connect to schemas, collection mechanisms, storage lifecycles, and observability.

### 21.1. During Development

- **Schema review:** new fields have an appropriate purpose, label/category, and keep/delete rule.
- **API contract:** do not collect, return, or forward out-of-scope fields; suppress raw payloads in errors.
- **Event contract:** broker, DLQ, outbox, and consumer retention align; do not serialize full entities.
- **Storage/IaC:** bucket policies, TTLs, encryption, object versions, and backup permissions are verified.
- **Data products/AI:** indexes, embeddings, and training/eval datasets have their own lineage and policies.
- **Feature flags:** new features must not silently collect data without an active rule.
- **Migrations:** policy changes include plans for legacy records and history.

### 21.2. During Periodic Job Execution

1. **Dry-run:** list references/counts of records targeted for processing, without exporting raw PII.
2. **Preflight:** verify policy is active, anchors are trustworthy, hold registry is reachable, and versions have not shifted.
3. **Scope controls:** select exact records/fields, tenants, storage classes, and downstream targets.
4. **Batch/rate limits:** prevent erroneous mass deletion caused by a new rule or bug.
5. **Execute idempotently:** reruns cause no logic errors or out-of-scope asset loss.
6. **Verify:** read back state and reconcile indexes/caches/partners where feasible.
7. **Evidence:** record action, counts, failures, rule, version, job ID, and owned exceptions.
8. **Escalate:** when anchors/holds are missing or downstream fails, never report false success.

### 21.3. Retention Job Failures Must Alert

A cron job silently failing for months can accumulate massive overdue data. Key metrics include **last successful run, eligible backlog, assets missing rules/anchors, retry rate, and incomplete evidence**. Never leave assets in `REVIEW_REQUIRED` or legal holds past review dates without an owner.

## 22. Positive and Negative Tests for Retention by Classification

| Scenario | Expected outcome |
| --- | --- |
| Two CONFIDENTIAL assets with different purposes | Separate retention applied; no blanket TTL per label |
| RESTRICTED asset under active retention obligation | Not deleted merely because of high label |
| PUBLIC draft file with no remaining purpose | Processed per draft rule; not kept indefinitely due to PUBLIC |
| Asset missing verified label | `REVIEW_REQUIRED`/safe protection; not auto-deleted or shared |
| Asset missing purpose or retention rule | Block unapproved new collection; backlog routed to review |
| Client supplies `expires_at` or `legal_hold=true` | Backend ignores as authoritative decision input |
| Late-arriving business event | Anchor and expiry calculated per rule; not blindly using `received_at` |
| Technical job updates `last_modified` | Does not reset business-anchor retention |
| Contact field purpose ends while transaction record stays | Only expired fields/sub-records are processed |
| Data with two purposes, one ended | Restrict use to remaining valid purpose; do not keep all fields |
| Hold applies to specific asset, another asset outside hold | Job preserves only the scoped items |
| Hold released | Re-evaluate from anchor/rule; process overdue items per workflow |
| Duplicate or retried retention job | Idempotent; does not delete wrong or newer version |
| Version changes after dry-run | Job revalidates and does not delete new version |
| Queue/DLQ holding old sensitive payloads | Has owner, TTL, permissions, and replay handling |
| Source deleted while RAG chunk remains in index | Deletion propagation test detects derived copy |
| Temporary export times out | File not kept indefinitely; cleanup has evidence |
| Object store has prior versions | Lifecycle handles versions/snapshots appropriately |
| Deletion log contains raw phone number | Negative test FAILS; fix audit logging |
| Partner has not confirmed copy handling | Job does not report global deletion COMPLETED without basis |
| Backup not yet expired | Restricted access, valid schedule; never claims all backups erased |
| Snapshot prior to erasure restored | Reapply deletions/ACLs/labels before access |
| AI fine-tuning dataset uses expired-purpose data | Review purpose and handle dataset/model per technical feasibility |
| Hold registry temporarily unreachable | Do not delete blindly; alert and review within SLA |
| New policy version applied to legacy records | Approved migration, no unverified mass deletion |
| Another tenant calls deletion endpoint | Cannot affect out-of-scope assets |
| Test/staging uses unapproved production data | Detected and blocked/isolated; synthetic by default |

### 22.1. Testing Restores and Historical Replays

In addition to testing TTLs in production, run **restore drills with old snapshots** and replay historical events in a controlled environment. Expectations: validly deleted data is not recreated, weaker labels/ACLs are not restored, expired-purpose data is not sent to consumers, and stale linked caches are not restored. For records with retention obligations, tests must also prove **no accidental deletion**.

### 22.2. Testing Business Correctness

Retention can affect reconciliation, dispute handling, customer support, and incident investigation. Verify that valid tasks can still be completed using **minimal retained data**, rather than cutting retention so aggressively that business flows break and teams resort to uncontrolled workarounds.

## 23. Measuring Policy and Enforcement Effectiveness

| KPI/metric | Suggested measurement | Proper interpretation |
| --- | --- | --- |
| **Policy coverage** | Assets/record classes with valid retention rules / total required | Existence of a rule does not prove jobs are working |
| **Classification coverage** | Assets with effective verified labels / total assets | Does not replace purpose and anchor |
| **Anchor completeness** | Assets with reliable events/criteria / assets needing anchors | Missing anchors must route to review queue |
| **Expired data backlog** | Count/bytes past due and unprocessed, by scope | Separate valid holds/exceptions from unjustified overdue items |
| **Disposition success** | Jobs with verified outcome / executed jobs | Do not count unverified jobs as finished |
| **Deletion propagation coverage** | Downstream points with evidence / points requiring handling | Depends on lineage/data map |
| **Hold review aging** | Holds past review date by owner | Past-due review holds do not automatically become deletable |
| **Retention policy drift** | Storage lifecycles/TTLs differing from approved rules | Include object versions and caches |
| **Sensitive copy footprint** | Locations holding raw sensitive data with purpose | Do not count bytes alone; excess data can be small |
| **Restore compliance** | Restore drills successfully reapplying deletions/ACLs/labels | Must test snapshots predating deletion events |
| **Unapproved purpose reuse** | Asset access after purpose end or by new consumer | Retention does not grant secondary-use rights |
| **Valid task completion** | Tasks with retention obligations fulfilled | Do not chase maximum deletion at all costs |

### 23.1. Illustrative Backlog Calculation

Suppose a system has **10,000** temporary objects in a scope. After policy evaluation, **1,500** objects have reached disposition due date; of those, **100** are under valid scoped holds, **1,200** are deleted and verified, and **200** remain failed. Non-held items needing processing total **1,400**, so the verified processing rate is **1,200 / 1,400 ≈ 85.7%**. Report the **200 failed items** and **100 held items** separately; never report "90% deleted" using the wrong denominator or conflating holds with policy-violating overdue data.

All numbers above are **learning scenarios**. When computing real KPIs, define the **time window, tenant, copies, scope, verification method, and completion level**, rather than arbitrarily summing logical entities and compressed/replicated physical bytes.

### 23.2. Early Warnings Before Retention Incidents

Configure alerts when: no job succeeds within a cycle; assets missing rules increase; holds pass review dates; temporary exports outlive TTL; anomalous cross-region copies appear; vectors/indexes contain deleted assets; backup restores lack a ledger; or a partner misses SLA/contractual processing confirmation. Prioritize alerts by **data impact and affected individuals**, not storage size alone.

## 24. Governance and Approval Responsibilities

| Role | Responsibilities |
| --- | --- |
| **Business/Product owner** | Defines purposes, business endpoints, and genuine retention needs |
| **Data owner** | Asset scope, labels, purposes, and authorized recipients |
| **Data steward** | Inventory, lineage, record classes, metadata, data quality |
| **Records management** | Record schedules and retention evidence per obligations/processes |
| **Privacy/Legal/Compliance** | Applicable rules, processing conditions, rights, holds, and disputes |
| **Security** | Classification, IAM, encryption, DLP, secure disposal, incidents |
| **Engineering/Data platform** | Implements TTLs, lifecycles, schemas, field deletion, lineage |
| **Messaging/Storage platform** | Brokers, DLQs, object versions, snapshots, archives, and permissions |
| **AI/ML team** | Chunks/embeddings, memory, prompts, training data, model copies |
| **SRE/Operations** | Jobs, monitoring, restore drills, errors, capacity, and rollbacks |
| **Partner/processor owner** | Contracts, scope, retention, subprocessors, and recipient evidence |

### 24.1. Who Can Change Retention Periods?

Do not let any developer or service arbitrarily alter database retention to optimize storage. Changes must document **record class, purpose, basis, impact, data subjects, data map, approver, effective date, migration plan, backup implications, and tests**. Extending retention may constitute **expanding processing** requiring review. Shortening retention may **accidentally delete mandatory records** if unchecked.

### 24.2. Exceptions Must Be Narrow and Reviewed

A valid exception needs an **owner, rationale, assets/fields, purpose, recipient scope, duration, controls, reviewer, and exit plan**. "Just for debugging" or "might need it later" is insufficient to keep raw data indefinitely.

### 24.3. Policy Documentation Differs from Operational State

Maintain three distinct states: **POLICY_APPROVED** (the rule is in effect), **ENFORCEMENT_DEPLOYED** (systems are implemented and tested), and **DISPOSITION_VERIFIED** (a set of assets has been processed and verified). Never collapse them into a single "compliant" checkbox.

## 25. Case Study: Retention Policy Alignment for an E-Commerce Platform

**Context:** A platform includes OrderService, ShipmentService, Support, Data Warehouse, and an AI assistant. Every table is labeled CONFIDENTIAL; a DBA job retains all records for **5 years** for "policy uniformity." Some uploaded document images are labeled RESTRICTED, yet thumbnails and OCR are kept indefinitely. Delivery cache retains old contact numbers; the DLQ holds full CustomerEntity payloads with no TTL. The AI provider stores prompts under an unreviewed configuration, staging receives production copies, and a shipping vendor continues using export files after orders complete. Product wants to cut all retention to **30 days**, while Finance notes that some transaction records carry separate retention obligations. An active dispute is being tracked, and operations set `legal_hold=true` on **every record of the tenant**.

### 25.1. Gap Analysis

| Issue | Why inadequate | Remediation |
| --- | --- | --- |
| Blanket TTL by CONFIDENTIAL | Labels do not determine duration | Rules by record class/purpose/anchor |
| Proposal to delete all after 30 days | May delete records required to be retained | Separate obligation areas from temporary data |
| Keeping CustomerEntity monolithic | Contact and transactions have different lifecycles | Field-level minimization/asset splitting |
| DLQ with no TTL | Debugging becomes a second PII store | Minimal payload, owner, TTL, permissions |
| OCR/previews live indefinitely | Derivatives lack retention | Lineage, lifecycle, and cleanup |
| Unreviewed AI provider | Unclear purpose and copies | Provider boundaries, controls, and retention |
| Staging uses production | Creates unnecessary new copies | Synthetic default, approved exceptions |
| Vendor uses old export files | Recipient unaware of current rights/values | Contracts, expiry, record scope, correction/deletion flows |
| Tenant-wide hold | Exceeds dispute scope | Asset/time/field-scoped hold, reviewer |
| Untested backup restores | May resurrect deleted data | Reapply deletions/ACLs/labels and verify |

### 25.2. Redesign Process

1. **Inventory:** list every asset type, purpose, and data owner; do not scan only the primary database.
2. **Classification:** verify labels/categories and effective protections; locate secrets/identity documents.
3. **Record classes:** separate temporary delivery contacts, transaction evidence, tickets, attachments, logs, messages, caches, RAG chunks, and exports.
4. **Retention basis:** work with Records/Privacy/Legal to review conditional rules, scopes, and approvers; avoid assigning durations directly by label.
5. **Anchors:** source from trusted business events, defining completion points and handling for late events/reopens.
6. **Holds:** replace the tenant-wide hold with only the assets/scope genuinely relevant to the dispute, with a review date.
7. **Technical controls:** field-level deletion, object lifecycles, index/AI/cache purges, DLQ TTLs, and partner workflows.
8. **Restore:** test snapshots predating a deletion event; apply the ledger and current policies before serving traffic.
9. **Migration:** handle existing backlog via dry-run, batching, and review rather than wiping everything in one cron run.
10. **Audit:** verify asset counts, outcomes, exceptions, and incidents; never dump raw PII into job logs.

### 25.3. Two Contrasting Decisions

**Shipment SHP-204 completed with no remaining valid contact tasks:** delivery contact numbers can be removed from projections and carrier channels per the corresponding rule; keep minimal event metadata only when genuinely needed, and stop emitting full customer objects.

**Transaction reconciliation record ORD-204 still under a valid retention obligation:** protect and retain required evidentiary fields, restrict use cases and recipients; do not reactivate marketing profiles or retain document images solely because they share the same order ID. If an applicable hold exists, apply it only to the approved scope.

### 25.4. Evidence of Completion

Saying "80% of data deleted" is insufficient: you need to know **which types were deleted, under which policy/version/anchor, which downstream targets completed, what was validly retained, and the status of backups and partners**. Reports should classify states as VERIFIED, PENDING, FAILED, HOLD, or REVIEW_REQUIRED, never treating them as success without evidence.

## 26. Practical Exercise with Guided Solutions

### 26.1. Prompt

An HR system has four assets: (A) document photos used for one-time verification; (B) transactional payroll records; (C) login events for security; (D) AI summaries used in a support ticket. All are currently labeled CONFIDENTIAL; document photos may actually require RESTRICTED upon content review. The company applies a **2-year policy for all CONFIDENTIAL data**. An individual terminates their contract and submits a deletion request; a dispute involves only certain payroll records, yet an admin sets a legal hold on all of that person's assets. AI summaries and embeddings remain in a vector DB, and logs and backups still hold old data. There is one Payroll partner and one AI provider, each holding separate copies.

Perform the following:

1. Reclassify **record class, category, and purpose** for the four assets, explaining why a shared TTL must not be used.
2. Identify the **retention anchor** and when retention should be maintained, terminated, or reviewed.
3. Build a retention matrix with **field scope and downstream targets** for each asset.
4. Explain how to narrow the legal hold so unrelated data is not retained.
5. Diagram the deletion request flow across source, AI index, logs, partners, and backups.
6. List at least **10 negative tests**, covering missing policy, late events, version changes, hold scope, and restores.
7. Choose KPIs measuring policy coverage, eligible backlog, and verified deletion.
8. Compare deleting raw photos while keeping the verification result (when valid) versus keeping all photos for post-audit convenience.

### 26.2. Guided Answers

**Questions 1–3:** A is verification data that may be highly sensitive; once the purpose is complete, assess whether the raw file or only the verification result is needed. B is a transactional/payroll record with distinct obligations and anchors; C is an operational/security event with retention aligned to valid monitoring/investigation goals; D is an AI-derived artifact serving a ticket within a bounded scope, not a payroll record. Labels govern protection levels, not a blanket two-year period.

**Question 4:** the legal hold must bind to **the specific payroll records and timeframe related to the dispute**, with an approver, reason reference, review deadline, and narrow access; do not automatically hold verification photos, login logs, or prompts if unrelated. If an independent reason exists for any of those assets, record a separate decision.

**Question 5:** intake and verify the request, evaluate retention bases/holds, determine valid remaining fields and records, curb out-of-purpose use, process source, exports, OCR/thumbnails, embeddings, AI summaries, caches, queues, and partners; logs maintain their own policy/evidence; backups follow valid schedules and reapply deletions/ACLs upon restore. Report status per system.

**Question 6:** test self-asserted labels do not alter rules; missing anchors do not trigger blind deletion; missing policies do not result in unreviewed indefinite retention; scoped holds do not lock unrelated assets; unauthorized users cannot place holds; old events do not reset expiry; new versions are not deleted after a stale dry-run; expired DLQ messages are handled; lingering AI chunks after deletion are caught; temporary exports outliving TTL raise alerts; unconfirmed providers are marked PENDING; restores do not resurrect deleted records; job logs do not print raw documents.

**Question 7:** publish denominators and separate **valid HOLDs** from **eligible-overdue**. A job returning SUCCESS is not enough; measure verification across source, indexes, caches, SaaS, policy drift, and backlog.

**Question 8:** minimizing raw images reduces exposure and handling burden. However, if there is an obligation to preserve original documents or a valid verification need, protect originals under proper authority and policy; do not strip data to the point of violating obligations. Both options require rationale, permissions, timeframes, and evidence.

## 27. Common Mistakes

| Mistake | Why wrong | Correction |
| --- | --- | --- |
| **"RESTRICTED stays short, INTERNAL stays long."** | Labels do not express purposes/obligations | Retention by record class, purpose, anchor |
| **"With labels, no data map is needed."** | Ignores queues, indexes, SaaS, backups | Inventory/lineage per copy |
| **"User deletes account means delete all records."** | Valid retention obligations may remain | Verify scope, purposes, and exceptions |
| **"If a hold exists, hold the entire tenant."** | Exceeds necessary scope | Scoped hold and review date |
| **"Encrypted data can be kept forever."** | Encryption does not replace storage limits | Duration/disposition and verification |
| **"Redacted copies are always anonymous."** | Metadata/text layers/linkability may remain | Verify released copy and label |
| **"Deleting a row means backups are cleared."** | Snapshots/replicas/archives remain | Backup schedules and restore safeguards |
| **"Deleting source files cleans the AI index."** | Chunks/embeddings/caches remain | Lineage and deletion propagation |
| **"Presigned URL TTL equals file TTL."** | Expiring a link does not delete the object | Separate file lifecycle |
| **"A cron job is all you need."** | Lacks holds, anchors, evidence, and retries | Policy engine + revalidation + verification |
| **"A new rule applies retroactively to everything."** | May break record obligations or user rights | Migration review and dry-run |
| **"No policy means keep it to be safe."** | Leads to uncontrolled indefinite retention | Access restriction, review, and SLA |
| **"No policy means delete immediately for privacy."** | May delete mandatory records | Substantiated review and authorized decision |
| **"Partners handle their own, no tracking needed."** | Copies remain in the data map/sharing scope | Contracts, notices, and appropriate evidence |
| **"Success from delete API means everything is gone."** | Downstream failures may persist | Per-system verification and PENDING status |
| **"Audit must keep full raw records to prove deletion."** | Creates another copy of deleted data | Metadata evidence with separate purpose/retention |

## 28. Implementation Checklist for Retention by Classification

- [ ] **Record classes, owners, purposes, labels/categories, and trusted sources** exist for all in-scope assets.
- [ ] Clear separation between **classification controls** and **retention durations/criteria**; no TTLs assigned solely by label.
- [ ] Retention matrix covers DBs, files, caches, queues/DLQs, logs, search, AI, exports, testing, partners, and backups.
- [ ] Every record class has an approved **anchor**, event source, timezone, and expiry calculation rule.
- [ ] Separate retention/field scope for temporary contacts, transaction evidence, and fields serving different purposes.
- [ ] Multi-purpose rules do not default to keeping the entire entity until the longest expiry.
- [ ] Technical updates like `last_updated_at` do not inadvertently reset retention periods.
- [ ] Classifications/categories are verified; missing/unknown items route to review with appropriate safeguards.
- [ ] PUBLIC labels are not treated as retention-exempt, nor RESTRICTED as automatically short-lived.
- [ ] Legal holds have owners, reasons, narrow scope, review dates, and release workflows.
- [ ] Conflicts between erasure requests, holds, and preservation duties are resolved by authorized roles.
- [ ] Policy registry tracks ID/version, effective date, approver, migration rules, and review triggers.
- [ ] Backends/jobs never trust client-supplied labels, `expires_at`, holds, or purposes.
- [ ] Jobs run with **dry-run, revalidation, idempotency, bounded batches, and post-delete verification**.
- [ ] Distinct PENDING/REVIEW/FAILED states exist; never report success while data remains.
- [ ] Field/record minimization occurs before storage, and derived copies are checked before downgrading labels.
- [ ] Object versions, thumbnails, OCR, previews, and redacted copies have appropriate lifecycles.
- [ ] Stream compaction, tombstones, and deleting current objects are not mistaken for deleting all copies.
- [ ] DLQs, retry messages, outboxes, and consumer states have clear owners, TTLs, and permissions.
- [ ] Search indexes, vectors/embeddings, prompt memory, feedback, and training data are governed by purpose.
- [ ] Logs/audits store only necessary metadata and carry their own retention/permissions.
- [ ] Temporary exports and signed URLs are treated as two distinct assets with separate lifetimes.
- [ ] Test/staging copies use synthetic data by default; exceptions have owners and expirations.
- [ ] Partners/processors have contractual scope, retention/deletion terms, and evidence matching feasibility.
- [ ] Backups have retention schedules, strict permissions, restore drills, and mechanisms to reapply deletions/ACLs/classification.
- [ ] Tests cover scoped holds, missing rules/anchors, policy migrations, late events, version races, and replays.
- [ ] Metrics distinguish eligible-overdue, valid holds, PENDING, FAILED, VERIFIED, and copy footprint.
- [ ] Retention updates whenever purposes, recipients, providers, labels, obligations, or storage locations change.
- [ ] Operators understand that **reducing backlog does not mean deleting at any cost**; records requiring retention must be properly protected.

**Remember:** **Retention by classification is not a table of "how many days to keep each label."** Classification dictates **how data must be protected**; retention defines **why it is still kept, from which event, which parts, in which copies, and when to dispose of it under a valid decision**. A sound design connects **record class + purpose + anchor + obligation/hold + label/category + lifecycle evidence**, enforced across sources, derived data, logs, queues, AI, partners, and backups. The goal is **not keeping sensitive data longer than necessary, not accidentally deleting data that must be retained, and proving actual processing outcomes**.
