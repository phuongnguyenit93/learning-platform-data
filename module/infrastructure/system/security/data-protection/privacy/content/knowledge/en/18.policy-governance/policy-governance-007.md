# Compliance Evidence

> **Chapter:** Policy Governance  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparency notices, and data subject rights to Privacy by Design, sharing, retention, deletion, and impact assessment.  
> **Focus:** Designing and operating **privacy compliance evidence** across organizational, policy, processing-activity, and technical-system layers. Evidence must verify **whether a requirement was satisfied at a specific time and scope**, rather than merely proving documents were written or tickets created.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **policy**, **legal requirement**, **control**, **evidence**, **assessment outcome**, and **compliance conclusion**.
2. Build a **requirement–control–evidence traceability matrix (RCE)** for personal data processing activities.
3. Identify appropriate evidence for **purpose, processing basis/conditions, data maps, notices, consent, data subject rights, processors, retention/deletion, and PIA/DPIA**.
4. Evaluate evidence by **relevance, completeness, accuracy, provenance, integrity, timeliness, scope, and reproducibility**.
5. Design an **evidence register**, evidence manifest, and retention/access policy without creating another risky personal data store.
6. Distinguish **design evidence**, **implementation evidence**, **operational evidence**, and **remediation evidence**.
7. Embed compliance checks into **SDLC, release gates, CI/CD, vendor/schema changes, periodic operations, and audits**.
8. Handle missing, stale, contradictory, or non-probative evidence; issue bounded conclusions instead of false “PASS” stamps.
9. Apply the evidence model to an online learning platform via scenarios testing an optional analytics SDK and cross-service data deletion.

## 1. Opening Scenario: Having Documents Does Not Mean Compliance

An online learning platform prepares for a privacy compliance review. The project team presents files:

- A privacy policy signed by leadership.
- A screenshot showing an “Opt out of behavioral analytics” toggle.
- A system diagram showing data flowing from Web to Analytics Service.
- An Excel sheet stating “Consent: Implemented.”
- A ticket reading “Data deletion request handled.”
- The analytics vendor’s contract.

These may serve as **evidence leads**, yet fail to answer:

- Does the notice text match the **live feature version**?
- Does the opt-out toggle prevent the SDK from firing events **before and after the choice changes**?
- When was the Excel sheet updated, and does it cover new processing paths?
- Did the deletion ticket cover caches, warehouses, vendors, and derived data in scope?
- Is the contract actually honored, or does the vendor retain data outside agreed terms?
- Which controls were tested, on what samples, in which environment?
- Were there incidents, exceptions, or changes since the last review?

**A policy states requirements; quality evidence shows those requirements were implemented and operated effectively within the assessed scope.** Both are needed, and neither substitutes for the other.

> **Central Principle:** Do not ask “Do we have a document for this?” Ask **“What claim must be proven, what evidence directly supports that claim, for what scope and period, and what limitations remain?”**

## 2. Foundational Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Requirement** | Mandatory rule or criterion under applicable law, contract, or policy/standard | Users are appropriately informed of processing purposes before making a choice where required. |
| **Policy** | Governance rule issued by the organization to meet requirements and goals | Policy prohibits sending optional analytics events before conditions pass. |
| **Standard / Procedure** | Concrete implementation bar, config standard, or step-by-step workflow | SDK must stay blocked before decision; consent is read from a trusted source. |
| **Control** | Organizational or technical mechanism to prevent, detect, or correct | Policy gates at API, consumer, SDK; automated checks. |
| **Control objective** | Outcome that must be guaranteed | Zero events for optional purposes leave the device when conditions are unmet. |
| **Evidence** | Verifiable information supporting a claim | Network tests, policy revisions, audit metadata, production configs, reconciliations. |
| **Assessment** | Checking evidence against criteria, noting outcomes and limits | Tests on Web and Mobile, verifying known SDK paths. |
| **Finding** | Gap, deviation, or insufficient proof | Batch consumer skips consent check after withdrawal. |
| **Remediation** | Work with owner, deadline, and re-verification criteria | Add check in worker, replay tests, and reconciliation. |
| **Compliance conclusion** | Assertion bounded by scope, timing, and applicable laws/standards | “Within tested SDK v3 scope, DENY/WITHDRAW cases emit zero optional analytics events.” |

An **audit log** can supply evidence data, yet not every log line proves compliance. An **audit certificate** also does not prove that new processing activities launched after certification are controlled.

### 2.1. Three Layers of Questions

1. **Rules:** What requirements must the organization satisfy?
2. **Design & operations:** Which controls satisfy them and are they operating?
3. **Proof:** What evidence allows an independent reviewer to verify results within a specific scope?

Missing any layer turns compliance records into disconnected paperwork.

## 3. “Claim → Evidence” Mindset Instead of “File → Checklist”

A common mistake is building a document folder and ticking `PASS` whenever a file is attached. A better approach starts from **the claim to prove**.

### 3.1. Writing Testable Claims

**Vague:** “The system honors deletion rights.”

**More concrete:** “For approved deletion requests within learning data scope, required tasks across Learning DB, Search Index, Warehouse, and relevant processors must show outcomes or reviewed exceptions; responses must never claim completion beyond actual evidence.”

**Vague:** “We practice privacy by design.”

**More concrete:** “Every event schema change adding personal fields for external consumers requires data contract review, purpose mapping, and pre-release testing.”

### 3.2. Verification Chain Pattern

~~~mermaid
flowchart LR
    R["Requirement<br/>per law/policy"] --> P["Policy / Standard<br/>effective version"]
    P --> O["Control Objective<br/>desired outcome"]
    O --> C["Control Implementation<br/>process, code, config"]
    C --> E["Evidence<br/>tests, logs, decisions, reconciliations"]
    E --> A["Assessment<br/>scope, timing, method"]
    A --> F{"Conclusion against<br/>criteria?"}
    F -->|"Met in scope"| G["Bounded Finding / Attestation"]
    F -->|"Insufficient or gap"| H["Gap / Risk / Remediation"]
    H --> C
    G --> M["Monitor and review<br/>when conditions change"]
    M --> E
~~~

Not every requirement yields automated evidence. Some require **authorized decision records**, interviews, sampling, or confirmation artifacts. Choose evidence **suited to the claim**, rather than forcing every activity into one log format.

### 3.3. One File May Support Multiple Claims, Yet Must Not Over-Prove

For example, a penetration test report supports unauthorized-access controls. It does **not** prove data minimization, lawful purpose, or fulfillment of individual rights.

## 4. Scope and Timing Are Part of Evidence

An unscoped compliance claim is easily wrong.

Evidence should state:

| Scope Dimension | Verification Question |
| --- | --- |
| **Entity/role** | Which organization and legal role in the specific processing activity? |
| **Criteria** | Which law, contract, policy, or control objective is assessed? |
| **Purpose** | Processing for `course_progress`, `marketing_email`, or `optional_analytics`? |
| **Data categories** | Which direct, indirect, or derived fields/categories? |
| **Subjects** | Self-registered learners, SaaS client staff, children, or other groups? |
| **Systems** | Which Web, Mobile, APIs, brokers, batches, warehouses, vendors? |
| **Environment** | Production, staging, test; do configs match? |
| **Time period** | Pre-change, post-release, or a continuous window? |
| **Versions** | Which policy, notice, schema, SDK, control, or vendor contract versions? |
| **Limitations** | Which systems/user groups were untested or unconfirmable? |

### 4.1. Two Similar Screenshots Rarely Hold Equal Value

A privacy settings screenshot captured in staging two months ago may prove **the UI once rendered a toggle**. It does not prove live production apps currently block analytics SDKs.

A fresh test report covering only Web does not automatically cover Android/iOS. Claims spanning all platforms need **matching evidence** or explicit disclosure of unassessed gaps.

### 4.2. Snapshots Differ From Period-of-Time Evidence

- **Point-in-time:** control existed at one moment.
- **Period-of-time:** control operated effectively across a window, usually needing multiple samples, logs, monitoring, and exception handling.
- **Change evidence:** upon policy/code/vendor updates, systems underwent review and re-testing.

Never extrapolate a screenshot from the first of the month to “operated continuously all year.”

## 5. Legal and Policy Frameworks: Define Requirements Before Gathering Evidence

Under **GDPR**, the accountability principle in **Article 5(2)** requires controllers to be responsible for and able to demonstrate compliance with processing principles. Other relevant articles include Articles 24–25 (responsibility and data protection by design), Article 30 (records of processing), Article 32 (security of processing), Article 35 (DPIA), and related rights. Still, **no single file or template** automatically proves full compliance.

In Vietnam or other markets, scope, terminology, rights, and duties must be determined under active local laws and real context; never copy GDPR provisions as universal rules.

### 5.1. Concurrent Requirement Sources

- **Laws and regulations:** transparency duties, data protection, rights execution, sharing/transfer rules, and other obligations.
- **Contracts:** DPAs, customer commitments, service standards, audit rights.
- **Internal policies:** purpose registers, data policies, retention, rights, incident management.
- **Adopted standards:** e.g., information security and privacy governance practices.
- **Risk control decisions:** PIA/DPIA safeguards, approved architectures, protections for sensitive data.

### 5.2. Relationship Between Policy Docs and Behavior

| Claim | Insufficient Evidence | More Direct Evidence |
| --- | --- | --- |
| “Only collect necessary data” | Policy states `data_minimization=true` | Field inventory, schema allowlist, network/API tests, live dataset inspection |
| “Users can withdraw consent” | Screenshot of OFF toggle | Withdrawal events, authoritative state, SDK/worker tests post-withdrawal |
| “Data has retention limits” | Signed retention policy | TTL jobs/configs, purge outcomes, log/backup reconciliation, exceptions |
| “Share only with approved vendors” | Stale vendor list | Recipient registry, contracts, outbound network/configs, new-consumer checks |
| “Deletion rights fulfilled” | Ticket marked `CLOSED` | Decision scope, per-target task outcomes, vendor confirmation, response record |
| “DPIA completed” | File named `DPIA-final.pdf` | Assessment record, decisions, safeguards, implementation evidence, active reviews |

A sound report states **what has been proven** and **what has not yet been proven**.

## 6. Requirement–Control–Evidence (RCE) Matrix

This is the backbone of evidence governance.

| ID | Requirement / Control Objective | Control | Suitable Evidence | Owner |
| --- | --- | --- | --- | --- |
| `REQ-01` | Purposes defined and processing records approved | Purpose registry + review gate | Versioned processing records, review decisions | Processing Owner / Privacy |
| `REQ-02` | No out-of-scope fields collected | Schema allowlist + minimization tests | Data contracts, payload tests, DB inspection results | Engineering / Data Owner |
| `REQ-03` | Notices match live processing | Notice versioning + change review | Published notice snapshots, data-map reconciliations | Product / Privacy |
| `REQ-04` | Consent (where applicable) recorded and enforced | Choice ledger + policy enforcement | Grant/withdraw metadata, SDK/worker tests | Consent Owner / Engineering |
| `REQ-05` | Role-appropriate data access | RBAC/ABAC and auditing | Access reviews, policy tests, exception tracking | Security / Service Owner |
| `REQ-06` | Sharing obeys approved conditions | Vendor/recipient gate | Data maps, contract assessments, outbound tests | Processing Owner / Vendor Ops |
| `REQ-07` | Data deleted/restricted per retention | TTL, deletion workflows, backup controls | Job outcomes, reconciliations, restore tests | Data Owner / Operations |
| `REQ-08` | Rights requests handled within scope | Rights workflow + per-target evidence | Decisions, task outcomes, response records | Privacy Operations |
| `REQ-09` | Risks assessed when warranted | PIA/DPIA screening & treatment | Assessment records, control deployments, decisions | Processing Owner / Privacy |
| `REQ-10` | Incidents coordinated and obligations assessed | Incident playbook | Incident timelines, decisions, notification records if any | Incident Owner / Privacy/Legal |

### 6.1. Mapping Alone Does Not Prove Controls Operate

An RCE table is an **expectation catalog**. Each evidence link needs a validation status:

- `NOT_COLLECTED`: no evidence yet.
- `COLLECTED`: artifact exists, unverified.
- `VALIDATED`: source, content, and scope verified.
- `STALE`: exists but outdated for current version or period.
- `INCONCLUSIVE`: reviewed, yet insufficient to conclude.
- `FAILED`: evidence shows the control fails criteria.
- `EXCEPTION_DOCUMENTED`: governed exception exists; **does not mean automatic compliance**.

### 6.2. Bidirectional Traceability

Trace **requirement → evidence** to see what proof exists. Trace backward **evidence → requirement/control** to see why that evidence is stored. If a log collection serves no clear requirement, re-evaluate its collection purpose and retention.

## 7. Design, Implementation, and Operational Evidence: Three Distinct Layers

| Layer | Question | Example | What Remains Unproven |
| --- | --- | --- | --- |
| **Design evidence** | Was the right control chosen? | Architecture decision records, policies, data maps, data contracts | Whether real code obeys it. |
| **Implementation evidence** | Was the control built? | Merge requests, configs, migrations, policy rules, tests | Whether it runs reliably in production. |
| **Operational evidence** | Does it work under real conditions? | Runtime tests, metadata logs, job outcomes, monitors, reconciliations | Whether untested cases are safe. |
| **Assessment evidence** | What did reviewers check and conclude? | Test plans, samples, findings, bounded sign-offs | Whether out-of-scope deviations exist. |
| **Remediation evidence** | Were gaps fixed and re-tested? | Issues, patches, re-tests, post-fix evidence | Whether unrelated systems also got fixed. |

### 7.1. Example: Blocking Analytics Events on Opt-Out

**Design:** `analytics-purpose-policy-v2` specifies purpose and data.

