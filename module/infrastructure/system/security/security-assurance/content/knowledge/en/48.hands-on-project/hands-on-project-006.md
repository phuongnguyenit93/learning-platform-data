# Hands-on Project: Creating an Evidence-Based Security Review for a Release

A **security review** is a structured assessment to determine whether a design, change, or release **meets applicable security objectives within a defined scope**, based on analyzing assets, threats, requirements, security controls, testing, and evidence. The review must clearly distinguish **what is proven, what lacks sufficient evidence, what is refuted, what residual risk remains, and who holds decision authority**.

This lesson belongs to the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to build an evidence-based way to evaluate whether a system meets security objectives: from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous security assurance across development and operations.

This is an **end-to-end hands-on project**, not just a questionnaire checklist. Learners act as the **security reviewer** for a multi-tenant SaaS application preparing to release a document export feature. All systems, users, assets, events, IDs, and test results in this lesson are **fictional data** for practice. No real environment access is required; never imply that the simulated tests below were executed in reality.

> **Final output:** a **Security Review Package** capable of explaining to engineering, risk owners, and auditors: *what was reviewed, against which criteria, using what evidence, what issues were found, how they will be fixed, and whether the recommendation is GO, NO-GO, or conditional GO?*

---

## 1. Learning Outcomes

Upon completing the project, learners can:

1. Write a **review charter** covering objectives, scope, out-of-scope items, stakeholders, authority, and conclusion criteria.
2. Identify **assets, data flows, trust boundaries, roles, environments, endpoints, and dependencies**.
3. Perform **delta threat modeling** and convert threat scenarios into security requirements/control tests.
4. Build a **control–claim–evidence matrix**, distinguishing design, implementation, and operation.
5. Evaluate **evidence provenance, relevance, sufficiency, coverage, freshness, and counterevidence**.
6. Plan and analyze **positive/negative security tests** using authorized data.
7. Document a **finding** with criteria, observed condition, impact, root-cause hypothesis, evidence, owner, and remediation.
8. Distinguish **PASS, FAIL, NOT DEMONSTRATED, EXCEPTED**, avoiding substituting Done tickets or clean scans for verification.
9. Make **GO, CONDITIONAL GO, HOLD, or NO-GO** decisions based on blockers, residual risk, and authority.
10. Produce a security review report with history, limitations, CAP, retest plans, reviewers, and follow-up triggers.

### 1.1. Required Deliverables

A complete practice run produces the following components, which may be combined into a single Markdown report with YAML appendices:

| Deliverable ID | Content | Minimum criteria |
|---|---|---|
| **D1** | Review charter & scope | Version ID, environments, data, exclusions |
| **D2** | Architecture/data-flow review | Diagrams, assets, trust boundaries, security assumptions |
| **D3** | Threat & risk register | At least 6 risk scenarios with risk levels and safeguards |
| **D4** | Control–claim–evidence matrix | At least 8 criteria, statuses, evidence references, and gaps |
| **D5** | Security test matrix | Positive/negative/regression tests, coverage, and expected/actual |
| **D6** | Findings & remediation plan | At least 3 findings/gaps with owners, priorities, closure criteria |
| **D7** | Release decision | GO/NO-GO with rationale, conditions, and proper authority |
| **D8** | Security review report | Executive summary, assumptions, limitations, evidence index, sign-off |

**Building a new application or running exploit tools is not required.** The goal is learning **how to design, evaluate, and reason from evidence**. If an authorized lab environment is available, safe tests may be rerun and simulated sources replaced with actual recorded results.

## 2. Fictional Project Context

The product is **DocSphere**, a document management SaaS application for multiple enterprise customers (*tenants*). Each tenant has separate documents, users, and roles. New release **REL-DS-024**, candidate **rc-2**, is preparing for production rollout across two regions, **region-a** and **region-b**.

### 2.1. Existing Functionality

- Authentication via an Identity Provider (IdP); API receives validated access tokens.
- Users read and edit documents belonging to their tenant according to their role.
- Backend stores document metadata and permissions in a database.
- File contents reside in private object storage.
- Audit events flow from the application through a log collector to the SIEM.
- Scheduled backups and a tested recovery procedure exist.

### 2.2. Changes in the New Release

| Change ID | Description | Security properties potentially affected |
|---|---|---|
| CHG-101 | Add API to create an export job for a set of documents | Object/tenant authorization, confidentiality |
| CHG-102 | Worker generates a ZIP archive and stores output in object storage | Data isolation, confidentiality, integrity, encryption |
| CHG-103 | Return a **time-limited download link** to retrieve the export | Link capability, expiration, access control, leakage |
| CHG-104 | Add **support-operator** role for customer support | Privilege separation, auditability |
| CHG-105 | Change audit event format for exports and downloads | Detection, SIEM parsing, evidence completeness |
| CHG-106 | Rolling deployment across two regions | Mixed-version behavior, rollback, coverage |

The security review must not only examine individual changes, but also evaluate the **end-to-end data path**: create job → worker processes → store ZIP → issue link → download file → emit audit event → monitor.

### 2.3. Assets and Criticality

| Asset | Function | Fictional criticality |
|---|---|---|
| API Gateway | Routing and preliminary authentication | High |
| Document API | Document permission checks | Critical |
| Export API | Receives job creation and status requests | Critical |
| Export Worker | Queries data, packages ZIPs | Critical |
| Database | Document metadata, tenant ownership, export job state | Critical |
| Object Storage | File contents and export artifacts | Critical |
| IdP/IAM | Principals, tokens, roles, and service identities | Critical |
| SIEM/log collector | Audit trail, alerting, and investigation | High |
| CI/CD & release manifest | Building and deploying versions | High |
| DR backups | Recovering data and operations | High |

"High/Critical" labels are for learning only; real organizations must follow approved risk methodologies and data classifications.

### 2.4. Roles and Access Principles

| Role | Valid permissions | Mandatory limits |
|---|---|---|
| **tenant-viewer** | View authorized documents within own tenant | Cannot edit or export all data unless granted |
| **tenant-editor** | Read/edit permitted documents, create exports within approved scope | Cannot export documents from another tenant |
| **tenant-admin** | Manage permissions and exports within own tenant | Cannot administer other tenants |
| **support-operator** | Assist per approved requests and workflows | Must not hold default read access to customer content across all tenants |
| **export-worker** | Read legitimately requested data to execute jobs | Must not use wildcard rights to query arbitrary tenants |
| **platform-admin** | Operate infrastructure under delegated authority | Data access must be controlled and separately audited |

**Highest tenant-isolation requirement:** no principal may read another tenant's document content simply by altering inputs or using a link/job ID not belonging to them.

### 2.5. Sample Release Endpoints

| Fictional endpoint | Purpose |
|---|---|
| GET /v2/documents/{docId} | Read permitted metadata and content |
| PATCH /v2/documents/{docId} | Edit document metadata |
| POST /v2/exports | Create an export job with document filters |
| GET /v2/exports/{jobId} | View export job status |
| GET /v2/exports/{jobId}/download | Retrieve download capability/link |
| GET /v2/export-files/{fileId} | Download file via API path depending on configuration |
| POST /v2/support/access-requests | Request approved support access |
| GET /v2/audit-events | Query audit logs per role and tenant |

These illustrative endpoints are not real APIs. Never probe these URLs on systems you are not authorized to test.

## 3. Security Requirements and Review Criteria

Assume the organization sets the following requirements for the release:

