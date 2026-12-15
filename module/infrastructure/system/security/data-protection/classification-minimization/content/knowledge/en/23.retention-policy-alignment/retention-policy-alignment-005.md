# Expiration Review

## 1. Why Does "Expired" Data Still Persist in Systems?

A Spring Boot learning platform manages accounts, submissions, grading results, certificates, support tickets, authentication logs, and operational reports. The engineering team configured several cleanup jobs for old data, yet discovered:

- Long-closed support tickets still have screenshots containing learner information in object storage.
- The search engine still holds indexed copies and previews of documents removed from the primary app.
- Learning reports have been aggregated, yet the data lake retains intermediate tables with `learner_id` and email.
- Some partner export files have expired signed URLs while the underlying export files remain stored.
- Information deleted from the database can reappear when restoring older snapshots.
- Certain records must be retained for obligations or active investigations and cannot be wiped by an age-based sweep job.

Operations asks: "When the expiration date hits, can we just `DELETE` everything?" The answer is **no**. You must know **when the clock started, the retention purpose, the owner, classification, related copies, authorized exceptions, permitted transformations, and execution evidence**.

**Expiration review** is a controlled activity to evaluate a data asset, permission, or exception that has reached a review milestone or expired, and decide to: **delete, minimize data, de-identify when criteria are met, continue retaining under a valid basis, relocate storage, restrict access, or require further verification**. Reviewing never means automatically extending retention; nor can every due item be deleted immediately regardless of other obligations.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson belongs to the **Retention Policy Alignment** chapter. It ties directly to designing classification and minimization policies, inventorying and sensitivity labeling, defining purposes/sharing scopes, masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **data expiry**, **retention expiry**, **purpose expiry**, **access/link expiry**, **exception/approval expiry**, and **policy review due**.
2. Identify proper **start triggers**, timezones, retention rule versions, and state transitions.
3. Connect inventory, labels, purposes, owners, datasets, records, fields, artifacts, and **derived lineage** to retention schedules.
4. Design a **review queue** with owners, decision authority, states, reason codes, SLAs, and audits.
5. Distinguish substantiated **legal/regulatory holds** or retention duties from "just in case" hoarding; prevent indefinite extensions.
6. Design handling actions: delete, purge, redact, aggregate, restrict, purposeful archive, and de-identify where criteria are met.
7. Evaluate actual deletion across DBs, caches, search, message brokers, logs, exports, backups, testing, and third parties.
8. Implement illustrative workflows in SQL, Java/Spring Boot, and event-driven architectures with idempotency, authorization checks, and consistency.
9. Design tests, overdue alerts, closure evidence, and incident response when expired data goes unprocessed or reappears.

## 2. Concepts of "Expiration" That Must Be Separated

### 2.1. There Is No Single Clock for Everything

| Term | Meaning | Example |
| --- | --- | --- |
| **Retention period** | Duration data is retained for a purpose/rule | Keep operational logs for an organizationally approved period |
| **Retention trigger** | Event/milestone starting the retention clock | Ticket moves to `CLOSED`, transaction completes, account closes |
| **Retention expiry** | End of retention period per applicable rule | `closed_at + approved_retention_duration` |
| **Purpose expiry** | Processing purpose no longer needs data in current form | Completing resolution of a support request |
| **Data validity expiry** | The value itself is no longer reliable to use | Expired OTP, expired price quote |
| **Access/link expiry** | View grant, token, or signed URL stops working | Document download link with a short TTL |
| **Publication expiry** | Stop public distribution of content/version | Admissions schedule concludes |
| **Temporary exception expiry** | Approved exception reaches its end | Permission to keep a debug copy for an incident duration |
| **Legal/other preservation hold** | Specific basis requiring suspension of deletion for a defined scope | Evidentiary set related to a dispute requiring preservation |
| **Policy review due** | Periodic policy re-assessment due; specific data not necessarily expired | Annual retention schedule review |
| **Deletion deadline** | Deadline to complete action per applicable obligation/process | Varies by basis, request, and workflow |

**Link expiration does not mean underlying data was deleted.** **An overdue policy review does not mean every record must be deleted immediately**, though it is a governance risk needing action. Conversely, **records past retention must never be kept forever** merely because the overall policy review cycle has not arrived.

### 2.2. Example: Three Distinct Timelines for One Report

A course completion report generated from personal data involves:

1. **Data source:** original learning records with their own business retention period.
2. **Derived export:** CSV sent to a partner, needed only during an approved reconciliation window.
3. **Signed download link:** may expire earlier than the export file itself.

After the link expires, the file may still exist and must be deleted per export retention. Once the export file is deleted, source records may remain validly retained under another rule. Never copy the source TTL blindly onto every derived product.

### 2.3. When Does "Past Due" Not Mean Immediate Deletion?

A record may be in one of these states:

- **Under a valid preservation hold:** the exact required scope must be preserved to avoid wrongful deletion.
- **Awaiting owner verification:** conflicting rules or missing start anchor.
- **In an incomplete deletion job:** requires state tracking, retries, and verification.
- **Validly de-identified or aggregated:** source records and derived copies may follow different paths.
- **Under an independent retention duty:** audit/transaction subsets may carry different periods from support payloads.

Distinguish **time-bounded, authorized, evidenced exceptions** from using "unsure, so keep it" to evade minimization.

## 3. Retention Alignment: From Purpose to Verifiable Action

### 3.1. Retention Is More Than an `expires_at` Field

A complete policy should answer:

1. **What?** Dataset, record, field, object, export, log, backup, or snapshot.
2. **Why keep?** Specific purpose, obligation, or valid processing basis.
3. **When does it start?** Business trigger or occurrence time.
4. **How long?** Retention window, termination conditions, review schedule.
5. **Who decides?** Data owner, reviewer, security/privacy/legal within scope.
6. **What happens at expiry?** Delete, minimize, transition state, archive, revoke links, or further review.
7. **Where?** Source, replicas, caches, search, queues, logs, exports, backups, vendors, dev/test.
8. **What evidence?** Job/action, policy version, target scope, verification results, exceptions.

A TTL with the wrong trigger can **delete too early** or **retain too long**. A job wiping the main table while ignoring copies fails the intent of data protection.

### 3.2. Policy Alignment Chain

```mermaid
flowchart LR
    I["Data inventory + lineage"] --> C["Classification + data categories"]
    C --> P["Processing purpose + owner"]
    P --> R["Retention rule + trigger + duration"]
    R --> E["Expiry evaluation / review queue"]
    E --> D{"Decision + obligations"}
    D --> A["Delete / minimize / restrict / archive / hold"]
    A --> V["Verify source + copies + destinations"]
    V --> U["Audit evidence + next review"]
```

**Retention alignment** means retention rules trace back to **assets, owners, purposes, labels, categories, data flows, and copies**. Changing a purpose or recipient invalidates old retention assumptions until re-evaluated.

### 3.3. Data Categories Identify Risk, Not Automatic TTLs

| Category | Examples | Key review questions |
| --- | --- | --- |
| Authentication data | Sessions, reset tokens, OTPs, verification logs | Has the value expired; is there account-takeover risk from lingering copies? |
| Learner profile | Email, phone, profile details | Does each field still have a purpose, or is an account ref enough? |
| Assessment result | Scores, terms, regrades, certificates | Are there integrity/academic record preservation duties? |
| Support ticket | Thread content, attachments, screenshots | When was it closed; do attachments have a different TTL than text? |
| Operational telemetry | Request IDs, latency, error events | Are raw events needed long-term, or only histograms/aggregates? |
| Security audit | Actor/action/time/outcome | Are there separate evidence preservation and access-restriction duties? |
| Public catalog | Course descriptions and media | Is the publication still valid; were superseded versions properly unpublished? |
| Export/partner copy | CSV/PDF, recipient-scoped files | Once purpose/share link ends, how are files and partner copies handled? |
| Test data | Synthetic data, conditional production copies | Is production data truly needed; is it time to clean the environment? |

Never assign one fixed number to all "sensitive" or "public" data. Classification drives **safeguards and review rigor**; duration must rest on purposes/obligations and applicable policies with specific owners.

### 3.4. Sample Retention Schedule

| Stream/asset | Trigger | Target on expiry | Special review |
| --- | --- | --- | --- |
| Temporary upload | Abandoned upload or workflow end | Delete temp content and previews/caches | Was the artifact attached to a primary record? |
| Support attachment | Ticket closed and retention need ended | Delete/minimize excess content; check objects/indexes | Is there an approved investigation hold? |
| Password reset token | Token created or newer token issued | Invalidate, delete/expire credential material | Avoid logging tokens; keep audit separate |
| Debug export | Artifact created for incident | Delete export file/links/queues when scope ends | Ticket/approval, recipients, and deadline |
| Operational trace | Event time or ingest per rule | TTL, roll-up where purposeful | Did sensitive fields leak into spans? |
| Certificate audit | Issued or revoked per rule | Retain/delete per defined obligation | Integrity, versions, and correction events |
| Partner report | Delivery and end of reconciliation period | Revoke access, delete company-controlled copies | Recipient contracts and copies |

All durations in the table are **framed by triggers and actions**, avoiding assumed day counts as mandatory rules.

## 4. Selecting the Right Clock, Trigger, and Retention Window

### 4.1. Common Trigger Patterns

- **Creation-based:** counted from `created_at` or `event_time`.
- **Completion-based:** counted from `closed_at`, `finalized_at`, or `delivered_at`.
- **Termination-based:** counted from end of account/contract/service.
- **Last-action-based:** counted from a defined valid action (prevent meaningless activity from extending retention).
- **State-dependent:** distinct stages follow different rules, e.g., `DRAFT`, `ISSUED`, `REVOKED`.
- **Purpose-ended:** when a specific purpose ceases.
- **Fixed review date:** an exception requiring authorized re-assessment on a specific date.

**Choose business-meaningful, tamper-resistant triggers.** Updating `last_accessed_at` every time someone opens a page should not automatically prolong personal data retention.

### 4.2. Conceptual Formula

For data `d` under rule `p`:

\[
t_{\mathrm{expiry}}(d,p)=t_{\mathrm{trigger}}(d,p)+\Delta_{\mathrm{retention}}(p)
\]