**Implementation:** SDK initializes only on valid state; collector runs a `policy gate`; async workers re-check at execution.

**Operation:** network captures for DENY/WITHDRAW, integration tests on stale queues, outbound checks, and authorized production sampling.

**Assessment:** reviewers log devices, versions, choice states, observed endpoints, test scope, and outcomes.

With only **design** and a UI screenshot, never conclude the control operates end-to-end.

## 8. Evaluating Evidence Quality With Seven Questions

Each evidence item can be evaluated against this framework without mechanical numeric scoring.

### 8.1. Relevance

Does the evidence actually support the claim? TLS test results do not directly prove valid consent or minimal data collection.

### 8.2. Completeness / Coverage

Does it cover the right platforms, services, vendors, sources, accounts, timeframe, and edge cases? A single GRANT case says nothing about DENY/WITHDRAW.

### 8.3. Accuracy

Do recording sources and semantics match real action? `HTTP 202` proves API acceptance, not completed deletion.

### 8.4. Provenance

Who created it, which system recorded it, from what environment, when, using what tool? Client self-assertions carry different trust than verified transaction commits.

### 8.5. Integrity

Can tampering/alteration be detected where needed? Are access controls, edit histories, signatures, or checksums in place?

### 8.6. Timeliness and Validity

Does evidence match the running version, time window, and active control? Tests predating a vendor change may be stale.

### 8.7. Reproducibility

Can an authorized reviewer understand the method, trace sources, and re-verify? “Tested” with no test cases, versions, or outputs is weak evidence.

### 8.8. Quality Comparison Examples

| Aspect | Better | Insufficient |
| --- | --- | --- |
| Scope | `Web v4 + Android v6, production config, 3 choice states` | “Tested privacy” |
| Source | Run ID, test script/version, generating system | Unattributed screenshot |
| Result | Assertions, expected/actual, timestamps, exceptions | “PASS” without criteria |
| Traceability | `REQ-04 → CTRL-07 → EV-115` | File named `misc-final2.pdf` |
| Review | Reviewer, date, limitation notes | Uploader only |
| Access | Controlled file stripped of excess content | Full personal payloads in a public sheet |

## 9. Evidence Register: Structured Evidence Catalog

A folder called `audit-2026` is inadequate. Maintain an **evidence register** storing only necessary metadata pointing to properly access-controlled sources.

### 9.1. Fields to Consider

| Field | Role |
| --- | --- |
| `evidence_id` | Stable identifier for one evidence unit |
| `requirement_ids` / `control_ids` | Links to claims and controls being proven |
| `processing_activity_id` / `purpose_id` | Data processing scope |
| `evidence_type` | Policy, decision, test, config, runtime, reconciliation, vendor confirmation… |
| `source_system` / `source_ref` | Provenance and access-controlled path |
| `produced_at` / `period_start` / `period_end` | Creation time and covered window |
| `effective_version` | Inspected policy, schema, release, or vendor version |
| `owner` / `reviewer` | Accountable provider and verifier |
| `collection_method` | Automated, testing, audit sampling, third-party confirmation |
| `scope` | Systems, subjects, data categories, purposes, environment, exceptions |
| `validation_status` | COLLECTED, VALIDATED, STALE, FAILED… |
| `retention_policy_ref` | Retention duration, deletion/restriction terms |
| `access_classification` | Authorized viewers and sensitivity tier |
| `integrity_ref` | Checksum/signature or equivalent where appropriate |

### 9.2. YAML Example

~~~yaml
evidence_id: EV-PRIVACY-EXAMPLE-115
title: "SDK test after user withdraws analytics choice"
requirement_ids:
  - REQ-04
control_ids:
  - CTRL-ANALYTICS-GATE
processing_activity_id: optional_product_analytics
purpose_id: optional_analytics

evidence_type: automated_integration_test
source_system: approved_ci_pipeline
source_ref: restricted-artifacts/test-run-2026-11-30-115

scope:
  environment: production_equivalent_staging
  clients:
    - web_v4
    - android_v6
  states:
    - DENIED
    - WITHDRAWN
  includes_ios: false

collected_at: "2026-11-30T03:00:00Z"
period_start: "2026-11-30T02:30:00Z"
period_end: "2026-11-30T03:00:00Z"

result:
  test_outcome: PASS
  validation_status: VALIDATED
  reviewer_role: privacy_engineering_reviewer
  limitation: "iOS app and live production SDK configuration not yet checked"

integrity:
  method: approved_artifact_integrity_control
  checksum_ref: restricted-hash-record/115

retention:
  policy_ref: APPROVED_EVIDENCE_RETENTION_REQUIRED
  access_classification: RESTRICTED_INTERNAL
  owner_role: privacy_engineering
~~~

**Illustrative data**, not real test results. Conclusions citing this evidence must retain the limitation **iOS and production runtime unchecked**, even though staging tests passed.

### 9.3. Avoid Creating Duplicate Evidence Copies

If CI already stores test outputs under proper access controls, the evidence register can store `source_ref` rather than copying personal-data logs across multiple repositories.

## 10. Evidence Manifest: Evidence Package for an Assessment

The **evidence register** tracks individual records. An **evidence manifest** bundles evidence for **a set of requirements, a processing activity, a timeframe, and a review**.

~~~json
{
  "manifest_id": "MANIFEST-EXAMPLE-2026Q4",
  "assessment_scope": {
    "processing_activity_id": "optional_product_analytics",
    "services": ["web_sdk", "event_collector", "analytics_worker"],
    "period": "2026-10-01/2026-11-30",
    "jurisdiction_review": "scope_determined_by_legal_team"
  },
  "requirements": [
    {
      "id": "REQ-01",
      "control": "purpose_registry_review",
      "evidence_ids": ["EV-001", "EV-002"],
      "assessment": "VALIDATED"
    },
    {
      "id": "REQ-04",
      "control": "choice_enforcement",
      "evidence_ids": ["EV-115"],
      "assessment": "PARTIALLY_VALIDATED",
      "open_gap": "iOS and production checks incomplete"
    },
    {
      "id": "REQ-06",
      "control": "vendor_sharing_boundary",
      "evidence_ids": ["EV-201"],
      "assessment": "INCONCLUSIVE",
      "open_gap": "Awaiting vendor configuration verification"
    }
  ],
  "overall_conclusion": "NOT_READY_FOR_UNQUALIFIED_ATTESTATION",
  "approved_by": null
}
~~~

A manifest must never display overall `PASS` if a mandatory control remains `INCONCLUSIVE`. Package status describes only **what can be concluded**, never substituting for authorized legal and policy decisions.

## 11. Evidence for Purpose, Basis, and Data Minimization

### 11.1. Purpose Evidence

May include:

- Purpose register detailing specific purpose, subjects, operations, data categories, and recipients.
- Decision records on processing basis/conditions under applicable law.
- Approved version, authority, effective date, and rationale.
- Traceability between purposes and deployed data contracts/SDKs/consumers.
- Change reviews when expanding purposes or reusing data.

