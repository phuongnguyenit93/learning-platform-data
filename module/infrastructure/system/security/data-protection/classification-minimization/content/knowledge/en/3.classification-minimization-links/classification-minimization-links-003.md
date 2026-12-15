# Classification and retention

In the **Links** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, two decisions must go hand in hand: **data classification** and **defining retention periods**. Classification answers *"What impact could this data cause if exposed, altered, or unavailable?"*; retention answers *"For which purpose must or may the data still be kept, until when, and how must it be handled upon expiration?"*

The two decisions are closely related but do not replace each other. High-impact data generally requires stricter controls during storage and deletion, **not automatically a shorter retention period**. Conversely, public data should not persist indefinitely if the processing purpose has ended or policy requires cleanup.

This is the junction between module activities: inventorying data assets, sensitivity labeling, defining usage purposes and sharing scopes, reducing collected fields, masking, restricting access, establishing retention, deleting data, and protecting logs, copies, and test data across the entire lifecycle.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish classification labels from retention rules, retention start triggers, and deletion schedules.
2. Explain why a sensitivity label does not by itself determine the number of days/months/years data must be stored.
3. Design retention policies based on **purpose, applicable obligations, impact level, and copy type**.
4. Map classification labels to controls across active storage, restricted storage, and disposal.
5. Organize deletion or transformation of expired data across primary stores, logs, caches, exports, backups, test environments, and data recipients.
6. Describe evidence verifying policy enforcement along with handling justified retention exceptions.

## 2. Two distinct governance axes

**Classification** is the assessment of data in its usage context: who has access, how severe are the consequences of losing confidentiality (**C**), integrity (**I**), or availability (**A**), and what protective measures apply. An organization may use levels such as "Public," "Internal," "Confidential," "Restricted," or another label set defined in policy.

**Retention** is the duration and conditions under which data is maintained in a given form. A retention policy must specify the start trigger, purpose completion event, retention duration, usage restrictions, expiration action, exceptions, and verification method.

| Governance question | Classification | Retention |
|---|---|---|
| What drives it? | Incident consequences and protection obligations | Active valid purpose, retention obligations, and end point |
| Unit of review | Field, record, dataset, report, flow, or copy | Record type, version, entry, event, or dataset by purpose |
| Output | Label, C/I/A impact rating, handling requirements | Start milestone, expiration condition, duration, and disposal action |
| When to review? | When content, scale, linkage, or recipients change | When purpose, retention basis, business process, or duration changes |
| Example | Customer phone list requiring restricted access | Keep phone numbers long enough to complete delivery and handle valid requests |

The two axes intersect at **control decisions**: if a copy containing sensitive data is stored for six months, that copy still needs commensurate protection throughout those six months, even if rarely accessed. When the purpose ends, the label helps determine secure handling and the rigor of deletion evidence.

### 2.1. Three common misconceptions

- **"Sensitive data is always deleted after 30 days."** There is no universal limit like that. Some records must be retained for applicable obligations, while many sensitive fields can be deleted much sooner.
- **"Public data can be kept forever."** Public viewing access does not answer how long data still needs to exist, who may edit it, or whether removal obligations apply.
- **"We have encryption, so retention is unnecessary."** Encryption restricts unauthorized access, yet data and keys still exist. Longer retention increases copy spread and access exposure; clear deletion or expiration schedules are still required.

## 3. Relationship between impact, purpose, and retention period

In practice, data handling decisions can be framed by three input groups:

1. **Impact:** severity of consequences if data is exposed, altered, lost, or unavailable; evaluate C, I, and A separately.
2. **Purpose and obligation:** justified processing purpose, contractual/legal obligations, evidence preservation needs, and usage limits.
3. **Lifecycle:** whether data is actively used, in restricted storage, de-identified, due for deletion, or in backups awaiting cycle expiration.

The policy for **how long to keep** stems primarily from the second group and business events in the third group. Classification results from the first group determine the appropriate protection level during the approved retention period.

A helpful rule of thumb:

> **Classification labels determine "how to protect"; retention determines "why to keep, for how long, and how to end."** Both must apply to the right asset and the right purpose.

