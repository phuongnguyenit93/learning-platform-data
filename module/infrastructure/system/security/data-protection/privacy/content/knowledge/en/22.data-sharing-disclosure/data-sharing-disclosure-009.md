# Recording Sharing Evidence

Within the **Data Sharing and Disclosure** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, recording sharing evidence is the capability to **explain, reconcile, and verify an activity providing personal data to a recipient**: why it was shared, which data, to whom, under what scope, via which channel, how far it actually progressed, and what actions are required afterward.

For example, a learning platform needs to send a list of eligible learners to a certificate-printing vendor. Six months later, a learner asks: "Who was my data ever transferred to?" A signed contract or saying "we use a certificate-printing provider" **does not prove a batch containing that individual's personal data was actually sent**. Conversely, keeping every raw file, payload, and email solely as evidence can build a **secondary personal data store** that is hard to govern. This lesson guides designing **sufficient yet minimal** evidence tied to Privacy by Design across the entire data lifecycle.

> **Core Principle:** Approving sharing, preparing a file, attempting transmission, target system acceptance, recipient acknowledgement, user opening, and partner deletion are **distinct events**. Evidence only supports conclusions up to what was verified; never infer "received and properly processed" from an HTTP 200 or an item in a Sent folder.

This practical model connects **purpose limitation, minimization, transparent notice, data subject rights, sharing governance, retention/deletion, and privacy impact assessments**. Specific legal conditions, rights, recipient roles, cross-border transfers, and evidence retention periods **depend on applicable law and context**; this lesson sets no universal rule.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how **sharing evidence** differs from contracts, approval tickets, records of processing activities, and logs.
2. Distinguish **requested, approved, prepared, attempted, accepted, acknowledged, accessed, failed, and deleted** using actual evidence.
3. Design a **sharing register** tracking purpose, recipients, scope, data, timestamps, decisions, statuses, and accountable owners.
4. Identify evidence for **APIs, webhooks, files, emails, portals, SFTP, SaaS partners, AI, and manual sharing**.
5. Link **approval → data contract → manifest → attempt → confirmation → lifecycle handling**.
6. Apply minimization to avoid **logging raw personal data, tokens, files, and private emails** into evidence stores.
7. Understand the capabilities and limits of **checksums/hashes, signatures, clocks, correlation IDs, append-only logs, and receipts**.
8. Handle **retries, duplicates, partial successes, missing confirmations, recipient changes, and onward sharing**.
9. Use evidence to support **rights to be informed, access, rectification, erasure/restriction, DSARs, and incident response**.
10. Build **policies, YAML, pseudocode, test scenarios, reconciliations, KPIs, and checklists** for every sharing activity.

## 2. Sharing, Disclosure, and Data Transfers

**Sharing** means providing or permitting another party to access data within a defined relationship and scope. **Disclosure** emphasizes making data known or accessible to another party; exact legal definitions may vary.

Activities likely requiring evidence governance:

- Transferring certificate rosters to a printing vendor.
- Granting a partner access to an approved progress API.
- Sending learner details via email, SMS, or support services.
- Granting access to buckets, folders, or reports holding personal data.
- Transferring data between internal units or affiliated companies.
- Supplying information upon a valid request from a competent authority.
- Returning data copies to the data subject or an authorized representative.
- Feeding personal data into analytics tools, AI, or external vendors.
- Out-of-scope disclosure when staff send to the wrong person or grant wrong viewing permissions.

**Not every call between microservices is an independent legal sharing activity**; still, technical flows must be inventoried and controlled. Conversely, a folder labeled "internal" may sit inside an external SaaS recipient. Look at **actual roles, purposes, permissions, and recipients**, not just system names.

## 3. Sharing Evidence Is Not One Single Document Type

| Component | Question It Answers | Limitation |
| --- | --- | --- |
| Sharing policy | When, who decides, and which controls are required? | Does not prove a transfer occurred. |
| Record of processing activities | Which purposes and recipient groups receive processed data? | Usually lacks per-delivery details. |
| Recipient contract | What obligations and scope were committed to? | Contracts do not confirm files were sent. |
| Request/approval | Who reviewed and approved which scope? | May not have executed yet. |
| Sharing register | How are activities and related events linked? | Must reconcile against evidence sources. |
| Data contract | Which fields, recipients, and flows are allowed? | Does not confirm live payloads matched. |
| Manifest | Which scope was prepared for a given batch? | Does not prove arrival at destination. |
| Transmission/ACK logs | Were there attempts, responses, or receipts? | Source-dependent; proves neither reading nor deletion. |
| Access audits | Which account accessed which system/file when? | Does not prove actual business purpose. |
| Processing/deletion confirmations | What action did the recipient state they performed? | May require independent verification. |

A sound accountability system distinguishes **recorded events**, **supportable conclusions**, **evidence sources**, and **unverified gaps**.

## 4. Foundational Questions Evidence Must Answer

For a sharing activity involving personal data, you must know:

1. **What purpose?** Business outcome and its limits.
2. **Who requested, who approved, who executed?**
3. **Who is the actual recipient?** Organization, system, account, and role.
4. **Which data?** Categories, sources, fields, subjects, volume, and granularity.
5. **Which lawful basis/conditions** were determined under applicable rules?
6. **When** were the request, decision, preparation, transmission, and confirmation made?
7. **Through which channel**: API, file, SFTP, email, portal, webhook?
8. **Where received?** Endpoint, workspace, processing region, sub-units where relevant.
9. **What outcome?** Success, failure, partial, or undetermined?
10. **Scope and safeguards:** permissions, minimization, encryption, retention, onward recipients.
11. **Are there duplicates or onward transfers** needing reconciliation?
12. **How will the data lifecycle end?** Expiry, deletion/return/restriction.
13. **Were there incidents, complaints, rights requests**, or remediations?
14. **Which sources** support the conclusions above?

Granularity must be proportionate to risk. Never copy full personal profiles into every row of the sharing register.

## 5. Evidence Lifecycle: From Decision to Activity Closure

A reference workflow includes:

1. **Requested:** propose purpose, data, and recipient.
2. **UnderReview:** verify necessity, purpose, conditions, and risks.
3. **ApprovedScoped:** decision on exact scope, validity window, and conditions.
4. **Prepared:** batch generated; data contract and manifest verified.
5. **Attempted:** a send attempt or permission grant occurred.
6. **TransportAccepted:** target gateway or protocol responded accepting transmission.
7. **RecipientAcknowledged:** recipient confirmed batch or content via appropriate mechanism.
8. **AccessObserved:** an access event in the system was observed, if needed.
9. **OutcomeReconciled:** reconcile sources to determine final outcome.
10. **Retention/Deletion:** govern usage, copies, deletion, return, and exceptions.
11. **Closed:** conclusions, owners, and evidence complete within appropriate scope.

**One state does not imply subsequent states.** A prepared file not yet dispatched was not transferred. A gateway returning 202 may merely have queued it. A sent email does not mean the recipient read it. A partner's deletion confirmation is an event recording **confirmation source and scope**, not automatic independent audit proof.

## 6. Classifying Evidence by Channel

| Channel | Recordable Evidence | Do Not Over-Infer |
| --- | --- | --- |
| API | Request ID, endpoint, schema, status, ACK. | HTTP 200 does not prove downstream business processing. |
| Webhook | Event ID, consumer, attempt, ACK/retry. | ACK does not prove absence of duplicate execution. |
| SFTP | File ID, controlled delivery path, checksum, confirmation. | File presence does not prove partner used it properly. |
| Email | Server send acceptance, bounce/delivery if available. | Sent does not mean exact individual received or opened. |
| Portal | File published, permission granted, download event. | Download does not prove deletion after purpose. |
| Object storage | Versions, ACLs, uploads, access logs. | Read permission does not guarantee reading occurred. |
| BI/SaaS | Export logs, workspace/recipient, accesses. | "Internal" label does not determine legal role. |
| DSAR copy delivery | Verification record, scope, channel, delivery. | Never assume all data inside copy belongs to one subject. |
| Manual log | Signatory, scope, timestamp, delivery method. | Unknown how copies are handled further without evidence. |

### 6.1. Internal Sharing Needs Discipline Too

Support may view account status to resolve a ticket, without needing sensitive notes or bulk exports. Internal evidence scope can scale with risk and dedicated policies.