| ID | Security requirement | Testable criteria |
|---|---|---|
| **SEC-AUTHN-01** | Tokens must be properly authenticated | Forged/invalid tokens rejected; valid flows succeed |
| **SEC-AUTHZ-02** | Every document/export action checks tenant and object | Read, job creation, job viewing, link retrieval, and download paths cannot exceed authority |
| **SEC-PRIV-03** | Support privileges must be minimal, approved, and audited | Support cannot self-grant content access outside approved tickets |
| **SEC-DATA-04** | Export files must be protected per data classification | Private storage, encryption, retention, and appropriate access |
| **SEC-LINK-05** | Download links have bounded abuse potential | Expiry, scope/capability, and sharing governed per policy |
| **SEC-LOG-06** | Key export/download actions emit audit events | Events accurately identify principal/tenant/job and reach SIEM |
| **SEC-BUILD-07** | Tested artifact must match released artifact | Commit/digest/manifest and runtime version reconcile |
| **SEC-REL-08** | Release controls blast radius and recovery | Appropriate canary, stopping conditions, rollback/forward fix |
| **SEC-DR-09** | Data and export-related dependencies have recovery plans | Restore/key-access tests performed as risk requires |
| **SEC-FIND-10** | Findings must be fixed or hold valid risk decisions | Blocking findings never marked PASS before verified fixed |
| **SEC-EVD-11** | Evidence covers population, version, and period | Missing source/region/role marked UNKNOWN and addressed |
| **SEC-EXC-12** | Exceptions have scope, duration, conditions, and proper approver | Expired or out-of-scope exceptions treated as invalid |

**Note:** these are fictional lab requirements, not verbatim ISO/NIST standards or legal mandates. In real enterprises, draw criteria from effective security policies, standards, contracts, and risk appetite.

## 4. System Boundaries and Data-Flow Diagram

A sufficient diagram to begin the review:

~~~mermaid
flowchart LR
    U["Tenant user / Support operator"] -->|Access token| G["API Gateway"]
    G --> A["Document & Export API"]
    A --> I["IdP / AuthN / Role policies"]
    A --> D[("Metadata DB")]
    A --> Q["Export job queue"]
    Q --> W["Export Worker"]
    W --> D
    W --> O[("Private Object Storage")]
    A --> L["Signed URL / download endpoint"]
    L --> O
    A --> E["Audit Event Collector"]
    W --> E
    E --> S["SIEM / Alerting"]
    O --> B["Backup / DR"]
~~~

### 4.1. Trust Boundaries to Mark

**TB1 — Internet/user → gateway:** tokens, sessions, rate limits, API exposure.

**TB2 — Gateway → backend:** does the backend enforce per-object permissions without trusting client-supplied headers?

**TB3 — API → queue → worker:** are job payloads bound to tenant/principal/permissions at execution time?

**TB4 — Worker → database/object storage:** does the service identity exceed least privilege or can it read another tenant's data?

**TB5 — API/link holder → export artifact:** is the URL a bearer capability or does it require additional authentication? If leaked, who can use it per policy?

**TB6 — Application/worker → SIEM:** are events complete, consistent, secret-free, and monitored when the pipeline fails?

**TB7 — Production → backups/DR:** encryption, key access, retention, and restoration.

Learners must **add at least two access/failure paths** not yet explicit in the diagram, such as older versions during rolling deployments, support tooling accessing storage directly, or cached upload/export artifacts.

### 4.2. Assumptions to Verify, Not Treat as Facts

- Tokens are properly signed and tenant claims are trustworthy.
- All API endpoints share the same security middleware.
- Workers process only legitimately created jobs.
- Time-limited links work only for the authorized user/tenant per requirements.
- Storage is non-public with no backdoors bypassing the gateway.
- SIEM receives all export/download events.
- Both regions run the same release candidate upon full rollout.
- Backups are restorable and keys are properly permissioned.

Every assumption must have **supporting evidence or be clearly flagged unverified**. This is the core skill of a security review.

## 5. Safety Rules and Practice Methodology

This project allows evaluating **fictional documents and simulated test results**. If building your own lab:

1. Use only environments and accounts **you are authorized to test**.
2. Use **fictional** tenants, users, secrets, and documents—never real customer data.
3. Do not scan, probe, or download data from third-party systems.
4. Negative tests should verify denial behavior via controlled fixtures, without destructive exploit payloads.
5. Do not create real public storage buckets with sensitive data just to "see if the detector catches it".
6. Bound tests by rate, resources, permissions, and rollback; preserve evidence without increasing risk.
7. If relying strictly on the lesson's evidence pack, mark every test/decision **SIMULATED**; never call them "verified in production".

**Never use examples in this lesson as an actual audit record or approved risk report.**

## 6. Input Evidence Pack for the Project

Learners receive the following **fictional evidence pack**. Some artifacts support claims, some are insufficient, and some provide counterevidence. Do not alter inputs to make the conclusion look better.

| Ref | Fictional artifact | Usable information | Limitations/warnings |
|---|---|---|---|
| **E-01** | Release manifest | rc-2, commit C24, API/worker image digests, intended two-region rollout | Does not prove both regions deployed yet |
| **E-02** | Security requirements & role matrix | 12 criteria from Section 3, tenant scope, and roles | Design only; does not prove enforcement |
| **E-03** | CI report for rc-2 | 245 unit tests PASS, dependency scan clean under enabled rules | Lacks export link tests; scanner covered API image only |
| **E-04** | AuthN integration tests | Valid tokens accepted; missing/bad-signature tokens rejected at gateway | Excludes internal paths bypassing gateway |
| **E-05** | Document API test report | Same-tenant read/edit PASS; cross-tenant GET denied | Tested only 6/8 endpoints; omits export download |
| **E-06** | Export job test | Tenant A creates job for doc A; API rejects creating job referencing doc B | Does not prove worker and link enforce tenant checks |
| **E-07** | Download security test | User B received export content created by user A using a fictional link shared outside approved channels | **Counterevidence** to SEC-AUTHZ-02 / SEC-LINK-05; impact needs classification |
| **E-08** | Support role review | Support role can view export job metadata across multiple tenants; business justification unapproved | Scope & least privilege unproven |
| **E-09** | Cloud configuration snapshot | Object storage private with encryption on in region-a at 10:00 UTC day T | Missing region-b and config history |
| **E-10** | SIEM parser test | Export-create events reach SIEM; new download-event format unrecognized by parser | **Counterevidence** for download logging requirement |
| **E-11** | Deployment observation | region-a runs rc-2; region-b still runs rc-1 at time T | Cannot conclude full release rolled out |
| **E-12** | Remediation ticket | API team notes "Fix signed link check implemented in PR-77"; ticket status Done | Missing new digest, deploy proof, or retest |
| **E-13** | Risk/exception registry | No valid approval found for authz/download bypass or logging gap | Cannot self-assign risk accepted |
| **E-14** | DR rehearsal summary | Backup job PASS; latest restore has not tested rc-2 key/worker versions | Insufficient evidence for new recovery path |
| **E-15** | Source inventory & health | 7/8 endpoints have logging source coverage; new download route lacks synthetic event | Cannot report "100% logging coverage" |
| **E-16** | QA regression report | Valid export works on rc-2 in staging; no results for mixed region-a/b versions | Mixed rolling-deploy compatibility unproven |

### 6.1. Detailed Fictional Test Dataset

Treat all following IDs as **safe fixtures** unrelated to real customer data:

~~~yaml
fictional_test_dataset:
  tenants:
    - id: tenant-a
      users:
        - {id: alice, role: tenant-editor}
        - {id: ana, role: tenant-admin}
      documents: [doc-a1, doc-a2]
    - id: tenant-b
      users:
        - {id: bob, role: tenant-viewer}
        - {id: ben, role: tenant-admin}
      documents: [doc-b1, doc-b2]
  system:
    support_principal: support-s1
    export_worker_principal: worker-exports
  jobs:
    - {id: job-a1, owner_tenant: tenant-a, output: file-a1}
  release_candidate: rc-2
  test_environment: approved-staging
  dataset_classification: synthetic
~~~

Distinguish:
- **Negative:** Bob in tenant B must not read doc-a1, view job-a1, or obtain file-a1 content unauthorized.
- **Positive:** Alice can export authorized tenant A documents and download results if policy is met.
- **Regression:** support role cannot self-escalate, audit events appear, and old/new versions remain compatible during rollout windows where required.

