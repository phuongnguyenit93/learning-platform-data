# Third-party retention

## 1. Opening scenario: deleted internally, still alive at the vendor

A learning platform relies on several external services to operate:

- **Email delivery provider** receives email addresses, notification template IDs, and delivery statuses.
- **Assessment vendor** grades evaluations, receiving `learner_ref`, submissions, and scores to compute certificates.
- **Analytics SaaS** ingests learning events to measure completion.
- **Object storage/backup provider** stores documents, exports, and snapshots.
- **AI provider** receives excerpts of support content to help triage requests, depending on service configuration and contracts.

When a learner asks to delete unneeded contact details, the backend team runs:

```sql
UPDATE learning.learner_profile
SET optional_phone = NULL
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref;
```

That updates state **in one source table** — it does not prove every copy vanished. The email delivery provider may keep the recipient in contact lists and delivery logs; the analytics SaaS holds event tables tagged with a stable user token; the assessment vendor holds PDF/CSV exports; a subprocessor retains backups; a webhook retry queue preserves stale payloads; and another vendor's contract authorizes holding audit logs longer on documented grounds.

The flaw is not broken SQL. The flaw is that **the data lifecycle crosses organizational boundaries while retention processes only track internal databases**.

**Third-party retention** governs **collection, storage, purpose limitation, retention durations, deletion/anonymization, grounded preservation, and state verification** whenever organizational data flows to or resides with partners, vendors, or subprocessors. It goes beyond a contract clause stating `"vendor shall delete data"` to tie policy to real systems, data lineage, contracts, APIs, backups, subprocessors, access controls, and evidence.

This lesson sits in the **Third-party** chapter of `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: designing classification and data minimization policies from inventory and labeling through purpose/sharing boundaries, masking, collection limits, retention, deletion, and safeguarding logs, copies, and test fixtures end-to-end. Here, third-party retention serves as **the bridge connecting data minimization, sharing controls, data-processing agreements, and deletion verification**.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish data controller, processor/service provider, independent controller, joint-controller scenarios, and subprocessors by **actual** activity-specific roles rather than vendor names.
2. Design outbound data inventories covering categories, purposes, data subjects, recipients, regions, access paths, copies, backups, and subprocessors.
3. Distinguish **retention duration, triggers, legal/policy bases, active use, archives, backup purge, deletion SLAs, attestations, and verification**.
4. Craft pre-transfer minimization policies and govern onward transfers.
5. Structure contracts/DPAs and evaluate vendor capabilities instead of relying on generic promises.
6. Design versioned retention clocks, holds/exceptions, purpose expiry, contract terminations, and data subject request orchestration.
7. Control vendor SaaS APIs, event/webhook payloads, logs, subprocessor caches, backups, exports, and AI training/retention options.
8. Implement SQL, YAML, and Java/Spring Boot examples for scheduled disposition, retries/idempotency, and PII-free evidence.
9. Evaluate case studies, positive/negative tests, vendor incident workflows, monitoring, metrics, and checklists.

## 2. Third parties and processing responsibility boundaries

### 2.1. Not every "third party" holds the same legal standing

| Contextual role | Operational characteristics | Impact on retention |
| --- | --- | --- |
| **Organization determining purposes/means** | Decides why and how data is used | Must enforce policies, governance, and recipient oversight |
| **Processor/service provider** | Processes on the sender's behalf per instructions and contract | Can bind retention/deletion, subprocessors, request support, and evidence |
| **Subprocessor** | Provider engaged by a processor to handle part of processing | Requires chain governance, change notices/approvals, and downstream terms |
| **Independent controller** | Determines certain purposes/means autonomously in practice | Cannot assume sender delete APIs override independent statutory hold/delete duties |
| **Joint controllers** | Parties jointly deciding purposes/means for an activity | Must allocate responsibilities and data handling clearly |
| **Technical data recipient/vendor** | Receives data via APIs, files, messaging, or support portals | Requires actual inventory; service brand never defines legal role |

Exact terminology and duties depend on applicable law, contracts, and processing operations. **One vendor can play multiple roles across different datasets or purposes.** Never label every SaaS a "processor," and never treat a contract title as the final legal truth.

### 2.2. Learning platform examples

An email vendor may act under instructions to send account notices; a payment provider may hold statutory duties to retain transaction logs; an analytics vendor might process strictly on your behalf or leverage specific signals under distinct defined purposes. Examine **exact purposes and data flows**.

### 2.3. Shared responsibility is not equal split

The platform owner may need to request field deletion; the vendor must run corresponding controls where obligated; subprocessors must receive aligned requests. Accountability still demands **contracts, workflows, and evidence**, never `"the vendor handles it."`

### 2.4. Onward transfers

If Vendor A forwards data to Vendor B for email metrics or backup storage, deleting the primary copy at A does not establish disposal at B. Contracts must address onward transfers/subprocessing, recipient lists, locations, retention, change notices, and deletion support.

### 2.5. Data transfer pathways

```mermaid
flowchart LR
    APP["Learning platform"]
    EMAIL["Notification provider"]
    GRADE["Assessment vendor"]
    ANALYTICS["Analytics SaaS"]
    STORAGE["Cloud storage/backup"]
    SUB["Subprocessors / managed logs"]
    USERS["Learners/instructors"]
    APP --> EMAIL
    APP --> GRADE
    APP --> ANALYTICS
    APP --> STORAGE
    EMAIL --> SUB
    ANALYTICS --> SUB
    GRADE --> STORAGE
    USERS --> APP
```

Arrows depict illustrative potential flows, not assertions about all live vendors. Always cross-check real documentation and runtime behavior with proper authorization.

### 2.6. "We collected it" differs from "we control it"

A partner may legitimately receive data while offering zero per-record delete APIs. That shapes vendor selection, pre-transfer minimization, contracts, retention capabilities, SLAs, incident handling, and storage design. Never design workflows assuming every vendor supports `DELETE` by subject ID.

### 2.7. Swapping vendors and changing roles

Contract renewals, vendor migrations, or purpose shifts constitute retention events. Plan migration copies, legacy-provider disposition, new-provider purposes, dual-run windows, and termination verification upfront — never let retired SaaS accounts hoard data indefinitely post-cutover.

### 2.8. Beyond SaaS providers

Third parties include API integrators, outsourced support, partner schools, document couriers, contractors, freelancers, subprocessors, external AI tools, and external researchers receiving extracts. **Every recipient holding data** falls in scope whenever retention duties apply.

## 3. Milestones that must never be conflated

### 3.1. Core terminology

| Concept | Meaning | Example |
| --- | --- | --- |
| **Collection/transfer time** | When data arrives at the vendor | API event delivered |
| **Purpose expiry** | Specific purpose ends | Campaign completed |
| **Retention start trigger** | Event starting the retention timer | Case closed, contract ended |
| **Retention expiry** | End of policy-defined storage term | `expires_at` |
| **Processing cessation** | Stopping active business use | Recipient unsubscribed |
| **Deletion initiation** | Sending/receiving disposition request | Vendor delete request queued |
| **Vendor execution acknowledged** | Vendor confirms receipt/action | API/ticket returned accepted/completed |
| **Verification time** | Postcondition checked in scope | Object no longer retrievable via API |
| **Backup expiration** | Recovery copies hit separate lifecycle end | Snapshot window elapsed |
| **Legal/preservation hold** | Authority pausing certain deletions | Scoped dispute evidence hold |
| **Contract termination** | Commercial relationship ends | Vendor offboarding |
| **Access revocation** | Blocking further reads/shares | Credentials/links disabled |

**HTTP 202** often means `"accepted for processing"`, proving neither execution nor backup purge. **Ceasing use** also differs from physical deletion. Track each stage with distinct timestamps and statuses.

### 3.2. Triggers matter more than bare numbers

Saying `"retain 90 days"` stays ambiguous until anchored to a start trigger: event creation, transmission, vendor receipt, consent withdrawal (where applicable), case closure, contract termination, or hold release. Retries, restores, and migrations shift these timestamps differently.

### 3.3. Never invent statutory durations

This guide uses illustrative durations to teach architecture; **it never asserts any country or sector mandates a fixed day count**. Real periods derive from law, contractual duties, data owners, and exact purposes — varying by data category, region, and processing role.

### 3.4. Retries must not endlessly extend retention

Re-sending a message or resyncing a warehouse row must never reset the retention clock. Anchor clocks to immutable original-event or purpose triggers plus idempotency; if a valid trigger genuinely updates, log the rule, version, and authority explicitly.

### 3.5. Time zones and calendar arithmetic

Store timestamps with explicit time zones (typically UTC for API coordination), precision, calendar-day vs elapsed-hour rules, leap-day/DST shifts, and SLA clocks. `"Delete after contract end"` requires exact timestamps, local jurisdictions, business-day rules if applicable, and documented grace periods rather than vague server local clocks.

### 3.6. Active processing vs backup copies

Vendors can purge live datasets promptly while immutable backups expire strictly on snapshot schedules. Contracts and policies should specify active-use blocks, backup expiry schedules, restore reconciliation, and exceptions — never let vendors vaguely claim `"deleted"` while holding live recoverable backups.

### 3.7. Retention vs historical log access

Delivery logs, request IDs, billing histories, and security audits follow different purposes and lifecycles than mailing lists or raw message bodies. Strip raw payloads whenever metadata suffices; never blindly purge mandatory audit trails, nor hoard raw PII indefinitely under `"audit."`

### 3.8. Data accuracy and corrections

Retaining inaccurate data (such as corrected grades) demands correction propagation or blocking stale versions. Retention governance fails if vendors serve stale grades in reports; data quality and lifecycle remain coupled.

## 4. Data minimization before transferring to third parties

### 4.1. First question: do we even need to transfer?

If a notification vendor needs only an email to deliver an alert, omit grades, birth dates, support notes, and identity-document refs. If analytics needs cohort completion counts, compute aggregates locally rather than shipping raw learner histories upstream.

### 4.2. Purpose–data matrix

| Vendor use case | Minimum potentially required data | Exclude from payload |
| --- | --- | --- |
| Account notifications | Scoped contact, template ID, locale if needed | Grades, health/support notes, documents |
| Authorized certificate check | `CertificateRef`/approved claims | Full transcripts, account credentials |
| Completion analytics | Vetted aggregates, course group/time bucket | Raw learner names/emails |
| Assessment grading | Authorized answer/attempt refs, required rubric | Billing/support histories |
| Technical error triage | Safe `reasonCode`, `requestRef`, bounded traces | Full HTTP bodies / DB dumps |
| AI support triage | Approved minimized/redacted text | Auth tokens, extra attachments, excess PII |
| Cloud backups | Explicit asset/data scopes and retention | Needless replicas/caches |

These are illustrative examples; **required fields** must be vetted by business, privacy, and security owners against vendor capabilities and real purposes.

### 4.3. Source-side field projection

```java
// Anti-pattern: serialize full entity to vendor.
vendorClient.sendNotification(learnerProfileEntity);
```

Replace with purpose-built DTOs, explicit mappers, trusted purpose/actor/resource context, and output verification:

```java
package com.example.learning.partner;

public record NotificationDispatchV2(
        String dispatchRef,
        String approvedRecipientRef,
        String templateRef,
        String locale
) {}
```

If raw addresses are required at the dispatch edge, resolve via scoped contact lookups over authorized channels rather than dumping full profiles into both analytics and notifications for coding convenience.

### 4.4. Pseudonyms can still remain linkable

`SHA-256(email)` or opaque `learnerRef` is not automatically anonymous: dictionary attacks, cross-event linking, and external lookup tables break privacy. Keyed HMACs or tokenization reduce risks in defined threat models yet outputs still require classification, retention, and subject rights governance.

### 4.5. Aggregation and small cells

`COUNT(DISTINCT learner_ref)` per course lowers transfer exposure, yet single-person cells or overlapping queries still reveal individuals. Apply disclosure reviews, suppression, rounding, or differential privacy where warranted — never call a report `"anonymous"` on name alone.

### 4.6. Free text and attachments

Support chat logs, survey fields, PDFs, videos, OCR outputs, and JSON blobs harbor unexpected secrets and PII. Apply allowlists, restricted preprocessing, vetted redaction, and human review when needed — if a vendor needs an error code, omit the full narrative.

### 4.7. Vendor logs and retry queues are recipients

Even minimal payloads land inside vendor HTTP logs, retries, monitoring tools, DLQs, support tickets, and backups. Include them in transfer and retention inventories rather than stopping at the vendor's primary database.

### 4.8. Simplify downstream retention by omitting excess fields upfront

The surest cure for complex downstream deletion is **not transferring needless fields upfront**. Strict projections and purpose-bound APIs beat engineering cleanup jobs across hundreds of derived copies.

## 5. Third-party data inventory and lineage

### 5.1. Inventories go beyond contract lists

Each vendor entry should tie together:

- Legal entity, service, product tier, API endpoint.
- Purpose, processing role, contract/DPA/terms version.
- Data owner, security and privacy reviewers.
- Categories/classifications, data subjects, tenants/regions.
- Transfer methods/field contracts, source/output schema versions.
- Storage regions, subprocessors, authorized onward transfers.
- Active stores, logs, backups, caches, exports, support systems.
- Retention policy refs, triggers, holds/exceptions.
- Data subject request/delete/return capabilities and verification methods.
- Credentials, roles, recipient access, offboarding procedures.

### 5.2. Illustrative dataflow

```mermaid
flowchart TD
    SRC[("learner_profile / learning_events")]
    FILTER["Purpose-bound projection"]
    E["Notification provider"]
    A["Analytics SaaS"]
    B["Assessment provider"]
    ELOG[("Delivery logs / contact list")]
    AL[("Events / derived reports")]
    BOUT[("Grading exports / files")]
    SP["Vendor subprocessors / backup"]
    SRC --> FILTER
    FILTER --> E --> ELOG
    FILTER --> A --> AL
    FILTER --> B --> BOUT
    E --> SP
    A --> SP
    B --> SP
```

This diagram illustrates conceptual business flows. Live governance requires field-level lineage, copy inventories, event versions, retention owners, and access controls.

### 5.3. Stable subject references

Internally, coordinate deletions using `subjectRef` rather than raw emails or national IDs across vendors. Protect, version, and lifecycle-manage token mappings. Even opaque stable pseudonyms remain linkable and must never be published openly.

### 5.4. Data product lineage

An AI-derived `riskScore` computed from support notes remains sensitive; track source, purpose, model version, storage, retention, and subject linkage. Deleting the input never proves derived outputs or training artifacts were handled.

### 5.5. Subprocessor chains

Catalog Vendor A -> Subprocessor B -> Storage C at evidenced confidence levels. Vendors disclosing only broad subprocessor groups create a **coverage limitation** needing contract/capability review — never invent unverified links.

### 5.6. Historical recipients

Retired vendors may retain legacy records and exports. Inventories must cover offboarded vendors, legacy retention duties, and deletion receipts so historical flows never vanish from governance dashboards.

### 5.7. Data residency is not retention

Data stored inside an approved region can still linger past expiry; `"auto-delete"` promises might skip cross-region backups. Residency, access, contracts, and deletion remain independent control planes.

### 5.8. Inventory honesty

When lacking telemetry into a vendor's email log store, never mark `"0 records retained"`; record `UNKNOWN_VENDOR_STORE`, an owner, and a review date. Metrics must keep observable stores separate from blind spots.

## 6. Retention matrix by purpose, data category, and recipient

### 6.1. Illustrative matrix

| Data product | Recipient | Purpose | Trigger | Disposition / check |
| --- | --- | --- | --- | --- |
| Notification contact | Email vendor | Account messaging | Delivery complete / unsubscribed per policy | Delete list/campaign copy; logs follow separate rule |
| Delivery status | Email vendor | Retries/support/evidence | Delivery event or case closure | Retain minimal metadata; expire details |
| Assessment submission | Grading vendor | Contracted grading | Final grade / appeal window closes | Delete raw attempts/attachments; capture evidence |
| Certificate reference | Certificate partner | Verify valid credential | Certificate expiry/revocation/context | Revoke shared access; handle claims/storage |
| Product events | Analytics SaaS | Usage aggregates | Event timestamp / purpose end | Delete per-subject events or aggregate cleanly |
| Support excerpt | AI provider | Approved triage | Case closure / processing complete | Delete input/output/history per capability/contract |
| Backup copy | Storage subprocessor | Disaster recovery | Snapshot creation / lifecycle | Backup expiry + restore guards |
| Legal/security evidence | Relevant party | Grounded preservation | Hold release / obligation end | Restricted access/retention; no routine reuse |

Never mistake sample rows for mandatory statutory timelines. Retention operates per field, record, case, campaign, topic partition, file, or data product — specify the **unit of retention** and exact semantics on every row.

### 6.2. Minimum retention tracks valid need

A vendor offering `"up to 24 months"` does not compel holding data for 24 months. Pick shorter windows once purposes end whenever contracts/tools support it; where longer holds apply, record the basis and restrict active processing.

### 6.3. Per-person deletion granularity may fail

A support ticket mentions **two** people; a cohort report covers multiple learners; attachments involve third parties. Fulfilling one subject's erasure request requires scoping/redaction to avoid wiping unrelated people's records or retaining ungrounded PII. Vendor tooling must match required row/field/redaction granularity.

### 6.4. Event time vs vendor ingest time

Analytics events track both `occurred_at` and `ingested_at`; network retries delay ingestion. When policies anchor to event time, late arrival must not extend retention — enforce late-arrival policies and trusted clocks. Whenever retention starts at collection time, document that choice and validate fit for purpose.

### 6.5. Versioning

```yaml
third_party_retention_policy:
  policy_ref: third-party-retention-v4
  purpose_ref: ACCOUNT_NOTIFICATION
  recipient_ref: notification-vendor-A
  data_categories: [PII_CONTACT, DELIVERY_METADATA]
  trigger: PURPOSE_COMPLETED
  active_processing_end_condition: NOTIFICATION_WORK_COMPLETED
  duration_rule_ref: CONTRACT_APPROVED_DURATION
  delete_action_ref: VENDOR_CONTACT_DISPOSITION
  verification_rule_ref: CONTACT_NOT_RETRIEVABLE_IN_APPROVED_SCOPE
  backup_rule_ref: VENDOR_BACKUP_LIFECYCLE-v2
  legal_hold_rule_ref: HOLD_SCOPE_EVALUATION
  owner_ref: learner-data-steward
  effective_from: "2026-01-01T00:00:00Z"
  review_state: APPROVED_FOR_DEFINED_SCOPE
