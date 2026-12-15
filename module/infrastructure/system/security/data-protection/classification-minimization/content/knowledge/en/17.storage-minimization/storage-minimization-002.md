# Storage Limitation: Purpose-Driven Storage Minimization Across All Data Copies

## Learning Objectives

After this lesson, learners can:

1. Explain **storage limitation** (*retention minimization*) and its relationship to classification, collection minimization, security, and privacy.
2. Distinguish **retention policy**, **retention period**, **TTL**, **expiration**, **deletion**, **archival**, **restriction**, **anonymization**, and **legal hold**.
3. Determine the start and end of need per **purpose, field, record, dataset, and derived copy**, rather than assuming every column in a table shares the same lifecycle.
4. Design a **retention schedule** with owners, purposes, triggers, durations, end-of-life actions, exceptions, and verifiable evidence.
5. Implement retention and deletion controls across databases, object storage, caches, queues, logs, BI, backups, testing, AI, and partner-shared data.
6. Express policies using metadata, pseudocode, SQL, and test specifications to prevent expired data from continuing to be accessed or reused.
7. Recognize technical deletion limits in distributed systems, backups, immutable snapshots, derived data, and post-incident recovery.

> **Principle:** Data should be kept **only for as long as necessary for defined purposes that retain a valid processing basis**, together with any other valid retention obligations if applicable. **Having the capability to store** or **cheap storage** is not a reason to keep data forever.

This lesson belongs to the **Storage Minimization** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module focuses on designing classification and data minimization policies from inventorying, sensitivity labeling, purpose and sharing scope definition to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

## 1. What Is Storage Limitation?

**Storage limitation** is the data management principle whereby every data asset **continues to exist, remain accessible, and be processed only for as long as appropriate to its purpose, processing conditions, and applicable obligations**.

The focus is not simply **"how many days to store?"**, but also:

- **Which data to keep?** Plaintext, reduced granularity, derived data, or the entire record?
- **Why continue keeping it?** Operational needs, reconciliation, valid retention obligations, request handling, or recovery?
- **When does the clock start?** At collection, transaction completion, ticket closure, or end of a business relationship?
- **When does the purpose end?** What event or condition indicates the data is no longer needed?
- **What happens at expiration?** Delete, deactivate, restrict permissions, transition to archive state, or convert to aggregate data?
- **Which copies are affected?** Caches, logs, events, backups, BI, exports, tests, partners, and AI pipelines?
- **Who approves exceptions and verifies?** Owner, authorized approver, and execution evidence.

### 1.1. Retention Does Not Mean Keeping Data in an Active State

A record can transition through several states:

| State | Meaning | Processing Permissions to Review |
|---|---|---|
| **ACTIVE** | Data still serves ongoing operations | Access aligned with purpose and task |
| **LIMITED_USE** | Primary purpose ended, but a narrow retention basis remains | Only authorized users/flows for the remaining valid purpose |
| **ARCHIVED** | Moved to low-access storage under a justified policy | Permissions, duration, audit, and retrieval conditions |
| **HELD** | Temporarily retained under a valid exception with scope and approver | Never reuse for new purposes merely because it is stored |
| **ELIGIBLE_FOR_DELETION** | No applicable retention rationale remains | Enter deletion/de-identification workflow per policy |
| **DELETED_OR_IRREVERSIBLY_ANONYMIZED** | Action completed per verification criteria | Record evidence without retaining sensitive data |

**Archival is not an exception allowing indefinite retention.** Moving to cold storage only changes how data is stored and accessed; it must still have a purpose, duration, and end-of-life process.

### 1.2. Why Storage Minimization Is Necessary

Retaining data longer than necessary increases:

1. The window during which a record can be misused or leaked.
2. The likelihood of data being reused for unreviewed purposes.
3. The number of copies, exports, and places requiring access control.
4. The ability to link behaviors over time and infer personal attributes.
5. The volume of data to handle during an incident or valid deletion request.
6. Operational, recovery, audit, and policy-verification costs.

**Encryption remains necessary**, yet encryption does not answer **why the data still exists**. Likewise, UI masking does not make plaintext disappear from databases and backups.

## 2. Distinguishing Commonly Confused Terms

| Concept | Practical Meaning | Do Not Infer |
|---|---|---|
| **Retention policy** | Organizational rules on rationale, duration, owners, and keep/delete actions | A single TTL config line is the entire policy |
| **Retention period** | Retention duration measured from a defined trigger event | Always measured from row creation date |
| **TTL** | Mechanism that marks or expires a value after a time interval | TTL expiration means every byte is instantly erased |
| **Expiration** | Point when data/token is no longer valid for use per policy | Expiration means no copy remains stored |
| **Deletion** | Removing data from locations within the required processing scope | A single DELETE statement covers caches, logs, backups |
| **Soft delete** | Flagging a row so it no longer appears in normal queries | Data has been physically removed |
| **Purge** | Removing data from storage via a technical process | Always instantly purged from all replicas and snapshots |
| **Archival** | Moving to separate storage for preservation for a specific reason | Can be kept forever or reused freely |
| **Restriction** | Limiting purposes, operations, or authorized readers | Equivalent to deletion |
| **Pseudonymization** | Replacing/hiding direct identifiers while retaining linkability | Data is definitively anonymized |
| **Anonymization** | Reducing identifiability to meet applicable criteria | Simply dropping names or hashing IDs suffices |
| **Legal hold** | Justified, scoped temporary preservation for a specific obligation/matter | Exempt from all retention rules and usable for marketing |
| **Crypto-erasure** | Rendering data undecryptable by destroying keys under proper technical conditions | Always equivalent to deletion despite remaining key or plaintext copies |

Terms carry different technical and legal meanings depending on the system and governing framework. Where specific laws or contracts apply, use their exact definitions and processes.

### 2.1. TTL Can Be Asynchronous

A database with a TTL index may sweep documents **after** expiration, based on scan schedules and load. Caches may evict on access or during background sweeps. Therefore:

- **Expired data** must be blocked logically from use even before purging finishes.
- Measure **deletion lag**: the delay from deletion eligibility to verified completion.
- Do not rely on TTL as proof of immediate erasure if the technology does not guarantee it.

### 2.2. Soft Delete Is Only an Intermediate State

~~~text
record.status = "DELETED"
~~~

This can hide the record from normal flows, yet **raw data remains in storage**, subject to backups, admin reads, or SQL exports. If policy requires deleting data, a verified purge or appropriate handling step is required.

### 2.3. Deletion and Anonymization Do Not Automatically Substitute for Each Other

A dataset that **drops email** but retains a stable user ID, granular location, and timestamps may still permit re-identification. Evaluate:

- Does a mapping table or auxiliary dataset exist?
- Can joining multiple records infer an individual?
- Can the recipient look up the original information?
- Are there rare values, small groups, or repeated queries?

Only treat transforming data into non-identifiable form as an end-of-life path when the method and context **meet appropriate criteria with supporting evidence**.

## 3. Retention Is Driven by Purpose, Not Classification Alone