## 7. Who Is Accountable?

| Role | Evidence Responsibility |
| --- | --- |
| Business requester | State purpose, subjects, recipients, and needed outputs. |
| Data owner | Confirm sources, fields, scope, and constraints. |
| Privacy/Legal/DPO per actual role | Assess sharing conditions, transparency, rights, legal roles, PIA/DPIA where relevant. |
| Security | Channels, IAM, evidence integrity, tamper resistance, investigations. |
| Engineering/Data | Generate manifests, IDs, events, enforcement, and tests. |
| Vendor management | Contracts, subprocessors, recipient changes, confirmations. |
| Operations/SRE | Deliveries, retries, storage, audits, retention, reconciliations. |
| DSAR/Support | Appropriate lookups for rights requests and third-party protections. |
| Approver | Scoped, conditioned decisions within authority. |
| Recipient/Custodian | Delivery confirmations and post-receipt handling per agreements where needed. |

For high-risk sharing, consider **separating proposer, approver, executor, and verifier**. A record marked "all parties deleted" solely by the sender carries less assurance than recipient confirmations plus inspection evidence.

## 8. Purpose and Conditions Precede Evidence

Good evidence does not legitimize an unconditioned activity. Before enabling live personal data sharing, verify:

- Is the purpose defined concretely enough?
- Are the data and subject groups necessary for the purpose?
- Does the new purpose exceed prior collection and notice scope?
- Does the recipient have defined roles, reuse limits, and obligations?
- Have lawful bases/conditions, notices, and consent/choices (where applicable) been assessed?
- Are there onward recipients or cross-region transfers needing review?
- Do sensitive data, children, inferences, or major impacts require extra safeguards?
- Are contracts, retention, deletion/return, and rights support ready?
- Were approvals and residual risks decided by proper authority?
- Can systems enforce scope and emit trustworthy evidence?

If details are incomplete, **hold/pause and never process out of scope**—never self-mark approved via a flag.

## 9. What Is a Sharing Register?

A **sharing register** is an index of sharing activities enabling traceability from a business request to data, recipients, and real events. It can live in governance tools or audit systems; it need not be a spreadsheet.

### 9.1. Recommended Field Groups

| Group | Reference Fields | Objective |
| --- | --- | --- |
| Identification | `sharing_id`, `request_id`, `batch_id`, `version`. | Distinguish batches, requests, and deliveries. |
| Purpose | `purpose_id`, `approval_ref`, `policy_version`. | Trace back to conditions and decisions. |
| Operational actors | `business_owner`, `data_owner`, `service_id`. | Establish accountability. |
| Recipient | `recipient_id`, `recipient_role`, `destination_ref`, `config_version`. | Know who/where actually received. |
| Data | `dataset_id`, `schema_version`, `field_set_ref`, `subject_scope_ref`. | Scope prepared/shared. |
| Scale | `record_count`, `distinct_subject_count` if verified. | Do not confuse row count with person count. |
| Timestamps | `requested_at`, `prepared_at`, `sent_at`, `ack_at`, `observed_at`. | Reconcile events by source. |
| Outcome | `event_type`, `attempt`, `status`, `ack_ref`, `partial`/`unknown`. | Never collapse multiple states into success. |
| Integrity | `manifest_id`, `digest_ref`, `algorithm_version`. | Verify sent/received artifacts. |
| Lifecycle | `retention_ref`, `deletion_ref`, `exception_ref`, `incident_ref`. | Trace downstream handling. |

### 9.2. Data Not to Store by Default

- Original full files or request bodies.
- Full lists of names, emails, and private notes when metadata suffices.
- Passwords, tokens, `Authorization` headers, active download URLs.
- Copies of sensitive documents or user photos inside audit events.
- Third-party info serving no accountability need.
- Debug logs lacking owners and TTLs.

**Auditing is a data-processing activity**, so it must also obey minimization, access control, retention, and relevant rights.

## 10. Recipient Catalog and Version Management

A partner name in a contract is insufficient if the recipient has multiple services, endpoints, accounts, or storage locations.

### 10.1. Attributes to Define

- Stable recipient ID and legal entity.
- Data processing role per actual assessment.
- Permitted receiving purposes and scope.
- Contracts/agreements, subprocessors, and versions.
- Endpoints, workspaces, service accounts, and processing regions.
- Permitted field/dataset categories.
- Retention, rights support, incidents, and contact channels.
- Start/end or suspension dates.
- Configuration and secondary-recipient change history.

### 10.2. History Must Not Be Overwritten

If a vendor changes endpoints, historical batch records must stay linked to **the configuration active at delivery time**. Never join past records with current config and misstate that legacy data went to the new location.

### 10.3. Actual Destination Differs from Expected Recipient

An approval for Vendor A does not cover a file accidentally emailed to Address B. The sharing register must separate **approved_recipient** and **actual_destination**, flagging discrepancies.

## 11. Data Contracts and Manifests

**Data contracts** define which fields and events a recipient may receive. **Manifests** describe one concrete prepared batch with its actual schema and scope.

For instance, a certificate-printing partner may need reference IDs, display names for certificates, course titles, and issue dates. They likely **do not need** support notes, access histories, granular scores, or assignment contents.

### 11.1. What Manifests Should Contain

- Batch ID and content version.
- Source dataset, timeframe, and course/class scope.
- Schema/version and exact list of included fields.
- Total records, file count, and subject count if reliably computable.
- Results of row/column-level scope checks.
- Permitted destination and recipient version.
- Hash/checksum, hashed target, and algorithm where applicable.
- Controlled links to files/payloads without exposing secrets.
- Preparation timestamp and owner.

### 11.2. Prepared Differs from Disclosed

If a file builds cleanly yet dispatch is blocked, **Prepared** never becomes disclosed. If a batch takes three attempts, log three distinct send events, even if all reference one manifest.

### 11.3. Tracking Membership Minimally

An individual rights request may require identifying which batches contained their data. Use a **permissioned mapping table** or scoped source re-queries rather than copying full subject lists into broad-access audit lines.

## 12. YAML Example for a Sharing Evidence Record

~~~yaml
sharing_evidence:
  sharing_id: SHARE-DEMO-009
  batch_id: CERT-DEMO-009
  event_version: 1
  event_type: transport_accepted
  status: accepted_by_gateway
  purpose:
    id: certificate_printing
    approved_version: requires_confirmation
  decision:
    request_id: REQUEST-DEMO-009
    approval_ref: APPROVAL-DEMO-009
    scope_verified_ref: authorization_check_demo
  actor:
    service_id: certificate_export_service
    owner: assigned_operations_owner
  recipient:
    expected_recipient_id: approved_print_vendor
    actual_destination_ref: protected_channel_01
    recipient_config_version: recipient_v1
    role_review_ref: pending_reference
  data:
    dataset_id: eligible_certificates
    schema_version: certificate_transfer_v1
    subject_scope_ref: approved_cohort_scope
    field_set_ref: certificate_fields_v1
    manifest_id: MANIFEST-DEMO-009
    record_count: 48
    distinct_subject_count: pending_verification
  integrity:
    algorithm: sha256
    digest_ref: digest_of_canonical_manifest
    canonicalization_version: v1
  transport:
    attempt_id: ATTEMPT-DEMO-01
    gateway_ack_ref: ACK-DEMO-009
    attempt_time_utc: "2026-11-30T03:00:00Z"
  lifecycle:
    recipient_retention_ref: contract_policy_reference
    evidence_retention_ref: audit_policy_reference
    deletion_confirmation: pending
  reconciliation:
    final_business_ack: pending
    incident_ref: null
~~~

**This is a synthetic record, not real evidence.** `pending` values must be resolved or kept explicitly unconfirmed. A gateway reply proves only what the gateway confirmed per protocol; **it never proves the partner used or deleted data properly**.

## 13. Identifiers and Bidirectional Traceability

Distinguish:

- **request_id:** business need and proposer.
- **approval_id:** decision/conditions.
- **sharing_id:** sharing activity.
- **batch_id:** prepared dataset group.
- **manifest_id:** description of concrete content.
- **attempt_id:** each specific send attempt.
- **ack_id:** technical/business confirmation.
- **recipient_id:** versioned recipient.
- **incident_id:** discrepancies/incidents.
- **deletion_ref:** lifecycle disposal action.