```

YAML represents catalog/policy intent, not automatic vendor execution. `CONTRACT_APPROVED_DURATION` points to an approved versioned value rather than hardcoding magic day counts.

### 6.6. Output transformations

Even when vendors convert raw histories into approved disclosure-checked aggregates, original raw inputs often expire sooner. Never downgrade classification or retention on stable tokens, embeddings, or rare-cohort outputs just because a transform ran.

### 6.7. Incompatible vendor retention

Sometimes a vendor enforces mandatory minimums exceeding your business policy. Options include:

- Not sending that data category.
- Choosing an alternate provider or self-hosting.
- Sending only vetted aggregates/pseudonymized/minimized subsets.
- Negotiating custom terms/capabilities.
- Performing legal/contract review if independent retention duties exist.
- Blocking integration until risks and authorities resolve.

Never log `"policy=30 days"` when the vendor actually only deletes entire accounts at contract termination or blocks verification.

### 6.8. Policy efficacy

Perfect catalog entries fail if SDKs still emit full profiles, vendors log plaintext, or subject ID mappings collide. Inspect live payloads, vendor configs, retention jobs, and evidence — not just documentation.

## 7. Contracts and Data Processing Agreements (DPAs)

### 7.1. DPAs are governance controls, not delete commands

DPAs define rights and obligations suited to party roles and governing laws. To operationalize third-party retention, clauses must specify categories, purposes, instructions, security, subprocessors, retention/return/deletion, incident support, audit/evidence, and termination. No single template covers all vendors or jurisdictions.

### 7.2. Clauses requiring explicit answers

| Group | Control questions |
| --- | --- |
| Purpose | What purposes are permitted? Are product improvement/training allowed? |
| Data inventory | Which exact fields, attachments, and derived artifacts are ingested? |
| Retention | When do clocks start, by category, and for what maximum window? |
| Active vs archival | When does active use stop? How long do backups/logs persist? |
| Return/delete | Upon exit, what return, deletion, or anonymization choices exist? |
| Timelines | By what SLAs are requests acknowledged, executed, and verified? |
| Subprocessors | Who receives onward flows; how are changes notified/approved? |
| Evidence | Which reports, API statuses, audits, certifications, or scopes are available? |
| Exceptions | How are security holds, legal holds, and regulatory archives handled? |
| Incidents | Notification timelines, log access, investigation help, and remediation? |
| Data subjects | How are access, correction, and portability requests assisted where applicable? |
| Exit | Credential revocation, copy purge, safe migration, and termination proof? |

### 7.3. "Delete upon request" is insufficient

Ask specifically: API or support ticket? Versioned? By subject ID or entire dataset? Does it purge contact lists, raw event stores, search indexes, attachments, logs, and subprocessors? For immutable backups, how are active reuse blocked, expiry tracked, and restores guarded? Which evidence proves each stage?

### 7.4. "Delete or return" requires clear semantics

Returning data to you never proves the vendor wiped its own copies. Exit exports themselves spawn new copies requiring classification and retention. Contracts must explicitly cover **return**, **surviving copies**, **backup handling**, **access termination**, and **attestations** alongside valid exceptions.

### 7.5. Subprocessor flow-down

When processors engage subprocessors, commensurate safeguards and retention/deletion assistance must flow down the chain where law/contracts require. Never treat a public webpage list as proof every subprocessor purges data on schedule; evaluate governance, evidence, and feasibility.

### 7.6. Audit rights and evidence

Customers rarely get to inspect vendor disks directly. Agreements rely on third-party assurance reports, deletion certificates, API audits, questionnaires, spot checks, or scoped verifications. Document **evidence strength and limits** — never claim verified physical erasure from one assurance email.

### 7.7. Breaches and retention

Whenever vendors collect or copy data beyond scope, sending a delete command is never enough. Trigger incident assessments, preserve evidence, check downstream recipients, rotate credentials, evaluate notification duties, and remediate root causes. Contracts should mandate prompt notices, log access, and cooperation.

### 7.8. Contract updates

Vendors revise Terms of Service, DPAs, subprocessor lists, and retention defaults. Assign owners to watch diffs, re-assess risks, verify live tenant settings, and manage compatibility rather than trusting onboarding paperwork forever.

## 8. Vendor due diligence and capability testing

### 8.1. Paperwork never replaces testing

Pre-onboarding reviews must run an end-to-end test using a **synthetic subject**:

1. Transmit a synthetic record through the approved API/contract.
2. Locate the record inside the proper vendor scope.
3. Submit a deletion/retention instruction.
4. Distinguish acknowledged vs completed status.
5. Verify state independently through a supported query path.
6. Check logs, exports, subprocessors, and backups within permitted visibility.
7. Document all observed limitations.

### 8.2. Capability matrix

| Vendor capability | Sample status | Consequence of missing capability |
| --- | --- | --- |
| Pre-ingest field projection | YES/NO/UNKNOWN | Overcollection |
| Per-subject deletion | YES/NO/PARTIAL | Cannot execute granular erasure |
| Multi-tenant separation | YES/NO/PARTIAL | Cross-tenant leakage risk |
| Retention configuration | RECORD/TOPIC/ACCOUNT/NONE | Fails granular retention policy |
| Log/diagnostic retention | DOCUMENTED/UNKNOWN | Hidden copies persist |
| Backup expiry policy | DOCUMENTED/VERIFIED/UNKNOWN | Disposal hard to prove |
| Subprocessor inventory | VERSIONED/PARTIAL | Onward transfer blind spots |
| Async job status APIs | PRESENT/ABSENT | Receipt ACKs remain ambiguous |
| Pre-termination export | PROVIDED/PARTIAL | Exit/migration friction |
| Deletion evidence | ATTESTATION/READBACK/AUDIT | Verification uncertainty |
| Data use for training | OFF/CONTRACT-RESTRICTED/UNKNOWN | Secondary reuse exposure |
| Regional processing | APPROVED/PARTIAL/UNKNOWN | Residency/transfer issues |

### 8.3. `UNKNOWN` is a valid state

If a vendor omits backup retention details, never infer zero backups. Mark `UNKNOWN`, assign an owner, and decide: block, mitigate, formally accept risk under authority, or choose another vendor. Never rubber-stamp `COMPLIANT`.

### 8.4. Synthetic canary deletion testing

Seed `SYNTH-LEARNER-RETENTION-017` in a test account, run the workflow, and verify APIs/portals no longer return the record. This proves **retrievability within tested scope** — not scrub proof across every physical disk, backup, or subprocessor.

### 8.5. Shared multi-tenant vendors

Shared vendor infrastructure cannot wipe physical storage blocks instantaneously per customer row. Assess logical isolation, API deletion, cryptographic key separation where supported, backup lifecycles, and trust models without demanding impossible actions.

### 8.6. Capability drift

Vendor upgrades shift retention defaults, processing regions, SDK collection, forwarded fields, and audit endpoints. Re-test after significant vendor changes — especially AI rollouts, session replay tools, or added subprocessors.

### 8.7. Audit sampling

Using approved samples (preferably synthetics or governed identifiers), reconcile vendor inventories against internal transfer ledgers and requests. Never push live customer records into vendor sandboxes just to test retention.

### 8.8. Vendor onboarding verdicts

```text
APPROVED_WITH_SCOPE:
  only specified categories/purpose/audience
  limited transfers
  versioned policy and deletion capability

REVIEW_REQUIRED:
  unresolved subprocessor/log/backup retention

DENIED:
  prohibited secondary use or no viable retention control
```

Never let `APPROVED` turn into an eternal pass covering all future datasets and purposes.

## 9. Executable triggers and retention clocks

### 9.1. Modeling policy as a pure decision function

```text
retentionDecision = evaluate(
    sourceAssetRef,
    vendorRef,
    dataCategory,
    approvedPurpose,
    sourceEventTime,
    purposeCompletionTime,
    contractVersion,
    holdsAndLegalObligations,
    vendorCapability,
    policyVersion
)

-> allowedProcessingState
-> dispositionType
-> reviewDueAt / executionDueAt
-> verificationRequired
```

When inputs are missing, neither auto-delete nor auto-extend indefinitely. Emit `REVIEW_REQUIRED` with reasons and owners while restricting access in the interim.

### 9.2. Never rely solely on `created_at`

A notification `created_at` can precede transmission; case closures differ from event dates; contract termination differs from campaign end. Bind triggers explicitly per data category and purpose rather than hardcoding `"purge 30 days after updated_at."`

### 9.3. Time precision and late events

If a vendor receives a delayed event after the original purpose expired, reject/no-op or process per an approved late-event policy. Retries must never reset TTLs; event IDs/versions should enforce idempotency.

### 9.4. Hold precedence

Preservation holds pause certain deletions without authorizing ongoing business use. Separate flags: `mayRetainForHold`, `mayUseForBusinessPurpose`, `mayExport`. Bind holds to exact records/categories/targets, timeboxes, reasons, reviewers, and expiry/recheck dates.

### 9.5. Policy-version effective dates

When Contract v2 changes retention terms from v1, define explicitly whether historical rows follow v1 or v2 under contracts and law. Never silently rewrite historical records; log `decisionRef`, active policy, migration rules, and evidence.

### 9.6. Measuring vendor deletion request timestamps

Where vendor SLAs start on receipt, log both `request_sent_at` and `vendor_ack_at` alongside SLA-compliant `execution_due_at`. A locally queued request still waiting in an outbox does not count as vendor receipt.

### 9.7. Contract termination triggers

Offboarding workflows typically require:

```text
terminationEffectiveAt
    -> stop new transfers
    -> inventory/return approved records
    -> revoke access and integrations
    -> issue deletion/retention exceptions
    -> verify processing and backup lifecycle
    -> close with evidence and unresolved gaps
```

Never wait around for some arbitrary object TTL when contract termination triggers immediate exit actions.

### 9.8. Overdue handling

Once `executionDueAt` passes unresolved, transition to `OVERDUE`, escalate, contain (stop new sharing, revoke tokens if needed), notify owners, and trigger breach/contract reviews. Never auto-flip `OVERDUE` to `COMPLETED` on timeout.

## 10. Legal holds, regulatory preservation, and exceptions

### 10.1. Scoped retention exceptions

Legal obligations, disputes, security investigations, or contractual records may require preserving data; types and durations vary by jurisdiction and context. Holds require an authority/owner, category/subject/scope, start date, review cadence, permitted actions, release condition, and vendor notification rules.

### 10.2. Separate retention from active usage

If a vendor must preserve security logs on grounded obligations, that does not authorize feeding them into marketing, model training, or commercial profiling. **Restrict active processing** whenever deletions are paused.

### 10.3. Resolving overlapping policies

A single record might carry assessment evidence alongside notification contacts; distinct fields carry separate triggers. Avoid conflicting deletion rules wiping needed evidence or hoarding excess contacts. Split records/fields where practical, define clear policy precedence, and record exception decisions.

### 10.4. Ban blanket holds

A dispute over one learner's certificate never justifies freezing deletion for every student and analytics dataset across all tenants forever. Narrow holds to exact categories, subjects, and recipients with scheduled reviews and expiries.

### 10.5. Cross-vendor holds

If relevant records sit in Vendor A and backup Subprocessor B, propagate hold notices to the right entities, capture ACKs, and enforce usage limits. Never assume emailing Vendor A magically puts Subprocessor B on hold.

### 10.6. Hold release

Upon release, re-evaluate retention policy at that timestamp. Neither blind-delete immediately if another obligation applies, nor leave records stranded in `HOLD_RELEASED` with zero next steps.

### 10.7. Time-boxed exceptions

A migration exception might allow a 14-day dual run (illustrative number), backed by owner, approval, purpose, recipient scope, expiry, and rollback plan. Never ship `temporaryException=true` without an end condition.

### 10.8. Auditing exceptions

Log `holdRef`/`exceptionRef`, reviewer, `policyVersion`, affected vendor/dataRef, and outcomes without copying raw content. Governance audit stores carry their own retention; avoid turning exception ledgers into PII warehouses.

## 11. Orchestration architecture for third-party retention

### 11.1. Core building blocks

```mermaid
flowchart TD
    REQ["Purpose expiry / deletion request / offboarding"]
    GOV["Policy & hold evaluator"]
    INV[("Vendor + data lineage catalog")]
    CASE[("Versioned disposition case")]
    OUT[("Reliable outbox / dispatch queue")]
    AD["Vendor-specific adapters"]
    VEND["Third-party API / authorized ticket"]
    SUB["Vendor subprocessor chain"]
    VERIFY["Postcondition and evidence verifier"]
    AUD[("Protected evidence ledger")]
    CLOSE["Case status: verified / partial / unknown"]
    REQ --> GOV
    INV --> GOV
    GOV --> CASE --> OUT --> AD --> VEND
    VEND --> SUB
    VEND --> VERIFY
    SUB -. "Available assurance evidence" .-> VERIFY
    VERIFY --> AUD --> CLOSE
    CASE --> AUD
```

Architecturally, adapters hold zero unilateral authority to wipe arbitrary data — they verify approvals, policies, scopes, vendor API permissions, idempotency, and expected outcomes. Subprocessor links generally yield **contract/capability assurances** rather than direct API calls.

### 11.2. Separation of concerns

- **Policy engine:** Decides whether deletion/retention/holds apply.
- **Catalog:** Tracks who received which fields, versions, purposes, and downstream copies.
- **Disposition case:** Coordinates one request across multiple vendor targets and versions.
- **Vendor adapter:** Translates instructions into vendor API/ticket/form semantics.
- **Verifier:** Checks postconditions and evidence per vendor.
- **Ledger:** Persists decisions, target states, retries, holds, exceptions, and audits.
- **Escalation workflow:** Handles overdues, unsupported capabilities, and partial states.

### 11.3. Keep full PII out of deletion commands

Internal commands need only `caseRef`, `subjectRef`, `vendorRef`, `scopeRef`, `action`, and `policyVersionRef`. Whenever vendor APIs demand an email address, the privileged adapter resolves it via protected token mappings inside its trusted boundary instead of broadcasting emails across brokers and logs.

### 11.4. Per-target tracking

One user erasure request may span three vendors and four data categories. Track targets independently:

```text
CASE-017
  vendor-email: contact list       -> VERIFIED
  vendor-email: delivery logs      -> RETAINED_WITH_BASIS
  vendor-analytics: raw events     -> ACCEPTED, VERIFY_PENDING
  vendor-grade: assessment record  -> HOLD_ACTIVE
  vendor-grade: backup            -> UNKNOWN_VENDOR_COVERAGE