**Insufficient:** a log column containing `purpose="service improvement"`. Technical tags neither describe activities adequately nor prove processing conditions.

### 11.2. Minimization Evidence

Compare three sources:

1. **Need:** what data is genuinely needed for the feature/purpose?
2. **Declared:** what do schemas and notices claim?
3. **Observed:** what do requests, events, DBs, logs, and vendors actually receive?

| Evidence | What It Supports |
| --- | --- |
| Field-level data inventory | Shows existing fields, granularity, and purposes |
| Data contracts with allowlists | Blocks unapproved fields in APIs/events |
| Contract/schema regression tests | Catches unexpected additions of sensitive fields |
| Masked network traces | Confirms outbound payloads at inspection time |
| Access-controlled storage samples | Checks actual stored fields at source/target |
| Change request reviews | Confirms added fields were assessed pre-release |

If a system collects GPS to determine timezone, evidence must address **why GPS is necessary** and whether less-intrusive options exist. A test showing GPS is encrypted does not answer necessity.

### 11.3. Derived Data

A hashed `learner_ref` or recommendation profile can still link to individuals. Evidence evaluation must inspect sources, transformations, access rights, and re-identification risk—**never blindly trust an “anonymous” label**.

## 12. Evidence for Transparency Notices and Choice/Consent

Relevant objectives:

- Users receive required information per applicable conditions.
- Displayed purposes and data categories match actual behavior.
- Consent, where used as basis, is collected under valid conditions and specific scope.
- Withdrawals or choice changes take effect across relevant processing points.

### 12.1. Current Notice Alone Is Insufficient

To assess historical decisions, you may need:

| Evidence | Purpose |
| --- | --- |
| Versioned notice registry by locale and effective window | Know what users could see at that time |
| Corresponding purpose register | Reconcile displayed text with approved purposes |
| Choice event ledger | Track choice, purpose, version, and server timestamp |
| UI/UX tests across GRANT/DENY/WITHDRAW | Verify clarity and change paths |
| Enforcement tests at SDK/API/consumers | Verify choices block processing when required |
| Vendor/queue reconciliations | Verify async flows and recipients acted properly |
| Notice/purpose change reviews | Prevent extending old grants to new scope |

**Insufficient:** storing `consent=true` lacking purpose, version, source, and timestamp.

### 12.2. Withdrawal Evidence Needs Two Layers

**Decision:** recorded valid `WITHDRAW` for the exact `purpose_id`.

**Execution:** consent-dependent paths halted or handled accordingly, including open SDKs, stale queues, batch jobs, and vendors.

A `WITHDRAWN` choice record does not prove the vendor stopped receiving/processing data. Sending a ticket to a vendor does not prove they applied it.

## 13. Evidence for Data Subject Rights

Rights handling evidence forms **one component** of overall compliance records and is distinct because it often ties directly to an individual.

### 13.1. Proof Chain

~~~mermaid
flowchart TD
    A["Privacy request<br/>received"] --> B["Proportionate identity<br/>/ authority check"]
    B --> C["Decision: right, scope,<br/>exceptions, and approver"]
    C --> D["Data map / scope<br/>lists processing targets"]
    D --> E["Tasks across DB, cache,<br/>warehouse, vendor"]
    E --> F["Per-target outcome:<br/>APPLIED, ERROR, EXCEPTION..."]
    F --> G{"Scope fully<br/>reconciled?"}
    G -->|"Not yet"| H["Retry, investigate,<br/>track open tasks"]
    H --> F
    G -->|"Sufficient / valid conclusion"| I["Response review<br/>matching evidence"]
    I --> J["Deliver to right person<br/>& retain case record"]
~~~

### 13.2. Statuses That Must Not Be Blurred

| Status | What May Be Stated? | What Cannot Be Assumed? |
| --- | --- | --- |
| `RECEIVED` | Request arrived | Verified and resolved |
| `DECISION_APPROVED` | Scope/handling approved | Services have executed |
| `DISPATCHED` | Task sent | Recipient completed it |
| `ACCEPTED` | Recipient acknowledged per API semantics | Data rectified/deleted |
| `APPLIED` | Executed at one target per contract | Whole system is finished |
| `VERIFIED` | Outcome at target scope verified | Zero copies remain anywhere |
| `EXCEPTION_APPROVED` | Reviewed exception applies | All ongoing processing is valid |
| `RESPONSE_SENT` | Response dispatched | Recipient read it, or contents are accurate without reconciliation |

### 13.3. Minimizing Data in Rights Records

Do not copy entire learner records into every ticket. An `evidence_ref` can point to access-restricted sources. For identity verification, prefer recording appropriate method/status instead of keeping ID document scans unnecessarily.

Final assessment outcomes must be **bounded by rights, law, timeframe, and inspected targets**, avoiding “deleted everywhere” while tasks remain pending.

## 14. Evidence for Retention, Deletion, and Recovery

A policy saying “retain data 12 months” means little if a warehouse is unpurged or backups keep restoring records erased under valid requests.

### 14.1. Multi-Layer Evidence

| Layer | Inspectable Evidence | Limitation |
| --- | --- | --- |
| **Policy** | Retention schedule by purpose, data category, obligations, and exceptions | Does not prove jobs run |
| **Config** | TTL/index lifecycles, partitioning, archive rules | Does not prove applied to all datasets |
| **Execution** | Job runs, affected counts/types, commits, errors, retries | “Delete succeeded” covers only that target |
| **Reconciliation** | Checks for overdue records, derived datasets, search/caches | Needs clear query scope/criteria |
| **Vendors** | Contracts, requests, and outcome confirmations | Vendor accepted differs from applied |
| **Backup/restore** | Backup retention, restore scripts, and rights-state replay | Cannot claim every byte vanished immediately |

### 14.2. Never Turn Deletion Evidence Into a Copy of Deleted Data

An unsafe practice logs entire records into permanent audit logs “as proof” before deletion. Better evidence includes:

- `task_id` and `scope_ref`.
- Data categories, sources/targets, and approved criteria.
- Transaction/operation IDs.
- Outcomes and exception/zero-match explanations.
- Commit timestamps and executing actor/system.
- References to access-controlled reconciliation checks.

Personal data may appear in evidence when truly needed, yet requires purpose, retention limits, and proper safeguards.

### 14.3. Caution With Recovery Evidence

Backups may hold stale `GRANTED` states or records deleted in live DBs. Evidence must confirm **restore workflows will not reopen processing outside active valid scope**, e.g., replaying post-snapshot rights updates or equivalent safeguards.

## 15. Evidence for Recipients and Vendors

Vendor contracts are necessary in many situations, yet do not prove end-to-end sharing compliance.

### 15.1. Traceability Checklist