Classification dictates **how to protect data**, whereas retention dictates **how long it may and must be kept, and for what purpose**.

| Asset | Category | Illustrative Protection Level | Retention Question |
|---|---|---|---|
| Customer email for order alerts | PERSONAL_CONTACT | CONFIDENTIAL | What defined notification/channel need remains? |
| Delivery address | PERSONAL_LOCATION | CONFIDENTIAL or higher by context | What delivery task, claim, or valid retention obligation remains? |
| One-time verification code | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE | When does the code expire and become unusable? |
| Order status | BUSINESS_OPERATIONAL | Risk-based | Is transaction reconciliation or reporting still needed? |
| Application error log | TECHNICAL_LOG | Based on actual content | Which metadata is needed for diagnostics, for how long, and is accidental PII present? |
| Monthly aggregate dataset | AGGREGATED_METRIC | Post derived-data assessment | Does identifiability or commercial protection apply? |
| Support notes | FREE_TEXT | POTENTIALLY_SENSITIVE | Is the ticket closed, and what basis remains to retain content? |

A **low-sensitivity** record must still be deleted when no retention reason remains; a **highly sensitive** record may need limited retention if an applicable obligation exists. Never derive a single universal day count from sensitivity labels.

### 3.1. One Field, Multiple Purposes

Suppose an address is used for:

- **PHYSICAL_DELIVERY:** delivering to the recipient.
- **AFTER_SALES_SUPPORT:** handling misdelivery or defined claims.
- **OPERATIONS_REPORTING:** regional statistics.
- **LEGAL_RECORDKEEPING:** only when a specific valid retention obligation exists.

Once delivery completes, **the active delivery purpose may end**. However, do not automatically delete or keep it forever: evaluate remaining valid purposes/obligations and the **actual field scope needed for each**.

If reporting only needs a region code, do not keep the **full street address in BI** just because the reporting purpose remains active.

### 3.2. Field-Level Lifecycle Differs From Row-Level Lifecycle

An order row may contain **order_status**, **shipping_address**, **notification_token**, **delivery_note**, and **payment_reference**. Each field has a different purpose and retention limit.

A sustainable design can:

1. Separate ultra-short-lived data into dedicated storage.
2. Use foreign keys/references instead of raw copies.
3. Erase/null out fields whose purpose has ended while the main row is still needed.
4. Move restricted data to an isolated store if justified.
5. Keep minimal status metadata and deletion evidence where appropriate.

Deleting the entire row is not always required to achieve storage reduction.

## 4. Building an Accountable Retention Schedule

A **retention schedule** is a decision table mapping **data asset + purpose + time trigger + action**. It serves as the foundation for implementation and verification.

### 4.1. Recommended Fields

| Metadata Field | Meaning |
|---|---|
| **asset_id / field_id** | Data asset or field governed by the policy |
| **data_category / classification** | Data category and sensitivity level |
| **data_owner / system_owner** | Decision owner and technical implementer |
| **purpose_id** | Specific purpose creating the retention need |
| **processing_condition_ref** | Reference to relevant processing-condition evaluation |
| **retention_trigger** | Event starting the clock or ending the need |
| **retention_rule** | Approved retention duration or expiration condition |
| **allowed_operations** | Operations still permitted in each lifecycle state |
| **end_of_life_action** | DELETE, RESTRICT, REVIEW_FOR_ARCHIVE, ANONYMIZE, etc. |
| **exception/hold rule** | Conditions and authority for temporary retention holds |
| **copy_scope** | Cache, queue, log, BI, backup, export, vendor, test, etc. |
| **evidence** | Implementation, job execution, and verification evidence |
| **policy_version / review_due** | Version and re-evaluation triggers |

### 4.2. Illustrative Schedule Template

| Data Asset | Purpose | Trigger | Lifecycle Decision |
|---|---|---|---|
| In-session pickup-point search location | FIND_PICKUP_POINT | Search session/task ends | Create no long-term history; purge temp data per policy |
| Delivery address for a physical order | PHYSICAL_DELIVERY | Order enters delivery-closed state | Review remaining valid purposes; restrict/delete per policy |
| One-time verification token | ONE_TIME_VERIFICATION | Used, revoked, or expired | Invalidate logically immediately; purge stored record per policy |
| Technical error log | INCIDENT_DIAGNOSTICS | Log creation or incident closure, per policy | Minimal metadata only; scheduled purge |
| Weekly/regional report dataset | OPERATIONS_REPORT | Reporting period closes and governance purpose defined | Separate retention after linkability review |
| Synthetic test dataset | TEST_AUTOMATION | Test suite or environment ends | Clean environment/artifacts as needed |
| Partner-shared copy | CONTRACT_FULFILLMENT | Task/contract ends | Apply agreed return/deletion/restriction terms |

**No default day counts are included in this table** because concrete durations must be grounded in actual purposes, applicable obligations, and policy decisions. During practice exercises, **hypothetical** durations may be used to test formulas, but must not be treated as legal rules.

### 4.3. Retention Schedules Need Actionable Granularity

Avoid writing:

> Customer data: retain per regulations.

This lacks **start trigger, purpose, specific fields, actions, owner, and recipients**.

An actionable version:

> For the address field of HOME_DELIVERY orders, purpose PHYSICAL_DELIVERY begins upon delivery confirmation. When the order reaches a defined terminal state, the system evaluates remaining valid retention bases; if none exist, it transitions to deletion per policy. Reporting uses only assessed zone-level data. Copies at partners/logs/backups follow linked rules.

This is a **descriptive structure**; concrete durations and authoritative bases must be added prior to approval.

## 5. Choosing the Right Retention Clock Trigger

### 5.1. Common Triggers

- **collection_time:** when the system receives the data.
- **event_time:** when the business event occurred.
- **last_active_use:** when data was last used on a valid basis.
- **order_completion_time:** when the order completes per defined status.
- **ticket_closure_time:** when the support case closes per workflow.
- **account_termination_time:** when the service relationship ends.
- **contract_end_time:** when the partner engagement ends.
- **verification_expiry_time:** when the verification artifact is no longer valid.
- **hold_release_time:** when a retention hold exception is lifted.

Do not use **updated_at** as a universal retention clock if minor edits can accidentally **extend retention forever**.

### 5.2. Beware Updates That Reset TTL

Suppose policy evaluates data from the **order completion date**. A monthly batch job updating statistical flags must not **reset the retention start** simply because `updated_at` changes.

Store a stable business milestone field:

~~~text
record.completed_at     // verified business milestone
record.retention_rule_id
record.retention_state
record.next_review_at
~~~

If a policy truly depends on **last authorized use**, define strictly what counts as use and prevent background jobs from self-renewing indefinitely.

### 5.3. Clocks and Timezones

- Store timestamps with explicit timezone offsets, typically UTC where appropriate.
- Define calendar day/month arithmetic and cutoffs when rules use **calendar dates** rather than seconds.
- Handle late-arriving data, backfills, clock skew, and events occurring prior to ingestion.
- Use **verified event timestamps** for event-driven policies.
- Test leap days, month-ends, and DST transitions where regional rules apply.