### 13.1. From Purpose to Execution

Starting from a request to print certificates for Class X, trace **decisions, generated batches, send counts, recipients, and source-backed final outcomes**.

### 13.2. From File Back to Decision

Finding a file in a bucket must trace to **which batch and manifest it belongs to, why it was created, who has access, and when it must be cleaned up**. An unlinked file is a governance gap.

### 13.3. From Subject to Recipient List

Upon a valid rights request, trace activities holding relevant data via **controlled membership mappings**. Never return a whole batch's learner roster to answer one individual's request.

## 14. Timestamps and Event Origins

Different timestamps carry distinct meanings:

- **requested_at:** proposal received.
- **approved_at:** scope approved.
- **prepared_at:** manifest/file finalized.
- **sent_at:** producer starts/finishes send attempt.
- **accepted_at:** target system replies accepting.
- **acknowledged_at:** recipient confirms per workflow.
- **observed_at:** audit collector ingests record.
- **accessed_at:** access within observed system scope.
- **deleted_at:** disposal action at corresponding location.
- **closed_at:** decision to close record.

### 14.1. Event Time Differs from Ingestion Time

Events may reach audit collectors late due to queues. Separate **event time** and **ingestion time**. When reconstructing timelines, rely on **correlation IDs, causal order, and clock sources**, not raw timestamps alone.

### 14.2. Timezones and Clock Skew

Use UTC/timezone-aware timestamps and managed clock sources. Millisecond precision does not prove millisecond clock accuracy or tamper-free records.

### 14.3. Precision About Unknown States

If ACKs arrive late or never arrive, never replace **unknown** with "not sent." If a receiver errors after partial persistence, record **partial** and inspect live data.

## 15. Hashes, Checksums, and Integrity Proofs

Hashes verify that a **specific byte sequence** of a file/manifest stayed unchanged between points, assuming sound algorithms and trusted measurement sources.

### 15.1. What Hashes Support

If producer and recipient compute matching hashes for a file, that supports concluding **the compared files have identical bytes**. It does not prove **the recipient was authorized, the file held only needed data, or it was read/deleted properly**.

### 15.2. Hashes Do Not Authenticate Origin Alone

Someone able to edit both file and hash can alter both. Where tamper resistance is needed, consider **digital signatures, MACs, append-only/tamper-resistant storage, independent cross-checks, and access controls** per risk.

### 15.3. Canonicalization Rules

Two CSVs with identical rows yet different column ordering, line endings, encodings, or row ordering yield different hashes. When hashing **logical manifests**, version rules covering **schemas, ordering, time formats, nulls, Unicode, and canonicalization algorithms**.

### 15.4. Never Hash Emails Calling It Anonymous

Predictable identifier hashes can be brute-forced against candidate lists. Stable digests also allow cross-activity tracking. When safe membership matching is needed, consider **keyed digests or scoped tokens** with controlled keys, never calling data anonymous.

## 16. Tamper Resistance and Evidence Provenance

Evidence must explain **who created it, which system emitted it, and how edits/deletions are controlled**.

### 16.1. Layers to Consider

- Least privilege write/delete permissions for audit stores.
- Append-only event logs or immutable-policy storage.
- Syncing to audit stores independent from producers.
- Signatures/MACs/hash chains when risk requires.
- Schema version, origin system, and emitter config.
- Separate correction events rather than silently overwriting history.
- Monitoring changes to retention, log deletions, and admin rights.
- Periodic reconciliation across sender, gateway, and receiver logs.
- Appropriate backup/recovery of evidence.

### 16.2. Immutability Has Limits

Storage marketed as "immutable" still depends on **admin privileges, retention periods, keys, versions, recovery capabilities, and service terms**. Never claim absolute tamper-proofing untested.

### 16.3. Integrity Differs from Accuracy

An untampered hash-chained log can still record wrong facts due to producer bugs. **Verify logic and reconcile against source data**; integrity does not replace accuracy.

## 17. Receipts and Recipient Confirmations

A usable receipt must state **who confirmed what about which batch/artifact, under what process, and when**.

### 17.1. Two Confirmation Layers

**Transport ACK:** target or gateway accepts the message/file per protocol.

**Business ACK:** business system confirms validating/ingesting the dataset, potentially stating accepted counts, rejected counts, or other outcomes.

These layers **are not equivalent**. HTTP 202 usually confirms queueing only, not downstream storage or usage.

### 17.2. Missing or Ambiguous Receipts

Record **ack_not_received** or **pending_reconciliation** with attempt ID and reconciliation plan. Never assume "success" just because no error appeared.

### 17.3. Authenticating Receipt Origins

If using ACKs to determine sharing occurred, ensure ACKs originate from the **vetted recipient**, not an arbitrary client or endpoint. Authentication/non-repudiation methods depend on risk and channel.

## 18. Retries, Duplicates, and Partial Successes

A batch may transmit multiple times due to timeouts or retries. Never log each attempt as a brand-new dataset or collapse all attempts hiding trails.

### 18.1. Distinguishing Structure

- **Sharing ID:** decision/activity.
- **Batch ID:** prepared content.
- **Attempt ID:** each concrete send attempt.
- **Idempotency key:** mechanism handling repeats where supported.
- **Recipient ACK:** reply per attempt or batch.
- **Reconciliation result:** conclusion after multi-source check.

### 18.2. Timeouts Do Not Mean Unreceived

The producer timed out while the recipient may have saved data. True status can be **outcome_unknown**; reconcile with the target and guard retries against unintended duplicates.

### 18.3. Partial Success

If 100 records go out and 97 accept, record **exact succeeded and failed scopes**, never stating "100 people shared" or "nobody shared." Separate **record count** from **distinct subject count** when individuals hold multiple rows.

## 19. Recording Evidence for APIs and Event Streaming

API or event-stream sharing generates massive transaction volumes. **Storing full payloads for every call** is rarely needed and turns audits into leakage targets.

### 19.1. Tiered Granularity

- **Policy layer:** recipients, purposes, data contracts, versions, and processing conditions.
- **Batch/window layer:** event types, data scope, call counts, record counts, and reconciliation outcomes.
- **Transaction layer where needed:** request/attempt IDs, recipient endpoints, statuses, timestamps, and manifest references.
- **Controlled individual layer:** membership mappings to trace affected subjects during rights fulfillment or investigations.

### 19.2. Controls at Producer and Consumer

Producers should verify **purpose, permissions, fields, and recipients** before emitting data. Consumers should process only under **accepted schemas and purposes**. Link evidence across both sides where needed without duplicating learner details.

### 19.3. Event IDs Do Not Tell the Whole Story

An event may be published, queued, consumed, retried, or dead-lettered. Each system defines "success" differently; document **producer committed**, **broker accepted**, **consumer acknowledged**, and **business processed** explicitly.

### 19.4. Adding New Consumers

If a new AI system subscribes to a progress stream, that may create a **new recipient/purpose**. Never treat an existing event stream as open to all consumers. Review data contracts, permissions, retention, and record change evidence.

### 19.5. Individual Traceability

When answering whether Learner A's data flowed to Consumer X, aggregate event counts **do not suffice**. Controlled per-case membership indexes may be needed, without building broad individual surveillance tools exceeding accountability needs.

## 20. Recording Evidence for Files, Reports, and Email

Sending files generates multiple evidence points: approvals, manifests, file versions, storage permissions, attempts, link deliveries, downloads, receipts, and deletions.

### 20.1. Filenames Should Avoid Sensitive Data

Filenames, paths, and email subjects get logged and displayed broadly. Never embed **full names, emails, health conditions, download tokens, or ID numbers** when unnecessary. Use neutral references paired with permissions and expirations.

### 20.2. Files in Buckets Are Not Automatically Received

Uploading to storage proves only placement there with proper evidence. When recipients fetch from portals, separate **published**, **accessible**, **downloaded**, and **acknowledged**.

### 20.3. Sending Links Is Not Delivering Files

Links can be revoked, expire, or be hit by under-privileged accounts. Track **recipients, ACLs, expiry, download status, and forwarding potential**. Never store active signed URLs in audits or wide-access tickets.

### 20.4. Email Has Multi-Level Outcomes

