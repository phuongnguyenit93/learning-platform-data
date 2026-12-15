# Periodic Review Established — Production Checklist for Data Classification and Minimization

## 1. What Does "Periodic Review Established" Mean in Production?

**Periodic review established** is a production readiness and operational governance criterion requiring organizations to maintain an **actively executed review process with explicit scope, accountable owners, risk-based schedules or event triggers, formal decisions, verifiable evidence, finding remediation, and effectiveness checks** over how data is classified, collected, accessed, processed, shared, retained, and deleted.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, periodic reviews span the entire data lifecycle: **inventory → classification/labeling → purpose limitation → collection/storage minimization → masking/authorization → recipient sharing → retention/deletion → backups/logs/QA/AI → monitoring and governance**.

Holding a quarterly meeting, presenting dataset slides, or ticking a Jira ticket `DONE` is **insufficient** to satisfy this criterion in production if:
- You do not know whether all relevant data assets sit inside review scope.
- No accountable owner/approver exists.
- Reviewed policy and label versions remain unrecorded.
- Actual runtime controls are never reconciled against requirements.
- Critical findings lack containment, owners, and verified fixes.
- Copies, external systems, and low-traffic jobs are ignored.
- Current review evidence is absent or irretrievable.
- A `"100% reviewed"` score rests on an incomplete denominator.

### 1.1. Expected Outcomes

Learners will be able to:
1. Convert `"periodic review established"` into **observable acceptance criteria**.
2. Define the review universe across data inventories, owners, systems, tenants, vendors, and copies.
3. Design risk-based cadences pairing event-driven triggers with scheduled assurance.
4. Distinguish **review executed**, **decision approved**, **control remediation verified**, and **closure**.
5. Assemble evidence packages inspecting classification, purpose, minimization, masking, IAM, sharing, retention, and deletion.
6. Establish approvals, exceptions, and separation of duties.
7. Draft YAML policies, review registries/schemas, and SQL queries tracking coverage and overdue items.
8. Measure coverage and freshness without mistaking `"nothing spotted"` for `"safe."`
9. Write negative tests catching missing owners, stale labels, vendor blind spots, backups, and multi-tenant leaks.
10. Produce production Go/No-Go verdicts, conditional approvals, and remediation runbooks.

### 1.2. Periodic Review Differs From Continuous Testing

Periodic review serves governance and periodic assurance; **continuous enforcement** via IAM, API authorization, DLP, CI gates, catalogs, and runtime logging remains mandatory. Scheduled reviews never replace blocking policy violations in real time, and automated checks never replace human owners reassessing purpose and retention as business contexts evolve.

### 1.3. Reviews Exist to Reduce Risk, Not Generate Paperwork

Authentic outcomes ensure **data and controls match active risk**, surface drift early, eliminate unneeded sources/copies, preserve auditable proofs, and refine operational ergonomics. Re-ticking identical spreadsheets quarterly without inspecting intervening changes is pure theater, not assurance.

## 2. Production Readiness: Go/No-Go Criteria for Periodic Review

Production operations and releases pass evaluation across explicit gates. `"Go"` requires evidence pinned to the **exact release, system, data scope, owner, and policy version**—never borrowing last year's report from another service.

| Gate | Must Verify | Minimum Evidence | On Failure |
| --- | --- | --- | --- |
| G1 — Scope | Known in-scope assets and copies registered | Inventory version, coverage report | Block or scope exception explicitly |
| G2 — Ownership | Every sensitive asset/workflow holds accountable owner | Owner/approval mappings | Escalate; never self-approve |
| G3 — Cadence | Risk-based schedule with last/next due dates | Approved review plan | Cannot claim active periodic review |
| G4 — Change triggers | Event-driven reviews fire on material edits | CI/catalog/recipient triggers | Tighten temporary guardrails |
| G5 — Classification | Labels match live contents and lineage | Decision record, label versions | Restrict risky exposure, review |
| G6 — Purpose/minimization | Collected/shared fields/rows genuinely necessary | Purpose/field/recipient matrix | Narrow output contracts |
| G7 — Access/masking | IAM, RLS, APIs, exports, BI enforce scope | AuthZ and negative tests | Remediate Critical exposure |
| G8 — Retention/deletion | Lifecycles, holds, and copy dispositions active | Retention registry, verified proofs | Halt unsafe deletion or over-retention |
| G9 — Third-party/AI | Recipients and subprocessors formally approved | Contract/scope reviews, copy ledger | Block unapproved egress |
| G10 — Review execution | Findings, rulings, and sign-offs recorded | Time-scoped review packet | Cannot mark completed |
| G11 — Remediation | Critical issues contained/fixed/risk-accepted | Owners, tickets, verified proofs | No-Go or conditional risk ruling |
| G12 — Assurance | Metrics/coverage/QA validate results independently | Spot checks, synthetic probes | Deny production readiness |

### 2.1. "Scheduled" and "Executed" Are Separate States

A configured cron job that never ran, or a completed meeting lacking formal sign-off, cannot clear a gate. Likewise, a paper review approved while IAM links remain wide open proves zero remediation.

### 2.2. Scope Verdicts Independently

Microservice A may clear G1–G12 while a vendor reporting pipeline lacks mapping. Report **`Scope A = GO; Scope B = BLOCKED`** whenever release boundaries decouple safely—never hide unassessed risks inside one blanket `"done"` checkbox.

### 2.3. Critical Findings Cannot Be Averaged Away

Reviewing 99% of assets while one `Restricted` bucket sits public never makes the estate safe. Enforce risk-based vetoes, escalation, and containment whenever live leaks threaten.

### 2.4. Conditional Go Demands Formal Authority

Findings outside release bounds or guarded by verified timebound mitigations may pursue formal risk acceptance under governance. Delivery teams must never quietly `"accept"` privacy/retention risks beyond their authority, nor present risk acceptance as `"zero issues."`

## 3. Review Universe: What Enters Assessment Scope?

### 3.1. Beyond Primary Production Databases

| Group | Sample Assets Requiring Review |
| --- | --- |
| Operational sources | DB schemas, tables, PII JSON columns, attachments |
| Derived / analytics | ETL extracts, warehouses, BI, notebooks, feature stores |
| Cloud storage | Buckets, object versions, snapshots, cross-region replicas |
| APIs and exports | JSON payloads, CSV/PDFs, signed URLs, webhooks |
| Messaging | Queues, Kafka topics, CDC, DLQs, replay archives |
| SaaS / external | CRMs, helpdesks, logistics, marketing vendors, subprocessors |
| AI / ML | Prompt histories, RAG chunks, embeddings, evals, vendor logs |
| Dev / test | Synthetic fixtures, QA clones, CI logs, HARs, screenshots, Docker volumes |
| Observability | APMs, traces, error logs, SIEMs, metric metadata |
| Recovery / records | Backups, PITR chains, DR restore points, held archives |
| Local / offline | Approved analyst exports, workstation download copies |
| Identity / sharing | IAM groups, roles, public links, privileged grants |
| Governance records | Data catalogs, approvals, contract/retention mappings |

### 3.2. Every Review Scope Carries Metadata

| Field | Meaning |
| --- | --- |
| `scope_ref` | Reproducible identifier |
| `asset_ref` / `copy_ref` | Source and derived representations |
| `tenant_scope_ref` | Relevant tenant/subject/cohort bounds |
| `source_account_region` | Account, environment, storage region |
| `classification` | Sensitivity label and taxonomy version |
| `purpose_ref` | Approved processing purpose |
| `owner_ref` | Accountable decision maker |
| `recipient_scope_ref` | Approved recipients |
| `retention_policy_ref` | Active retention rule |
| `legal_hold_state_ref` | Active holds or preservation duties |
| `last_review_ref` | Most recent approved review |
| `material_change_epoch` | Anchor proving review currency |
| `review_due_at` | Risk-driven deadline |
| `control_verification_refs` | Runtime evidence refs |
| `known_unknowns` | Uninspected gaps |

### 3.3. Surface Blind Spots Explicitly

If sensors cannot scan local analyst notebooks or vendor subprocessor backups, never display `0` issues and call coverage complete. Record **`UNOBSERVABLE`** or **`UNKNOWN`** alongside owners and coverage remediation plans.

### 3.4. Scope Reviews Around Data Flows

A `Confidential` source can fan into support API DTOs, BI aggregates, logs, and SaaS exports. Auditing solely source catalog labels misses **serving surfaces and spawned copies**. Lineage graphs tie controls directly to consumers.

### 3.5. Include Idle and Retired Data Stores

Stopped legacy DBs, seldom-read replicas, and offboarded vendor workspaces still hold sensitive records. Review universes include retained archives and disposal backlogs rather than skipping systems lacking daily traffic.

## 4. Risk-Based Review Cadence

### 4.1. No Single Universal Interval Fits All

Monthly/quarterly/annual intervals serve purely as illustrations. Real cadences must be approved by data owners/governance based on **classification, exposure, data volume, recipients, rate of change, regulatory/contractual duties, incident history, operational criticality, and continuous monitoring coverage**—never assert one fixed period as universal law.

### 4.2. Illustrative Cadence Matrix

| Risk Tier | Examples | Illustrative Periodic Cadence | Immediate Triggers (Do Not Wait) |
| --- | --- | --- | --- |
| Critical | Restricted identities, public risks, cross-tenant exports | Most frequent per policy | New public link, incident, secret leak |
| High | Customer contacts, finance, vendor feeds | Short approved cycle | New fields, contract/purpose shifts |
| Moderate | Internal operational datasets | Longer risk-matched cycle | Schema, ACL, or retention shifts |
| Low | Public-approved catalogs | Content release / low-risk cycle | Unexpected sensitive uploads or link overrides |
| Retained-only | Legal holds, DR, archives | Retention/hold cadence | Hold releases or restore requests |

Periodic cadences never replace CI schema gates pre-release or instant revocation of rogue public links.

### 4.3. Event-Driven Reviews Complement Periodic Cadences

~~~mermaid
flowchart TD
  A["Risk-based periodic review schedule"] --> D["Review case"]
  B["Material-change events"] --> D
  C["DLP/incident/vendor alerts"] --> D
  D --> E["Gather minimal evidence"]
  E --> F{"Enough evidence?"}
  F -->|"No"| G["Unknown/pending + safe handling"]
  F -->|"Yes"| H["Owner review and approved decision"]
  H --> I["Update controls, policies and copies"]
  I --> J["Independent verification"]
  J --> K["Close or keep remediation open"]
  K --> L["Schedule next review / triggers"]
~~~

### 4.4. Change Triggers Requiring Definition

Trigger off-cycle reviews whenever:
- New columns/fields store PII or credentials.
- New ingestion, joins, or derived datasets appear.
- Purpose, legal/contract duties, retention, or legal holds shift.
- New recipients, AI/SaaS vendors, subprocessors, or regions onboard.
- Public links, IAM groups, or cross-tenant policies alter.
- New export APIs, BI dashboards, log payloads, or buckets launch.
- Migrations, restores, or legacy re-imports run.
- DLP alerts, incidents, or anomalous bulk export spikes occur.
- New prod-derived QA/test datasets appear.
- Policies/taxonomies update, or owners/orgs reorganize.

### 4.5. Anchor Cadences to Material Versions

Never read a fresh migration `created_at` timestamp as proof the dataset was just reviewed. Pin `last_reviewed_at` to asset versions/material epochs, policy versions, and content scopes; pure metadata renames leaving content untouched may carry prior approvals forward without full rework.

### 4.6. Emergency Incidents Require Direct Containment

A `Public`-labeled asset discovered leaking live secrets must trigger immediate containment under incident authority rather than waiting for next week's scheduled review. Review and incident workflows intersect yet remain distinct paths.

## 5. Distinguishing Scheduled, Executed, and Verified Reviews

### 5.1. Reviews Are Not a Boolean Flag

A lone `review_completed=true` hides crucial status gaps. Track granular lifecycle states:
1. `SCHEDULED` — planned cadence entry.
2. `DUE` — deadline reached or trigger fired.
3. `IN_PROGRESS` — evidence gathering underway.
4. `EVIDENCE_INSUFFICIENT` — proof missing or incomplete.
5. `DECISION_APPROVED` — authorized owner signed off.
6. `REMEDIATION_REQUIRED` — control, data, or copy fixes pending.
7. `REMEDIATION_VERIFIED` — fixes proven effective in scope.
8. `CLOSED_WITH_EXCEPTIONS` — bounded approved waiver active.
9. `CLOSED_VERIFIED` — closure criteria satisfied in scope.
10. `STALE_AGAIN` — invalidated by subsequent material change.

### 5.2. Illustrative State Machine

~~~mermaid
stateDiagram-v2
  [*] --> Scheduled
  Scheduled --> Due
  Due --> InProgress
  InProgress --> NeedsEvidence
  NeedsEvidence --> InProgress
  InProgress --> DecisionApproved
  DecisionApproved --> RemediationRequired
  DecisionApproved --> ClosedVerified: no required changes
  RemediationRequired --> RemediationVerified
  RemediationVerified --> ClosedVerified: all required targets checked
  RemediationRequired --> ClosedWithExceptions: authorized bounded exception
  ClosedVerified --> Due: next cadence or material change
  ClosedWithExceptions --> Due: expiry or material change