- Vendor identity and **actual processing role**.
- Purposes, data categories, sources, recipients, processing regions, and subprocessors in scope.
- Contractual clauses/sharing terms, safeguards, and relationship owner.
- Data contracts, outbound network/configs, actual event schemas.
- Mechanisms for rights fulfillment and halting processing on instruction.
- Retention, deletion, exports, and incident reporting.
- Service/vendor changes reviewed prior to release.
- Access controls on vendor assessment artifacts—never open to arbitrary viewing.

### 15.2. Comparing Evidence Strength

| Claim | Weak Standalone Evidence | Appropriate Supporting Evidence |
| --- | --- | --- |
| “Only Vendor A gets analytics” | Last year’s vendor list | Recipient registry, SDK config, egress tests, consumer maps |
| “Vendor doesn’t reuse data” | Vendor brochure | Agreements, configs, enforceable verification/reconciliation mechanisms |
| “Can stop sending data” | Toggle in the app UI | Outbound tests post-withdrawal, queued-message tests |
| “Vendor deleted the data” | Email saying “request received” | `APPLIED` confirmation/suitable proof per scope and contract |
| “Contract is always valid” | Unversioned PDF | Effective registry, contract amendments, dates, parties |

Never assume a vendor holds sole discretion over purposes simply because data sits on their infrastructure. Legal roles must be analyzed by activity, law, and real decision-making control.

## 16. Evidence for Privacy by Design and Impact Assessments

Privacy by Design evidence is not merely a file named “Privacy by Design Approved.” It must show privacy decisions shaped **system design and operations**.

### 16.1. Trace of a Design Decision

Suppose a team wants GPS to detect learner timezone:

1. **Proposal:** purpose, needed data, product benefit.
2. **Necessity assessment:** can manual timezone selection or reading device timezone work?
3. **Risk assessment:** GPS reveals daily schedules and sensitive locations.
4. **Decision:** choose the less-intrusive option.
5. **Implementation:** drop GPS permissions; send no coordinates via API/SDK.
6. **Verification:** permission, network, and live schema tests.
7. **Operations:** adding location features later triggers new review.

Such a decision trail is **far stronger** than attaching a generic “we minimize data” policy.

### 16.2. PIA/DPIA and Safeguard Implementation Proof

| Assessment Element | Evidence |
| --- | --- |
| Processing scope | Data flows, user groups, data, and purposes |
| Necessity/proportionality review | Alternatives considered, design rationale |
| Risk scenarios | Harm to subject rights/interests, reasoned likelihood/severity |
| Safeguards | Control IDs, owners, design, status |
| Safeguard effectiveness | Tests, configs, operations, reconciliations |
| Residual risk | Scoring rationale, uncertainties, authorized owner |
| Decision | Status, conditions, mandatory procedures if required by law |
| Re-review | Triggers when data, vendors, purposes, or scale change |

A completed DPIA form **does not prove** safeguards were built. Risk registers must distinguish `PLANNED`, `IMPLEMENTED`, `TESTED`, and `EFFECTIVE`.

## 17. Evidence-as-Code: Automating Proof in SDLC and CI/CD

Part of privacy controls can be verified automatically, reducing manual screenshots.

### 17.1. Checks Suitable for Automation

- Zero fields outside allowlists in event/API payloads.
- Optional SDK emits zero events under `DENIED` or `WITHDRAWN`.
- Policy gate runs before workers process jobs.
- Export APIs return only authorized subject data.
- Data access policies do not grant overly broad permissions.
- Repos link `purpose_id` and owners for new data processing.
- Retention jobs have configs and monitored execution outcomes.
- Schema changes adding personal data require review tickets.
- Rights tasks cannot close while mandatory targets remain open.
- Restore test paths never resurrect withdrawn consent states.

### 17.2. Automated Evidence Flow

~~~mermaid
sequenceDiagram
    participant DEV as Developer
    participant PR as Pull Request / CI
    participant REG as Purpose + Control Registry
    participant TEST as Privacy Tests
    participant ART as Evidence Registry
    participant RV as Reviewer
    participant REL as Release Gate

    DEV->>PR: Propose schema/SDK/service change
    PR->>REG: Fetch applicable requirements and version
    REG-->>PR: Control IDs + test conditions
    PR->>TEST: Run schema, choice, and rights tests
    TEST-->>PR: Results + environment + version
    PR->>ART: Register artifacts and evidence metadata
    ART-->>RV: Link evidence, scope, limitations
    RV->>RV: Assess results and manual-review items
    RV-->>REL: Approved / Blocked / Additional review
    REL-->>DEV: Feedback per policy and obligations
~~~

### 17.3. Binding Tests to Control Objectives

~~~yaml
control_id: CTRL-OPTIONAL-ANALYTICS
objective: "Do not transmit optional data when processing conditions are missing"

implementation:
  services:
    - web_sdk
    - event_collector
    - analytics_worker
  policy_ref: APPROVED_PURPOSE_POLICY_REQUIRED

tests:
  - id: PRIV-TEST-01
    scenario: no_valid_consent_before_sdk_init
    expected: no_optional_outbound_event
  - id: PRIV-TEST-02
    scenario: withdrawn_consent_before_async_processing
    expected: skip_optional_processing
  - id: PRIV-TEST-03
    scenario: old_grant_event_replayed_after_withdrawal
    expected: newer_revision_not_overwritten

evidence:
  capture:
    - build_version
    - test_version
    - environment
    - evaluated_policy_version
    - expected_and_actual_outcome
    - artifact_reference
  prohibited_in_shared_log:
    - raw_access_token
    - real_personal_profile_payload
    - raw_identity_document

release:
  automated_gate: required
  manual_privacy_review: required_on_material_change
~~~

This structure is illustrative and does not mean automated tests replace legal reviews or PIA/DPIA where warranted.

### 17.4. Never Run Tests on Real Personal Data Unnecessarily

Prefer synthetic/mock data in safe environments. When production checks are required, use minimal outputs, strict permissions, field masking, or aggregate verification that sufficiently proves compliance. Never dump personal histories into CI artifacts.

## 18. Production Evidence: Observe Without Building a User Surveillance Store

**Operational evidence** is strong when reflecting live systems, yet collecting telemetry can itself become new data processing.

### 18.1. Separating Data Layers

| Layer | Example | Governance |
| --- | --- | --- |
| Operational telemetry | Trace ID, service, error, latency, outcome | Field limits, retention caps, technical access |
| Privacy audit metadata | Purpose ID, control ID, decision outcome, policy revision | Privacy/security access limits, retention by need |
| Business data | Learning profiles, email, scores, progress | Business permissions and separate lifecycle |
| Data rights evidence | Tasks, states, responses, exceptions | Rights team access, minimal retention |
| Assessment/risk records | Findings, policy versions, selected evidence | Governance/audit access, appropriate retention |

Never build one shared dashboard where unauthorized staff can trace “every lesson, every choice, and every rights request of Person A.”

### 18.2. Example of Appropriate Audit Metadata

