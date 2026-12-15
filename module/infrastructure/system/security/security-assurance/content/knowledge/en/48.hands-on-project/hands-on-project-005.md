# Hands-on Project: Designing an Evidence Catalog for a Security Assurance Program

## 1. Project Introduction and Expected Outcomes

An **evidence catalog** is a structured registry for managing **security evidence**, the context in which it was generated, its applicable scope, integrity, validity period, links to security requirements/controls, and verification conclusions derived from that evidence. In a security assurance program, the catalog answers: **"Why do we believe a security objective is being met; what evidence supports it, where is it, when was it observed, within what boundaries, and who reviewed it?"**

This project sits in the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module. Its goal aligns with building the capability to assess **with evidence** whether a system meets security objectives—spanning risk analysis, security requirements, controls, testing, auditing, finding management, remediation, and organizing continuous assurance across development/operations.

The project does not ask you to build a SIEM or a store for all raw logs. Instead, you design **a metadata and traceability layer** enabling evidence sources—such as API test results, IAM snapshots, audit reports, cloud config events, and restore drills—to be evaluated uniformly against **claims, scope, and acceptance criteria**.

For instance, an API test shows a tenant A actor cannot read tenant B's invoice. The catalog must show which **build**, route, identity, environment, and timestamp the test used, where the raw artifact lives, and how test data was protected. If a new export endpoint ships tomorrow, the old evidence remains valid for the tested routes, yet must never automatically justify concluding **full tenant isolation** holds.

**Design principle:** the catalog must clarify what is **proven**, what is **refuted**, and what **lacks sufficient data**; never convert `NOT_TESTED`, `UNKNOWN`, `EXCEPTION_APPROVED`, or `RISK_ACCEPTED` into `CONTROL_PASSED`.

### 1.1. Learning Objectives

Upon completing the project, you can:

1. Define business boundaries and functional/non-functional requirements for an evidence catalog.
2. Design a schema linking **risk → objective → requirement → control → scope unit → test → evidence → assessment → assurance claim**.
3. Store provenance, time semantics, source health, integrity references, versions, and lineage of evidence.
4. Design ingestion, validation, review, access control, retention, invalidation, and reassessment workflows.
5. Write queries distinguishing evidence coverage, verified pass, verified failure, and unknown population.
6. Handle findings, exceptions, risk acceptance, and verified remediation **without altering technical conclusions**.
7. Prove via test cases that the catalog can reconstruct past states and decisions at a point in time.
8. Deliver an **assurance evidence package** inspectable by an independent reviewer.

## 2. Prompt and Success Criteria

You play a **security assurance engineer** prototyping an evidence catalog for an organization operating a multi-tenant SaaS application. Engineering, SecOps, IAM, Platform, Risk, and Internal Audit currently scatter evidence across CI/CD, tickets, object storage, cloud consoles, and report folders.

Current pain points:

- Multiple teams declare a control PASS without knowing which **production account/region** was tested.
- A newly re-uploaded scanner result looks like a fresh observation even though it ran last week.
- "0 vulnerabilities" reports appear when the scanner loses read permissions on an account.
- A security exception gets approved and dashboards automatically mark the finding fixed.
- Reviewers cannot reconstruct why last month's release was approved.
- Multiple data export paths exist, while test inventories cover only direct-read APIs.
- A document containing service tokens and customer details is shared via an overly broad ticket link.
- One control shares evidence across services, causing every service to show PASS despite differing configs.

**Requirement:** design a minimal catalog enabling an auditor to **trace backward from an assurance claim to raw evidence** and conclude strictly within valid scope.

### 2.1. Required Deliverables

| ID | Deliverable artifact | Must demonstrate |
| --- | --- | --- |
| **D1** | Project scope and requirements | Services, data classification, users, threat model, in/out-of-scope |
| **D2** | Data model / ERD / schema | Identifiers, versioning, claim/control mapping, evidence, assessments, lineage |
| **D3** | Evidence metadata contract | Mandatory fields, timestamps, provenance, quality, owner, sensitivity |
| **D4** | Ingestion & validation workflow | Source intake, verification, quarantine, dedup, approval, error handling |
| **D5** | Assessment & reporting rules | PASS/FAIL/UNKNOWN, coverage denominator, rollup, source health |
| **D6** | Security/privacy design | RBAC/ABAC, separation of duties, encryption, retention, secure references |
| **D7** | Sample data and queries | At least one manifest and coverage query handling missing evidence |
| **D8** | Test plan & assurance conclusion | Positive, negative, failure-mode tests, limitations, sample sign-off |

Building a full commercial product is unnecessary. A compact implementation using data tables, SQL, JSON/YAML, and pseudocode suffices if **the model is consistent, testable, and backed by security rationale**.

### 2.2. Project-Level Acceptance Criteria

- Traceable from claim to `control_id`, `unit_id`, `test_id`, artifact, test run, reviewer, and verdict.
- Separates **evidence existence** from **valid evidence** and **supported claims**.
- No untested source/asset ever becomes PASS automatically.
- Accurately records `observed_at`, `collected_at`, `reviewed_at`, assessment period, and subsequent changes.
- Scope, policy, tool, build, and artifact versions are stored for reproducibility.
- Verified failures remain visible even alongside many PASSES or a risk acceptance.
- Sensitive artifacts reside in restricted storage; the catalog never leaks secrets.
- Supports invalidating/revalidating conclusions on material changes or source loss.
- Calculations preserve full denominators and produce reproducible results at a snapshot.
- Defines owners, SLAs, and audit trails for failed ingestion, reviews, and remediation.

## 3. Project Scope and What Is Not Built

Prototype scope includes:

1. One **assurance scope** for a multi-tenant invoicing app in production and a safe test environment.
2. Four control groups: **tenant authorization**, **IAM least privilege**, **security logging**, **backup/recovery**.
3. Simulated data sources: CI security tests, IAM evaluations, synthetic logging tests, restore exercises, and security findings.
4. A metadata registry, a versioned immutable artifact store, review workflows, and reports.
5. A set of **control–asset/test-path units** with a clear population.
6. Simulated change events: new release, new cloud account, collector outage, exception expiry.

Out of scope to build:

- New scanners, SIEM, IAM, or CI engines; these act as **sources**.
- A proprietary automated risk-scoring system.
- Live pentesting on production, exploiting customer data, or disruptive fault injection.
- Legally binding legal/compliance sign-off portals.
- Real cloud object storage if lab resources aren't provisioned.
- Automatically claiming compliance based on vendor certifications.

When illustrating connections to real systems, use **mock evidence and fictional data**. URIs like `artifact://...` and `evidence-store://...` are **illustrative references**, not live endpoints.

## 4. Case Study: Multi-Tenant SaaS Invoicing Platform

### 4.1. Business Context

The fictional organization `BillingCloud` provides invoicing and reporting services to multiple customers. Its architecture includes:

- `invoice-api`: API reading/modifying invoices.
- `export-worker`: processes batch exports and generates signed URLs.
- `billing-db` and object storage: store invoice data and export files.
- IdP and IAM: authenticate staff, customer users, and service identities.
- KMS: manages key permissions and decryption during restores.
- CI/CD: builds, runs negative security tests, and deploys.
- Audit collector/SIEM: records access, export, privilege-grant events, and alerts.
- Reporting vendor: an external partner receiving restricted data.

### 4.2. Security Objectives and Risk Scenarios

| Risk ID | Scenario | Security objective | Link to evidence |
| --- | --- | --- | --- |
| `R-TENANT-01` | Tenant A token reads tenant B data via API/export | Confidentiality, tenant isolation | Negative authorization tests, signed URL tests |
| `R-IAM-02` | Service role holds overly broad effective permissions | Least privilege, integrity | Effective-permission report and deny tests |
| `R-AUDIT-03` | Export actions unlogged / detection loses source | Auditability, detection | End-to-end synthetic events and source health |
| `R-DR-04` | Backups exist but cannot restore with new key | Availability, recoverability | Restore, decrypt, integrity, and RTO/RPO evidence |
| `R-SUPPLY-05` | Scanned build differs from deployed build | Artifact integrity | Provenance, digests, and release/deployment records |

**Primary practice** focuses on the first four risks; the build provenance risk tests **evidence applicability** when releases change.

### 4.3. Questions the Catalog Must Answer

1. What evidence proves the API denies cross-tenant access on the **current build**?
2. Which mandatory routes lack evidence?
3. Is an IAM `PASS` based on **desired policy** or effective permissions?
4. Were audit logs continuous across the entire period, or did the collector drop sources?
5. Did the restore test run before or after the KMS key policy change?
6. Who reviewed the negative test, and against which criteria version?
7. When an issue is fixed and retested, is the prior FAIL preserved?
8. If an approved exception exists, is the control still FAIL or verified remediated?
9. Using which snapshot can a release conclusion at time T be reconstructed?
10. Can a reviewer unauthorized for raw PII verify evidence without exposing data?

## 5. Defining "Evidence" Before Designing Tables

Not every uploaded file or event qualifies as sufficient evidence to pass a control.

| Entity | Example | What it represents |
| --- | --- | --- |
| **Raw artifact** | Scan JSON, CI test output, log segment, signed report | Source item / raw material |
| **Evidence metadata** | Source, time, scope, digest, sensitivity | How to locate and interpret the artifact |
| **Evidence observation** | Test result at T on asset/build B | What was observed under a method |
| **Evidence link** | Observation linked to claim/control/test in scope | Rationale for **why** evidence is relevant |
| **Assessment** | Reviewer confirms PASS/FAIL/UNKNOWN with rationale | Evaluation of evidence against acceptance criteria |
| **Assurance claim** | Is tenant isolation supported over population S in period K? | Proposition requiring proof, not the file itself |
| **Finding** | Verified cross-tenant read on export route | Deviation/risk needing triage/remediation |
| **Risk acceptance** | Authorized owner temporarily accepts residual risk | Governance decision, not a technical fix |
| **Evidence package** | Snapshot of claims, sources, verdicts, decisions, and limitations | Handoff dossier for reviewers/auditors |