Avoid applying one label or one retention period system-wide when data fields have different purposes and impacts. A single order record may contain a transaction ID needed longer for reconciliation, a shipping address needed only briefly, and a delivery note that should be deleted early because it has no value after order completion.

### 3.1. Retention is not permission to keep using data for any purpose

Data may need to be retained to meet record-keeping obligations yet **no longer be permitted for advertising, behavioral analytics, or routine support**. In that case:

- Terminate access permissions and processing flows for the original purpose.
- Retain only the minimal data needed for the remaining valid obligation.
- Move to a restricted storage scope or a "retrievable only upon valid basis" state.
- Delete when the final basis ends, absent a newly approved valid exception.

This ties retention to **purpose limitation**: a reason to retain does not automatically expand usage rights.

### 3.2. Longer or shorter retention can change exposure

Longer storage increases the window during which data can be accessed or copied, and can increase accumulated volume. Therefore, classification assessments must consider **scale and time coverage**. However, long retention does not automatically require upgrading a label to the highest tier; consequences must be evaluated in the new context.

For example, keeping 10 years of purchase history may enable detailed behavioral inference compared to one week of records. The impact of an **accumulated dataset** can exceed that of a single transaction. Retention and classification policies therefore require review when data volume grows or stores are combined.

## 4. How to build a well-founded retention policy

A good policy is more than a "90 days" number. For each data group, specify at least:

| Attribute | Question to answer |
|---|---|
| **Subject / asset** | Which data: field, record, file, backup set, or log? |
| **Owner** | Who is responsible for determining purpose and approving duration? |
| **Classification** | What C/I/A ratings and overall label currently apply? |
| **Purpose** | Which activity is the data kept to complete? |
| **Retention basis** | What valid business need, legal/contractual obligation, or preservation requirement? |
| **Start trigger** | Counted from collection, transaction completion, ticket closure, or contract end? |
| **Duration / condition** | Keep until which milestone, or until which event occurs? |
| **Post-primary-purpose state** | Delete, hide from operational flows, restricted archive, aggregate, or verified anonymization? |
| **Copies and recipients** | Does policy apply to logs, exports, backups, caches, tests, and partners? |
| **Exceptions** | Who may pause deletion, for what reason, which scope, and when reviewed? |
| **Evidence** | How does the system prove timely state transition or deletion? |

**Do not invent legal retention periods** from data type names. Where retention by law or contract is required, look up and document the rules actually applicable to the jurisdiction, scope, and timeframe. Examples like "30 days," "90 days," or "24 months" below illustrate design mechanics only, not mandatory requirements in Vietnam or elsewhere.

### 4.1. Defining the right retention start milestone

A major source of error is using a technical timestamp misaligned with business reality. Examples:

| Data | Potentially suitable start milestone | Error-prone milestone |
|---|---|---|
| Login session | Session end time or event generation time | Date user last opened any page |
| Support ticket | Time ticket closed and follow-up window expired | Time ticket created when resolution time varies |
| Delivery record | Time order completed / justified support window ended | Each staff note edit resetting and extending retention |
| Test dataset | Dataset creation date and test cycle end date | Last server reboot date |
| Diagnostic logs | Event generation time | Time collector re-ingested logs after region migration |

If an `updated_at` column is used as the expiration basis for every record type, an unrelated update can extend retention indefinitely. Instead, store `retention_start_at` or `expire_at` derived from the exact business event.

### 4.2. Multiple purposes, multiple retention limits

A data item may simultaneously serve transaction processing, customer support, and accounting documentation. Do not mechanically apply the longest duration of one purpose to **all** fields and **all** usage permissions.

Approach:

1. Record each purpose with its genuinely needed fields and corresponding basis.
2. When one purpose ends, revoke usage permissions for that purpose even if data must remain for another purpose.
3. Separate or minimize fields for long-term storage; do not retain full payloads just because a few reconciliation values are needed.
4. Delete or anonymize portions lacking ongoing purpose or retention obligation.
5. When the final basis ends, execute end-of-lifecycle disposal per policy.

For example, for the same order: reconciliation may need the transaction ID, total amount, and voucher for a verified period, without keeping delivery notes containing personal contact instructions for that entire duration.