Here `t_trigger` is the authoritative event and `Δ_retention` is the appropriate retention span. When spans use months/years, define **calendar arithmetic**, month-ends, leap years, timezones, and daylight-saving semantics. Never assume "1 month = 30 days" or "1 year = 365 days" when policy uses calendar periods.

**Rule:** store timestamps as normalized instants where appropriate (e.g., UTC/`Instant`), store the **timezone/calendar policy** alongside when decisions rely on local dates, and never compare arbitrary time strings.

### 4.3. Expiry Dates Differ from Review Checkpoints

A record may carry:

- `expires_at`: retention milestone per rule.
- `review_due_at`: when a human or engine must verify conditions.
- `delete_by_at`: expected action deadline per workflow/obligation.
- `access_ends_at`: view/download permission cutoff.
- `hold_review_at`: preservation exception review date.

Never merge these into one `end_date` field when each carries distinct accountability.

### 4.4. Late-Arriving Events and Anchor Corrections

Reprocessing an event does not necessarily restart retention. If a ticket closed on Day 1 and the event reached storage on Day 3, and the trigger is `closed_at`, do not use `ingested_at` to stretch the period. Where source timestamps are untrustworthy, handle per policy rather than blindly trusting client-sent values.

When a trigger is legitimately corrected (e.g., ticket reopened due to unresolved bug):

1. Define whether retention recalculates.
2. Record the reason, authorized actor/flow, and change version.
3. Prevent arbitrary actors from resetting deadlines via fake actions.
4. Inspect existing copies already carrying their own deletion schedules.

### 4.5. Policy Version Changes

A new rule may shorten or lengthen retention. Reviews must identify **effective applicability**: which data falls under old vs. new rules, transition rules or exceptions, and who holds approval authority. Never silently overwrite all `expires_at` values and lose decision history.

## 5. Distinguishing "Retention Review" from "Legal Hold Preservation"

### 5.1. Holds Must Be Scoped

A valid preservation hold typically requires:

- Rationale/basis ID or dossier stored in a protected zone.
- Authorized decision maker/unit.
- Affected datasets, records, time periods, and fields.
- Effective start time and end/next-review conditions.
- Suspended actions (e.g., purge) vs. actions still permitted.
- Audit trail for creation, edits, extensions, and termination.

Never turn a hold on **two tickets** into an excuse to freeze every record across the entire system indefinitely.

### 5.2. Hold Does Not Mean "Everyone Can View It"

Holds may demand preserving evidence, yet **do not relax security and authorization rules**. Held data requires:

- Minimal access and access logging where appropriate.
- Integrity/evidence-chain protection.
- No indiscriminate copying to personal workspaces.
- Scope and access review once the case closes.

### 5.3. One Record Can Carry Multiple Bases

For example, support data ended its operational purpose while an audit portion must be retained under another obligation. You can:

1. Delete attachments and unneeded content.
2. Retain minimal audit events serving the active basis.
3. Restrict access and remove redundant support copies.
4. Set the next review milestone for what remains.

Never resolve conflicts by keeping the whole record "just to be safe" when only a subset needs preservation; nor delete obligated portions without authorization.

### 5.4. Recording Policy Conflicts

| Conflict | Proper handling |
| --- | --- |
| Expiry passed yet valid hold exists | Mark `BLOCKED_BY_HOLD`, verify scope and review date |
| Hold ended yet deletion job has not run | Re-enter queue per active retention; never auto-extend |
| Two different rules apply to one object | Review bases, split data, or build a composite decision |
| Data creator wants extension "just in case" | Require purpose/authority and minimal scope |
| Erasure request conflicts with retention obligation | Classify and escalate to authorized role; never decide silently |

Never derive universal legal rules from examples: laws, contracts, and specific cases can impose different periods and exceptions.

## 6. Expiration Review Must Include Data Lineage

### 6.1. One Source Spawns Many "Descendants"

```mermaid
flowchart TD
    DB[("Learner source records")]
    API["Authorized API"]
    LOG[("Operational log/traces")]
    ETL["ETL: selected columns"]
    RAW[("Temporary table / data lake")]
    AGG[("Aggregated completion counts")]
    EXPORT[("Partner CSV/PDF export")]
    SEARCH[("Search index / preview")]
    CACHE[("Cache")]
    BACKUP[("Snapshots / backup")]
    DB --> API --> CACHE
    DB --> LOG
    DB --> ETL --> RAW --> AGG --> EXPORT
    DB --> SEARCH
    DB --> BACKUP
```

Each branch may have **its own purpose, recipient, retention, and controls**. Never assume deleting from `DB` removes copies from `RAW`, `SEARCH`, `CACHE`, `EXPORT`, or `BACKUP`.

### 6.2. Derived Data Does Not Automatically Share the Same Expiry

| Data | How can it differ from source? |
| --- | --- |
| Support-request export file | Short TTL, ending once ticket/delivery completes |
| Long-term aggregated metrics | May stay longer if valid purpose exists and inference risks are assessed |
| Search index | Must reflect source permissions, deletions, and labels promptly |
| Model features/embeddings | Can still contain/reveal personal data; need separate purpose and retention |
| Access audits | May have different obligations/retention than raw payloads |
| Retry/DLQ | Only for pipeline recovery, not a default archive |

**Lineage locates where data went**, yet does not mean every aggregate must be deleted when a source record expires. Evaluate identifiability, aggregation granularity, obligations, and output purpose.

### 6.3. Two Types of Links

1. **Data lineage:** which sources/columns/records produced the output and which destinations received it.
2. **Retention dependency:** when source state changes (deleted, purpose ended, consent/approval withdrawn, label changed), which outputs must be re-evaluated or updated.

Not every lineage edge triggers automatic deletion. A properly de-identified statistical report may stand under a different decision; an export holding emails cannot invoke "derived" to escape source governance.

### 6.4. Aggregated Data Cases

A `completed_count` report may remain retained for trend analytics once verified to no longer identify or link to individuals under applicable criteria. However:

- Single-person groups can reveal a learner's outcome.
- Differencing two reports can expose individual changes.
- Pseudonymized/hashed data can still be linked.
- Contractual obligations may apply to aggregates.

Always **review content and inference risks** before downgrading labels or setting new retention.

## 7. Inventory Supporting Expiration Review

### 7.1. Required Fields

| Registry field | Purpose |
| --- | --- |
| `asset_ref` / `record_key` | Identifies reviewed object, avoiding direct PII |
| `dataset_ref`, `schema_version` | Ties object to inventory |
| `category_label` | Indicates sensitivity/obligations |
| `purpose_id`, `retention_policy_ref` | Basis for keeping and governing rule |
| `rule_version` | Tracks which logic produced the expiry |
| `trigger_type`, `trigger_at` | Identifies start milestone |
| `expires_at` | Normalized expiry calculation |
| `review_due_at` | Mandatory human/engine review checkpoint |
| `owner_ref`, `steward_ref` | Accountable roles |
| `current_state` | `ACTIVE`, `DUE`, `ON_HOLD`, `PURGE_PENDING`, ... |
| `hold_ref` | Substantiated hold, avoiding full case details in broad registries |
| `source_version`, `lineage_ref` | Locates data products and copies |
| `destinations` | Storage, indexes, caches, partners, exports |
| `decision_ref` | Latest decision and authorized actor |
| `last_verified_at` | Time actual handling was verified |
| `next_action_at` | Next processing/retry/review milestone |

The registry should not store passwords, tokens, submissions, or raw PII just to govern retention. Because reference IDs can still link to learners, the registry itself needs appropriate permissions and retention.

### 7.2. Example YAML for an Item Needing Review

```yaml
retention_review_item:
  review_ref: RETREV-2026-019
  asset_ref: support-attachment-817
  dataset_ref: learning-support-attachments
  category: support_content
  classification: CONFIDENTIAL
  purpose_id: resolve_support_ticket
  policy_ref: support-attachment-lifecycle
  policy_version: v3
  trigger_type: TICKET_CLOSED
  trigger_at: "2026-08-01T09:00:00Z"
  expires_at: "2026-10-30T09:00:00Z"
  review_due_at: "2026-10-30T09:00:00Z"
  owner_ref: learner-support-data-owner
  state: DUE_FOR_REVIEW
  candidate_actions:
    - DELETE_SOURCE
    - PURGE_PREVIEW_AND_CACHE
    - CHECK_LINKS_AND_EXPORTS
  lineage_ref: attachment-lineage-817
  preservation_hold_ref: null
  recipient_scope: internal_support
  audit_policy_ref: retention-decision-audit
```

Dates and policies in the example are **simulated for learning**, not claiming organizations must keep data 90 days or follow identical rules. Review dates come from authoritative metadata, not opinions of users able to edit files freely.

### 7.3. Standardized States

```text
ACTIVE
  -> DUE_FOR_REVIEW
  -> REVIEWING
  -> APPROVED_FOR_DISPOSAL
  -> DISPOSAL_IN_PROGRESS
  -> VERIFYING_COPIES
  -> COMPLETED

REVIEWING
  -> BLOCKED_BY_HOLD
  -> REQUIRES_POLICY_DECISION
  -> APPROVED_FOR_MINIMIZATION
  -> APPROVED_FOR_AUTHORIZED_EXTENSION
```

Real systems may need additional retry/failed/partial states. **Never mark `COMPLETED` simply because a deletion command was sent**; require verified destination states and documented limits.

## 8. End-to-End Expiration Review Workflow

### 8.1. Steps

```mermaid
flowchart TD
    A["Inventory + retention schedule"]
    B["Detect DUE by trusted clock/trigger"]
    C["Resolve owner, policy version, scope"]
    D{"Valid hold / independent duty?"}
    E["Block disposal for scoped data; set hold review"]
    F{"Purpose still valid and approved?"}
    G["Review extension/exception with evidence"]
    H["Plan minimal disposal/transform by copies"]
    I["Authorize and execute idempotently"]
    J["Verify hot source, indices, caches, exports, backups policy"]
    K{"All controllable actions complete?"}
    L["COMPLETED with evidence + residual limitations"]
    M["RETRY / PARTIAL / ESCALATE with owner and due"]
    A --> B --> C --> D
    D -->|"Yes"| E --> C
    D -->|"No"| F
    F -->|"Yes with new basis"| G --> C
    F -->|"No"| H --> I --> J --> K
    K -->|"Yes"| L
    K -->|"No"| M --> J
```