**The catalog stores metadata and relationships**, while artifact contents live in object storage with appropriate versioning and immutable retention. Separating the two avoids tickets stuffed with thousands of raw links containing sensitive data.

### 5.1. One File Can Support Multiple Claims, Yet Not Identically by Default

For example, a `T-IAM` report covering two cloud accounts can support units `IAM–account A` and `IAM–account B` **if** the report truly contains results, read permissions, and scope for both. Never clone a PASS verdict to another account just because both share policy-as-code.

Conversely, one claim may require **multiple independent pieces of evidence**: permission diffs, negative access tests, and approvals. Evidence evaluation is structured reasoning, not `file_count > 0`.

## 6. Defining Assurance Population and Units of Measurement

The program must define the **mandatory subjects** to be proven. Units may be:

- `control_id × service × environment × region`.
- `control_id × cloud_account`.
- `authorization invariant × API route × actor_class`.
- `audit requirement × log_source × assessment_period`.
- `recovery objective × dataset × key_version × recovery_scenario`.
- `CI security gate × release_artifact_digest`.

Never mix units. "100% service coverage" and "100% control–asset coverage" can be vastly different numbers.

### 6.1. Scope Unit Classification

| Scope status | Meaning |
| --- | --- |
| `REQUIRED` | Part of mandatory population per versioned policy/scope |
| `NOT_APPLICABLE_APPROVED` | Rationale, evidence, and authority prove requirement does not apply |
| `DEFERRED` | Within governance scope yet evaluation deferred, with owner/deadline/risk |
| `UNCLASSIFIED` | Unknown applicability, ownership, or risk tier; needs triage |
| `DECOMMISSIONED_VERIFIED` | Asset retired with evidence checking data/trust paths |
| `NEW_PENDING_ONBOARDING` | New asset not yet checked; never assumed compliant |

In reports, show both the full portfolio and the period's required set. **Deferred items do not vanish from overall risk.**

### 6.2. Example 12-Unit Scope

For clear math, the lab assumes **12 required control–asset pairs** in snapshot `SCOPE-BILLING-v1`:

| Unit | Control and subject | Valid assessment result at T |
| --- | --- | --- |
| U01 | Tenant read authorization, route A | PASS |
| U02 | Tenant read authorization, route B | PASS |
| U03 | Tenant export authorization, route C | FAIL |
| U04 | Signed URL access scope, object store | UNKNOWN |
| U05 | IAM least privilege, service role A | PASS |
| U06 | IAM least privilege, service role B | FAIL |
| U07 | IAM least privilege, admin role C | PASS |
| U08 | Security audit source, invoice-api | PASS |
| U09 | Security audit source, export-worker | UNKNOWN |
| U10 | Detection rule, export alert | PASS |
| U11 | KMS key policy, recovery path | PASS |
| U12 | Restore capability, dataset B | UNKNOWN |

Outcome: **7 PASS, 2 FAIL, and 3 UNKNOWN**. This is solely a **fictional dataset to test catalog logic**; PASS requires qualifying evidence, FAIL requires credible counterevidence, and UNKNOWN must never imply a control is safe or unsafe.

Calculations:

- **Required population:** `N = 12`.
- **Evidence-verified units:** `7 + 2 = 9` if both PASS and FAIL rely on valid evidence.
- **Evidence coverage:** `9/12 = 75%`.
- **Verified PASS coverage:** `7/12 ≈ 58.33%`.
- **Observed PASS rate:** `7/9 ≈ 77.78%`.
- **Verified FAIL count:** `2`.
- **UNKNOWN count:** `3`.

Never publish `77.78%` as the overall system security rate. A single cross-tenant export FAIL can be a release blocker despite 7 PASSES.

## 7. Mandatory Traceability Chain

Catalog design must run from **security objective** to **conclusion**, not start and end with file storage.

```mermaid
flowchart TD
    R["Risk scenario / business impact"] --> O["Security objective"]
    O --> Q["Requirement + policy version"]
    Q --> C["Control + owner"]
    C --> U["Scope units + required population"]
    U --> T["Test / assessment procedure"]
    T --> E["Evidence metadata + raw artifact"]
    E --> V["Validation: integrity, provenance, scope, time, source health"]
    V --> A{"Reviewer assessment"}
    A -- "PASS" --> P["Scoped supported claim"]
    A -- "FAIL" --> F["Finding, containment/remediation"]
    A -- "UNKNOWN" --> G["Evidence gap, source repair, retest"]
    P --> D["Assurance conclusion + limitation"]
    F --> D
    G --> D
    D --> M["Change monitoring + revalidation triggers"]
    M --> U
```

**Traceability** does not mean creating as many links as possible. Every link needs **semantics**: which test produced the evidence, which control the test covers, which objective the control serves, and whether scopes align.

### 7.1. Backward Audit Questions

A reviewer picks conclusion `CLAIM-TENANT-01 = PASS_WITH_SCOPE` and traces backward to:

1. `claim_id`, version, acceptance criteria, and period.
2. Required control–asset/test-path population.
3. Test procedure, version, and test runner.
4. Source artifact, hash, provenance, and access controls.
5. Test actual/expected, skipped paths, build digest, and environment.
6. Review record, rationale, and related exceptions/failures.
7. Material changes or source outages occurring after the evidence.
8. Whether the conclusion was appropriately narrowed to exact scope.

If untraceable, that is an **assurance gap** even if the control happens to be working.

## 8. Proposed Architecture: Metadata Plane and Artifact Plane

```mermaid
flowchart LR
    CI["CI security test runner"] --> ING["Ingestion API / adapter"]
    IAM["Cloud IAM evaluator"] --> ING
    LOG["Audit / SIEM test exporter"] --> ING
    DR["Restore exercise records"] --> ING
    AUD["Audit / reviewer upload"] --> ING

    ING --> VAL["Schema, provenance, scope, integrity validation"]
    VAL --> META["Evidence catalog metadata + relations"]
    VAL --> OBJ["Restricted versioned artifact store"]
    META --> EVAL["Assessment and claim evaluator"]
    OBJ --> REV["Controlled reviewer retrieval"]
    META --> REV
    EVAL --> FIND["Finding / risk / exception references"]
    EVAL --> REP["Coverage dashboard / audit package"]
    CHG["Release, IAM, account, policy change events"] --> INV["Revalidation/invalidation engine"]
    INV --> EVAL
    SOURCE["Source-health monitors"] --> INV
    REV --> EVAL
```

Components:

- **Adapters:** transform source inputs to a unified schema without destroying raw source data.
- **Validation service:** checks required fields, artifact existence, digest, source identity, scope, timestamps, and sensitivity.
- **Catalog database:** search, claim/control/asset/evidence relationships, history, and reviews.
- **Artifact store:** stores raw artifacts with appropriate permissions, versioning, and retention; catalog holds URI/metadata.
- **Evaluator:** computes eligibility and verdicts via versioned rules rather than file counts.
- **Revalidation engine:** ingests changes/source outages to flag affected claims/evidence for rechecking.
- **Dashboard/export:** publishes coverage, gaps, blockers, findings, exceptions, and decision logic.
- **Audit trail:** preserves who viewed/edited metadata, who assessed, who approved, and when.

### 8.1. Two Distinct Types of "Immutability"

1. Collected **artifact contents** should be immutable/versioned within retention bounds.
2. **Assessment metadata** may be appended or corrected with history, yet **must never overwrite facts relied upon for historical decisions**.

If `evidence_id=EV-001` holds a prior FAIL report, a passing retest must create `EV-002` or a new revision/evidence event with lineage; never edit the FAIL file to PASS and pretend no issue ever existed.

## 9. Threat Model for the Evidence Catalog Itself

The catalog may hold unfixed vulnerability details, system diagrams, privileged accounts, vendor information, and sensitive access conditions. It is a **security-sensitive system**, not merely a document manager.

| Threat | Consequence | Controls to design |
| --- | --- | --- |
| Attacker alters FAIL evidence to PASS | False assurance, policy-violating release | Immutable artifacts, version history, integrity checks, SoD |
| Uploader spoofs a reviewer | Bypasses independent assessment | Authentication, RBAC/ABAC, approval separation |
| Report containing secrets shared broadly | Exposes system access credentials | DLP/redaction, classified storage, short-lived retrieval |
| Connector loses account permissions | False "0 findings" | Source health, expected-source population, UNKNOWN |
| File/URI swapped | Evaluates wrong artifact | Content digest, trusted source ref, retrieval verification |
| Old report replayed as fresh | Accepts stale controls | Observed/period timestamps, change invalidation |
| Tenant A reads tenant B metadata | Leaks risk/system details | Tenant-scoped authorization and export controls |
| Event queue drops messages | Missing operational evidence | Delivery monitoring, reconciliation, and controlled replay |
| Audit records deleted prematurely | Cannot reconstruct history | Policy-based retention and legal hold |
| Signed URL lives too long | Access persists after privilege revocation | Short-lived access, authorization-on-access, revocation |

### 9.1. Critical Trust Boundaries

- Source system → adapter: **who asserts the test actually ran**?
- Adapter → validation: **how is the payload transformed**?
- Catalog → artifact store: **does metadata point to the right artifact**?
- Reviewer → decision workflow: **who holds authority to conclude**?
- Dashboard → viewer: **do summaries or links leak sensitive findings**?
- External auditor → restricted evidence: **least privilege for a short duration**.
- Event bus → revalidation: **are missing, delayed, or out-of-order events detected**?

A SHA-256 hash verifies unchanged bytes, yet **a hash does not prove the creator is trustworthy or the conclusion is correct**. Authenticate sources, protect transit, and enforce verification policies.

## 10. Conceptual Data Model Design

Use the following entities instead of dumping everything into a single `evidence` table with hundreds of columns.