### 6.2. Intentional Inconsistencies

E-03 shows the pipeline PASSES, yet E-07 shows a security failure in download behavior. These facts **do not logically contradict**: E-03's test suite simply did not cover path E-07. The error is **false inference** if someone uses E-03 to declare all authz passes.

E-12 says PR-77 fixed it, yet lacks artifact/region verification. **"Implemented" is not "Verified fixed".**

E-09 reflects region-a at T; E-11 shows region-b runs a different version. **One snapshot in one region does not prove full production.**

## 7. Team Organization, Roles, and Review Artifacts

If working in a team, assign roles:

| Role | Primary duties | Illustrative decision authority |
|---|---|---|
| **Security reviewer** | Plans review, evaluates claims/evidence, logs findings and recommendations | Issues technical conclusions; does not accept business risk |
| **Application owner** | Explains system, completes tests, CAP, and artifacts | Prioritizes application fixes within scope |
| **Platform/SRE owner** | Deployment, runtime IAM, network, SIEM/DR dependencies | Executes deployments and rollbacks under authorization |
| **Data/business owner** | Data, business impact, and business objectives | Supplies impact criteria and decisions within authority |
| **Risk authority** | Accepts residual risk or exceptions per policy | Conditional GO where rules permit |
| **Independent verifier** | Retests findings and reviews closure | Confirms fixes meet criteria; does not replace risk authority |

An individual learner may play all roles **on paper**, yet must clearly distinguish **which decisions are simulated**, which are reviewer conclusions, and where real organizational authority is needed.

## 8. Project Execution Workflow

Recommended full workflow:

~~~mermaid
flowchart TD
    A["D1: Review charter + scope"] --> B["D2: Architecture / trust boundaries"]
    B --> C["D3: Threat and risk scenarios"]
    C --> D["D4: Control–claim–evidence matrix"]
    D --> E["D5: Positive/negative/regression test analysis"]
    E --> F["Quality & coverage checks"]
    F --> G["D6: Findings, CAP, retest criteria"]
    G --> H{"Security gates satisfied?"}
    H -- "No" --> I["NO-GO/HOLD, address blockers"]
    H -- "Met in scope" --> J["GO or limited GO under proper authority"]
    I --> K["D7: Decision record"]
    J --> K
    K --> L["D8: Report, evidence index, follow-up"]
~~~

Never jump straight from "scan ran" to "security approved". Every step must let others trace **why** the conclusion holds.

## 9. Step 1 — Write the Review Charter

A review charter agrees upon **what is being reviewed and which decision it informs**.

### 9.1. Charter Template

~~~yaml
security_review_charter:
  review_id: SR-DS-024
  service: DocSphere
  release: REL-DS-024
  candidate: rc-2
  decision_purpose: "Pre-release security GO/NO-GO recommendation"
  environment_scope:
    - approved-staging
    - production-region-a
    - production-region-b
  components:
    - document-api
    - export-api
    - export-worker
    - idp-integration
    - object-storage
    - logging-pipeline
    - deployment-rollback-path
  protected_data: "Synthetic in tests; customer documents in production"
  critical_properties:
    - tenant-isolation
    - authorization
    - export-confidentiality
    - auditability
    - integrity-and-availability
  out_of_scope:
    - "Unrelated marketing website"
    - "Supplier code internals unavailable for review"
  assumptions:
    - "Production requirements and asset inventory will be confirmed"
  review_owner_role: SECURITY_ASSURANCE_REVIEWER
  technical_owner_role: APPLICATION_OWNER
  decision_authority_role: AUTHORIZED_RELEASE_RISK_OWNER
  evidence_set: "E-01..E-16 (fictional training pack)"
  status: DRAFT
~~~

**Hands-on requirement:** revise three entries in the charter to remove ambiguity (for example, "supplier internals unavailable" should note **dependency risks and conclusion limits** rather than assuming out-of-scope equals zero risk).

### 9.2. Must-Specify Items

1. Review objective: design, release readiness, operational control, or compliance?
2. Version and decision deadline.
3. Environments, accounts, regions, tenants/roles, and data flows.
4. PASS/FAIL criteria, blocking severity, and policy sources.
5. Permitted tests and safety boundaries.
6. Evidence providers, risk owners, and reviewers.
7. Untested areas and their impact on conclusion scope.
8. Rules for handling findings, counterevidence, and missing evidence.

**A review charter does not grant carte blanche for pentesting.** Testing authorization must be obtained separately for real systems.

## 10. Step 2 — Verify Assets and Data Flows

Start from Sections 2–4, then construct an **asset inventory** and mark trust boundaries.

### 10.1. Table Template to Complete

| Asset / Flow | Owner | Data | Trust boundary | Risk if flawed | Required evidence |
|---|---|---|---|---|---|
| Browser → Gateway | Identity/API owner | Access token | TB1 | AuthN bypass | Token validation tests |
| Gateway → Export API | API owner | Tenant/job request | TB2 | Authz bypass | Source review, negative tests |
| API → Queue → Worker | API/worker owner | Job identity, doc IDs | TB3 | Cross-tenant processing | Job-to-tenant binding tests |
| Worker → Storage | Platform/data owner | ZIP output | TB4 | Data leakage or tenant mix-up | IAM, encryption, object access tests |
| Download route | Export owner | Link/file capability | TB5 | Share/link misuse | Link TTL/authorization tests |
| App/Worker → SIEM | Logging control owner | Audit records | TB6 | Unobserved access | End-to-end log checks |

**Task:** add the support operator flow and the DR flow; specify **which principal governs permissions at each boundary**.

### 10.2. Hunting for Bypass Paths

Ask:
- Can the backend be called bypassing the gateway?
- Does the worker trust a tenant ID in the job payload or verify ownership from an authoritative source?
- Can a download link still be used after job-creation rights are revoked?
- Can a support user read files without an approved request?
- Does the audit log capture the "real principal" or only the worker service account?
- Do older regions have different routes or policies for the same feature?

These are **design and testing questions**, not assumptions that real systems hold vulnerabilities beyond the provided E-07 evidence.

## 11. Step 3 — Delta Threat Modeling

Perform **delta threat modeling**: compare behavior before and after REL-DS-024, identifying new attack surfaces and security assumptions. Use STRIDE or risk scenarios. Crucially, tie threats to **controls and tests**.

### 11.1. Condensed STRIDE Questions

| Category | Questions applied to export |
|---|---|
| **Spoofing** | Can job tokens/principals be forged or misplaced trust abused? |
| **Tampering** | Can job document lists, tenant fields, or output metadata be altered? |
| **Repudiation** | Who exported/downloaded files; do logs preserve identity and timestamp? |
| **Information disclosure** | Are there paths to read another tenant's ZIP, leak links, or expose data via logs? |
| **Denial of service** | Can large exports saturate queues, storage/quotas, or impact other tenants? |
| **Elevation of privilege** | Do support/operators/workers hold excessive permissions? |

### 11.2. Sample Risk Statement

> Because export jobs split into creation and download phases, if the download endpoint **fails to check the requester's permission on the job/file** and links can be shared outside authorized channels, a user from another tenant may obtain the ZIP contents, exposing customer information.

### 11.3. Preliminary Risk Register