If data was exposed or permissions need urgent revocation, **containment** can run prior to detailed review. Where evidence must be preserved due to a hold, never destroy in-scope data without a valid decision.

### 8.2. P0 — Generate Substantiated Candidates

Jobs must not blindly sweep everything with `DELETE WHERE created_at < ...`. First:

- Resolve the exact `policy_ref` and active version.
- Verify whether the trigger occurred.
- Compute due dates/progress using a trusted clock.
- Check current state; skip records actively used under valid stages.
- Attach owners and processing scope.

Candidate generation can be automated; deletion or state transitions can be automated for pre-approved data types/rules, while conflicting or high-risk cases require appropriate review.

### 8.3. P1 — Verify Whether Continuation Basis Exists

Reviews ask:

1. Has the original purpose truly ended?
2. Does an independent retention obligation remain active?
3. Does a hold cover these exact assets and timeframes?
4. Can only a minimal **subset** be retained?
5. Can it transition to qualifying aggregates/anonymized forms?
6. If retained further, who is accountable and when is the next review?

"Might need it later" is not sufficient evidence to prolong retention indefinitely.

### 8.4. P2 — Plan Copy Handling

For each destination:

| Destination | Action to evaluate |
| --- | --- |
| Primary DB | Hard delete/crypto-erase/anonymize/restrict per policy |
| Read replicas | Replication lag and delete events applied |
| Cache/CDN | Invalidate/purge; permission-scoped cache keys |
| Search index | Delete/reindex; remove previews containing data |
| Object store | Object versions, thumbnails, exports, lifecycles |
| Queue/DLQ | TTLs, consumer replay, lingering payloads |
| Logs/traces | Retention, separate token/PII incidents, valid audits |
| Data lake/warehouse | Staging tables, snapshots, materialized views, derived products |
| Backup/snapshot | Expiry schedules, immutability, safe restore procedures |
| Dev/test | Synthetic replacement, cleaning authorized production clones |
| Third party | Recipients, contractual lifecycles, deletion API/request evidence |

### 8.5. P3 — Decide and Execute

Valid decisions include:

- `DELETE`: delete source/copies per policy.
- `REDACT/REMOVE_FIELDS`: strip unneeded fields from retained records.
- `AGGREGATE`: retain only purposeful statistics checked for inference.
- `RESTRICT`: temporarily lock access during review or preservation.
- `ARCHIVE_WITH_PURPOSE`: transfer to obligated, restricted storage—never "hide away."
- `EXTEND_WITH_APPROVAL`: retain under a substantiated basis, scope, and new review date.
- `BLOCKED_BY_HOLD`: temporarily preserve scoped items.
- `ESCALATE`: ambiguous rules requiring authority resolution.

There is no automatic "MARK_REVIEWED" option sufficient to close an item without action and verification.

### 8.6. P4 — Verify and Close Review

After the job runs:

- Verify originals and identified copies.
- Confirm no public links/old previews remain when takedown is the goal.
- Ensure no replay or restore resurrects processed data.
- Audit outcomes and unresolved exceptions.
- If copies sit outside direct control, document limits and recipient follow-up actions.
- Set follow-up checks if needed and close only when policy closure criteria are met.

**Never assume `HTTP 200` from a delete API, `rows affected > 0`, or "job succeeded" proves all copies were handled.**

## 9. Permissions, RACI, and Preventing Arbitrary Extensions

### 9.1. Roles

| Role | Decision/responsibility |
| --- | --- |
| Data owner | Confirms purposes, data state, and business handling |
| Data steward/governance | Inventory, labels, schedules, rule versions, lineage |
| Privacy/legal as applicable | Assesses retention/deletion duties, preservation holds, exceptions |
| Security | Access protection, audits, integrity, incidents, evidence |
| Engineering/platform | Builds jobs, target accuracy, idempotency, retries, ACLs |
| SRE/operations | Tracks SLAs, queues, pipeline failures, backup/restore, verification |
| Vendor/partner owner | Tracks recipient retention, contracts, and evidence |
| Reviewer/auditor | Verifies decisions and control effectiveness per authority |

Small teams may combine roles, yet still must govern **who can extend retention, who can place holds, who can run purges**, and who verifies results.

### 9.2. Least Privilege by Action

Not everyone who can view a record should be allowed to:

- Edit `expires_at`.
- Set `legal_hold=true`.
- Delete or restore a file containing personal data.
- Confirm "retention completed."
- Approve retaining additional raw data.
- Export overdue record lists.

A job account permitted to execute scoped purges may **not** be permitted to alter retention policies. A reviewer with approval authority may **not** need permission to read raw learner submissions.

### 9.3. Controlled Extensions

```yaml
retention_extension_decision:
  decision_ref: RETEXT-2026-004
  asset_scope:
    - support-ticket-042
  prior_policy_ref: support-attachment-lifecycle-v3
  reason_category: approved_incident_investigation
  approved_purpose_ref: security_incident_response
  approving_authority_ref: designated_case_owner
  scope_reduction:
    keep: [audit_event_references, necessary_attachment]
    remove: [unneeded_previews, extra_exports]
  extension_valid_until: "2026-12-31T00:00:00Z"
  review_due_at: "2026-12-15T00:00:00Z"
  access_policy_ref: restricted_incident_evidence
  audit_ref: protected-retention-extension-audit
```

Dates are illustrative. Verify approval authority per situation; YAML values alone confer no legal basis. **Extending only the necessary subset** is always better than keeping all copies.

## 10. Designing Retention Policies and Rule Engines

### 10.1. Policies Need Clear Scope and Outcomes

```yaml
retention_policy:
  policy_id: support-attachment-lifecycle
  version: v3
  owner: learner-support-data-owner
  purpose_id: support_case_resolution
  dataset_categories:
    - support_attachment
    - support_case_metadata
  rule:
    eligible_status: CLOSED
    trigger_field: closed_at
    duration_ref: approved_support_attachment_duration
    timezone_policy: UTC_INSTANT_WITH_CALENDAR_RULE
  default_for_unknown_trigger: REVIEW_REQUIRED
  allowed_actions_at_expiry:
    - DELETE_ATTACHMENT
    - PURGE_PREVIEW
    - INVALIDATE_LINK
    - VERIFY_DERIVED_COPIES
  preservation_hold:
    require_authorized_record: true
    scope_must_be_explicit: true
    next_review_required: true
  destinations:
    - primary_object_store
    - preview_index
    - app_cache
    - approved_export_location
  audit:
    record_policy_version: true
    record_effective_action: true
    do_not_store_raw_attachment: true
  trigger_review_when:
    - policy_changed
    - purpose_changed
    - source_schema_changed
    - destination_changed
    - hold_created_or_released
```

This is an **illustrative schema**, not a default configuration for Spring Boot, object storage, or legal rules. `duration_ref` points to an approved schedule in a trusted location; never invent day counts as rules.

### 10.2. Conceptual Decision Model

```text
function evaluateRetention(asset, now, policyRegistry):
    policy = policyRegistry.resolveEffectiveRule(asset)
    if policy absent or asset.owner missing:
        return REVIEW_REQUIRED("NO_TRUSTED_POLICY")

    if asset.currentPurpose not compatible with policy:
        return REVIEW_REQUIRED("PURPOSE_MISMATCH")

    trigger = resolveVerifiedBusinessTrigger(asset, policy)
    if trigger missing or conflicting:
        return REVIEW_REQUIRED("UNVERIFIED_TRIGGER")

    expiry = computeExpiryWithCalendarRules(trigger, policy)
    if now < expiry:
        return NOT_DUE(expiry)

    hold = lookupAuthorizedPreservationHold(asset)
    if hold applies to this asset and action:
        return BLOCKED_BY_HOLD(hold.reviewDueAt)

    if unresolvedIndependentRetentionObligation(asset):
        return REQUIRE_AUTHORIZED_DECISION

    plan = minimizeAndDisposeAcrossApprovedDestinations(asset, policy)
    if plan cannot identify required copies:
        return REVIEW_REQUIRED("INCOMPLETE_DESTINATION_INVENTORY")

    return APPROVED_DISPOSAL_PLAN(plan, policy.version)
```

This is pseudocode. It is insufficient for production without authorization, concurrency control, identity, audits, retries, vendor APIs, and verification.

### 10.3. Changing Policies Must Not Implicitly Grant Read Access

A review job needs only metadata and references to detect due statuses. Only when inspecting sensitive file content is genuinely needed should an approved, scoped access path be used. **Retention engines do not inherently need `SELECT` access to all source data or all secrets.**

## 11. SQL: Finding Due Records Without Blind Deletion

### 11.1. Illustrative Metadata Schema

A system can store retention metadata separately from source content:

```sql
-- Illustrative PostgreSQL for governance metadata.
CREATE TABLE retention_items (
    asset_ref           VARCHAR(120) PRIMARY KEY,
    dataset_ref         VARCHAR(120) NOT NULL,
    owner_ref           VARCHAR(120) NOT NULL,
    policy_ref          VARCHAR(120) NOT NULL,
    policy_version      VARCHAR(40)  NOT NULL,
    trigger_type        VARCHAR(50)  NOT NULL,
    trigger_at          TIMESTAMPTZ  NOT NULL,
    expires_at          TIMESTAMPTZ  NOT NULL,
    review_due_at       TIMESTAMPTZ  NOT NULL,
    state               VARCHAR(40)  NOT NULL,
    version             BIGINT NOT NULL DEFAULT 0,
    last_reviewed_at    TIMESTAMPTZ,
    next_action_at      TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE retention_holds (
    hold_ref           VARCHAR(120) PRIMARY KEY,
    asset_ref          VARCHAR(120) NOT NULL,
    hold_state         VARCHAR(40) NOT NULL,
    effective_from     TIMESTAMPTZ NOT NULL,
    effective_until    TIMESTAMPTZ,
    review_due_at      TIMESTAMPTZ NOT NULL,
    authorized_by_ref  VARCHAR(120) NOT NULL
);
```