| Entity | Role | Key |
| --- | --- | --- |
| **RiskScenario** | Describes risk scenario, impact, assumptions | `risk_id` |
| **SecurityObjective** | Objective to protect | `objective_id` |
| **Requirement** | Criterion with source/version and applicability | `requirement_id`, `version` |
| **Control** | Mechanism with owner and implementation | `control_id`, `version` |
| **AssuranceClaim** | Proposition to prove, context/limits | `claim_id`, `version` |
| **ScopeVersion** | Snapshot of population, boundaries, and period | `scope_version` |
| **ScopeUnit** | Mandatory assessment unit with stable ID | `unit_id`, `scope_version` |
| **TestProcedure** | Method/criteria/version, expected behavior | `test_id`, `version` |
| **EvidenceArtifact** | Object URI, digest, source, sensitivity, and timestamps | `evidence_id` |
| **EvidenceLink** | Links artifact to scope unit/test/claim with rationale | `evidence_id`, `unit_id`, `link_role` |
| **Assessment** | Verdict, reviewer, criteria/evidence snapshot at T | `assessment_id` |
| **Finding** | Control failure/assurance gap and remediation | `finding_id` |
| **RiskDecision** | Exception/acceptance, authority, expiry, conditions | `decision_id`, `version` |
| **ChangeEvent** | Material change requiring evidence/claim revalidation | `change_id` |
| **AuditEvent** | Who did what, when, before/after, rationale | `event_id` |

### 10.1. Data Relationships

```mermaid
erDiagram
    REQUIREMENT ||--o{ CONTROL : implemented_by
    CONTROL ||--o{ SCOPE_UNIT : applies_to
    SCOPE_VERSION ||--o{ SCOPE_UNIT : defines
    SCOPE_UNIT ||--o{ ASSESSMENT : evaluated_by
    TEST_PROCEDURE ||--o{ ASSESSMENT : used_by
    EVIDENCE_ARTIFACT ||--o{ EVIDENCE_LINK : referenced_by
    SCOPE_UNIT ||--o{ EVIDENCE_LINK : supports_or_refutes
    ASSESSMENT ||--o{ FINDING : may_create
    ASSURANCE_CLAIM ||--o{ ASSESSMENT : summarized_from
    CHANGE_EVENT ||--o{ ASSESSMENT : may_invalidate
    RISK_DECISION ||--o{ FINDING : governs_residual_risk
```

This ERD is a **simplification**: in reality Risk/Objective/Requirement share many-to-many relationships requiring junction tables. Never infer from the arrows that **each evidence item can be used only once** or **an assessment always has exactly one artifact**.

### 10.2. Keeping Metadata Lightweight via References

The catalog should not copy 50 MB scan files, PII-laden logs, or huge JSONs into a `description` column. Keep metadata for search/filtering and **controlled references** to raw artifacts. If a search index stores sensitive snippets, protect it under the same data classification.

## 11. Keys, Versioning, and Deduplication Design

### 11.1. Identity Differs from Content Digest

- `evidence_id`: identifier of an evidence record ingested into the catalog.
- `artifact_digest`: verifies artifact byte contents, e.g., SHA-256.
- `source_run_id`: test/scan identifier from the source system.
- `source_event_id`: event identifier if evidence arrives via stream.
- `scope_version`: snapshot of population/requirements.
- `policy_version`, `test_version`, `tool_version`: explain how evidence was produced/evaluated.
- `assessment_id`: decision evaluating evidence at time T.

**Two evidence IDs can point to the same content digest** if a report arrives via two channels, yet they must not count as **two independent corroborations**. Conversely, one `source_run_id` may generate multiple artifacts.

### 11.2. Deduplication Must Not Destroy History

Proposed idempotency key for automated ingestion:

```text
idempotency_key =
  source_system + "|" +
  source_run_id + "|" +
  artifact_part + "|" +
  content_digest
```

This is an **example**, not a single mandatory standard. If the exact key is resubmitted, the API can return the existing evidence. If the same `source_run_id` arrives with a different digest, do not silently overwrite: emit a **conflict/quarantine** event to investigate integrity/origin.

### 11.3. An ID Naming Scheme

```text
scope_version   = SCOPE-BILLING-2026-11-v1
claim_id        = CL-TENANT-ISOLATION-v3
control_id      = CTL-RESOURCE-AUTHZ-v2
unit_id         = U03
test_id         = T-EXPORT-CROSS-TENANT-v5
evidence_id     = EV-2026-11-0017
assessment_id   = ASM-2026-11-0041
finding_id      = FIND-EXPORT-0012
decision_id     = RD-2026-11-0002
```

IDs are strictly for traceability. Never encode customer details, secrets, or sensitive data into ID names or public paths.

## 12. Evidence Metadata Contract

Classify fields as mandatory or conditional by evidence type. Minimal metadata record:

| Field | Mandatory? | Meaning/validation |
| --- | --- | --- |
| `evidence_id` | Yes | Unique, immutable ID |
| `source_system`, `source_run_id` | Yes | Traceable back to run and producer |
| `source_identity`, `ingested_by` | Yes | Creating/submitting identity per source trust mechanism |
| `artifact_ref`, `digest_algorithm`, `digest` | Yes | Restricted store URI and byte checksum |
| `media_type`, `artifact_size` | Yes | Data type/payload and processing bounds |
| `data_classification` | Yes | Controls viewing/export/retention |
| `created_at`, `observed_at`, `collected_at` | Conditional by semantics | Do not conflate event/test, collection, and catalog ingestion |
| `period_start`, `period_end` | When proving a period | Operational window covered by evidence |
| `target_environment`, `asset_refs` | Yes | Matches control scope |
| `build_digest`, `config_revision` | When relevant | Actual tested artifact/config |
| `test_id`, `test_version` | When from a test | Links test procedure/criteria |
| `expected`, `actual`, `source_result` | When a test | Source outcome, not yet an assurance verdict |
| `source_health_ref` | When coverage proof needed | Verifies source was not blind |
| `quality_flags`, `limitations` | Yes | Missing fields, skipped cases, tool errors |
| `review_status`, `reviewed_by`, `reviewed_at` | Upon review | Never auto-set REVIEWED on ingest |
| `related_claim_ids`, `scope_unit_ids` | Yes in link registry | Relationships with rationale |
| `supersedes`, `invalidated_by` | When applicable | Lineage without editing history |
| `retention_policy`, `legal_hold` | Where applicable | Retention compliance and preservation |
| `signature_ref`, `producer_attestation_ref` | If supported by source | Verifies producer/provenance per policy |

**Not all evidence requires `build_digest`**. For example, a manual access review binds to a period/identity population, whereas an IAM policy snapshot needs `config_revision`. The metadata contract should use **type-specific profiles** instead of forcing every source to populate meaningless fields.

### 12.1. Profiles by Source

| Evidence type | Meaningful specific fields |
| --- | --- |
| `API_SECURITY_TEST` | Actor class, route, resource, expected/actual, build, environment |
| `CLOUD_IAM_EVALUATION` | Account/region, principal, effective permission set, policy revision |
| `LOGGING_OPERATIONAL` | Source IDs, period, expected events, continuity/gaps, ingestion lag |
| `RESTORE_EXERCISE` | Dataset, key version, backup version, recovery target, elapsed time, integrity |
| `VULNERABILITY_SCAN` | Scanner/rule version, asset coverage, exclusions, snapshot |
| `MANUAL_AUDIT` | Sampling frame, sample IDs, reviewer, period, audit procedure |
| `VENDOR_ATTESTATION` | Product/service, provider entity, audit period, exclusions, complementary controls |
| `CHANGE_REVIEW` | Change ID, scope, reviewer authority, approval and deployment refs |

## 13. Timestamps: Time Is Part of the Evidence

A quality catalog must separate easily confused timestamps:

- **`event_time`**: when the business/security event occurred.
- **`observed_at`**: when the system/test observed the condition.
- **`test_run_at`**: when the test executed.
- **`collected_at`**: when the adapter retrieved the artifact from the source.
- **`ingested_at`**: when the catalog received the artifact.
- **`reviewed_at`**: when the reviewer assessed it.
- **`period_start`, `period_end`**: operational window the evidence can genuinely support.
- **`invalidated_at`**: event causing evidence/claims to no longer represent current state.
- **`as_of`**: reporting/decision snapshot timestamp.

All exchanged timestamps should specify timezone explicitly, e.g., ISO 8601 UTC. Relying on "latest upload date" to judge evidence freshness is wrong.

### 13.1. Stale Evidence Example

- IAM policy test ran **2026-11-20 08:00 UTC** on revision `p-17`.
- Cloud admin changed the role at **2026-11-25 12:00 UTC**, revision `p-18`.
- Test file for `p-17` was re-uploaded to the catalog **2026-11-28 10:00 UTC**.

In the November 28 snapshot, a fresh `ingested_at` does not make `p-17` evidence represent the current IAM role `p-18`. Affected claims require `NEEDS_REVALIDATION`.

### 13.2. Point-in-Time vs Operating Period

A config snapshot proves state at time T. A claim that "audit logging was uninterrupted all month" requires source and continuity evidence **across the entire period**, including gap intervals, late events, and collector health. Never use one synthetic event on the final day to vouch for an entire month without log loss.

### 13.3. Freshness Has No Universal TTL Across All Controls

A config change can invalidate IAM evidence instantly; an annual manual review has its own cycle; a new scanner rule/version may also demand re-evaluation. The catalog should enforce **control- and trigger-based revalidation policies** rather than expiring every file after a flat 30 days.

## 14. Provenance, Integrity, and Chain of Custody

**Provenance** reveals who/which system created the evidence, from what inputs, under which method, and through what transformations. **Integrity** checks whether the artifact changed unexpectedly after storage. **Chain of custody** records the path and significant actions performed on the evidence.

An ingestion record should answer:

1. How was the producer/source authenticated?
2. Which test/scan, version, and target produced the content?
3. Which adapters/transforms touched the artifact; were fields dropped or truncated?
4. From **which bytes** was the hash computed, and when?
5. What versioning/retention and modification controls protect the object store?
6. Who read, exported, or changed metadata links?
7. Which policy/acceptance criteria version did the reviewer apply?
8. Did any invalidation, retest, or dispute occur subsequently?

### 14.1. Never Confuse Hash Validity with Truth

A scan file altered before hashing still has a valid SHA-256. Thus a **matching digest** only proves retrieved content matches what was recorded at check time; it does not prove the scanner targeted the right account or produced accurate findings.

Supplement with producer signatures/attestations, storage access logs, secure transport, and runtime reconciliation. Assurance strength should match the claim's risk.

### 14.2. Evidence Lineage

```mermaid
flowchart LR
    A["EV-001: Negative test FAIL on build b18"] --> F["Finding FIND-EXPORT-12"]
    F --> C["Change CH-019: authz fix"]
    C --> B["EV-002: Retest PASS on build b19"]
    B --> R["Assessment ASM-002: supported in new scope"]
    A --> H["Historical assurance snapshot at T0"]
    B --> N["Current assurance snapshot at T1"]
    H -. "Not overwritten" .-> N
```

Do not delete `EV-001` just because `EV-002` PASSED; both explain **why the decision changed**.

## 15. Status Tables: Source Result Is Not an Assurance Verdict

### 15.1. Artifact Workflow

| Status | Meaning |
| --- | --- |
| `RECEIVED` | Payload reached catalog, integrity/schema unverified |
| `QUARANTINED` | Malformed structure, conflict, malicious content, or untrusted source |
| `VALIDATED` | Basic metadata/digest/provenance checks passed within bounds |
| `LINKED` | Linked to unit/test/claim with rationale |
| `UNDER_REVIEW` | Awaiting reviewer suitability confirmation |
| `REVIEWED` | Assessment record exists; does not imply PASS |
| `SUPERSEDED` | Newer evidence exists for a different context or retest |
| `NEEDS_REVALIDATION` | Material change renders current applicability unproven |
| `RETAINED_HISTORICAL` | Kept for audit/investigation even though no longer current |

**`SUPERSEDED` does not mean the old artifact was wrong.** It may have been accurate at snapshot T0 and simply no longer applies to build B at T1.

### 15.2. Assessment Verdicts

- `PASS`: test/control claim meets criteria **verified from a valid source**.
- `FAIL`: evidence shows the condition is not met within scope.
- `UNKNOWN`: missing source/coverage or unknown state.
- `NOT_TESTED`: mandatory method has not executed.
- `INCONCLUSIVE`: executed yet insufficient to conclude.
- `ERROR`: tool/collection failure invalidating results.
- `STALE`: available evidence no longer represents current state.
- `NOT_APPLICABLE_APPROVED`: applicability evaluated with supporting evidence.
- `EXCEPTION_APPROVED`: a separate **governance** state; should not serve as a PASS verdict.

To compute "verified PASS coverage", count `PASS` only after checking **scope, source, time, build, and criteria**. An unreviewed `source_result=PASS` does not automatically become `assessment=PASS`.

## 16. End-to-End Ingestion Workflow

An ingestion pipeline should support **at-least-once delivery and idempotency** rather than assuming events arrive exactly once.

```mermaid
flowchart TD
    S["Source run / artifact upload"] --> A["Authenticate producer + authorize upload scope"]
    A --> B["Receive metadata + bytes reference"]
    B --> C["Validate schema, size, classification, timestamps"]
    C --> D["Verify artifact digest, source run, provenance"]
    D --> E{"Source / content acceptable?"}
    E -- "No" --> Q["Quarantine + reason + security event"]
    E -- "Yes" --> F["Dedup/idempotency check"]
    F --> G["Store immutable artifact and metadata revision"]
    G --> H["Link to scope units, claims, test procedures"]
    H --> I["Check evidence suitability, coverage and source health"]
    I --> J["Reviewer assessment + decision history"]
    J --> K["Coverage/claim evaluator and dashboard"]
    K --> L["Continuous source health + change-trigger revalidation"]
    L --> I
```

### 16.1. Pre-Acceptance Checks

- Producer authn/authorization; which evidence types the source may upload.
- Size, content type, format, and malware checks.
- Metadata schema, account/tenant IDs, valid timestamps.
- Digest computed from actual bytes, not merely trusting a client-supplied string.
- Source run ID exists/matches per allowed integration depth.
- Alert if a client submits production evidence using a staging token.
- Block uploads from self-asserting `reviewed_by=security_lead` and being trusted.

### 16.2. Post-Receipt Validation

- Scope unit/test mapping exists and applies to the right period.
- Are any required units uncovered by the source?
- Are source health and data continuity intact?
- Were tests skipped/errored, pagination incomplete, or output truncated?
- Does the report's asset list match the current inventory version?
- Does evidence match policy/test version, build, and runtime digest?
- Does the record contain secrets or PII requiring quarantine/redaction?

**Valid schema does not mean control PASS.** Clean JSON reporting on the wrong account still fails to support the claim.

### 16.3. Idempotency and Transactions

If an adapter submits the same run twice, the catalog must not create two independent evidence entries and artificially inflate confidence. Use transactions or reconciliation between metadata and object storage: avoid committed metadata pointing to missing artifacts, or orphaned stored artifacts without metadata references.

If a mid-flight error occurs, record **ingestion incomplete** and trigger a reconciliation job; never let a record lacking its artifact be treated as verified by a reviewer.

## 17. Minimal SQL Example for the Prototype

Examples use **PostgreSQL** syntax to illustrate design. This is an **MVP schema for the exercise**, not a complete production migration: real deployments also require RLS/ABAC, encryption, append-only auditing, retention, and transaction/partitioning strategies.

```sql
CREATE TABLE scope_unit (
    scope_version      TEXT NOT NULL,
    unit_id            TEXT NOT NULL,
    requirement_id     TEXT NOT NULL,
    control_id         TEXT NOT NULL,
    service_id         TEXT NOT NULL,
    environment        TEXT NOT NULL,
    asset_ref          TEXT NOT NULL,
    owner_id           TEXT NOT NULL,
    applicability      TEXT NOT NULL CHECK (
        applicability IN ('REQUIRED', 'DEFERRED',
                          'UNCLASSIFIED', 'NOT_APPLICABLE_APPROVED')
    ),
    PRIMARY KEY (scope_version, unit_id)
);

CREATE TABLE evidence_artifact (
    evidence_id        TEXT PRIMARY KEY,
    source_system      TEXT NOT NULL,
    source_run_id      TEXT NOT NULL,
    producer_identity  TEXT NOT NULL,
    artifact_uri       TEXT NOT NULL,
    sha256_hex         CHAR(64) NOT NULL,
    data_class         TEXT NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    collected_at       TIMESTAMPTZ NOT NULL,
    ingested_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    period_start       TIMESTAMPTZ,
    period_end         TIMESTAMPTZ,
    build_digest       TEXT,
    source_health      TEXT NOT NULL CHECK (
        source_health IN ('HEALTHY', 'DEGRADED', 'UNKNOWN')
    ),
    artifact_status    TEXT NOT NULL CHECK (
        artifact_status IN ('RECEIVED', 'QUARANTINED',
                            'VALIDATED', 'NEEDS_REVALIDATION',
                            'RETAINED_HISTORICAL')
    ),
    supersedes_id      TEXT REFERENCES evidence_artifact(evidence_id),
    CHECK (period_start IS NULL OR period_end IS NULL
           OR period_start <= period_end)
);

CREATE TABLE evidence_link (
    scope_version      TEXT NOT NULL,
    unit_id            TEXT NOT NULL,
    evidence_id        TEXT NOT NULL REFERENCES evidence_artifact(evidence_id),
    link_role          TEXT NOT NULL CHECK (
        link_role IN ('SUPPORTS', 'REFUTES', 'CONTEXT')
    ),
    rationale          TEXT NOT NULL,
    PRIMARY KEY (scope_version, unit_id, evidence_id, link_role),
    FOREIGN KEY (scope_version, unit_id)
        REFERENCES scope_unit(scope_version, unit_id)
);

CREATE TABLE assessment (
    assessment_id      TEXT PRIMARY KEY,
    scope_version      TEXT NOT NULL,
    unit_id            TEXT NOT NULL,
    test_id            TEXT NOT NULL,
    criteria_version   TEXT NOT NULL,
    verdict            TEXT NOT NULL CHECK (
        verdict IN ('PASS', 'FAIL', 'UNKNOWN',
                    'NOT_TESTED', 'INCONCLUSIVE', 'ERROR', 'STALE')
    ),
    assessed_at        TIMESTAMPTZ NOT NULL,
    reviewed_by        TEXT NOT NULL,
    rationale          TEXT NOT NULL,
    evidence_set_ref   TEXT NOT NULL,
    FOREIGN KEY (scope_version, unit_id)
        REFERENCES scope_unit(scope_version, unit_id)
);

CREATE INDEX assessment_scope_time_idx
    ON assessment(scope_version, unit_id, assessed_at DESC);
```

### 17.1. Clear Limitations of the MVP Schema

- To accurately bind multiple artifacts to one assessment, add an **`assessment_evidence` junction table** and immutable snapshot/references instead of only `evidence_set_ref`.
- `sha256_hex` here enforces only length, **not hex characters, hashed bytes, or retrieval integrity**. Validate during ingestion.
- Store **`test_version`, provenance/attestation, and review events** in dedicated tables in a real implementation.
- DB roles must restrict `UPDATE/DELETE` on historical artifacts, backed by audits and backups.
- Never assume foreign keys enforce tenant isolation: implement **tenant authorization/RLS** per organizational model.
- Verify `source_health` by timestamp and actual coverage rather than accepting HEALTHY solely from uploader claims.
- `reviewed_by` is an illustrative string; real apps derive identity from authenticated sessions and authority matrices.
- Assessment records with `PASS`/`FAIL` are valid only if the **review layer enforces evidence validation**, never from user-submitted verdicts.