A mail server returning "accepted" only means SMTP/gateway queued it. Deliveries can still fail or bounce. Never infer **a human opened/read or deleted data** from Sent status.

### 20.5. CSV, XLSX, and PDF

Manifests must bind to **actual emitted file bytes or canonical content**, not just filenames and row counts. For spreadsheets, inspect hidden fields, hidden sheets, metadata, and executable formula content as needed. For PDFs, check metadata, extractable text, and attachments.

### 20.6. Exporting One File to Multiple People

If a file holding 200 learners goes to 10 recipients, that is **one data scope and multiple recipients/deliveries**. Trace actual recipients rather than logging a vague `sent_to_staff` line.

## 21. Sharing via Access Permissions Instead of Sending Copies

Organizations may grant access to **dashboards, folders, buckets, portals, or BI tables** instead of pushing copies.

### 21.1. Granting Access and Actual Access Are Distinct Events

- **Grant:** permission assigned to actor/group.
- **Permission effective:** permission actively enforced in the system.
- **Access observed:** recorded access event.
- **Export/download:** data copied outside controlled boundaries.
- **Revoke:** future access removed.
- **Existing copies:** already-downloaded copies may persist.

### 21.2. Sharing via Dynamic Groups

When permissions target groups, membership shifts over time. Evidence must track **point-in-time group membership** or support historical reconstruction—never assume today's group roster reflects who held access last month.

### 21.3. "Public Link" Warning

If a personal-data report becomes accessible to anyone with the link, **opening accessibility** can already pose issues even before download events appear. Inspect configurations and exposure potential rather than claiming "no leak because zero downloads" when logs are incomplete.

### 21.4. Limits of Revocation

Revoking ACLs/links curbs future access; it **does not delete downloaded files, forwarded emails, or recipient copies**. Evidence must distinguish both scopes honestly.

## 22. Recipients, Subprocessors, and Onward Sharing

Partners may rely on **subprocessors, shipping partners, cloud providers, or other analytics systems**. Depending on law and relationships, organizations may need to govern onward sharing.

### 22.1. Questions to Record

1. Who is the initial recipient and their role?
2. For what **specific purpose** may they use data?
3. Is data passed to subprocessors or other units?
4. Which fields do secondary parties receive, and where?
5. Do subprocessor/region changes trigger reviews?
6. Does onward sharing carry notice/approval terms per contract or law?
7. Do subject rights and erasure/rectification requests flow down required chains?
8. Is there evidence of notices, commitments, audits, or recipient confirmations?

### 22.2. Commitments Differ from Observation

A "no onward sharing" clause is a **commitment**, not technical proof no sub-system receives data. For high risk, inspect configurations, reconcile subprocessor lists, review periodic reports, or run proportionate audits.

### 22.3. Historical Versioning

If a vendor switches legal entities, endpoints, or processing regions after six months, past batch records must stay tied to the **recipient version active at sharing time**. Never rewrite history to reflect new configs.

### 22.4. Cross-Border Transfers

Storage/receipt regions impact processing conditions and transfer duties. Sharing registers should capture facts identifying flows yet **never declare legality solely from country codes or checkboxes**; conclusions require authorized assessment.

## 23. Transparency, Consent, and Subject Choices

### 23.1. Right to Be Informed

Transparent notices must reflect **actual activities and recipient categories** per applicable duties. Sharing registers aid traceability without replacing timely, substantive user notices.

### 23.2. Consent Where Applicable

When a specific purpose genuinely relies on valid consent, evidence may need to link:

- Purpose and version explained.
- Choice/consent record active at the moment.
- Grant/decline/withdraw state where relevant.
- Timestamp of state change.
- Evidence that systems enforced the condition pre-sharing.

Never use a blanket `consent=true` flag for all purposes. Nor **assume every sharing activity relies on consent**; lawful conditions vary by context and law.

### 23.3. Objection or Restriction of Processing

When a subject holds rights to object/restrict a specific activity, systems must **halt ongoing activity, log the change, and coordinate existing recipients** per approved decisions.

### 23.4. Versioning Notices

Where reconciliation is required, link **notice_version, locale, and applicable scope** at processing time. Never assume past users saw today's updated notice.

### 23.5. Recipients Are Not Always "Vague Categories"

When answering rights requests, detail on recipients or categories must obey law and context. Internal metadata should not be exposed raw if revealing operational secrets or unneeded third-party details; present information **accurately, clearly, and in scope**.

## 24. Using Evidence to Fulfill Data Subject Rights (DSAR)

A learner asks which parties received their progress/certificate data during a period.

### Step 1 — Proportionate Verification of Identity and Authority

Use trusted authenticated sessions where suitable, verify representation/proxies if applicable, and avoid collecting excessive ID documents.

### Step 2 — Identify Linked Identifiers and Records

Locate exact subject IDs, aliases, and modified attributes. Never merge people loosely by matching names or overlapping emails.

### Step 3 — Query Batches and Sharing Activities

Use controlled membership mappings or source queries to find **batches actually containing the requester's data**, not merely listing all contracted vendors.

### Step 4 — Distinguish Statuses

Clarify which batches were only **approved**, which were **sent**, which have **undetermined outcomes**, and which carry **recipient ACKs**. Never assume everything in a broad dataset transferred.

### Step 5 — Check Rights Scope and Exceptions

DSAR/Privacy teams determine required disclosures, limits, and third-party data protection under applicable law. Never hand a multi-person manifest or raw audit log to one requester.

### Step 6 — Respond via Protected Channels

State timestamps, search scope, sources, certainty levels, and supplied details. Where evidence lacks, **clearly state what remains unverifiable**.

### Step 7 — Execute Follow-Up Actions If Needed

For rectification, erasure, restriction, or related rights, use the recipient list to trigger notices/actions within applicable legal and contractual bounds.

**Evidence serving DSARs justifies designing traceability, not granting all staff open access to audit stores.**

## 25. Rectification, Erasure, Restriction, and Recipient Confirmations

### 25.1. Rectification

If a learner's certificate name is corrected, the organization must know **which partners received the prior version**, determining whether to send updates, revoke, or restrict usage.

### 25.2. Erasure/Restriction

Valid requests can impact recipient data and copies. Evidence should log:

- Request or decision ID.
- In-scope recipients/batches.
- Notices/commands/processing requests sent to recipients as needed.
- Confirmation of request receipt.
- Recipient-reported execution outcomes and timestamps.
- Exceptions, validly retained data, and unverifiable parts.
- Owners and follow-up schedules for pending items.

### 25.3. Never Confuse "Deletion Requested" with "Deleted"

A delete API returning `Accepted` may only mean a job queued. Partner deletion certificates may be **attestations** rather than proof all backups or secondary exports cleared. Record exact statuses and reconcile where needed.

### 25.4. Handling Audits Around Erasure Rights

Evidence may require retention for legal/governance purposes while still containing personal data. Assess **retention basis, metadata types, retention periods, access controls, de-identification options, and exceptions**—never assume "all audit logs stay forever."

## 26. Retention of Shared Data vs. Retention of Evidence

These are **two distinct lifecycles** with potentially different purposes and retention schedules.

| Artifact | Governance Question | Example Handling |
| --- | --- | --- |
| Source data | Still needed for learning services? | Per business retention and applicable duties. |
| Temp export files | Needed after successful delivery? | TTL/cleanup per approved design. |
| Files/copies at recipient | Retained until when, for what purpose? | Per agreements/conditions and verified where needed. |
| Derived data | Created and kept from shared files? | Assess purpose, lineage, and rights. |
| Manifests and audit metadata | Needed for accountability/reconciliation how long? | Dedicated minimal-data evidence schedule. |
| Specially retained detailed evidence | Serving investigations/valid exceptions? | Tight permissions, owner, review deadlines. |
| Backups | Could restores resurface data? | Recovery policies and re-application of state. |
| Recipient receipts/confirmations | What do they prove and how long kept? | Retain only needed fields/records per policy. |

### 26.1. Never Derive Universal Deadlines from Examples

This lesson does not mandate retaining evidence for 90 days, 3 years, or any fixed number. Deadlines must ground in **purpose, obligations, limitation periods, risks, processes, and applicable law**, signed off by approvers.

### 26.2. Deleting Evidence Prematurely