overall -> PARTIAL, not COMPLETED
```

This illustrative output demonstrates never collapsing mixed target states into false completion.

### 11.5. Asynchronous vendor APIs

When APIs return `202 Accepted` plus `job_id`, poll or await authenticated callbacks to observe `RUNNING/FAILED/COMPLETED`. HTTP 204 semantics also depend on exact API contracts — never treat HTTP status codes as proof of physical erasure.

### 11.6. Event idempotency

Retries, broker redeliveries, and timeouts resend identical commands. Pass stable `idempotencyKey`/case-target identifiers where supported, reconcile vendor operation IDs, and ensure safe retries without hitting unrelated resources if mappings shift.

### 11.7. Race conditions with legal holds

Legal holds can appear between job scheduling and external execution. Revalidate authoritative holds and policies **immediately prior to dispatch** via transactional/version guards rather than relying on a single creation-time check.

### 11.8. Outcome semantics

Never merge `VENDOR_ACKNOWLEDGED`, `VENDOR_OPERATION_COMPLETED`, `LOGICAL_NON_RETRIEVABILITY_VERIFIED`, `BACKUP_EXPIRY_ASSURED`, and `PHYSICAL_PURGE_ATTESTED`. Each represents a distinct confidence tier and must be reported honestly.

## 12. Disposition states and asynchronous handling

### 12.1. State machine

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> POLICY_REVIEW
    POLICY_REVIEW --> ON_HOLD
    POLICY_REVIEW --> READY
    POLICY_REVIEW --> BLOCKED
    ON_HOLD --> POLICY_REVIEW: release/re-review
    READY --> DISPATCHED
    DISPATCHED --> ACKNOWLEDGED
    DISPATCHED --> RETRY_PENDING
    ACKNOWLEDGED --> EXECUTING
    ACKNOWLEDGED --> VERIFY_PENDING
    EXECUTING --> VERIFY_PENDING
    EXECUTING --> RETRY_PENDING
    VERIFY_PENDING --> VERIFIED_IN_SCOPE
    VERIFY_PENDING --> PARTIAL
    VERIFY_PENDING --> RETRY_PENDING
    PARTIAL --> POLICY_REVIEW
    RETRY_PENDING --> DISPATCHED
    BLOCKED --> POLICY_REVIEW
    VERIFIED_IN_SCOPE --> [*]
```

This model is illustrative; not every vendor matches all transitions. A `PARTIAL` target (live data purged while backups remain unverified) must not loop back to `READY` if blind retries cause harm.

### 12.2. Never mark "success by timeout"

If a vendor misses SLA deadlines without replying, transition to `UNKNOWN/OVERDUE` rather than `SUCCESS`. Escalate per contracts and risk, re-check states, and pause new transfers if needed. Silent timeouts fake green dashboards while data lingers.

### 12.3. Retryable vs non-retryable outcomes

| Case | Handling |
| --- | --- |
| 429 / rate limited | Back off per contract / `Retry-After`; avoid flooding |
| 500 / transient error | Retry with idempotency keys and limits |
| 401 / 403 | Inspect credentials/authorization; avoid infinite loops |
| 404 Not Found | Accept as desired state only if scope/ID/API semantics are verified |
| 202 async accepted | Poll or track async job state |
| Schema/version mismatch | Quarantine and review mapping |
| Hold appeared | Pause immediately and re-evaluate |
| Vendor account closed | Follow contractual offboarding path; do not trust API calls |
| Vendor reports unsupported | Escalate / mitigate / legal review |

### 12.4. 404 alone is inconclusive

Vendors return 404 for wrong credentials, tenant mismatches, region mismatches, or bad IDs. Read-after-delete checks must prove **exact subject mapping, authorized credentials, scope, endpoint path, and timing** — an empty response caused by permission filtering proves zero deletion.

### 12.5. At-least-once delivery

Outboxes and queues generally guarantee at-least-once delivery. Consumers must stay idempotent and tolerate replies arriving after process restarts — never claim end-to-end exactly-once semantics just for using an outbox.

### 12.6. Idempotent deletions must preserve accurate history

Repeated DELETE commands for the same subject can succeed idempotently, yet each attempt requires distinct `requestRef`/response/status tracking without emitting duplicate `"verified"` audit records. Review mapping if vendor endpoints cascade deletes.

### 12.7. Cancellations

If wrong identity or new holds surface before vendor execution, cancel via API where supported. Many async vendor jobs cannot cancel, requiring `CANNOT_CANCEL` escalation. Never "undo" by re-uploading raw PII unless explicitly authorized and necessary.

### 12.8. Per-target completion rules

Overall completion requires:

```text
all in-scope required targets:
   VERIFIED_IN_SCOPE or
   RETAINED_WITH_APPROVED_EXCEPTION

no UNKNOWN or OVERDUE target silently marked complete
```

Approved retention exceptions do not equal `"erased"`; report exceptions and remaining gaps explicitly.

## 13. SQL schema for governing vendor retention

### 13.1. Illustrative tables

```sql
CREATE TABLE third_party_retention_case (
    case_ref               VARCHAR(160) PRIMARY KEY,
    subject_ref            VARCHAR(160) NOT NULL,
    tenant_ref             VARCHAR(160) NOT NULL,
    trigger_type           VARCHAR(60) NOT NULL,
    purpose_ref            VARCHAR(160) NOT NULL,
    policy_version_ref     VARCHAR(160) NOT NULL,
    case_state             VARCHAR(60) NOT NULL,
    requested_at           TIMESTAMPTZ NOT NULL,
    policy_reviewed_at     TIMESTAMPTZ,
    created_by_ref         VARCHAR(160) NOT NULL
);

CREATE TABLE third_party_retention_target (
    target_ref             VARCHAR(160) PRIMARY KEY,
    case_ref               VARCHAR(160) NOT NULL
                           REFERENCES third_party_retention_case(case_ref),
    vendor_ref             VARCHAR(160) NOT NULL,
    data_scope_ref         VARCHAR(160) NOT NULL,
    vendor_subject_ref     VARCHAR(160),
    action_type            VARCHAR(60) NOT NULL,
    target_state           VARCHAR(60) NOT NULL,
    execution_due_at       TIMESTAMPTZ,
    next_attempt_at        TIMESTAMPTZ,
    attempt_count          INTEGER NOT NULL DEFAULT 0,
    vendor_operation_ref   VARCHAR(160),
    evidence_ref           VARCHAR(160),
    hold_ref               VARCHAR(160),
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_third_party_target_due
    ON third_party_retention_target(
        target_state, next_attempt_at, execution_due_at
    );
```

This is a teaching schema, **not production-ready DDL**. Production needs constraints, enum checks, multi-tenant RLS/access controls, append-only decision histories, encryption/tokenization on `vendor_subject_ref`, idempotency keys, auditing, and concurrency engineering.

### 13.2. Minimizing PII inside ledgers

`subject_ref` and `vendor_subject_ref` remain linkable; keep raw emails, phones, and national IDs out of ledgers. If vendor APIs need emails, resolve via restricted lookup services with access logging and retention. **Opaque IDs are not anonymous.**

### 13.3. Querying due targets

```sql
SELECT target_ref, case_ref, vendor_ref,
       data_scope_ref, action_type,
       execution_due_at, target_state
FROM third_party_retention_target
WHERE target_state IN ('READY', 'RETRY_PENDING')
  AND COALESCE(next_attempt_at, execution_due_at) <= NOW()
ORDER BY execution_due_at NULLS LAST
LIMIT 100;
```

This performs candidate discovery only. Still verify authoritative holds, state/versions, capabilities, and permissions **prior to dispatch** while guarding against concurrent scheduler claims.

### 13.4. Row locking and claiming

```sql
-- PostgreSQL example: transaction scope and schema constraints
-- must be engineered; do not claim this is a complete workflow.
BEGIN;

SELECT target_ref, case_ref, vendor_ref, data_scope_ref
FROM third_party_retention_target
WHERE target_state = 'READY'
  AND execution_due_at <= NOW()
ORDER BY execution_due_at
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- Application rechecks hold/policy before state transition.
-- UPDATE claimed rows and INSERT outbox records in the same transaction.

COMMIT;
```

`SKIP LOCKED` coordinates competing workers without guaranteeing global exactly-once external deletion. When policies/holds live externally, enforce versioned rechecks and compensating workflows.

### 13.5. Events/outbox

```sql
CREATE TABLE third_party_disposition_outbox (
    command_ref           VARCHAR(160) PRIMARY KEY,
    target_ref            VARCHAR(160) NOT NULL
                          REFERENCES third_party_retention_target(target_ref),
    policy_version_ref    VARCHAR(160) NOT NULL,
    command_type          VARCHAR(60) NOT NULL,
    payload_json          JSONB NOT NULL,
    command_state         VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    created_at            TIMESTAMPTZ NOT NULL,
    dispatched_at         TIMESTAMPTZ
);
```

`payload_json` excludes full subject details, carrying only safe refs and policy bindings protected by strict storage/DB roles and retention; adapters resolve vendor IDs inside trusted boundaries. Note atomicity semantics change if outboxes sit in separate databases from case tables.

### 13.6. Evidence ledger

```sql
CREATE TABLE third_party_retention_evidence (
    evidence_ref          VARCHAR(160) PRIMARY KEY,
    target_ref            VARCHAR(160) NOT NULL
                          REFERENCES third_party_retention_target(target_ref),
    evidence_type         VARCHAR(60) NOT NULL,
    observation_state     VARCHAR(60) NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    evidence_scope_ref    VARCHAR(160) NOT NULL,
    observed_by_ref       VARCHAR(160) NOT NULL,
    policy_version_ref    VARCHAR(160) NOT NULL
);
```

This table indexes metadata only; production requires append-only/tamper-evident storage, protected raw evidence attachments where needed, review authorization, and dedicated lifecycles. Never store raw emails or certificate payloads here.

### 13.7. Referential cleanup

Do not delete ledger entries immediately upon target verification — you need proof of compliance with policy/audits. Conversely, do not hoard raw identifiers/payloads forever for reconciliation convenience. Separate metadata-evidence lifecycles from source content.

### 13.8. Enforcing valid states

Lock down allowed values via check constraints or reference tables, foreign keys for `vendorRef`/`policyRef`, and service/DB state-transition guards. Never permit arbitrary actors to update `target_state='VERIFIED'` directly in SQL.

## 14. Java/Spring Boot: retention orchestrator contracts

### 14.1. Minimal internal commands

```java
package com.example.learning.retention;

public record VendorDispositionCommand(
        String commandRef,
        String caseRef,
        String targetRef,
        String vendorRef,
        String dataScopeRef,
        String actionType,
        String policyVersionRef
) {}
```

Strings hold server-verified references rather than arbitrary client inputs; `commandRef` supports idempotency and correlation without containing emails. Never serialize learner profiles or submissions into commands.

### 14.2. Never collapse outcomes

```java
package com.example.learning.retention;

public enum VendorOutcomeType {
    REQUEST_ACCEPTED,
    EXECUTION_IN_PROGRESS,
    EXECUTION_CONFIRMED_BY_VENDOR,
    VERIFIED_NOT_RETRIEVABLE_IN_SCOPE,
    RETAINED_WITH_APPROVED_EXCEPTION,
    PARTIAL,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN
}
```

This enum illustrates state semantics; production needs strict mapping from HTTP responses, vendor payloads, and evidence rules. Never turn `EXECUTION_CONFIRMED_BY_VENDOR` into `VERIFIED_NOT_RETRIEVABLE_IN_SCOPE` automatically.

### 14.3. Vendor adapter interface

```java
package com.example.learning.retention;

public interface VendorRetentionAdapter {
    VendorDispatchResult dispatch(
            ApprovedVendorInstruction approvedInstruction);

    VendorVerificationResult verify(
            ApprovedVendorVerification approvedVerification);
}
```

`ApprovedVendorInstruction`, `VendorDispatchResult`, `ApprovedVendorVerification`, and `VendorVerificationResult` are application domain types **to implement yourself**, not Spring Boot built-ins. Adapters never pick purposes or evaluate holds — they execute instructions strictly bound by permission, scope, and version.

### 14.4. Orchestrator skeleton

```java
package com.example.learning.retention;

import java.util.Objects;

public final class ThirdPartyRetentionOrchestrator {
    private final RetentionPolicyAuthority policy;
    private final VendorTargetRepository targets;
    private final VendorAdapterRegistry adapters;
    private final SafeDispositionAudit audit;

    public ThirdPartyRetentionOrchestrator(
            RetentionPolicyAuthority policy,
            VendorTargetRepository targets,
            VendorAdapterRegistry adapters,
            SafeDispositionAudit audit) {
        this.policy = Objects.requireNonNull(policy);
        this.targets = Objects.requireNonNull(targets);
        this.adapters = Objects.requireNonNull(adapters);
        this.audit = Objects.requireNonNull(audit);
    }

    public DispatchReceipt dispatch(String targetRef) {
        var target = targets.requireVersionedTarget(targetRef);
        var decision = policy.reEvaluateForDispatch(target);

        if (!decision.allowed()) {
            audit.record(target.caseRef(), target.targetRef(),
                    "DISPATCH_BLOCKED", decision.reasonCode());
            return DispatchReceipt.blocked(decision.reasonCode());
        }

        var instruction = policy.bindApprovedInstruction(
                target, decision);
        var result = adapters.require(target.vendorRef())
                .dispatch(instruction);

        audit.record(target.caseRef(), target.targetRef(),
                "VENDOR_DISPATCH", result.safeOutcomeCode());
        return DispatchReceipt.fromVendorResult(result);
    }
}
```

This skeleton illustrates component boundaries only; it will not compile or run standalone. Production needs credential vaults, timeouts/retries/backoff/circuit breakers, transactional outboxes, concurrency/hold-race protection, durable state transitions, audit integrity, response validation, and verification stages. **Never** leak raw PII into error logs on vendor API failures.

### 14.5. Trustworthy subject mappings

Vendors key records by `email`, `contact_id`, or `external_user_id`. Adapters must look up **tenant/subject/vendor/version-scoped mappings** inside restricted stores rather than untrusted HTTP inputs to avoid colliding IDs across tenants.

### 14.6. SLA-accurate deadline tracking

`DispatchReceipt` logs exact stages (`QUEUED` / `VENDOR_ACKNOWLEDGED`), never flipping `DELETED=true`. SLA clocks bind to exact contract triggers (vendor ACK vs request sent) and policy/contract versions.

### 14.7. Secret handling

Store vendor API keys inside proper secret managers; omit them from deletion commands, HTTP debug logs, headers, and audits. Issue least-privilege delete/query scopes per dataset instead of reusing global vendor-admin keys everywhere.

### 14.8. Failure isolation

Vendor B suffering an outage must neither mark Vendor A failed nor stall valid deletions elsewhere. Aggregate cases remain `PARTIAL` until every target reaches an expected outcome or documented exception.

## 15. Java/Spring Boot: schedulers, clocks, and race control

### 15.1. Schedulers trigger checks — they are not authorities

`@Scheduled` scans for due targets without overriding policies or holds. In clustered deployments, coordinate workers via durable claims/leases/idempotency, locks, and revalidation rather than local Booleans.

### 15.2. Injectable clocks and cutoffs

```java
package com.example.learning.retention;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RetentionClock {
    private final Clock clock;

    public RetentionClock(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Instant now() {
        return clock.instant();
    }

    public boolean isDue(Instant dueAt) {
        return dueAt != null && !dueAt.isAfter(now());
    }
}
```

Inject `Clock` to deterministically test boundary/time-zone cutoffs. Real calendar/business-day rules may require dedicated date math instead of blindly adding `Duration.ofDays`.

### 15.3. Scheduler orchestration example

```java
package com.example.learning.retention;

import org.springframework.scheduling.annotation.Scheduled;

public final class VendorRetentionScheduler {
    private final DueTargetClaimService claims;
    private final DispositionOutboxWriter outbox;

    public VendorRetentionScheduler(
            DueTargetClaimService claims,
            DispositionOutboxWriter outbox) {
        this.claims = claims;
        this.outbox = outbox;
    }

    // 60-second delay is illustrative only; production requires configuration,
    // concurrency-safe claiming and per-vendor backoff.
    @Scheduled(fixedDelay = 60000)
    public void scheduleDueTargets() {
        for (var target : claims.claimDueTargets()) {
            outbox.enqueueVersionBoundCommand(target);
        }
    }
}
```

`DueTargetClaimService` and `DispositionOutboxWriter` must execute within consistent claim/transaction boundaries, deduplicate commands, revalidate safety, and log durable audits. Never hold DB locks open across external HTTP calls. Spring must manage the bean with scheduling enabled and security configured properly.

### 15.4. Race when legal holds arrive late

Even if `claimDueTargets()` checked holds, a new hold can land before outbox dispatch. Dispatchers **revalidate** authoritative holds/versions right before calling vendor APIs; if an uncancellable vendor job already launched, escalate and record exact state. Never assume an internal DB lock eliminates external races.

### 15.5. Event-driven vs periodic reconciliation

Purpose-expiry events drive fast enqueueing; periodic reconciliation catches missed events, stalled jobs, and vendor drift. Combining both improves reliability alongside deduplication, idempotency, and stable mappings.