## 5. Mapping classification to controls during retention

The table below illustrates how **impact levels** affect handling controls. Levels T0–T3 are hypothetical practice labels, **not a universal classification standard**. Organizations must substitute approved labels and keep separate C/I/A assessments.

| Illustrative label | During active use | When moved to restricted storage | When due for deletion / disposal |
|---|---|---|---|
| **T0 — Public** | Viewable within published scope; edit rights still controlled | Keep published copies with clear provenance and version | Unpublish or delete copies no longer serving a purpose on schedule |
| **T1 — Internal** | Shared only within business groups with a need | Limit access accounts, close unnecessary edit rights | Delete and record completion status appropriate to control level |
| **T2 — Confidential** | Role-based access, minimize displayed fields, appropriate masking, encryption | Separate from daily access environments, log retrievals | Monitored scheduled deletion; handle copies and notify receiving systems |
| **T3 — Restricted** | Least privilege, restrict bulk exports, protect keys and audit | Approval-based access, track exceptions, restrict storage/recipients | Controlled execution, verify scope and deletion evidence; attend to keys, snapshots, and restores |

This table governs only **control rigor**. There is no "T3 = 7 days" column because such a formula would accidentally turn security labels into legal or business rules.

### 5.1. C, I, and A impacts can drive different controls

- If **C is high**, limit readers, exported fields, storage locations, and replication paths; reduce live data as soon as possible when purpose ends.
- If **I is high**, protect accuracy throughout retention: reconciliation records, signatures, versioning, necessary change history, and unauthorized-modification detection.
- If **A is high**, backups, resilience, or controlled replicas may be needed for business continuity. Yet **system recovery backups** and **long-term record archiving** are distinct purposes requiring separate rules.

For example, a published exchange rate table has low C but high I; it can be read broadly while published, whereas only authorized teams may edit it. Conversely, sensitive authentication codes have very high C but usually need to exist only briefly for a session/transaction.

## 6. Integrated lifecycle of classification and retention

~~~mermaid
flowchart TD
  A["Inventory data, purposes, and copies"] --> B["Assess C / I / A impact and assign labels"]
  B --> C["Define duration by purpose / obligation"]
  C --> D["Minimal collection and controlled use"]
  D --> E{"Is current usage purpose still active?"}
  E -->|Yes| D
  E -->|No| F{"Another retention basis or valid preservation requirement?"}
  F -->|Yes| G["Reduce fields, revoke access, move to restricted storage"]
  G --> H["Review basis and expiration date"]
  H --> F
  F -->|No| I["Verified deletion / anonymization / copy expiration"]
  I --> J["Retain minimal evidence and verify outcome"]
  J --> K["Review labels and policies upon change"]
  K --> A
~~~

The lifecycle can be divided into five operational states:

**1. Creation or collection.** Verify purpose, field types, and expected label before ingesting data. Collection restriction is the most effective way to avoid having unnecessary data to delete later.

**2. Active use.** Data serves a valid purpose. Access scope follows role and task; if the UI only needs the last four digits of a phone number, do not send the full number from the API. Block unnecessary information from entering logs and analytics systems.

**3. End of primary purpose.** When an order completes, a ticket closes, or a contract ends, evaluate remaining purposes. Marketing flows may stop and detailed delivery data may be deleted while retaining required minimal documentation.

**4. Restricted storage (restricted/archive).** If a valid obligation or purpose remains, move data to a zone accessible only under the remaining basis, typically reducing fields, reducing users, and logging retrievals. Moving from active to archive **does not automatically make data less sensitive**.

**5. End of lifecycle.** When no valid basis remains, delete from managed stores or transform to eliminate identifiability under verified criteria. Track copy expiration and verify deleted data does not reappear after a restore.

In every state, if recipient scope, data volume, or linkability changes, classification must be reconsidered. If processing purpose or obligations change, retention must be reconsidered.

## 7. End-to-end example: e-commerce platform

Suppose an e-commerce system collects order info, delivery addresses, support interactions, diagnostic events, and maintains backups. Labels T0–T3 and durations below are **purely hypothetical to illustrate design**, not legal retention recommendations.