Wiping manifests before reconciliation or valid rights resolution strips the organization's ability to prove sharing scope. Maintain **purpose-bound evidence schedules** rather than blindly slapping the shortest TTL on everything.

### 26.3. Retaining Too Long Creates Separate Risks

Storing full payloads in every audit event forever creates attacker targets and obstructs rights fulfillment. Prefer **sufficient metadata paired with appropriate deletion/restriction mechanisms**.

### 26.4. Retention Upon Ending Vendor Relationships

Contract expiry does not automatically clear recipient data and evidence. Govern **return/deletion workflows, exceptions, attestations, copies, and reconciliation states**.

## 27. Detecting Out-of-Scope Sharing and Managing Exceptions

Evidence covers more than successful transfers. **Blocked events and discrepancies** prove controls actively operate.

### 27.1. Signals Requiring Reconciliation

- Actual destination differs from approval.
- Files carry columns outside the data contract.
- Record counts exceed expected scope.
- Scope includes unapproved tenants/classes.
- SDKs/vendors auto-collect or forward extra data.
- Destinations change after legacy approvals.
- ACKs missing, batch-mismatched, or duplicated.
- Files published with broader ACLs than planned.
- Live consent/rights status conflicts with condition-dependent activities.
- Batches sent after purpose suspension.
- Erasure requests sent to recipients receive no response.

### 27.2. Exception Statuses

A lifecycle may track **Detected, Triaged, Contained, UnderReview, Remediating, Reconciled, Closed**; exact labels vary by organization. Each state needs **an owner, timestamp, scope, evidence, and next step**.

### 27.3. Never Edit Books to "Match" Wrongful Activity

If a file hit an out-of-scope recipient, never simply add that recipient to the contract or register and mark success. Assess **appropriateness, impact, obligations, copy handling, and root cause**, then log traceable correction records.

### 27.4. Blocked Events Must Also Stay Minimal

A policy-denied request may record error category, actor/service, purpose, and field-set reference; **never log raw rejected sensitive data**.

## 28. Evidence During Disclosure Incidents

For example, an employee emails Class A's certificate file to a wide mailing list instead of the approved partner. Evidence must establish **actual scope**, not merely "sent by mistake."

### Step 1 — Log Minimally in the Right Channel

Create an incident reference with data categories, estimated subject/record counts, expected/actual recipients, and timestamps. **Never attach raw sensitive files to general tickets.**

### Step 2 — Contain Spread

Per authority, revoke links, stop jobs, fix ACLs, halt further sends, or request recipient use restrictions. Preserve valid evidence during investigation.

### Step 3 — Map Data and Recipients

Reconcile manifests, approvals, send lists, ACKs, downloads, group membership at send time, buckets, caches, and related copies. Mark unverifiable gaps explicitly.

### Step 4 — Assess Impact and Obligations

Security/Privacy/Legal and owners examine data categories, headcounts, accessibility, and harms; assess notification/reporting duties if applicable. **Never assume all misdeliveries carry identical duties**, nor assume "internal means harmless."

### Step 5 — Remediate Emitted Data

Per decision, request deletion/restriction, verify recipients, handle controllable copies, and track unconfirmed cases.

### Step 6 — Fix Root Cause

Audit recipient mappings, ACLs, approvals, export schemas, recipient verification, retries, group lookups, and pre-send tests.

### Step 7 — Reconcile and Close

Record conclusions, evidence refs, resolved parts, residual parts, and owners. **Never close merely because code was patched or a link was revoked.**

## 29. Risk Assessment for Sharing Evidence and PIA/DPIA

Evidence reduces accountability gaps, yet recording evidence itself can introduce **new privacy risks**.

### 29.1. Sharing Risks

- Out-of-purpose or excessive data.
- Unauthorized recipients.
- Sensitive/children's data reaching people without need-to-know.
- Recipients reusing data for other purposes.
- Transit discrepancies, altered, lost, or duplicated files.
- Unknown copy locations or inability to fulfill rights.
- Unassessed cross-border sharing or subprocessors.
- Retention beyond need.

### 29.2. Evidence Store Risks

- Full payloads or tokens logged.
- Overly broad per-person audit membership indexes.
- Persistent correlation IDs enabling cross-purpose tracking.
- Immutable logs lacking rights-handling or retention schedules.
- Audit viewers holding broader access than source-data viewers.
- Tampered logs/clocks breaking conclusion reliability.
- Spoofed receipts or unauthenticated origins.
- DSAR queries exposing third-party data.

### 29.3. PIA/DPIA as a Design Tool

When sharing involves scale, sensitive categories, AI/profiling, vulnerable groups, or notable risk, screen for PIA/DPIA under **applicable laws and governance programs**. Outcomes may require switching channels, dropping columns, restricting recipients, controlling onward sharing, or designing leaner evidence.

### 29.4. Residual Risk Requires Evidence

An uncompleted "implement audit immutability" task cannot lower risk ratings. Verify controls are **implemented, tested, and operating**.

## 30. Data Model: Separating Decisions, Batches, and Events

Avoid a single table overwriting one status column and erasing history.

### 30.1. Reference Entities

- **SharingRequest:** purpose, scope, owner, proposed recipient.
- **SharingDecision:** approver, policy version, conditions, outcome.
- **DataManifest:** dataset, schema, field set, scope, digest, file ref.
- **SharingBatch:** binds request/decision/manifest and recipient version.
- **SharingAttempt:** each send or access-grant execution.
- **RecipientReceipt:** ACK per batch/attempt, source, and confirmed scope.
- **SharingEvidenceEvent:** append-only event with timestamps and origin.
- **SubjectMembershipIndex:** permissioned mapping serving rights/investigations.
- **DeletionOrReturnRecord:** processing request, recipient, confirmation, exceptions.
- **IncidentOrCorrection:** discrepancies, sources, correction records, and decisions.

### 30.2. Illustrative Event JSON Example

~~~json
{
  "evidence_event_id": "EVT-DEMO-001",
  "sharing_id": "SHARE-DEMO-009",
  "batch_id": "CERT-DEMO-009",
  "attempt_id": "ATTEMPT-DEMO-02",
  "event_type": "recipient_ack_received",
  "event_time_utc": "2026-11-30T03:12:00Z",
  "observed_at_utc": "2026-11-30T03:12:03Z",
  "source_system": "approved_delivery_gateway",
  "recipient_ref": "approved_print_vendor",
  "manifest_ref": "MANIFEST-DEMO-009",
  "ack_ref": "ACK-DEMO-009",
  "assertion": "gateway_has_accepted_batch",
  "verification_level": "authenticated_endpoint_receipt",
  "payload_logged": false,
  "correction_of": null
}
~~~

JSON uses synthetic data. **assertion** must match the true ACK; never use an event named `recipient_ack_received` to claim human reading when only a gateway confirmed receipt.

### 30.3. Correction Events

When detecting wrong record counts or recipients, emit a **correction event** linking the prior record with rationale and verifier. Never silently alter history and destroy auditability.

## 31. Reference Architecture for the Evidence Chain

~~~mermaid
flowchart TD
    A["Business request: purpose and recipient"] --> B["Review: Privacy/Data/Security/Vendor"]
    B --> C{"Approved within exact scope?"}
    C -- "No/incomplete" --> X["Hold pending or deny"]
    C -- "Yes" --> D["Export/Data service enforces row-column policy"]
    D --> E["Manifest + data contract version"]
    E --> F["Verify recipient and channel config"]
    F --> G["Send attempt: attempt ID"]
    G --> H["Gateway/Recipient"]
    G --> I["Audit event metadata"]
    H --> J["ACK/rejection/partial result"]
    J --> I
    E --> I
    I --> K["Permissioned sharing register / evidence store"]
    K --> L["Reconcile statuses and exceptions"]
    L --> M["DSAR, audit, incident, retention/deletion"]
    M --> N["Confirm/reconcile and close scope"]
~~~

**Important:** This diagram does not mean all data flows through the audit store. The evidence store holds primarily **metadata, attestations, and links**, while files/payloads stay protected in systems serving core business purposes.

## 32. Pseudocode: Recording Evidence at Exact Execution Points