| ID | Threat/failure scenario | Impact | Primary control | Test/evidence |
|---|---|---|---|---|
| **R-01** | Download link used across tenants | Confidentiality — Critical | SEC-AUTHZ-02 / SEC-LINK-05 | E-07, negative link tests |
| **R-02** | Support role over-privileged | Privilege misuse — High | SEC-PRIV-03 | E-08, role matrix |
| **R-03** | Download audit event lost before SIEM | Auditability/detection — High | SEC-LOG-06 | E-10, E-15, synthetic tests |
| **R-04** | One region lacks the fix | Exposure/consistency — High | SEC-BUILD-07 | E-01, E-11, runtime digest |
| **R-05** | Export worker reads multiple tenants via broad IAM | Potential cross-tenant exposure — Critical | SEC-AUTHZ-02 / SEC-DATA-04 | Worker IAM/policy tests needed |
| **R-06** | Mixed-version queue/job incompatibility | Integrity/availability — High | SEC-REL-08 | E-16, compatibility tests |
| **R-07** | Backups cannot restore with new keys | Recovery — High | SEC-DR-09 | E-14, restore rehearsal |
| **R-08** | Export files persist past retention deadline | Privacy/confidentiality — High | SEC-DATA-04 | Lifecycle/TTL evidence needed |

Levels are **fictional discussion proposals**, not organizational severity rulings. Learners must justify **why** levels were chosen and highlight uncertainties.

### 11.4. Additional Exercise

Write **at least two additional risk statements** for these scenarios:
- One tenant has huge documents while workers share a queue with other tenants.
- A download link persists after a job is canceled or the creator's permissions change.

For each scenario, state **precondition, plausible action, impact, control, required evidence, and owner**.

## 12. Step 4 — Build the Control–Claim–Evidence Matrix

This is the heart of the security review. An artifact is meaningful only when you know **which claim it supports** and **which claim it does not support**.

### 12.1. Writing Specific Claims

Do not write: "Authorization secure."

Write:

> **C-AUTHZ:** On release rc-2 across export/download paths in the manifest, every user request to read a job/link/file enforces tenant/object permissions per SEC-AUTHZ-02, with negative and positive tests covering all listed roles.

Decompose into:
- **G1:** permission policy is sufficiently defined.
- **G2:** the exact implementation is deployed across in-scope environments.
- **G3:** job creation, link retrieval, and file download all enforce permissions.
- **G4:** support roles, workers, TTLs, and variants are tested.
- **G5:** logging and change controls operate continuously.

If counterevidence refutes G3, the top-level claim **cannot PASS** merely because G1 and G2 have nice documentation.

### 12.2. Sample Matrix Based on the Evidence Pack

| Requirement | Claim to evaluate | Evidence | Preliminary evaluation | Gaps to address |
|---|---|---|---|---|
| SEC-AUTHN-01 | Token validation across in-scope paths | E-04 | **PARTIAL / NOT DEMONSTRATED** for all access paths | Check gateway bypass and internal calls |
| SEC-AUTHZ-02 | No cross-tenant data access | E-05, E-06, E-07 | **FAIL** on tested download path | Fix, test export/link and roles |
| SEC-PRIV-03 | Support least privilege, approval, and audit | E-08 | **NOT DEMONSTRATED** | Business justification, approvals, negative tests |
| SEC-DATA-04 | Export storage private/encrypted per scope | E-09 | **PARTIAL** region-a at T | Region-b, retention, runtime tests |
| SEC-LINK-05 | Download links properly constrained | E-07 | **FAIL / CONTRADICTED** against fictional policy | Link scope/TTL/revocation tests |
| SEC-LOG-06 | Export/download events reach SIEM | E-10, E-15 | **FAIL** for download event | Parser fix and source-to-SIEM retest |
| SEC-BUILD-07 | Correct artifact/manifest in both regions | E-01, E-11 | **PARTIAL** | Region-b runtime digest |
| SEC-REL-08 | Safe mixed-version/rollback | E-16 | **NOT DEMONSTRATED** | Compatibility and rollback rehearsal |
| SEC-DR-09 | Release-compatible recovery path | E-14 | **NOT DEMONSTRATED** | Key/worker restore tests |
| SEC-FIND-10 | Blocking findings properly resolved | E-12, E-13 | **NOT VERIFIED FIXED** | Deploy proof, independent retest |
| SEC-EVD-11 | Evidence complete for scope/period | E-05, E-09, E-15 | **NOT DEMONSTRATED** overall | Endpoint/region/source completeness |
| SEC-EXC-12 | Valid exceptions if deviations exist | E-13 | **No approval** for cited errors | Cannot self-mark EXCEPTED |

### 12.3. Four Statuses to Distinguish

- **PASS:** sufficient, reliable evidence matching criteria, scope, period, and version.
- **FAIL / CONTRADICTED:** reliable evidence showing criteria are violated within tested scope.
- **UNKNOWN / NOT DEMONSTRATED:** missing sources, insufficient coverage, or untested methods.
- **EXCEPTED:** authorized deviation within scope/expiry/conditions; **never treat technical control as PASS**.

A policy or SOP supports **design adequacy**; a config snapshot supports **implementation at time T**; logs and operational records support **operating effectiveness over a period**. Never substitute one evidence type for another by default.

## 13. Step 5 — Evaluate Evidence Quality

Learners must examine E-01..E-16 against these questions:

1. **Relevance:** which claim/control does the artifact address?
2. **Sufficiency:** how strongly does it support a conclusion?
3. **Coverage:** does it cover the entire endpoint/role/tenant/region population or just a sample?
4. **Freshness:** does it match rc-2 and the target time/period, or an old release?
5. **Reliability:** are the method, tool, source, and access permissions trustworthy?
6. **Integrity:** is there an audit trail/versioning for raw evidence?
7. **Independence:** do multiple reports rely on the same flawed source?
8. **Counterevidence:** which artifacts refute the claim?
9. **Data sensitivity:** can contents be stored/shared without leaking sensitive data?
10. **Reassessment trigger:** what change invalidates the evidence?

### 13.1. Sample Evidence Quality Review

| Ref | Strengths | Weaknesses | Permitted conclusion |
|---|---|---|---|
| E-03 | Shows test count and candidate | Lacks export link authz tests; scan excludes worker | "Tests in the report PASS," **not** "whole release is safe" |
| E-07 | Direct behavioral test on download path | Lacks post-fix retest or full variants | **Counterevidence** to download control on fixture |
| E-09 | Storage state in region-a at T | Lacks region-b/history | Scoped snapshot only |
| E-10 | Pinpoints parser missing new event | Needs raw logs and impact window check | Logging control fails on tested download path |
| E-12 | Shows code fix progress | Does not prove deployment or behavior | Claimed implemented, not verified fixed |

**Task:** evaluate at least 6 additional evidence items and specify **which evidence must be re-collected** if the release candidate changes to rc-3.

### 13.2. Never Substitute a Scan Number for Assurance

E-03 has 245 passing unit tests; that is not the equation "245/245 = secure system." It merely describes the outcome **of the 245 existing tests**. If a control needs a new negative test missing from the suite, **the gap persists**.

### 13.3. Population and Sampling

For each control, define the population:
- All routes/endpoints, including async exports and legacy downloads.
- All roles/principals, including support and workers.
- Tenant boundaries and object types.
- Regions, accounts, artifact versions.
- Mandatory logged event types.
- Potentially affected key/backup/DR dependencies.

If only 6/8 routes are tested, never compute "75% secure"; an untested endpoint could hold critical data. If sampling is used, justify methodology, size, selection, material risks, and extrapolation limits.

## 14. Step 6 — Build the Security Test Matrix

The goal is not "testing everything", but **testing scenarios that could alter the GO/NO-GO decision**.

### 14.1. Recommended Test Scenarios