This is a **simplified learning schema**: it omits policy registry tables, field/dataset-scoped holds, evidence tables, multi-tenant structures, approvals, and legal constraints. Production requires consistent `asset_ref`, `tenant_id` if multi-tenant, keys, permissions, indexes, migrations, and historical handling.

### 11.2. Payload-Free Candidate Query

```sql
SELECT i.asset_ref,
       i.dataset_ref,
       i.owner_ref,
       i.policy_ref,
       i.policy_version,
       i.expires_at,
       i.review_due_at,
       i.version
FROM retention_items AS i
WHERE i.review_due_at <= :review_now_utc
  AND i.state IN ('ACTIVE', 'DUE_FOR_REVIEW')
  AND (i.next_action_at IS NULL OR i.next_action_at <= :review_now_utc)
ORDER BY i.review_due_at, i.asset_ref
LIMIT :approved_batch_size;
```

This query finds **candidates only**; it does not confirm deletion is allowed. `review_now_utc` must come from a trusted job clock, bounding `approved_batch_size` and scoping queries by the authorized workload's tenant/owner. Large environments need proper indexing, pagination/queuing, and DBMS-appropriate concurrency.

### 11.3. Checking Holds with Exact Scope

```sql
SELECT i.asset_ref,
       i.expires_at,
       CASE
           WHEN EXISTS (
               SELECT 1
               FROM retention_holds AS h
               WHERE h.asset_ref = i.asset_ref
                 AND h.hold_state = 'ACTIVE'
                 AND h.effective_from <= :review_now_utc
                 AND (
                     h.effective_until IS NULL
                     OR h.effective_until > :review_now_utc
                 )
           ) THEN 'BLOCKED_BY_HOLD'
           ELSE 'REQUIRES_FULL_POLICY_EVALUATION'
       END AS preliminary_decision
FROM retention_items AS i
WHERE i.expires_at <= :review_now_utc
  AND i.state NOT IN ('COMPLETED', 'DISPOSAL_IN_PROGRESS');
```

**Important:** this example checks holds by exact `asset_ref`. Holds scoped by date range, dossier group, or field cannot rely on this equality check alone. Not finding a hold in this table does not prove no other retention duty exists; final decisions must pass through the policy/evidence gateway.

### 11.4. Using Transactions and Versions to Prevent Stale Decisions

A worker might pick a candidate at 09:00 while an authorized role places a hold at 09:01. Acting on the stale snapshot at 09:02 would violate preservation requirements.

You must:

- Re-verify holds and rules **immediately before irreversible destruction**.
- Maintain reliable synchronization/serialization between hold placement and disposition commits.
- Use optimistic versioning, row locking, or appropriate queue/state-transition mechanisms.
- Never assume one metadata-table transaction covers object stores and vendor APIs.
- Record case/version info to re-evaluate upon conflicts.

```sql
-- Example optimistic metadata update, NOT a source deletion command.
UPDATE retention_items
SET state = 'DISPOSAL_IN_PROGRESS',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE asset_ref = :approved_asset_ref
  AND version = :expected_version
  AND state = 'APPROVED_FOR_DISPOSAL';
```

Verify rows updated **equals exactly one**. If zero, never assume success: refresh the decision. **Protecting against hold race conditions** requires workflow synchronization or locking/policy evaluation at the same consistency boundary; the `UPDATE` alone is insufficient if holds change independently.

### 11.5. Never Pick Deletion Targets by One Blanket Timestamp

Anti-pattern:

```sql
-- Do NOT run as a blanket retention framework for all data.
DELETE FROM learner_records
WHERE created_at < :arbitrary_cutoff;
```

Because:

- `created_at` may not be the trigger.
- Fields/records differ in purpose and retention.
- Holds or retention obligations may block deletion.
- Deleting the source leaves caches, search, and exports untouched.
- There is no evidence of which records were affected and which policy applied.

Never substitute direct queries for policies and reviews; in approved automated workflows, deletion commands execute **only after** all conditions are satisfied and verification mechanisms are in place.

### 11.6. Dry-Run Before Broad Execution

A dry-run might return:

```json
{
  "policyRef": "support-attachment-lifecycle",
  "candidateCount": 420,
  "blockedByHoldCount": 6,
  "needsReviewCount": 12,
  "eligibleForApprovedDisposalCount": 402,
  "dryRun": true,
  "sourceSnapshotRef": "retention-snapshot-817"
}
```

Numbers are illustrative, not real scan outputs. **402 candidates does not mean 402 objects were deleted.** Clearly distinguish planned, dispatched, verified across destinations, and remaining backlog.

## 12. Spring Boot: Building a Scalable Retention Review Workflow

### 12.1. Design Principles

A retention service should separate:

1. **Policy resolver:** trusted source for rules/versions.
2. **Due candidate finder:** minimal-data metadata queries.
3. **Hold/purpose evaluator:** verifies conditions and authority.
4. **Decision recorder:** persists versioned decisions, actors, and evidence.
5. **Disposition executor:** executes deletion/transformation steps via dedicated connectors.
6. **Verification service:** confirms state at source and copies.
7. **Audit/monitor:** emits minimal statuses and overdue alerts.

Never cram querying all users, setting holds, wiping storage, and reporting complete into one `@Scheduled` method.

### 12.2. Minimal Java Domain Model

```java
package com.example.learning.retention;

import java.time.Instant;

public record RetentionCandidate(
        String assetRef,
        String policyRef,
        String policyVersion,
        Instant triggerAt,
        Instant expiresAt,
        long version
) {}

public enum ReviewDecision {
    NOT_DUE,
    BLOCKED_BY_HOLD,
    NEEDS_POLICY_REVIEW,
    APPROVED_FOR_DISPOSAL
}
```

In real Java projects, two public top-level types belong in separate source files or adjusted visibility. This snippet presents domain types, **not a single compilable Java file as shown**.

### 12.3. Evaluator That Keeps Payloads Out of Memory

```java
package com.example.learning.retention;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RetentionDecisionService {
    private final Clock clock;
    private final RetentionPolicyGateway policies;
    private final PreservationHoldGateway holds;

    public RetentionDecisionService(
            Clock clock,
            RetentionPolicyGateway policies,
            PreservationHoldGateway holds) {
        this.clock = Objects.requireNonNull(clock);
        this.policies = Objects.requireNonNull(policies);
        this.holds = Objects.requireNonNull(holds);
    }

    public ReviewDecision evaluate(RetentionCandidate candidate) {
        Instant now = Instant.now(clock);

        if (!policies.isEffectivePolicyFor(candidate)) {
            return ReviewDecision.NEEDS_POLICY_REVIEW;
        }
        if (now.isBefore(candidate.expiresAt())) {
            return ReviewDecision.NOT_DUE;
        }
        if (holds.hasApplicableAuthorizedHold(candidate.assetRef(), now)) {
            return ReviewDecision.BLOCKED_BY_HOLD;
        }
        if (!policies.allIndependentObligationsResolved(candidate, now)) {
            return ReviewDecision.NEEDS_POLICY_REVIEW;
        }
        return ReviewDecision.APPROVED_FOR_DISPOSAL;
    }
}
```

`RetentionPolicyGateway` and `PreservationHoldGateway` are **application interfaces to implement**, not built-in Spring classes. The code intentionally does not delete data; it only performs initial metadata evaluation. Before purging, atomicity/concurrency and active policies must be re-verified so stale decisions never slip past a newly placed hold.

### 12.4. Scheduler Picks Candidates, Not Legal Rules

```java
package com.example.learning.retention;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.List;

@Component
public final class RetentionReviewScheduler {
    private final RetentionReviewRepository repository;
    private final RetentionReviewOrchestrator orchestrator;

    public RetentionReviewScheduler(
            RetentionReviewRepository repository,
            RetentionReviewOrchestrator orchestrator) {
        this.repository = repository;
        this.orchestrator = orchestrator;
    }

    @Scheduled(cron = "0 0 3 * * *", zone = "UTC")
    public void enqueueDueItems() {
        List<String> assetRefs = repository.findDueAssetRefs(500);
        for (String assetRef : assetRefs) {
            orchestrator.enqueueIdempotently(assetRef);
        }
    }
}
```

The 03:00 UTC cron and batch size 500 are **illustrative technical assumptions**, not an SLA or mandatory schedule. Production Spring Boot requires enabling scheduling, repositories, distributed coordination, health checks, and job access control. With multiple instances, `enqueueIdempotently` must prevent duplicate work via queues/unique constraints/locks.

### 12.5. Separating Human Reviews from Automated Expiry

Not every record requires manual human approval. Temporary tokens or short-lived caches can auto-expire under approved policies. Data with conflicting obligations or higher risk needs review workflows.

| Type | Appropriate model |
| --- | --- |
| Temporary cache with simple TTL, no independent duty | Auto-expire + monitoring |
| Expired OTP/session | Auto-invalidate; separate audit log |
| Support attachment expired per clear rule | Deletion job with policy/hold gate and verification |
| Certificate record with altered obligation | Owner/legal review within scope |
| Modified hold | Authorized action, audit, and next-due review |
| File shared with partner | Combine internal handling with recipient lifecycle |

Never let `@Scheduled` delete obligated records just because they are "old enough"; never delay high-risk temporary-data TTLs indefinitely because everything awaits a committee.

## 13. Idempotency, Retries, and Multi-System Deletion Coordination

### 13.1. Why Idempotency Matters

A job requests object deletion and the network times out before receiving a response. The next run cannot tell if the object was already deleted. When operations are idempotent, retries safely handle "already absent" as a state to verify.

However, **sending revocation notices**, **deleting versions**, or **updating audits** may carry different semantics. Design idempotency keys using `decision_ref + asset_ref + destination + action + version` to avoid duplicate events or corrupted reporting.

### 13.2. Saga/Outbox Workflow Pattern