~~~text
function executeApprovedSharing(request, actor):
    decision = loadCurrentDecision(request.sharingRequestId)

    if decision is missing or not approved_for_exact_scope:
        recordMinimalBlockedEvent(request, reason="no_valid_decision")
        return BLOCKED

    if not actorAndRecipientAllowed(actor, request, decision):
        recordMinimalBlockedEvent(request, reason="authorization_failed")
        return BLOCKED

    scope = deriveAllowedScopeFromServerPolicy(request, decision)
    dataset = queryMinimumNecessaryData(scope)

    if not validateFieldSetAndRecipient(dataset, decision):
        recordMinimalBlockedEvent(request, reason="scope_mismatch")
        return BLOCKED

    manifest = createProtectedManifest(
        data_contract_version = decision.dataContractVersion,
        scope = scope,
        field_set = knownAllowedFields(dataset),
        record_count = countRows(dataset),
        integrity_digest = canonicalDigest(dataset)
    )

    batch = registerPreparedBatch(decision, manifest)
    attempt = createUniqueAttempt(batch, decision.approvedRecipient)

    try:
        transportResult = transmitByApprovedChannel(
            dataset, decision.approvedRecipient, attempt.id
        )
        appendEvidenceEvent({
            sharing_id: batch.sharingId,
            attempt_id: attempt.id,
            manifest_ref: manifest.id,
            event_type: "transport_result",
            exact_transport_status: transportResult.status,
            source: transportResult.authenticatedSource
        })
        return statusAccordingToTransportEvidence(transportResult)
    catch knownTransportError:
        appendEvidenceEvent({
            attempt_id: attempt.id,
            event_type: "outcome_unknown_or_failed",
            requires_reconciliation: true
        })
        return HOLD_FOR_RECONCILIATION
~~~

### 32.1. Pseudocode Is Not a Legal Decision

Scope checks must rely on **authorized decisions, roles, purposes, and live data contracts**—never a client-set boolean. Production requires authentication, concurrency handling, idempotency, transactions, data protection, error handling, and thorough testing.

### 32.2. Never Record "Success" Before Sending

Sequence matters: **Prepared** logs after manifest creation; **Attempt** after a send attempt occurs; **ACK** upon real origin confirmation; **Reconciled** upon verification. If crashes happen mid-flow, retain unverified states rather than auto-marking complete.

### 32.3. Never Log Full Payloads on Exceptions

Exceptions can hold queries, tokenized file paths, or personal data. Log only **error codes, scoped references, attempt IDs, origins, and required statuses**, while keeping conditional detailed evidence protected via dedicated procedures.

## 33. Gherkin: Testing Evidence at Each Stage

Scenarios below use **authorized synthetic recipients and data**. They verify **state and evidence accuracy**, not merely HTTP status.

~~~gherkin
Feature: Controlled data-sharing evidence recording

  Scenario: Approved but data not yet sent
    Given a synthetic certificate-print request is approved within exact scope
    And no transmission action has occurred
    When a manager views the sharing register
    Then the record shows ApprovedScoped or Prepared if a manifest exists
    And there is no claim that the recipient received the data
    And no fabricated TransportAccepted event exists

  Scenario: Out-of-contract data field
    Given the data contract allows only display name and certificate code
    When the job attempts to include a synthetic support note
    Then the system blocks or handles per approved policy pre-transmission
    And the audit records denial metadata without logging the note content
    And no in-scope sharing success evidence is created

  Scenario: Gateway returns accepted while business confirmation is pending
    Given a versioned and hashed manifest was created
    When the recipient gateway accepts the file
    Then a TransportAccepted event is logged with the attempt ID
    And no RecipientBusinessAcknowledged event is auto-generated
    And reconciliation status remains pending if policy requires

  Scenario: Timeout after sending data
    Given the producer is sending a synthetic batch
    When the response fails due to timeout
    Then the outcome is recorded as undetermined absent proof of non-receipt
    And the system does not assume the recipient never accessed it
    And retries carry attempt IDs and appropriate reconciliation/idempotency

  Scenario: Partial records processed
    Given a synthetic batch has 100 records
    When the recipient confirms accepting 97 and rejecting 3 records
    Then evidence records partial outcome linked to manifest and ACK
    And the system does not claim all 100 records succeeded
    And rejected records are tracked within permitted scope

  Scenario: Misdirected to wrong recipient
    Given approval permits only recipient A
    When transmission config switches to recipient B
    Then the policy gate denies before sending where feasible
    And evidence records actual destination differs from expected recipient if an attempt occurred
    And any already-dispatched case follows incident procedures

  Scenario: DSAR lookup of sharing history
    Given learner A holds a valid request within appropriate scope
    And a manifest exists holding synthetic data of A and B
    When the DSAR team looks up recipients tied to A
    Then the system does not disclose B's private data
    And distinguishes approved records from actually sent deliveries
    And states unverifiable parts where ACKs are absent

  Scenario: File download permission revoked
    Given an exported file had permissions granted to a recipient
    When download permission is revoked
    Then a revocation event records timestamp and scope
    And the system does not claim previously downloaded copies were deleted
~~~

### 33.1. Test States, Not Only Delivery Paths

Tests must reconcile **requests, decisions, files/manifests, individual attempts, ACKs, evidence stores, and query results**. An API returning success does not prove audit events are valid or consistent.

### 33.2. Synthetic Data Enables Verifying Results

Use synthetic learner IDs and markers distinguishing batches, fields, or recipients; real names, grades, or profiles are unnecessary.

## 34. Technical Test Matrix by Sharing Path

| Component | Test Scenario | What Must Be Proven |
| --- | --- | --- |
| Approval gate | Missing or out-of-scope decision. | Live data cannot transmit out of scope. |
| Field allowlist | Source schema adds sensitive field. | Contract blocks transmission and logs appropriate event. |
| Recipient validation | Endpoint or target account changed. | Detects destination mismatch against decision; requires review. |
| Manifest | Multiple file/batch versions. | Contents, field sets, and versions match exact delivery. |
| Hash | File altered during delivery. | Byte/manifest mismatch detected per rules. |
| Log authenticity | Producer sends unauthenticated event. | Rejected as untrusted evidence. |
| Timestamps | Clock skew/late events. | Preserves event time and observed time; causal reconciliation. |
| Retries | Timeout then resend. | Each attempt has its own ID; outcomes never merged inaccurately. |
| Partial failures | Subset of records accepted. | Records partial state and exact scope per ACK. |
| File delivery | File permission granted, undownloaded. | Does not confuse grant with download. |
| Email | SMTP accepted or bounced. | Does not infer message was read. |
| Streaming API | New consumer subscribed. | Policy/recipient review and versioned events enforced. |
| Onward sharing | Vendor announces new subprocessor. | Change review and historical recipient versioning hold. |
| Retention | Files/evidence past expiry. | Handled per separate schedules with valid exceptions. |
| DSAR | Individual lookup across multi-person batch. | Protects third parties; states certainty levels. |
| Incidents | Misdirected email or public file. | Traces exact scope, owners, and response actions. |
| Restores | Old evidence restored. | Never overwrites newer events or reactivates permissions. |
| Logging | Exceptions contain payloads. | Sensitive data and tokens excluded from audits. |

### 34.1. Negative Paths Are Crucial

Testing only happy-path delivery overlooks **sent with unknown outcome**, **spoofed replies**, **blocked pre-send**, **duplicates**, **right data to wrong recipient**, and **right recipient with wrong fields**.

### 34.2. Testing Operational Consistency

When systems use eventually consistent queues, tests should wait or simulate **eventual reconciliation** deterministically, avoiding flaky timing assertions.

## 35. Case Study: Sending Certificates to a Printing Partner

**Hypothetical context:** A learning platform has 240 learners who completed training. The certificate printer needs only display names, course titles, certificate codes, and issue dates.

### 35.1. Initial Proposal

A staff member suggests downloading Excel with **all profile data**, including emails, phone numbers, per-lesson grades, and support notes, because "full export is fastest." This violates **minimization and scope** even before evidence questions arise.

### 35.2. Redesigning the Sharing Batch

- Review the **printing and delivering certificates** purpose.
- Identify the printer, contracts, and actual receiving contacts/endpoints.
- Restrict field set to what the approved task needs.
- Filter strictly eligible learners and target cohort.
- Verify privileges of the file-generating service account.
- Create a manifest with schema/version, record count, and scope trails.
- Generate files in protected storage rather than broad-access email if better channels exist.
- Log each attempt and gateway/recipient result.
- Track retention, return/deletion, and confirmations per evaluated conditions.