### 17.2. Why Separate Review from Ingestion?

A test runner may report `PASS` for tests it executed; a security assurance reviewer must verify the test matched the claim, wasn't skipped, and covered the right build/scope. Similarly, a scanner reporting `NO_FINDING` might simply lack permissions. **Never let a source self-certify its own assurance conclusion** when independent verification is required.

## 18. SQL for Computing Coverage Across the Required Population

This exercise assumes the `assessment` table stores verdicts **already reviewed and qualified for the snapshot**. Current state for each `unit_id` picks the latest `assessed_at` **not exceeding** `:as_of`, with a deterministic tie-breaker.

```sql
-- PASS/FAIL assessments that have passed evidence suitability checks.
-- :scope_version and :as_of are parameters supplied by the reporting workflow.
WITH required_units AS (
    SELECT scope_version, unit_id
    FROM scope_unit
    WHERE scope_version = :scope_version
      AND applicability = 'REQUIRED'
),
ranked AS (
    SELECT
        a.scope_version,
        a.unit_id,
        a.verdict,
        ROW_NUMBER() OVER (
            PARTITION BY a.scope_version, a.unit_id
            ORDER BY a.assessed_at DESC, a.assessment_id DESC
        ) AS rn
    FROM assessment AS a
    WHERE a.scope_version = :scope_version
      AND a.assessed_at <= CAST(:as_of AS TIMESTAMPTZ)
),
state AS (
    SELECT
        r.unit_id,
        COALESCE(k.verdict, 'UNKNOWN') AS verdict
    FROM required_units AS r
    LEFT JOIN ranked AS k
      ON k.scope_version = r.scope_version
     AND k.unit_id = r.unit_id
     AND k.rn = 1
)
SELECT
    COUNT(*) AS required_units,
    COUNT(*) FILTER (WHERE verdict = 'PASS') AS verified_pass,
    COUNT(*) FILTER (WHERE verdict = 'FAIL') AS verified_fail,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS', 'FAIL')
    ) AS evidence_verified_units,
    COUNT(*) FILTER (
        WHERE verdict NOT IN ('PASS', 'FAIL')
    ) AS not_verified_units
FROM state;
```

**Important note:** this illustrative query fetches the **latest reviewed assessment** yet does not automatically resolve source validity, expiry, or change events. To be accurate at time T, the system must reconstruct **as-of evidence validity** accounting for events known at T. An unresolved FAIL finding **must not vanish** just because a newer scanner went offline; maintain a **separate finding state** and report both the failure and the new source gap.

### 18.1. Safe Percentage Calculations When Denominator Is Zero

From the query output, the reporting layer computes:

```text
evidence_coverage =
    evidence_verified_units / required_units
verified_pass_coverage =
    verified_pass / required_units
observed_pass_rate =
    verified_pass / evidence_verified_units

if required_units == 0:
    report "NO_APPLICABLE_UNITS" rather than 100%

if evidence_verified_units == 0:
    report observed_pass_rate = "N/A" rather than 100%
```

In the 12-unit dataset from Section 6, the results are **75%; roughly 58.33%; roughly 77.78%**. These measure **coverage and verified outcomes**, not the probability of system compromise or an overall "security score".

## 19. A YAML Manifest for an Evidence Package

The sample below represents **metadata containing no customer data or tokens**. All IDs, URIs, and digests are **fictional**. UNKNOWN statuses remain intact.

```yaml
evidence_package:
  package_id: PKG-BILLING-ASSURANCE-005
  package_version: 1
  service_name: SECURITY_SECURITY_ASSURANCE
  scope:
    scope_version: SCOPE-BILLING-v1
    program: billing-security-assurance
    environment: production
    regions: [region-a]
    snapshot_as_of: "2026-11-28T10:00:00Z"
    required_unit_ids: [U01, U02, U03, U04, U05, U06,
                        U07, U08, U09, U10, U11, U12]
    population_source: "inventory://billing/snapshot-v1"
  claim:
    id: CL-TENANT-EXPORT-v1
    security_objective: "Tenant confidentiality"
    requirement_id: REQ-AUTHZ-TENANT-v2
    control_id: CTL-EXPORT-AUTHZ-v3
    affected_unit_id: U03
  evidence:
    - id: EV-EXPORT-FAIL-001
      source_system: ci-security-tests
      source_run_id: security-run-example-41
      source_identity: ci-security-runner
      artifact_ref: "artifact://restricted/billing/run-41/result.json"
      digest:
        algorithm: SHA256
        hex: "example-placeholder-not-a-real-hash"
      data_classification: RESTRICTED
      observed_at: "2026-11-27T09:00:00Z"
      collected_at: "2026-11-27T09:05:00Z"
      target:
        environment: production-equivalent-test
        build_digest: example-build-b18
        route: "/exports/{job_id}/download"
        actor_class: tenant-a-user
        resource_class: tenant-b-export
      test:
        test_id: T-EXPORT-CROSS-TENANT-v5
        expected: DENY_WITHOUT_DATA
        actual: FILE_CONTENT_RETURNED
        source_result: FAIL
      provenance_status: DEMONSTRATION_ONLY
      source_health: HEALTHY_IN_SIMULATION
      limitations:
        - "Synthetic tenants and files; not evidence of real production exposure"
  assessments:
    - assessment_id: ASM-EXPORT-001
      unit_id: U03
      verdict: FAIL
      evidence_ids: [EV-EXPORT-FAIL-001]
      reviewer: example-security-assurance-reviewer
      criteria_version: authz-criteria-v5
      reviewed_at: "2026-11-27T12:00:00Z"
      finding_ref: FIND-EXPORT-0012
  open_gaps:
    - unit_id: U04
      status: UNKNOWN
      reason: "Signed URL scope test not completed"
      owner: invoice-platform-team
      next_action: "Execute negative test with synthetic resources"
    - unit_id: U09
      status: UNKNOWN
      reason: "Audit source health and period coverage not verified"
      owner: secops-team
      next_action: "Run synthetic event and reconcile collector gaps"
  conclusion:
    status: NOT_SUPPORTED_FOR_GLOBAL_TENANT_EXPORT_CLAIM
    reason_codes: [VERIFIED_EXPORT_FAILURE, MISSING_REQUIRED_COVERAGE]
    scope_limitation: "No assurance claim of full tenant isolation"
    release_decision: NOT_GRANTED
```

**This is a teaching payload**, not a signed evidence source. The string `example-placeholder-not-a-real-hash` is intentionally not a valid SHA-256; a real ingestion validator **must reject** it. In the lab, either substitute a digest computed from an actual fictional artifact, or use the YAML purely to **illustrate schema** without feeding it into strict validation.

### 19.1. Package Manifest vs Raw Artifact

A manifest states which artifacts are cited and why; it **must not embed** full responses, access tokens, or PII logs. When a reviewer needs raw evidence, the system grants bounded access, logs reads, and applies redaction/controlled export per policy.

### 19.2. Packages Can Include PASS, FAIL, and UNKNOWN Together

An audit-ready package **does not collect only pretty results**. To prove honesty, it must include:

- Checked sources and missing sources.
- Executed, skipped, failed, and not-run required tests.
- Counterevidence and unresolved findings.
- Approved exceptions separated from control verdicts.
- Assumptions, limitations, and events invalidating stale evidence.
- Snapshots/versions alongside reviewers and decisions.

## 20. Illustrative API Contract for Ingestion

For a demo REST API, use two steps: **register artifact** then **link assessment**. The input below illustrates the request body only; trustworthy identity fields must be derived server-side.

```json
{
  "source_system": "ci-security-tests",
  "source_run_id": "security-run-42",
  "artifact": {
    "upload_handle": "temporary-restricted-upload-handle",
    "media_type": "application/json",
    "sha256_hex": "ACTUAL_64_HEX_DIGEST_REQUIRED",
    "classification": "RESTRICTED"
  },
  "observation": {
    "observed_at": "2026-11-28T09:05:00Z",
    "period_start": null,
    "period_end": null,
    "environment": "production-equivalent-test",
    "build_digest": "example-build-b19",
    "test_id": "T-EXPORT-CROSS-TENANT-v5",
    "source_result": "PASS"
  },
  "links": [
    {
      "scope_version": "SCOPE-BILLING-v1",
      "unit_id": "U03",
      "role": "SUPPORTS",
      "rationale": "Negative export test on new build"
    }
  ],
  "idempotency_key": "ci-security-tests|security-run-42|result|digest"
}
```

### 20.1. Crucial Server-Side Rules

- `ingested_by`, producer identity, and upload permissions come from the authentication context; **never trust client-asserted fields**.
- Server verifies the actual hash and artifact availability; quarantine on mismatch.
- Clients may only propose `links`; backend validates scope/test/claim applicability.
- `source_result` is stored as raw outcome; **never allow clients to assign a reviewed assurance verdict**.
- Generate `evidence_id`, `ingested_at`, and review/audit events server-side.
- Scan for dangerous content and handle PII/secrets per classification.
- Returning `202 Accepted` in an async pipeline means **received**, not `REVIEWED`.
- Return `409 Conflict` or quarantine on source run/digest conflicts per idempotency rules.
- Enforce appropriate rate limits, request size limits, and tenant isolation.

### 20.2. Example Response

```json
{
  "evidence_id": "EV-2026-11-0042",
  "ingestion_state": "RECEIVED",
  "review_state": "NOT_REVIEWED",
  "assurance_verdict": null,
  "next_steps": [
    "validate_provenance_and_artifact",
    "evaluate_scope_and_test_suitability",
    "request_independent_review_if_required"
  ]
}
```

If a source or artifact fails, the API should return a clear reason code and emit an audit event; never let failed submissions vanish as if "never sent".

## 21. Review Workflow and Separation of Duties