```mermaid
sequenceDiagram
    participant R as Retention review
    participant DB as Policy & decision DB
    participant Q as Durable work queue
    participant O as Object storage
    participant S as Search/cache
    participant V as Verifier
    R->>DB: Commit approved scoped disposal + outbox
    DB-->>Q: Publish action from outbox
    Q->>O: Delete approved object/version idempotently
    O-->>Q: Result / already absent / retryable failure
    Q->>S: Purge preview/index/cache
    S-->>Q: Result / pending
    Q->>V: Request verification
    V->>O: Check effective object state
    V->>S: Check copies/index state
    V-->>DB: Evidence + PARTIAL or COMPLETED
```

One SQL transaction cannot provide atomic commits across S3/Blob, search, vendors, and CDNs. Use **small stateful steps, safe retries, audits, and reconciliation**, rather than hiding errors behind one success flag.

### 13.3. Tombstones/Negative Caches Against Resurrection

If a source record is deleted yet a late event arrives or an old snapshot is restored, downstream systems may recreate the data. Depending on design, maintain a **deletion tombstone/reference** or reconciliation mechanism—without re-storing raw data—to:

- Prevent stale ingestion from recreating records.
- Confirm consumers applied deletions.
- Compare snapshots/restores against post-snapshot deletion events.

Tombstones themselves can hold linkable identifiers and need their own retention/purpose/access controls. Never use tombstones as an excuse to retain every user ID forever.

### 13.4. Avoiding Infinite Retries

Define:

- Retry/backoff limits per error type.
- Error categories: transient, permanent, permission, policy conflict.
- Escalation targets/owners after repeated failures.
- Overdue deadlines/alerts.
- Metadata-protected dead-letter/review queues.
- Recovery workflows that do not require reloading raw data into broad zones.

A record stuck in `DISPOSAL_IN_PROGRESS` for months is **uncompleted overdue**, not deleted.

## 14. Deletion, Soft-Delete, De-Identification, and Crypto-Erase

### 14.1. Distinguishing Technical Outcomes

| Technique | Effect | Limitations |
| --- | --- | --- |
| **Hide from UI** | No longer visible on screen | Data remains in API/DB/cache unless blocked |
| **Revoke access/link** | Blocks one view/download path | Does not delete files or already-downloaded copies |
| **Soft-delete** | Sets a status flag applications filter out | Content persists; soft-deleted data needs retention |
| **Hard-delete** | Deletes records/objects in defined storage scope | Replicas/backups/versions and third parties may persist |
| **Field redaction** | Strips sensitive portions from an artifact | Must check layers, metadata, hidden contents |
| **Anonymization/de-identification** | Transforms to reduce/remove identifiability | Must assess re-identification and linked datasets |
| **Pseudonymization** | Replaces identity with reference/token | Often still linkable; not automatically anonymous |
| **Aggregation** | Retains group metrics instead of individual data | Small groups/differencing queries can leak |
| **Crypto-erase** | Renders data undecryptable via key management under suitable conditions | Needs independent verification of keys, plaintext copies, and mechanics |
| **Archive** | Moves to isolated storage | Not deletion; requires explicit purpose, access, and limits |

**Never mark "deleted" simply for archiving, setting a hidden flag, or removing from a display table.** Define explicitly which physical states satisfy retention disposition.

### 14.2. Crypto-Erase Is Not a Magic Delete Key

If data is encrypted with a key shared across many records, destroying the key can destroy records still required to be kept. If plaintext copies exist in caches, exports, or recipients, destroying a key leaves those untouched. Design key scoping upfront and prove technical conditions and applicable obligations before using crypto-erase as a disposition method.

### 14.3. De-Identification Cannot Be Claimed by Hashing Alone

Unsalted/unpeppered email hashes or stable pseudonymous IDs can still be brute-forced or linked. If transformed data remains identifiable, it still requires governance, access limits, and appropriate retention. Never treat "no name column" as sufficient proof of anonymization.

### 14.4. Poorly Designed Short Retention Can Increase Integrity Risks

Deleting `grading_rule_version` while grades remain used to issue certificates destroys accountability for correctness. Retention alignment is not **deleting everything as fast as possible**, but keeping **exact parts needed for purposes/obligations**, with proper evidence and protections.

## 15. Backups, Immutable Storage, and Restores

### 15.1. Never Claim "Deleted Everywhere" While Backups Remain

Backups typically have these properties:

- Monolithic snapshots resist or prohibit single-record deletion.
- Copies span multiple regions/storage tiers.
- WORM/immutable retention is configured under separate rules.
- Full/incremental schedules do not align with app retention.
- Restores can bring deleted data back.

Explicitly define the **backup lifecycle management strategy**, single-record deletion limits, backup expiry windows, read controls, and restore safeguards. Never promise instant single-record deletion from immutable snapshots if the platform does not support it.

### 15.2. Practical Plan

1. Classify backups by source type, region, encryption, owner, and expiry.
2. Assign appropriate retention per backup tier with change control.
3. Restrict restore rights and raw backup access.
4. Record deletions/label/access changes needing post-snapshot reconciliation.
5. On restore, stage into a **quarantine zone** or verification pipeline before re-exposing.
6. Reapply tombstones/deletion events and policies newer than the snapshot.
7. Verify expired data and revoked permissions do not re-publish.
8. Confirm expired backups are disposed per infrastructure capabilities and obligations.

### 15.3. Old Snapshots Are Not Current Source of Truth

Suppose learner data was validly deleted in October, and a September snapshot is restored in November. A "reappearing record" is not a successful recovery. Reconcile:

- Deletion requests and retention disposals after the snapshot.
- Revoked permissions, labels, approvals, and signed links.
- Newer correction events and state changes.
- Schema migrations and active policies.

Open live service only after checks pass—never push snapshots straight to production just because the backup is labeled "clean."

### 15.4. Verifying Backups Without Exposing Data

You do not need to restore every backup into broad dev environments just to "check if a record is still there." Use manifests and metadata checks first; when technical restore verification is needed, use protected zones, minimal permissions/fields, and synthetic data where feasible.

## 16. Third-Party Copies and Sharing Agreements

### 16.1. Control Does Not Stop at Your Own Systems

A CSV sent to an external auditor may exist in:

- Company-managed sharing portals.
- Recipient devices after download.
- Collaboration SaaS.
- Email attachments.
- Recipient backups and archives.
- Partner audit workflows or dossiers.

You cannot verify external deletion merely because an internal signed URL was revoked.

### 16.2. Establish Sharing Rules Upfront

For every shared dataset, track:

| Field | Question |
| --- | --- |
| `recipient_ref` | Who receives it; are identity/permissions verified? |
| `purpose_ref` | Used for what; is secondary use permitted? |
| `shared_fields` | Only fields needed by the recipient? |
| `classification` | Has the shared copy's label been reviewed? |
| `link_expires_at` | When does the link expire; is revocation supported? |
| `artifact_retention` | How long are sender and recipient copies expected to stay? |
| `recipient_obligations` | What do contracts/policies require when purpose ends? |
| `deletion_request_process` | How are requests sent and verified when needed? |
| `evidence_ref` | Reasonable evidence and verification limits |

### 16.3. Do Not Confuse Procedural Evidence with Absolute Technical Proof

A partner email confirming deletion is **procedural evidence**; it is not absolute technical proof that every backup or onward share disappeared. Document the exact request, response, scope, and obligation terms.

### 16.4. When Recipients Have Independent Retention Obligations

A partner may carry independent obligations differing from the sender's. Reviews must inspect contracts, data scope, copy reduction options, and authorized roles; never issue deletion commands that violate obligations or assume both parties share one TTL.

## 17. Expiration Reviews on Logs, Telemetry, and Security Audits

### 17.1. Distinguish Raw Telemetry from Necessary Audits

| Signal | Purpose | What expiration review should check |
| --- | --- | --- |
| HTTP request log | Debugging and operations | Contains URLs, queries, bodies, or tokens unnecessarily; needs raw long-term? |
| Metrics | SLOs, availability | Can high-resolution series roll up over time? |
| Traces | Performance investigation | Do TTLs and span attributes contain PII/secrets? |
| Product analytics | Feature behavior | Is purpose still active? Needed per individual? |
| Session replay | Interaction diagnostics | Truly necessary; which pages, retention, and masking? |
| Security audit | Detection, accountability | Separate preservation/hold duties, integrity, and narrow access? |
| Crash dumps | Incident analysis | Do local vars/heaps hold sensitive data? |

Never execute `DROP ALL LOGS` on critical security events requiring evidence preservation; never use security audit needs as an excuse to retain raw HTTP bodies for every request forever.

### 17.2. Retention Limits for Raw vs. Aggregated Telemetry

Long-term dashboards often need daily histograms/aggregates rather than per-request raw traces. After a cutoff:

- Stop retaining high-resolution series past purpose.
- Keep permitted aggregates at an appropriate granularity.
- Check small groups and linkability.
- Purge raw logs/traces across backends and copies.

Aggregation does not automatically make data completely anonymous; assess outputs and permissions.

### 17.3. Retention Jobs Must Not Log Data Being Deleted

Anti-pattern:

```java
// Do NOT do this: copies raw payloads into longer-lived storage.
log.info("Deleting learner profile: {}", learnerEntity);
```

Safer example:

```java
log.info(
    "event=retention_disposition assetRef={} policyRef={} outcome={}",
    approvedOpaqueAssetRef,
    effectivePolicyRef,
    "VERIFICATION_PENDING"
);
```

Even opaque references can link to individuals via mappings; logs need access controls, retention caps, and integrity protection. Never write passwords, reset tokens, signed URLs, or raw profiles into deletion tickets or confirmations.

## 18. Public Exposure, Exports, and View-Permission Lifecycles

### 18.1. Publication Reviews Must Tie to Expiry

Public content like a course catalog may have:

- `publication_valid_until`: end of display window.
- `artifact_retention_until`: origin file handling date.
- `cdn_cache_ttl`: cache schedule.
- `search_index_policy`: page update/de-index workflow.
- `source_retention`: independent of the published version.

Upon unpublishing, handle **origin, CDN, search, previews, links**, and old versions—not just flipping `published=false` in the CMS.

### 18.2. Expired Signed URLs Do Not Delete Objects

A certificate PDF has a short-lived download link. When the link expires:

- The link stops working per provider semantics.
- The file may remain in the bucket.
- Downloaded copies sit outside the link issuer's control.
- Another URL or misconfigured origin ACL might still expose the file.