### 15.6. Batch sizing and rate limits

Respect vendor quotas using priority/deadline/vendor queues, jittered backoff, and contract-aligned `Retry-After` throttling without starving SLAs. Monitor overdue ages for timely escalation.

### 15.7. Optimistic versioning

Adding `version` and `policyVersionRef` catches mid-flight policy or scope updates. Production schemas must enforce optimistic version checks and consistency with external vendor operations.

### 15.8. Independent verifiers

Dispatchers send commands; verifiers check vendor states or read-after-delete independently with properly scoped credentials rather than trusting `last_http_200 -> PASS`. Where APIs omit readback, record the exact assurance tier and limitation.

## 16. Verification and deletion evidence tiers

### 16.1. What can actually be observed

| Evidence | What it supports | What it does not prove |
| --- | --- | --- |
| Request accepted ID | Vendor received instruction per API semantics | Actual execution |
| Job completed status | Job finished per vendor status | Logs/backups/subprocessors purged |
| Read-after-delete absent | Record unretrievable via tested query/scope | System-wide physical erasure |
| Signed vendor attestation | Contractual/formal commitment within scope | Hidden internal disk state |
| Independent assurance | Audited controls/periods within report scope | Individual subject deletion proof |
| Backup expiry confirmation | Snapshot lifecycle rule applied | Offline/off-system copies erased |
| Subprocessor completion notice | Downstream party reported action | Zero unknown subprocessors remain |

Verification reports must state **exact scope and limits** — never claim `physically erased` based solely on HTTP 404.

### 16.2. Evidence metadata

```json
{
  "eventType": "VENDOR_DISPOSITION_VERIFIED",
  "caseRef": "CASE-SYNTH-017",
  "targetRef": "TARGET-SYNTH-EMAIL-01",
  "vendorRef": "NOTIFICATION-PROVIDER-A",
  "policyVersionRef": "third-party-retention-v4",
  "vendorOperationRef": "VOP-SYNTH-042",
  "verificationMethod": "READ_AFTER_DELETE",
  "verificationScope": "CONTACT_LIST_ACTIVE_DATASET",
  "observation": "NOT_RETRIEVABLE",
  "remainingCopies": "BACKUP_LIFECYCLE_UNVERIFIED",
  "verificationState": "PARTIAL",
  "rawPersonalValuesLogged": false
}
```

All IDs are synthetic. `rawPersonalValuesLogged: false` must be confirmed against actual log sinks rather than trusted as metadata claims. `PARTIAL` accurately flags unverified backups.

### 16.3. Independent verifiers

If read-after-delete runs using a token that never had read privileges in the first place, HTTP 404 proves nothing. Verifiers must validate pre- and post-deletion privileges, tenant/scope bindings, exact vendor ID mappings, and consistency windows.

### 16.4. Eventual consistency

Replicas and search indexes propagate deletes asynchronously. Verify after documented consistency windows with bounded retries — never assume an immediate write ACK cleared all read models.

### 16.5. Certification vs independent observation

When vendors bar querying internal backups, rely on contract-backed attestations or scoped audit reports. Label these `ASSURED_BY_VENDOR_ATTESTATION` honestly instead of upgrading them to `CUSTOMER_VERIFIED_PHYSICAL_PURGE`.

### 16.6. Audit integrity

Records must bind acting principal/service, target, timestamp, policy/contract version, method, outcome, limitations, reviewer, and references to restricted attachments. Protect audit stores against tampering with append-only/WORM controls and dedicated retention.

### 16.7. Communicating with data subjects

When updating learners on erasure requests, never claim `"erased everywhere"` if only some targets verified. State verified stages, valid exceptions, and timelines accurately per applicable law and contracts.

### 16.8. Coverage and `UNKNOWN`

Not knowing whether a vendor backs up to subprocessors marks `UNKNOWN` — an observation requiring follow-up, neither proof of violation nor proof of zero copies. Never silently fold `UNKNOWN` into aggregate `PASS` counts.

## 17. Backups, immutable storage, logs, and restores

### 17.1. Live deletion != total erasure

Removing a record from a vendor CRM leaves incremental backups, transaction logs, search indexes, analytics warehouses, debug logs, and object versions untouched unless explicitly addressed. Copies follow separate lifecycles.

### 17.2. Immutable backups

Immutability prevents surgical row edits inside recovery snapshots. Specify backup retention, encryption/access isolation, zero active reuse, expiry windows, and restore guards — never claim `"zero recoverable bytes"` while immutable snapshots live.

### 17.3. Restore anti-resurrection

```mermaid
flowchart TD
    BACKUP[("Vendor recovery snapshot")]
    ISO["Restore into isolated recovery environment"]
    LEDGER["Current deletion / hold ledger"]
    REC["Replay and reconcile dispositions"]
    CHECK["Verify expected absence/retention exceptions"]
    LIVE["Controlled re-enable"]
    BACKUP --> ISO
    LEDGER --> REC
    ISO --> REC --> CHECK --> LIVE
```

Where vendors offer only high-level restore attestations, document exact confidence and limits rather than pretending customers run direct vendor restores.

### 17.4. Logs and security audits

Vendors may retain delivery, error, or security logs for distinct grounded purposes. Strip raw payloads from metadata, enforce tight ACLs, redaction, TTLs/holds, and onward-transfer limits — never turn log retention into indefinite email/body hoarding.

### 17.5. Search, caches, and CDNs

Erased subjects often linger in search indexes, caches, CDN previews, event streams, or offline exports. Track these explicitly in lineage and verification scopes, flagging `UNKNOWN` whenever APIs cannot inspect them.

### 17.6. Object versions and signed links

Revoking a signed URL blocks future link access; it neither erases already downloaded files nor purges old object versions or preview caches. Address logical deletion, version purges, and recipient copies separately.

### 17.7. Cryptographic erasure

Key destruction supports crypto-erasure only when keys are strictly segregated, zero decryptable copies or escrowed keys remain, and cryptographic controls hold under your threat model. Deleting one KMS alias never proves erasure if shared keys or backups linger.

### 17.8. Third-party constraints

Customers rarely control vendor backup engines directly. Base governance on documented lifecycles, contracts, assurances/audits, and halting upstream ingestion rather than pretending external tools grant root access inside vendor clouds.

## 18. Subprocessors, onward transfers, and shadow copies

### 18.1. Chain of accountability

Integrations frequently span multiple hops:

```mermaid
flowchart LR
    SHOP["Learning platform"]
    V1["Email provider"]
    V2["Cloud storage subprocessor"]
    V3["Monitoring/support subprocessor"]
    EX["External consultant export"]
    SHOP --> V1
    V1 --> V2
    V1 --> V3
    V1 -. "Only with authorized transfer" .-> EX
```

Even if Vendor A deletes live DB rows, Subprocessor B may keep backups or logs. Enforce flow-down clauses, subprocessor inventories, change notices, and evidence collection.

### 18.2. Vendor subprocessor updates

When a SaaS adds an analytics SDK or observability subprocessor, data flows shift silently. Monitor contractual change notices, inspect impacted categories/regions/purposes, and re-assess before continuing transfers.

### 18.3. Shadow IT

Staff exporting learner CSVs into unapproved spreadsheets or external AI tools bypass vendor catalogs entirely. Pair DLP/egress monitoring, procurement/IAM guardrails, incident playbooks, and training so retention covers unapproved channels too.

### 18.4. Email attachments and shared drives

Vendors forwarding attachments into team drives or helpdesk tickets lose API-level delete guarantees. Switch to scoped secure portals, expiring links, file tracking, and explicit confirmations — never assume `"emails auto-expire in 30 days"` without proof.

### 18.5. Contractual constraints

Never assume unlimited onward transfers. Constrain purposes, categories, regions, secondary reuse/training, and subprocessor conditions contractually alongside runtime API permissions, log sanitization, and audits.

### 18.6. Legacy subprocessors

Switching subprocessors leaves exports and backups with the outgoing vendor. Keep historical disposition duties and exit evidence alive rather than scrubbing retired subprocessors from inventory.

### 18.7. Cross-chain subject mapping

Vendor A keys on `contactId`, B on object keys, C on `eventRef`. Orchestrators need protected cross-ref lineage without dumping raw PII into logs; flag unmapped copies `UNKNOWN` and escalate rather than asserting `"deleted everywhere."`

### 18.8. Evaluating vendor assurances

Blanket statements like `"all subprocessors comply"` supply high-level governance only — never per-record runtime observation. Record exact scope, contract version, and confidence; require stronger assurances for high-risk flows.

## 19. Third-party SaaS, API payloads, and event retention

### 19.1. Transfers span the entire envelope

API calls carry data in URLs, query params, headers, JSON bodies, multipart uploads, webhook callbacks, error responses, and HTTP client logs. Vendors persist request traces, debug dumps, retries, and support captures outside primary tables — include the **entire envelope** in retention reviews.

### 19.2. API and webhook events

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "NotificationRequested",
  "schemaVersion": "2.0",
  "recipientRef": "RECIPIENT-SYNTH-042",
  "templateRef": "ACCOUNT_STATUS_NOTICE",
  "locale": "vi-VN"
}
```

Keep shared messages minimal. Whenever dispatch requires raw emails, resolve securely at the protected edge and sanitize logs — never stuff full learner profiles into webhook bodies for debugging convenience.

### 19.3. Vendor SDK defaults

Browser and server SDKs frequently auto-capture device IDs, IPs, attributes, stack traces, session replays, and telemetry. Inspect live network traffic and disable unnecessary collection — never assume `"we didn't call the email API"` stops SDK leakage.

### 19.4. Signed URLs and object references

Signed certificate URLs act as bearer secrets; logging them across brokers/vendor logs multiplies exposure. Enforce short TTLs, scoped objects, zero URL logging, asset ACLs, and revocation while remembering link expiry never deletes downloaded files.

### 19.5. Event keys and stable IDs

Using `learner_hash` as a Kafka partition key keeps streams linkable across long topic lifecycles. Design routing keys minimally, classify headers/keys/payloads alike, and never downgrade sensitivity simply for being `"event metadata."`

### 19.6. Periodic ledger reconciliation

Sources delete contacts while vendors still hold mailing-list entries. Reconcile transfer ledgers against vendor state via safe counts/refs and scoped checks rather than exporting full vendor datasets back home just to diff them.

### 19.7. Blocking two-way sync resurrection

A stale CRM sync can push a deleted contact straight back into a cleaned vendor list. Enforce authoritative tombstones, version fences, last-write rules, and ingestion gates rather than one-shot DELETE scripts.

### 19.8. Webhook retry logs

Retry queues cache original payloads. Before replaying stale retries after purpose expiry or erasure, recheck send permissions and strip raw fields from logs with tight TTLs.

## 20. Analytics and vendor cloud data warehouses

### 20.1. Dashboards mask underlying raw rows

A SaaS chart showing only aggregates often runs atop raw event tables containing `learner_ref`, `course_id`, exact timestamps, and device IDs. Deletions must reach raw stores, derived tables, extracts, and exports.

### 20.2. Source-side minimization

```sql
-- Illustrative query inside restricted source compute.
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
GROUP BY course_group, date_trunc('quarter', completed_at);
```

Keep `learner_ref` internal when partners only need counts, while auditing small cells and overlapping filters for re-identification. Validate all queries against live schemas and controls.

### 20.3. Derived and inferred attributes

Scores like `dropout_risk_score`, `predicted_graduation`, or note embeddings stay sensitive despite lacking names/emails. Track lineage across features, training snapshots, online stores, exports, and inference logs.

### 20.4. Partition expiration

Warehouses purge by partition/object TTL; verify granularity when records inside one partition expire at different rates. Neither drop whole partitions carrying records under active obligations, nor freeze whole partitions indefinitely for a few held rows.

### 20.5. Historical versions

Time-travel tables, snapshots, materialized views, BI caches, and cold storage preserve prior versions. Include them in contract/capability reviews and enforce restore guards against resurrecting deleted records.

### 20.6. Differential privacy and anonymization

Claims of `"anonymous analytics"` demand proof of methods, privacy budgets ($\varepsilon/\delta$) where true DP applies, release context, and linkability checks. Hashed IDs or `"aggregate scores"` alone do not waive retention duties.

### 20.7. Dashboard exports

CSV/XLSX/PDF exports carry hidden sheets, document metadata, exact cohorts, or per-user IDs into offline storage. Govern export permissions, storage/recipients, and deletion limits.

### 20.8. Halting future ingestion

Purging old vendor events while leaving SDK trackers enabled immediately repopulates records. Couple deletion with **ingestion gates, SDK opt-outs, and token revocation**.

## 21. Third-party AI/LLMs: prompts, outputs, and training retention

### 21.1. Data paths across AI workflows

AI-assisted support can scatter data across:

- Prompts, request bodies, and file attachments.
- Tool inputs/outputs and retrieved RAG documents.
- Vendor inference logs, abuse/security monitoring, and traces per terms.
- Prompt caches and stored conversation histories when enabled.
- Training/eval datasets or product-improvement pipelines **strictly where terms/permissions genuinely allow**.
- Generated summaries, embeddings/vector indexes, and model features.
- Subprocessors and backup/restore snapshots.

Never assume all AI providers always train on prompts or always drop them after fixed days — defaults vary by product, tier, contract, and time.

### 21.2. Pre-transfer minimization

A support triage model often needs only:

```json
{
  "caseRef": "CASE-SYNTH-017",
  "category": "LOGIN_FAILURE",
  "summary": "User cannot complete verified sign-in flow",
  "errorCode": "SESSION_REJECTED",
  "locale": "vi-VN"
}
```

Omit auth tokens, emails, full gradebooks, uploaded ID docs, and unrelated ticket histories — and never ship `"debug modes"` dumping entire transcripts.

### 21.3. Training and secondary-use terms

Verify whether vendors process strictly for inference or retain rights for training, evaluation, and product improvement, checking opt-out toggles, deletion behavior, and exceptions. Never rely solely on a console toggle when API endpoints or service tiers carry different terms; verify approved contracts and live config versions.

### 21.4. Model weights differ from database rows

Purging a prompt input never proves a trained model forgot the influence of prior training samples; machine unlearning remains limited. Never claim `"prompt deleted = 100% forgotten by model"` — document vendor capabilities, risks, and contractual protections accurately.

### 21.5. Embeddings and RAG stores

Embeddings and text chunks expose or leak source records; vector DBs act as persistent copies. Link `source doc ID -> chunk IDs -> vector index -> caches/logs/backups`, enforce pre-retrieval ACLs, and propagate re-indexing on deletes.

### 21.6. Model outputs persist independently

Generated ticket summaries can retain extracted PII long after raw prompts expire. Assign separate classifications, purposes, retention schedules, and recipient controls to AI outputs.

### 21.7. Eval and test sets

Reusing live customer prompts in QA benchmarks creates persistent training-like copies. Prefer synthetic tests or strictly scrubbed redactions — test datasets are never exempt from retention.

### 21.8. Capability gaps

If an AI vendor only supports account-wide wipes rather than per-prompt deletion, recognize that constraint before onboarding: switch vendors, choose stateless/zero-retention tiers, shorten data scopes, isolate contexts, or decline transmitting that data category.

## 22. Data subject requests across multi-party ecosystems

### 22.1. Requests extend beyond "wipe everything"

Requests span access, correction, deletion, restriction, objection, and portability under applicable laws, contracts, and purposes. Triage identity/authority, data categories, parties, valid exceptions, deadlines, and exact rights upfront.

### 22.2. Separating organization control from vendor duties

Closing an internal user account wipes company records, whereas an independent-controller vendor keeps statutory autonomy. Map roles and obligations accurately without making promises beyond your authority.

### 22.3. Identity verification against wrongful deletions

An inbound email saying `"delete learner@example.test"` proves nothing about sender authority. Verify data-subject identity or authorized representation plus exact tenant/account scope before dispatching destructive commands.

### 22.4. Multi-subject records

Tickets naming two learners or shared cohort exports require scoped redaction or segregation rather than blindly erasing unrelated users' records or keeping ungrounded PII. Avoid naive `"delete all text matches."`

### 22.5. Data corrections

Grade corrections require updating vendor reports and re-issuing certificates rather than simply erasing prior records and leaving stale versions visible.

### 22.6. Cross-tenant scoping

Bind `SubjectRef` tightly to tenant/processor/controller contexts so shared learner IDs across tenants never erase another tenant's records. Test ID collisions, actor checks, and versioned mappings.

### 22.7. Honest status reporting

Inform individuals accurately which categories were handled, where valid retention exceptions apply, and what remains pending under law/contracts — without leaking third-party data or internal security architectures.

### 22.8. When vendors fail to respond

Escalate under DPA/SLAs, record limitations, curb onward transfers, mitigate exposure, reassess vendor fit, and never falsely mark `"completed"` just because internal cleanup finished.

## 23. Vendor offboarding, contract termination, and migration

### 23.1. Every exit needs a disposition plan

Offboarding means ending tool usage **plus** disposing of all transmitted data across active/historical tables, exports, admins, credentials, subprocessors, backups, evidence, and replacement vendors.

### 23.2. Phased exit plan

```mermaid
flowchart TD
    PLAN["Exit decision + authorized scope"]
    FREEZE["Stop new transfers / lock configuration"]
    INVENT["Inventory vendor data and copies"]
    RETURN["Approved return/migration to new target"]
    REVOKE["Revoke integrations and accounts"]
    DELETE["Request disposition and preserve exceptions"]
    VERIFY["Verify live records and vendor assurance"]
    CLOSE["Close or track unresolved historical copies"]
    PLAN --> FREEZE --> INVENT --> RETURN
    RETURN --> REVOKE --> DELETE --> VERIFY --> CLOSE