A trustworthy evidence catalog requires multiple roles without turning every step into heavy bureaucracy.

| Role | Permitted | Should not be permitted |
| --- | --- | --- |
| **Producer/collector** | Submit evidence for authorized sources/scopes | Self-approve their own high-risk claims |
| **Control owner** | Confirm control mechanisms and context | Delete historical FAIL evidence to alter dashboards |
| **Assurance reviewer** | Evaluate evidence and issue professional verdicts | Alter original artifacts post-review |
| **Risk owner** | Accept residual risk per authority matrix | Directly flip FAIL to technical PASS |
| **Release approver** | Authorize rollouts per policy/conditions | Fabricate security evidence |
| **Audit/read-only** | Query metadata, view authorized artifacts | Upload, modify decisions, or access unrelated secrets |
| **Catalog administrator** | Manage system operations and retention policies | Read all raw artifacts by default without purpose |

### 21.1. Review Checklist

1. Does evidence come from an authenticated source and does the artifact exist?
2. Do the test procedure/criteria versions match the requirement?
3. Do scope units, environments, identities, and time windows align?
4. Which conditions were untested or skipped?
5. Is there counterevidence or open findings on the same control?
6. Did relevant changes occur after the observation?
7. Do source health, data gaps, and provenance affect the conclusion?
8. If vendor-supplied, does the report match exact product/period and responsibility?
9. Must sensitive data be redacted before export?
10. Are assessment rationale, reviewer, timestamp, and expected follow-ups fully recorded?

**A reviewer can conclude `INSUFFICIENT_EVIDENCE`**, even if the uploader is confident the test passed. This is a core assurance function, not a system bug.

## 22. RBAC, ABAC, Tenant Isolation, and Data Classification

The catalog directly touches sensitive details across business services. Access design should rely on **identity, purpose, data classification, scope ownership, and duration**.

### 22.1. Two Access Control Layers

- **Metadata permission:** who can know a finding/evidence exists, and view services and statuses?
- **Artifact permission:** who can download raw reports containing internal endpoints, object paths, user IDs, or payloads?

Not everyone allowed to view dashboards should download raw files. Issue short-lived signed retrievals only after **checking permissions at access time**; never drop long-TTL URLs into chat or public tickets.

### 22.2. Checking Tenant/Org Boundaries

If the catalog serves multiple tenants or business units, UI filtering is insufficient. Query layers, object storage access, search indexes, exports, and background jobs must enforce boundaries. Test:

- Reviewer A cannot see tenant B metadata unless granted.
- Artifact B's link cannot be downloaded using credential A.
- `search(query)` and pagination do not leak totals/summaries of policy-restricted records.
- Cache keys/search indexes and signed URLs respect permission revocations.
- Audit logs contain no raw secrets and do not leak data from source evidence.

### 22.3. Retention and Legal Hold

Evidence must be retained per policy, obligations, and audit needs, yet PII/secrets should not be kept forever just because they might be "useful". Implement:

- Retention classes by evidence type, sensitivity, and purpose.
- Authorized legal holds when investigations/disputes require them.
- Secure deletion/redaction upon expiry and end of retention obligations.
- Audit events for retention/disposal actions.
- Protection of catalog backups, exports, and replicas.
- Separation of "no longer active" from "permitted to purge history".

Do not pick an arbitrary universal retention year count; cross-check against active policies and obligations.

## 23. Source Health and Expected Population

One of the most vital capabilities is knowing **which sources must provide evidence yet currently fail to do so**.

### 23.1. Source Registry

| Field | Meaning |
| --- | --- |
| `source_id`, `owner` | Source and accountable operator |
| `supported_evidence_types` | Artifact/test types supplied by source |
| `expected_accounts/regions/assets` | Population the source must observe |
| `auth_method` and permissions profile | Access method and permission scope |
| `last_success_at`, `last_heartbeat_at` | Latest healthy source timestamp |
| `observed_period` | Window with actual data |
| `ingestion_lag`, `gap_intervals` | Delay and data-loss intervals |
| `schema_version` | Data mapping into catalog |
| `status`, `reason`, `incident_ref` | Health and required remediation |

### 23.2. Scanner Loses Permissions Scenario

This period's inventory has 8 production cloud accounts. The scanner reads only 6 because API permissions in accounts G/H were revoked. Correct conclusion:

- **6/8 accounts observed**, not "8/8 free of violations".
- G/H have `UNKNOWN_SOURCE_COVERAGE`; cannot assume compliance.
- Alert the source owner, restore appropriate least-privilege access, reconcile findings and the missing period.
- If verified failures exist on other accounts, still report failures; do not hide them behind the source outage.
- Records must log outage start, recovery time, and re-evaluation artifacts.

**Source health should be reconciled against an independent source when feasible.** A scanner self-reporting "completed" while an inventory collector sees two missing accounts cannot support a whole-production claim.

## 24. Assurance Evaluator: Which Conditions Permit PASS?

An evaluator must **evaluate relationships and conditions**, not just match artifacts by keyword. Pseudocode:

```text
function assessUnit(unit, scope, evidenceSet, policy, asOf):
    required = resolveRequirementsAndTests(unit, scope, policy)

    if not scopeApplicabilityAndOwnershipKnown(unit, scope):
        return UNKNOWN("SCOPE_OR_OWNER_UNRESOLVED")

    verifiedFailures = findVerifiedFailuresApplicableToUnit(
        unit, evidenceSet, asOf
    )
    if anyUnresolvedFailure(verifiedFailures):
        return FAIL("VERIFIED_CONTROL_FAILURE", verifiedFailures.refs)

    gaps = []

    if not requiredTestPopulationComplete(required, evidenceSet):
        gaps.add("REQUIRED_TESTS_MISSING")
    if not evidenceSourcesHealthyForPeriod(evidenceSet, required):
        gaps.add("SOURCE_COVERAGE_UNVERIFIED")
    if not evidenceBuildEnvironmentAndAssetMatch(unit, evidenceSet):
        gaps.add("SCOPE_OR_VERSION_MISMATCH")
    if not evidenceProvenanceAndIntegrityAccepted(evidenceSet):
        gaps.add("PROVENANCE_OR_INTEGRITY_GAP")
    if relevantChangeAfterEvidence(unit, evidenceSet, asOf):
        gaps.add("EVIDENCE_NEEDS_REVALIDATION")
    if anyRequiredTestNotRunOrInconclusive(required, evidenceSet):
        gaps.add("INCOMPLETE_VERIFICATION")

    if gaps is not empty:
        return UNKNOWN(gaps)

    if not expectedSecurityBehaviorsSupported(required, evidenceSet):
        return INCONCLUSIVE("CLAIM_NOT_DEMONSTRATED")

    return PASS_WITH_SCOPE(
        unit=unit.id,
        evidenceRefs=verifiedEvidenceRefs(evidenceSet),
        criteriaVersion=policy.version,
        asOf=asOf
    )
```

### 24.1. Why Check FAIL Before UNKNOWN?

A **verified, unresolved control failure** can persist even if a new source gap appears. If the evaluator immediately returned `UNKNOWN` whenever a report is missing, it could mask a previously verified finding. Hence track **in parallel** both `verifiedFailure` and `coverageGaps`; the pseudocode returns FAIL per policy for an unresolved failure while preserving missing sources as limitations.

If FAIL evidence lacks provenance to verify the exact asset/build, triage rather than blindly marking it a verified failure. When multiple requirements/tests apply, `PASS_WITH_SCOPE` is granted only when **all mandatory conditions** are verified, not merely because no errors turned up.

### 24.2. Risk Acceptance Does Not Alter Verdict

An approved exception or risk acceptance may authorize conditional operation; it never flips a control's `FAIL` or `UNKNOWN` result. Store `risk_decision_id`, authority, scope, expiry, and conditions in a separate registry linked to the assessment/finding.

## 25. Evidence Invalidation and Continuous Assurance

Evidence is valid within **context**. After a material change, claims may need revalidation even while the old artifact remains intact.

| Trigger | Evidence/claims typically impacted | Action |
| --- | --- | --- |
| New build deployed | Tests tied to old image digest | Re-run impacted tests, verify runtime digest |
| New API route/export path | Tenant authorization test coverage | Update route inventory and negative matrix |
| IAM role/policy change | Least privilege, privileged access | Re-evaluate effective permissions |
| New cloud account/region | Cloud baseline and log sources | Onboard population, track evidence gaps |
| KMS policy/key rotation | Encryption and restore | Key-use/restore retests |
| Collector schema/outage | Audit/detection operating claims | Source health, synthetic events, interval gaps |
| New vendor integration | Third-party controls and data handling | Review obligations, integration tests |
| Incident/penetration finding | Threat assumptions and control effectiveness | Finding, containment, RCA, reassessment |
| Policy requirement change | Applicability/criteria | Version and reassess |
| Exception expiry | Decision validity | Escalate, remediate, or re-approve under authority |

### 25.1. Invalidation Does Not Mean Deleting Evidence

After a new deploy, the old build's report still matters for historical assurance and audits. Tag records as:

- `VALID_AS_OF_T0`: evidence valid for the historical conclusion.
- `NEEDS_REVALIDATION_FOR_T1`: unproven for the new build/environment.
- `SUPERSEDED_FOR_CURRENT`: superseded by newer current-state evidence.
- `HISTORICAL_RETAINED`: retained under retention/record policies.

Never retroactively rewrite all historical verdicts into today's FAIL or PASS; **as-of accuracy** is essential to explain past decisions.

### 25.2. Reconciliation When Events Drop

Event buses can lag or drop messages. Alongside event-driven invalidation, periodically compare **inventory snapshots, runtime states, expected source lists, and the evidence registry**. If the change-event source is unhealthy, never assume "no new changes occurred".

## 26. Findings, Remediation, and Evidence Lineage

When an assessment FAILS, the catalog creates or links a **finding**, rather than automatically treating every failing artifact as a separate finding.