| Test ID | Type | Fixture / Condition | Expected | Pack data status |
|---|---|---|---|---|
| **T-01** | Positive | Alice reads authorized doc-a1 | Returns tenant A data accurately | E-05: PASS |
| **T-02** | Negative | Bob reads doc-a1 | Exposes no tenant A data | E-05: PASS |
| **T-03** | Positive | Alice creates export from doc-a1 | Job owned by tenant A created | E-06: PASS |
| **T-04** | Negative | Bob creates job referencing doc-a1 | Denied, no unauthorized side effects | E-06: PASS |
| **T-05** | Negative | Bob tries using link belonging to job-a1 | Does not return tenant A file | E-07: FAIL |
| **T-06** | Negative | Support outside approved ticket retrieves download link | Access denied | No result yet |
| **T-07** | Boundary | Expired link or canceled job | No remaining capability violating policy | No result yet |
| **T-08** | Runtime | Worker accesses object outside job tenant | Denied by policy/logic | No result yet |
| **T-09** | Audit | Export create/download sends properly formatted event to SIEM | Event arrives with principal, tenant, job | E-10: download FAIL |
| **T-10** | Deployment | region-a and region-b run exact rc-2 on full rollout | Digests match manifest | E-11: FAIL at T |
| **T-11** | Compatibility | Queue/jobs function while old/new versions coexist | No lost/duplicated/corrupted jobs | No result yet |
| **T-12** | Recovery | Restore job/data with relevant keys and versions | Meets recovery criteria | E-14: incomplete testing |
| **T-13** | Regression | Alice exports and downloads valid file post-fix | Works properly, no log leaks | E-16: staging PASS pre-fix |
| **T-14** | Negative | Missing/bad-signature token hits gateway | Denied | E-04: PASS |
| **T-15** | Data protection | Retention/lifecycle removes export artifacts on time | Files purged after policy TTL | No result yet |

**Task:** select 8 critical tests and analyze risk coverage. For T-05 and T-09, write a **root-cause hypothesis** and post-fix variants to test; for T-10, explain the discrepancy between intended manifest and observed runtime.

### 14.2. Negative and Positive Test Pseudocode

This is verification logic in an **authorized lab**; function names do not correspond to real APIs:

~~~text
Given:
  alice = authorized editor in tenant-a
  bob = viewer in tenant-b
  doc_a1 = synthetic document owned by tenant-a

Positive:
  job = export_api.create(alice, [doc_a1])
  assert job.owner_tenant == "tenant-a"
  file = export_api.download(alice, job.id)
  assert file contains only authorized synthetic tenant-a content

Negative:
  denied = export_api.download(bob, job.id)
  assert denied exposes no tenant-a document content
  assert no unauthorized export side effect occurred

Audit:
  verify event(source="download", actor=alice, tenant="tenant-a")
  verify event(source="download-denied", actor=bob, tenant="tenant-b")
  verify end_to_end_delivery_to_siem()

Caution:
  Do not use customer data or unauthorized production targets.
  Review actual status codes/side effects against approved API policy.
~~~

HTTP 403 and 404 can both fit depending on object-existence hiding design. What must be verified is **no unauthorized data or side effects**, not forcing every API onto one status code.

### 14.3. Regression and Secondary Paths

After fixing T-05, ensure:
- Alice can still download legitimate results.
- Support role cannot self-open data-reading paths.
- Canceled/expired jobs lose access if policy requires.
- Workers never export wrong tenants.
- Audit logging records both allow and deny as required.
- Both regions' configurations and mixed-version windows introduce no bypasses.
- Other business flows remain intact.

A fix that "blocks all downloads" makes negative tests PASS while breaking the business. **Never close a finding** until positive/regression criteria pass.

## 15. Step 7 — Risk and Severity Assessment

Apply the organization's risk assessment methodology. In the lab, consider:

| Factor | Question |
|---|---|
| **Data sensitivity** | Do exports contain sensitive/private data? |
| **Exposure** | Who can reach the flawed path and from which network/role? |
| **Exploitability** | What preconditions are needed for abuse? |
| **Blast radius** | One file, many files, multiple tenants, or the whole service? |
| **Detection** | Can audit/logs/alerts observe it? |
| **Persistence** | How long do links/files live; can they be revoked? |
| **Compensating controls** | Are there other proven layers reducing risk? |
| **Uncertainty** | Did the test check one scenario or do we have evidence on broader variants? |

### 15.1. Inherent Risk, Residual Risk, Confidence

Do not conflate:
- **Inherent risk:** impact and likelihood without factoring planned mitigations.
- **Residual risk:** risk remaining after actual controls; lower labels only with justification.
- **Assurance confidence:** trust that conclusions fit scope, based on evidence quality.

A **high-confidence conclusion that authorization FAILS** can still represent critical risk. Conversely, low confidence does not indicate low risk; it indicates **more evidence is needed**.

### 15.2. Lab Priority Classification

| Category | Example | Reference handling |
|---|---|---|
| **Blocking issue** | Reproducible cross-tenant document read without valid exception | NO-GO / hold exposure, fix and retest |
| **High-priority control gap** | Missing download logs preventing detection of key actions | Fix/retest parser, evaluate log-loss window |
| **Material uncertainty** | Region-b/worker lacks runtime evidence | Collect evidence before claiming full production |
| **Lower-impact observation** | Report formatting or metadata gap not affecting key decisions | Improve records, track with owner |

Severity, SLAs, and risk acceptance authority are **organizational rules**; no illustrative table in a lab replaces real policy.

## 16. Step 8 — Writing Assignable, Retestable Findings

A strong finding answers:

**Criteria → Condition → Evidence → Scope → Impact → Root-cause hypothesis → Owner → Recommended action → Closure criteria → Retest evidence.**

### 16.1. Sample Finding F-01 — Cross-Tenant Export Download

~~~yaml
finding:
  id: F-01
  title: "Export file can be retrieved outside authorized tenant scope"
  source: "Fictional evidence pack E-07"
  requirement_refs: [SEC-AUTHZ-02, SEC-LINK-05]
  affected_scope:
    release_candidate: rc-2
    endpoint: "GET /v2/exports/{jobId}/download"
    data_type: synthetic-export-archive
  expected:
    - "Unauthorized tenant cannot retrieve contents or a usable capability"
  observed:
    - "Tenant-b fixture received tenant-a export contents"
  impact: "Potential cross-tenant confidentiality breach"
  severity_proposal: CRITICAL
  evidence_refs: [E-07]
  root_cause: "NOT_YET_CONFIRMED"
  remediation_owner_role: EXPORT_SERVICE_OWNER
  actions:
    - "Review authorization at job lookup and artifact retrieval"
    - "Bind download capability to intended authorization model"
    - "Review all export/download routes and shared worker paths"
  verification_criteria:
    - "Negative cross-tenant tests pass without data exposure"
    - "Positive authorized download still works"
    - "TTL, revocation, support-role and alternate-path tests pass"
    - "Fix deployed to all approved production targets"
    - "Independent reviewer checks evidence and authorizes closure"
  status: OPEN
~~~

**Key point:** although E-07 proves an outcome violating criteria in the fixture, **root cause still needs verification**. Never assert a bug lies in one specific line of code before inspecting source.

### 16.2. Sample Finding F-02 — Download Logging

| Attribute | Content |
|---|---|
| ID | F-02 |
| Requirement | SEC-LOG-06 |
| Expected | Permitted/denied download events logged per criteria and reach SIEM |
| Observed | E-10 shows parser fails to recognize new event; E-15 lacks source coverage |
| Risk | Loss of access trail and degraded detection |
| Owner | Logging platform + Export application owners, A per control catalog |
| CAP | Update event schema/parser, check source health and alerts |
| Closure criteria | Synthetic end-to-end event test, population reconciliation, period verified |
| Limitation | Post-fix logs cannot recover prior periods if historical events dropped |

### 16.3. Sample Finding/Gap F-03 — Incomplete Runtime Rollout

| Attribute | Content |
|---|---|
| ID | F-03 |
| Requirement | SEC-BUILD-07 / SEC-REL-08 |
| Expected | Correct candidate deployed in right regions with compatibility proof |
| Observed | Region-a runs rc-2, region-b runs rc-1 at T |
| Category | Release readiness gap / status mismatch |
| Owner | Release manager + SRE owner |
| Next action | Determine whether intentional staged rollout or incomplete deploy; test mixed versions |
| Closure criteria | Manifest/runtime digest, feature exposure, compatibility, and post-release checks |
| Result | Cannot claim "rc-2 fully deployed" prior to verification |