```

Phases may overlap for business continuity, yet **never forget halting new ingestion**, securing exit artifacts, and closing post-termination obligations.

### 23.3. Dual-run migrations

Running Vendors A and B concurrently doubles copies; secure time-boxed exceptions specifying exact fields, owners, expiries, and cleanup jobs rather than keeping Vendor A alive indefinitely `"for rollback."`

### 23.4. Return and migration exports

Bulk migration exports carry full learner cohorts; apply field minimization, encryption, integrity hashes, strict staff ACLs, verified targets, and tight TTLs — never dump them onto shared drives or CI storage.

### 23.5. Revoking keys != deleting data

Disabling API keys and webhooks blocks future access/ingestion without deleting vendor tables, consumer copies, downloads, or backups. Execute revocation and copy disposition as separate tracked steps with separate evidence.

### 23.6. Subprocessor histories

Outgoing vendors may have forwarded records to hosting/analytics subprocessors. Keep offboarded vendors inside governance inventories until historical copies and assurances close cleanly.

### 23.7. Post-termination contractual duties

Audit, security, billing, or statutory obligations can extend past termination. Restrict access strictly to preservation purposes with clear review/expiry triggers — never falsely claim `"every byte auto-purged at termination"` when valid exceptions hold.

### 23.8. Exit closure reporting

```yaml
vendor_offboarding_result:
  exit_case_ref: VENDOR-EXIT-SYNTH-017
  vendor_ref: LEGACY-ANALYTICS-A
  new_transfer_status: STOPPED_VERIFIED
  credential_access_status: REVOKED_VERIFIED
  approved_data_return: COMPLETED_IN_SCOPE
  active_dataset_disposition: VERIFIED_IN_SCOPE
  backup_expiry_status: ASSURED_BY_CONTRACT_NOT_OBSERVED
  subprocessor_evidence: PARTIAL
  final_state: CLOSED_WITH_OPEN_ASSURANCE_ITEMS
```

Operational closure can proceed while transparently tracking unverified backups or partial subprocessor assurances under assigned owners and due dates.

## 24. Security, monitoring, and audits of data recipients

### 24.1. Security enforces retention boundaries

Retention jobs fail whenever unauthorized pipelines or tokens keep writing records. Restrict upload/append permissions, API scopes, broker access, and ongoing syncs across both source publishers and vendor ingestion. Encryption protects bytes; policies, contracts, and vendor controls restrict lifespan.

### 24.2. Access-control matrix

| Principal | Necessary operation | Forbidden by default |
| --- | --- | --- |
| App notification publisher | Emit approved minimal dispatches | Read entire vendor contact lists |
| Vendor retention adapter | Lookup/delete scoped records | Administer all tenants/products |
| Human investigator | View case-safe evidence | Download whole user datasets |
| Vendor support agent | Technical case metadata | View full raw learner histories |
| Security auditor | Audit events and contract refs | Read raw credentials or private notes |
| Exit/migration worker | Export approved assets | Bypass expiry/historical rules |

Enforce least privilege, scoped tokens/keys, periodic rotation, and access reviews, revoking grants immediately upon role changes or contract exits.

### 24.3. Data in transit and at rest

Enforce TLS/mTLS, storage encryption, key custody, rotation, and ACLs. Yet vendors authorized to decrypt plaintext still pose retention/secondary-use risks enforceable only via policy, contracts, and vendor controls.

### 24.4. Logs, DLP, and query leaks

Reverse proxies, WAFs, and APMs often log URLs/bodies missed by app code. Audit live log sinks, strip emails/scores/tokens from tracing baggage and metrics labels, and ensure DLP alerts store safe refs without cloning raw PII.

### 24.5. Evidence permissions

Evidence ledgers and deletion certificates reveal vendors, subject mappings, security operations, and personal refs. Apply dedicated ACLs, tamper checks, and retention — never drop PDF certificates containing customer email lists into public tickets.

### 24.6. Vendor incident assistance

Vendor breaches or log blackouts degrade retention confidence: immediately scope affected records/regions/subprocessors, protect forensic evidence, pause risky transfers, rotate credentials, and address legal notices without prematurely wiping held forensic artifacts.

### 24.7. Monitoring downstream exports

Users holding export rights inside vendor SaaS tools generate untracked offline files. Correlate access logs, export approvals, egress/DLP telemetry, and inventories while explicitly reporting blind spots.

### 24.8. Contracts alone fail without verification

A `"30-day retention"` clause goes unenforced if tenant admins alter toggles or vendor upgrades reset defaults. Continuously check live tenant configs, API outputs, job receipts, permissions, and alerts.

## 25. Metrics and proving retention effectiveness

### 25.1. Two reporting dimensions

1. **Governance coverage:** How completely are vendors, datasets, policies, contracts, owners, and subprocessors inventoried and reviewed?
2. **Execution coverage:** How reliably do requests run, vendors respond, backups expire, overdue tasks clear, and positive/negative verifications pass?

Having complete DPAs says nothing about whether live deletion jobs actually succeed.

### 25.2. Metrics table

| Metric | Explanation | Limitation |
| --- | --- | --- |
| `approved_vendor_inventory_ratio` | Reviewed vendors / known vendors | Shadow IT can sit outside denominator |
| `vendor_dataflow_mapping_coverage` | Flows carrying classification/purpose refs | Mappings go stale over time |
| `retention_policy_binding_coverage` | Targets bound to current policy versions | Does not confirm vendor runtime |
| `vendor_subprocessor_unknown_count` | Unverified subprocessor chains | Not proof of unauthorized transfer |
| `deletion_requests_pending` | Open unresolved instructions | May reflect valid holds |
| `vendor_ack_latency` | Time until vendor acknowledges | ACK differs from execution |
| `verification_latency` | Time to confirm postconditions | Depends on consistency/method |
| `overdue_target_count` | Targets past SLA deadlines | Requires separating exceptions |
| `partial_cases_count` | Cases with unresolved targets | Not automatically a breach |
| `unverified_backup_copy_count` | Copies lacking backup assurance | Does not prove bytes remain |
| `old_provider_open_items` | Open duties post-offboarding | May carry lawful retention |
| `recreated_deleted_subject_findings` | Sync/replay resurrection detections | Limited by sampling coverage |
| `unauthorized_new_data_fields` | Extra fields emitted by SDK/schema drift | Does not directly measure volume |
| `approved_vendor_training_uses` | Authorized AI secondary uses | Requires live config/contract audits |

### 25.3. Transparent denominators

```text
Known approved third parties: 12
Observed internal-to-vendor data flows: 27
Flows with versioned field contracts: 23
Known subprocessors reviewed: 18
Unobservable/legacy subprocessors: 4
Active disposition targets: 145
Verified in scope: 111
Approved retention exception: 12
Pending/unknown/overdue: 22
Overall assurance: PARTIAL
```

All figures synthetic. Never merge `"verified"` and `"exception"` into `"100% erased,"` and never silently drop unknown vendor flows from counts.

### 25.4. Risk-weighted prioritization

Prioritize vendors handling:

- Raw PII, ID docs, sensitive academic records, or secrets.
- High-volume exports and shared multi-tenant pools.
- Long retention windows, opaque backups, or unmapped subprocessors.
- Irreversible external shares and offline downloads.
- Zero per-subject deletion support.
- Ambiguous AI training or secondary-use settings.
- Prior breach histories or control weaknesses.

Never weigh every vendor identically just because all signed standard agreements.

### 25.5. Continuous reconciliation

Cross-check:

- Internal transfer/outbox logs against known vendor ingestion.
- Source deletions/purpose expiries against live vendor target states.
- Approved field contracts against actual SDK/webhook payloads.
- Live vendor settings against current DPA/terms versions.
- Vendor subprocessor lists against approved recipient sets.

Keep reconciliation queries minimal and protected rather than pulling full bulk exports weekly just to compare rows.

### 25.6. Alerts

Trigger alerts on overdue deletions, repeated 401/403 or exhausted retries, prolonged missing backup assurances, new subprocessors, policy drift, retired vendors still receiving events, raw PII appearing in integration logs, and post-delete subject resurrection.

### 25.7. SLA reporting

Report **request creation, vendor acceptance, execution, verification, and backup expiry** separately. Reporting a bare `"average deletion time"` without start/end definitions misleads compliance stakeholders. Tie metrics to exact scopes and contract versions.

### 25.8. Limitations and unknowns

Inability to audit vendor backups directly or relying on annual attestations are real assurance limits — neither automatic failure nor full certainty. Respond with stronger upstream minimization, tight contract duties, and higher review cadence commensurate with risk.

## 26. Case study A: Notification vendor retains contacts post-closure

### 26.1. Background

Email Vendor A holds contact lists, suppression lists, and delivery logs. Upon account closure, the learning platform nulls `learner_profile.email` and emits `AccountClosed`, yet never calls the vendor's delete endpoint — leaving contacts sitting in legacy campaign lists.

### 26.2. Purposes and data analysis

| Data scope | Initial purpose | Lifecycle questions |
| --- | --- | --- |
| Contact address | Send account messages | Still needed post-account closure? |
| Delivery status | Retries/support/audit | Can metadata replace raw addresses? |
| Suppression entry | Block unwanted messages | Retain minimal hashed/scoped proof or purge? |
| Email body/headers | Render template | What logging/retention runs at vendor? |
| Message retries | Deliver queued alerts | Halted immediately on purpose expiry? |

Suppression entries serve a defensive purpose blocking unlawful emails; blind deletion risks re-emailing unsubscribed users. Understand legal rules, vendor semantics, minimization, and usage restrictions.

### 26.3. Flawed original design

```text
Internal account deletion: SUCCESS
Vendor contact deletion: NOT REQUESTED
Old campaign records: UNKNOWN
Backup retention: UNKNOWN
Case reported to learner: "Everything deleted"
```

This misleads the user — source SQL deletes do not wipe external vendors.

### 26.4. Redesigned architecture

1. Catalog links `learner_ref` <-> tenant-scoped vendor `contactId`.
2. Purpose expiry spawns discrete case targets for contacts, delivery logs, and retry queues.
3. Policy evaluator checks exceptions (e.g., minimal opt-out suppression proofs).
4. Adapter invokes vendor delete API under exact account/dataset/version.
5. Polls job status or queries readback confirming active contact lists exclude the subject.
6. Tracks vendor backup/log assurances separately per contract.
7. Disables future syncs, retries, and campaigns targeting that subject.
8. Reports `PARTIAL`/`VERIFIED` strictly per scope without overpromising.

### 26.5. Minimal event payload

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "VendorContactDispositionRequested",
  "caseRef": "CASE-SYNTH-017",
  "targetRef": "VENDOR-CONTACT-SYNTH-017",
  "scopeRef": "ACCOUNT_NOTIFICATION_CONTACT",
  "policyVersionRef": "third-party-retention-v4"
}
```

Keep raw emails off shared topics; authorized adapters resolve vendor IDs locally using credentials stored in protected secret vaults.

### 26.6. Verification

- Active contact list no longer returns the record in tested scope.
- Scheduled jobs and retries stop sending.
- Vendor logs and backup policies carry separate tracked evidence per capability.
- Internal syncs do not re-upload deleted contacts.
- Suppression/exceptions log exact rationale, expiry, and owners.
- Zero raw addresses leak into retention ledgers or logs.

### 26.7. Negative tests

Confirm deleting Learner A in Tenant A spares Tenant B; verify nightly syncs cannot resurrect A; keep HTTP 202 out of `VERIFIED`; fail 404 tests using wrong credentials; confirm repeated `commandRef` calls stay idempotent; verify holds pause only matching targets.

### 26.8. Lesson

**Source contact erasure never wipes vendor contact lists or retry queues** — while indiscriminate wiping risks destroying valid suppression/security duties. Model retention per **purpose, field, and vendor store**.

## 27. Case study B: Assessment vendor retains grades and certificates post-contract

### 27.1. Background

An assessment vendor ingests `learner_ref`, answer scripts, rubrics, and grades; a certificate partner handles claims, PDFs, and verification APIs. Switching to a new grading vendor, the migration team exported one gradebook and revoked old API keys.

### 27.2. Residual risks

- Legacy vendor retains raw submissions, attachments, and exports.
- Old certificate verification APIs stay live or issued PDFs circulate offline.
- Subprocessor backups hold full old databases.
- Support tickets retain submission excerpts.
- SSO disabled yet vendor admin workspaces remain open.
- Stale webhook retry queues still push grade events.

### 27.3. Data categories and duties

`learner_ref` links subjects; `answer_script` and `score` constitute academic records; `certificate_doc` carries identities; vendor audits hold separate purposes. Weigh retention needs for grade appeals, academic integrity, and legal duties carefully — neither wipe required records rashly nor keep everything `"just in case."`

### 27.4. Offboarding plan

```yaml
assessment_vendor_exit:
  exit_case_ref: EXIT-SYNTH-ASSESSMENT-017
  old_vendor_ref: GRADING-VENDOR-A
  new_vendor_ref: GRADING-VENDOR-B
  transfer_scope_ref: APPROVED_GRADE_MIGRATION-v2
  source_contract_ref: assessment-contract-v3
  activities:
    - STOP_OLD_NEW_INGESTION
    - EXPORT_APPROVED_FIELDS
    - VERIFY_MIGRATION_INTEGRITY
    - REVOKE_INTEGRATIONS
    - ISSUE_SCOPED_DISPOSITION_REQUESTS
    - REVIEW_ARCHIVAL_EXCEPTIONS
    - VERIFY_VENDOR_AND_BACKUP_ASSURANCE
  pending_approvals:
    - ACADEMIC_RECORD_RETENTION
    - CERTIFICATE_VERIFICATION_CONTINUITY
```

Illustrative planning blueprint only.

### 27.5. Never sacrifice integrity

During grade migrations, verify exact learner, tenant, course, regrade version, certificate state, and open appeals. Never apply destructive randomization to live business records — run testing strictly on synthetic fixtures.

### 27.6. Exit evidence

```text
Old vendor new ingestion: STOPPED_VERIFIED
Approved migration data: VERIFIED_FOR_SCHEMA_AND_COUNTS
Old raw submission live store: VENDOR_EXECUTION_CONFIRMED
Certificate records: RETAINED_WITH_APPROVED_PURPOSE
Backup copies: CONTRACT_ASSURANCE_ONLY
Support ticket attachments: VERIFY_PENDING
Overall: PARTIAL / OPEN_ITEMS
```

Do not report `"all erased"` while valid certificate records stay retained or support attachments await review. Downloaded offline PDFs carry documented limitations.

### 27.7. Negative tests

Confirm old API keys fail yet authorized staff still access preserved appeal archives safely; verify new vendor omits unrelated support/ID fields; verify replayed old webhooks cannot recreate grade records; verify multi-tenant IDs never collide; verify staging migration dumps expire and clean up cleanly.

### 27.8. Lesson

**Offboarding must preserve obligated data accurately while cutting live sharing and disposing of legacy copies.** Revoking API keys is an access control — not finished retention work.

## 28. Case study C: Analytics/AI vendors and risks with unerasable derived data

### 28.1. Background

A platform ships `learner_hash`, `course_id`, `submitted_at`, and `support_summary` to an analytics SaaS, plus embeddings of support notes to an AI/vector provider. A learner opts out of optional analytics. The platform stops sending new events yet has no idea whether derived features, training tests, vector indexes, CSV exports, and logs were handled.

### 28.2. Initial flaws

`learner_hash` remains linkable; rare `course_id` + timestamps re-identify learners; vector summaries embed raw PII; aggregate charts hide raw upstream rows. Meanwhile, the AI vendor's live prompt-retention and training terms were never reviewed for the running product tier.

### 28.3. Pre-transfer redesign