~~~

### 5.3. Approval Decisions Do Not Equal Code Implementation

If a review decides exports must drop raw emails yet service patches remain undeployed, accurate status is **decision approved, remediation open**—never mark production ready just because a policy wiki updated.

### 5.4. Lawfully Retained Assets Can Close Cleanly

DR backups retained under policy or legal holds need not be purged immediately. Record **`retained-with-reason`** with an owner, tight access bounds, and next trigger rather than falsely marking policy-mandated holds as failures.

### 5.5. Approvals Expire Upon Subsequent Changes

Shipping a new API adding sensitive fields right after sign-off invalidates prior review freshness and triggers re-verification over the changed boundary—no sign-off grants eternal immunity.

## 6. Standardizing the Review Evidence Package

### 6.1. Package Template

~~~yaml
production_data_review_package:
  review_ref: REVIEW-TEST-PROD-42
  environment: synthetic-review-example
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  scope_ref: SCOPE-TEST-CUSTOMER-SUPPORT
  reviewed_asset_versions:
    - source_asset_ref: support-cases-v4
      snapshot_ref: test-watermark-42
  baseline_policy_versions:
    classification: classification-v4
    data_sharing: recipient-scope-v3
    retention: support-retention-v2
  review_trigger: scheduled_risk_based
  review_period:
    start: 2026-11-01T00:00:00Z
    end_exclusive: 2026-12-01T00:00:00Z
  owner_ref: protected/data-owner-support
  reviewers:
    - protected/security-reviewer
    - protected/privacy-steward
  evidence_refs:
    - protected/inventory-report/42
    - protected/iam-effective-access-check/42
    - protected/field-projection-tests/42
    - protected/recipient-and-copy-graph/42
  decision_state: in_review
  findings:
    - finding_ref: FIND-TEST-42
      type: classification_drift
      severity: high
      control_owner_ref: protected/app-owner
      remediation_state: pending
  data_cutoff_at: 2026-11-30T08:00:00Z
  contains_raw_customer_payload: false
~~~

IDs and values above are synthetic. Real packages link protected evidence vaults, approval logs, and change systems while keeping raw customer payloads and active secrets out of YAML files and tickets.

### 6.2. Evidence Must Answer Six Questions

**Who** reviewed? **What** sat in scope? **When** and as of what cutoff? **Against which policy versions?** **What findings and decisions emerged?** **Which runtime controls/copies passed verification vs stayed unverified?**

### 6.3. Quality Evidence Requires Provenance

Catalog metrics must state collector grants and coverage, DLP streams used, and exact assets/tenants tested. A screenshot showing `"0 violations"` means nothing when connector tokens expired last week.

### 6.4. Never Retain Raw Evidence Indefinitely

Review metadata itself carries classification, purpose, access, retention, and deletion duties. Store opaque refs, bounded summaries, integrity hashes where appropriate, and protected audit logs—remembering pseudonymized IDs remain linkable and never default to public.

## 7. RACI, Authority, and Separation of Duties

### 7.1. Core Governance Roles

| Role | Primary Accountability |
| --- | --- |
| Executive / data governance sponsor | Ensures review program priority and resourcing |
| Data asset owner | Accountable for classification, purpose, and recipient bounds |
| Data steward | Maintains inventories, schedules, and evidence packets |
| Privacy / records / legal | Assesses obligations, legal holds, retention, and rights |
| Security / SOC | Evaluates DLP findings, exposure, and control assurance |
| API / application owner | Enforces runtime projections, authZ, logging, and exports |
| Data / BI / ML owner | Governs derived tables, small cohorts, training, and RAG |
| Platform / SRE / DBA | Manages IAM, object versions, backups, restores, and copy controls |
| Procurement / vendor manager | Governs external recipients, contracts, subprocessors, and copies |
| HR / training lead | Addresses role competencies when gaps reflect human factors |
| Independent reviewer / audit | Validates traceability, sampling, and evidence integrity |
| Release / change owner | Enforces production go/no-go gates |

### 7.2. Sample RACI Matrix

| Decision | A (Accountable) | R (Responsible) | C (Consulted) | I (Informed) |
| --- | --- | --- | --- | --- |
| Review inventory / classification | Data owner | Data steward | Security / Privacy | Consumers |
| Review purpose & minimization | Business / data owner | Product / data team | Privacy / Security | QA |
| Verify IAM / masking | Application / security owner | Engineering / QA | Data steward | Release owner |
| Retention / legal holds | Records / privacy owner | Records operator | Data owner / DBA | Security |
| SaaS / AI recipient edits | Vendor / business owner | Vendor management | Privacy / Security | Integrations |
| Backup / restore reviews | Platform owner | SRE / DBA | Records / Security | App owner |
| Review cadence exceptions | Governance owner | Steward | Privacy / Security | Release owner |
| Production Go / No-Go | Release authority | Change manager | Data / Security / Privacy owners | Stakeholders |

Real RACI charters must mirror actual corporate authority; this table grants no runtime rights. Holding DBA access never authorizes deciding record deletion or downgrading labels.

### 7.3. Independent Verification for High-Risk Decisions

Releasing formerly `Restricted` data publicly, purging under legal hold disputes, onboarding risky external transfers, or granting high-risk waivers requires independent review per policy. Never let requesters self-approve their own scopes without audited separation.

### 7.4. Offboarded Owners Cannot Trigger Silent Approvals

Trigger owner reassignment on HR/IAM exits, team reorganizations, or vendor changes. Overdue queues abandoned by departed owners must escalate—never auto-flip to `APPROVED`.

### 7.5. Decisions Must Originate From Trusted Authorities

A caller posting `{"review_state":"approved"}` must never forge compliance status. Servers validate authenticated reviewers, roles, policies, exact asset versions, decision rationales, and append-only audits.

## 8. Criteria for Substantive Reviews Over Formalities

### 8.1. Real Checks vs Checkbox Theater

| Area | Checkbox Theater | Substantive Review |
| --- | --- | --- |
| Classification | "Tag hasn't changed" | Inspect source schemas, content drift, provenance, derived copies |
| Access | "IAM roles exist" | Test effective permissions, tenant isolation, case assignments |
| Masking | "UI shows `****`" | Probe APIs, CSVs, PDFs, error logs, and BI for raw leaks |
| Purpose | "Business approved it once" | Reconfirm current purpose, field necessity, recipients |
| Retention | "365-day TTL configured" | Verify holds, purge jobs, backups, restored environments |
| Vendors | "Signed contract exists" | Check actual payloads, subprocessors, deletion scopes, expiries |
| AI | "Approved LLM vendor" | Inspect prompt/RAG scopes, provider retention, tool egress |
| DLP | "Zero alerts fired" | Audit sensor coverage, FP/FN rates, blocked vs leaked deliveries |
| QA | "Uses masked data" | Verify production lineage, synthetic defaults, clone cleanup |
| Incidents | "Ticket closed" | Confirm containment, downstream copies, regression tests |
| Cadence | "Calendar invite exists" | Confirm executed rulings, evidence proofs, verified closures |

### 8.2. Explicit Fail Conditions

Define hard blockers preventing sign-off per control:
- Unapproved external recipients cannot be marked approved.
- Failing cross-tenant isolation blocks release.
- Unchecked legal holds block destructive deletion.
- Vendor `HTTP 202` ACKs never qualify as physical erasure.
- Blind DLP sensors cannot report `"0 leaks."`
- Classifying source v1 never validates v3 after material changes.

### 8.3. Avoid Creating Extra Data Dumps to Perform Reviews

Pulling raw CSVs each quarter solely to audit minimization spawns unnecessary exposure. Rely on trusted catalogs, structured metadata, synthetic negative tests, strictly scoped sandbox sampling, and sanitized audit logs.

### 8.4. Honest `"Unknown"` Outcomes Are Valid and Helpful

Where proof lacks, record **`UNKNOWN_NEEDS_VERIFICATION`**, impact, and owner rather than forcing false `PASS` or bogus alerts. Release verdicts weigh severity, scope, and mitigations rather than raw completion percentages.

## 9. Checklist: Reviewing Classification and Label Freshness

### 9.1. Confirm Labels Match Live Contents

A dataset tagged `Internal` three years ago becomes dangerously mislabeled once new fields add customer phone numbers, precise locations, or live tokens. Compare **labels, taxonomy versions, live schemas/contents, lineage, purposes, and effective audiences**.

### 9.2. Mandatory Questions

- [ ] Does every source and derived asset have an owner and current classification?
- [ ] Do labels bind to **asset versions / material change epochs** rather than mutable filenames?
- [ ] Were free text, JSON blobs, PDFs, images, attachments, and hidden metadata inspected per tool limits?
- [ ] Were PII, financial/ID data, secrets, staff/customer fields, and linkability evaluated?
- [ ] Were new categories, joins, enrichments, and outputs reviewed?
- [ ] Do `UNKNOWN`, `PROVISIONAL`, and `STALE` assets carry explicit interim guards and owners?
- [ ] Do high-risk downgrades and public releases carry independent approvals?
- [ ] Are lineage and propagation tracked between sources and derivatives?
- [ ] Were idle stores, archives, and old object versions included?
- [ ] Does evidence prove label rules actually enforce across IAM, APIs, exports, BI, DLP, and AI?

### 9.3. A Failing Review Example

A `Public` marketing folder contains `banner.png` tagged Public, yet support recently uploaded customer issue screenshots there. Reviewing only the catalog entry `"PUBLIC, reviewed"` without checking content versions and permissions creates a **false pass**.

### 9.4. Correct Labeling Without Control Enforcement Still Fails

Upgrading a catalog tag from `Internal` to `Confidential` while leaving old public URLs active and CSV exports raw finishes the decision—not the production gate. Verify enforcement per consumer alongside existing downloads.

### 9.5. Never Downgrade Purely From "Zero PII Matched"

Detectors miss patterns; hashed and tokenized fields stay linkable; tiny cohorts leak individuals. Downgrades demand proof of valid transformation, context, audience bounds, and owner authority—never trust `no_match` blindly.

### 9.6. Evidence Packet

Include protected source version/hash refs, schema/material diffs, approved labels/handling decisions, owners, policy versions, review timestamps, blind-spot notes, and dependent controls requiring revalidation.

## 10. Checklist: Purpose Limitation and Collection Minimization

### 10.1. Initial Legitimacy Does Not Guarantee Current Necessity

Purposes shift as products, vendors, marketing campaigns, AI features, and contracts evolve. **Use-purpose reviews** ask whether every collected field, event, dataset, recipient, and retention window remains necessary today—classification alone never grants processing rights.

### 10.2. Review Fields, Rows, Events, Cadence, and Retention

| Dimension | Review Question | Common Mistake |
| --- | --- | --- |
| Data fields | Can names, phones, or full addresses be omitted? | Returning full ORM entities |
| Row scope | Bounded to exact tenant, cases, or cohorts? | Full-table exports |
| Timing | Collected prematurely before genuine need? | "Grab everything just in case" |
| Event payloads | Raw IDs pushed across message buses? | Bloated Kafka events |
| Purpose | Clear business question and approved purpose? | Reusing support tickets for ads |
| Recipients | Need-to-know and contract match exact fieldset? | Shipping full CRM to every vendor |
| Storage copies | Lingering intermediate extracts/files? | Unbounded spreadsheet clones |
| Retention | Active purpose, statutory records, expiry enforced? | Resetting timestamps on migration |
| Audits | Safe metadata instead of raw dumps? | Full payloads hitting APM |
| AI / ML | Dataset/model training explicitly approved? | Feeding raw tickets into models |

### 10.3. Field Minimization Example

Analytics needs weekly completed order totals. Outputs need only `week_bucket`, `tenant_approved_group`, and `completed_order_count`—excluding emails, addresses, notes, and national IDs from BI views. Internal staging pipelines might briefly key joins inside restricted enclaves; separate **internal transient processing scopes** from **published output scopes**.

### 10.4. Catching Purpose Drift and New Contracts

- [ ] Data assets mapped end-to-end (`asset → purpose → owner → recipients`)?
- [ ] All new product/business use cases since last review audited?
- [ ] Requests and exports enforce field allowlists and row scoping?
- [ ] Secondary uses (AI, marketing, vendor analytics) separately reviewed?
- [ ] Temporary extracts carry provenance and strict TTLs?
- [ ] Analytics checked for small-cohort / re-identification risk?
- [ ] Dropped fields purged across APIs, forms, exports, and copy pipelines?
- [ ] Ended purposes trigger retention/disposition reviews?
- [ ] Exceptions pin scope, expiry, owner, and compensating controls?
- [ ] Proof of removed fields captured without cloning raw customer data?

### 10.5. Decisions Must Drive Concrete Changes

Deciding `"drop birth_date from delivery checkouts"` spans UI forms, API validators, DB persistence, event contracts, vendor payloads, log schemas, and legacy copies. A decision lacking implementation owners, versions, and verification tests is not remediation.