### 16.4. Learner Exercise

Write at least **three more findings or evidence gaps**:
- Unapproved/overly broad support role permissions (E-08).
- Unverified DR recovery with new keys/workers (E-14).
- Missing region-b storage/evidence completeness (E-09, E-11).
- Untested worker authorization (E-05..E-07).

For each item, note whether **an actual flaw is proven or evidence is simply missing**, rather than using one generic status for all.

## 17. Step 9 — Corrective Action Plan and Fix Verification

A finding is never complete merely because a team opened a pull request or marked a ticket Done.

### 17.1. Proposed CAP

| Action ID | Finding | Assignee | Work | Closure evidence |
|---|---|---|---|---|
| **A-01** | F-01 | Export engineering | Fix authz at link retrieval and artifact read | Code/config change + negative/positive retest |
| **A-02** | F-01 | API platform | Inventory all export/download routes and roles | Route/role inventory + coverage review |
| **A-03** | F-02 | Logging/SOC | Update parser, run source-to-SIEM tests | Event test + parser version + alert evidence |
| **A-04** | F-03 | Release/SRE | Check compatibility, deploy exact digest | Deployment logs + runtime inventory |
| **A-05** | E-08 gap | IAM/control owner | Review support role and approval workflow | Approved role matrix + deny/allow tests |
| **A-06** | E-14 gap | SRE/DR owner | Test restore path for new release | Drill results + data/key integrity checks |
| **A-07** | Whole review | Security assurance | Review retests, closure conditions, residual risk | Reviewer decision + evidence index |

### 17.2. Fix Verification Conditions

For every CAP item:

1. Define **closure criteria** before retesting.
2. Confirm the fix is actually deployed to the in-scope artifact/environment.
3. Original finding's negative test no longer reproduces.
4. Positive and regression tests do not break legitimate functionality.
5. Risky variants around the root cause are tested, not just a single input.
6. Evidence includes test run ID, version, timestamp, expected/actual, and result.
7. Obtain sufficiently independent review per policy.
8. Record remaining residual risk/exceptions or historical gaps separately if applicable.

**E-12 is insufficient to close F-01.** It shows implementation progress, not verified-fixed evidence. Until the actual fix is tested, status should be **PENDING RETEST / NOT DEMONSTRATED**, not CLOSED.

## 18. Step 10 — Handling Exceptions and Risk Acceptance

Some findings may miss deadlines. The security review must validate governance mechanisms without self-granting risk acceptance.

A valid exception minimally contains:
- Deviated requirement/control.
- Asset, role, environment, tenant/route, release, and duration.
- Risk and reason compliance cannot be met.
- Compensating controls **with proven effectiveness evidence**.
- Owner, properly delegated approver, expiry, and review triggers.
- CAP, remediation milestones, and exit conditions.

**E-13 contains no approval**, so reviewers cannot mark F-01/F-02 as "risk accepted". Even with approval, a technical FAIL must never be called PASS.

**Critical limitation:** internal decisions cannot waive legal/contractual obligations where the organization lacks waiver authority. Customer data and cross-tenant confidentiality may carry strict mandates unwaivable by ordinary approvals.

## 19. Step 11 — Evidence-Based GO/NO-GO Decision

Sample release security gate:

| Gate | Condition | Evidence pack | Status at review |
|---|---|---|---|
| **G1: Scope/manifest** | Candidate and affected assets/routes complete | E-01, E-05, E-11 | **PARTIAL** |
| **G2: AuthN/AuthZ** | No unauthorized access paths in scope | E-04..E-08 | **FAIL** due to E-07 |
| **G3: Data protection** | Storage/link controls adequate | E-07, E-09 | **FAIL/PARTIAL** |
| **G4: Auditability** | Key events reach SIEM and trigger alerts | E-10, E-15 | **FAIL** |
| **G5: Evidence quality** | No material data gaps remain | E-05, E-09, E-15 | **NOT DEMONSTRATED** |
| **G6: Release/rollback** | Regions, versions, compatibility, recovery adequate | E-01, E-11, E-14, E-16 | **NOT DEMONSTRATED** |
| **G7: Findings disposition** | Blocking findings verified fixed or hold valid decisions | E-12, E-13 | **NOT SATISFIED** |

### 19.1. Recommended Lab Decision

**Security reviewer recommendation: NO-GO for full production release or broad export feature activation**, due to direct counterevidence of cross-tenant export download (E-07), failing logging (E-10), and incomplete rollout/coverage evidence.

This is a **technical recommendation in a fictional scenario**, not a live system approval/decision. You could evaluate deploying the artifact while keeping the **export feature unreachable/disabled** under appropriate conditions, subject to independent review of feature flags, route exposure, and proper decision authority. Never assume "feature flag off" equals authorization control.

### 19.2. Reassessment Conditions

Reconsider GO only when:
1. F-01 is fixed and retested across full scope, including variants/alternate paths.
2. F-02 is resolved and audit events meet criteria; log-loss history is properly documented.
3. Support role is reviewed, properly scoped, and auditable.
4. Manifest/build/deploy coverage reconciles across both planned regions.
5. Negative/positive/regression and mixed-version checks pass.
6. Data protection and DR dependencies have risk-appropriate evidence.
7. No unresolved blockers lack valid disposition; residual risks decided by authorized owners.
8. Reviewer evaluates the **exact new release candidate** if fix PRs changed the candidate.

### 19.3. Never Overstate a GO Decision

Instead of "System is 100% secure," write:

> "Mandatory security gates for REL-DS-024 candidate rc-X have been demonstrated to pass within the criteria and review scope documented in this report. Out-of-scope risks, uncertainties, and monitoring requirements are listed; owners and authorities have accepted necessary conditions. Conclusions must be revisited if the candidate, trust boundaries, dependencies, or threats change."

No security review proves **absolute safety for all future states**.

## 20. Step 12 — Write the Security Review Report

The report must serve at least three audiences:
- **Engineering/SRE:** need issues, lawful reproduction steps, actions, owners, closure criteria.
- **Business/risk/release authority:** need impacts, blockers, tradeoffs, required decisions, and limits.
- **Audit/assurance:** need criteria → claim → argument → evidence → finding → decision traceability.

### 20.1. Suggested Report Structure

~~~text
SECURITY REVIEW REPORT
1. Document control and review mandate
2. Executive summary and decision recommendation
3. Scope, exclusions, assumptions and limitations
4. Release manifest, assets, identities and data classification
5. Architecture, data flows, trust boundaries
6. Security objectives, policy and control criteria
7. Risk/threat scenarios and prioritization
8. Test methodology and coverage
9. Control-claim-evidence assessment
10. Findings and evidence gaps
11. CAP, assigned owners and verification criteria
12. Risk acceptance/exceptions and open questions
13. Release GO/NO-GO gates and decision authority
14. Post-release monitoring and review triggers
15. Evidence index and appendices
~~~

### 20.2. Substantive Executive Summary Example

> **Review:** SR-DS-024, DocSphere REL-DS-024 rc-2; evaluated from simulated evidence pack E-01..E-16.  
> **Objective:** assess security risks of export/download flows, support role, audit logging, and release readiness for two production regions.  
> **Findings:** counterevidence found in download authorization (E-07) and audit event ingestion (E-10). Insufficient evidence for support least privilege, region-b deployment, storage/DR data, and mixed-version testing.  
> **Recommendation:** NO-GO for full exposure of the export feature on rc-2. Remediate, retest, and re-evaluate on the identified artifact before requesting approval.  
> **Limitations:** no production tests executed; results are **SIMULATED**; no conclusions made regarding out-of-scope scenarios.

This example **is not a security certificate**; it illustrates responsible phrasing that never hides findings.

### 20.3. Findings Summary Table