| Asset | Hypothetical label | Purpose and trigger | Example duration | Upon expiration |
|---|---|---|---|---|
| Delivery address of completed order | T2 | Delivery, handling issues; counted from completion and end of support window | 30 days after approved business milestone | Delete address details when no other basis remains; retain minimal voucher if justified |
| One-time recipient delivery note | T2 | Instructions for delivering current order; counted from confirmed delivery | 7 days | Delete note field and related caches/exports |
| Support ticket records | T2 | Handling and reviewing requests; counted from ticket closure | 90 days | Delete or separate unneeded data, handle attachments |
| Accounting vouchers, transaction reconciliation | T2–T3 depending on scale and impact | Financial evidence; counted from milestone per verified rule | 24 months in illustrative exercise | Retain only mandatory fields; delete when obligation ends |
| Diagnostic logs stripped of sensitive payloads | T1–T2 depending on content | Error investigation; counted from event generation | 14 days | Expire in log storage and copies per policy |
| Periodic database backups | Follows source data impact, e.g. T3 | Incident recovery; counted from backup creation | 21-day rotation cycle | Destroy expired backups, protect keys and restore capability |

Durations in the table are not "ready-made appropriate levels" for production. An actual organization must approve each duration based on purpose, obligations, and involved systems. Within the same backup containing near-expired data, restore rules and rotation cycles must be designed so they **do not reactivate deleted data**.

### 7.1. Analyzing an order record

Suppose an order row contains:

~~~text
order_id:          ORD-58231
customer_ref:      CUS-30812
recipient_name:    Nguyen A
recipient_phone:   09xxxxxxxx
shipping_address:  [shipping address]
delivery_note:     [recipient contact instructions]
total_amount:      850000
delivered_at:      2026-10-01T10:00:00Z
~~~

The system should not keep the entire record intact just because `order_id` and `total_amount` are still needed for reconciliation. After delivery concludes:

1. Verify which data portions remain needed for support or resolving valid requests.
2. Delete the `delivery_note` field early if it no longer serves a purpose.
3. At the approved deadline, delete or separate recipient and contact details.
4. Store separately only the minimal justified reconciliation info; apply labels reflecting the impact of what remains.
5. Check whether search indexes, caches, exports, logs, and analytics warehouses still hold the deleted fields.

**Common mistake:** using a single `retain_until` value for the whole row when columns have different purposes and durations. Use table splitting, separating granular data, or field-group policies to enforce scoped deletion.

### 7.2. Retention and masking on the support screen

An agent may be authorized to look up an in-transit order while needing only a masked phone number and address for the active task. Once the order completes, the UI should not keep returning full contact details merely because the record is kept for reconciliation.

Corresponding decisions:

- **Classification:** specifies who is permitted to read which information.
- **Minimization:** limits API-returned fields, avoiding excessive payload collection.
- **Masking:** hides values on screen during the authorized usage window.
- **Retention:** turns off usage purpose, revokes access, reduces stored fields, and deletes on schedule.

Masking **is not deletion**, and encryption **is not the end of retention**. If the database still retains the raw value, a policy must still govern that value.

## 8. Classification and retention for logs, copies, backups, and tests

Retention scopes often fail because they are implemented only in production database tables. In reality, the same information may exist in different places for different purposes.

### 8.1. Logs and telemetry

Logs for observability, troubleshooting, or investigation need their own duration. The first rule is **not recording secrets and unnecessary personal data at the source**. Items that typically must be filtered include tokens, passwords, session cookies, payloads with addresses, or payment details.

Example:

~~~text
Inappropriate:
ERROR deliver failed request={"customer":"...","phone":"...","token":"..."}

Better:
ERROR deliver failed order_ref=ORD-58231 error_code=ADDRESS_VALIDATION
~~~

The log in the better example can still link to the order via `order_ref`, so it must be classified by context and restricted to authorized lookup users. If a log contains T3 values due to an application bug, it cannot be treated as T1 just because the folder is named *logs*. Handle the mislogging incident, control existing copies, and fix the source.

Logs are deleted by **event generation time** or an appropriate trigger, not when the system re-indexes data. Policy must cover every log tier: ingestion, hot search, cold archive, and replicas.