- Disable optional tracking immediately upon opt-out/purpose expiry.
- Aggregate vetted metrics at source whenever sufficient.
- Strip raw support notes from analytics feeds.
- Minimize RAG corpora, prompt fields, prompt logs, and tool outputs.
- Maintain lineage: `source -> event/token -> feature store -> vector chunks -> outputs`.
- Audit secondary-use/training toggles per running service/contract version.

### 28.4. Retention workflow

```mermaid
flowchart LR
    TRIGGER["Analytics purpose ended"]
    STOP["Stop future event capture"]
    RAW["Vendor raw event disposition"]
    FEAT["Derived features / reports"]
    VECT["Vector chunks and index"]
    LOGS["Prompts, outputs and logs review"]
    BACK["Backup / model limitation assessment"]
    EVI["Per-target evidence + open gaps"]
    TRIGGER --> STOP
    STOP --> RAW --> EVI
    STOP --> FEAT --> EVI
    STOP --> VECT --> EVI
    STOP --> LOGS --> EVI
    STOP --> BACK --> EVI
```

### 28.5. Models differ from row stores

If data already influenced trained model weights, evaluate unlearning limits honestly. Never promise model weights forgot an individual merely because a vector row vanished — document constraints, disable future training reuse, and evaluate retraining/unlearning if feasible.

### 28.6. Evidence matrix

| Target | Available evidence | Limitations |
| --- | --- | --- |
| Raw analytics events | API delete job + scoped readback | May omit cold archive copies |
| Feature store | Lookup by versioned feature keys | Offline training snapshots may linger |
| Vector index | Chunk count / readback checks | Does not touch model weights |
| Prompts/logs | Vendor attestations/settings | Rarely per-prompt customer visibility |
| Training experiments | Product/contract-specific capabilities | Cannot guarantee complete unlearning |
| Backups | Vendor lifecycle assurances | Zero direct physical inspection |

### 28.7. Negative tests

Opted-out users emit zero fresh events; nightly jobs do not resurrect; unknown versions fail closed; synthetic canary notes stay absent from partner indexes; accepted deletion jobs stay distinct from verified; backup/model gaps appear openly in reports.

### 28.8. Lesson

**Third-party retention for analytics/AI spans raw inputs, outputs, features, vectors, logs, and regeneration loops** — far beyond profile tables — and model weights demand honest statements of verification limits.

## 29. Incident response for vendor over-retention or purpose misuse

### 29.1. Warning signals

- Vendor still returns personal data after reported deletion completion.
- Upgraded SDK silently ships emails or device IDs beyond approved field contracts.
- Offboarded provider still receives webhooks post-termination.
- New subprocessor added without contractual review.
- AI vendor logs prompts or trains under terms outside approved purposes.
- Backup restore revives deleted subjects.
- Vendor admin/export account bulk-downloads records out of purpose.
- Expired deletion API credentials cause SLA backlogs.
- Live vendor settings drift out of sync with DPA/retention policies.

Not every signal confirms statutory violation or unauthorized disclosure — assess exact scope, evidence, roles, and duties carefully.

### 29.2. Workflow

```mermaid
flowchart TD
    DET["Detect possible retention violation"]
    SC["Scope vendor, contracts, data classes, tenants"]
    CON["Contain new transfers / revoke unsafe access"]
    EVI["Preserve protected minimum evidence"]
    MAP["Trace recipients/subprocessors/logs/backups"]
    RES["Evaluate confirmed vs possible effects"]
    FIX["Repair policy, API, retention configs, vendor workflow"]
    TEST["Retest actual postconditions"]
    OBL["Evaluate contractual/legal notification and holds"]
    CLOSE["Close or track open scope/assurance gaps"]
    DET --> SC --> CON --> EVI --> MAP --> RES --> FIX --> TEST --> OBL --> CLOSE
```

Containment runs alongside evidence preservation: stop ongoing overcollection immediately without wiping forensic proof under valid holds.

### 29.3. Credential compromise

When vendor API tokens leak into logs, rotate/revoke per incident runbooks and trace exact scope and observed usage without pasting tokens into chats/emails. Remember revoking tokens never purges vendor datasets created earlier.

### 29.4. Vendor unavailability

During vendor outages blocking deletions, hold targets at `RETRY_PENDING` / `OVERDUE` / `UNKNOWN`, pause risky upstream transfers, escalate via vendor contacts, and track SLA windows rather than falsely marking `"completed"` on queue enqueue.

### 29.5. Third-party breaches

When vendors announce breaches, separate data originally transmitted, data plausibly still retained, confirmed impacted scope, subprocessors, access/export logs, blind spots, and notification duties. Protect evidence securely rather than asking vendors to ship raw customer files across public tickets for `"verification."`

### 29.6. Historical data

Fixing retention configs today leaves historical backups and exports intact. Trace versioned assets, legacy DPAs, recipients, and historical copies active during the incident window rather than auditing only today's settings.

### 29.7. Legal and contractual reviews

Reporting duties, statutory deadlines, legal holds, subject rights, and controller/processor obligations vary by jurisdiction and contract. Security/privacy/legal owners determine scope and timelines without hardcoding arbitrary universal deadlines.

### 29.8. Accurate incident closure

An incident can conclude technical fixes while leaving monitored assurance items open:

```text
confirmed finding: vendor contact active after deletion due
containment: new transfers disabled
live data remediation: VERIFIED_IN_SCOPE
backup assurance: VENDOR_ATTESTATION_ONLY
subprocessor evidence: PARTIAL
legal review: COMPLETED_FOR_THIS_CASE
remaining action: review on stated due date
```

Never turn `PARTIAL` into `ALL_COPIES_PURGED` just to make executive dashboards green.

## 30. Third-party retention acceptance testing matrix

### 30.1. Inventory, purpose, and contracts

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Vendor inventory | Approved vendors cataloged | Owners, roles, and purposes recorded |
| Shadow vendor | Unapproved file share spotted | Trigger incident triage; mark catalog incomplete |
| Purpose mismatch | Analytics vendor receives support note | Reject and contain |
| Field projection | Notification payload carries grade | Contract test fails |
| Unknown field | SDK adds `deviceId` | `REVIEW_REQUIRED` |
| New subprocessor | Vendor notice updates list | Impact/region/purpose review |
| Vendor role shift | New independent-use clause | Legal/privacy reassessment |
| DPA version drift | Terms updated silently | Re-review live configs vs contract |
| Residency change | Vendor shifts region | Transfer/security review triggered |
| Retention unsupported | Vendor lacks per-subject delete | Block/mitigate under authority |
| Training defaults | AI feature enables secondary use | Verify approved terms/settings |
| Contract terminated | New calls still transmit data | Halt immediately; incident opened |
| Offboarded vendors | Historical dataset persists | Open disposition tracked |

### 30.2. Policies, clocks, triggers, and holds

| Test | Input | Expected outcome |
| --- | --- | --- |
| Purpose ended | Notification delivered | Accurate policy decision |
| Original vs retry timestamp | Event redelivered | Retention clock does not reset |
| Delayed ingestion | Old event arrives late | Late-event policy applies |
| Missing trigger | Absent `caseClosedAt` | `REVIEW_REQUIRED`, no arbitrary date |
| Timezone boundaries | DST / calendar cutovers | Deterministic cutoff |
| Leap-day rule | Calendar-based durations | Exact expected due date |
| Legal hold | Hold active | Disposition pauses strictly in scope |
| Hold release | Hold lifted | Re-evaluate policy cleanly |
| Overlapping rules | Same field across 2 purposes | Clean precedence/segregation |
| Policy v1 -> v2 | Legacy records exist | Effective-version rule honored |
| Exception expiry | Migration hold ends | Escalate and trigger disposition |
| Ambiguous basis | Unclear preservation rule | Review instead of blind wipe/keep |
| Wrong trigger | Contract end vs event timestamp | Correction flagged |

### 30.3. Orchestration and vendor APIs

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Lacks authority | Unprivileged caller requests vendor delete | Denied and audited |
| Wrong tenant mapping | Tenant A resolves Tenant B vendor ID | Cross-tenant deletion blocked |
| Stale target | Contract/policy version shifted | Reject and re-evaluate |
| Hold race | Hold placed between claim and dispatch | Pre-dispatch recheck blocks |
| Concurrent schedulers | Two workers race on same target | Safe claiming; no duplicates |
| Outbox rollback | Case creation fails mid-tx | Zero orphan commands published |
| Duplicate command | Same `commandRef` sent twice | Idempotent target behavior |
| 202 accepted | Vendor async job started | Not marked verified yet |
| 204 no content | Ambiguous endpoint behavior | Apply contract-verified semantics |
| 404 bad credentials | Readback fails from auth issue | Must not count as verified |
| Rate limit 429 | Burst targets hit quota | Backoff + SLA deadline tracking |
| 401/403 | Invalid credential | Escalate without retry storms |
| Network timeout | Ambiguous outcome | Reconcile before unsafe retry |
| Vendor job failed | Explicit failure reported | `RETRY`/`PARTIAL`, never success |
| Vendor account closed | APIs offline | Execute contractual offboarding path |
| Policy service down | Unreachable authority | Fail safe |
| Retry after hold | Hold state flipped | Revalidate cleanly |

### 30.4. Verification and evidence

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Read-after-delete | Valid tenant, ID, and scope | Non-retrievable in tested scope |
| Wrong-scope verifier | Queried wrong region | `UNKNOWN`, never `PASS` |
| Eventual consistency | Search index propagation lag | Re-verify post consistency window |
| Vendor attestation | Zero backup inspection APIs | `ASSURED_BY_ATTESTATION`, not physical proof |
| Partial disposition | Contact wiped, logs remain | `PARTIAL`/documented exception |
| Unknown backups | Vendor silent on backups | `UNKNOWN_BACKUP_COVERAGE` |
| Subprocessor reply | A claims B purged | Record evidence tier and limits |
| PII in audit | Email logged inside retention ledger | Test fails |
| Evidence replay | Reusing old certificate across cases | Reject scope mismatch |
| Manual `"done"` flag | Operator overrides lacking proof | Restricted/approved workflow enforced |
| Approved exception | Held data preserved | Explicit exception state |
| Aggregate reporting | Pending target remains | Overall not marked deleted |

### 30.5. Downstream copies and lifecycle

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Scheduled sync | Deleted user re-uploaded | Ingestion gate blocks |
| Kafka replay | Old event re-emits | Tombstone/ledger blocks resurrection |
| Read replicas | Async vendor delete propagation | Verify convergence |
| Search index | Raw record gone, index still matches | Execute downstream disposition |
| Immutable backup | Stale snapshot restored | Reapply deletion ledger pre-serving |
| Object versions | Deleted current key only | Track prior versions |
| Signed link | URL revoked | Do not claim offline downloads erased |
| Shared drive CSV | Stale export exists | Inventory and recipient follow-up |
| Vendor logs | Raw emails inside proxy logs | Enforce separate log retention |
| Subprocessors | Old storage buckets survive | Track contractual assurance |
| Offboarding | Stale webhook stays wired | Disable and negative-test |
| Migration temp file | Full gradebook staging dump | Strict TTL, cleanup, restricted ACL |
| AI feature store | Input deleted | Audit feature/embedding lineage |
| Model weights | Vendor claims unlearning done | Record capability/evidence bounds |

### 30.6. Positive test cases

Controls preserve valid operations:

- Authorized vendors receive minimal events and send notifications reliably.
- Grading vendors preserve appeal evidence under active scope without marketing reuse.
- Contacts purge cleanly after purpose expiry when zero retention grounds survive.
- Idempotent retries avoid conflicting audit states.
- Scoped read-after-delete confirms record absence cleanly.
- Vetted aggregate partner reports preserve utility and privacy.
- Offboarding migrates legitimate data intact while halting legacy ingress.

### 30.7. Synthetic test fixtures

```yaml
retention_integration_fixture:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  vendors:
    - fake-notification-provider
    - fake-assessment-provider
    - fake-analytics-provider
  scenarios:
    - purpose_expired
    - active_hold
    - vendor_202_async
    - wrong_tenant_404
    - retry_429
    - backup_unknown
    - subject_resurrected_by_sync
    - vendor_offboarding
    - policy_version_changed
  forbid_real_personal_data: true
```

Never test end-to-end deletion with real users or live credentials. When targeting vendor sandboxes, confirm synthetics stay isolated from production and check sandbox retention rules.

### 30.8. Test status taxonomy

```text
PASS: expected postcondition observed in the tested scope
FAIL: incorrect retention/access behavior observed
UNKNOWN: vendor/store/scope cannot be verified
REVIEW_REQUIRED: contract/authority/exception unresolved
NOT_APPLICABLE: scoped out with documented reason
```

Never fudge `UNKNOWN` into `PASS` or `FAIL` arbitrarily — assign owners and follow-ups for every gap.

## 31. Common misconceptions

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| "Source DB deleted -> vendor deleted too." | Copies, queues, and logs are decoupled | Map third-party lineage and disposition |
| "SaaS vendors bear full responsibility alone." | Roles/laws/contracts depend on purpose | Define RACI + DPA + capabilities |
| "Every vendor is a processor." | Some act as independent/joint controllers | Assess roles per activity |
| "One DPA covers every purpose." | Terms, roles, and categories shift | Versioned purpose-specific reviews |
| "Signing a DPA proves runtime enforcement." | Contracts differ from live configs | Verify APIs, settings, and outputs |
| "Vendor confirmation email equals physical purge." | Attestations carry narrow scope/limits | Record exact evidence type |
| "HTTP 202 means deleted." | Means only async job queued | Poll and verify postconditions |
| "HTTP 404 means deleted." | Could signal wrong ID, scope, or auth | Validate identity and retrievability |
| "Absent via API means zero backups." | Hidden snapshots and replicas persist | Track backup assurance independently |
| "Primary file delete removes all object versions." | Versioning, replicas, and exports survive | Verify per target |
| "Revoking signed URLs deletes files." | Access revocation != copy erasure | Track offline/downloaded copies |
| "Contract expiry deletes everything instantly." | Valid post-term obligations may apply | Run structured exit plans + exceptions |
| "Returning data proves vendor purged theirs." | Return spawns a copy; vendor may retain | Separate return and deletion verification |
| "Subprocessors automatically cascade deletes." | Chains, contracts, and APIs vary | Enforce flow-down terms + evidence |
| "Today's subprocessor webpage covers history." | Former processors keep old copies | Maintain versioned historical registers |
| "Approved storage region equals compliant retention." | Residency never caps duration | Track locations, TTLs, and access separately |
| "Omitting email guarantees anonymity." | Stable IDs, QIs, and embeddings link back | Perform context/risk reviews |
| "SHA-256 of emails makes data public." | Vulnerable to dictionary/linkage attacks | Apply keyed HMAC/token governance |
| "Aggregates are always safe." | Small cells and overlap re-identify | Run disclosure reviews |
| "AI vendors train on every prompt." | Policies vary by tier/contract/config | Check live contract and account settings |
| "AI vendors never train." | Cannot generalize blindly across tiers | Verify exact SKU/terms |
| "Deleting prompts makes models forget 100%." | Model weights differ from DB rows | Document unlearning capabilities/limits |
| "Float[] vectors aren't personal data." | Encode semantic/linkable meaning | Classify and govern derived vectors |
| "SDKs collect only fields we pass explicitly." | Auto-capture may collect devices/traces | Inspect real outbound network traffic |
| "Partner holds only dashboard aggregates." | Raw upstream events power charts | Inventory underlying stores |
| "Retention is one fixed TTL everywhere." | Purposes and laws dictate varying rules | Maintain category/trigger matrices |
| "Clocks anchored to `updated_at` always work." | Retries and updates shift `updated_at` | Anchor to explicit event/purpose triggers |
| "Retries reset retention timers." | Extends lifetime endlessly | Preserve original triggers |
| "Purpose expiry wipes mandatory audits." | Audit duties often follow separate rules | Define minimal grounded exceptions |
| "Legal hold permits marketing reuse." | Holds allow preservation only | Segregate preservation from active use |
| "Blanket holds can stay forever." | Over-retains unrelated cohorts | Scope holds and schedule reviews |
| "Opaque `SubjectRef` isn't sensitive." | Still linkable via mapping tables | Lock down ledgers and catalogs |
| "Emails make convenient deletion queue keys." | Spreads raw PII across queues/logs | Resolve protected tokens inside adapters |
| "Holding a delete API role is sufficient." | Wrong tenant/account wipe risks | Verify mappings, scopes, negative tests |
| "Deletion jobs always execute exactly once." | Networks, retries, and crashes interfere | Enforce idempotency and reconciliation |
| "Queue enqueue equals vendor receipt." | Transport failures and delays happen | Separate timestamps and stages |
| "DB transactions make vendor API calls atomic." | External APIs sit outside DB transactions | Use outboxes + eventual consistency |
| "SQL `SKIP LOCKED` solves every race." | Holds/policies mutate outside local txs | Revalidate right before dispatch |
| "Missing search result proves total erasure." | Scope/replica/backup limits hide copies | Record partial evidence honestly |
| "Vendor silent past SLA means completed." | Unresolved gaps sit `UNKNOWN`/`OVERDUE` | Escalate; never auto-PASS |
| "Wipe everything matching `subjectRef` blindly." | Multi-subject records and holds collide | Apply scoped decisions and accuracy |
| "Deleting old grades is always good." | Destroys appeal/integrity records | Match authentic retention duties |
| "Disabling webhooks completes offboarding." | Historical datasets stay at vendor | Execute full exit disposition |
| "Retired vendor equals zero copies." | Backups, logs, exports, subprocessors linger | Retain historical tracking |
| "CI unit mocks prove live vendor deletion." | Fails to test real vendor semantics/copies | Run sandbox integration + assurance reviews |
| "Vendor audit report proves per-record erasure." | Audits sample controls over periods | Match exact evidence tier |
| "Zero overdue targets means 100% compliance." | Unknown vendors and blind spots hide gaps | Track full denominators and risks |
| "Zero DLP alerts means zero shadow sharing." | Detectors miss encrypted/offline channels | Pair inventories with process governance |
| "Every data subject request wipes everything." | Rights, identities, and exceptions vary | Execute case-specific lawful decisions |
| "Log full emails to prove we deleted them." | Spawns fresh PII copies in audit logs | Use safe refs and scoped attestations |
| "Wipe all evidence on vendor incident." | Breaches demand preservation holds | Contain and retain minimum forensics |
| "Contract v1 approval carries over to v2." | Terms, flows, and features changed | Enforce version-bound reviews |