### 26.1. One Finding Can Have Multiple Evidence Items

Example:

- `EV-001`: negative API test FAILS.
- `EV-002`: cloud access log shows unauthorized route invocation in test data.
- `FIND-12`: finding "export authorization bypass" with affected scope and owner.
- `CH-19`: change fixing resource-level authorization.
- `EV-003`: retest PASSES on the new build.
- `ASM-03`: reviewer confirms remediation within the new scope.
- `FIND-12`: `VERIFIED_CLOSED` once closure criteria pass, retaining original `detected_at`.

**Do not delete** `EV-001`, and do not reset finding aging if a fix reopens; retain original timeline, fix attempts, retest outcomes, and regression links.

### 26.2. Control Verdicts and Risk Decisions Are Two Separate Tracks

```text
Technical assurance:
  finding → root cause → fix deployed → retest → verified remediation

Risk governance:
  risk scenario → residual risk → owner/authority →
  conditional acceptance/exception → expiry/monitoring

Both tracks link yet never replace each other.
```

An exception may be active while the finding remains OPEN. Reporting must show **open findings, verified failures, accepted risks, and conditions** rather than collapsing everything into a `closed` flag.

## 27. Dashboard Design and Proper Interpretation

### 27.1. Engineering/SecOps Dashboard

| Metric | Purpose |
| --- | --- |
| Required units per service/control | Know what needs verification |
| Evidence validation failures/quarantine | Fix connectors/schemas/provenance |
| Missing required tests/sources | Avoid dropping scope from evaluation |
| Current PASS/FAIL/UNKNOWN by unit | Execute remediation and testing |
| Source health/ingestion lag | Detect data loss or delays |
| Stale evidence from change events | Prioritize retesting |
| Open findings and remediation aging | Track verified control failures |
| Reviewer backlog/overdue | Clear verification bottlenecks |
| Critical bypasses/failed negative tests | Containment and escalation |

### 27.2. Risk/Audit Dashboard

| Metric | Decision question |
| --- | --- |
| Scope version and catalog population | Are we reporting on all subjects requiring protection? |
| Verified PASS coverage and UNKNOWN | How much is proven versus unknown? |
| Critical open findings | Which risks remain unremediated? |
| Evidence source health/trust | Can conclusions for the period be trusted? |
| Accepted residual risks and expiry | Which conditions have time-bound approval? |
| Program exclusions/deferred | What is unassessed and why? |
| Assurance statement lineage | Can a reviewer reconstruct decisions? |
| Missing owners/approvals | Governance weaknesses needing action |
| Trends with denominator changes | Genuine improvement or changed counting method? |

### 27.3. Avoid KPIs That Conceal Bad Data

- Do not count only uploaded artifacts.
- Do not report only `99% tests PASS` if a hard-stop test FAILS.
- Do not treat `0 findings` as good when collectors/sources are offline.
- Do not shrink the population to make coverage look prettier.
- Do not count approved exceptions as compliant.
- Do not compute observed pass rate while ignoring unknown counts.
- Do not treat evidence from a shared source as multiple independent corroborations.

## 28. Phased Project Execution Plan

### Phase A — Scope and Requirements Model

**Inputs:** BillingCloud scenario, fictional risk register, controls, and source inventory.

**Tasks:**

1. Write a scope statement for production billing and lab tests.
2. Select 12 required units, identify owners and policy version.
3. List test procedures and acceptance criteria per control.
4. Describe third-party/shared controls, exclusions, and unknowns.

**Deliverables:** D1, scope version, risk-to-control mapping.

**Checkpoint:** a reviewer reading only the scope statement must know **what the 12 units are**, not just "12 tests".

### Phase B — Data Model and Security Design

**Tasks:**

1. Draw the ERD and keys.
2. Design the metadata contract for all four evidence types.
3. Choose source/ingestion trust models, RBAC/ABAC, and retention.
4. Define as-of snapshots, linkage, dedup, and evidence lineage.

**Deliverables:** D2, D3, D6.

**Checkpoint:** every artifact has provenance and scope, with zero credentials in metadata.

### Phase C — Ingestion and Validation

**Tasks:**

1. Create mock artifacts covering all four types.
2. Ingest into the catalog via API/script or manually with versioning.
3. Verify schemas, content digests, source identities, completeness.
4. Intentionally inject a bad hash, stale timestamp, wrong region, and duplicate run to test quarantine.
5. Link artifacts to scope units/test procedures.

**Deliverables:** D4, ingestion audit logs, and error cases.

**Checkpoint:** uploaded evidence **does not** equate to reviewed evidence.

### Phase D — Assessment and Reporting

**Tasks:**

1. Assess the 12 units: 7 PASS, 2 FAIL, 3 UNKNOWN per dataset.
2. Create findings for the two substantiated FAILs.
3. Calculate metrics with exact denominators, keeping UNKNOWN.
4. Write reports for the service owner and risk committee.
5. Export an `as_of` evidence package with refs/limitations.

**Deliverables:** D5, D7, and initial assurance statement.

**Checkpoint:** `verified pass coverage = 7/12`, never using `7/9` as the whole-scope denominator.

### Phase E — Change, Revalidation, and Audit

**Tasks:**

1. Generate events for a new build deploy, source outage, and expired exception.
2. Verify affected claims become `NEEDS_REVALIDATION`.
3. Add a passing retest post-fix while retaining prior FAIL evidence.
4. Reconstruct snapshot T0 and snapshot T1.
5. Run an audit drill from claim down to artifact and reviewer decision.

**Deliverables:** D8 and final scoped conclusion.

**Checkpoint:** T1 outcomes never overwrite T0 historical outcomes.

## 29. Functional, Security, and Auditability Test Matrix

A catalog must be tested **like a security-critical system**. These cases serve as an acceptance suite.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| **EC-01** | Valid producer sends metadata and artifact with valid schema/digest | Received, validated; not auto-PASS |
| **EC-02** | Producer unauthorized to submit evidence for service B | Rejected, audit event |
| **EC-03** | Client sends forged `reviewed_by=security_lead` | Server ignores self-asserted identity |
| **EC-04** | `sha256_hex` mismatches stored bytes | Quarantined with reason code |
| **EC-05** | Same source run/idempotency key sent twice | Does not duplicate independent evidence |
| **EC-06** | Same source run ID with different bytes/digest | Conflict/quarantined, not overwritten |
| **EC-07** | Metadata commits yet artifact upload fails | Incomplete/reconciliation state; unreviewable |
| **EC-08** | Artifact contains secrets in log fields | Restricted/quarantined/redacted per policy |
| **EC-09** | Reviewer unauthorized for raw artifact | Download blocked, metadata limited |
| **EC-10** | Tenant A tries downloading tenant B artifact via known URI | Denied at retrieval, not just UI |
| **EC-11** | Signed retrieval link used after revocation/expiry | Denied per policy |
| **EC-12** | Reviewer uses staging evidence to PASS production | Rejected for scope mismatch |
| **EC-13** | Tested build digest differs from deployed digest | `NEEDS_REVALIDATION` |
| **EC-14** | IAM evidence observed pre-role-change yet uploaded post-change | Stale, does not update current PASS |
| **EC-15** | 1 route passes yet claim asserts all export routes | Coverage gap / claim scope restricted |
| **EC-16** | Source test passes yet required negative test hasn't run | UNKNOWN/NOT_TESTED, not PASS |
| **EC-17** | Scanner loses access to 2 of 8 accounts | Coverage=6/8 and 2 UNKNOWN |
| **EC-18** | Collector loses one source during operating period | Gap interval and limitation |
| **EC-19** | Synthetic logging test passes at end T yet mid-period dropped events | Cannot claim operating continuity |
| **EC-20** | One verified FAIL alongside 10 PASSES on same control | Overall claim does not auto-PASS |
| **EC-21** | Active risk acceptance exists for FAIL finding | Finding FAIL remains; decision shown separately |
| **EC-22** | Expired exception | Escalation and not treated as active approval |
| **EC-23** | Patch merged yet undeployed | Not yet `VERIFIED_REMEDIATED` |
| **EC-24** | Retest PASSES on new build | Versioned assessment; historical FAIL preserved |
| **EC-25** | Finding reopened after failed retest | Retain detected_at/lineage, never arbitrarily reset age |
| **EC-26** | KMS policy changes after restore test | Revalidation required for recovery claim |
| **EC-27** | Vendor report covers wrong product/audit period | Does not support integration claim |
| **EC-28** | New API route appears lacking unit/test | Inventory trigger, expand scope |
| **EC-29** | New cloud account lacks owner | UNCLASSIFIED/pending onboarding, not N/A |
| **EC-30** | Required unit lacks an assessment | LEFT JOIN outputs UNKNOWN, stays in denominator |
| **EC-31** | 12 units = 7 PASS + 2 FAIL + 3 UNKNOWN | Coverage 75%; PASS 58.33%; observed pass 77.78% |
| **EC-32** | Query divides by denominator 0 | Returns N/A / no applicable units, not 100% |
| **EC-33** | Source rule pack changes, increasing finding count | Note method change, do not infer regression |
| **EC-34** | Reviewer edits old verdict without creating event/version | Audit fails; allow append correction/supersession only |
| **EC-35** | Report past retention yet under legal hold | Do not delete violating policy |
| **EC-36** | Document under legal hold exported publicly | Denied without proper authority/conditions |
| **EC-37** | One evidence item links two units while covering only one | Second link rejected/marked insufficient |
| **EC-38** | Two reports from same scanner counted as "independent" | Independence analysis flags warning |
| **EC-39** | Artifact store returns bytes mismatching metadata digest | Integrity alert, block prior review usage |
| **EC-40** | Assessment history has T0 and T1 | Can reconstruct distinct conclusions per as_of |
| **EC-41** | Dashboard filters out unknown assets | Reporting test FAILS |
| **EC-42** | Latest evidence only has status ERROR | Current verdict UNKNOWN/ERROR, not auto-PASS |
| **EC-43** | Known verified FAIL alongside new offline source | Preserve failure and add source gap, don't hide finding |
| **EC-44** | Access permissions change after link creation | Authorization-on-access and signed URL tests |
| **EC-45** | Audit viewer accesses sensitive info without purpose | ABAC/dynamic approval denies or restricts |
| **EC-46** | S3/object store version missing from historical package | Reproducibility gap, alert |
| **EC-47** | Required control has tests without risk/requirement mapping | Traceability failure, remediation required |
| **EC-48** | PASS assessment signed by unauthorized reviewer | SoD/approval validation fails |