Reviews must distinguish whether the task is **revoking access**, **deleting the export**, **processing the source certificate**, or all three. They are separate operations.

### 18.3. Previews and Indexes Persist Outside Source Files

A PDF deleted at the origin can still leak content via thumbnails, text extracts, or search snippets. Test each channel by asset/version and manage system refresh latencies. `robots.txt`/`noindex` are neither authorization controls nor instant deletion tools.

### 18.4. Reviewing Public Assets Whose Owner Changed

When an owner switches teams or leaves, a public artifact may lose anyone checking renewals/updates. The retention registry needs **owner reassignment and overdue escalation**, never defaulting unmanaged content to `PUBLIC_FOREVER`.

## 19. Test Data, Clones, Notebooks, and Non-Production Environments

### 19.1. Test Data Commonly Has Forgotten Lifecycles

A production copy used to reproduce a bug can linger in:

- Dev databases, local laptops, and notebook workspaces.
- Staging buckets and CI artifacts.
- Test environment snapshots.
- Test pipeline logs or bug reports.
- Container images/volumes and dump files.

A `test` label does not make personal data less sensitive. To test retention features, use **synthetic fixtures** with simulated expiry dates and holds.

### 19.2. Process for Creating Time-Bounded Test Data

1. Verify whether real data is truly required; prefer synthetic.
2. If production is unavoidable, approve purpose, fields, and environment.
3. Minimize data appropriately before copying.
4. Attach owner, `created_at`, `expires_at`, and source metadata.
5. Restrict access, egress, logs, and further copies.
6. Auto-remind and clean up upon expiry via workflow.
7. Verify volumes, snapshots, CI artifacts, and downloads are cleared afterward.

### 19.3. One Test Case Does Not Need the Whole Database

Testing holds/reviews requires only scenarios such as:

- A record with an unexpired trigger.
- A due record with no hold.
- A due record under an active hold.
- A newly released hold needing re-evaluation.
- A record with unresolved policy/owner.
- An object deleted successfully while cache purge fails.
- An old event attempting to replay a deleted record.

Construct these with synthetic IDs and non-real payloads.

## 20. AI, RAG, and Document-Derived Data

### 20.1. New Copy Locations Easily Overlooked

A learning platform feeds support tickets and lecture materials into search/RAG to assist users. Locations needing retention review include:

- Source documents and extracted text.
- Chunks generated from documents.
- Embeddings or vector indexes.
- Prompt/response logs and traces.
- Search caches, retrieval results, eval datasets.
- Copies held at approved service providers.

Embeddings are not automatically anonymous. Depending on design, they can link back to source documents, preserve informational traces, or support inference. When sources end purpose or are validly deleted, assess all related derivatives.

### 20.2. Review Does Not Default to "Delete the Entire Model"

For models already trained on data, handling source records and model influence depends on architecture, training methods, dataset retention, and applicable requirements. Never assume deleting a document clears all influence from a model, nor assume every source deletion forces deleting the entire model. Apply **data lineage, classification, risk assessment, and authorized decisions**.

### 20.3. Eliminate Unneeded Copies from the Start

If an assistant only needs general FAQs, do not ingest raw tickets containing emails/student grades into RAG. **Minimization at collection and processing** lowers future expiration review burdens. When case-specific data is truly needed, enforce strict index/tenant/actor scoping and clear TTLs.

## 21. Monitoring, Overdue Tracking, and Review Evidence

### 21.1. What Should a Retention Dashboard Show?

| Metric | Meaning | What to avoid |
| --- | --- | --- |
| `items_due_count` | Items due for review per rule/scope | Do not count as "deleted" |
| `items_overdue_count` | Items past action deadline | Deadline must account for conditions/holds |
| `oldest_overdue_age` | Age of oldest lingering backlog | Do not measure from creation instead of due date |
| `items_blocked_by_hold` | Items under substantiated holds | Do not lump together with job errors |
| `holds_past_review_due` | Holds needing re-evaluation | Never auto-delete holds just because due |
| `unknown_policy_items` | Data unmapped to a retention policy | Must review; never invent a TTL |
| `disposal_in_progress_age` | How long deletion jobs stay active | Prevent indefinite `IN_PROGRESS` |
| `partial_disposal_count` | Partially processed items with remaining copies | Never report completed |
| `verified_disposal_count` | Items with evidence meeting target scope | Must define verification criteria |
| `stale_export_count` | Export artifacts lingering past purpose/expiry | Link expired does not prove file deleted |
| `replica_index_lag` | Deletion propagation delay to targets | May not be directly measurable everywhere |
| `backup_restore_reconciliation_failures` | Restores reviving bad data/permissions | Must test in authorized zones |
| `vendor_ack_pending_count` | Recipients awaiting procedural response | Evidence carries verification limits |
| `policy_change_unreviewed_count` | Assets not yet reconciled to new rules | Never silently migrate all expiries |

Metrics can slice by **category, dataset, owner, severity, and environment**; never put learner emails/profiles on broad governance dashboards. Even an `asset_ref` linkable to a person requires access control.

### 21.2. Expiration Review SLOs

An SLO might state:

> "Candidates are evaluated and moved to an appropriate decision state within the owner-approved review window; deletions verify all controllable destinations, holds carry review checkpoints, and overdue items have assigned owners and alerts."

No universal hour/day figure fits every dataset as a mandatory rule. **Operational SLOs** must align with obligations, system capacity, and risk—never used to relax mandatory deadlines.

### 21.3. Separating Backlogs by Cause

```text
overdue:
  23 = WAITING_FOR_OWNER_REVIEW
  12 = DISPOSAL_JOB_RETRYING
   7 = SEARCH_INDEX_PURGE_PENDING
   4 = VENDOR_CONFIRMATION_PENDING
   2 = POLICY_CONFLICT_REQUIRES_DECISION

on_hold:
   6 = AUTHORIZED_HOLD_NOT_YET_REVIEW_DUE
   1 = HOLD_REVIEW_OVERDUE
```

Simulated counts. **Never lump everything into "29 errors"** or use holds to disguise actionable backlogs. Even held items may need scope, access, and review-date checks.

### 21.4. When to Alert Immediately

- Credentials or secrets discovered in expired public logs/exports.
- Objects exposed publicly outside purpose or links failing revocation.
- Backup restores resurrecting validly deleted data.
- Purge jobs hitting the wrong dataset or exceeding scope.
- Unauthorized edits to policy metadata.
- Critical holds disappearing or bypassed by deletion jobs.
- Authorized vendors losing control of copies outside agreements.

These trigger **incident/security/privacy response**, not routine backlog queues.

## 22. Review Evidence: Proving Actions Without Re-Recording Payloads

### 22.1. What Level of Evidence Is Needed?

A review typically requires:

- Review ID, policy/version, asset reference, and category.
- Trigger, expiry, and review timestamps.
- Decision, rationale, and approver/authority reference.
- Related holds or exceptions.
- In-scope destinations.
- Action IDs, attempts, outcomes, timestamps.
- Verification state across source, caches, indexes, exports, and partners.
- Unverified items and follow-up actions.

Do not copy entire submissions, document photos, emails, or tokens into logs/evidence solely to prove retention handling.

### 22.2. Illustrative JSON Audit Event

```json
{
  "eventType": "retention_review_closed",
  "reviewRef": "RETREV-2026-019",
  "assetRef": "support-attachment-817",
  "policyRef": "support-attachment-lifecycle",
  "policyVersion": "v3",
  "decision": "DISPOSE",
  "dispositionRef": "RETDISP-019",
  "destinationsVerified": [
    "primary_object_store",
    "preview_index",
    "application_cache"
  ],
  "remainingDependencyStatus": "BACKUP_LIFECYCLE_APPLIES",
  "outcome": "CLOSED_WITH_SCOPED_EVIDENCE",
  "reviewedAt": "2026-11-30T07:00:00Z"
}
```

This exemplifies **scoped evidence**: `BACKUP_LIFECYCLE_APPLIES` must be interpreted per backup policy, not as erasing bits across every snapshot. Never mark `ALL_COPIES_ERASED` if unverifiable copies remain.

### 22.3. Evidence Integrity

Review evidence must:

- Resist unauthorized modification/deletion commensurate with risk.
- Version decisions upon changes.
- Capture trusted actor, action, timestamp, and source details.
- Distinguish evidence under preservation holds from routine operational logs.
- Enforce dedicated access, export, and retention controls.

Never set audit retention to "forever" by default. Audits themselves are datasets with purposes and review cycles.

### 22.4. Deletion Evidence Must Not Recreate Deleted Data

A deletion certificate containing full emails, case text, and attachments **re-duplicates the sensitive data** the workflow aimed to minimize. Prefer opaque references, counts, hashed manifests where context-appropriate, and system confirmations—never raw payloads.

Hashes or references may still link to individuals; evaluate and retain them under separate purposes/permissions.

## 23. Testing Expiration Reviews: Never Fake Success

### 23.1. Test Matrix

| Case | Input | Expected outcome |
| --- | --- | --- |
| Before expiry | `now < expires_at` | `NOT_DUE`, no purge |
| Exact expiry | `now = expires_at` | Enters review/evaluation per policy |
| Unverified trigger | `closed_at=NULL` | `REVIEW_REQUIRED`, do not guess date |
| Active valid hold | Asset inside hold scope | Do not delete held scope |
| Hold validly released | Policy expiry already passed | Re-evaluate disposition; no indefinite extension |
| Hold reaching review date | `hold.review_due_at <= now` | Alert/owner review; do not auto-delete hold |
| Unclear policy owner | Missing owner/policy version | Do not pick default retention and purge |
| Policy version changed | Candidate calculated under old version | Re-evaluate applicability and effective dates |
| Ticket validly reopened | Trigger/state changed | Recalculate per approved policy, write audit |
| Purge job retried | Duplicate work item | Idempotent, no duplicate completion records |
| Object deleted, index purge fails | Multi-destination | `PARTIAL/RETRY`, not `COMPLETED` |
| Replication lag | Source deleted, replica lingers | Verification pending per architecture |
| Old object versions remain | Bucket versioning | Lifecycle/review versions, not just current object |
| Signed link expired | Object still stored | Link expired ≠ deleted |
| Account access revoked | Cache holds old copy | Purge and verify no longer served |
| Old event replayed | Deletion tombstone exists | Do not recreate data against policy |
| Old snapshot restored | Post-snapshot deletions exist | Reconcile before opening access |
| Vendor ack pending | Internal deletion complete | Follow-up/partial evidence per obligation |
| Only audit needs retention | Raw support payload expired | Keep minimal audit, delete excess payload |
| Test dataset is prod copy | Testing purpose ended | Clean dev/test, CI artifacts, snapshots |
| No eligible items | Empty batch | Do not claim "all data processed" |
| Actor lacks extension rights | `extend_until` request | Deny and audit appropriately |
| Two workers claim one item | Concurrent processing | Lock/version/idempotent decision |
| Bulk job wrong tenant | Out-of-scope candidate | Skip; verify authorization |