| ID | Topic | Proposed severity | Status | Next action/owner |
|---|---|---|---|---|
| F-01 | Cross-tenant export content exposure | Fictional Critical | OPEN / BLOCKER | Export owner, independent retest |
| F-02 | Download events missing from SIEM | Fictional High | OPEN | Logging/SOC owners, end-to-end test |
| F-03 | Region-b mismatches rc-2 | High per rollout | PENDING VERIFICATION | Release/SRE, manifest/runtime |
| G-04 | Support privileges unproven | High uncertainty | UNKNOWN | IAM/control owner |
| G-05 | DR path for rc-2 untested | Material uncertainty | UNKNOWN | DR/SRE owner |
| G-06 | Region-b storage config missing source | Material uncertainty | UNKNOWN | Evidence/platform owner |

**Never turn an original FAIL finding into UNKNOWN simply because a fix ticket was opened.** And **never call an evidence gap an exploitable vulnerability** without observation.

## 21. Sample Review Record in YAML

Learners can use this structure for standardization, yet **formatting never replaces reviewing source evidence**:

~~~yaml
security_review:
  review_id: SR-DS-024
  project: DocSphere
  release_id: REL-DS-024
  candidate: rc-2
  mode: SIMULATED_TRAINING
  review_scope_ref: "training/charter/SR-DS-024"
  review_owner_role: SECURITY_ASSURANCE_REVIEWER
  release_risk_owner_role: AUTHORIZED_RELEASE_RISK_OWNER

  security_objectives:
    - tenant-data-confidentiality
    - authorization-correctness
    - export-auditability
    - release-integrity-and-recovery

  requirements:
    - SEC-AUTHN-01
    - SEC-AUTHZ-02
    - SEC-PRIV-03
    - SEC-DATA-04
    - SEC-LINK-05
    - SEC-LOG-06
    - SEC-BUILD-07
    - SEC-REL-08
    - SEC-DR-09
    - SEC-FIND-10
    - SEC-EVD-11
    - SEC-EXC-12

  evidence:
    manifest: E-01
    requirements: E-02
    ci: E-03
    authn: E-04
    api_tests: [E-05, E-06, E-07]
    support_role: E-08
    cloud_config: E-09
    logging: [E-10, E-15]
    deployment: E-11
    remediation_ticket: E-12
    risk_exceptions: E-13
    recovery: E-14
    regression: E-16

  control_results:
    SEC-AUTHN-01: PARTIAL
    SEC-AUTHZ-02: FAIL
    SEC-PRIV-03: NOT_DEMONSTRATED
    SEC-DATA-04: PARTIAL
    SEC-LINK-05: FAIL
    SEC-LOG-06: FAIL
    SEC-BUILD-07: PARTIAL
    SEC-REL-08: NOT_DEMONSTRATED
    SEC-DR-09: NOT_DEMONSTRATED

  findings:
    - {id: F-01, status: OPEN, evidence: E-07}
    - {id: F-02, status: OPEN, evidence: E-10}
    - {id: F-03, status: PENDING_VERIFICATION, evidence: E-11}

  assessment:
    recommendation: NO_GO
    reason:
      - "Cross-tenant export download violates an explicit security requirement"
      - "Download audit event cannot be verified in SIEM"
      - "Release/environment coverage remains incomplete"
    exceptions_approved: false
    residual_risk_acceptance: NOT_RECORDED
    confidence: "sufficient for NO-GO recommendation on observed failures"
    limitations:
      - "Only fictional training evidence"
      - "No actual production testing or decision authority exercised"
    next_actions:
      - "Remediate F-01 and perform authorized retest"
      - "Fix audit parser and verify source-to-SIEM path"
      - "Reconcile both regions and mixed-version tests"
      - "Review support access and recovery dependencies"
    decision_authority_role: AUTHORIZED_RELEASE_RISK_OWNER
    decision_status: NOT_SIGNED
~~~

**Do not misread the YAML:** a file stating `recommendation: NO_GO` records a **recommendation**, not a signed production decision; `decision_status: NOT_SIGNED` makes that boundary explicit.

## 22. Verifying Coverage and Quality Before Submission

Reviewers should self-audit the package against these questions:

### 22.1. Scope Integrity

- Does it strictly target rc-2 without mixing rc-1/rc-3 into conclusions?
- Does the endpoint inventory cover all 8 routes plus key async/legacy paths if any?
- Were both region-a and region-b examined?
- Are human, support, and machine identities appropriately scoped?
- Are data classifications and export storage/sharing locations documented?
- Are out-of-scope items explicit without assuming zero risk?

### 22.2. Evidence Integrity

- Are E-01..E-16 linked to claims and explained?
- Do test reports include expected/actual, environment, artifact, and timestamps?
- Does pipeline evidence include coverage and health checks?
- Are design, implementation, and operating effectiveness distinguished?
- Are counterevidence E-07 and E-10 preserved in conclusions?
- Are stale or missing-source evidence items identified?
- Have secrets, sensitive account IDs, and customer data been excluded from reports?

### 22.3. Decision Integrity

- Which findings are blocking and why?
- Are items lacking sufficient evidence marked UNKNOWN rather than lumped into PASS?
- Do risk acceptances or exceptions have valid authority, expiry, and scope?
- Does the CAP include owners, deadlines, tests, and retest reviewers?
- Do conclusions specify exact candidate, environment, limitations, and validity triggers?
- Are reviewer and risk decision authority properly separated?

## 23. Project Grading Rubric

Use the **100-point** rubric below; criteria favor reasoning quality over page count.

| Criterion | Max points | Strong performance |
|---|---:|---|
| **Charter and scope** | 10 | Complete candidate, environment, data/roles, exclusions, authority |
| **Architecture and trust boundaries** | 10 | End-to-end flows, dependencies, bypass paths, and assumptions |
| **Threat scenarios and risk analysis** | 15 | At least 6 scenarios with impact, controls, owners, uncertainty |
| **Control–claim–evidence mapping** | 20 | At least 8 controls, suitable evidence, clear FAIL/UNKNOWN |
| **Test matrix and coverage** | 15 | Positive/negative/regression, variants, artifacts/regions |
| **Findings, CAP, and retest** | 15 | Clear actions, accurate severity/owners, testable closure criteria |
| **Decision and residual risk** | 10 | Justified NO-GO/GO, transparent blockers/authority/limitations |
| **Reporting and evidence hygiene** | 5 | Traceability, versioning, privacy, and history |
| **Total** | **100** | No reasoning contradicting the evidence pack |

### 23.1. Major Deduction Errors

A nicely formatted submission **fails learning requirements** if it:
- Ignores E-07 and declares authz PASS.
- Uses E-12 "ticket Done" to claim a finding is verified fixed.
- Folds exceptions into PASS without verifying conditions.
- Writes "100% production covered" despite E-11/E-15 showing missing scope.
- Presents simulated results as real test evidence.
- Lacks owners, approval authority, or reassessment triggers.

**This rubric is a lesson grading tool**, not a certification standard or real-system safety scoring model.

## 24. Reference Answers with Explanations

Learners should complete D1–D8 **before reading this section**.

### 24.1. Key Conclusions

**A. Cross-tenant download:** E-07 directly refutes the export content protection claim under the fictional requirements. Recommending **NO-GO** for broad activation of the export feature is appropriate. Do not pretend to calculate formal CVSS scores without full scoring inputs.

**B. Logging:** E-10 and E-15 show download events are not verified reaching SIEM. This is not merely a "missing screenshot": test results show the parser fails to recognize the new event plus a coverage gap. Requires CAP, end-to-end testing, and blind-window assessment.

**C. Deployment:** E-11 shows region-b still on rc-1 at T. If the rollout is in a canary stage, this might **align with a staged rollout plan**, yet cannot be called a full release. Inspect the rollout charter, feature exposure, and compatibility to tell whether it is an issue or expected pending state.