A policy stating "expires after N months" must define **month-end handling** rather than assuming every month equals 30 days.

## 6. Determining Deletion Eligibility

A field may be governed by **multiple valid rules**, yet you must not unconditionally pick the longest duration to keep all raw data.

### 6.1. Decision Model

~~~mermaid
flowchart TD
    A["Asset/record with retention metadata"] --> B["Read purpose and event trigger"]
    B --> C["Determine remaining valid retention needs"]
    C --> D{"Any justified retention basis?"}
    D -- "No" --> E["ELIGIBLE_FOR_DELETION"]
    D -- "Yes" --> F["Retain only the data scope needed for that basis"]
    F --> G{"Specific hold/exception active?"}
    G -- "Yes" --> H["Restrict permissions, scope, owner, review date"]
    G -- "No" --> I["Wait for next valid milestone; restrict ended purposes"]
    H --> J["Re-evaluate at review/release milestone"]
    I --> J
    J --> C
    E --> K["Block out-of-purpose processing and access"]
    K --> L["Delete/de-identify across systems per policy"]
    L --> M["Verify and store minimal evidence"]
~~~

### 6.2. When Multiple Purposes Share One Data Item

Logical expression:

~~~text
Keep a field only if at least one currently valid retention
justification specifically requires that field in that form.

If a valid justification remains:
    restrict use to that justification;
    do not automatically allow all previous purposes.

If none remains:
    apply the approved end-of-life action and verify copies.
~~~

If purpose A requires a **reference ID** and purpose B has ended after previously using the **full address**, A's validity does not justify keeping the **plaintext address**.

### 6.3. Data Minimization During Restricted Retention

Even when records must be kept for a special purpose, you can:

- Reduce authorized readers.
- Freeze out-of-scope edits.
- Block reuse for analytics/marketing.
- Move to an isolated, audited store.
- Retain only the specific fields or evidence items required.

**Valid retention does not grant the entire system permission to keep using the data.**

## 7. Example Implementable Retention Metadata

A sample policy specification:

~~~yaml
asset_id: commerce.orders.delivery_destination
data_category: PERSONAL_LOCATION
classification: CONFIDENTIAL
data_owner: order_data_owner
source_system: order_service
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    retention_trigger: DELIVERY_TASK_CLOSED
    retention_policy_ref: RET_DELIVERY_DESTINATION_V1
    allowed_operations_during_active: [READ_ASSIGNED_ORDER, UPDATE_BEFORE_DISPATCH]
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_AGGREGATE_ONLY
    raw_field_retention_required: false
    permitted_representation: APPROVED_DELIVERY_ZONE_COUNT
end_of_life:
  action: DELETE_OR_RESTRICT_AS_APPROVED
  verify_downstream_copies: true
  evidence_ref_required: true
backup_handling_policy_id: BACKUP_ORDER_DATA_V1
partner_handling_policy_id: SHIPPING_PARTNER_DATA_V1
hold:
  permitted_only_with_approved_reference: true
  review_owner: privacy_compliance_owner
review:
  state: NEEDS_REVIEW
  triggers:
    - NEW_RETENTION_PURPOSE
    - NEW_RECIPIENT
    - LEGAL_REQUIREMENT_CHANGE
    - SCHEMA_CHANGE
    - BACKUP_ARCHITECTURE_CHANGE
~~~

**This is an academic example**, not an active production policy. Reference IDs must point to concrete decisions specifying conditions, triggers, durations, and approvers. **NEEDS_REVIEW** must never be interpreted as APPROVED.

### 7.1. Metadata Must Not Contain Real Sensitive Data

Do not use addresses, emails, credentials, or personal names as **policy IDs** or **finding names**. Metadata management systems can sync to multiple tools and must themselves be access-controlled.

### 7.2. Decouple Retention Policy From Classification

A **PERSONAL_CONTACT/CONFIDENTIAL** field may be used for order alerts, support, and another justified purpose. The data catalog should store:

- **Category/sensitivity** to govern protection levels.
- **Purpose and necessity** to govern processing scope.
- **Retention rule** to govern end times and conditions.
- **Lineage/copy map** to know where data must be checked.
- **Review state and evidence** to avoid configuring from unapproved decisions.

## 8. Enforcing Retention in Relational Databases

An implementation can combine **business events + metadata + lifecycle jobs**. The SQL and pseudocode below are illustrative; actual syntax and strategy depend on the database, foreign keys, replicas, transactions, and performance.

### 8.1. Schema Pattern

~~~sql
-- Simplified example; contains no real personal data.
CREATE TABLE delivery_contact (
    order_id VARCHAR(64) PRIMARY KEY,
    shipping_address TEXT,
    contact_phone VARCHAR(64),
    delivery_closed_at TIMESTAMP NULL,
    retention_policy_id VARCHAR(100) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    deletion_eligible_at TIMESTAMP NULL
);
~~~

**deletion_eligible_at** can be computed from triggers and approved policies. Clients must not be allowed to supply this timestamp directly.

### 8.2. Do Not Delete Solely by Creation Date

Anti-pattern:

~~~sql
-- Do not use as a blanket policy.
DELETE FROM delivery_contact
WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '30 days';
~~~

This query assumes **30 days from creation** is appropriate and ignores:

- Unfinished orders.
- Clocks starting after delivery closes.
- Active holds or retention obligations.
- Cases needing only certain fields.
- Copies in other systems.
- Policies differing by order type or purpose.

The 30-day window here **only illustrates the anti-pattern**, not a recommended or legal period.

### 8.3. Sound Lifecycle Job Flow

~~~text
for each candidate record where deletion_eligible_at <= now:
    current = reloadRecordAndPolicyVersion(record.id)

    if current.missing:
        markIdempotentCompletion()
        continue

    if current.hasActiveApprovedHold:
        placeInRestrictedState()
        scheduleHoldReview()
        continue

    if current.hasOtherValidJustificationForSpecificFields:
        removeOnlyNoLongerNeededFields()
        restrictRemainingFieldsToActivePurpose()
        recordEvidenceWithoutRawValues()
        continue

    blockNewProcessingAndExports(current.id)
    removeFromActiveStoresAccordingToPolicy(current.id)
    enqueueDownstreamDeletionForKnownCopies(current.id)
    recordLifecycleResultAndRetryFailures()
~~~

When checking remaining valid purposes, use the policy active at execution time and handle race conditions: a job must not delete data under a **newly approved valid hold** simply because it read stale metadata.

### 8.4. Deletion Workflows Must Be Idempotent

**Idempotent** means re-running after a failure produces no wrong outcomes or accidental data re-creation. For example:

- Deleting an already-absent record may count as technical success for that store.
- Still, copy status and reuse permissions must be checked.
- A **deleted** state must not be reset by late-arriving old events.
- If a tombstone is needed to prevent resurrection, the tombstone must be **minimal, purpose-bound, and have its own lifecycle**.

### 8.5. Physical Deletion and Secondary Structures

Depending on the database:

- Records can persist in **WAL, binlogs, or change streams** for their own technical retention window.
- Replicas have lag and require monitoring synchronization status.
- Indexes, materialized views, and caches may need updates.
- Storage engine space reclamation does not mean all copies vanished immediately.
- Backups/snapshots follow separate rules.

Do not claim "deleted immediately across the entire system" without evidence from each respective layer.

## 9. TTL in Caches, Sessions, and Temporary Data

Caches and sessions fit TTL well because many values are **needed only short-term**, provided logic is sound.

### 9.1. Examples

| Asset | Reason for Existence | End-of-Need Condition |
|---|---|---|
| One-time verification code | Complete a single verification step | Used, revoked, or expired |
| Temporary session | Maintain authorized interaction | Logout, revoked, timed out, or task stopped |
| Single-search location data | Return "near me" results | Request/search session ends |
| Address cache for active delivery | Reduce queries during task | Task no longer needs it or cache expires |
| Temporary analytics result | Produce a report | Job finishes and no need remains |
| Unconfirmed temp upload | Support upload session | Session canceled/failed or finalized per policy |

### 9.2. TTL Does Not Replace Access Checks

Suppose a cache stores addresses with a short TTL. During that TTL, **who can read the cache** remains a security and privacy question. Namespace keys by tenant/scope, restrict access, and never use short lifetimes as an excuse to cache full profiles.

### 9.3. Logically Expire First, Purge Later

A value with **expires_at** must be rejected once expired even if the key or row has not yet been swept:

~~~text
function readTemporaryValue(id, actor, now):
    entry = store.get(id)

    if entry is missing:
        return NOT_FOUND

    if now >= entry.expiresAt or entry.revoked:
        queueCleanup(entry.id)
        return NOT_FOUND

    if not authorized(actor, entry.purpose, entry.recordScope):
        return DENY

    return allowedProjection(entry)
~~~

Do not return expired content before deciding to delete it, nor log raw values during cleanup.

## 10. Message Queues, Event Stores, and Dead-Letter Queues

Systems often retain data not only in databases, but also in **queues, topics, retry stores, and dead-letter queues (DLQs)**.

### 10.1. Event Retention Risks

An **OrderCreated** event containing email, address, and customer notes may persist for days or months in broker logs or debug exports, even if consumers only need an order ID.

**Minimizing payloads at emission** is usually far better than trying to scrub a field from event logs later.

### 10.2. Minimal Event Design

For example, replace an event holding an entire entity with:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER_01",
  "state": "CREATED"
}
~~~

Delivery consumers can query an **order-scoped authorized interface** when an address is needed; do not broadcast addresses to every consumer by default.

### 10.3. Retention Across Queue Layers

Check:

- **Message TTL** and topic retention.
- Retention in **retry queues/DLQs**.
- Whether payloads persist in **consumer logs**.
- Copies in **connectors/sinks** and CDC.
- Whether events are archived to object storage.
- Whether replay states can recreate deleted records.
- Cases where broker **compaction** does not immediately remove all copies.

### 10.4. Replays Must Respect Lifecycle Decisions

An old late-arriving event might carry an address already eligible for deletion. If a consumer **does not check tombstones or current policy**, data can be recreated at the destination.

Design **versioning, record lifecycle state, or suppression logic** so event replays do not override deletion/restriction decisions.

## 11. Retention Limits for Logs, Traces, and Audits

Logs often create secondary lifecycles outside business databases.

### 11.1. Logs Should Not Contain Unnecessary Raw Data

| Information | Typical Need | Handling Approach |
|---|---|---|
| Error code | Incident triage | Retain per technical policy |
| Normalized route | Identify failing API | Avoid URLs containing personal data |
| Trace ID | Correlate request steps | Bounded access and retention |
| Latency/status | Measure service quality | No raw payload needed |
| Customer address/email | Rarely needed for infra errors | Do not log plaintext by default |
| Access token/private key | Never needed | Prohibit plaintext logging; handle incident if leaked |
| Request/response body | Can contain diverse sensitive data | Do not capture in full except approved exceptions |
| Actor reference in audit | May be needed for accountability | Minimize data and restrict viewing |

### 11.2. Bounded Audit Retention Does Not Mean Keeping All Data

Audit logs may need to prove **who accessed what, what action occurred, when, and the outcome**. Yet they rarely need a **verbatim copy of customer content** in every event.

An illustrative safe event:

~~~json
{
  "audit_event": "ORDER_ADDRESS_VIEW",
  "actor_reference": "DEMO_ACTOR",
  "order_reference": "DEMO_ORDER",
  "purpose_id": "PHYSICAL_DELIVERY",
  "decision": "ALLOW",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

Example values are synthetic. Actor and order references remain linkable, so audits themselves require **retention, authorization, and purpose assessment**.

### 11.3. What After Fixing Old Logging Bugs?

If logs are discovered to have stored **raw tokens** or addresses:

1. Stop further logging immediately.
2. Identify the time range and affected log indices.
3. Review access permissions and exports.
4. For live credentials, prioritize revocation/rotation per procedure.
5. Handle log records and copies per applicable retention/incident rules.
6. Add regression tests for the logging component.

Fixing code alone does not sanitize **historical log entries**.

## 12. Backups, Snapshots, and Practical Deletion Feasibility

Backups serve **recovery**, not routine ongoing business processing. They represent one of the greatest challenges for storage minimization.

### 12.1. Why Backups Cannot Be Treated Like Online Tables

A backup can:

- Snapshot millions of records across multiple systems.
- Be compressed, encrypted, stored immutably, or written on schedules.
- Not support per-record edits/deletes without rebuilding the entire snapshot.
- Span multiple generations across separate recovery regions.
- Require preserving restore integrity.

Therefore, policies may rely on **backup retention cycles and access restrictions**, rather than claiming every deletion request executes immediately on every snapshot byte.

### 12.2. Control Requirements for Backups

1. Restrict **purpose** strictly to recovery/business continuity.
2. Maintain a dedicated **retention schedule** and expiration rules for backups.
3. Restrict who can read, download, or restore.
4. Enforce appropriate encryption and key governance.
5. Inventory copy locations within organizational governance scope.
6. Never use backups to spin up ad-hoc BI, marketing, or tests.
7. Define disposal procedures when backups expire.
8. Establish mechanisms to **reconcile deletion/restriction decisions** after restoration.

### 12.3. Restores Can Resurrect Deleted Data

Suppose an address was deleted from the live database at **T2**, while backup **T1** still contains it. Restoring T1 can cause the address to reappear.

~~~mermaid
flowchart LR
    A["T1: Backup contains record"] --> B["T2: Policy decides deletion"]
    B --> C["Primary store deleted"]
    A --> D["T3: Restore old backup"]
    D --> E["Reapply tombstones, holds, access, and current policy"]
    E --> F["Delete/restrict impermissible records"]
    F --> G["Allow system to resume serving under controls"]
~~~

Hence, store **minimal lifecycle decision records** in a verifiable, protected place so recovery does not reverse prior decisions. This tombstone/ledger must also have its own purpose and retention limit.

### 12.4. Limitations of Crypto-Erasure

Some systems render data undecryptable by destroying keys **when no other key or plaintext copies exist**. However, evaluate:

- Are key copies held in backups, KMS replicas, or escrow?
- Is the key shared across data that must still be retained?
- Was any data previously decrypted, exported, or cached?
- Does the method meet applicable verification requirements?

Do not equate deleting a key identifier with **erasing all data** if data remains readable via other paths.

## 13. Immutable Storage and Legal Holds

Some systems use immutable storage to protect against unauthorized modification/deletion, for reconciliation, or for valid retention obligations. **Immutability is a technical property**, not proof of permitted purpose or duration.

### 13.1. Legal Hold Is a Scoped Exception

When grounds exist to preserve data for a specific matter or obligation, records should capture:

| Field | Content |
|---|---|
| hold_id | Decision identifier |
| authority/reference | Basis/reference checked under authorization |
| scope | Specific assets, records, fields, or time periods |
| reason | Concrete purpose of the hold |
| owner/approver | Authorized approver and reviewer |
| start / review date | Effective timestamp and review milestone |
| allowed operations | Permitted reading, exporting, editing, deleting bounds |
| release condition | When the hold lifts |
| evidence | Decision record and closure evidence |

**Never use generic or hypothetical legal holds** to retain all data indefinitely.

### 13.2. Holds Do Not Authorize New Purposes

A record held for a dispute **must not be used for marketing, behavioral analytics, or training datasets**. Enforce **purpose restriction** and narrow access controls.

### 13.3. Non-Held Data Must Be Evaluated Separately

If only a subset of records relates to a matter, do not retain the entire database for implementation convenience. Design **precise scoping**, segregate evidence, and minimize remaining data. Once a hold releases, re-evaluate remaining retention bases and disposition eligible data.

## 14. Reducing Storage in Data Warehouses, BI, and Derived Datasets

Warehouses often hold long-lived copies serving multiple teams; this is where **purpose creep** easily occurs.

### 14.1. Do Not Keep Raw Data Just to Report Metrics

A **weekly/regional order count** report can use derived data:

~~~sql
-- Illustrative example: zone derived at an authorized boundary.
SELECT
    delivery_zone,
    DATE_TRUNC('week', completed_at) AS reporting_week,
    COUNT(*) AS order_count
FROM approved_order_reporting_source
GROUP BY delivery_zone, DATE_TRUNC('week', completed_at);
~~~

`DATE_TRUNC` syntax depends on the database. Reports do not need **home addresses and phone numbers** in the dataset simply because the source table has them.

### 14.2. Aggregated Data Still Requires Retention

Evaluate:

- Group sizes and rarity.
- Linkability with other tables.
- Presence of stable IDs or overly granular timestamps.
- Whether the report retains an operational purpose.
- Retention duration and export permissions.

A reviewed aggregate may have its **own retention**; neither copy the source retention blindly nor keep it forever by default.

### 14.3. Lineage for Tracing Copies

A source deletion/restriction decision should trigger checks across:

~~~text
source customer_email
    -> order_notification_view
    -> event archive
    -> warehouse staging
    -> analyst notebook
    -> export file
    -> third-party destination
~~~

Lineage reveals **where raw values must be deleted, where derived datasets require checks**, and where independent retention conditions may apply. Do not assume all derived copies must be deleted or kept: evaluate by purpose and identifiability.

## 15. Retention in Test, Staging, and Development Environments

Production data can be cloned into tests or notebooks to debug issues. Unmanaged, this data often outlives **the primary copy**.

### 15.1. Prefer Synthetic Data

For unit/integration tests, use:

- Fake emails on example-reserved domains.
- Synthetic addresses, names, and contact numbers.
- Unicode, null, length-boundary, and complex state cases.
- Region/location values unlinked from real people.
- Non-privileged dummy tokens.

If debugging requires analyzing an issue tied to real data, evaluate **de-identification or extracting the failure characteristic** before copying production rows.

### 15.2. If a Production-Derived Exception Is Granted

Document:

1. Specific test/incident purpose.
2. Minimal field set and record count.
3. Masking/pseudonymization mechanism and residual risk.
4. Authorized readers and environment placement.
5. Duration, end-of-purpose trigger, and cleanup.
6. Paths: temp files, artifacts, CI logs, notebook outputs, snapshots.
7. Deletion/permission evidence upon completion.

A test copy **is not exempt from retention policy** simply because it is non-production.

### 15.3. Artifacts and Notebook Outputs

Even after deleting an input dataset, notebooks can retain **output cells**, screenshots, exported CSVs, and histories; CI artifacts can hold dumps. These paths must appear in the inventory and cleanup policy.

## 16. Retention for Third Parties and Shared Data

An API may send addresses to a delivery partner or analytics tool. Once transmitted, the lifecycle extends beyond the sender's database.

### 16.1. Define Before Sharing

| Question | Required Content |
|---|---|
| Which recipient? | Identity, role, and processing scope |
| For what purpose? | Specific task, not "general use" |
| Which fields? | Field allowlist, minimal representation |
| Any copies or forwarding? | Subprocessors, caches, logs, backups |
| Retained until when? | Agreed/approved policy or condition |
| What happens at end? | Return/delete/restrict per applicable obligations |
| How is it verified? | Evidence, attestations, or appropriate checks |
| What if an incident occurs? | Coordination and notification per obligations |

### 16.2. Do Not Promise Absolute Control Over External Copies

Organizations can design contracts, API scopes, payload limits, and partner evidence requests, yet **should not claim all recipient copies are deleted** without confirmation or appropriate verification.

### 16.3. Minimize Data Before Sharing

If a partner only needs the address for an **assigned order**, do not send the customer's entire address history. Source minimization reduces retention risk at the recipient.

## 17. Retention in AI Systems and Derived Data

AI pipelines can create **many hard-to-see copies**:

| Asset | What to Review |
|---|---|
| Prompt/user input | Contains PII or sensitive content; is plaintext needed? |
| Tool call payload | Which fields do external systems receive? |
| Conversation/trace log | Are inputs/outputs logged for debugging? |
| Training/evaluation dataset | Do source records have matching purpose and retention? |
| Embedding/vector store | Can personal information be linked or inferred? |
| Feature store | Are raw data or sensitive attributes kept over time? |
| Model artifact/checkpoint | Is there risk of training data leakage? |
| Caches and temp files | When are they purged, and who can read them? |

### 17.1. Deleting Source Does Not Guarantee Deleting Derived Data

Suppose customer tickets entered a training or embedding set. When source tickets expire, evaluate whether **the derived set retains identifying information or inference risk**, along with practical remediation.

Do not claim deleting a ticket erases information from **all model parameters**. Measures like retraining, filtering, access restriction, or suitable mitigations carry distinct limits and costs; evaluate with system owners and governing conditions.

### 17.2. Use Synthetic Data Before Retaining Raw Prompts

If the goal is testing answer quality, use **synthetic test suites** and aggregate metrics instead of storing full real prompts. If real prompts must be stored for an approved purpose, enforce specific **scope, masking, retention, and recipients**.

## 18. Designing a Lifecycle Service / Policy Engine

A system can comprise:

- **Catalog:** assets, fields, classification, purpose, lineage.
- **Retention registry:** approved rules and versions.
- **Event/trigger source:** order completed, ticket closed, account terminated.
- **Scheduler:** identifies expiration candidates.
- **Policy evaluator:** verifies current purposes, holds, and exceptions.
- **Execution adapters:** DB, cache, object store, queue, BI, vendor.
- **Evidence store:** job status, errors/retries, data-reduction verification results.
- **Monitoring:** backlog, deletion lag, and recovery checks.

~~~mermaid
flowchart LR
    C["Data Catalog + Classification"] --> P["Retention Policy Registry"]
    E["Business Events"] --> P
    P --> S["Lifecycle Scheduler"]
    S --> V{"Re-evaluate purpose / hold"}
    V -- "Needs bounded retention" --> R["Restrict + schedule review"]
    V -- "Eligible" --> X["Deletion Orchestrator"]
    X --> DB[("Primary / replica")]
    X --> Q[("Cache / queue / event")]
    X --> A[("BI / object / archive")]
    X --> T[("Test / temporary data")]
    X --> D["Approved partner process"]
    X --> M["Evidence + failed retries"]
    R --> M
    M --> O["Monitoring / audit"]
~~~

This diagram illustrates a reference architecture; adapters may support only **periodic deletion**, **restriction**, or **manual confirmation** depending on the system. Record actual status and limitations rather than faking instant completion across all branches.

### 18.1. Decouple Policy From Implementation

A config block:

~~~yaml
policy_id: RET_EPHEMERAL_LOCATION_EXAMPLE
purpose_id: FIND_PICKUP_POINT
start_event: LOCATION_SEARCH_REQUESTED
end_event: LOCATION_SEARCH_COMPLETED
storage_scope: REQUEST_OR_SESSION
end_action: EXPIRE_AND_REMOVE
policy_state: NEEDS_REVIEW
~~~

This expresses **design intent**. Code, permissions, jobs, metrics, and tests are needed to turn it into real enforcement.

### 18.2. Failure Handling and Retries

A lifecycle job can fail due to database locks, unresponsive partners, or queue outages. Require:

- States: **PENDING/IN_PROGRESS/FAILED/RETRYING/VERIFIED**.
- Bounded retries with idempotency.
- Dead-letter or exception queues with an owner.
- Alerts when exceeding policy lag thresholds.
- Never log raw data in errors, metrics, or tickets.
- Never mark VERIFIED merely for sending a delete command.
- Verify outcomes at critical targets.

### 18.3. Preventing Race Conditions and Resurrected Data

If a concurrent job writes a record after deletion begins, design controls for **concurrency, event versioning, tombstones, or state machines** fit for the architecture. Pay special attention to replaying old events and restoring snapshots.

## 19. Multi-Purpose Policy Design: Order Service Scenario

Suppose a system stores:

~~~text
orders:
  order_id
  order_status
  created_at
  completed_at
  customer_email
  shipping_address
  delivery_note
  payment_reference
  product_group
~~~

Active workflows include **delivery**, **notifications**, **after-sales support**, **operations reporting**, and **system recovery**.

### 19.1. Data and Purpose Matrix

| Field | Purpose | Active Need Condition | Post-Expiration Handling |
|---|---|---|---|
| shipping_address | Home delivery | Order has active delivery task | Check remaining valid purposes; delete/restrict plaintext per policy |
| customer_email | Order alerts | Selected notification channel active | Stop using for ended purposes |
| delivery_note | Delivery instructions | Order has relevant active task | Avoid retaining free text beyond need |
| payment_reference | Transaction reconciliation | Matching purpose/retention condition active | Restrict, then process per policy |
| product_group | Operations/reporting | Valid order analysis needed | Can use aggregated metrics |
| order_status | Transaction management and audit | Per transaction-record policy | Maintain within defined scope and duration |
| created_at/completed_at | Compute lifecycle triggers and reports | Needed for rules and valid purposes | Manage separate retention; avoid keeping full record just for a timestamp |

### 19.2. Do Not Keep Raw Addresses Just for Statistics

Once delivered, reporting only needs **delivery_zone** and **count**. Process the address inside an authorized boundary, derive the zone, aggregate, and **never pass full addresses to BI**.

If another purpose or obligation requires retaining the address in the source system, address read access must remain restricted to that purpose. Do not treat BI metric retention as a reason to continue sharing raw addresses.

### 19.3. State Transition Scenario

~~~text
Order CREATED
    -> processing/shipping contact may be active

Order DELIVERED/CLOSED
    -> close delivery-purpose access
    -> evaluate other approved retention justifications

If a limited recordkeeping purpose remains
    -> restrict to only required fields and users

If no approved justification remains
    -> mark eligible for deletion
    -> execute deletion/derived-data review
    -> verify known copies and record outcome
~~~

**Event and state names** must match the real system; canceled, refunded, redelivered, or disputed orders may have different milestones. Never turn descriptive text into production rules without approval and testing.

## 20. Deletion Workflows in Distributed Systems

A deletion command should be treated as a **cross-system workflow**, not a single SQL statement.

### 20.1. Example Lifecycle Command

~~~json
{
  "lifecycle_event_id": "DEMO_DELETE_EVENT_001",
  "asset_reference": "DEMO_ORDER",
  "policy_id": "RET_DELIVERY_DESTINATION_V1",
  "policy_version": "1.0",
  "decision": "DELETE_ELIGIBLE_FIELDS",
  "requested_at": "2026-01-01T00:00:00Z",
  "scope": [
    "order_store",
    "fulfillment_cache",
    "approved_analytics_stage"
  ]
}
~~~

Synthetic values; production implementations must authenticate the issuer, validate scope, version, and integrity. Omit raw addresses/emails/secrets from deletion events unless strictly necessary.

### 20.2. Orchestration Steps

1. Verify data and active policy.
2. Check holds, remaining valid purposes, and processing authority.
3. Flag state to stop out-of-scope reading/sharing.
4. Dispatch actions to known stores and adapters.
5. Record ACK/FAIL/RETRY per target.
6. Verify no active access paths remain to deleted data.
7. Evaluate copies on separate cycles (backups/partners).
8. Record minimal evidence and close when criteria are met.

### 20.3. Eventual Consistency Does Not Excuse Verification

Distributed systems may take time to propagate deletions. Policies should define appropriate **verification targets and scopes**, tracking lag, failures, and exceptions. Never mark "globally deleted" immediately after publishing a message without consumer confirmation.

## 21. Deletion Policy on Data Subject Requests

A valid deletion request can trigger a dedicated workflow, yet **not every request results in unconditional deletion of all data**; valid retention obligations or restricted-processing cases may apply.

You must:

- Authenticate and scope the request under applicable conditions.
- Identify data, purposes, and processing parties.
- Evaluate justified obligations and exceptions.
- Delete/restrict eligible data within scope.
- Handle copies and notify recipients per applicable obligations.
- Record outcomes, reasons for retained subsets, and appropriate response mechanisms.

**Never assume every jurisdiction or data type shares identical deletion request procedures or timelines.** Execution must rely on applicable law, contracts, and active policy.

## 22. Testing Storage Limitation Policies

### 22.1. Testing Deletion Eligibility

~~~text
GIVEN an order's delivery purpose has closed
AND   no other approved justification requires raw shipping_address
AND   no valid scoped hold applies
WHEN  the lifecycle evaluator runs
THEN  raw shipping_address becomes deletion-eligible
AND   downstream cleanup tasks are scheduled
~~~

### 22.2. Testing Multiple Purposes

~~~text
GIVEN delivery purpose is closed
AND   a valid recordkeeping purpose requires payment_reference
WHEN  lifecycle processing runs
THEN  payment_reference is restricted to its remaining purpose
AND   shipping_address is not retained solely for that purpose
~~~

### 22.3. Testing Legal Holds

~~~text
GIVEN a valid scoped hold applies to a specific record
WHEN  the normal deletion schedule reaches that record
THEN  deletion is deferred only for held data and duration
AND   access is restricted to hold-related purpose
AND   a hold review/release trigger is recorded
~~~

### 22.4. Testing Logical Expiration and TTL

~~~text
GIVEN one_time_code has expired or was consumed
WHEN  a client attempts to use the code
THEN  access is denied even if storage cleanup is pending
AND   no raw code is written to log or error output
~~~

### 22.5. Testing Logs, Caches, and Events

~~~text
GIVEN a controlled fake address marker appears in a test order
WHEN  normal and error flows execute
THEN  raw marker is absent from unapproved log sinks and traces

GIVEN a delivery address has become deletion-eligible
WHEN  cache and event cleanup workflows complete
THEN  no active cache or consumer view can return that raw address
AND   failures are tracked for retry
~~~

### 22.6. Testing Backup Restore

~~~text
GIVEN a backup predates a verified deletion decision
WHEN  the backup is restored to a controlled environment
THEN  deletion/restriction decisions are reconciled before normal serving
AND   data no longer eligible for use cannot be re-exposed
~~~

### 22.7. Testing Retries/Idempotence

~~~text
GIVEN a delete command is delivered twice
WHEN  adapters process it
THEN  the second processing does not recreate or expose data
AND   completion evidence is consistent

GIVEN a downstream delete attempt fails
WHEN  retry policy runs
THEN  the failure remains visible until verified resolution
AND   the asset is not falsely reported as globally deleted
~~~

### 22.8. Testing Schema/Purpose Changes

~~~text
GIVEN a new field is added to an order entity
WHEN  it is proposed for persistence
THEN  category, purpose, necessity and retention mapping are required
AND   no indefinite default storage is silently assigned

GIVEN a new analytics recipient wants longer retention
WHEN  the sharing contract changes
THEN  retention and purpose review is required before export expands
~~~

These tests are **desired specifications**. Mark PASS only when executed against real data flows and configurations with evidence, and never use real production customer data as markers.

## 23. Retention and Deletion Operational Metrics

| Metric | What to Measure |
|---|---|
| **Retention mapping coverage** | Share of assets/fields with approved purpose, owner, trigger, policy |
| **Over-retention count** | Records/assets remaining past deletion eligibility |
| **Deletion lag** | Time from eligible to verified, by store type |
| **Deletion success rate** | Share of verified actions, not just dispatched commands |
| **Failed/retry backlog** | Unprocessed adapter tasks |
| **Unknown copy count** | Copies lacking an owner/retention policy |
| **Hold aging/review** | Whether holds remain justified and reviewed on schedule |
| **Backup retention compliance** | Expired snapshots dispositioned per policy, restore permissions controlled |
| **Restore reconciliation pass rate** | Whether deleted records reappear after restore |
| **Test data provenance** | Share of test sets using synthetic data or approved exceptions |
| **Log data minimization findings** | Whether logs contain unnecessary or overdue raw data |
| **Vendor offboarding evidence** | Copies returned/deleted/restricted per confirmed terms |
| **Purpose-change review coverage** | Whether new purposes/recipients trigger retention re-reviews |

### 23.1. Counting the Right Denominator

Do not report just "1,000 deletion jobs succeeded." Know:

- How many records are **eligible**?
- How many were processed **at all targets in scope**?
- How many tasks are held due to valid holds?
- How many targets lack immediate deletion and run on separate schedules?
- How many restored records were reconciled?

Never report **100%** while ignoring uninventoried copies or unresponsive targets.

### 23.2. A Dedicated Metric for Sensitive Data

Prioritize retention findings for **HIGHLY_SENSITIVE** or high-impact assets, even if counts are small. System-wide average deletion time can mask critical backlogs.

## 24. Common Mistakes in Storage Limitation

| Mistake | Why Insufficient | Fix |
|---|---|---|
| "Keep it just in case" | Lacks concrete purpose/necessity | Base retention on purpose |
| "Storage is cheap, no need to delete" | Increases exposure surface and risk-handling cost | Storage minimization by design |
| "Keep CONFIDENTIAL 5 years, PUBLIC forever" | Protection level does not dictate duration | Purpose- and obligation-based retention schedule |
| "TTL expired means data is gone" | Cleanup may be asynchronous | Logical expiration and verified physical cleanup |
| "Soft delete equals deletion" | Plaintext stays in storage/backups | Purge or restrict per policy |
| "Deleting source table clears the system" | Caches, logs, BI, queues, vendors persist | Data mapping and orchestration |
| "Backups are unrelated to retention" | Snapshots can retain old records | Backup schedules and restore controls |
| "Restored data is valid again" | Recovery can reverse lifecycle decisions | Reconcile before serving |
| "Legal hold keeps everything forever" | Exceptions require scope and basis | Hold ID, owner, review, release |
| "Archive means permanent retention" | Cold storage is still storage | Purpose, permissions, duration, end-of-life |
| "Masking removes the need to delete" | Plaintext stays at source or remains re-identifiable | Omit/delete when no basis remains |
| "Hashing equals anonymous" | Can be matched or joined | Assess actual identifiability |
| "Deleting key deletes all copies" | Other keys and plaintext may remain | Verify crypto-erasure conditions |
| "Every update resets TTL" | Can extend indefinitely against purpose | Use stable business milestones |
| "Same TTL for every field in a row" | Fields have distinct lifecycles | Field-level retention or split storage |
| "Event logs don't count as copies" | Brokers/DLQs/replays can resurrect data | Retention and replay suppression |
| "AI embeddings contain no PII" | Can link/infer personal info | Assess derived data and lifecycle |
| "Test data isn't production" | May be snapshots of real data | Synthetic data and provenance |
| "Delete command sent means done" | Adapters can fail or lag | ACK, retry, and verification |
| "Approved retention policy means enforced" | Jobs and permissions might not run | Real tests and evidence |
| "Retained data can serve any purpose" | Narrow retention basis does not open new uses | Purpose restriction |
| "No review needed for new partners" | Recipients introduce new lifecycles | Retention and sharing reviews |
| "Keep long enough to avoid calculating" | Trades off against risk and obligations | Event- and value-driven schedules |

## 25. Practice Exercise: Build a Retention Schedule for an Order Platform

An application has:

- Physical and digital product orders.
- Opt-in email notifications.
- Partner-handled delivery.
- Support tickets and free-text notes.
- Weekly/regional order reports.
- API logs and traces.
- Periodic backups, staging, and analytics notebooks.
- An AI service using portions of tickets to suggest request categories.

The current policy simply states:

> **"Retain all customer data indefinitely for investigation if needed."**

### 25.1. Tasks

1. Explain at least five issues with an indefinite retention policy.
2. Inventory at least eight assets, including primary records and copies.
3. For each asset, document **purpose, necessity, retention trigger, owner, and end-of-life action**.
4. Distinguish the retention of **shipping_address**, **order_status**, **one-time code**, and **weekly aggregate**.
5. Identify data to retain for delivery, data needed only for reporting, and data that should not be collected/stored.
6. Create a separate policy for **backups** and explain how to avoid restoring deleted data.
7. Design a process to handle a hypothetical **legal hold** affecting only a few specific orders.
8. Design controls for the delivery partner when the task concludes.
9. Write at least three tests: TTL, deletion workflow, and restore.
10. Specify evidence required to conclude the retention policy is enforced.

### 25.2. Suggested Matrix

| Asset | Purpose | Trigger | Handling Approach |
|---|---|---|---|
| shipping_address | PHYSICAL_DELIVERY | Delivery completed/task closed | Check remaining purposes; restrict/delete per rule |
| notification_email | ORDER_NOTIFICATION | Notification sequence or channel ends | End old purpose, separate retention |
| verification_code | ONE_TIME_VERIFICATION | Used/expired | Invalidate and purge stored value |
| order_status | ORDER_MANAGEMENT | Defined transaction closure event | Retain per justified transaction record |
| ticket_body | ASSIGNED_SUPPORT | Case closed per policy | Restrict/delete and check derived copies |
| weekly_region_count | OPERATIONS_REPORT | Reporting period closes | Separate retention for reviewed statistics |
| API trace | INCIDENT_DIAGNOSTICS | Log created or incident closed | No raw PII; scheduled purge |
| backup snapshot | DISASTER_RECOVERY | Backup cycle and recovery window | Bounded retention, restore permissions, expiry, and reconcile |
| staging fixture | TEST_AUTOMATION | Test/case ends | Synthetic data, environment cleanup |
| partner copy | DELIVER_ASSIGNED_ORDER | Task/agreed terms end | Require return/deletion/restriction and evidence |
| AI-derived feature | APPROVED_AI_PURPOSE if approved | Defined purpose/review event | Assess identifiability and handle derived copies |

Learners should **propose triggers and logic first**, adding quantitative durations **only when verified purposes/obligations and authority exist**. Do not use sample numbers as legal mandates.

### 25.3. Hold Scenario

Assume only order IDs in a specific case have a valid retention basis:

- The hold must record **scope, owner, basis, review date, and release condition**.
- Keep only fields/records needed for the case, not the entire database.
- Restrict access and block reuse for new purposes.
- When releasing the hold, re-evaluate retention; if no basis remains, execute deletion per policy.
- Check related copies; avoid spreading content inside hold-handling tickets.

### 25.4. Illustrative Tests

~~~text
GIVEN a one-time verification code has expired
WHEN it is submitted
THEN it is not accepted even if asynchronous cleanup is pending

GIVEN shipping_address has no remaining retention justification
WHEN the lifecycle worker runs
THEN it is removed/restricted per approved policy
AND downstream copy status is tracked and verified

GIVEN backup snapshot predates a completed deletion
WHEN restore is tested
THEN deletion/restriction decisions are applied before normal access
AND old raw data is not re-exposed
~~~

### 25.5. Evidence to Collect

- Approved retention schedule, policy version, and owner.
- Trigger mappings to business states.
- TTL/job configurations and read/delete permissions.
- Deletion, retry, and post-expiration access test results.
- Backlog, deletion lag, and exception dashboards.
- Systems/copies listed in the data map.
- Appropriate records/ACKs from external recipients.
- Restore rehearsal and reconciliation results.
- Hold, release, and post-release deletion decision records.

## 26. Storage Limitation Implementation Checklist

- [ ] Maintain a data inventory covering **fields, records, datasets, derived data, and copies**.
- [ ] Every asset has a data category, sensitivity, and owner.
- [ ] Every retention purpose has a defined rationale, basis, and scope.
- [ ] Durations are not chosen solely from cheap storage or classification level.
- [ ] Retention triggers are clear business events with timestamps and versions.
- [ ] Necessity and required granularity are evaluated for every active purpose.
- [ ] Rules exist for ACTIVE, LIMITED_USE, ARCHIVED, HELD, and ELIGIBLE_FOR_DELETION.
- [ ] Mechanisms block using data after expiration prior to physical cleanup completion.
- [ ] Unneeded data is deleted, restricted, or transformed per approved policy.
- [ ] Fields within the same row can have distinct retention; architecture accounts for this.
- [ ] TTL/cache/session logic prevents reuse after expiration.
- [ ] Events/queues/DLQs/CDC/replays do not accidentally recreate deleted data.
- [ ] Logs and traces omit unnecessary raw sensitive data and have separate retention.
- [ ] Backups have schedules, restore permissions, and post-restore reconciliation workflows.
- [ ] Immutable storage/legal holds have scope, owner, review, and release conditions.
- [ ] Warehouses, aggregates, and derived data have reviewed classification/retention.
- [ ] Test data, notebooks, and CI artifacts have cleanup, preferring synthetic data.
- [ ] AI prompts, embeddings, features, and training/evaluation datasets have aligned purposes and lifecycles.
- [ ] Third parties have defined retention, deletion/return/restriction terms, and appropriate evidence.
- [ ] Deletion workflows support states, retries, idempotency, auditing, and verification.
- [ ] Never record only "delete command sent"; track outcomes across every target in scope.
- [ ] Measure over-retention, deletion lag, errors, exceptions, and recoverability.
- [ ] Test clock milestones, multi-purpose rules, legal holds, backup restores, and replays.
- [ ] Changes to purpose, recipients, schemas, derived data, or regulations trigger re-review.
- [ ] Every exception has an accountable owner, rationale, and review date.
- [ ] Maintain records proving controls are implemented, not merely documented.

**Remember:** **Storage limitation** is not adding a blanket TTL to a database table. It is designing **lifecycles by purpose, field, business events, and valid retention conditions**, combined with plaintext reduction, use restrictions, retention schedules, and verifiable deletion actions. Data is truly governed only when the organization knows **where it resides, why it remains, who may use it, when it is no longer needed, and whether all copies and restores respect lifecycle decisions**.