### 23.2. Using Fixed Clocks in Tests

For boundary testing:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-30T00:00:00Z"),
    ZoneOffset.UTC
);

// Inject fixedClock into RetentionDecisionService during tests.
// Verify timestamps before, equal to, and after expires_at.
```

Illustrative fragment. In real apps, calendar-date/timezone expiration math must be tested separately, especially across month-ends, leap years, and local rules.

### 23.3. Negative Test Preventing Erroneous Deletion

```text
given:
  assetRef = "attachment-test-001"
  expiresAt = yesterday
  applicableHold = ACTIVE

when:
  retentionReviewJob evaluates assetRef

then:
  decision = BLOCKED_BY_HOLD
  no objectDelete request is issued
  nextHoldReview is recorded
  audit contains no raw attachment body
```

### 23.4. Positive Test Achieving Deletion Goals

```text
given:
  assetRef = "attachment-test-002"
  expiresAt = yesterday
  applicableHold = NONE
  policy = valid
  approvedCopies = [source, preview, cache]

when:
  scopedDisposition is executed idempotently

then:
  source = absent according to storage semantics
  preview = removed from approved search scope
  cache = no longer serves the object
  reviewDecision = closed with evidence
  future replay cannot recreate the asset
```

On versioned object storage, "absent" must match tool semantics (deleting only the current version is insufficient if prior versions remain readable). Use **synthetic canaries** in tests; never upload real records to test deletion.

### 23.5. Integration Tests Instead of Unit Tests Alone

Unit-testing the evaluator does not prove:

- Buckets deleted prior versions.
- CDNs purged the exact object.
- Search indexes removed text/snippets.
- Queues/DLQs hold no re-ingestable payloads.
- Service accounts have enough—but **not excessive**—permissions.
- Backup restores do not bring back deleted records.
- Vendors enforced appropriate retention/deletion terms.

Claim controls exist only on tested paths; document remaining risks and dependencies.

## 24. Case Study: Expired Support Ticket and Derived Data

### 24.1. Context

The learning platform holds ticket `T-817` submitted by a learner reporting a submission error. The ticket includes:

- `ticket_ref`, `learner_ref`, `created_at`, `closed_at`, `resolution_code`.
- Conversation text potentially holding emails or personal details.
- Attached PDF screenshot displaying learner grades.
- Preview thumbnail for the support UI.
- Search index holding extracted text.
- Debug export from logs/traces by request ID.
- A copy used in test to reproduce the bug.

Support finishes resolving the ticket. Classification policy specifies the payload/attachment requires review and carries a separate retention period; minimal ticket-handling audits follow another policy.

### 24.2. Data Inventory

| Asset | Purpose | Illustrative label | What to review? |
| --- | --- | --- | --- |
| Ticket metadata | Support and accountability | INTERNAL/CONFIDENTIAL by fields | Which fields remain needed post-closure? |
| Conversation body | Error investigation/complaints | CONFIDENTIAL | Does purpose remain; can unneeded parts be redacted? |
| Attachment PDF | Analyze submission error | CONFIDENTIAL | Due to delete object and versions? |
| Preview image | Display in ticket UI | Follows source content | Purged simultaneously? |
| Search index | Locate active tickets | Follows source/ACL | Any text/snippets past purpose? |
| Trace/debug export | Debug an incident | May contain PII | Separate expiry and copies? |
| Test clone | Reproduce resolved bug | Never downgrade just for test | Replace with synthetic and clean copy? |
| Security audit | Who read/edited ticket | Per audit obligations | Keep references without raw content? |

### 24.3. Review Process

**Simulated date:** the ticket closed, and the retention engine flags the attachment as due under `support-attachment-lifecycle-v3`. The owner confirms the debugging purpose ended. No hold applies to the attachment; a ticket-handling audit event still has a separate retention basis.

Decision:

1. Retain minimal metadata/audit per its policy.
2. Delete the PDF attachment from object storage, covering versions.
3. Purge previews and the text index.
4. Delete debug exports/raw traces if their stream's expiry passed.
5. Clean up test clones and temp files.
6. Verify support API paths no longer serve original content.
7. Record per-destination results and backup handling terms.

Do not wipe `learner_ref` across all tables just because one attachment expired; do not keep the attachment claiming "audit needs proof" when minimal metadata suffices for audit needs.

### 24.4. Decision Flowchart

```mermaid
flowchart LR
    A["Ticket T-817 CLOSED"] --> B["Retention review: attachment due"]
    B --> C{"Hold applicable?"}
    C -->|"Yes"| H["Preserve scoped portion + review hold"]
    C -->|"No"| D["Approved disposal plan"]
    D --> O["Object + versions"]
    D --> P["Preview / search index"]
    D --> T["Test clone / debug export"]
    O --> V["Verification"]
    P --> V
    T --> V
    V --> E["Scoped evidence + audit"]