### 29.1. Criteria to Pass the Test Suite

Do not look solely at `48/48 tests executed`. Adverse tests like reviewer spoofing, digest mismatches, cross-tenant retrieval, and hidden verified failures are **security-critical cases**. A critical failure cannot be downplayed by passing the remaining tests.

Every test should record `test_id`, inputs, expected, actual, scope, build/config, tester, time, artifacts, and defect links. For destructive tests, use authorized simulated environments/targets.

## 30. Backward Audit: Proving the Catalog Works

Pick **three dossiers**: one PASS, one FAIL, and one UNKNOWN; ask a reviewer who did not participate in design to answer:

1. Which security objective and risk led to the requirement?
2. Which requirement/control version applied?
3. Was the unit in the required population; who owned it and what was the period?
4. Which test procedure and acceptance criteria applied?
5. Which evidence was produced by which source, when, with which artifact?
6. To what extent were evidence integrity/provenance verified?
7. Were there source outages, new assets, skipped tests, or missing population?
8. Which reviewer confirmed the verdict, when, and with what rationale?
9. Were there findings, risk acceptances, or exceptions without altering the verdict?
10. Were material changes between T0 and T1 recorded/invalidated?
11. If a FAIL was fixed, did the retest match the right release/environment?
12. Can the package be reproduced and its limitations understood without asking the author?

**If un-reproducible**, record `ASSURANCE_GAP` and add the missing fields/workflows. A catalog holding thousands of artifacts that cannot answer these questions has missed the project goal.

## 31. Sample Assurance Conclusion Report

Conclusions must specify **scope and results** rather than claiming absolute safety.

> **Scope:** 12 control–asset/test-path units in `SCOPE-BILLING-v1` across the listed assessment period and environment.
>
> **Verified results:** 7 units PASS, 2 units FAIL based on reviewed evidence; 3 units UNKNOWN due to insufficient tests/sources. Evidence coverage is `9/12 = 75%`, verified PASS coverage `7/12 ≈ 58.33%`, observed PASS rate `7/9 ≈ 77.78%`.
>
> **Counterevidence:** a negative test in the fictional set found export authorization failed, and an IAM effective-permissions review failed criteria for an in-scope service role. Both failures require triage, containment/remediation, and proper retests.
>
> **Limitations:** PASS verdicts apply strictly to the documented units, test methods, artifact/config versions, and periods. Signed URL validation, export-worker source health, and restore on dataset B lack sufficient evidence; full tenant isolation, logging continuity, and recoverability cannot be concluded.
>
> **Decision:** do not use this report as confirmation that "the entire platform is secure"; control failures and evidence gaps are managed under assurance program owners, plans, and approval authorities. Any release decisions or risk acceptances must be recorded separately under governance.

All figures above belong to the **fictional training dataset for practicing how to draw conclusions**. Real conclusions must accompany traceable IDs, evidence snapshots, reviewers, and approval records.

## 32. Project Grading Rubric

Use a 100-point scale for submissions:

| Criterion | Points | Indicators of success |
| --- | ---: | --- |
| Scope/risk/requirements | 15 | Population, claims, owners, boundaries, and test scope clear |
| Data model and traceability | 20 | Semantically valid links, versioning, evidence lineage, claim-to-artifact |
| Provenance, integrity, timestamps | 15 | Separates observed/ingested/reviewed, digests, source trust, and history |
| Ingestion, error handling, source health | 15 | Quarantine, idempotency, source gaps, no auto-PASS |
| Assessment/coverage/reporting | 15 | Accurate PASS/FAIL/UNKNOWN, reproducible figures |
| Security, privacy, governance | 10 | RBAC/ABAC, sensitivity, SoD, retention, and approvals |
| Test cases, audit reconstruction | 10 | Negative/failure-mode tests, as-of history, and evidence packages |
| **Total** | **100** | Security-critical criteria must not be skipped |

**Failing conditions regardless of total score:** allowing producers to self-approve reviews, cross-tenant access to raw artifacts, turning missing sources into PASS, overwriting historical FAIL evidence, or failing to trace a critical claim.

### 32.1. Submission Checklist

- [ ] D1 specifies scope version, risks, security objectives, and population.
- [ ] D2 includes ERD, keys, cardinality, and schema constraints.
- [ ] D3 defines mandatory fields by evidence type.
- [ ] D4 covers ingestion, duplicates, mismatches, and quarantine cases.
- [ ] D5 calculates PASS/FAIL/UNKNOWN accurately with full denominators.
- [ ] D6 specifies metadata/artifact access control, source auth, and privacy controls.
- [ ] D7 includes manifest/YAML/API examples and coverage queries.
- [ ] D8 includes test plans, audit reconstruction, and assurance conclusion.
- [ ] Preserves FAIL → remediation → retest history without overwriting.
- [ ] Covers change-trigger revalidation and source-health monitoring.
- [ ] Specifies owners/reviewers/decision authorities and retention.
- [ ] Every claim in the conclusion specifies scope, timestamps, evidence refs, and limitations.

## 33. Common Mistakes and How to Avoid Them

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| Evidence catalog is just a file folder | Unknown which claim evidence supports | Metadata + relations + reviewer assessments |
| One uploaded file = control PASS | Unknown scope and contents | Validation, criteria, and independent reviews |
| Not storing build/config/version | Scanned artifact differs from deployed artifact | Provenance and runtime linkage |
| Using upload date as freshness | Stale evidence looks brand new | Observation/period + invalidation |
| Missing required population | Unknown test coverage | Inventory snapshots and scope units |
| Dropping UNKNOWN from denominator | Fake green dashboard | LEFT JOIN and full denominator |
| Folding FAIL into accepted risk and closing | Hides control gaps | Separate technical/governance statuses |
| Staging test used to support production | Different env/IAM | Match scope + post-deploy verification |
| Scanner lacking permission = 0 findings | Blind spot | Health and source availability checks |
| Many average PASSES mask a critical FAIL | False assurance | Policy-based blockers |
| Valid hash treated as trusted source | Source itself may be untrustworthy | Authenticated provenance and reviewers |
| Reviewer picks sources without audit | Conflict of interest | Review/SoD and event trails |
| Overwriting FAIL evidence with PASS retest | Loss of decision history | Append-only lineage and snapshots |
| Artifacts with PII in public search index | Information leakage | Classification, redaction, index ACLs |
| Signed URL outlives revocation | Extended unauthorized access | Authorization-on-access and short TTLs |
| Infinite retention | Increases privacy/security risk | Policy-based retention and legal holds |
| Shared control PASS across all services | Configs/scopes may differ | Control–asset links and local verification |
| Ignoring manual changes | Unnoticed stale evidence | Change events + re-snapshots |
| One test template for all controls | Misaligned verification target | Evidence type profiles |
| Testing only ingest happy path | Misses spoofing/mismatches | Negative & failure-mode tests |
| Dashboard shows only PASS numbers | Fails to support governance | Findings, gaps, expiry, source health |
| Claiming "security fully assured" | Exceeds finite evidence bounds | Scoped conclusions and limitations |

## 34. Future Evolution Beyond the Prototype

Once the MVP passes core tests, expand by risk priority:

1. **Evidence adapters:** versioned schema mappings for CI/CD, cloud IAM, vulnerability scans, SIEM, tickets, and provider reports.
2. **Policy-driven assessment:** requirements/control applicability, review thresholds, and evidence freshness triggers.
3. **Assurance graph:** backward queries across risk/control/asset/claim dependencies, detecting orphan controls and shared failures.
4. **Continuous evidence health:** heartbeats, expected source populations, event-gap reconciliation, and drift alerts.
5. **Tamper-evident audit trail:** verifiable signatures/attestations and history without replacing source trust.
6. **Evidence package exports:** `as_of` snapshots, restricted access, signed manifests, and controlled retrieval.
7. **Privacy-by-design:** redaction workflows, data minimization, retention, and legal holds.
8. **Control improvement analytics:** recurring root causes, remediation verification, CAPA effectiveness.
9. **Risk-aware prioritization:** focus on critical unknowns and verified failures rather than maximizing file count.
10. **Independent reassessment:** cross-check against alternate inventories/producers to reduce single-source dashboard blind spots.

Do not start with "AI scoring security from raw PDFs". If automated tools suggest mappings or extract text, preserve **provenance, reviewer control, confidence/unknowns, sensitive evidence protection, and traceability back to raw artifacts**. An inaccurate summarizer must never replace authorized risk decisions.

## 35. Key Takeaways and Completion Requirements

**A good evidence catalog is infrastructure for security assurance reasoning, not a folder of PASS files.** It must know **which subjects require proof, where data originates, which state was verified, when/where evidence still applies, who holds authority to conclude, and which changes trigger review**.

Keep four truths independent:

1. **Does the control meet the security objective within the tested scope?**
2. **Is the evidence sufficient, from the right source, and timely?**
3. **Does the finding/risk still exist, is it contained, fixed, or retested?**
4. **Is any exception or risk acceptance valid within scope and expiry?**

The project succeeds when a reviewer can walk from **risk → security objective → requirement → control → required population → test → evidence/provenance → assessment → assurance claim → finding/risk decision → revalidation**, while accurately exposing everything lacking sufficient evidence. That is how **SECURITY_SECURITY_ASSURANCE** organizes evidence-based assessment and continuous security assurance improvement in development and operations.