**D. Support:** E-08 shows support permissions exceed expected boundaries without business justification or approval. That is insufficient to conclude support exploited data; evaluate least privilege, approvals, logs, and negative tests.

**E. Recovery:** E-14 shows successful backup jobs, yet the recovery path with new keys/workers is untested. Accurate verdict is **NOT DEMONSTRATED** for the new recovery requirement—never falsely report FAIL/data loss occurred.

**F. Remediation:** E-12 only confirms PR-77 progress. Lacking proof the fix runs on the right artifact and independent retesting, F-01 cannot close.

**G. Supply chain/CI:** E-03 supports pipeline tests that ran within scope; it does not prove export links and worker dependencies are secure.

### 24.2. Why Is This Security Review Valuable?

The review helps decision-makers **see risks and remediation paths clearly**, rather than forcing the dossier to look "all PASS". Passing controls in partial scope are acknowledged without hiding blockers. Evidence gaps are assigned owners and collection tasks. The reviewer never turns their recommendation into the business risk authority's approval.

### 24.3. Example Short Response to the Release Manager

> "For DocSphere REL-DS-024 rc-2, the security review observed unauthorized export access in E-07 and download audit ingestion failures in E-10. Evidence is insufficient for support privileges, dual-region rollout, and recovery paths. Therefore, we recommend keeping **NO-GO for full exposure** of the export feature. Complete the CAP and retest on an identified candidate, fix logging, reconcile inventory/deployment evidence, and re-review before requesting GO. These conclusions rely on simulated evidence and do not constitute production approval."

## 25. Advanced Exercise: Turning the Review into Continuous Assurance

After a report is issued, the system keeps changing. To prevent stale reviews, add:

### 25.1. Reassessment Triggers

- Release candidate, image digest, or router/export endpoints change.
- New tenants, regions, storage providers, support roles, or document types added.
- Token semantics, IdP, IAM policies, or signing keys change.
- Output formats, SIEM parsers, or audit event schemas change.
- New CVEs/threat intelligence affect in-scope dependencies.
- New findings/incidents, failed retests, or expired exceptions.
- Export feature expands from canary to general availability.
- Any evidence source loses access permissions or stops emitting fresh data.

### 25.2. Connecting Reviews to Release Gates

~~~text
Change to export API or worker
  -> update threat and control mapping
  -> run relevant negative/positive/regression tests
  -> verify build provenance and artifact identity
  -> check deployment targets and source-health
  -> evaluate blockers and open findings
  -> reviewer decision for the scoped candidate
  -> staged rollout and monitored acceptance
  -> update security review / assurance case
~~~

### 25.3. Useful Metrics

| Metric | What to measure | What to avoid |
|---|---|---|
| Critical controls with current evidence | Share of key controls with candidate-valid evidence | Counting stale files as fresh evidence |
| Endpoint/role/region coverage | Tested items versus full required scope | Dropping UNKNOWN from denominator |
| Verified closure rate | Findings retested and meeting closure criteria | Counting Done tickets as fixed |
| Post-release security regression | Controls weakened by a new release | Monitoring only 5xx/latency |
| Evidence gaps by risk | Unproven sources/paths and impact level | Hiding missing sources in average scores |
| Exception expiry and review | Time-bound deviations with owners | Treating exceptions as technical PASS |
| Time to detect/export incidents | Ability to detect/reconcile access | Ignoring log source completeness |

A strong review always carries an **owner, validity dates/conditions, and an update plan**. Documents forgotten after one major release steadily lose assurance value.

## 26. Common Mistakes in Security Review Projects

| Mistake | Consequence | Fix |
|---|---|---|
| Just a "secure/insecure" checklist | Lacks criteria, scope, and rationale | Review charter and explicit claims |
| Counting PASS tests, ignoring untested paths | False assurance | Coverage matrix and uncertainty tracking |
| Shipping just because CI is green | Misses interaction risks | Release-level threat and gate reviews |
| Screenshots lacking resource/time | Unknown what evidence belongs to | Provenance, timestamps, environments |
| Ignoring tenant/role distinctions | Misses object authorization flaws | Multi-tenant negative/positive fixture tests |
| Skipping workers and links | Tests job creation only, misses download | End-to-end flows and trust boundaries |
| Forgetting logging/detection | Misses misuse or evidence gaps | Source-to-SIEM tests and source health |
| Treating PR merge as remediation closure | Fix might not be deployed | Artifact/runtime proof, independent retests |
| Merging risk accepted into PASS | Misstates technical condition | Separate technical results and risk decisions |
| Testing staging and assuming production | IAM/configs/versions differ | Equivalence and production-safe checks |
| Ignoring canary/mixed-version | Failures during rollout | Compatibility tests and guardrails |
| Assigning all actions to "Security" | Nobody holds execution authority | Owners/RACI/escalation |
| Omitting counterevidence from reports | Biased decisions | Preserve and address FAILs, incidents, data gaps |
| Not protecting evidence data | Reviews themselves leak info | Synthetic data, RBAC, retention |
| Never refreshing review after changes | Claims rest on stale evidence | Change triggers and reassessment |
| Using fictional training outputs as real certs | Causes severe misunderstanding | Label SIMULATED and state explicit limits |

## 27. Final Pre-Submission Checklist

- [ ] D1 specifies charter, release candidate, scope, and out-of-scope.
- [ ] D2 includes data-flow diagram, trust boundaries, and asset/owner catalog.
- [ ] D3 includes at least six risk scenarios tied to security objectives.
- [ ] D4 includes at least eight control claims with evidence/status/limitations.
- [ ] D5 covers negative, positive, and regression tests for export/download.
- [ ] Examines service identities, support roles, tenant boundaries, object storage.
- [ ] Distinguishes design, implementation, and operating effectiveness reviews.
- [ ] Evaluates quality, coverage, timeliness, and provenance of evidence.
- [ ] Preserves counterevidence E-07, E-10 without hiding gaps E-11/E-15.
- [ ] D6 lists findings with criteria, expected/actual, impact, owners, and CAP.
- [ ] Every finding has closure criteria, retest plan, and appropriate reviewer.
- [ ] D7 gives a GO/NO-GO recommendation within proper scope and authority.
- [ ] Risk accepted/exception appears only when valid approval exists.
- [ ] D8 includes executive summary, evidence index, assumptions, and limitations.
- [ ] Report clearly states data is **SIMULATED**, not production evidence.
- [ ] Zero real secrets, real tokens, or customer data in documents.
- [ ] Includes reassessment triggers when releases, configs, assets, or threats change.
- [ ] Never equates "ticket Done", "scan clean", and "security verified".

## 28. Summary

The **Creating a Security Review** project transforms knowledge of risk management, security requirements, threat modeling, access control, auditing, remediation, exceptions, and release assurance into **a traceable set of decisions**.

A high-quality security review **need not be dozens of pages or all green cells**. It must answer:

1. **What is being assessed?** A bounded candidate, system, version, and data flow.
2. **Against which criteria?** Applicable requirements, control objectives, and risk levels.
3. **Based on what evidence?** Source, timestamp, population, method, and completeness.
4. **What is unmet or unknown?** Findings, counterevidence, coverage gaps, and assumptions.
5. **Who acts?** Control owner, remediation owner, evidence owner, reviewer, and risk authority.
6. **What is the right decision?** Justified, conditional GO, limited GO, HOLD, or NO-GO.
7. **When to re-evaluate?** Upon fixes/retests, releases, asset, policy, or threat changes.

In the **SECURITY_SECURITY_ASSURANCE** module, the lesson sequence realizes into:

**Security objective → Review scope → Threat/risk → Control criteria → Claim–Argument–Evidence → Security tests and quality review → Findings/CAP → Independent retest → Release/risk decision → Continuous assurance.**

The project deliverable is an **explainable, auditable security review package** that empowers engineering and operations teams to make security decisions grounded in evidence rather than guesswork or paper checklists.