```

### 24.5. Failure During Execution

Object storage succeeded, yet index purge timed out. The worker:

- Does not mark the ticket `COMPLETED`.
- Sets `PARTIAL_VERIFICATION_PENDING`.
- Retries only the search destination using the idempotency key.
- Verifies the search endpoint afterward.
- If unresolvable before deadline, alerts the owner and logs the risk.

If an old queue event later attempts to recreate the preview, the system must recognize the source is no longer authorized for publication and safely drop or quarantine the metadata instead of regenerating content.

### 24.6. Closure Report

```json
{
  "reviewRef": "RETREV-2026-019",
  "assetRef": "support-attachment-817",
  "policyVersion": "support-attachment-lifecycle-v3",
  "decision": "DISPOSE",
  "verifiedOutcomes": [
    {"destination": "object_store", "outcome": "VERIFIED_IN_SCOPE"},
    {"destination": "preview_index", "outcome": "VERIFIED_IN_SCOPE"},
    {"destination": "test_clone", "outcome": "VERIFIED_IN_SCOPE"}
  ],
  "backupHandling": "MANAGED_BY_APPROVED_BACKUP_LIFECYCLE",
  "retainedAuditRef": "protected-support-audit-817",
  "status": "CLOSED_WITH_SCOPED_EVIDENCE"
}
```

Simulated JSON. Never claim external downloads are fully wiped if unverifiable; closure evidence must state precisely what the organization verified.

## 25. Case Study: Expired Certificate Download Access vs. Expired Certificate Records

### 25.1. Three Object Types

A learner receives certificate `CERT-101`. The system:

- Stores certificate issuance metadata in the business store.
- Lets the learner download a PDF via a time-limited link.
- Provides a verification page for employers within approved scope.

When the link expires:

| Object | Decision |
| --- | --- |
| Signed link | Invalidated at expiry |
| Origin PDF | Remains under artifact retention rule; never deleted just because link expired |
| Certificate metadata | Governed by separate business obligations |
| Public verification view | May expire/change content; review permissions and minimal fields |
| Download logs | Separate TTL; never log link tokens |

### 25.2. Design Flaws

1. Storing `link_expires_at` as `record_expires_at` for the certificate → risks deleting records early.
2. Making `link_expires_at` infinite because the certificate stays valid → bearer links outlive necessity.
3. Hiding the download button while the signed URL remains active → access not actually revoked.
4. Deleting the PDF while the CDN still serves a cached copy → missing real verification.
5. Logging the full signed URL → creates credential copies in observability systems.

### 25.3. Lesson

**Review expiration by object and action.** Never share one timestamp across certificates, download links, public verification views, exports, and audits. Each has a different purpose, constraint, and end point.

## 26. Handling Conflicts and Incidents

### 26.1. Scenario A — Retention Policy Lacks an Owner

A new dataset appears in the warehouse holding learner IDs and emails without a `policy_ref` or owner. Retention jobs should neither assign a random TTL and delete it nor retain it indefinitely with no accountable owner.

Handling: restrict use/sharing if needed, trace owner and purpose via inventory/lineage, open a `REQUIRES_POLICY_DECISION` case, set a review deadline, and reduce scope early where permitted.

### 26.2. Scenario B — Hold Placed Between Check and Purge

A worker read `expires_at` and saw no hold. An authorized role places a hold on the asset right before deletion runs.

Handling: check policy/hold state at the **commit boundary** of irreversible actions using locks/versions/coordination to prevent races. If deletion already happened before the hold took effect, evaluate per timeline and process rather than guessing blame from two unverified timestamps.

### 26.3. Scenario C — Job Reports Deleted While CDN Still Serves File

Deleting the origin object is insufficient if CDN caches linger. Handling: restrict origin, purge via provider, verify authorized URLs/channels, keep `PARTIAL` status until completion checks pass. If downloaded copies lie outside control, record limits and recipient outreach duties.

### 26.4. Scenario D — Backup Restore Resurrects Data

After restoring a snapshot, personal records previously deleted under retention reappear. Isolate the restored source and apply post-snapshot deletions/tombstones/label changes before opening traffic, then check downstream indexes/caches.

### 26.5. Scenario E — Timezone Bug Causes Premature Deletion

Policy specifies keeping until end-of-day in a business timezone, yet code computed expiry using UTC dates or adding fixed hours. Define calendar semantics, test DST/leap days/month-ends, use trusted clocks, and compare `Instant` accurately. When premature deletion occurs, respond and evaluate recovery per obligations rather than blindly restoring whole snapshots unchecked.

### 26.6. Scenario F — Recipient Has Not Confirmed Deletion

Internal export files are deleted, while the partner has not answered the expiry request. Never report `ALL_DESTINATIONS_VERIFIED`. Mark `RECIPIENT_FOLLOW_UP_PENDING`, record requests/responses and scope, escalate per contract, and never assert external copies vanished.

### 26.7. Scenario G — Over-Retention Found During Minimization Review

Analytics stores years of raw interaction logs despite needing only monthly view-count trends. Evaluate:

- Can raw field collection be reduced at the source?
- Can workflows switch to purposeful aggregates?
- Does personal data remain in batches/warehouses/backups?
- Do other analytics or security detection needs require separate raw data?
- Which policies, recipients, and deletion schedules must change?

Combine **reducing existing data** with **stopping new excess collection**, rather than running a one-off purge.

## 27. Common Misconceptions

| Misconception | Why wrong? | Proper practice |
| --- | --- | --- |
| "Once `expires_at` exists, no review is needed." | Triggers/versions/holds/copies can change | Policy evaluator, exception reviews, and verification |
| "Expired link means file deleted." | Links are grants; objects and downloads may remain | Govern links/objects/copies separately |
| "Deleted in DB means deleted everywhere." | Caches/indexes/backups/exports persist | Data lineage and per-destination disposition |
| "Backups are immutable so retention doesn't apply." | Backups still need lifecycles and restore controls | Backup retention policy and reconciliation |
| "If a hold exists, everything stays forever." | Holds have scope, authority, and reviews | Preserve needed parts, restrict access, re-review |
| "At expiry, every record gets `DELETE`." | Other obligations/holds/needs may apply | Decide per policy and authorized actors |
| "Keep it longer just in case." | Lacks substantiated purpose | Require minimal-scope review/approval |
| "Moving to archive means deleted." | Archives still store data | Dedicated purpose, access, expiry, and verification |
| "Soft-delete equals hard-delete." | Data remains in storage | Distinguish state transitions from purge steps |
| "Hash the email and keep forever." | Pseudonymous data remains linkable | Assess purpose, risk, and retention |
| "Audit logs need full payloads to prove deletion." | Creates new sensitive copies | Audit using references/counts and policy versions |
| "HTTP 200 means complete." | May only enqueue a job or hit one index | Per-destination verification |
| "Delete audit data alongside payloads." | Audits may carry separate obligations | Separate streams and protect integrity |
| "Extend policy by manually editing end dates." | Loses rationale/authority and versioning | Extension workflow and `review_due` |
| "Daily cron means zero overdue items." | Jobs can fail, skip, or end partial | Monitor ages/statuses and failure alerts |
| "Cleaning test clones doesn't matter." | Clones may contain production PII | Inventory and purge non-production |
| "Source delete auto-propagates to models/vectors." | Lineage and connectors differ | Assess derived data and target stores |
| "Successful backup restore means valid data." | May revive deleted records or old permissions | Post-snapshot reconciliation |
| "No access log means no copies exist." | Logs may be incomplete or outside control | State verification limits; avoid absolute claims |

## 28. Practical Exercise

A training platform manages `learner_profiles`, `assessment_results`, `certificates`, `support_tickets`, `attachments`, `operational_logs`, `security_audit`, `completion_warehouse`, `search_index`, `backup_snapshots`, and `partner_exports`. Governance wants an **Expiration Review** capability instead of running age-based wipe scripts.

### Requirements

1. Distinguish data expiry, access expiry, purpose expiry, review due, and policy expiry with examples.
2. Choose proper triggers for support attachments, reset tokens, certificate PDFs, and export reports.
3. Explain why `created_at` must not be used for all retention.
4. Define the minimal data inventory/registry to locate due items.
5. Design a retention policy YAML with owner, purpose, trigger, actions, and destinations.
6. Define when owner review is needed vs. automated expiry under existing policies.
7. Build a decision matrix for `NOT_DUE`, `BLOCKED_BY_HOLD`, `DISPOSE`, `MINIMIZE`, and `REVIEW_REQUIRED`.
8. Distinguish a valid scoped hold from keeping data "just in case."
9. Explain how to review when two retention obligations have differing durations on one object.
10. Write SQL fetching due metadata candidates without `SELECT *` on record payloads.
11. Design concurrency checks catching newly placed holds before purge.
12. Explain optimistic versioning and why it does not automatically synchronize with vendor APIs.
13. Design idempotency keys to retry object deletion without duplicating audit events.
14. Outline stateful deletion workflows across DB, object store, previews, search, and caches.
15. Compare soft-delete, hard-delete, archive, redaction, aggregation, and crypto-erase.
16. List three cases where hashing/tokenization fails to create anonymous data.
17. Design checks ensuring backup restores do not recreate deleted data.
18. Plan shortening debug log retention while keeping security audits for their required purpose.
19. Distinguish signed URL expiry from certificate PDF retention.
20. Describe monitoring overdue sender exports and tracking recipient obligations.
21. Design a review-closure audit event without raw PII.
22. Build boundary tests before, at, and after `expires_at`, including timezones and month-ends.
23. Write tests for active holds, hold releases, unknown policies, and partial jobs.
24. Handle expired staging tables in a data lake that also persist in backups and test clones.
25. Propose KPIs exposing overdue backlogs by owner/destination/severity.
26. Describe reviewing data lineage for an aggregate output and an embedding.
27. Present incident response when a deleted record reappears after restore.
28. Identify data types needing owner review before deletion due to integrity/accountability impact.
29. Build a policy version migration plan v3→v4 verifying effect on legacy records.
30. Define technical criteria for marking `COMPLETED` without falsely promising all external copies vanished.

### Guided Solution Principles

A strong solution must:

- Identify **specific assets/fields/records and purposes**, avoiding one rule for everything.
- Provide transparent triggers, rule versions, expiry dates, and review milestones.
- Verify authorized obligations/holds with explicit scope and review deadlines.
- Identify copies via lineage; **deleting the source does not automatically delete copies**.
- Rely on evidenced decisions, idempotent jobs, retries, and verification.
- Never use "deletion" to excuse losing mandatory audits or keeping overdue data.
- Never re-collect deleted data to patch reports or boost quality.
- Separate access rights, storage retention, and link expiry.
- Confirm handling across controllable targets and explicitly document external limits.

### Expiration Review Implementation Checklist

- [ ] Business purposes and owners defined for each data group.
- [ ] Inventory/sources/lineage cover originals, derivatives, and copies.
- [ ] Classifications/categories and clear policies exist for secrets, PII, audits, and exports.
- [ ] Storage retention, link expiry, publication expiry, review dates, and preservation duties are separated.
- [ ] Reliable triggers and explicit calendar/timezone rules exist.
- [ ] `policy_ref`/version and transition conditions exist for policy updates.
- [ ] `created_at` and `last_accessed_at` are never used as unsubstantiated universal triggers.
- [ ] Rules handle unknown triggers, owners, and policies via review instead of guessing.
- [ ] Decision workflow evaluates actions, purposes, authorization, and holds.
- [ ] Holds carry scope, authority, state, audit, and review dates.
- [ ] Data is never extended indefinitely "just in case."
- [ ] Minimal-subset retention is evaluated when obligations remain.
- [ ] Source data and derived data products/aggregates are distinguished by inference risk.
- [ ] DBs, replicas, object versions, caches, CDNs, search, logs, queues, and DLQs are inventoried.
- [ ] Partner exports, signed links, and obligated recipients are inventoried.
- [ ] Retention/restore plans exist for backups and immutable snapshots.
- [ ] Cleanup plans exist for staging, notebooks, dev/test clones, and CI artifacts.
- [ ] Prompts/chunks/embeddings/feature stores are evaluated as derived data.
- [ ] Candidate scans use metadata only; full PII is never loaded into review services.
- [ ] Concurrency protections prevent races between purges and holds or policy changes.
- [ ] Disposition jobs use idempotency, retries, backoff, and per-destination states.
- [ ] Soft-deletes, UI hiding, expired links, and archives are never treated as hard-deletes.
- [ ] Verification checks match actual storage/versioning semantics.
- [ ] Unverified targets record `PARTIAL` or `FOLLOW_UP_REQUIRED`, never `COMPLETED`.
- [ ] Audits capture actor/decision/policy/version/action/time without raw payloads/credentials.
- [ ] KPIs track overdue items, due hold reviews, policy conflicts, partial jobs, and pending vendors.
- [ ] Tests cover fixed clocks, month-ends, policy changes, and synthetic data.
- [ ] Replay/restore tests confirm expired/validly deleted data is not recreated.
- [ ] Review triggers fire when purposes, labels, schemas, sharing channels, or recipients change.
- [ ] Incident response workflows address public exposures, secrets, or missed deletions.

## 29. Key Takeaways

**Expiration review is a lifecycle decision and verification process, not running a cron `DELETE` based on one date.** "Due" has meaning only alongside **the exact purpose, trigger, policy, owner, obligations, scope, and copy destinations**. A record slated for deletion may exist across many copies; a record under a preservation hold may require keeping yet must still face restricted access and periodic review.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the core flow is **inventory and classify → define purposes and retention schedules → compute deadlines from trusted triggers → reconcile legal/other holds → decide minimal retention or disposition → execute idempotently across lineage/destinations → verify sources, caches, indexes, backups, and recipients within feasible bounds → log evidence, resolve overdue items, and review on change**.

Success is measured not merely by record counts deleted, but by **reducing unneeded data without violating retention obligations, preserving integrity, avoiding new copies in logs, and preventing re-exposure via restores or share links**.

**Directional references:** NIST Privacy Framework on privacy engineering, purpose limitation, and data minimization; NIST SP 800-53 on access control, auditing, data lifecycle, and information protection; OWASP Logging Cheat Sheet, Authorization Cheat Sheet, and secret-management guidance; concepts of records retention, disposal verification, and legal/preservation holds; official documentation for Spring Boot/Spring Scheduling, DBMSs, message brokers, and object storage/backup services in use. Figures, timestamps, JSON/YAML, SQL, Java, and diagrams in this lesson are **for learning only** and do not substitute for actual retention schedules, legal counsel, policies/contracts, or real technology verification.