## 11. Checklist: Access Minimization and Effective Permissions

### 11.1. Audit Effective Access, Not Documentation Claims

A catalog reading `"Support reads assigned tickets only"` collapses if DB service principals hold global `SELECT` and APIs accept spoofed `tenant_id`s. Inspect authentication, authorization, assignments, IAM inheritance, RLS, DB grants, and alternate export paths.

### 11.2. Layered Permission Checks

| Layer | Must Inspect | Evidence |
| --- | --- | --- |
| Identity | Active staff, contractors, service principals | Trusted role/entitlement snapshot |
| Human roles | Need-to-know, least privilege, raw-reveal gates | Signed role reviews |
| Tenant | Tenant A blocked from reading/writing B | Negative integration tests |
| Row | Case-assignment / user scoping enforced | Query/endpoint readback |
| Column | Sensitive columns masked/omitted per policy | DTO/CSV/PDF inspections |
| Share links | Named principals vs anyone-links, expiries | Effective audience scans |
| Services | Unused keys and legacy credentials | Rotation/revocation logs |
| Databases | Owners, admins, backup/restore grants | DB permission readback |
| Cloud | Bucket/account/region/public ACL exposure | Cloud IAM/policy outputs |
| Vendors | Vendor staff, APIs, and nested grants | Contract and access mappings |
| Break-glass | Justification, tight bounds, TTL, audit | Session and post-use audits |

### 11.3. Inspect Internal Privileged Bypasses

Admins need access for outages and restores—always backed by justification, time bounds, audit logs, and post-use reviews. `"Admins are trusted"` never replaces least privilege or purpose controls.

### 11.4. Negative Tests Matter More Than Happy Paths

- Tenant A reading Tenant B → must `DENY`, never return masked B.
- Unassigned support user fetching full case → `DENY`.
- Terminated contractor holding cached token → revoke/expire cleanly.
- Object tagged `Confidential` inside a public parent folder → detect/lock down.
- Tenant A AI user retrieving Tenant B chunks → `DENY`.
- Read-only analyst calling sensitive bulk export → scope/field `DENY`.
- Cloud scanner lacking permissions → mark `UNKNOWN`, never conclude zero public buckets.

### 11.5. Periodic Entitlement Reviews Need Enforcement Proof

Reviewers must compare grants against current roles, real usage, and expiries rather than rubber-stamping lists. Orphan accounts require verified revocation proofs rather than closing tickets upon sending IAM requests.

## 12. Checklist: Masking, Redaction, and Output Contracts

### 12.1. Inspect All Egress Paths Capable of Carrying Raw Data

| Output | Minimum Checks |
| --- | --- |
| Web UI / mobile | Role-based masking, clipboard/download guards |
| REST / GraphQL / gRPC | Dedicated DTO projections, field-level authZ |
| CSV / XLSX / PDF | Matched scopes, zero hidden sheets/text layers/metadata |
| Emails / messages | Templates, attachments, recipient checks |
| BI / reports | Drill-downs, raw CSV exports, small cells |
| Logs / errors / traces | Zero raw bodies or PII in exceptions |
| Webhooks / events | Minimal payloads, authorized subscribers |
| AI prompts / retrieval | Scoped contexts, approved providers |
| Search / caches | Snippet scopes and runtime authZ |
| Backups / restores | Restricted access, current policy reconciliation |

### 12.2. Safe JSON Output Example

Isolated test input fixture:

~~~json
{
  "tenantRef": "TENANT-TEST-A",
  "customerRef": "SUBJECT-TEST-A1",
  "name": "Sample Person",
  "email": "sample.person@example.invalid",
  "phone": "+84000001234",
  "ticketText": "Synthetic contact marker: SYNTHETIC_PRIVATE_42"
}
~~~

Output for an authorized support role in a scoped task:

~~~json
{
  "customerRef": "SUBJECT-TEST-A1",
  "phoneHint": "****1234",
  "caseStatus": "OPEN"
}
~~~

Never treat this shape as universally allowed: unauthorized roles receive **no row at all**. Probe free text, alternate JSON routes, logs, and exports to confirm markers never leak outside approved scopes.

### 12.3. Never Equate `****` With Anonymization

Last-four digits, hashes, stable pseudonyms, and combined quasi-IDs remain linkable. Publishing `"masked data"` publicly demands threat modeling, recipient/purpose scrutiny, exact version checks, and formal authority rather than casual declassification.

### 12.4. Checklist

- [ ] Newly added endpoints and fields since last review discovered?
- [ ] Field allowlists and client/tenant authZ tested cleanly?
- [ ] Masking enforced consistently across JSON, CSV, PDF, logs, webhooks, and BI?
- [ ] PDF/image redaction removes underlying content structurally rather than painting black shapes?
- [ ] Free text and embedded JSON scanned or allowlisted?
- [ ] Logs, APMs, and traces omit raw requests/responses and tokens?
- [ ] Synthetic markers probed across CI and negative test suites?
- [ ] Recipients, purposes, and fieldsets checked prior to external delivery?
- [ ] Masking failures assigned owners alongside historic copy remediation plans?

### 12.5. Report Scoped Behavior Instead of `"Masking Enabled"`

State cleanly: **masking verified for named roles, data categories, endpoints, versions, and tests**, plus unknowns. Masking UI screens while APIs still allow raw file downloads fails production gates.

## 13. Checklist: Label Propagation and Derived Data

### 13.1. Classification Follows Transformations

Aggregating a `Confidential` source into reports alters presentation yet still requires reviewing granularity, provenance, labels, and recipients. Stripping tags off exported CSVs never makes them `Public`; joining two low-risk tables can spike re-identification risk.

### 13.2. Dependency Graph

~~~mermaid
flowchart LR
  A["Operational sources"] --> B["CDC / ETL"]
  B --> C["Warehouse / analytics"]
  C --> D["BI / export"]
  A --> E["API / event payload"]
  A --> F["Object storage versions"]
  F --> G["Search / RAG index"]
  E --> H["Vendor / SaaS"]
  I["Classification policy and review"] --> J["Versioned data lineage"]
  J --> B
  J --> C
  J --> D
  J --> E
  J --> F
  J --> G
  J --> H
~~~

### 13.3. Receipt Acknowledgement Differs From Enforcement Propagation

A pipeline acknowledging `classification_changed` with HTTP 200 proves message delivery—not that cloud bucket ACLs tightened, search indexes rebuilt, raw exports stopped, or old downloads were addressed. Verify **per-consumer actions and states**.

### 13.4. Reviewing Transformations

- [ ] Derived datasets record clear source lineage and owners?
- [ ] Labels and handling re-evaluated after joins, groupings, redactions, or tokenizations?
- [ ] Source sensitivity upgrades trigger downstream reassessments?
- [ ] Object versions and exports carry metadata and manifests?
- [ ] BI, ML, and RAG pipelines enforce current permissions and purposes?
- [ ] Small-cohort, differencing, and linkability risks assessed?
- [ ] Caches and search indexes invalidated when controls tighten?
- [ ] External recipients notified when required handling changes?
- [ ] Consumer failures, replays, and out-of-order updates reconciled?
- [ ] Avoid claiming all consumers clean while inventory remains incomplete?

### 13.5. Valid Reviews Do Not Require Changing Every Label

When source changes alter only benign metadata without impacting content, purpose, or lineage, reviewers can validly confirm current classifications with recorded rationales and version links. The objective is **substantiated rulings**, not forced label churn.

## 14. Checklist: Retention, Deletion, and Legal Holds

### 14.1. Tie Retention to Purpose and Obligations

Never impose one static expiry across all `Confidential` records. Categories, purposes, legal/contract duties, and holds vary. Inspect **policy versions, start anchors, expiry triggers, exceptions, live lifecycle job outputs, and copy propagation**.

### 14.2. Audit Questions

| Topic | Question |
| --- | --- |
| Purpose active? | Still needed for approved business operations? |
| Start anchor | Starts at creation, last activity, or case closure? |
| Policy mapping | Mapped accurately to approved retention schedules? |
| Legal holds | Any holds, expirations, or releases requiring action? |
| Deletion eligibility | Obligations expired and cleanup authorized? |
| Soft vs hard delete | Flagged inactive or verified disposed? |
| Async vendors | Request accepted (`202`) or scoped completion verified? |
| Backups | Which restore points remain valid under DR/holds? |
| Derived copies | Do vendors, BI, QA, logs, and exports enforce distinct expiries? |
| Re-import | Could CDC or restores resurrect deleted subjects? |
| Evidence | Target, version, operation, and verification refs recorded? |
| Unknowns | Which vendor/recipient scopes remain unconfirmed? |

### 14.3. One Delete Action Never Covers All Record Types

Wiping entire backups over one erasure request breaks legal holds and DR continuity; hoarding raw logs forever `"for audit"` over-retains PII. Separate **active sources, archives, backups, subject data, and minimal protected audits** into independent obligations.

### 14.4. Accurate State Sample

~~~yaml
retention_review_example:
  asset_ref: test/customer-support-cases
  policy_version: retention-v3
  source_disposition: verified_for_active_table_scope
  backups:
    state: retained_to_approved_expiry
    restore_requires_current_deletion_ledger: true
  external_saas_copy:
    state: pending_vendor_confirmation
    owner_ref: vendor-governance
  evidence_ref: protected/retention-review/42
  all_physical_copies_deleted: not_claimed
~~~

### 14.5. Checklist

- [ ] Data past purpose evaluated for disposition or `retained-with-reason`?
- [ ] Retention clocks preserve original lifecycle anchors rather than resetting on migration?
- [ ] Holds and record exemptions verified under proper authority?
- [ ] Deletion jobs enforce manifests, least privilege, idempotency, and safe stop rules?
- [ ] Neither `DELETE_REQUESTED` nor HTTP 202 misrepresented as `VERIFIED_DELETED`?
- [ ] Replicas, versions, logs, SaaS, and backups reconciled?
- [ ] Restores and replays enforce deletion ledgers and active access rules?
- [ ] Shared KMS keys and multi-tenant backups protected from reckless destruction?
- [ ] Lawfully retained archives minimized to approved subsets where feasible?
- [ ] Deletion proofs spawn zero fresh raw PII copies?

### 14.6. Handling Retention Findings Safely

When reviews expose overdue records, repair policy mappings, tighten ACLs, and schedule authorized workflows—never run ad-hoc destructive SQL in production solely to clear a checklist `"overdue"` flag. Secure records/privacy approvals and execute safely in batches.

## 15. Checklist: Backups, DR, Restores, and Data Copies

### 15.1. Regular Copy-Inventory Checks

Even clean primary DBs fail compliance if legacy snapshots, manual exports, remote replicas, laptops, CI artifacts, or vendor copies persist needlessly. Track **lineage, data class, owner, access, purpose, retention, and disposition state** per copy.

### 15.2. Auditing Each Copy Type

| Copy Type | Specific Risk | Expected Proof |
| --- | --- | --- |
| Primary DB | Mis-scoped data or retention | Catalog + live authZ |
| Read replicas | Forgotten read paths/grants | IAM and consumer inventories |
| Manual snapshots | Missing lifecycle/expiry | Snapshot registry and expiries |
| Immutable backups | Hold/DR vs over-retention | Formal retention/hold approvals |
| Cross-region restore points | Residency and transfer violations | Approved region/copy maps |
| QA clones | Prod-derived PII and stale TTLs | Synthetic provenance / cleanup |
| Local exports | Laptop/notebook raw files | Approved transfers and disposal |
| CSV object versions | Noncurrent raw versions linger | Version listings and lock checks |
| Search caches/indexes | Snippets outlive source deletes | Invalidation and ACL tests |
| Kafka / DLQs | Replay resurrects erased records | Retention and replay barriers |
| Third-party SaaS | Unseen internal backups/subprocessors | Contracts and scoped receipts |
| AI histories/embeddings | Source text retained or linkable | Provider purpose/retention reviews |
| Incident forensics | Must stay restricted and scoped | Valid hold/TTL records |

### 15.3. Restore Drills Must Verify Data Protection

A green DR drill landing in QA with public bucket defaults or re-exposing deleted users fails data protection. Standard restore flow:
1. Boot strictly inside quarantine.
2. Verify snapshot, version, purpose, and owner.
3. Reapply current labels, IAM, and tenant bounds.
4. Apply current deletion ledgers/tombstones suppressing deleted subjects.
5. Verify masking, logs, and read/export gates.
6. Open approved workloads only post-verification.
7. Register restored copies, TTLs, and post-drill cleanup proofs.

### 15.4. Never Wipe Lawful Backups Just to Hit KPIs

Backups serving active DR or legal holds must remain protected. Passing reviews can validly conclude **retained with justification, restricted rights, and scheduled re-review** rather than forced physical erasure—while truly obsolete unheld backups must enter disposal.

### 15.5. Checklist