### 8.2. Caches, exports, and reports

- **Cache:** set TTL by cache purpose and security requirements. When source data reaches deletion or access is revoked, implement proper invalidation rather than assuming waiting for the full TTL is enough.
- **File exports:** CSV, PDF, or spreadsheet files extracted from confidential data must carry independent labels and expiration schedules. Download permissions, storage locations, and file sharing all fall under governance scope.
- **Aggregated reports:** downgrade labels or extend retention only after verifying no significant identifiability or reverse-inference remains in context. A table with small groups can still reveal an individual.
- **Third-party data:** policy must document recipients, sharing purposes, retention limits, and how expiration handling is requested under applicable agreements and obligations.

### 8.3. Backups and snapshots

Backups typically hold many data types and large record counts, creating high impact even when encrypted. **A backup's purpose is recovery**, not serving as a new data store for analytics or testing.

To align record retention with backup cycles:

1. Define backup lifespan, rotation policy, and access permissions.
2. Protect backups commensurately with source data; manage encryption, keys, download restrictions, and restore permissions.
3. If a record cannot be deleted from an immutable backup, document usage restrictions and when the backup naturally expires. Evaluate alignment with applicable deletion obligations in context.
4. Maintain minimal deletion markers or event logs so that after a **restore**, the system reapplies prior deletions, revocations, or masking.
5. Periodically test recovery scenarios: do expired records reappear in the app, search, caches, or exports?

**Do not assume backups are exempt from all deletion obligations.** Handling depends on backup type, immutability, retention basis, record-separation capability, and applicable rules. Destroying encryption keys constitutes an appropriate disposal measure only after thoroughly evaluating key copies, algorithms, recoverability, and related requirements.

### 8.4. Test and development data

Do not move intact T2/T3 production copies to test just because "we only keep them for a few days." Even with short retention, a weakly protected environment creates major impact upon exposure. Prefer synthetic or artificial data, and use real data only with purpose, approval, and commensurate controls.

For every test dataset, record creation date, owner, target systems, label, auto-expiration date, and deletion owner. Upon test completion, delete related snapshots, downloads, logs, and environment images.

### 8.5. Anonymization and pseudonymization

- **Pseudonymization** replaces direct identifiers with codes, though mapping tables or linkage potential may remain. Data still requires appropriate classification and retention.
- **True anonymization** requires verifying re-identification resistance in context, including linkage with external sources. Post-transformation, the output dataset must be **re-evaluated**, not just automatically relabeled.
- **Aggregation** can reduce sensitivity, yet overly small data cells can still reveal an individual. Output report retention must be decided according to its own purpose.

Do not treat replacing names with hashes as proof that data is anonymous.

## 9. Handling retention exceptions: legal hold and investigation needs

Occasionally data due for scheduled deletion must be preserved for a valid legal requirement, contract, or investigation. A clear **exception workflow** is needed rather than adding an indefinite hold flag with no known owner.

A retention exception should include:

- Request ID and authorized approver.
- Basis, data scope, subjects, and copies requiring preservation.
- Start time, review schedule, and release conditions.
- Purpose and accessor limits; classification-based protections remain active.
- Enforcement mechanism ensuring deletion jobs do not destroy preserved-scope data.
- Process to resume scheduled deletion once the exception ends.

Crucially: **holds must be precisely scoped**. A requirement to preserve documentation for one transaction does not automatically allow keeping all marketing data or fields for every customer. When the requirement ends, recalculate retention status and dispose of overdue records.

### 9.1. Multiple retention bases problem

Suppose data has:

- Operational purpose ending Dec 01.
- Reconciliation basis requiring certain fields until Mar 01.
- A hold applied to one transaction until a release decision.

On Dec 01, operational usage permissions end, while mandatory reconciliation fields move to restricted storage. The hold preserves only its designated scope. On Mar 01, if the hold has not been released, items within the hold scope remain preserved; **other fields lacking a basis are deleted on schedule**. When the hold is released, do not automatically grant a new retention window; reconcile all active bases and immediately dispose of expired data.

## 10. Designing retention enforcement mechanisms