## 32. Frequently asked questions

**Q1. How does third-party retention differ from internal retention?** Internal retention governs organization-run systems; third-party retention adds vendor duties, contracts, processor/subprocessor chains, partial visibility, external APIs/copies, and remote verification.

**Q2. Is a vendor always a processor?** No. Roles hinge on processing purposes/means, contracts, and law; one company can hold differing roles across distinct workflows.

**Q3. Does a DPA prove all data was deleted?** No. A DPA provides legal governance; operational proof requires APIs, workflows, attestations, and scoped verification.

**Q4. What is a retention trigger?** The milestone starting a retention timer — e.g., purpose completion, record creation, or contract termination under policy.

**Q5. Is "retain 30 days" a complete policy?** No; specify data scope, start trigger, disposition action, exceptions, verification, and vendor capabilities. Numbers without context remain illustrative.

**Q6. Does deleting our source DB purge vendor data?** Never automatically, unless wired workflows notify/coordinate and the vendor executes within exact scope.

**Q7. What does HTTP 202 from a delete endpoint mean?** Usually queued/accepted for processing — not proven execution or verification; inspect the exact API contract.

**Q8. Does HTTP 204 confirm all copies are purged?** No. HTTP codes reflect endpoint semantics only; evaluate backups, logs, and subprocessors independently.

**Q9. If a vendor API returns 404, was the record deleted?** Could stem from wrong account, tenant, permissions, or ID. Verify scope, credentials, mappings, and expected state.

**Q10. Must vendor backups be wiped immediately per record?** Depends on technical feasibility, policies, laws/contracts, and backup cycles. Enforce access restrictions, expiry tracking, and restore reconciliation — never claim physical purge unproven.

**Q11. What if a vendor lacks per-user deletion?** Re-evaluate vendor suitability, minimize data upfront, explore alternate designs/vendors, review contracts/legal bases, and never fake completion by skipping it.

**Q12. What is a subprocessor?** A downstream provider engaged by a processor along the processing chain; duties and notifications depend on roles, laws, and contracts.

**Q13. Can organizations inspect subprocessor physical disks directly?** Rarely; rely on scoped assurance reports, audits, and contracts while documenting limits and tightening upstream controls for high-risk data.

**Q14. Is a vendor deletion certificate sufficient?** It is one evidence type requiring checks for scope, authority, categories, dates, assumptions, and excluded copies — not forensic disk proof.

**Q15. Must an independent controller obey every sender delete order?** Not automatically; independent statutory roles and obligations apply. Never promise deletions outside your legal authority.

**Q16. What is a hold?** A grounded preservation exception bounded by scope and review that never unlocks unrelated commercial processing.

**Q17. How do we handle one record serving multiple purposes?** Map all purposes/categories and obligations, segregate fields/records/archives where feasible, or apply clear policy precedence alongside strict access restrictions.

**Q18. Does consent withdrawal always erase all vendor data?** Cannot generalize; check purposes, lawful bases, exceptions, and applicable rights — while stopping processing for the withdrawn purpose.

**Q19. Should retries reset retention clocks?** Not by default; anchor to valid triggers so retries never stretch retention indefinitely.

**Q20. Does storing timestamps in UTC solve deadline math?** It normalizes storage, yet policies must still define calendar vs business days, legal timezone boundaries, and leap/DST edge cases.

**Q21. Should deletion commands carry raw email addresses?** Minimize aggressively; queue safe subject/target refs and resolve emails inside trusted adapters only when vendor APIs mandate it.

**Q22. Are opaque IDs anonymous?** No, if mappable back to individuals; protect them as linkable references.

**Q23. What can vendor analytics SDKs collect?** Depending on configs/products: device IDs, IPs, events, and custom attributes. Audit live network traffic rather than reading marketing docs alone.

**Q24. Can aggregates live longer than raw records?** Often yes once vetted by disclosure assessments and contracts/purposes — never publish blindly just because values are counts.

**Q25. Does hashing emails waive retention/rights?** No. Dictionary and cross-system linkage risks keep them in scope.

**Q26. Does deleting an API prompt purge AI model weights?** Never assume so; training/unlearning differs from row deletion and demands capability/terms verification.

**Q27. Do all AI vendors train on inputs?** No; policies vary by SKU, contract, config, and version. Verify live account options.

**Q28. Do vector embeddings require retention lifecycles?** Typically yes due to linkability and inference risk; manage `source -> chunk -> index` lineage cleanly.

**Q29. If we only look at dashboards, does the vendor still store raw rows?** Frequently yes; trace upstream ingestion flows rather than judging by UI charts.

**Q30. Does revoking API keys finish offboarding?** No. Stop new ingestion, export/migrate cleanly, dispose of historical data, and verify assurances.

**Q31. Can we leave data with an old vendor "just in case for rollback"?** Only under explicit time-boxed authority, strict access controls, and scheduled disposal — never indefinitely.

**Q32. Can vendor backup restores resurrect deleted records?** Yes unless reconciled against deletion ledgers/tombstones; demand restore guards aligned with vendor capabilities.

**Q33. Should evidence ledgers store raw emails?** Store safe refs, scopes, outcomes, and policy/contract versions; keep any mandatory direct-ID mappings inside strictly governed vaults.

**Q34. How should unresponsive vendors be flagged?** Mark `UNKNOWN`/`OVERDUE`/`ESCALATION`, never `PASS`; assign owners and follow-ups.

**Q35. Is exactly-once deletion delivery guaranteed?** No across queues and external APIs; build idempotency, durable state tracking, and reconciliation.

**Q36. How do we avoid deleting the wrong tenant's data?** Bind verified actor/resource/tenant mappings, versioned vendor IDs, strict authorization, negative tests, and pre-dispatch rechecks.

**Q37. Why recheck legal holds immediately before dispatch?** Holds or policies change between queuing and execution; stale scheduling decisions must not trigger improper wipes.

**Q38. Why track outcomes per target instead of per case?** One request spans multiple vendors/stores/copies moving at different speeds; global `"done"` masks open gaps.

**Q39. What does a clean read-after-delete check actually prove?** That the tested record is unretrievable via that exact query, identity, scope, and timestamp — not physical purge across all backups.

**Q40. How do vendor attestations differ from customer verification?** Attestations are vendor assurances within stated bounds; customer verification rests on direct authorized observation. Label evidence accurately.

**Q41. Does an `UNKNOWN` subprocessor prove a breach?** Not automatically; it marks a governance gap demanding review and risk mitigation without assuming disclosure.

**Q42. How should Shadow IT be handled?** Combine discovery, DLP, procurement, and governance to halt unapproved flows, scope existing copies/incidents, and catalog valid needs.

**Q43. Must we purge every delivery log immediately?** Distinguish raw payloads, security/transaction evidence, statutory duties, and minimal metadata per purpose/law/contract.

**Q44. What comes first when a vendor reports a breach?** Contain active transfers/access, scope affected data/regions/subprocessors, preserve minimal forensic evidence, assess statutory notices, and fix root causes.

**Q45. Do new contracts apply retroactively to historical records?** Never by default; establish explicit policy-version effective rules and legal/contract sign-off.

**Q46. Do green retention KPIs prove compliance?** Not without honest denominators, coverage of unknown vendors, audit scope, and live execution verification.

**Q47. How should we test vendor deletion safely?** Use synthetic records, authorized API calls, async polling, scoped readbacks, and honest limitation notes — never casual production PII.

**Q48. Should every vendor share one universal retention period?** No when categories, purposes, and regulations differ; maintain granular matrices and explicit triggers.

**Q49. What should we communicate to data subjects?** Follow applicable rights/contracts/laws transparently without overclaiming erasure beyond evidence or leaking others' data.

**Q50. What is the first practical step?** Inventory vendors, data flows, roles, and purposes; cut unnecessary fields pre-transfer; establish contract/retention matrices; and verify deletion capabilities before production launch.

## 33. Topic-based practice exercises

Assume a learning platform running Spring Boot/PostgreSQL, Kafka events, Email Provider A, Assessment Vendor B, Analytics SaaS C, AI Provider D, and cloud storage/subprocessors. Use **exclusively synthetic data and approved sandboxes**; never run destructive production calls unapproved.

### 33.1. Roles, purposes, and inventory

1. Distinguish processor, subprocessor, and independent controller across concrete processing operations.
2. Build a vendor inventory linking purposes, recipients, roles, and contract versions.
3. Diagram dataflows from learner profiles through the email vendor to backups.
4. Strip superfluous fields from notification payloads.
5. Classify grades, answer scripts, and certificate PDFs.
6. Assess whether raw support free-text should reach the AI provider.
7. Model a chain A -> B -> C preserving historical copies.
8. Explain why retention spans far beyond contract expiry.
9. List likely shadow sharing channels outside approved SaaS tools.
10. Design verification checks catching SDK auto-collection of IPs/device IDs.
11. Analyze a scenario where a vendor acts as independent controller for one secondary purpose.
12. Map lineage for `learner_ref -> event_token -> feature_vector`.
13. Contrast active datasets, logs, backups, exports, and offline copies.
14. Describe how a residency-compliant vendor can still violate retention limits.
15. Design an inventory schema marking unobservable vendor stores `UNKNOWN`.

### 33.2. Retention rules and contracts

16. Build a retention matrix covering contacts, delivery logs, grades, and certificates.
17. Contrast event timestamps, ingestion timestamps, and purpose completions.
18. Compute deadlines across timezone and calendar-day cutoffs under illustrative policies.
19. Simulate event retries verifying TTLs never reset improperly.
20. Draft review steps when vendor minimum retention exceeds business policy.
21. Build a DPA review checklist covering deletion, return, subprocessors, and backups.
22. Formulate vendor questions probing data inside security logs and helpdesk tickets.
23. Contrast legal holds with secondary-use permissions.
24. Scope a legal hold strictly to one grade appeal without freezing all learners.
25. Design a hold-release workflow that re-evaluates active retention policies.
26. Explain why one subject's request must not wipe unrelated co-mentioned people.
27. Specify ingestion-gate cutoffs stopping fresh writes upon purpose expiry.
28. Explain why DPA v1 approval does not cover new AI Feature v2.
29. Build a vendor capability matrix handling absent per-record delete APIs.
30. Design graceful vendor offboarding combining migration integrity and copy disposition.

### 33.3. Technical orchestration

31. Design `caseRef` and vendor-scoped `targetRef` formats omitting raw emails.
32. Diagram a state machine spanning `READY`, `HOLD`, `DISPATCHED`, `ACK`, `VERIFY`, and `PARTIAL`.
33. Author SQL DDL for retention cases, targets, evidence, and outboxes.
34. Write SQL queries selecting due targets while explaining hold-race risks.
35. Explain how `FOR UPDATE SKIP LOCKED` coordinates workers without guaranteeing exactly-once API calls.
36. Design a Java `VendorRetentionAdapter` interface emitting clear disposition stages.
37. Inject `Clock` into a retention scheduler for deterministic boundary tests.
38. Simulate HTTP 202 async responses plus failed polling jobs.
39. Simulate HTTP 404 caused by invalid credentials, ensuring the verifier never marks `PASS`.
40. Simulate HTTP 429 rate limits with backoff and overdue escalations.
41. Design `idempotencyKey`/case-target keys preventing duplicate retry damage.
42. Demonstrate catching a late legal hold inserted between claiming and dispatching.
43. Write tests catching cross-tenant vendor ID collisions.
44. Design audit log events excluding raw subject payloads.
45. Propose verification strategies for vendors lacking readback APIs.

### 33.4. Copies, AI, and incident response

46. Diagram DR restore flows blocking deleted contact resurrection.
47. Contrast direct read-after-delete verification against vendor backup attestations.
48. Audit Subprocessor B copies remaining after Vendor A reports deletion.
49. Design TTL and cleanup workflows for migration staging exports.
50. Critique cryptographic erasure when datasets share keys.
51. Assess re-identification risks in analytics feeds carrying hashed emails.
52. Draft disclosure rules handling single-person cohort cells.
53. Enumerate every store capable of holding AI prompts, outputs, chunks, and embeddings.
54. Explain model weight unlearning limits following prompt deletion.
55. Build verification checks for AI vendor training/secondary-use settings.
56. Simulate a notification integration leaking bearer tokens into support logs.
57. Author an incident summary separating confirmed vs plausible exposure.
58. Assess residual risk on offline partner CSV downloads.
59. Build KPI formulas keeping unknown subprocessors and overdue targets in explicit denominators.
60. Report honestly when live vendor stores verify cleanly while backups stay `UNKNOWN`.

### 33.5. Scenario analysis exercises

**Scenario 1:** Email vendor returns HTTP 204 for contact deletion yet keeps the address on its suppression list. Identify remaining data, preservation purpose, contract/API semantics, verification path, and whether this signals a bug or documented necessity.

**Scenario 2:** An assessment vendor asks to retain raw answer scripts indefinitely to improve its grading models. Evaluate purpose limitation, legal/contract basis, minimization, roles, approvals, and synthetic/aggregate alternatives.

**Scenario 3:** An analytics SaaS supports tenant-wide deletion only, lacking single-learner deletes. Design pre-transfer protections, rights-request handling, vendor-capability mitigations, and honest requester communication.

**Scenario 4:** An offboarded provider's API key was revoked, yet a Kafka replay job replays events after an account re-enable. Design source ingestion gates, event epochs, tombstones, contract termination enforcement, and negative tests.

**Scenario 5:** A vendor confirms scheduled backup expiry yet refuses per-object proof. Classify the assurance tier, residual risks, compensating controls, and claims you must never assert.

### 33.6. Evaluation criteria

Solutions pass when they demonstrate:

- Clear parties, processing roles, purposes, and data categories.
- Explicit start triggers, expiries, exceptions, and verification rules.
- Clear boundaries between active processing, backups/logs, return exports, and vendor exits.
- Minimal commands/events/audits excluding raw PII unless strictly essential.
- Authoritative identity/tenant/policy-version/hold rechecks and idempotency.
- Honest assessment of subprocessors and hidden copies scoped to evidence.
- Verification covering both unauthorized paths and business continuity.
- Honest `VERIFIED`/`PARTIAL`/`UNKNOWN` reporting without turning ACKs into physical purges.
- Zero unlawful destruction of held records or silent resurrection of deleted subjects.

## 34. Comprehensive mini-lab: coordinating retention across three vendors

### 34.1. Objective

Build a sandbox simulation containing the learning platform, three mock vendors, a retention ledger, and webhooks/outboxes. Rely strictly on mock APIs and synthetic IDs to verify orchestration, policy enforcement, and verification without real vendor accounts.

### 34.2. Synthetic records

```json
{
  "tenantRef": "SYNTH-TENANT-A",
  "subjectRef": "SYNTH-LEARNER-017",
  "purposeRefs": [
    "ACCOUNT_NOTIFICATION",
    "ASSESSMENT_GRADING",
    "OPTIONAL_PRODUCT_ANALYTICS"
  ],
  "externalMappingRefs": {
    "notification": "SYNTH-CONTACT-017",
    "assessment": "SYNTH-ASSESS-017",
    "analytics": "SYNTH-EVENT-017"
  }
}
```