~~~json
{
  "audit_event_id": "AUD-EXAMPLE-901",
  "processing_activity_id": "optional_product_analytics",
  "purpose_id": "optional_analytics",
  "control_id": "CTRL-OPTIONAL-ANALYTICS",
  "service": "analytics-worker",
  "decision": "SKIP",
  "reason_code": "NO_VALID_CHOICE",
  "policy_version": "2026.11",
  "source_event_ref": "EVT-EXAMPLE-22",
  "recorded_at": "2026-11-30T03:10:00Z",
  "subject_linkage": "RESTRICTED_EXTERNAL_LOOKUP"
}
~~~

This example **excludes emails, tokens, and study payloads**. When an audit record must link back to an individual, that join requires explicit permission and purpose; pseudonymous IDs remain personal data when linkable.

### 18.3. Proving “Zero Events Occurred” Requires Method

“We found zero outbound events” is a weak claim if logging can drop events or monitors only one endpoint. Stronger proof requires knowing:

- What are all outbound paths in scope?
- Do sensors actually observe and stay enabled at those paths?
- Did positive control tests verify that valid events get captured?
- Are there blind spots from offline SDKs, retries, vendors, or alternate channels?
- Which time windows and monitoring configs were used?
- Could ingest failures or sampling hide events?

Conclusions must stay bounded to **proven observability coverage**, never treating “zero logs” as absolute proof of “zero processing.”

## 19. Audit Sampling: Continuous Operation or One-Off?

Checking every single transaction is not always feasible. Audits can use documented **sampling** alongside automated checks.

### 19.1. Sound Sample Design

Define:

- Which population is evaluated, e.g., closed deletion requests in Q4.
- Selection criteria, risk tiers, and exception cases.
- Sample size and rationale; never claim statistical confidence without method.
- Special strata to cover: vendors, multi-region, sensitive data, denied requests, async flows.
- Full-population checks for high-risk cases or severe exceptions where needed.
- Dates and versions of inspected evidence.
- Gaps that cannot be generalized from the sample.

### 19.2. Example: Auditing 20 Deletion Requests

Suppose **20 sampled records** from one period are checked: 18 show full task outcomes, 2 lack vendor confirmation.

**Appropriate conclusion:** “Among 20 inspected records, two lacked vendor confirmation evidence; root cause investigation and impact scoping are required.”

**Inappropriate:** “The company is 90% legally compliant” or “all deletion requests succeeded.” The ratio `18/20` is strictly **an in-sample pass rate under test criteria**. It does not generalize to organizational legality or full population rates unless sample design supports inference.

### 19.3. Samples Must Catch Uneven Error Distribution

If all vendor requests route through one branch and random sampling misses it, audits miss major gaps. Stratify by **right type, service, subject group, or risk surface** where appropriate.

## 20. Integrity, Tamper-Evidence, and Chain of Custody

When evidence supports audits, disputes, or investigations, reviewers must know **provenance and handling history**.

### 20.1. Applicable Safeguards

1. Separate permissions across creators, reviewers, editors, and viewers.
2. Audit updates/deletions on the evidence register.
3. Use versioning, checksums, signatures, or tamper-evident storage where needed.
4. Attach trusted timestamps, separating occurrence time from ingest time.
5. Preserve true status semantics; never flip `ACCEPTED` to `APPLIED` simply because an item went overdue.
6. Retain reviewer history and conclusion changes.
7. Protect original files and access paths; avoid long-lived bearer URLs.
8. Verify artifact readability prior to reviews and before retention expires.

### 20.2. Limitations to Understand

- **Hashes** detect post-capture tampering against a trusted baseline; they do not prove original facts were accurate.
- **Signatures** verify signer identity and integrity; they do not prove technical deletion happened if the signed text only says “request accepted.”
- **Immutable stores** reduce unauthorized edits within a retention window, yet do not mandate **keeping personal data forever**.
- **Backup evidence** does not eliminate needing bounded retention and handling rights/exceptions.
- **Chain of custody** matters when auditors must verify who collected, moved, transformed, or viewed evidence; rigor scales with purpose and risk.

### 20.3. Correcting Faulty Evidence

If a file has wrong metadata, issue a **corrected version** recording editor, rationale, and link to the prior artifact per workflow. Never silently overwrite history and claim it never existed.

## 21. Retention and Privacy of the Evidence System Itself

Compliance records can hold personal data: complainant info, consent logs, activity traces, IP logs, incident reports, or employee IDs. This is not a “privacy-exempt zone.”

### 21.1. Retention Policy by Evidence Type

| Evidence Group | Governance Requirement | Avoid |
| --- | --- | --- |
| Approved policies/standards | Versions and effective windows to reconstruct past rules | Deleting history and losing old criteria |
| Consent/choice metadata | Purpose, version, action, timestamp, proper retention | Keeping endless clickstreams/IPs/GPS solely as proof |
| DSAR/rights requests | Accountable handling proof with minimized data | Keeping full personal export bundles in tickets forever |
| CI/CD test artifacts | Version, outcome, scope, method, needed retention | Storing tokens and real data in public artifacts |
| Vendor assessments | Terms, confirmations, scope, contract lifecycle | Retaining unneeded vendor staff personal snapshots |
| Incident evidence | Investigation channel, sources, access, integrity, special duties | Distributing incident files company-wide |
| Audit reports/findings | Reviews, decisions, remediation, retention caps | Using audit logs as new behavioral analytics stores |

Never assign one fixed period to all evidence types without checking laws, right types, purposes, and contracts. Policies must be **practically executable** across DBs, object storage, cloud, logs, and backups.

### 21.2. Retention Does Not Mean Deleting Before Accountability Ends

Some records must remain long enough to demonstrate how the organization handled requests and met duties. Still, retention must stay **proportionate, grounded, and finite**; minimal outcome summaries may outlast sensitive ID-verification files where necessary and lawful.

### 21.3. Least Privilege for Auditors

An auditor may need to verify that `DSAR-241` was handled within scope; they do not automatically need the requester’s full study history and ID photo. Designing **evidence references and redacted views** separates verification from raw records.

## 22. Roles and RACI in Evidence Governance

Many people may contribute to tasks, yet someone must hold **final accountability for each output**.

| Activity | Suggested A | Suggested R | C/I |
| --- | --- | --- | --- |
| Define compliance requirements & criteria | Processing/Compliance Owner | Privacy + Legal | Product, DPO if applicable |
| Map requirements to controls | Control Owner | Privacy + Engineering | Security, Data Owner |
| Collect technical evidence | Service/Engineering Owner | Engineering/Operations | Privacy, Security |
| Collect consent/notice evidence | Privacy Operations Owner | Product + Consent Team | Legal, Engineering |
| Collect vendor evidence | Vendor Relationship Owner | Procurement/Vendor Operations | Privacy, Legal, Security |
| Reconcile rights evidence | Rights Operations Owner | Privacy + Service Owners | Legal, DPO where applicable |
| Quality / independent verification | Audit/Reviewer Owner | Authorized Reviewer | Control Owners |
| Approve scoped conclusions | Governance Authority | Compliance/Assessment Team | Legal, Privacy, Business Owner |
| Track findings and remediation | Finding/Control Owner | Appropriate Engineering/Ops/Product | Privacy, Audit |
| Dispose/retain evidence per policy | Evidence Repository Owner | Storage/Operations | Privacy, Legal, Security |