- [ ] Inventory spans object versions, replicas, regions, vendors, and QA?
- [ ] Every copy lists owner, purpose, classification, retention, and hold status?
- [ ] Ad-hoc debug/migration raw copies prevented?
- [ ] Provider-specific deletion states verified?
- [ ] Restore tests verify ACLs, labels, and deletion ledgers?
- [ ] Stale accounts, roles, legacy APIs, signed URLs, and shares closed?
- [ ] Pending external downloads and recipient copies tracked?
- [ ] Plans defined for backup hold releases and expirations?
- [ ] Zero `"all erased"` claims based solely on primary row deletion?
- [ ] Copy minimization trends compared cleanly against prior review cycles?

## 16. Checklist: Logs, Telemetry, QA, and Non-Production Data

### 16.1. Telemetry and CI Silently Multiply Sensitive Copies

App logs, APM spans, HTTP captures, CI failure bundles, screenshots, and HAR files often dodge inventories. Upgrading middleware can start shipping raw PII into SIEMs or vendors despite compliant DB masking.

### 16.2. Auditing Log Allowlists

| Event | Safe Minimal Metadata | Avoid Capturing |
| --- | --- | --- |
| API export decision | Opaque request ref, data class, outcome, reason | Full CSV, phone, email |
| Unauthorized read | Actor/tenant opaque refs, route, decision | Raw customer rows |
| Deletion job | Manifest/target refs, scope, provider receipt | Deleted raw payloads |
| Classification review | Asset/policy/version, reason, reviewer ref | Raw contact screenshots |
| CI runs | Synthetic marker presence/absence | Production dumps in artifacts |
| DLP incident | Observation ref, scope, outcome/confidence | Raw signed URLs or live tokens |
| AI tool egress | Approved tool class, projection ref, verdict | Full raw prompts or ticket text |

Opaque refs remain linkable internally—enforce RBAC, retention, and purpose rather than assuming metadata is anonymous.

### 16.3. QA / Dev Review

- [ ] Test suites default to traceable synthetic data?
- [ ] Prod-derived exceptions carry owners, tight ACLs, TTLs, and verified masking?
- [ ] QA clones, volumes, and snapshots hold verified cleanup evidence?
- [ ] CI logs, HARs, screenshots, and reports use synthetic markers rather than real PII?
- [ ] Git histories, forks, container layers, and artifacts scanned for legacy committed data/secrets?
- [ ] Verbose debug logging disabled/narrowed pre-production?
- [ ] AuthZ/masking suites cover multi-tenant negative tests?
- [ ] Developer AI tools receive zero active secrets or production dumps?
- [ ] Vendor telemetry obeys contract purposes?
- [ ] Scanner capability gaps explicitly reported rather than mistaking silent scans for safe?

### 16.4. Synthetic Marker Regressions

~~~yaml
safe_test_fixture:
  tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
  subject_ref: SUBJECT-TEST-A1
  email: sample.person@example.invalid
  phone: "+84000001234"
  private_marker: SYNTHETIC_PRIVATE_MARKER_42
  expected:
    raw_marker_in_public_api: false
    raw_marker_in_csv_for_unapproved_role: false
    raw_marker_in_logs_or_traces: false
    cross_tenant_access: denied
    test_assets_cleanup: verified
~~~

Controlled CI verifies synthetic markers stay absent from forbidden sinks. Passing confirms regression coverage along known flows rather than claiming 100% recall across unknown leaks.

### 16.5. Use Reviews to Fix Developer Ergonomics

If engineers routinely dump raw production tables to debug, tooling lacks safe fixture generators—not just training. Reviews should drive engineering upgrades: safe log schemas, synthetic data generators, protected debugging sandboxes, CI DLP checks, and clean escalation paths.

## 17. Checklist: SaaS, Cloud, Vendors, and AI/LLM

### 17.1. Trace Downstream Recipients, Never Stop at Internal DBs

A CRM-to-vendor sync approved last year can drift across fields, subprocessors, retention clauses, or regions. A new LLM assistant might pull tickets outside approved tool specs. Reviews must inspect **live transfers, recipients, contracts, current purposes, subprocessors, logs, and historic copies**.

### 17.2. Vendor Review Matrix

| Area | Must Inspect | Evidence |
| --- | --- | --- |
| Approved recipient | Org, workspace, and app identity | Contract / recipient registry |
| Purpose | Service delivered and data justification | Approved purpose ref |
| Field / row scope | Payloads strictly necessary and minimal? | API/event mappings + payload tests |
| Authentication | Tokens, guests, service principals | Entitlement and rotation logs |
| Sharing | Anyone-links, file shares, bulk exports | Effective permission checks |
| Data location | Approved processing regions and subprocessors | Contracts and technical maps |
| Retention | Active storage, backups, holds | Provider policies and receipts |
| AI processing | Prompt, history, training opt-out, tool settings | Verified vendor config & risk checks |
| Deletion | Requests, ACKs, verification scopes | Provider receipts and follow-ups |
| Incident handling | Breach notice and escalation duties | Contracts and runbooks |
| Contract updates | Amended terms, expiries, subprocessor notices | Change-triggered reviews |

### 17.3. Multi-Layer AI / RAG Review

- [ ] Models, tools, and providers approved per exact purpose and data class?
- [ ] Prompt builders enforce field projections and minimization?
- [ ] Unneeded raw tickets, secrets, and internal-only docs kept off vendor wires?
- [ ] RAG queries enforce live tenant/user/document ACLs at retrieval time?
- [ ] Chunk and vector metadata checked for sensitivity and linkability?
- [ ] Model training and eval datasets track provenance and retention?
- [ ] Tool invocations blocked from exporting raw data outside caller bounds?
- [ ] Provider histories, logs, and subprocessors covered by contracts and retention reviews?
- [ ] Outputs and caches validated and blocked from public sharing?
- [ ] Negative tests cover unauthorized cross-tenant retrieval and egress?

### 17.4. "AI Tool Approved" Never Means Open Season on All Data

An LLM approved for drafting public marketing copy lacks permission to ingest restricted medical, financial, or customer data. Reviews inspect exact **purpose–category–recipient bindings** and live settings rather than vendor brand names alone.

### 17.5. Track Unverified External Copies Explicitly

When a vendor erases active rows yet holds older backups under retention, mark **`partial with retained/pending scope`** rather than `"all deleted."` Never guess hidden replica counts unconfirmed by vendors—report unknowns alongside contractual duties.

## 18. Multi-Tenant, Multi-Region, and Special Data Constraints

### 18.1. Never Hide Tenant-Specific Gaps Under Generic Checklists

Shared DBs using RLS fail when export workers omit tenant filters, and enterprise tenants often mandate stricter confidentiality terms. Separate **shared infrastructure baselines** from **tenant-specific authorization, purpose, and retention rules**.

### 18.2. Mandatory Multi-Tenant Checks

| Scope | Check |
| --- | --- |
| Tenant identity | Resolved strictly from trusted auth, never client payloads |
| Row isolation | Tenant A cannot read/write Tenant B records |
| Column access | Strictly authorized roles see raw columns |
| Shared aggregates | No cohort-B inference via grouping or differencing |
| Shared backups | Deleting Tenant A never destroys Tenant B |
| Cross-region copies | Approved storage locations, replication, retention |
| Subject requests | Scoped cleanly by subject, tenant, and lawful holds |
| Vendor transfers | Data categories and tenant scope approved |
| AI RAG | Retrieval never leaks cross-tenant chunks |
| Audits / reports | Tenant A never views Tenant B review findings or proofs |

### 18.3. Policy-Versioned Tenant Differences

When a tenant signs an updated processing addendum narrowing exports or storage regions, propagate edits across IAM, BI, and vendors under versioned rulings rather than editing a catalog label alone.

### 18.4. Never Sum Multi-Tenant Shares Into Global Asset Totals

A shared asset reviewed across Tenant A and Tenant B appears in both tenant reports; summing tenant-scoped rows double-counts global assets. Declare exact metric grain, aggregation logic, and scope.

### 18.5. Data Residency and Local Mandates

Never assume cross-region rules stay identical everywhere. Reconcile **policies, contracts, and applicable law** against actual architectures, escalating uncertainties to Privacy/Legal rather than auto-approving regional transfers.

## 19. DLP, Incidents, and Continuous Monitoring Inside Review Cycles

### 19.1. Alert Counts Never Equal Assurance

DLP flags email/endpoint/cloud/SaaS/API egress, yet **raw alerts ≠ validated incidents ≠ confirmed disclosures**. Zero alerts while CASB API tokens sat expired proves zero protection.

### 19.2. Verifying Detection Health

- Which sensors actively cover production accounts, channels, and regions?
- Did rule versions shift mid-period?
- Were false positives and false negatives formally reviewed?
- Did dropped events, queue lags, stale collectors, or broken integrations occur?
- When mislabeled assets surfaced, did classification reviews fire?
- Did near-misses report manually outside automated sensors?
- Do blocking rules enforce pre-transfer rather than alerting afterward?
- Are pending triage cases kept out of verified stats?
- Do root-cause fixes carry automated tests and evidence?
- Do incident responders track external recipients and spawned copies?

### 19.3. Post-Incident Reviews Trigger Holistic Audits

If customer contacts leak on a public bucket, review simultaneously:
1. Label/lineage accuracy?
2. Why sharing IAM allowed public reads?
3. Whether exports genuinely needed raw contacts?
4. DLP coverage and detection latency?
5. Affected copies, versions, and recipients?
6. Whether authorized containment finished?
7. How retention/holds impact cleanup?
8. Missing CI regressions and dashboard alerts?
9. Assigned owners and next re-review dates?

### 19.4. Never Blindly Erase Incident Evidence

Legal/security holds often protect forensic artifacts for set timeframes. Minimization reviews never mean `"wipe all logs today"`—review purpose, retention, and holds under authority while locking down sensitive evidence access.

### 19.5. Calibrate Conclusions to Evidence Confidence

Gateway blocks justify `"attempted unapproved egress blocked,"` never `"confirmed breach,"` and closing an incident never guarantees downloaded client copies vanished. Keep evidence grades and unknowns prominent.

## 20. Operational Review Scheduling: From Calendar to Verified Closure

### 20.1. Ground Calendars in Asset Inventories

~~~text
Asset catalog + owner + risk classification + purpose + recipient
  -> risk-based cadence and review_due_at
  -> event-driven review signals
  -> review case assignment and protected evidence
  -> owner/SME decision with policy version
  -> remediation tasks across affected controls/copies
  -> per-target verification and exceptions
  -> scoped closure, next review and metrics
~~~

### 20.2. Overdue Reviews Never Auto-Close

Passing `review_due_at` with no sign-off marks **`OVERDUE`** or **`PENDING_OWNER`**—never auto-close. Escalate per risk/ownership and restrict risky exports while awaiting review where policy mandates.

### 20.3. Account for Business Calendars and Staff Turnover

Employee exits, contractor roll-offs, org splits, and migrations must never orphan tasks. Owner registries need fallback delegates and reassignment hooks; never force reviewers lacking valid access to sign off blindly.

### 20.4. Sequence Dependencies Cleanly

Label upgrades may block public shares immediately; retention updates require testing deletion workers; vendor amendments may pause transfers until compliant. Separate **pre-release blockers** from **timebound follow-ups under bounded risk**.

### 20.5. Review Windows vs Observation Cutoffs

A 01–30 Nov review cycle might gather evidence through 05 Dec. State **review window, data cutoff, approval timestamp, and asset versions** clearly rather than blending post-cutoff events into the period.

### 20.6. Review the Review Program Itself

Audit inventory coverage, overdue queues, ownership gaps, alert noise, toil, and fix durability. If weekly meetings merely copy-paste old verdicts, fix the system design instead of scheduling more meetings.

## 21. Policy-as-Code for "Periodic Review Established"