Use zero real emails/phones and prevent mock registries from leaking live identity links. Synthetics suffice to exercise end-to-end multi-vendor flows.

### 34.3. Policy rules

```yaml
lab_retention_rules:
  - purpose: ACCOUNT_NOTIFICATION
    trigger: NOTIFICATION_PURPOSE_ENDED
    target: notification-mock
    action: DELETE_ACTIVE_CONTACT
  - purpose: ASSESSMENT_GRADING
    trigger: APPROVED_GRADING_RETENTION_EXPIRED
    target: assessment-mock
    action: DELETE_RAW_SUBMISSION
    hold_check: true
  - purpose: OPTIONAL_PRODUCT_ANALYTICS
    trigger: OPT_OUT_CONFIRMED
    target: analytics-mock
    action: STOP_TRACKING_AND_DISPOSE_EVENTS
    derived_copy_check: true
```

Simulated contracts omit real statutory durations; use injected clocks and case events without inventing legal deadlines.

### 34.4. Mock vendor behaviors

```text
notification:
  DELETE -> 202 accepted, poll -> completed
  CONTACT GET -> 404 when correct credential/scope
  backup -> assurance only

assessment:
  DELETE -> 409 hold active
  after approved release -> accepted and verified

analytics:
  DELETE -> 429 once, then 202
  derived feature -> remains until separate disposition
```

### 34.5. Execution walkthrough

1. Populate vendor catalogs, purposes, and field contracts.
2. Seed synthetic external IDs across mock providers.
3. Generate retention cases across purpose expiry, opt-out, and holds.
4. Enqueue minimal outbox commands per vendor target.
5. Re-evaluate policies right before dispatch.
6. Run notification `DELETE 202 -> poll -> readback`.
7. Hit assessment `409 hold active`, blocking deletion until formal release.
8. Handle analytics `429 -> idempotent retry -> 202`, then check both raw and derived copies.
9. Simulate worker crashes post-API success prior to DB commit, verifying clean reconciliation.
10. Test matching `learnerRef` inside Tenant B, verifying Tenant B stays untouched.
11. Inject delayed re-upload events and confirm ingestion gates reject resurrection.
12. Simulate unknown vendor backups and verify aggregate status reports `PARTIAL`.
13. Confirm zero raw emails, scores, or API secrets enter outboxes, audits, or error logs.
14. Export case summaries showing per-target states and `evidenceRefs`.
15. Inject contract version drift and confirm cases trigger re-evaluation.
16. Add a new mock subprocessor and verify lineage flags `REVIEW_REQUIRED`.
17. Run offboarding: halt ingestion, revoke keys, dispose of legacy copies.
18. Restore a mock snapshot verifying deleted subjects cannot rehydrate.
19. Document remaining unknowns transparently without false `PASS` flags.
20. Review policy sufficiency per data category.

### 34.6. Expected output

```yaml
lab_case_result:
  case_ref: CASE-SYNTH-017
  tenant_ref: SYNTH-TENANT-A
  target_results:
    - target_ref: NOTIFICATION-CONTACT
      state: VERIFIED_IN_SCOPE
      evidence: ACTIVE_RECORD_NOT_RETRIEVABLE
    - target_ref: ASSESSMENT-RAW
      state: RETAINED_WITH_APPROVED_HOLD
      evidence: HOLD_REVIEW_REF
    - target_ref: ANALYTICS-RAW
      state: VERIFIED_IN_SCOPE
      evidence: VENDOR_JOB_PLUS_READBACK
    - target_ref: ANALYTICS-DERIVED
      state: VERIFY_PENDING
      evidence: NONE
    - target_ref: VENDOR_BACKUPS
      state: ASSURANCE_ONLY
      evidence: CONTRACT_LIFECYCLE_REF
  overall_state: PARTIAL_WITH_JUSTIFIED_RETENTION
```

`PARTIAL_WITH_JUSTIFIED_RETENTION` reflects both grounded holds and pending verification — never implying all source records vanished. Adapt exact summary states cleanly to institutional taxonomies.

### 34.7. Core negative tests

- External callers cannot forge `ApprovedVendorInstruction`.
- Vendor A credentials cannot erase Tenant B targets.
- HTTP 404 caused by bad ID/tenant never marks `VERIFIED`.
- Holds arriving between scheduling and dispatch block execution.
- Retried `commandRef` never duplicates side effects.
- Unknown subprocessors/backups never auto-PASS.
- Raw emails never leak into outboxes, audits, or error traces.
- Offline vendors never flip to `"completed"` via timeouts.

### 34.8. Lab takeaway

Success is measured not by raw `DELETE` count, but by **targeting the exact data, enforcing permissions/holds, hitting the exact vendor within SLAs, and capturing honest per-copy evidence**. Master these state boundaries before touching production.

## 35. Implementation checklist for third-party retention

### A. Inventory and classification

- [ ] Cataloged active vendors, offboarded vendors with live duties, and known shadow transfers.
- [ ] Identified activity-specific processing roles: controller, processor, subprocessor, or other applicable role.
- [ ] Recorded business purposes and data categories/classifications per dataflow.
- [ ] Mapped source assets/fields, APIs/events/attachments, schema versions, and channels.
- [ ] Recorded audiences, regions, service SKUs, configurations, and contract versions.
- [ ] Covered vendor logs, backups, indexes, caches, exports, retry queues, and support tooling.
- [ ] Mapped historical subprocessors or flagged `UNKNOWN` where unverified.
- [ ] Evaluated stable IDs, quasi-identifiers, hashes/tokens, embeddings, and derived inferences.
- [ ] Separated production, sandbox, staging, and production-derived QA fixtures.
- [ ] Assigned owners, reviewers, review dates, and risk tiers per vendor data product.

### B. Purpose limitation and minimization

- [ ] Blocked transfers outside approved purposes.
- [ ] Enforced source-side field projections, DTOs, and narrow event schemas.
- [ ] Stopped serializing whole entities when vendors only need statuses.
- [ ] Kept raw emails, phones, grades, and support notes off shared topics.
- [ ] Inspected nested JSON, free text, attachments, headers, partition keys, and signed URLs.
- [ ] Verified actual browser/server SDK payloads rather than reading API docs alone.
- [ ] Routed dynamic fields and new SDK modules through privacy reviews.
- [ ] Checked aggregate outputs for small-cohort and linkage disclosure risks.
- [ ] Bound vendor AI training and secondary uses to verified SKU/contract versions.
- [ ] Wired ingestion blocks upon purpose expiry rather than deleting old rows alone.

### C. Retention policies and contracts

- [ ] Retention matrix defines categories, recipients, purposes, and exact retention units.
- [ ] Specified start triggers, duration rules, deadlines, timezones, and calendar semantics.
- [ ] Separated active processing lifecycles from archival/log/backup windows.
- [ ] Obtained scoped approvals from data, security, privacy, and legal owners.
- [ ] Verified DPA/contract clauses for return/deletion, subprocessors, and evidence where applicable.
- [ ] Distinguished SLAs for request acceptance, execution, and verification.
- [ ] Evaluated independent controllers and grounded retention exceptions.
- [ ] Bound legal/preservation holds to authorities, scopes, purposes, reviews, and release rules.
- [ ] Reviewed gaps where vendor minimum retention exceeds organizational policy.
- [ ] Tracked ToS/DPA diffs and mapped effective policy versions cleanly.
- [ ] Documented escalations whenever vendors lack support or go offline.

### D. Technical orchestration

- [ ] Cases track `caseRef`, `tenantRef`, `subjectRef`, and `policyVersionRef`.
- [ ] Each vendor/store/subject scope tracks independent target states.
- [ ] Protected vendor ID mappings keep raw emails out of queues and logs.
- [ ] Commands originate strictly from verified actors, authorities, and workload identities.
- [ ] Scheduler claims and dispatchers revalidate authoritative holds and policies.
- [ ] Distributed workers prevent duplicate unsafe actions.
- [ ] Idempotent outboxes/queues apply vendor-aligned backoff retries.
- [ ] Interpreted HTTP 202/204/404 strictly by contract rather than auto-`VERIFIED`.
- [ ] Separated sent, accepted, executed, verified, and backup assurance states.
- [ ] Prohibited timeout-driven `"completion"` when APIs fail or hang.
- [ ] Scoped and rotated API secrets safely without leaking into error logs.
- [ ] Prevented error paths from echoing vendor PII/secret responses.

### E. Evidence, retention, and deletion assurance

- [ ] Ledgers record actors, targets, actions, timings, and policy/contract versions.
- [ ] Replaced raw personal values in audit proof with safe refs whenever possible.
- [ ] Verifiers check exact tenants, vendor IDs, accounts, regions, and retrievability scopes.
- [ ] Accounted for eventual consistency across replicas and search indexes.
- [ ] Recorded exact per-target evidence tiers: ACK, job status, readback, attestation, audit.
- [ ] Barred `"physical purge"` claims from bare HTTP 404s or generic letters.
- [ ] Reviewed backups/immutability, restore anti-resurrection, and object versioning.
- [ ] Documented subprocessor assurance scope, limits, and follow-ups.
- [ ] Kept approved retention exceptions strictly separate from `"deleted"` metrics.
- [ ] Assessed vendor reports, exports, and offline files for recipients and lifecycles.
- [ ] Handled DSRs, corrections, and multi-subject files cleanly under authority.
- [ ] Secured evidence stores with integrity controls, ACLs, and dedicated TTLs/holds.

### F. Offboarding and incident response

- [ ] Exit plans halt new transfers, subscriptions, SDK telemetry, and scheduled syncs.
- [ ] Migration/return exports undergo integrity checks, minimization, and cleanup.
- [ ] Never equated credential revocation with deletion completion.
- [ ] Tracked legacy vendor backups, logs, and subprocessors until disposition closes.
- [ ] Maintained incident playbooks for over-retention, misuse, and vendor breaches.
- [ ] Ensured incidents trigger immediate containment plus protected evidence preservation.
- [ ] Documented clear vendor incident notification/assistance roles.
- [ ] Curbed offline exports and raw ticket attachments.
- [ ] Reviewed residency shifts, cross-border paths, and subprocessor changes.
- [ ] Barred pasting raw dumps or user lists into public tickets or external AI tools.

### G. Testing and monitoring

- [ ] Executed synthetic vendor integration tests across the full deletion lifecycle.
- [ ] Executed negative tests for wrong subjects/tenants/credentials, hold races, and policy drift.
- [ ] Verified distinctions between 202 accepted vs verified, plus auth-scoped 404s.
- [ ] Tested timezone/calendar cutoffs and retry events without broken TTL resets.
- [ ] Tested outbox crashes, retries, idempotency, and overdue escalations.
- [ ] Verified backups, restores, and stream replays block erased-subject resurrection.
- [ ] Verified schema/SDK updates cannot inject unauthorized fields automatically.
- [ ] Tested AI features, vector indexes, and logs wherever present.
- [ ] Executed positive tests verifying valid vendor processing and grounded retention holds.
- [ ] Built metrics with honest denominators across vendors/flows/targets; `UNKNOWN != PASS`.
- [ ] Enabled alerts for overdue targets, 401/403 spikes, unreviewed subprocessors, and shadow sharing.
- [ ] Reports clearly document **verified scope, evidence types, limits, and unobservable blind spots**.

## 36. Operational rollout roadmap

### 36.1. Phase 1 — Inventory and curb unnecessary sharing

Prioritize vendors handling heavy PII or sensitive records: notifications, assessments, analytics, cloud storage, AI. Build inventories from live dataflows rather than procurement sheets alone, inspect SDK/projection outputs, drop unnecessary fields, and audit access. Flag unverified subprocessors `UNKNOWN` rather than ignoring them.

**Exit check:** vendor inventory has owners/roles/purposes; out-of-contract sensitive fields blocked or queued for fix; legacy/shadow stores cataloged openly.

### 36.2. Phase 2 — Retention matrix and contract binding

Link data categories and purposes to retention triggers, legal/contractual bases, active-use restrictions, backups/logs, deletion capabilities, and exceptions. Audit live vendor terms/settings per SKU and version. Never invent arbitrary day counts or compliance deadlines.

**Exit check:** every data product holds versioned policies, owners, and effective windows; mandatory unknowns hold review owners and target dates.

### 36.3. Phase 3 — Orchestrator and adapters

Implement per-target case state machines, safe refs, outboxes/schedulers, vendor-specific ID mappings, scoped secrets, and retry policies. Revalidate holds immediately pre-dispatch and keep raw PII out of queues whenever adapters can resolve safely.

**Exit check:** synthetic suites passing across `202 -> poll`, `429`, `401`, wrong `404`, hold races, duplicate deliveries, access denials, and late events.

### 36.4. Phase 4 — Verification and evidence

Deploy stage/scope-aware evidence ledgers, supported readbacks, scoped attestations, backup lifecycle/restore guards, and alerts for `OVERDUE`/`PARTIAL`/`UNKNOWN`. Never flatten evidence into one `deleted` Boolean.

**Exit check:** dashboards clearly separate `ACK`, `EXECUTED`, `VERIFIED_IN_SCOPE`, `RETAINED_EXCEPTION`, `BACKUP_ASSURANCE`, and `UNKNOWN`; incident escalations ready.

### 36.5. Phase 5 — Subprocessors and offboarding

Track vendor change notices and historical recipients, draft per-vendor exit playbooks, enforce ingestion cutoffs, validate migrations, and close legacy datasets cleanly alongside procurement, IAM, security/privacy/legal, and data engineering.

**Exit check:** offboarded vendors receive zero fresh events; migration staging files remain bounded; outgoing vendors' lingering duties stay tracked with evidence.

### 36.6. Phase 6 — Continuous operations

Reconcile retention ledgers periodically against live vendor states, transfer logs, SDK configs, and subprocessor lists. Run synthetic canary probes, drift/overdue alerts, access/retention audits, post-incident lessons, and data-product reviews.

**Exit check:** high test coverage, fresh evidence, clear owners; declining unknown counts without fake `PASS` conversions.

### 36.7. Maturity levels

| Level | Observed practice |
| --- | --- |
| Ad hoc | Generic contracts, email delete requests, no target inventory |
| Documented | Vendors/categories cataloged, retention matrix drafted, owners named |
| Controlled | Source field minimization, approvals, scoped API workflows |
| Verified | Per-target stages/evidence, SLA/exception/backup tracking separated |
| Adaptive | Automated drift/capability testing, offboarding/incident drills, continuous reconciliation |

Use this ladder for planning only — never as a formal compliance certification or international standard.

### 36.8. Decision rule under uncertainty

When a vendor's retention capability stays unverified, require an **authoritative governance decision**: halt high-risk transfers, minimize data, pick an alternate design/vendor, secure stronger assurances, or document formal risk acceptance under policy. Never fail open blindly, never assert `"vendor deleted everything"` without proof, and never rashly wipe records held under valid legal duties.

## 37. Key takeaways

**Third-party retention means governing data lifecycles outside your organization's direct operational control.** Protecting learner data demands knowing **what is sent, to whom, why, for how long, across which copies and subprocessors, under what retention/deletion conditions, and with which proof per step**. A single `status: DELETED` internally or an external `202 Accepted` proves only one narrow link.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, follow the end-to-end discipline: **inventory sources and recipients -> classify and minimize pre-transfer -> bind roles, purposes, contracts, and lineage -> define versioned retention triggers, holds, and backup rules -> dispatch scoped instructions via trusted adapters -> enforce idempotency and block re-ingestion -> verify per target and tag evidence tiers -> govern historical copies, subprocessors, and offboarding -> monitor continuously through audits, incidents, metrics, and reviews**.

Keep three boundaries sharp at all times:

1. **"Requested" != "vendor executed"; "executed on live DB" != "all copies purged."** Record exact stages and matching evidence.
2. **Retention exceptions never unlock unlimited processing.** Holds and statutory duties demand authority, tight scopes, narrow purposes, scheduled reviews, and restricted access.
3. **`UNKNOWN` is neither compliant nor a proven breach.** Where vendor backups, subprocessors, offline downloads, or model internals stay unobservable, report uncertainty, assign owners, and track follow-ups rather than claiming more than the evidence supports.

**Reference reading:** NIST Privacy Framework and vendor governance guidance; OWASP API Security, Authorization, Logging, and Data Protection Cheat Sheets; relevant privacy-by-design standards and practices; PostgreSQL and Spring Boot/Java documentation; vendor-specific DPA, subprocessor, retention, and deletion API specifications; plus cloud backup/restore and AI data-use terms. All SQL, Java, YAML, JSON, Mermaid, IDs, SLAs, and scenarios herein are **strictly illustrative for learning** — never copy-paste production code, compliance proof, or legal advice. Always verify applicable regulations, contracts, permissions, and live service capabilities before deployment.