### 35.3. What Can Be Asserted at Each Milestone

| Observation | Grounded Conclusion | What Cannot Yet Be Claimed |
| --- | --- | --- |
| Approval exists | Scope approved in governance record. | Data was sent. |
| Manifest generated | Dataset prepared per description. | File arrived. |
| Gateway reports accepted | Receiving gateway accepted per protocol. | Printer processed all records. |
| Partner confirms 238/240 | Confirmed processing 238 records per ACK. | Remaining 2 completed. |
| A user opens portal | Portal open event observed in scope. | All files were deleted. |
| Partner signs deletion attestation | Attestation exists per scope and timestamp. | Backups verified independently without evidence. |

### 35.4. When a Learner Rectifies Their Name

If a learner corrects their certificate name post-send, use `sharing_id` and manifest membership to locate **which batch/recipient received the old version**, determine correction handling per conditions, and record a separate update batch. Never alter historical manifests pretending the wrong version never left.

### 35.5. Value Learned

Useful evidence is not **merely an old Excel file**, but a **linked trail connecting decisions, scope, recipients, live outcomes, follow-up actions, and unverifiable limits**.

## 36. Case Study: Out-of-Scope Disclosure via Shared Folder

**Context:** An employee places a Class A learning report in a folder intended for operations, yet the permission group expanded to include an unrelated subcontractor.

### 36.1. Events to Separate

1. When was the file generated from source, and which fields/records did it hold?
2. Which group held folder access, and who were its members at that time?
3. When did the file appear in the folder?
4. From when did the subcontractor hold read access?
5. Do access/download logs exist, and how complete is log coverage?
6. Were there email copies, caches, or local syncs?
7. When was access revoked, and what did the recipient confirm?
8. What reporting, notification, or remediation obligations apply in context?

### 36.2. Never Use Missing Download Logs to Conclude Non-Exposure

If logging lacks full coverage or folders auto-sync, **seeing zero download events** does not prove nobody accessed it. Explicitly document **observation reliability and blind spots**.

### 36.3. Recording Root Cause and Remediation

Identify group membership drift, missing ACL reviews, or overly broad link generation. Update **owners, permissions, alerts, tests, and review cycles**—never merely move the file elsewhere and mark resolved.

## 37. Practical Scenarios

### Scenario A — HTTP 202 Without Business ACK

An API sending a learner roster receives HTTP 202. Ops marks "100% processed."

**Question:** Is this conclusion backed by sufficient evidence?

**Hint:** No. 202 may confirm receipt/queueing only. Define business ACKs, reconcile, and record exact state.

### Scenario B — Approval Exists Without Any Transmission

A partner is approved to receive Course X data, yet the job is blocked for lacking a contract.

**Hint:** Records reflect approved/prepared if manifested, without creating transport success. For rights inquiries, never treat approval as actual disclosure.

### Scenario C — Resend After Timeout

Producer hits timeout, retries the same batch, and the recipient later reports receiving two files.

**Hint:** Separate attempt IDs, manifests, and ACKs; handle the duplicate copy, idempotency, retention, and actual scope.

### Scenario D — Wrong Columns in File

Certificate print file includes support notes because the exporter selected all columns.

**Hint:** Enforce data contracts pre-send, log discrepancies without raw data, and remediate already-transferred copies if any.

### Scenario E — Hash Exists Without Knowing Recipient

The system stores SHA-256 of a file yet lacks recipient ID and attempt records.

**Hint:** Hashes only support content integrity; they prove neither recipient nor sharing decision.

### Scenario F — Recipient Confirms Deletion Without Scope

Partner replies "Data deleted" with no batch or system specifics.

**Hint:** Require confirming scope, timestamps, data types, copies/exceptions, and verification level per obligations; mark unclear rather than asserting deleted everywhere.

### Scenario G — Vendor Adds Subprocessor

The print vendor offloads a processing step to another company without updating recipient catalogs.

**Hint:** Trigger reviews of contracts, purposes, data, processing regions, transparency duties, and change evidence under applicable law.

### Scenario H — Email Sent Then Bounced

Staff sends a file to a valid representative; the mail server accepts then bounces it.

**Hint:** Record attempt, delivery failure, and outcome details; never tell requesters the recipient received the file.

### Scenario I — Small Cohort in Aggregate Report

A partner report holds only one learner in a specialized course.

**Hint:** Assess re-identification risk despite absent names; evaluate recipient context and granularity-reduction options.

### Scenario J — Tracing One Individual's Shares

A learner asks who received their data, yet the register only keeps daily total record counts.

**Hint:** Evaluate controlled membership mappings or source tracing; never guess that every batch included that person.

### Scenario K — Audit Logs Store File Download Tokens

A logger records full active signed URLs to "preserve evidence."

**Hint:** This creates a new risk. Use reference IDs, expirations, and metadata; keep authorization secrets out of audits.

### Scenario L — Old Data Fixed by Overwriting Evidence

After fixing certificate rosters, engineering edits historical manifests and deletes old versions.

**Hint:** Keep version links, correction events, reasons, and outcomes; never overwrite history to obscure what was previously shared.

### Scenario M — Internal Email Group Adds External Vendor

A report mailing list held employees; a partner was added while the group name stayed unchanged.

**Hint:** Track point-in-time recipient membership, permissions, and sharing conditions—never assume "internal group" retains its scope forever.

### Scenario N — Source Deleted While Export Persists

After a valid erasure request, source DB records are handled while the shared file sits in a partner workspace.

**Hint:** Trace `sharing_id`/batch/recipient, assess requests and exceptions, issue appropriate disposal instructions, and record confirmations alongside verification limits.

## 38. Grading Evidence Quality by Assurance Level

Records provide **varying confidence levels** depending on origin and verification mechanisms.

| Illustrative Level | Characteristics | Example |
| --- | --- | --- |
| **Single assertion** | Human or system self-reports outcome without reconciliation. | "Sent" on ticket with no request ID. |
| **Source logged** | System record exists with origin and timestamps. | Gateway log accepted file. |
| **Multi-trail correlated** | Request, approval, manifest, attempts, and responses linked. | Specific batch, endpoint, and ACK. |
| **Cross-verified** | Producer, recipient, or independent checks reconcile outcomes. | Matching hashes/manifests and receipts in scope. |
| **Scoped audited** | Independent verification matching requirements and risks. | Verified conclusion explicitly stating bounds. |

**This is not a certification ladder or automatic legal proof.** Even thorough audits state scope and methodology; higher levels do not prove every activity at all times.

### 38.1. Never Fabricate Assurance via Labels

Flipping `verification_level` to `audited` does not create a real audit. Link to actual inspection records, verifiers, and outcomes.

### 38.2. Independent Verification Is Not Always Needed

Low-risk minor events may need proportionate metadata only. Avoid applying expensive verification to every API call; match evidence rigor to **obligations and risk**.

## 39. Measuring Effectiveness of the Evidence System

| Metric | Reference Measurement | Interpretation Caution |
| --- | --- | --- |
| **% activities with purpose/owner** | Sharing events mapped cleanly / inventoried scope. | Do not omit jobs, vendors, SaaS, or APIs. |
| **% with clear recipients** | Batches with actual recipients and matching versions. | Broad group names fail many cases. |
| **Manifest coverage** | Batches needing manifests with valid manifests. | Well-formed manifests do not guarantee right field sets. |
| **Status reconciliation rate** | Batches with source-backed conclusions / batches needing checks. | Never auto-mark missing ACKs as success. |
| **Overdue unknown outcomes** | Transactions needing resolution lacking conclusions. | Overdue thresholds vary by flow type. |
| **Contract mismatch rate** | Files/events outside approved fields/recipients. | Rising counts may reflect better detection. |
| **% versioned evidence** | Decisions, schemas, recipients, and policy versions traceable. | IDs lacking historical snapshots are insufficient. |
| **Subject-rights coverage** | DSARs able to trace relevant sharing batches. | Never keep overly broad memberships indefinitely. |
| **Lifecycle completion rate** | Received/exported copies handled per schedules and exceptions. | Attestations do not equal audited clearance everywhere. |
| **Failure-path test coverage** | Retries, partials, timeouts, wrong recipients tested. | Measure flow coverage, not raw test counts. |
| **Sensitive-data detections in audits** | Excess payloads/secrets blocked from evidence stores. | Never turn scanners into new raw PII stores. |