A retention policy is valuable only when translated into verifiable operations. A typical system needs:

- **Data catalog:** data assets, owners, purposes, classification labels, storage locations, and sharing flows.
- **Policy registry:** policy versions, start triggers, durations, retention conditions, and expiration actions.
- **Lifecycle engine:** identifies due records/files and triggers state transitions or deletion requests.
- **Access control:** enforces permissions by label, purpose, and active/archive state.
- **Deletion propagation:** propagates disposal commands to caches, search indexes, exports, analytics stores, and relevant processors.
- **Evidence and review:** records outcomes, errors, exceptions, and review timestamps.

Not every organization needs to build a custom "engine." Storage platform TTL/lifecycle features can be combined with jobs, deletion APIs, data catalogs, and approval workflows. What matters is that enforcement covers the right data scope and is verifiable.

### 10.1. Illustrative policy in YAML

The snippet below is an **educational example of a governance policy**, not the structure of a lesson metadata file:

~~~yaml
policy_id: delivery-contact-retention-v1
asset: orders.delivery_contact
owner: delivery_operations
purpose:
  - complete_delivery
  - handle_approved_delivery_support
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
data_fields:
  - recipient_name
  - recipient_phone
  - shipping_address
  - delivery_note
retention:
  start_event: delivery_support_window_closed
  duration: P30D
  duration_note: illustrative_only_not_a_legal_requirement
  expires_at_source: approved_business_event
  on_expire: delete_or_minimize
handling:
  production_read: approved_roles_only
  display: task_based_masking
  export: restrict_and_expire
  logging: omit_contact_values
  test_data: synthetic
  access_after_purpose: revoked
copies:
  - operational_database
  - search_index
  - cache
  - managed_exports
  - downstream_processors
  - backups_under_rotation_policy
exception:
  allowed: documented_hold_only
  require_approver: true
  require_review_date: true
verification:
  deletion_evidence: required
  restore_revalidation: required
review_when:
  - purpose_changes
  - classification_changes
  - sharing_changes
  - retention_basis_changes
~~~

The value `P30D` is a 30-day duration in ISO 8601 duration notation, shown only to illustrate representation. Implementation must define exact expiration dates, timezones, exceptions, and events that can change policy state.

The example policy applies only to delivery contact data. If transaction vouchers must be retained under another basis, define a separate policy or data component rather than arbitrarily altering the whole record's duration.

### 10.2. Pseudocode for expiration processing

The flow below illustrates the concept, not production-ready code:

~~~text
for each asset_record selected_for_retention_review:
    policy = resolve_effective_policy(asset_record)
    classification = resolve_classification(asset_record)

    if data_purpose_still_active(asset_record, policy):
        enforce_active_access_rules(classification, policy)
        continue

    revoke_access_for_completed_purposes(asset_record)

    retained_fields = fields_needed_for_other_valid_bases(asset_record)
    minimize_fields_not_needed(asset_record, retained_fields)

    if has_approved_hold_covering(asset_record):
        restrict_access_for_hold_scope(asset_record)
        schedule_hold_review(asset_record)
        continue

    if now_utc >= policy.expire_at:
        create_idempotent_deletion_task(asset_record, policy.version)
        propagate_to_covered_stores_and_processors(asset_record)
        record_minimal_deletion_result(asset_record, policy.version)
        verify_access_and_replica_state(asset_record)
~~~

A real flow must handle concurrent transactions, retries, pagination, transient errors, backup rotation, late events, system clocks, and recovery; never run broad deletion queries before verifying scope. **Idempotent** means re-running a command produces no incorrect side effects or deletes data beyond the approved scope.

### 10.3. Key operational guarantees

**Consistent timestamp calculation.** Use UTC for technical comparisons while clarifying business-day and timezone rules if policy says "after 30 days" or "until month-end." Test day-boundary edge cases.

**Policy versioning.** When retention changes, know which records follow which version, when changes take effect, and whether historical data requires processing. Never silently extend retention without an approved basis.

**Prevent zombie copies.** Restores, event replays, or delayed syncs can recreate deleted data. Design reconciliation between deletion state and recovery events, keeping only the minimal technical evidence required.