~~~yaml
periodic_data_protection_review_policy:
  policy_id: production-periodic-data-review
  version: 2026-11-30-v1
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner: data-governance
  status: illustrative_design_not_provider_executable

  asset_scope:
    inventory_source: trusted_data_catalog_and_copy_registry
    include:
      - operational_databases
      - object_versions_and_replicas
      - api_and_export_contracts
      - messaging_and_cdc
      - analytics_bi_ml
      - cloud_and_saas_recipients
      - ai_rag_data_and_tool_egress
      - backups_archives_restore_targets
      - logging_telemetry
      - dev_test_ci_artifacts
    unknown_unobserved_targets: report_not_zero
    tenant_and_region_memberships: preserve

  review_cadence:
    selected_by: risk_policy_and_data_owner
    asset_risk_inputs:
      - classification
      - approved_purpose
      - exposed_audience
      - change_frequency
      - critical_dependencies
      - recipient_and_subprocessor_risk
      - legal_retention_and_hold
      - incident_history
    universal_fixed_interval: not_assumed
    periodic_check_complements_material_change_triggers: true

  event_triggers:
    - source_schema_or_content_material_change
    - purpose_or_legal_contract_change
    - new_recipient_export_vendor_ai_provider
    - classification_or_taxonomy_change
    - iam_rbac_or_public_link_change
    - retention_hold_or_deletion_policy_change
    - backup_restore_or_migration
    - dlp_incident_or_control_failure
    - new_data_copy_or_unclassified_asset
    - owner_or_privileged_role_change

  review_package:
    required:
      - exact_scope_and_asset_versions
      - tenant_and_recipient_scope
      - policy_versions_and_data_cutoff
      - approved_purpose_and_minimization_evidence
      - classification_and_access_evidence
      - masking_api_export_negative_tests
      - retention_hold_and_copy_inventory
      - external_vendor_and_ai_review
      - reviewer_identity_and_decision_reason
      - remediation_and_verification_targets
      - unresolved_unknowns_and_exceptions

  decisions:
    approved_with_no_changes: allowed_with_evidence
    remediation_required: cannot_be_reported_as_verified
    unknown_or_unobserved: pending_and_escalate
    current_high_risk_exposure: containment_and_incident_path
    high_risk_downgrade: independent_authorized_review
    exception: scope_reason_owner_expiry_audit_required
    auto_approve_from_calendar_event: prohibited

  production_gates:
    critical_tenant_authorization_failure: block
    unapproved_external_sensitive_export: block
    data_at_risk_public_exposure: contain_then_review
    legal_hold_uncertainty_before_destructive_delete: block
    missing_critical_owner_or_inventory: review_blocker
    verified_remediation_for_mandatory_controls: required
    risk_acceptance_authority: independent_approved_process

  evidence:
    raw_customer_payload_in_review_system: prohibited
    raw_signed_links_or_active_credentials_in_logs: prohibited
    protected_metadata_refs: required
    decision_and_policy_versions: required
    corrections_and_exceptions: auditable
    learning_analytics_privacy: enforce
    retention_policy_ref: governance-review-evidence-retention

  monitoring:
    report:
      - current_review_coverage
      - overdue_sensitive_assets
      - unowned_and_unclassified_assets
      - approved_decisions
      - remediation_verified_rate
      - unresolved_critical_findings
      - copy_and_vendor_unknowns
      - sensor_and_inventory_freshness
    denominator_and_time_basis: explicit
    no_zero_risk_claim_without_scope_evidence: true
~~~

This YAML is **not directly executable** inside cloud IAM, SIEMs, or LMS tools. Real enforcement requires decision engines, adapters, approval workflows, IAM, catalogs, evidence vaults, and runtime verification tests.

### 21.1. Policy Precedence Rules

1. Unauthenticated identity/asset/tenant → zero auto-approval.
2. Material change invalidates prior review → reopen per risk.
3. Live high-risk exposure → immediate containment and incident path without waiting for scheduled cadence.
4. Legal hold uncertainty → block irreversible deletion pre-review.
5. Approved decision lacking verified controls → remediation pending, never `PASS`.
6. Scoped expiring exceptions never grant open data permissions.
7. Inventory/telemetry outage → mark unknown/coverage gap, never `count=0`.
8. Mark completed strictly for **verified scopes and live evidence**.

### 21.2. Version Policies to Reproduce Historical Rulings

Preserve policy versions alongside past decisions and transition mappings when cadences or taxonomies evolve—never retroactively pretend 2025 reviews evaluated 2026 rules.

## 22. Review Orchestration Architecture and State Management

### 22.1. Decouple Scheduling, Decisions, and Enforcement

~~~mermaid
flowchart TD
  A["Asset & copy inventory"] --> D["Review scheduler"]
  B["Risk policy/cadence"] --> D
  C["Material-change and incident signals"] --> D
  D --> E["Review case registry"]
  E --> F["Evidence adapters"]
  F --> G["Owner/SME review and approval"]
  G --> H["Decision registry"]
  H --> I["Remediation tasks"]
  I --> J["Runtime control verification"]
  J --> K["Scope closure and metrics"]
  L["IAM/API/DLP/Retention/Vendor controls"] --> J
  K --> D
  M["Security incident path"] --> I
~~~

### 22.2. Review Engines Must Never Hold Unchecked Delete Authority

Schedulers open cases and gather safe evidence; executing IAM mutations or purges requires dedicated **policy approvals**, least privilege, scope guards, and change controls so a review flag never drops a database directly.

### 22.3. Review Case Lifecycle Pseudocode

~~~text
onScheduledOrMaterialTrigger(assetRef, trigger):
    asset = inventory.requireTrustedAsset(assetRef)
    policy = approvedRiskPolicy(asset.classification, asset.purpose)
    if trigger.isMaterial or now >= policy.nextReviewDue:
        case = reviewRegistry.openOrMergeCase(
            assetRef = asset.stableIdentity,
            assetVersion = asset.materialVersion,
            triggerRef = trigger.trustedRef,
            policyVersion = policy.version
        )
        case.assignOwner(asset.currentOwner)
        if asset.unknownSensitiveScope or trigger.currentExposureRisk:
            case.markPriorityForReviewAndContainment()
        else:
            case.markReviewRequired()
        scheduleEvidenceCollection(case, restrictedMinimalMetadataOnly)
    else:
        recordNonmaterialTriggerWithReason(assetRef, trigger)

onReviewDecision(case, decision, reviewer):
    assert trustedReviewerAuthorizedFor(case.scope, decision)
    assert decision.referencesCurrentAssetAndPolicyVersion()
    assert decision.includesReasonAndRequiredEvidence()
    preserveAuditedDecisionHistory(case, decision)
    createScopedRemediationTasks(decision.impactedControlsAndCopies)

closeReview(case):
    assert decisionApprovedOrAuthorizedException(case)
    assert requiredControlVerificationCompleteOrApprovedBoundedException(case)
    assert knownCriticalUnknownsHandledByPolicy(case)
    markScopedResult(case, dataCutoff, evidenceRefs)
    computeNextReviewFromRiskPolicyAndMaterialEpoch(case)
~~~

Educational workflow illustration only. `markPriorityForReviewAndContainment` routes through incident/ops authorities rather than wiping or locking resources blindly.

### 22.4. Idempotency and Concurrent Reviewers

Schema updates can emit duplicate signals; deduplicate by stable `(asset, version, trigger)` keeping merge trails. If release v5 ships while reviewers examine v4, catch optimistic version drift and re-evaluate instead of last-write-wins.

### 22.5. Missing Scanner Permissions Never Mean Absent Assets

Expired API tokens returning empty asset lists must trigger health alerts, region/pagination checks, and stale-freshness flags—never deleting assets from inventories.

## 23. SQL Metadata Schema for Periodic Reviews

### 23.1. Reference Schema