Every metric requires an **owner, clear denominator, review cadence, and action on drift**. Never game metrics by monitoring extra personal data beyond need.

## 40. Common Misconceptions

| Misconception | Issue | Appropriate Approach |
| --- | --- | --- |
| "Having a contract proves every delivery." | Contracts govern relationships, not transactions. | Link approvals, manifests, attempts, and ACKs. |
| "HTTP 200 means partner finished processing." | May only be a gateway response. | Separate transport and business ACKs. |
| "Sent email means recipient opened it." | SMTP/Inbox does not prove reading. | Record exact observed assurance level. |
| "Just keep original files forever." | Creates secondary PII stores and long retention. | Minimal metadata; retain details only with basis. |
| "File hash proves everything." | Identifies neither recipient, permission, nor purpose. | Hash + trusted origin + manifest + recipient/decision. |
| "Hashed email is anonymous." | Guessable or linkable to individuals. | Assess identifiability; use keyed digests where suitable. |
| "One batch equals one send." | Retries create multiple attempts/receipts. | Separate IDs and reconciliation. |
| "Timeout means nobody received data." | Target may have accepted it. | Mark unknown and reconcile. |
| "Audit logging prevents leaks." | Audits record trails, not enforcement. | Enforce policy gates pre-sharing. |
| "Internal folders need no recipient governance." | Group memberships and vendors shift. | Track ACL and recipient history. |
| "Revoking link deletes all copies." | Prior downloads persist. | Govern recipients, retention, and confirmations. |
| "Recipient deletion attestation equals independent audit." | Attestations and audits differ. | Record exact scope and confidence level. |
| "Valid purpose permits sharing all columns." | Data minimization still applies. | Field allowlists and live checks. |
| "DSARs just list every contracted vendor." | Requesters need relevant scope per rights. | Trace batches/memberships and certainty levels. |
| "Immutable evidence is guaranteed accurate." | Source logs can carry bugs. | Reconcile logic and source data. |
| "Zero download logs means zero access." | Logs may miss syncs or lack coverage. | State limits and assess risk. |

## 41. Self-Check Questions

**Q1.** Why is an approval insufficient to conclude data was disclosed?

*Hint:* Approvals may never execute. Require grounded preparation/send/receipt events.

**Q2.** How does `transport accepted` evidence differ from `business acknowledged`?

*Hint:* Gateways accepting messages differ from business systems validating or finishing processing.

**Q3.** Why avoid logging full personal data files into audit stores?

*Hint:* Creates secondary copies, expands viewers/retention, and raises breach risks.

**Q4.** Does a SHA-256 hash prove the recipient deleted a file?

*Hint:** No. Hashes only verify byte equality of hashed objects.

**Q5.** Should a timeout after producer dispatch be marked `failed` or `unknown`?

*Hint:* Absent confirmation of non-receipt, record `unknown` and reconcile.

**Q6.** Why do records require recipient/config versions?

*Hint:* To preserve exact historical endpoints, entities, and configs rather than misreading current configs backward.

**Q7.** Does a 100-row batch guarantee 100 data subjects?

*Hint:* No. One person can have multiple rows; separate record counts from distinct subject counts.

**Q8.** When answering DSARs about recipients, can a class's full manifest be sent verbatim?

*Hint:* Not by default; protect third parties and requester's exact rights scope.

**Q9.** Does revoking portal access prove previously downloaded files vanished?

*Hint:* No. Out-of-control copies can persist.

**Q10.** When a vendor changes subprocessors, should historical evidence be overwritten?

*Hint:* Keep historical versions intact, open reviews, and log changes rather than overwriting last year's facts.

**Q11.** Is an intact audit hash-chain enough to guarantee accurate logs?

*Hint:* No. Producers can emit bugs; reconcile against source data and logic.

**Q12.** When evidence is incomplete, how should responses be phrased?

*Hint:* State clearly what is verified and what is not, open proper investigation, and never guess to fill gaps.

## 42. Practical Checklist for Recording Sharing Evidence

### 42.1. Before Sharing

- [ ] Concrete purpose and accountable owner established.
- [ ] Lawful basis/processing conditions and permitted scope determined under applicable law/policy.
- [ ] Data owner verified dataset, subject groups, fields, and sources.
- [ ] Evaluated no-share or lower-data options.
- [ ] Recipients, roles, addresses/channels, and configurations verified.
- [ ] Reviewed subprocessors, processing regions/transfers where relevant.
- [ ] Notices or choices/consent ready where applicable.
- [ ] Retention, subject rights, and deletion/return plans reviewed.
- [ ] PIA/DPIA/risk review completed where needed.
- [ ] Decision holds version, conditions, and appropriate approval level.

### 42.2. During Preparation and Delivery

- [ ] Data contract enforces field allowlists and row/subject scope.
- [ ] Manifest specifies batch, schema version, record count, and scope.
- [ ] Files/payloads validated against scope before emission.
- [ ] Actual destination matches decision and recipient version.
- [ ] Each attempt logs unique ID, timestamps, and outcome.
- [ ] Timeouts logged as `unknown` pending verification.
- [ ] Reconciliation handles duplicates, partials, and retries.
- [ ] If hashes/checksums are used, target, algorithm, and canonicalization rules are explicit.
- [ ] ACKs distinguish gateway acceptance from business execution.
- [ ] Raw payloads, secrets, and active download links excluded from logs.
- [ ] Audit store enforces permissions, origin authentication, and proportionate tamper resistance.

### 42.3. Post-Sharing

- [ ] Sharing register links requests, approvals, manifests, attempts, and recipients.
- [ ] Traceable by batch/recipient and by subject when genuinely needed.
- [ ] Never infer "read/deleted" from `accepted` or `email sent`.
- [ ] Scheduled reconciliation checks pending states, partial errors, and missing receipts.
- [ ] Monitors changes to vendors, subprocessors, or processing regions.
- [ ] Separate retention rules for shared data and evidence.
- [ ] Workflows fulfill access/rectification/erasure/restriction rights per applicable law.
- [ ] Able to locate and remediate copies/recipients holding out-of-scope data.
- [ ] Correction events logged instead of silently altering history.
- [ ] Incident runbooks and contacts maintained per recipient.
- [ ] Tested backup/restores, TTLs, ACLs, and post-change traceability.
- [ ] Periodic reports monitor evidence completeness and excess data in audits.

### 42.4. Testing and Governance

- [ ] Uses authorized synthetic accounts/data; never queries real profiles casually for tests.
- [ ] Includes positive and negative-path tests.
- [ ] Tests data contract/recipient mismatches and blocked operations.
- [ ] Tests timeouts, retries, bad ACKs, partials, and late events.
- [ ] Tests sharing register lookup permissions and DSARs without third-party leaks.
- [ ] Tests deletion/return events and pending states.
- [ ] Every conclusion carries its source and certainty level.
- [ ] Missing sources record `unverified` rather than auto-completing.
- [ ] Never treat technical STEP completion as legal compliance or content QA sign-off.

## 43. Summary

**Recording sharing evidence** enables organizations to answer not only **"do we have a sharing process?"**, but also **"to what extent was a specific activity authorized and executed, with which data, through which recipient, within what bounds, and with what verified outcomes?"**

An effective mechanism links **purpose, decision, data contract, manifest, attempts, recipient ACKs, access events where applicable, reconciliation status, and deletion/return lifecycles**. It stays honest about **differences between approval and sending, acceptance and processing, access revocation and copy handling**—especially across timeouts, retries, partial failures, vendor/subprocessor shifts, or changing subject rights.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this is the accountability backbone of **Privacy by Design** across the data lifecycle: **collecting for valid purposes, minimizing pre-share, maintaining transparency, supporting rights, governing recipients, managing retention/deletion, and conducting appropriate impact assessments**.

**Final conclusion:** Great evidence is not the biggest pile of files and logs, but an **accurate, properly scoped, source-trusted, and protected trail proving what truly occurred—while stating unknowns clearly and creating no new privacy risks**.