**Do not record sensitive data in deletion evidence.** Audit logs may store operation ID, count, policy version, confirming systems, and restricted reference IDs. Logging raw deleted payloads turns the audit log itself into an out-of-purpose copy.

**Error handling and monitoring.** Systems must detect overdue records, failed deletions, unconfirmed processors, overdue backup rotations, and unreviewed holds.

## 11. Reviewing labels and retention when the system changes

Classification and retention must be reviewed together whenever changes occur:

| Event | Need to re-evaluate classification? | Need to re-evaluate retention? |
|---|---|---|
| Collecting additional address or identifier fields | Yes: does exposure impact increase? | Yes: is the new field truly needed, and for how long? |
| Opening a partner export API | Yes: recipient scope and impact? | Yes: how long does the recipient keep it, and when deleted? |
| Joining multiple datasets into behavioral profiles | Yes: re-identification potential and scale? | Yes: does joining have a valid basis and separate limit? |
| Moving a database to a test environment | Yes: label matches content | Yes: expiration and deletion of env, snapshots, and logs? |
| Moving active records to archive | Yes: do access controls match label? | Yes: purpose limits and archive duration? |
| New preservation obligation | Yes: controls for longer-stored data? | Yes: hold scope, approver, and review date? |
| Anonymizing or aggregating data | Yes: verify and re-evaluate output | Yes: when is source deleted; for what purpose is output kept? |
| Changing backup provider | Yes: storage security, keys, restore rights | Yes: retention, rotation schedule, deletion, and post-restore checks? |

On every event, update both **source assets** and **related copy inventories**. Never merely update labels in a data catalog while leaving deletion jobs and access controls on old policies.

## 12. Measurement and verification

The following criteria evaluate enforcement rather than merely checking that policy documents exist:

| Metric / evidence | Meaning | Usage |
|---|---|---|
| Percentage of assets with approved label and retention | Shows governed scope | List assets missing owner, label, duration, or trigger |
| Count of unprocessed overdue records | Detects data outliving its purpose | Analyze root causes by system and impact level |
| Deletion command success, retry, and failure rates | Verifies engine operation | Set alerts and remediation procedures |
| Copy coverage scope | Avoids forgetting logs, exports, caches, tests, backups | Compare data lineage with policy enforcement points |
| Holds due for review | Prevents indefinite exceptions | Check accountable owners and new decisions |
| Restore test results | Detects deleted data returning | Verify state after restore and replay |
| Archive access permissions | Protects data kept under obligations | Review who reads, why, and during which window |

Avoid mechanical KPIs like "100% of sensitive data must be deleted in 30 days," which may conflict with valid purposes and retention obligations. A better KPI is **100% of in-scope assets have a justified policy enforced on the approved schedule**.

### 12.1. Recommended test suite scenarios

1. Record expires exactly at midnight in the business timezone.
2. Record note edited after purpose ends: duration does not auto-extend.
3. Ticket legitimately reopened: approved milestone rule applies, with reason history.
4. One field expires while voucher fields retain a valid basis: only unneeded portions are deleted.
5. Hold applies to a single transaction: deletion job does not mistakenly preserve all customers' data.
6. Test dataset expires: verify snapshots, logs, and export files as well.
7. Backup restored after deletion commands: expired data does not return to active state.
8. Third-party processor fails deletion confirmation: job is tracked and retried under controlled workflow.

## 13. Anti-patterns to avoid

| Wrong practice | Why it is problematic | Improvement |
|---|---|---|
| Fixed retention days tied to each classification label | Ignores specific purpose and obligations | Decouple duration from label, link via asset/purpose |
| Single duration applied to an entire multi-field row | Retains excess info or under-retains vouchers | Split fields, records, and purposes; handle partially |
| Using last-updated date to compute expiration | Technical edits auto-extend retention | Use defined business triggers |
| Deleting main table while keeping CSVs/logs/tests forever | Data persists and can still leak | Inventory copies and propagate disposal requests |
| Downgrading label after masking | Raw values and access paths still exist | Classify by actual data and verify transformations |
| Granting broad read access to all archives | Post-primary-purpose data remains exposed | Revoke old purpose, restrict access to remaining basis |
| Using backups as long-term record archives | Mixes recovery purpose with archiving, hard to delete | Design backup retention and permissions separately |
| Holds lacking review dates or scopes | Data is kept indefinitely | Require approval, scope limits, review schedules, and release |
| No post-restore checks | Deleted data can reappear | Reconcile deletion state and run restore tests |
| Deletion audit logging full payloads | Creates a new sensitive data store | Keep minimal evidence without repeating raw data |