**Internal RACI does not alter statutory organizational roles.** Under GDPR, a DPO serves advisory/monitoring functions with independence protections; never make a DPO the decision-maker over purposes or risk acceptance that they must oversee.

### 22.1. Independent Verification

Control implementers may generate evidence, yet sufficiency conclusions should be reviewed by an appropriately independent role. When the same person writes code, generates logs, signs `PASS`, and receives no external check in high-risk areas, defect detection suffers.

### 22.2. Cross-Team Handoffs

An audit ticket should specify: who supplies artifacts, who reviews, who can request fixes, when conclusions are due, and who tracks findings. Never send vague emails asking “please send privacy evidence” without named owners and scope.

## 23. Gaps, Exceptions, and Findings: Never Mask by “Attaching More Files”

A dossier may lack proof, contain conflicting proof, or contain proof that a control failed. These are distinct states.

### 23.1. Status Classification

| Status | Example | Action |
| --- | --- | --- |
| **MISSING** | No consent-withdrawal test results on iOS | Assign owner, add test, or bound conclusion |
| **STALE** | Vendor assessment predates subprocessor change | Re-review for updated scope |
| **INVALID** | Unauthenticated file origin or checksum mismatch | Investigate integrity; replace with valid artifact |
| **INCONCLUSIVE** | Test saw zero events, yet monitor missed paths | Improve instrumentation/checks |
| **CONTRADICTORY** | Policy bans location, network test sees GPS | Verify drift and halt path if needed |
| **CONTROL_FAILED** | Marketing worker runs jobs after withdrawal | Incident/remediation, assess impact |
| **EXCEPTION_REVIEWED** | Retention exception reviewed within valid scope | Record basis, approver, expiry, controls, monitor |
| **REMEDIATION_PENDING** | Patch undeployed and untested | Do not mark control effective |
| **REMEDIATION_VERIFIED** | Deployed and re-verified in scope | Update bounded conclusion |

### 23.2. Never Accept Risk to Bypass Legal Duties

If a mandatory legal requirement is unmet, a `risk accepted` sign-off does not make processing valid. Implement safeguards, redesign, halt the activity, or follow statutory procedures per law and policy.

### 23.3. Separate Interim Containment From Final Remediation

An emergency step may block sends to a vendor immediately to cut risk. Follow up with:

- Scoping already-transmitted data.
- Checking incident/rights obligations.
- Fixing code/configs.
- Re-testing live paths.
- Reconciling vendor and historical data.
- Updating policies, data maps, tests, risk registers, and evidence.

Never close a finding solely because a PR merged if production still misbehaves.

## 24. Releases, Changes, and Refreshing Evidence

Evidence valid yesterday may become invalid today after a system change.

### 24.1. Changes That Should Trigger Review

- Adding purposes or reusing historical data.
- Adding fields, raising granularity, extending retention.
- Adding SDKs, event consumers, vendors, regions, or export APIs.
- Changing consent sources, withdrawal rules, or privacy notices.
- Launching new dashboards or expanding public profiles.
- Adding inference models or impactful automated decisions.
- Changing retention, storage, backups/restores, or processors.
- Incidents, complaints, control failures, audit findings.
- Changes in applicable regulations or contractual terms.

### 24.2. Controlled Change Gates

| Milestone | Questions Requiring Evidence |
| --- | --- |
| **Design review** | Purpose, basis, data, recipients, privacy risks assessed? |
| **Implementation review** | Code/configs reflect approved controls? |
| **Pre-release test** | Tests for rights states, APIs, SDKs, async flows, vendors passed? |
| **Release approval** | Any open legal/risk blockers? Proper authority A? |
| **Post-release monitoring** | Controls working in production without errors/lag? |
| **Periodic review** | Which evidence went stale, changed, or has exceptions? |

### 24.3. Automated Stale-Evidence Flagging

Evidence `EV-115` can auto-flag `STALE` whenever live SDK, recipient config, or policy versions diverge from the tested version. Do not wait months for an auditor to notice.

## 25. End-to-End Scenario: Auditing an Optional Analytics SDK

### 25.1. Context

A hypothetical platform **LearningHub** includes Web, Mobile, Learning API, Analytics Collector, Event Broker, Analytics Warehouse, and an analytics vendor. Users can opt into an optional behavioral analytics purpose under applicable conditions.

Internal policy states:

> “Optional analytics data may only be processed once valid conditions and choices are satisfied; users can change choices and the system must honor those changes.”

### 25.2. Claims to Prove

| ID | Claim |
| --- | --- |
| `CLAIM-01` | Purpose and data categories are defined, assessed, and disclosed |
| `CLAIM-02` | SDK sends zero optional events before valid conditions exist |
| `CLAIM-03` | After DENY/WITHDRAW, choice-dependent paths stop executing under withdrawn consent |
| `CLAIM-04` | Vendor receives only approved data categories and purposes |
| `CLAIM-05` | Historical/derived data has appropriate retention and rights handling |
| `CLAIM-06` | Results are verified on the exact versions/scopes under assessment |

### 25.3. Initial Evidence Bundle

The project team provides:

- `EV-01`: notice currently displayed on Web.
- `EV-02`: screenshot of OFF toggle.
- `EV-03`: one automated test `GRANT=PASS`.
- `EV-04`: vendor contract.
- `EV-05`: doc stating “warehouse retained for approved period.”

Preliminary assessment: **insufficient**. Gaps include:

1. No proof notices match all SDK versions and data flows.
2. No DENY/WITHDRAW tests or pre-choice SDK init checks.
3. No checks on stale queued events and post-withdrawal consumers.
4. No observed outbound payloads sent to the vendor.
5. Retention is paper-only; no job runs or reconciliations.
6. Android/iOS coverage, versions, environments, and recent changes unspecified.

### 25.4. Gathering Additional Evidence

| Requirement | Supplemental Evidence | Illustrative Outcome |
| --- | --- | --- |
| CLAIM-01 | Purpose register + versioned notice snapshots + data map | VALIDATED for Web v4 |
| CLAIM-02 | Network tests pre-consent and post-DENY on Web/Android | PASS on tested builds |
| CLAIM-03 | Withdrawal tests, queue retries, SDK buffers, worker policy gate | FAILED: worker processes stale events |
| CLAIM-04 | Data contract + outbound tests + vendor config review | PARTIAL: new metadata field needs check |
| CLAIM-05 | TTL config + job outcomes + warehouse scan + restore tests | INCONCLUSIVE: no restore test yet |
| CLAIM-06 | Evidence manifest listing versions/environments/scope | PARTIAL: iOS untested |

### 25.5. Accountable Governance Decision