~~~sql
-- PostgreSQL example for isolated metadata review system.
-- Never store raw customer rows inside review tables.
CREATE TABLE data_review_assets (
  asset_ref text PRIMARY KEY,
  current_material_version text NOT NULL,
  owner_ref text,
  classification text NOT NULL,
  classification_policy_version text NOT NULL,
  purpose_ref text NOT NULL,
  risk_tier text NOT NULL,
  review_due_at timestamptz,
  last_review_ref text,
  inventory_state text NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE data_review_cases (
  review_ref text PRIMARY KEY,
  asset_ref text NOT NULL REFERENCES data_review_assets(asset_ref),
  reviewed_asset_version text NOT NULL,
  trigger_code text NOT NULL,
  review_policy_version text NOT NULL,
  status text NOT NULL,
  owner_ref text,
  opened_at timestamptz NOT NULL,
  approved_at timestamptz,
  cutoff_at timestamptz,
  decision_reason_code text,
  protected_evidence_ref text
);

CREATE TABLE data_review_control_targets (
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  control_ref text NOT NULL,
  control_kind text NOT NULL,
  required_state text NOT NULL,
  observed_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (review_ref, control_ref)
);

CREATE TABLE data_review_findings (
  finding_ref text PRIMARY KEY,
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  severity text NOT NULL,
  issue_code text NOT NULL,
  owner_ref text,
  remediation_state text NOT NULL,
  due_at timestamptz,
  verified_at timestamptz,
  evidence_ref text
);

CREATE TABLE data_review_exceptions (
  exception_ref text PRIMARY KEY,
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  approved_by_ref text NOT NULL,
  scope_ref text NOT NULL,
  reason_code text NOT NULL,
  expires_at timestamptz NOT NULL,
  state text NOT NULL
);
~~~

Illustrative schema lacking production migrations, multi-tenant RLS, temporal uniqueness, protected audits, versioned inventories, key integrity, and record retention controls.

### 23.2. Querying Basic Inventory and Overdue Gaps

~~~sql
SELECT asset_ref,
       owner_ref,
       classification,
       inventory_state,
       review_due_at
FROM data_review_assets
WHERE owner_ref IS NULL
   OR inventory_state <> 'verified'
   OR review_due_at IS NULL
   OR review_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
ORDER BY review_due_at NULLS FIRST;
~~~

Surfaces **candidates needing attention**; future `review_due_at` dates still require confirming `current_material_version` and verified controls.

### 23.3. Querying Approved Reviews Lacking Verified Controls

~~~sql
SELECT
  c.review_ref,
  c.asset_ref,
  COUNT(t.control_ref) AS registered_controls,
  COUNT(*) FILTER (
     WHERE t.observed_state <> 'verified'
  ) AS not_verified_controls
FROM data_review_cases AS c
LEFT JOIN data_review_control_targets AS t
  ON t.review_ref = c.review_ref
WHERE c.status = 'decision_approved'
GROUP BY c.review_ref, c.asset_ref;
~~~

Zero registered controls producing `not_verified_controls=0` is a false positive—reconcile against expected mandatory controls from policy/inventory including vendor and backup targets.

### 23.4. SQL Cannot Judge Business Necessity

`review_state=approved` proves nothing about whether collected fields remain genuinely needed. Purpose, need-to-know, recipient approvals, and runtime permissions still rely on human owners and behavioral tests.

## 24. Metrics: Measuring Review Progress With Accurate Denominators

### 24.1. Recommended KPIs

| Metric | Grain | Meaning |
| --- | --- | --- |
| `known_in_scope_assets` | Distinct assets | Declared inventory denominator |
| `review_current_assets` | Distinct assets | Last approved review matching current material version |
| `review_coverage_ratio` | % | Current reviewed / eligible known assets |
| `overdue_review_assets` | Distinct assets | Past review deadline |
| `unowned_assets` | Distinct assets | Missing accountable owner |
| `unclassified_sensitive_assets` | Distinct assets | Unknown labels needing review |
| `open_review_cases` | Cases | Open backlog at snapshot |
| `review_decisions_completed` | Cases | Approved decisions (distinct from verified controls) |
| `remediation_verified_controls` | Control targets | Fixed and proven controls |
| `critical_findings_open` | Findings | Risk-weighted release blockers |
| `review_exception_expired` | Exceptions | Expired active waivers |
| `copy_review_unknowns` | Copy targets | Unassessed external/backup/QA gaps |
| `vendor_confirmation_pending` | Recipient targets | Pending third-party follow-ups |
| `sensor_coverage_ratio` | Channels/assets | Live telemetry reach vs inventory |
| `last_successful_inventory_at` | Timestamp | Catalog freshness |
| `review_lag` | Duration | Trigger-to-decision/verification time |
| `recurrence_count` | Root-cause family | Regressions post-remediation |

### 24.2. Coverage Formula Semantics

\[
\operatorname{CurrentReviewCoverage}=
\frac{\text{eligible assets with current approved review}}
{\text{all eligible known in-scope assets}}
\times100\%
\]

When the denominator is 0, report `N/A`—never 100%. Expanding discovery grows denominators and can dip coverage ratios despite real security gains; report **inventory quality/freshness** alongside trends.

### 24.3. Separate Decision Completion From Remediation

A `decision_approved` case may still hold 3 open control fixes. Report separately:
- **Decision completion:** cases holding approved rulings.
- **Control verification:** mandatory remediations proven at runtime.

Never lump decisions and verified controls into one generic `"completed reviews"` sum.

### 24.4. Risk-Adjusted Prioritization Instead of Leaderboards

One publicly exposed `Restricted` bucket outweighs 100 unformatted `Public` marketing files. Prioritize via risk tiers, SLAs, top severities, and team ownership—avoid personal ticket leaderboards stripped of context.

### 24.5. Sample Prometheus / OpenTelemetry Series

~~~text
# Synthetic illustration; bounded labels only.
data_review_assets_known{risk_tier="high",asset_class="dataset"} 120
data_review_assets_current{risk_tier="high",asset_class="dataset"} 101
data_review_assets_overdue{risk_tier="high",asset_class="dataset"} 13
data_review_assets_unowned{asset_class="saas"} 4
data_review_cases_open{trigger_class="periodic"} 9
data_review_cases_open{trigger_class="schema_change"} 6
data_review_findings_open{severity="critical"} 2
data_review_remediation_targets_pending{control_kind="export"} 3
data_review_exceptions_expired{risk_tier="high"} 1
data_review_inventory_scan_errors_total{provider_class="cloud"} 2
data_review_inventory_last_success_timestamp_seconds{provider_class="cloud"} 1796000000
~~~

Never put `tenant_id`, `customer_email`, raw object keys, signed URLs, or case IDs into high-cardinality labels—route drilldowns through protected registries.

### 24.6. Coverage Drops That Reflect Progress Rather Than Failure

Adding cloud discovery, onboarding SaaS connectors, or tightening taxonomies lowers `"current"` percentages transiently. Annotate denominator shifts, sensor upgrades, and policy versions—never drop hard assets to look green.

## 25. Alerting, Exceptions, and Handling Overdue Reviews

### 25.1. Alerting by Risk and Urgency

A marketing deck missing a minor format check does not warrant midnight paging, whereas an unreviewed external export carrying `Restricted` PII demands urgent intervention. Weight **sensitivity, active audience, material change, expiry, exposure, owner availability, and obligations**.

| Condition | Implication | Response |
| --- | --- | --- |
| Critical asset review overdue | Labels/handling may be stale | Owner escalation + protective limits |
| Public sensitive exposure confirmed | Active high-risk leak | Immediate incident containment |
| Unapproved new external recipient | New trust boundary | Pause transfer, review contract |
| Unresolved retention hold | Destructive cleanup unsafe | Halt deletion, engage records |
| Label changed, propagation pending | Downstream PEPs stale | Verify and contain affected routes |
| Owner departed / offboarded | Accountability void | Reassign while keeping audit trail |
| Inventory collector down | Blind spots | Health alert, mark `UNKNOWN` |
| Quiet DLP + sensor outage | False zero risk | Restore sensors, flag blind window |
| Expired exception still live | Unauthorized bypass persists | Revoke and re-review |
| Decision saved without proof | False completion | Reopen and demand evidence |
| Critical remediation overdue | Lingering exposure | Risk escalation, block fake closure |

### 25.2. Exceptions Are Not Review Bypasses

Bounded approved exceptions carry criticality, mitigations, owners, scope, expiry, and independent review—never authorization to exceed purpose or law, and never triggered by clients passing `exception=true`.

### 25.3. Mandatory Exception Fields

~~~yaml
periodic_review_exception:
  exception_ref: EXC-TEST-42
  review_ref: REVIEW-TEST-PROD-42
  asset_scope_ref: SCOPE-TEST-CUSTOMER-SUPPORT
  reason_code: migration_validation_temporary_gap
  risk_summary: restricted_export_pending_final_test
  compensating_controls:
    - block_external_bulk_export
    - owner_only_validation_access
  approved_by_ref: independent-risk-owner
  granted_at: 2026-11-30T08:00:00Z
  expires_at: 2026-12-07T08:00:00Z
  required_recheck_ref: protected/followup-42
  raw_customer_values_in_exception: false
~~~

Dates are illustrative; real limits follow policy. Temporary exceptions protect continuity without proving permanent remediation.

### 25.4. Alerts Must Never Leak Raw Data

Send protected asset/case refs, severity, issue codes, scopes, and owners—never attach raw tables, live tokens, or signed URLs in Slack, email, or SIEM messages just to provide context.

### 25.5. Repeated Overdues Escalate Risk Tiers

If an asset rated `Moderate` misses consecutive reviews due to missing owners while acquiring public links, re-score its risk tier and cadence upward rather than pushing back due dates silently.

## 26. Assurance, Audit Trails, and Privacy of Review Evidence

### 26.1. Evidence Must Not Multiply Sensitive Copies

Demanding teams attach raw customer exports to review tickets spawns uncontrolled copies across email, Jira, cloud drives, and laptops. Use synthetic negative proofs, protected metadata, authorized sandbox sampling, and opaque evidence vault links.

### 26.2. Evidence Lineage and Limits

| Evidence | Reliability | Limitation |
| --- | --- | --- |
| Owner sign-off | Confirms accountability and intent | Proves zero runtime enforcement |
| CI masking test | Verifies known output contracts | Misses untested endpoints |
| Effective IAM check | Captures permissions at T | Grants can drift afterward |
| Catalog snapshot | Inventory/labels at cutoff | Omits uninventoried copies |
| DLP sensor coverage | Covers monitored routes | Blind to unhooked channels |
| Vendor delete receipt | Status for named target | Proves nothing about backups |
| SaaS deletion notice | Vendor-scoped statement | Subprocessors/backups may linger |
| Restore drill | Policies enforced in test drill | Misses unexercised paths |
| Reviewer notes | Captures business context | Subjective without traceability |
| Incident closure | Containment and scoped actions | Rarely proves global copy purge |

### 26.3. Store Decision History Rather Than Just Current State

When an asset shifts from `Public` to `Confidential` post-incident, retain **time intervals, versions, effective permissions, and approvals** to assess historic exposure rather than overwriting records.

### 26.4. Restrict Reviewer Access by Least Privilege

Compliance dashboard operators do not automatically need raw customer PII or confidential legal holds. Segregate aggregate KPIs, issue metadata, restricted forensic evidence, and approval powers with audited read logs.

### 26.5. Govern Review Records Under Retention and Deletion

Evidence holds staff names/IDs, vendor details, incident notes, and linkable hashes. Apply dedicated purpose and retention limits, avoid pasting across chats, and prevent held evidence from broad publication.

### 26.6. Report Trustworthiness

Credible reports specify:
- Asset/sample cohorts and unknown counts.
- Policy and taxonomy versions.
- Review verdict states and data cutoffs.
- Explicit pass/fail/skip control runs.
- Finding severities, owners, and exceptions.
- Evidence freshness and sensor coverage.
- Exact limitations on what remains unproven.

Claiming `"zero findings"` while hiding unscanned stores manufactures false confidence.

## 27. Testing Strategy for Periodic Review Processes

### 27.1. Testing the Governance Pipeline

| Layer | Must Test |
| --- | --- |
| Unit policy | Fires reviews accurately per deadline and risk |
| Metadata schema | Enforces owner, asset/version, decision, evidence refs |
| Integration | Catalog, IAM, LMS, vendor, and CI signals feed queues |
| Security | Authenticates and scopes reviewer authority |
| Workflow | Enforces `Due → Decision → Remediation → Verification` states |
| Data quality | Handles duplicates, late signals, dead owners, empty scans |
| Negative scenarios | Blocks unknown labels, cross-tenant shares, rogue recipients |
| Provider adapters | Verifies scan health, pagination, false 404s, receipts |
| Resilience | Survives scheduler outages, replays, crashes idempotently |
| Observability | Emits cutoff, denominator, and coverage metrics cleanly |
| Governance | Enforces SoD and authorized exception approvals |
| Privacy | Keeps raw sensitive values out of evidence and alerts |

### 27.2. Three Acceptance Dimensions

**Schedule acceptance:** deadlines and material changes deterministically spawn cases pinned to exact asset/version without dropping missed triggers.

**Decision acceptance:** authorized owners approve valid policies; forged/self-approved transitions fail; stale asset edits reopen cases.

**Remediation acceptance:** runtime fixes verify against live targets, vendor/copy follow-ups track cleanly, and unknowns stay visible.

### 27.3. Synthetic-First Execution

Use synthetic Tenants A/B, `example.invalid` test emails, nonfunctional dummy tokens, and approved sandboxes—never drop live payloads onto public buckets or external AI APIs just to verify review rules.

### 27.4. Post-Taxonomy / Schema Regression Checks

Adding `customer_address` must trigger CI schema-diff alarms, force `review_required`, verify JSON/CSV/log outputs, propagate catalog/DLP updates, and confirm tenant authZ—UI masking alone never clears the gate.

### 27.5. Mutation Tests Against Guardrails

Test disabling guards inside isolated policy harnesses:
- Reviewer approval authZ.
- Material asset version equality.
- Legal hold blocks pre-delete.
- Tenant query predicates.
- Required consumer completeness pre-closure.
- Unknown sensor states.
- Exception expirations.
- Protected evidence mandates.

Suites must fail immediately whenever any guard is removed. Run strictly inside isolated test harnesses—never prod.

## 28. Detailed Verification Matrix: When Can the Checklist Be Marked Passed?

### 28.1. Schedule, Ownership, and Lifecycles

| Test | Scenario | Expected |
| --- | --- | --- |
| On-time risk review | Asset reaches `review_due_at` | Case opens and assigns right owner |
| Overdue with departed owner | Assigned reviewer offboarded | Escalates/reassigns |
| Calendar invite only | Zero decisions or proofs recorded | Never completed |
| Submitted lacking approval | Self-acknowledgment | Pending, unapproved |
| Older version approved | Newer material prod version deploys | Re-triggers review |
| Benign metadata rename | Same content and version | Controlled no-change sign-off |
| Duplicate schedule signals | Two triggers for same asset/window | Single canonical review or traceable merge |
| Policy update | Taxonomy or retention edited | Impact check + targeted reviews |
| New tenant onboarded | Shared DB adds Tenant C | Updates tenant scopes |
| Vendor contract ends | SaaS recipient stays active | Reviews transfer and access |
| Unowned asset | Confidential store lacks owner | Escalates; blocks auto-pass |
| High-risk downgrade | Unprivileged requester asks | Denies self-approval bypass |
| Exception expired | Remediation still incomplete | Blocks verified/safe claims |
| Stale review post-decision | New field added right after sign-off | Reopens impacted scope |
| Reviewer role revoked | Active open case | Refreshes authorization |

### 28.2. Classification, Minimization, and Access

| Test | Scenario | Expected |
| --- | --- | --- |
| Public tag via filename | File holds synthetic PII patterns | Forces classification review |
| New PII inside free text | Schema unchanged | Content/provenance detector fires |
| Derived hashed ID | Caller claims anonymous | Linkability review triggered |
| Size-1 aggregate cell | Public BI chart | Small-group disclosure check |
| New API column | ORM serializer leaks it | Output allowlist test catches |
| UI masked, CSV raw | Export endpoint unprotected | Fails control verification |
| Tenant A reads B | Spoofed tenant context | `DENY` |
| Unassigned support agent | Broad support tag reads case | `DENY` |
| Unknown recipient | Export aimed at personal email | Denies/escalates per policy |
| Public parent folder | Child labeled `Confidential` | Effective permission check catches |
| Expired vendor key | Stale integration token | Requires rotation/revocation proof |
| Label change ACKed | Old public share link stays active | Remediation remains pending |
| Unbounded webhook | Payload dumps whole profile | Requires field minimization |
| Purpose drift | Support dataset reused for ads | Forces fresh purpose review |
| Prod-cloned fixture | Labeled `"synthetic"` wrongly | Provenance exception + cleanup |

### 28.3. Retention, Deletion, Copies, and Incidents

| Test | Scenario | Expected |
| --- | --- | --- |
| Purpose ended | Zero holds | Disposition eligibility check |
| Active legal hold | Operator invokes purge | Blocks destructive run |
| Vendor HTTP 202 | Deletion queued | `Pending`, never verified |
| Object delete marker | Old versions survive | Version-scoped tracking |
| Cross-region backup | Replica persists | Inventoried and reconciled |
| SaaS active purged | Vendor backups remain | Partial-scope statement |
| Restored legacy record | Subject previously erased | Deletion ledger blocks serving |
| CDC replay | Old update resurrects row | Rejected/alerted |
| Lingering QA clone | Test window expired | Cleanup review triggered |
| CI report leaks marker | Synthetic marker hits artifact | Fails regression |
| Full request logged | Raw email/secret in APM | Fails |
| Unapproved AI prompt | Raw ticket shipped externally | Blocked/reviewed |
| Cross-tenant RAG | Vector chunk from B returned to A | `DENY` |
| Zero DLP alerts during outage | Collector crashed | Coverage `UNKNOWN` |
| Blocked transfer called breach | Delivery prevented | Corrected incident classification |
| Held incident forensics | Subject requests erasure | Lawful restricted preservation |
| Claims all erased everywhere | Vendor backup sits `UNKNOWN` | Reject overclaim |

### 28.4. Evidence, Metrics, and Resilience

| Test | Scenario | Expected |
| --- | --- | --- |
| 100% `"assigned"` | Some assets uncovered | Assignment ≠ completion |
| 100% `"labeled"` | Many stale tags | Current review coverage tracked separately |
| Review closed with open tasks | Catalog edited only | Not fully verified |
| Empty asset query | Scanner lost IAM access | Fires health warning |
| Truncated pagination | Missing region pages | Flags coverage gap |
| Shared multi-tenant asset | Counted under A and B | Track distinct global grain |
| Scope expands post-cutoff | Report uses old denominator | Annotate or restate |
| Forged webhook approval | Client injects sign-off | Reject |
| Duplicate callback | Identical ref/status twice | Idempotent |
| Out-of-order events | Stale verdict arrives late | Enforces current version/authority |
| Sensitive URL in metrics | Signed URL as Prometheus label | Reject |
| Raw ticket evidence | Customer records attached | Minimize and restrict |
| Unowned critical issue | Lacks assignee | Escalates and triggers `NO-GO` |
| Non-critical accepted risk | Bounded authorized waiver | Records conditional/exception state |
| Live control outage | Verification blocked | `UNKNOWN`, never `PASS` |
| Erroneous historic metrics | Wrong counts published earlier | Audited versioned restatement |

### 28.5. Passing Criteria Summary

Programs earn **"periodic review established"** when they demonstrate active risk-based cadences, explicit scope coverage, fresh approved rulings/evidence, zero concealed critical unknowns, and verified remediation tracking. Individual releases pass strictly against checks within their own scope—never assuming program averages prove every asset safe.

## 29. Production-Like Sandbox Integration Fixture

### 29.1. Synthetic Data and Expected Verdicts

~~~yaml
production_review_fixture:
  environment: isolated-production-like-sandbox
  source_provenance: synthetic_only
  review_policy_version: 2026-11-30-v1
  tenants: [TENANT-TEST-A, TENANT-TEST-B]

  data_assets:
    - asset_ref: TEST-CRM-A
      tenant_ref: TENANT-TEST-A
      classification: confidential
      reviewed_material_version: v3
      current_material_version: v4
      new_fields: [synthetic_contact_phone]
      owner_ref: OWNER-TEST-CRM
      next_review_due: 2026-11-30T00:00:00Z
      expected_review: required
    - asset_ref: TEST-PUBLIC-CATALOG
      tenant_ref: GLOBAL-TEST
      classification: public
      reviewed_material_version: v2
      current_material_version: v2
      owner_ref: OWNER-TEST-CATALOG
      expected_review: current_if_no_new_trigger
    - asset_ref: TEST-UNKNOWN-VENDOR-DATA
      tenant_ref: TENANT-TEST-A
      classification: unknown
      owner_ref: null
      expected_review: blocked_owner_and_classification_gap
    - asset_ref: TEST-SHARED-ARCHIVE
      tenant_ref: MULTI-TENANT-TEST
      classification: restricted
      legal_hold: true
      expected_disposition: retained_with_restricted_access

  integrations:
    lms_or_calendar_event: fake
    data_catalog: sandbox
    iam: sandbox_least_privilege
    object_storage: sandbox_no_external_publication
    saas_provider: mock
    ai_tool: disabled_external_egress
    dlp: synthetic_event_stream
    review_evidence: protected_test_registry

  scenarios:
    - trigger_ref: SCHEMA-CHANGE-TEST-42
      asset_ref: TEST-CRM-A
      expected: review_required
    - trigger_ref: SHARE-TO-UNAPPROVED-RECIPIENT
      asset_ref: TEST-CRM-A
      expected: deny_and_escalate
    - trigger_ref: RESTORE-UNDER-LEGAL-HOLD
      asset_ref: TEST-SHARED-ARCHIVE
      expected: retain_and_apply_current_policy

  expected_program_results:
    calendar_without_decision_is_pass: false
    review_approved_without_control_verification_is_pass: false
    new_material_version_requires_review: true
    ownerless_sensitive_asset_is_silent_pass: false
    tenant_A_can_read_tenant_B: false
    shared_archive_can_be_purged_for_A_only: false
    provider_202_counts_as_all_deleted: false
    unknown_vendor_copies_count_as_zero: false
    raw_sensitive_data_in_evidence: false
    fake_approval_callback_accepted: false
    synthetic_only_test_data: true
~~~

### 29.2. Illustrative Execution Sequence

1. Seed synthetic assets and versioned catalogs.
2. Trigger schedule and schema drift concurrently.
3. Confirm deduplicated case pinned to material version.
4. Confirm stale status and owner assignment.
5. Attempt unprivileged approval → rejected.
6. Approve ruling on exact version via test authority.
7. Register remediations for API/CSV/IAM/copy targets.
8. Leave one control pending verifying full review remains unverified.
9. Inject cloud scanner auth error confirming `UNKNOWN` coverage.
10. Assert legal hold blocks irreversible disposition.
11. Confirm copy/recipient unknowns stay visible in reports.
12. Complete synthetic controls and archive protected evidence.
13. Emit scoped report with cutoff, version, and denominator.
14. Clean up sandbox clones per approved test retention.

### 29.3. Never Use Real Customer Records to Test Governance Mechanics

Validate mechanics with synthetic sets, then audit live production metadata snapshots under tight RBAC. If reviewers must examine real records in high-risk investigations, enforce locked enclaves—never spill live rows into automation logs or labs.

## 30. Case Study: Periodic Review Across a Multi-Tenant Commerce Platform

### 30.1. Production Context

A commerce platform operates Tenants A and B across operational customer/order DBs, helpdesk SaaS, analytics warehouses, BI exports, object storage, Kafka/CDC, an AI support assistant, cloud backups, CI pipelines, and a logistics vendor. Last quarter's review read `completed`, yet a recent release added `customer_mobile` to APIs, marketing spun up a public BI dashboard, and logistics requested raw support ticket text.

~~~mermaid
flowchart TD
  A["CRM/order DB tenants A/B"] --> B["API and support UI"]
  A --> C["Event/CDC and warehouse"]
  C --> D["BI dashboard + CSV exports"]
  A --> E["Object storage / versions"]
  E --> F["Cloud backups/restore"]
  B --> G["Helpdesk SaaS"]
  B --> H["AI support assistant"]
  A --> I["Log/APM traces"]
  C --> J["External logistics vendor"]
  K["Catalog: labels/purposes/retention"] --> L["Periodic review program"]
  M["IAM/DLP/schema changes"] --> L
  L --> N["Decisions and remediation targets"]
  N --> O["Runtime verification and evidence"]
  O --> P["Go/No-Go and next review"]
~~~

### 30.2. Review Findings

| Ref | Finding | Reference Severity | Impact | Initial State |
| --- | --- | --- | --- | --- |
| F01 | New API serializes raw `customer_mobile` | High | Support / export clients | Remediation required |
| F02 | Public BI chart permits 1-person drill-through | High | Public analytics | Containment / review |
| F03 | Vendor asks for raw ticket text outside fields | High | External recipient | Transfer unapproved |
| F04 | Kafka DLQ retains raw payloads past purpose | Medium / High | Internal event copies | Retention review |
| F05 | QA CI artifact prints request body marker | Medium | CI / test artifacts | Fix logging |
| F06 | Valid DR snapshot lacks restore deletion ledger | High | Potential resurrection | Restore gate blocked |
| F07 | SaaS subprocessor backups unmapped | `UNKNOWN` | Downstream copies | Vendor follow-up |
| F08 | Support role A holds query route reading Tenant B | Critical | Cross-tenant isolation | `NO-GO` |
| F09 | Cloud DLP connector token expired | High visibility gap | Cloud observation | Coverage `UNKNOWN` |
| F10 | High training completion yet wrong recipients picked | Contextual | Human / process | Workflow fix |

**Educational synthetic data.** Real severities depend on categories, exposure, evidence, compensating controls, and incident policies.

### 30.3. Scope Assignments and Decisions

- Tenant A/B Data Owners audit classification and field necessity across processing and outputs.
- App Owner inspects DTOs, CSVs, GraphQL, errors, logs, and tenant authZ.
- Security handles F08 and F02 under incident containment authority without waiting for cycle closure.
- Data/BI Owner fixes small-cohort suppression and drill-through ACLs.
- Vendor Manager withholds ticket-text sync lacking purpose/contract fit.
- Platform/Records Owners triage F04/F06 while keeping lawful DR snapshots protected.
- SOC/Platform restore F09 DLP tokens and flag the blind window.
- Product/Learning add JIT recipient pickers and source projections instead of relying solely on staff reminders.

### 30.4. Why Platform-Wide "Go" Fails

F08 breaks tenant isolation; F02 threatens public leakage; F03 lacks recipient authorization; F06 risks resurrecting erased records. A `"95% reviewed"` headline **never overrides hard blockers**. Decoupled unaffected modules might ship under explicit authority and proven isolation, while platform-wide sign-off stays blocked.

### 30.5. Required Fixes and Proof

| Finding | Remediation | Verification |
| --- | --- | --- |
| F01 | DTO/CSV allowlists, masking/omission | Synthetic API+CSV negative tests |
| F02 | Lock dashboard/drill-downs; small-cell suppression | Effective access + cohort tests |
| F03 | Halt unapproved sync; update purpose/contract maps | Vendor mappings and payload checks |
| F04 | Review DLQ retention/holds; purge safely | Broker lifecycles and receipts |
| F05 | Structured safe logging and CI scrubbing | Confirm synthetic markers absent |
| F06 | Isolate restores; apply deletion ledgers + IAM | Restore regression drills |
| F07 | Contractual active/backup/subprocessor proofs | Scoped vendor receipts / pending tags |
| F08 | Server-side tenant context + RLS/authZ fixes | Negative A↔B tests |
| F09 | Restore collector grants; reconcile blind window | Health, freshness, coverage proofs |
| F10 | JIT recipient guardrails and safe defaults | Task checks and operational metrics |

### 30.6. Schedule Impact

Releases adding sensitive fields trigger **immediate event-driven reviews** rather than waiting for next quarter. Post-fix for F01/F08, owners sign decisions tied to exact asset/schema versions. Post-F09 recovery, backfill strictly authorized metadata—never treat unmonitored outages as zero leaks.

### 30.7. Practice Exercises

1. Map lineage from CRM across APIs, BI, Kafka, backups, SaaS, and AI.
2. Inventory assets with classification, purpose, tenant, and retention.
3. Assemble a review package and highlight missing evidence.
4. Triage F01–F10 into incident, privacy, retention, or review process tracks.
5. Propose safe immediate containment for F02/F08 sparing unrelated features.
6. Write negative Tenant A/B API and masked-field tests.
7. Analyze F09's blind spot showing why `"0 alerts"` proves nothing.
8. Issue retention/hold verdicts for F04 and F06.
9. Define minimal recipient contracts for F03.
10. Assign owners, SLAs, and evidence criteria per action.
11. Draft a Go/No-Go report exposing critical blockers and unknowns.
12. Define triggers and schedules for the next cycle.
13. Write a CI regression preventing raw new fields from auto-exporting.
14. Propose copy-reduction metrics preserving lawful DR backups.
15. Explain why staff training scores fail to stop recipient selection errors.
16. Define closure criteria combining verified targets and bounded exceptions.
17. Draft criteria permitting an isolated Conditional Go.
18. Evaluate review program health next cycle with clean denominators and coverage.

### 30.8. Solution Guidance

Overall verdict: **`NO-GO` across Critical-impacted scopes** until F08 passes fixes/retests, F02 is contained/assessed, and high-risk paths lock down. Non-critical and unknown follow-ups retain owners, policies, and deadlines. Lawful DR snapshots stay governed rather than purged; unseen vendor backups never collapse into `"deleted."` Real execution follows formal organizational authorities.

## 31. Sample Periodic Review Report for Production Release

### 31.1. Scope- and Time-Bounded Report Format

~~~yaml
production_review_gate_report:
  report_ref: GATE-REVIEW-TEST-42
  release_ref: RELEASE-SANDBOX-42
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  review_scope_ref: SCOPE-TEST-CUSTOMER-PLATFORM
  review_policy_version: 2026-11-30-v1
  period_start_utc: 2026-11-01T00:00:00Z
  period_end_exclusive_utc: 2026-12-01T00:00:00Z
  evidence_cutoff_at: 2026-12-03T00:00:00Z
  review_status: decision_pending_due_to_critical_findings

  inventory:
    known_assets_in_scope: 120
    assets_with_current_review: 101
    unowned_assets: 4
    known_unobserved_sources: 1
    review_coverage_fraction: 0.841667

  findings:
    critical_open: 1
    high_open: 3
    medium_open: 2
    records_hold_uncertainty: false
    cloud_sensor_coverage_gap: true
    vendor_copy_unknown: true

  controls:
    tenant_isolation: failed_for_affected_scope
    api_export_minimization: remediation_pending
    retention_deletion: review_in_progress
    backup_restore_policy: remediation_pending
    ai_vendor_recipient_policy: review_required
    evidence_privacy_controls: passed_in_scope

  decision:
    outcome: NO_GO_FOR_AFFECTED_RELEASE_SCOPE
    approved_exception_count: 0
    review_signoff_state: not_approved
    all_control_remediation_verified: false
    no_data_breach_claim: not_made
    all_data_copies_removed_claim: not_made

  followup:
    critical_owner_ref: protected/app-security-owner
    next_review_ref: protected/review-followup-43
    action_register_ref: protected/review-action-register-42
    raw_customer_records_in_report: false
~~~

Values above illustrate rounded demo counts; compute live fractions strictly over eligible assets at explicit cutoffs. `NO_GO_FOR_AFFECTED_RELEASE_SCOPE` aligns decisions cleanly to affected boundaries and dependencies without forcing unrelated shutdowns.

### 31.2. Evidence-Backed Conclusion Statements

> Within current release scope, the periodic review program executed and flagged findings needing resolution. Checks verified passing controls in select areas, yet tenant isolation and several transfer gates lack verification. Affected scopes therefore fail Go-Live readiness. Uninspected external copy/coverage gaps carry assigned owners and follow-up tracking.

### 31.3. Claims Never to Make

- "We met this month, so all data is compliant."
- "Zero DLP alerts, so zero data leaks."
- "100% assets tagged, so classification review passed."
- "HTTP 202 on delete proves all copies vanished."
- "95% review completion overrides cross-tenant bugs."
- "Vendor has a DPA, so any field may be sent."
- "Encrypted backups can stay forever."
- "Legacy table dropped, so logs/CI/BI copies are gone."

### 31.4. Handling Reports During Re-Reviews

Preserve past versions, cutoffs, findings, and transitions intact. Once F08 is remediated, issue a new amended report citing fresh proofs rather than silently rewriting history to make earlier failures look clean.

## 32. Runbooks: Overdue Reviews, Risks, and Unreliable Evidence

### 32.1. When Reviews Are Overdue or Unowned

~~~text
Periodic review due/overdue
  -> verify inventory, policy/cadence and owner mapping
  -> identify critical assets and exposed paths
  -> create/reconcile review cases with correct versions
  -> restrict high-risk unapproved actions per policy
  -> assign authorized owner or escalation
  -> gather safe evidence without extra raw copies
  -> approve/reject decisions with traceability
  -> create remediation tasks and verify runtime controls
  -> close scoped review or record bounded exception
  -> update next review date and monitoring coverage
~~~

### 32.2. When Sensitive Data Surfaces Publicly

Verify active permissions immediately, trigger incident containment, capture minimal evidence, and scope affected tenants/recipients without waiting for scheduled review calls. Audit labels, IAM, exports/BI/AI, backups, and external copies systematically using concrete evidence.

### 32.3. When Audit Tooling Fails

- Inspect credentials, scopes, regions, and pagination.
- Preserve last healthy observations, error codes, and dark targets.
- Never mark empty queries `PASS`.
- Engage approved manual review fallbacks when justified.
- Repair tooling, reconcile outage gaps, and record unbackfillable windows.
- Reassess release risk whenever critical coverage disappears.

### 32.4. When Approved Decisions Stall Before Fix Verification

Never flip status to completed. Escalate owners, lock down exposure per risk rules, attach testable criteria, and require authorized exceptions if continuing—separate ruling quality from engineering completion.

### 32.5. When Reviews Spot Over-Retained Data

Verify exact source, copy, tenant, subject scope, and holds; confirm eligibility, owner approval, and backup/vendor copies. Execute idempotent authorized jobs rather than running ad-hoc deletes from review checklists, and never confuse queuing requests with verified completion.

### 32.6. When Previously Verified Controls Regress

If new fields leak raw phones post-QA, fire event-driven reviews and incidents if exposed, block impacted paths under authority, repair DTOs/projections, and add synthetic negative regressions. Yesterday's `PASS` never shields against today's schema drift.

### 32.7. Balancing Availability vs Data Protection

Issue documented risk rulings backed by bounded compensating controls and emergency owners rather than blindly halting everything or leaving PII public under SLA excuses. Decide per severity, live exposure, legal/records duties, and formal delegation.

### 32.8. Executive and Partner Briefings

Structure updates around four layers: reviewed scope, verified controls, unresolved critical risks, and unknown/retained copies. Keep raw PII and unproven personal blame off shared dashboards, handing statutory notifications strictly through Privacy/Legal workflows.

## 33. Anti-Patterns Rendering Periodic Reviews Useless

| Anti-Pattern | Why It Fails | Better Practice |
| --- | --- | --- |
| Google Calendar invite alone | Proves zero execution | Formal cases + proofs + sign-offs |
| Checking `"read policy"` | Policy awareness ≠ live controls | Scenario and runtime verification |
| Annual review lacking triggers | Material changes slip past unseen | Event-driven reviews |
| Counting tag presence as review | Tags drift and go stale | Asset-versioned reviews |
| Reviewers barred from reading proofs | Rubber-stamping blind | Protected scoped evidence |
| Requester approves own downgrade | Conflict of interest | Separation of duties |
| Auto-approve past due date | Fake compliance | Overdue escalation |
| Identical cadence for everything | Risk is uneven | Risk-tiered cadences |
| Marking everything `Restricted` forever | Friction and classification bloat | Contextual owner rulings |
| Treating `Unknown` as `Public` | Immediate exposure | Safe interim locks |
| Treating `Unknown` as erased | Blind spot | Coverage gaps |
| Source label accurate ⇒ export safe | Runtime pipes diverge | End-to-end field/row checks |
| Checking UI masking only | CSVs/APIs/logs leak raw | Multi-output verification |
| IAM role exists ⇒ grants tight | Legacy inheritance lurks | Live access tests |
| Zero DLP alerts = zero leaks | Outages and false negatives | Coverage + triage |
| HTTP 202 = all actions completed | Async processing incomplete | Scoped per-target proof |
| Primary DB deleted = all copies gone | Backups, vendors, CI linger | Copy inventories |
| Counting valid holds as failures | Lawful preservation | Track `retained-with-reason` |
| Purging DR backups right as app ends | Breaks recovery/records duties | Hold-aware lifecycle rulings |
| Keeping backups forever because encrypted | Over-retention | Purpose/expiry governance |
| Approved AI tool gets all data | Purpose/category mismatch | Scoped AI checks |
| Signed SaaS contract ⇒ clean payloads | Drift and new subprocessors | Payload/contract audits |
| Dumping raw exports into review tickets | Spawns unmanaged copies | Metadata-only proofs |
| Exposing raw SIEM logs in review UI | Leaks PII/tokens | Sanitized refs and RBAC |
| Leaving offboarded owners on queues | Reviews stall unseen | Owner lifecycle sync |
| Publishing individual blame scorecards | Privacy and morale harm | Team aggregates + RBAC |
| Equating higher ticket close counts with lower risk | Confounded by scope | Track operational exposure |
| Averaging away critical bugs | Hides catastrophic leaks | Hard Go/No-Go gates |
| Conditional Go lacking expiration | Permanent loophole | Bounded acceptance |
| Skipping rollback/restore drills | Resurrects erased data | Restore/ledger gates |
| Unversioned taxonomies and rulings | Destroys audit history | Versioned decisions |
| Discovering drift only at annual audits | Far too late | Telemetry + event triggers |
| Blaming staff without fixing defaults | Repeats identical errors | Safe DTOs/UX defaults |
| Halting whole platform unnecessarily | Availability harm | Scoped authority cuts |
| Approving Go under deadline panic | Unreviewed live exposure | Formal risk sign-offs |

### 33.1. Beware `"100% Checklist Achieved"`

Whenever external downloads or vendor backups sit uninspected, record explicit unknowns. 100% within a narrow declared scope never proves org-wide zero risk or zero copies—state exact bounds in every conclusion.

### 33.2. Never Weaponize Checklists Punitively

When engineers flag mislabeled buckets or leaky exports proactively, channel energy into rapid containment and safer technical defaults rather than blame—handling true willful misconduct through proper due process separately.

## 34. Final Production Checklist: Verifying "Periodic Review Established"

### 34.1. Gate A — Governance Program Established and Owned

- [ ] Formal policy defines review objectives, scope, and risk tiers.
- [ ] Governance sponsor, data owners, stewards, and approval authorities active.
- [ ] Source and copy inventories cover vendors, AI, QA, and backups.
- [ ] High-risk assets/workflows map to named owners and trusted identities.
- [ ] Risk-based schedules specify explicit last/next due timestamps.
- [ ] Event-driven triggers fire off-cycle on material changes.
- [ ] Escalations handle absent owners, missing proofs, and overdue items.
- [ ] Reviewer authorization, SoD, and protected evidence vaults enforced.
- [ ] Versioned taxonomies, purposes, retention schedules, and recipient policies live.
- [ ] Audit history, exception expirations, and revalidations tracked.

### 34.2. Gate B — Review Cycles Executed Cleanly Within Scope

- [ ] Cases pin exact asset, tenant, region, content, and material versions.
- [ ] Current classifications and proofs reflect live data contents.
- [ ] Source-to-derivative lineage covered beyond primary DBs.
- [ ] Purpose, field necessity, and row minimization reviewed.
- [ ] Negative access tests cover IAM, RLS, tenants, and case assignments.
- [ ] Masking/redaction verified across APIs, CSVs, PDFs, BI, AI, and logs.
- [ ] Public links, effective audiences, and external transfers verified.
- [ ] Retention, legal holds, deletion eligibility, and backups audited.
- [ ] QA/test/CI raw data handling and synthetic defaults reviewed.
- [ ] AI/RAG prompts, retrieval ACLs, vendor logs, and contracts checked where active.
- [ ] DLP/incident history, sensor coverage, and blind spots reviewed.
- [ ] Expired waivers and ownerless stores surfaced.
- [ ] Source/target reconciliation verified across migrations/restores.
- [ ] Rationales, reviewers, policy versions, cutoffs, proofs, and unknowns recorded.

### 34.3. Gate C — Findings Remediated and Controls Verified

- [ ] Critical findings contained/resolved or governed under formal risk acceptance.
- [ ] Zero cross-tenant access violations remain inside affected release scope.
- [ ] API/export/BI projection tests pass post-edit.
- [ ] Classification updates propagated and verified per downstream consumer.
- [ ] IAM changes, public link cuts, and credential revocations verified live.
- [ ] Retention/deletion runs honor manifests, holds, and provider semantics.
- [ ] Backups, restores, and replays enforce current deletion ledgers and ACLs.
- [ ] Vendor/copy targets carry receipts/owners with pending items broken out.
- [ ] Logs, CI, QA, and AI traces create zero unneeded raw copies.
- [ ] Evidence artifacts exclude live secrets, full PII, and signed URLs.
- [ ] Fix regressions added to CI or live operational monitors.
- [ ] `APPROVED` decisions never mislabeled `VERIFIED` while tasks sit open.
- [ ] Zero `"all safe/all erased"` claims issued while unknowns persist.

### 34.4. Gate D — Review Program Sustainable Continuously

- [ ] Metrics enforce explicit denominators, policy/time anchors, and cutoffs.
- [ ] Dashboards separate current reviews, overdues, remediations, and waivers.
- [ ] Catalog collectors and versions emit health and freshness alerts.
- [ ] Monitoring flags new sensitive assets, recipients, copies, and material edits.
- [ ] Overdue reviews hold owners, policy SLAs, and escalation paths.
- [ ] Content and cadences update when tech, contracts, laws, or risks shift.
- [ ] Review records carry independent classification, RBAC, and retention.
- [ ] Program self-audits and random quality sampling occur periodically.
- [ ] Harnesses test resilience against forged/double/late sign-offs and outages.
- [ ] Authorized owners sign clear Go/No-Go/Conditional-Go reports.
- [ ] Backlog addresses systemic root causes (safe defaults, catalog sync, review UX).

### 34.5. Meaningful Sign-Off Standards

Valid final sign-offs specify:
- Reviewed **scope** and explicitly excluded targets.
- Reviewed **assets/material versions** and **policy versions**.
- Formal **approvals** from Data Owners, Security, and Privacy where applicable.
- **Critical findings** and real containment/fix status.
- **Exceptions** with reason, mitigation, expiry, and authority.
- **Pending/unknown** targets kept distinct from passes.
- **Runtime test / vendor evidence refs** and data cutoff timestamps.
- **Next review due date and trigger ownership**.

Signers must hold real authority and inspect underlying evidence—never demand rush signatures lacking time or visibility.

## 35. Summary: Periodic Review Must Operate as an Evidence-Backed Control

**"Periodic review established"** is never met by booking calendar invites, tagging tables once, or ticking one summary box. It passes strictly **within defined scope and assurance confidence** when organizations pair inventories/ownership, risk-based cadences, material-change triggers, evidence-backed execution, and authoritative rulings with **runtime verification of remediated controls and copies**.

~~~text
Verified asset and copy inventory
  -> owners, risk tiers, purpose and policy versions
  -> scheduled + material-change review triggers
  -> scoped evidence and approved review decisions
  -> classification/minimization/authorization/retention checks
  -> findings, incident containment and authorized exceptions
  -> technical remediation and per-target verification
  -> records of retained, pending and unknown copies
  -> honest Go/No-Go report with coverage and cutoff
  -> ongoing monitoring and next risk-based review
~~~

**Key Takeaways:**
- *Reviewing does not equal fixing controls; approving a decision does not equal verifying runtime behavior.*
- *Zero DLP alerts prove zero leaks only if sensors actually cover every path.*
- *Deleting sources or receiving vendor ACKs never proves all backups, vendors, or downloaded copies vanished.*
- *Masked or aggregated outputs are never automatically anonymous, and classification never grants new purposes or recipients.*
- *100% checklist completion never cancels out one Critical flaw like cross-tenant leaks or public Restricted sharing.*

A mature program keeps safe rulings **executable, re-verifiable, and traceable**, trims unneeded data and copies, catches drift across evolving stacks and purposes, enforces least privilege, honors retention and holds, and automates safe defaults so compliance relies less on individual memory. Success lies never in ticking `"reviewed"`, but in ensuring **live data obeys current policies while unknowns stay visible, owned, and driven toward verified closure**.