## 14. Practice exercises

### Exercise 1 — Must high classification always be deleted early?

A reconciliation record contains sensitive customer info and has a verified retention obligation longer than order processing time.

**Task:** propose how to retain the record while reducing risk.

**Solution guide:** keep minimal fields covered by the obligation; terminate the delivery purpose and its permissions; move the record to restricted storage; protect according to actual classification; delete when the obligation ends. Do not infer duration from the "Confidential" label.

### Exercise 2 — Aggregated data for long-term analytics

The analytics team wants to keep a multi-year report showing only revenue by product group, yet some groups have only one customer.

**Task:** can the data already be treated as public or kept long-term?

**Solution guide:** not yet conclusive. Evaluate buyer inference risk from small groups or auxiliary data sources. Group further, drop attributes, apply display thresholds, or use other risk-reduction measures. Re-evaluate the classification of the **output report**, then define its separate purpose and retention; source data remains subject to its own deletion rules.

### Exercise 3 — Restore resurrects expired data

A customer submits a valid deletion request, and the primary system processes it. Two weeks later, operations restores an old backup and the record reappears.

**Task:** identify design points needing improvement.

**Solution guide:** define backup policy; restrict restore access; maintain minimal technical deletion markers and post-restore deletion reapplication mechanisms; check indexes, caches, exports, and resynced processors; add recovery tests to operations.

### Exercise 4 — Applying one duration to the entire ticket

A support ticket contains request ID, error description, phone number, image attachments, and a session token accidentally pasted into the body. The system plans to retain the entire ticket for 180 days.

**Task:** what must be done before approval?

**Solution guide:** remove the token immediately under appropriate incident handling and assess exposure scope; reclassify the ticket and attachments; determine fields truly needed for support/reconciliation; choose justified triggers and durations per group; apply masking and access restrictions; ensure logs and test data do not receive redundant copies.

### Exercise 5 — A third party keeps data longer

A delivery partner receives name, phone number, and address to deliver an order. The order completes, but the partner keeps the entire payload "for convenient lookup."

**Task:** which classification and retention decisions apply?

**Solution guide:** clarify permitted retention purpose and duration at the recipient, plus access controls and protection commensurate with source data; reduce fields when purpose ends; track deletion requests and confirm execution per agreements and applicable obligations. Never implicitly permit indefinite retention just because data was shared.

## 15. Implementation checklist

Before putting a data group into operation, designers and approvers must confirm:

- [ ] Related fields, assets, storage locations, copies, and recipients are inventoried.
- [ ] A clear processing purpose exists and only truly needed fields are collected.
- [ ] C/I/A impact assessments, labels, and contextual rationales exist.
- [ ] Distinct retention bases and durations exist per appropriate data group/purpose.
- [ ] Triggers, timezones, expiration conditions, and post-expiration actions are precisely defined.
- [ ] Active and archive access are restricted by label and active valid purpose.
- [ ] Masking, anonymization, pseudonymization, and minimal voucher retention are addressed.
- [ ] Separate policies exist for logs, caches, exports, backups, snapshots, tests, and data recipients.
- [ ] A retention exception process exists with scope, approver, and review schedule.
- [ ] Overdue detection, error handling, minimal deletion evidence, and restore testing exist.
- [ ] Review triggers exist for changes in purpose, data volume, structure, or sharing scope.

---

**Takeaway:** Classification and retention must be designed as **two coordinated axes within a single data lifecycle**. Classification guides protection levels in each state; retention bounds how long and for what purpose data exists. Policies become effective when data is minimally collected, used by the right people for the right purpose, retained on an approved basis, and verifiably deleted or transformed across both source data and related copies.