One cannot state “LearningHub complies with all analytics requirements” while `CLAIM-03` has a failed control, `CLAIM-04/05` remain unverified, and `CLAIM-06` lacks iOS.

Remediation steps:

1. Investigate data processed after user withdrawals and assess relevant obligations.
2. Block/suspend affected optional activities while conditions are unassured.
3. Fix `analytics-worker` to check live choice state at execution and handle revisions/replays.
4. Narrow payloads and verify vendor configs.
5. Test warehouse retention, data rights, and restores.
6. Complete evidence across all in-scope platforms.
7. Update findings, owners, remediation schedules, and conclusions after re-testing.

**Lesson:** a complete dossier is not the one with the most files, but the one enabling defect detection and preventing false claims.

## 26. Practical Exercise: Evaluating an Evidence Dossier

### Prompt

An edtech company makes five claims:

1. Users can withdraw marketing email consent.
2. Deletion requests are handled within scope.
3. Data is not kept past approved retention.
4. No new vendor receives data without privacy review.
5. Personalized recommendations underwent Privacy by Design.

Auditors receive:

| File | Content |
| --- | --- |
| A | Screenshot of “Unsubscribe” page |
| B | CSV listing 50 deletion tickets with `status=DONE` |
| C | PDF retention policy signed a year ago |
| D | Vendor list exported from Procurement six months ago |
| E | Draft DPIA for an old recommendation version |
| F | Current email queue integration test covering only GRANT |
| G | A `PASS/FAIL` table lacking versions, timestamps, or reviewer |

Answer:

1. What extra evidence does each claim need?
2. Which files evidence **design** vs. **live execution**?
3. Why doesn’t an unsubscribe screenshot prove emails stopped?
4. Why isn’t a CSV of DONE tickets proof of data deletion?
5. What is needed to check warehouses, vendors, and backups?
6. Does a retention policy need job tests and exception reviews?
7. Does a six-month-old vendor list cover current SDKs?
8. What does `GRANT=PASS` tell us about DENY/WITHDRAW?
9. What must be recorded about evidence version, timeframe, source, and method?
10. If a control FAILS, how should findings and conclusions be handled?
11. How do you reduce PII exposure risk when gathering evidence?
12. Who generates evidence, who reviews, who approves conclusions, and who remediates?

### Answer Hints

- **Marketing withdrawal:** choice ledger, queue/send-time policy gates, provider outcomes, and DENY/WITHDRAW tests.
- **Deletion rights:** decision/scope, per-target tasks, `APPLIED/VERIFIED`, vendor results, exception checks, and responses.
- **Retention:** per-activity policy, TTL configs, job outcomes, overdue reconciliations, backups/restores.
- **Vendors:** recipient list from live outbound/SDK checks, active reviews/contracts, change gates.
- **Privacy by Design:** alternatives record, necessity/proportionality checks, safeguards, and implementation evidence; a draft DPIA is not a final decision.
- **Weak evidence:** lacking version, scope, provenance, and reviewer cannot support broad claims.
- **Findings:** document gap, risk, owner, remediation, deadline, re-test; **never sign overall PASS**.
- **Protection:** store minimal metadata references, access controls, masking, and retention.

## 27. Checklist for Deploying a Compliance Evidence System

### Requirements and Mapping

- [ ] Catalog of requirements maintained under applicable laws/policies/contracts.
- [ ] Every requirement has a clear control objective, owner, and evaluation criteria.
- [ ] RCE matrix links requirements, controls, evidence, and conclusions.
- [ ] Scope defined by activity, purpose, entity/role, data, platform, and timeframe.
- [ ] Single files or certificates never generalized outside real scope.

### Collection and Verification

- [ ] Evidence register tracks ID, source, version, period, status, owner, reviewer, and limits.
- [ ] Design, implementation, operational, assessment, and remediation evidence distinguished.
- [ ] Evidence tests critical states: unasked, denied, withdrawn, errors, and retries.
- [ ] Tests or runtime records capture outcomes, methods, scope, and reproducible sources.
- [ ] Rules exist defining `VALIDATED`, `STALE`, `INCONCLUSIVE`, and `FAILED`.
- [ ] `API accepted`, `ticket closed`, or `policy approved` never equated with all-target completion.

### Protecting Evidence Itself

- [ ] Avoid placing personal payloads, tokens, IDs, or sensitive data into shared artifacts.
- [ ] Evidence permissions follow task need; access/edit audit trails exist where needed.
- [ ] Retention and disposal/restriction defined per evidence category.
- [ ] Versions and key correction histories preserved with proportionate integrity controls.
- [ ] Evidence references remain retrievable for the required accountability period.
- [ ] Evidence collection never expands processing purposes or surveillance beyond need.

### Operations and Improvement

- [ ] Changes to purpose, schema, vendor, SDK, consumer, or retention trigger evidence review.
- [ ] Release gates separate mandatory legal conditions from internal risk scores.
- [ ] Derived data, vendors, backups, and async paths checked within scope.
- [ ] Sampling methods define inference limits and confidence bounds.
- [ ] Findings carry owners, deadlines, escalation, fixes, and re-test results.
- [ ] Risks/PIAs/DPIAs link to safeguard execution evidence, not just plans.
- [ ] Conclusions approved within authority and disclose uninspected areas.
- [ ] Periodic review and update plans respond to shifting operational conditions.

## Reference Guidance

- **GDPR — Regulation (EU) 2016/679:** [Official text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), reference articles on accountability, subject rights, records of processing, security, and impact assessments within GDPR scope.
- **European Data Protection Board (EDPB):** [Guidelines and documents](https://www.edpb.europa.eu/). Useful for studying accountability, consent, rights, and DPIA principles when GDPR applies.
- **ISO/IEC 27701:** Privacy Information Management Systems; reference for governance, roles, records, and controls. Verify current applicable standard version.
- **ISO/IEC 27001:** Reference for document controls, accountability, evidence, and ISMS audits; does not substitute for privacy obligations.
- **ISO/IEC 29134:** Guidelines for privacy impact assessment; reference for scenarios, outcomes, safeguards, and implementation evidence.
- **Vietnam:** Reconcile against the Personal Data Protection Law, implementing decrees, and sector regulations **in force at processing time**, matching data types, organizational roles, and deployment regions.

These references support study and practice development. No **universal evidence template or “PASS” threshold** automatically confirms compliance with all legal mandates.

## Key Takeaways

**Compliance evidence is not a document pile—it is an accountable verification chain.** Connect **applicable requirements → policies → control objectives → design/implementation → operational outcomes → assessment → scoped conclusions**, with explicit IDs, versions, timestamps, sources, owners, and limitations. Detect **missing, stale, contradictory, or failed-control** evidence rather than using one screenshot, DONE ticket, or signature to claim live operations are complete. Privacy by Design requires **minimizing, access-controlling, time-bounding, and purpose-limiting the evidence store itself**, enabling organizations both to demonstrate accountability honestly and to protect personal data.
