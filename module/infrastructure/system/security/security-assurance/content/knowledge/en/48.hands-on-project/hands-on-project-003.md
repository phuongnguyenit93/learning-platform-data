# Hands-on Project: Writing a Verifiable Security Baseline for an Online Learning Platform

## 1. Project Objective

An engineering team has just finished building the infrastructure for an online learning platform. Operations states that TLS is enabled, the database is encrypted, CI/CD runs security scans, and backups run daily. However, when security assurance asks, "**what security level is met, to which assets does it apply, how is it tested, who is accountable, and where is the evidence?**", each team gives a different answer.

This project requires you to **write a versioned, scoped security baseline with verifiable conditions and deviation governance**. This is not an exercise in listing security tips. The output must help engineers configure systems, testers measure outcomes, auditors trace evidence, and authorized authorities decide on risk acceptance.

Within the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal aligns directly with the module's mission: **building an evidence-based way to assess whether a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation; and maintaining continuous assurance in development and operations**.

**Destination:** a baseline clear enough to answer three questions:

1. **Expected state:** what secure condition is required, and for which exact subjects?
2. **Measured state:** does current evidence show that condition is PASS, FAIL, INCONCLUSIVE, or not applicable?
3. **Decision and action:** if unmet, who is accountable, what must be fixed, when will it be re-verified, and who is authorized to approve an exception?

### Learning Outcomes

Upon completion, learners can:

- Distinguish **security policy, security standard, security baseline, implementation guidance, test procedure, evidence, and exception**.
- Examine a fictional system to establish **asset inventory, data flows, trust boundaries, and threat/risk context** before selecting controls.
- Write a security baseline specifying **control ID, applicability, expected state, measurement method, acceptance criteria, frequency, owner, and evidence**.
- Design checks capable of refuting a PASS conclusion rather than relying solely on operational claims.
- Author a consistent **YAML baseline** alongside a controls–assets–tests–evidence mapping table.
- Run simulated assessments, classify findings, handle INCONCLUSIVE/N/A states, and illustrate exception management.
- Connect the baseline to CI/CD release gates, configuration drift, auditing, and continuous assurance.
- Present a handoff package that someone else can re-verify without needing to ask the original author.

## 2. Fictional Context and Safe Practice Principles

You are a security assurance engineer at an organization deploying the **LearnHub** system. The system lets students log in, upload assignments, take quizzes, and view grades; teachers manage classes and export reports; and administrators manage tenants and roles.

This is a **fictional learning model**. Asset names, accounts, users, URLs, control IDs, deadlines, and RPO/RTO values in this lesson serve exercise purposes only; they are not mandatory standards for every enterprise.

**Safe practice principles:**

- Use **sandboxes and synthetic data only**; do not run penetration tests on unauthorized systems.
- Do not create real cloud accounts, billable resources, or real keys/credentials just to complete the exercise.
- Do not place access keys, bearer tokens, passwords, PII, or sensitive production configurations into report documents.
- YAML snippets and pseudocode in this lesson are **modeling examples**, not programs that automatically mutate infrastructure.
- Status assessments stated here rely on **fictional provided evidence**; never claim a real system was tested.
- If evidence is absent, mark **INCONCLUSIVE**; do not fabricate PASS.

### Two Different Perspectives

**Implementation perspective:** "How do we configure the system to satisfy the condition?"

**Assurance perspective:** "What evidence proves the condition actually holds within the exact scope/period, and what are the evidence's limitations?"

This project requires **both**, prioritizing designing a measurable baseline; deploying a full production environment is not required.

## 3. System Architecture Used Throughout the Project

### 3.1. Components

| Asset ID | Component | Function and scope |
|---|---|---|
| `APP-WEB` | Web frontend | Student and teacher interface |
| `APP-API` | Application API | Authorization, IdP login, assignments, grades |
| `IDP` | Identity provider | User and administrator authentication |
| `DB-GRADES` | Managed relational DB | Student records, grades, tenant metadata |
| `OBJ-UPLOADS` | Object storage | Submission files and exported reports |
| `WORKER` | Async processing worker | File processing, report generation |
| `QUEUE` | Message broker | Task transport between API and worker |
| `KMS` | Key management | Keys used for storage and backups |
| `GATEWAY` | API gateway/ingress | Network entry point and TLS |
| `LOG-PIPE` | Audit log pipeline | Source logs → collector → SIEM |
| `CI-CD` | Build/release pipeline | Testing, artifact creation, and deployment |
| `BACKUP-DR` | Backup/recovery environment | Snapshots, restoration, and DR checks |
| `VENDOR-MAIL` | Email service | Sends notifications, processes minimal metadata |

There are **two environments**: `staging` using test data and `production` handling real user data. There are **two tenants** serving two educational institutions. `APP-API` can export class grade reports; `WORKER` creates temporary files in `OBJ-UPLOADS`.

### 3.2. Data Flows and Trust Boundaries

```mermaid
flowchart LR
  U["Student / Teacher"] -->|"HTTPS"| GW["GATEWAY"]
  GW --> API["APP-API"]
  API <-->|"Authn claims"| IDP["IDP"]
  API -->|"Tenant-scoped queries"| DB[("DB-GRADES")]
  API -->|"Job + identity"| Q["QUEUE"]
  Q --> WK["WORKER"]
  WK -->|"Private object operations"| OBJ[("OBJ-UPLOADS")]
  WK -->|"Scoped mail request"| VM["VENDOR-MAIL"]
  API -->|"Key use"| KMS["KMS"]
  WK -->|"Key use"| KMS
  API -->|"Security events"| LOG["LOG-PIPE / SIEM"]
  WK -->|"Security events"| LOG
  DB -.->|"Backup/restore"| DR[("BACKUP-DR")]
```

Additional boundaries to mark in your submission:

1. Internet ↔ gateway ↔ private workloads.
2. Students/teachers ↔ API and data read/write rights.
3. Tenant A ↔ tenant B in queries and object storage.
4. Human admin ↔ privileged control plane.
5. Workload identities ↔ data stores, KMS, and CI/CD.
6. Organization ↔ external email vendor.
7. Production ↔ staging and backup/DR region.
8. Audit source ↔ collector ↔ SIEM.

**An HTTPS connection does not prove proper authorization.** Protecting data between two tenants also requires server-side permission checks on every record, downloaded object, and background processing path.

## 4. Project Scope and Explicit Assumptions

To make the submission verifiable, document **scope boundaries** upfront:

| Group | In scope for v1 | Out of scope for v1, but note dependency |
|---|---|---|
| Environment | Production and gates impacting production | Experimental systems disconnected from production |
| Application | Web, API, worker, and queue | Non-existent desktop software |
| Identity | Students, teachers, admins, workload/service identities | Student-managed personal devices |
| Data | Student records, grades, submission files, audit logs | Data the vendor does not receive per contract |
| Infrastructure | Gateway, DB, object storage, KMS, logging, backups | Cloud provider internal infrastructure not customer-managed |
| Software supply chain | Repo, build runner, registry, deploy policy | Internals of third-party package distribution systems |
| Third party | Customer-side config and email vendor commitments | Internal vendor operational claims lacking evidence |

### Assumptions Requiring Verification

- LearnHub maintains an authoritative production asset inventory.
- Every user token carries server-verifiable tenant context.
- Workloads use non-human identities rather than sharing human credentials.
- Managed services provide some controls under shared responsibility, yet the customer must configure customer-owned settings.
- Backup/DR paths have controlled access to encryption keys.
- Email notifications do not need to send full grades or student files.

**Unverified assumptions are not PASS evidence.** Create an `ASSUMPTION_REGISTER` with owners, verification methods, and update triggers when architecture/requirements change.

## 5. Deliverables

A complete submission contains the following **logical artifacts**, which may be structured as sections of **one Markdown dossier** or as separate files in an authorized learning environment. In this worker assignment, all templates are **presented inside the Markdown lesson**, without creating extra files in the repository.

| Deliverable | Minimum content | Audience |
|---|---|---|
| **D1 – Scope & risk brief** | System boundaries, assets, data flows, assumptions, risk priorities | Architect, risk owner |
| **D2 – Baseline catalog** | Control IDs, normative expected state, applicability, tier, owner | Engineering, control owners |
| **D3 – Machine-readable baseline** | Versioned YAML with controls, tests, exceptions schema | CI/CD, assessor |
| **D4 – Applicability matrix** | Assets/environments × controls, N/A rationale | Control assessor |
| **D5 – Verification/test plan** | Positive/negative/health tests, methods, and acceptance | QA, security assurance |
| **D6 – Evidence manifest** | Artifacts, source, time, scope, hashes/references, limitations | Auditor, reviewer |
| **D7 – Assessment report** | PASS/FAIL/INCONCLUSIVE, finding IDs, coverage, risk decisions | Service owner, audit |
| **D8 – Exceptions & remediation plan** | Owner, residual risk, conditions, expiry, tasks, retest | Risk owner, finding owner |
| **D9 – Change/review policy** | Versioning, release triggers, review cadence, monitoring | DevSecOps, governance |
| **D10 – Executive summary** | Scope, assurance conclusion, unknowns, blockers, and actions | Decision makers |

**Outputs fail requirements** if they merely list "enable MFA, TLS, logs, backups" without **applicable subjects, verification tests, and conclusion criteria**.

## 6. Baseline Design Vocabulary: Policy, Standard, Baseline, Procedure

| Layer | Purpose | Example |
|---|---|---|
| **Security policy** | Organizational direction and commitment | "Privileged access must be authenticated and governed by risk." |
| **Security standard** | Specific rules for a domain or technology | "Privileged interactive access must enforce approved MFA methods." |
| **Security baseline** | Minimum conditions applied to a defined system class/scope | "In production, every human-admin interactive sign-in within the defined population must enforce approved MFA." |
| **Implementation guide** | One or more configuration ways to meet the baseline | Configuring IdP conditional access and exception paths |
| **Verification procedure** | How to collect evidence, run tests, and evaluate | Reconciling admin inventory, effective policy, running authorized bypass tests |
| **Exception** | Scoped/time-bound/conditional deviation decision | Legacy system with compensating controls and valid risk acceptance |
| **Finding** | Outcome of an unmet condition or substantiated deviation | An admin path bypassing MFA |
| **Assurance statement** | What is proven within a specific scope/period | "MFA control PASSES for the defined population and paths." |

A baseline is the **minimum configuration/behavioral floor**; it does not replace detailed system security design or legal/contractual obligations. A control may require implementation-specific profiles for IdP, Kubernetes, DB, or SaaS.

## 7. Selecting Requirement Sources Without "Copying Frameworks"

Useful sources typically include:

- Organizational security objectives/risk appetite and business impact analysis.
- Threat models, data classification, applicable laws/contracts/policies.
- Approved security control catalogs and architectures.
- CIS Benchmarks guidance for the relevant technology/version, if chosen as a source.
- NIST SP 800-53, NIST Cybersecurity Framework, or ISO/IEC 27001 and related documents, per organizationally approved scope/methodology.
- Specific customer requirements, audit findings, pentests, and incidents.
- Provider shared-responsibility documentation and supported platform capabilities.

**Never label sample control IDs in this lesson as official NIST/CIS/ISO clauses.** Real dossiers must cite **document name, version, clause, applicability, licensing, and reviewer-verified mapping**. A baseline may reference multiple sources, yet **listing framework names on a slide does not prove compliance**.

### Requirement Selection Process

1. Identify **mandatory** obligations that cannot be waived by internal approval.
2. Extract security objectives fitting the assets, data, and threat scenarios.
3. Select baseline minimum controls based on risk level and service tier.
4. Check measurability, cost/impact, shared responsibility, and technical dependencies.
5. Attach source/version and approval authority to each control.
6. Record unknowns or conflicting requirements for legal/compliance/risk owners to resolve.
7. Approve the baseline before using it as the basis for PASS/FAIL grading.

Do not set requirements solely around "what current tools can check". Critical security objectives may require **manual tests, audit sampling, or business checks** beyond scanners.

## 8. Risk Discovery: Why Does This Baseline Need to Exist?

Write controls from threat scenarios with business justification:

| Risk ID | Threat/failure scenario | Assets and impact | Required control domains |
|---|---|---|---|
| `R-01` | Cross-tenant API reads another school's grades | Confidentiality, privacy, reputation | Authz, tenant isolation, API tests, audit |
| `R-02` | Admin credential compromised | Control plane and all data | MFA, PAM/JIT, least privilege, privileged logging |
| `R-03` | Worker key leaked or has wildcard permissions | Object storage, KMS, lateral movement | Workload identity, secrets, IAM policy |
| `R-04` | Storage or DB exposed publicly | Data disclosure and tampering | Network isolation, private endpoints, config checks |
| `R-05` | Tokens/PII appear in logs/artifacts | Credential theft, privacy breach | Redaction, secure logging, secret scans |
| `R-06` | CI runner or dependency compromised | Code/artifact tampering and supply chain | Protected build, provenance, SBOM, SCA |
| `R-07` | Logging collector loses permissions | Loss of detection and audit evidence | Source-to-SIEM tests, health monitors |
| `R-08` | Backups exist but DR KMS grant is wrong | Cannot restore data, loss of availability | Restore tests, KMS access, recovery controls |
| `R-09` | File upload contains malicious content | Worker disruption, data compromise | File handling, sandboxing, risk-based scanning |
| `R-10` | Mail vendor receives excess sensitive data | Third-party disclosure, contractual issue | Data minimization, vendor assurance, egress policy |
| `R-11` | Production configuration drifts from IaC | Exposure and control gaps | Drift detection, change control |
| `R-12` | Exception conditions are no longer valid | Ungoverned residual risk | Exception register, expiry, review triggers |

The risk register must distinguish **inherent vs residual risk**, owners, assumptions, and confidence. The table above is only a starting point; learners must add/adjust threat scenarios for their chosen system.

## 9. How to Author a Truly Measurable Control

A weak statement: "Ensure IAM is secure." A better one:

> **SB-IAM-01:** In production, **every human account with interactive administrative privileges** must sign in via an approved MFA mechanism across **all applicable login paths**, with no bypass paths outside authorized, scoped, active exceptions. Evaluation relies on the privileged identity population, effective IdP policies, and authorized negative tests. **Owner:** IAM control owner; **review:** on change and approved schedule.

### Structure Template per Control

| Field | Must answer |
|---|---|
| `control_id` | Immutable identifier; never use a tool name as an ID |
| `title` / `objective` | Objective and linked threat/risk |
| `statement` | Clear, unambiguous normative condition |
| `applicability` | Assets, principal types, environment, data class, exclusions |
| `expected_state` | Acceptable values/behaviors |
| `method` | Reading effective config, behavioral testing, inventory reconciliation, manual review |
| `acceptance_criteria` | What defines PASS, FAIL, INCONCLUSIVE |
| `evidence_refs/schema` | Source, timestamp, scope, raw ID, and storage method |
| `owner` / `validator` | Who operates and who verifies |
| `frequency/trigger` | When to re-verify |
| `severity/treatment` | Impact if unmet and handling route |
| `source_refs` | Requirement/risk/standard version generating the control |

**Words like "must", "shall not", and "only" require verifiable values.** Phrases like "regularly", "secure", "strong", or "appropriate" must be defined by a specific approved policy/version or threshold.

## 10. Mandatory Levels, Risk Tiers, and Measurable Thresholds

Within a baseline, distinguish:

- **MUST / mandatory:** failure constitutes a gap; release/continued operation follows exception policy.
- **SHOULD / justified recommendation:** expected unless justified and decided per governance.
- **MAY / optional:** improvement option not mandatory for this scope.
- **NOT_APPLICABLE:** control genuinely does not apply per verified conditions; never an escape hatch for missing evidence.

### Fictional Service Tier Example

| Tier | Characteristics | Baseline consequences |
|---|---|---|
| **Critical** | Authentication, key management, sensitive data, critical availability | Independent validation, negative tests, elevated DR/incident readiness |
| **High** | Production APIs processing student grades/records | Authz, data protection, logging, supply chain, and monitoring mandatory |
| **Medium** | Production services with ordinary business data | Minimum secure config, IAM, changes, logging |
| **Low** | Internal tools without sensitive data or critical privileges | Basic baseline, checked on risky changes |

Tiers do not allow dropping universal mandatory controls. For instance, a "Low" app must still handle leaked real secrets if the organization enforces that hard stop.

### Selecting Quantitative Values

In this lesson, the business owner **fictionally approves** an RPO of **4 hours** and RTO of **8 hours** for `DB-GRADES`; these are **LearnHub-specific targets**, not universal recommended SLAs.

For log retention, token/session TTLs, patch SLAs, review frequencies, audit latency, and password controls, do not pick arbitrary "standard numbers" without a business/security policy. You may use **approved configuration variables** like `{BASELINE_LOG_RETENTION_DAYS}` in implementation templates, provided you record the **actual value and decision source** at assessment time.

## 11. Organizing the Baseline into Accountable Groups

The control set must cover at minimum these layers:

1. **Identity & human access:** MFA, JIT, least privilege, account lifecycle.
2. **Workload identity:** service identity, scoped permissions, secret handling.
3. **Application authorization:** object-level, role/tenant isolation, privileged operations.
4. **Network & boundary:** exposure, TLS, egress, private service access.
5. **Data protection:** encryption, keys, access restrictions, retention/deletion.
6. **Audit & detection:** security events, source-to-SIEM, monitor health.
7. **Code & supply chain:** reviews, dependency hygiene, secrets, artifact provenance.
8. **Platform & configuration:** hardened workloads, IaC, drift, and change control.
9. **Resilience:** backup, restore, RPO/RTO, and incident readiness.
10. **Third-party:** shared responsibility, scope, contracts, vendor evidence.
11. **Governance:** security findings, exceptions, risk decisions, evidence freshness.

Do not cram all of security into a single row `SB-ALL-01`. A control needs **an assertion independent enough to test**, rather than bundling 12 distinct obligations into one Boolean.

## 12. Control Set v1 — IAM and User Privilege Management

Below is a sample control set **defined by the project**, not verbatim excerpts from external standards.

| ID | Baseline statement (production) | Applicability | Evidence and method |
|---|---|---|---|
| **SB-IAM-01** | All in-scope human interactive privileged sign-ins must enforce approved MFA; no bypass outside valid exception decisions | Admin/control-plane/support roles | Privileged identity inventory, effective policy, negative login tests |
| **SB-IAM-02** | Privileged grants must have owner, justification, bounded scope, and proper review/revocation processes | Human/admin roles | Role graph, grant approvals, access review results |
| **SB-IAM-03** | User/admin lifecycle must revoke access when roles change or accounts become inactive per policy | Human identities | HR/identity events ↔ effective access reconciliation |
| **SB-IAM-04** | Workloads must not use shared human credentials and receive only required permissions | API/worker/CI runtime identities | Effective IAM policies, workload identity mapping, negative permission tests |
| **SB-IAM-05** | Support/admin impersonation paths must be restricted, logged, and explicitly authorized | Support/admin APIs | Delegation policy, audit events, authorized abuse tests |

**Note on MFA:** a non-interactive service account generally cannot satisfy the same MFA requirement as a human user. The baseline must separate **human admins** from **workload identities**, applying workload identity/scoped credentials to the latter.

### Test Example for SB-IAM-01

- Identify **all** accounts/roles holding privileged access per authoritative sources.
- Collect effective IdP policies and exceptions, not just an "MFA enabled" screenshot.
- Test the primary admin login path and potentially relevant legacy/admin paths using authorized identities.
- Conclude **PASS** when policy and behavioral evidence satisfy scope; **FAIL** if a bypass path is verified; **INCONCLUSIVE** if read access to a tenant's policy is missing.
- Retain all unknowns and scope limitations; do not exclude unmeasurable accounts from the denominator.

## 13. Control Set v1 — Application, API, and Tenant Isolation

| ID | Baseline statement | Applicability | Verification |
|---|---|---|---|
| **SB-APP-01** | Every sensitive object read/modify operation must enforce server-side authorization by principal, tenant, and object/resource ownership | API, worker, report export | Positive/negative API tests, policy review, cross-tenant test data |
| **SB-APP-02** | Privileged/bulk export actions must have separate authorization, audit attribution, and risk-based abuse throttling | Admin/export endpoints | Permission matrix, export tests, audit log correlation |
| **SB-APP-03** | File upload/processing must enforce type, size, trust-boundary, and untrusted-file handling controls per threat model | Upload API, worker | Authorized malicious-file fixtures in sandbox, limits, isolated processing evidence |
| **SB-APP-04** | Input and output handling must protect data/command boundaries across applicable attack paths | APIs, workers, templates | Security regression tests, code review, relevant SAST/DAST cases |
| **SB-APP-05** | API/session tokens must be validated for issuer, audience, expiry, and permissions prior to sensitive operations | API/Gateway/IdP integration | Negative token validation tests and effective config |

### Example of Control SB-APP-01

**Expected:** tenant A user **cannot** read tenant B's report by modifying `report_id`; tenant A teacher also cannot read a report for an unassigned class; report-exporting workers must preserve tenant context and restrict download URLs.

**Acceptance tests:**

1. Positive: authorized user accesses the proper report.
2. Negative: same tenant without permission → denied.
3. Negative: different tenant, guessed or swapped ID → denied.
4. Negative: altered auth context or direct export/download call → no bypass.
5. Audit: export action is logged with attributable actor, tenant, object ID, and decision without leaking sensitive data.
6. Regression: tests re-run whenever auth middleware, exports, or data schemas change.

Never use a single HTTP `403` to assert all object-level paths are safe if other paths remain untested; document **coverage** and test limitations.

## 14. Control Set v1 — Network, Storage, Encryption, and Keys

| ID | Baseline statement | Applicability | Verification |
|---|---|---|---|
| **SB-NET-01** | Workloads/data stores must not expose network access outside approved paths; public exposure requires tied requirements/risks and guardrails | Gateway, DB, storage, queues | Effective ingress/egress, cloud ACLs, authorized negative connection tests |
| **SB-NET-02** | Sensitive data flows in transit must use approved transport protection; non-compliant endpoints/protocols are blocked or governed per policy | Web, API, DB links, vendor egress | TLS/config evidence, protocol tests, approved endpoints |
| **SB-DAT-01** | Data requiring protection must use encryption at rest and policy-compliant key access within proper scope | DB, object store, backups | Live encryption config, KMS grants, key policy review |
| **SB-DAT-02** | Workloads hold read/write data and key permissions strictly within required scope | API, worker, DB, object storage, KMS | Effective IAM/resource policies, authorized negative tests |
| **SB-DAT-03** | Retention/deletion across data classes meets defined requirements/contracts, including copies per applicable rules | Database, reports, object storage, backups | Lifecycle config, deletion tests, data inventory |
| **SB-DAT-04** | Key lifecycle, ownership, recovery dependencies, and event auditing are governed per policy | KMS/key use, DR | Key inventory, effective grants, recovery exercises |

**Encryption at rest does not replace authorization.** If an API can export another tenant's data, DB encryption does not stop the API from returning plaintext to an unauthorized caller.

**Key existence does not prove recoverability.** If the DR workload cannot use the key, encrypted snapshots may be unrestorable. Therefore `SB-DAT-04` must connect to restore tests rather than just a "KMS enabled" checkbox.

## 15. Control Set v1 — Secrets, Code, and Supply Chain

| ID | Baseline statement | Applicability | Verification |
|---|---|---|---|
| **SB-SEC-01** | Secrets must not be hardcoded in source/artifacts/logs; exposed credentials are revoked/rotated and investigated per policy | Repo, CI, API, worker | Secret scans, approved secret usage checks, incident/change records |
| **SB-SEC-02** | Runtime/build credentials have risk-appropriate scope/TTL/rotation; secret read paths are restricted | Build runner, deploy, workloads | Secret mount config, effective grants, rotation evidence |
| **SB-SUP-01** | All production artifacts trace to protected source and build workflows, using immutable digests for promotion/deploy | CI/CD, artifact registry, runtime | Source, build attestation, artifact digest, runtime identity |
| **SB-SUP-02** | Dependencies are managed and scanned per policy, with findings triaged by exposure/reachability/risk | Build/release artifacts | Artifact-matched SBOM, SCA, triage/exception records |
| **SB-SUP-03** | Sensitive changes (code, security policy, build/release configs) require tiered reviews and gates | Repo, pipeline, IaC | PR/change approvals, required jobs, policy versions |

### Why Is SB-SUP-01 Important?

An image tag `latest` can point to different contents after a security scan. Therefore:

- Artifact scans must bind to the **exact immutable digest**.
- Trust/provenance verification must confirm **subject digest, builder identity, and source/workflow**.
- Deployment must confirm the **runtime digest** matches the evaluated digest.
- If the digest changes, evidence tied to the old artifact may **no longer apply** and require re-evaluation.
- A signature proves facts about signer/subject within a verified trust model; **it does not prove the code is bug-free**.

## 16. Control Set v1 — Logging, Monitoring, and Response

| ID | Baseline statement | Applicability | Verification |
|---|---|---|---|
| **SB-LOG-01** | In-scope security-critical actions generate audit events with actor/action/target/time/result sufficient for investigation | API/admin/IAM/KMS/cloud | Source event schema, positive/negative action tests |
| **SB-LOG-02** | In-scope audit sources ingest into central monitoring within approved bounds, verified end-to-end | Source → collector → SIEM | Synthetic event IDs, source/ingest correlation, lag metrics |
| **SB-LOG-03** | Logging/alert pipeline has health monitoring and alerts on lost coverage/permissions | Collector, parser, SIEM, alert routing | Heartbeats, denied/failed ingest, alert delivery tests |
| **SB-IR-01** | On-call owners and triage, containment, escalation, and evidence-preservation procedures exist for applicable incidents | Production services | Runbook approvals, tabletop/rehearsal, routing checks |

**Zero alerts** does not prove a system is secure if the pipeline is dropping data. `SB-LOG-02` requires knowing the **source population** from an authoritative asset/control inventory; `SB-LOG-03` requires detecting when a source or collector stops operating.

Do not hardcode a "standard" retention or ingest delay figure without a policy; real baselines require approved parameters aligned with data classification and obligations.

## 17. Control Set v1 — Cloud Configuration, Change, and Availability

| ID | Baseline statement | Applicability | Verification |
|---|---|---|---|
| **SB-CFG-01** | Production configurations enforce secure default baselines and detect deviations outside approved processes | Cloud resources, containers, K8s | IaC policy, effective config, drift scan |
| **SB-CFG-02** | Workloads restrict privileges, capabilities, and secret/network access per threat model | API, worker, cluster | Effective workload security context, admission/negative tests |
| **SB-CHG-01** | Security-significant changes have change owners, reviews, rollback/forward-recovery, and post-change verification | CI/CD, production changes | Approved change records, deployment evidence, post-release checks |
| **SB-RES-01** | Critical datasets have backups and **restore exercises** meeting business-owner-approved RPO/RTO in scope | DB-GRADES, BACKUP-DR, KMS | Restore run, transaction watermark, elapsed time, consistency |
| **SB-RES-02** | Critical dependency failures have monitoring, escalation, and risk-appropriate tested recovery plans | API, DB, broker, KMS, vendor | Resilience exercises, incident readiness, dependency map |
| **SB-GOV-01** | Findings and exceptions have owners, severity/risk rationale, evidence, due/expiry dates, and independent retests per policy | All in-scope controls | Finding/exception register, approvals, closure evidence |

### Explaining SB-RES-01

With the *fictional project targets* of 4-hour RPO and 8-hour RTO, a valid test needs to know:

- Dataset and business function being recovered, failure model, and test environment.
- Last consistent recovery point/watermark restored.
- Disruption/recovery start time and when the application is genuinely ready.
- KMS/role/network/data consistency dependencies.
- Who executed, who verified, and raw evidence.

A green backup job does not prove **recoverability meeting business objectives**. Without a restore test, record `INCONCLUSIVE` for the recoverability claim (and potentially `FAIL` separately on the requirement to perform timely restore tests if evidence shows it wasn't done).

## 18. A Baseline Is First and Foremost a Measurement Contract

Every statement should be tested with at least one falsification question:

> **What observation, if seen, would prove this control FAILS?**

Example for `SB-LOG-02`:

- A privileged change has a valid source event that cannot be found in SIEM within approved bounds, while method and scope are confirmed.
- A production account exists in inventory without audit export configured.
- Collector encounters a permission error dropping in-scope events, requiring impact and loss-window verification.

Merely writing "SIEM is enabled" is insufficient to prove the objective. If a scanner returns zero findings because the job failed to run, status is **INCONCLUSIVE**, not PASS.

### PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE

| Result | Condition | What to record |
|---|---|---|
| **PASS** | Evidence is fresh, properly scoped, and supports the exact criterion | Method, source, population, time, reviewer, limitations |
| **FAIL** | Reliable evidence shows the required condition is not met | Observed state, expected state, finding, owner |
| **INCONCLUSIVE** | Missing data, wrong period/scope, tool error, or untested claim | Evidence gap, collection fix, deadline |
| **NOT_APPLICABLE** | Control genuinely outside scope per approved applicability | Applicability rationale, owner/approval, and change trigger |

**There is no "ACCEPTED = PASS" state.** Risk acceptance is a separate governance decision; measured state remains FAIL while the baseline deviation persists.

## 19. Assigning Owners: Baselines Are Not Just Security's Job

| Role | Responsibility |
|---|---|
| **Baseline owner** | Maintains versions, applicability, and catalog changes |
| **Business/service owner** | Defines business impact, RPO/RTO, and priorities |
| **Control owner** | Designs, deploys, and operates each control |
| **Asset owner** | Verifies actual assets, scope, and impact paths |
| **Security assessor/validator** | Defines measurements, checks evidence, and retests |
| **Finding owner** | Tracks deviations to disposition/verified closure |
| **Risk owner** | Approves residual risk/exceptions within authority |
| **Change/release authority** | Approves production deployments per policy |
| **Legal/compliance owner** | Checks mandatory obligations and exception eligibility |
| **Vendor owner** | Manages shared responsibility and third-party evidence |

A control can have an **implementer** distinct from the **accountable owner**. For example, the Platform team fixes IAM policies, while the business risk owner decides how long a deviation may be accepted. Security assessors must not automatically own fixing every finding they uncover.

### Example RACI

| Activity | Service owner | Baseline/control owner | Engineer | Assessor | Risk owner |
|---|---|---|---|---|---|
| Approve scope/service tier | **A** | R | C | C | C |
| Write normative control statement | C | **A/R** | C | C | I |
| Implement control | C | **A** | **R** | C | I |
| Verify evidence | I | C | R supplies | **A/R** | I |
| Classify/route finding | C | **A** | R collaborates | R assesses | I |
| Accept residual risk | C | C | C | C | **A/R** |
| Approve go-live | R | C | R | C | C; change authority decides |

This table is a **responsibility template** to adjust against the real authority matrix. Specifically, putting `A` on one row does not transfer approval authority to a different role.

## 20. Design Criteria for a Maintainable Baseline

A control should ensure it is:

1. **Atomic enough:** do not bundle multiple independent obligations into one vague check.
2. **Risk-related:** tied to threats/security objectives, not just available tools.
3. **Applicability explicit:** clear scope of assets/principals/environments/data classes.
4. **Testable:** has a method and falsification conditions.
5. **Evidence-oriented:** specifies raw source, timestamp, identity, version, and limitations.
6. **Owned:** control owner, reviewer, escalation route.
7. **Versioned:** distinguishes old/new requirements when policies/architecture change.
8. **Automatable where useful:** machines check measurable facts; humans make judgment calls.
9. **Safe:** never requires exposing credentials or destructive production tests.
10. **Exception-aware:** deviations require an authorized workflow, not ad-hoc rule relaxation.
11. **Continuously checked:** reviewed on risk-appropriate cadence and events.
12. **Auditable:** who, when, why, what result, what evidence.

**A good baseline isn't necessarily the longest.** It needs to cover meaningful risks precisely enough for an independent auditor to interpret the exact same condition.

## 21. Hands-on Step A — Build Inventory, Data Classification, and Owners

First, do not jump straight to YAML. Identify the **actual population the baseline will cover**. For LearnHub, fill in:

| Asset ID | Environment | Data class | Business owner | Technical owner | Risk tier | Primary controls |
|---|---|---|---|---|---|---|
| `APP-API` | prod | Records, grades | Learning product | Backend team | High | APP, IAM, LOG, SUP |
| `DB-GRADES` | prod | Records, grades | Learning product | Data platform | High | DAT, NET, RES, LOG |
| `OBJ-UPLOADS` | prod | Student files, reports | Learning product | Platform | High | DAT, IAM, NET, LOG |
| `WORKER` | prod | Submissions, reports | Learning product | Backend/Platform | High | IAM, APP, SEC, CFG |
| `IDP` | prod | Identities, roles | Security/IAM owner | IAM team | Critical | IAM, LOG, IR |
| `CI-CD` | release pipeline | Build secrets/artifacts | Engineering platform | DevSecOps | Critical | SUP, SEC, CHG, CFG |
| `BACKUP-DR` | prod/DR | Critical data copies | Learning product | SRE/DBA | High | DAT, RES, IAM |
| `VENDOR-MAIL` | external | Email, notification info | Vendor/business owner | Vendor manager | Medium | DAT, IAM, GOV |

This table is an **input template**, not a complete inventory. Learners must add `GATEWAY`, `KMS`, `QUEUE`, `LOG-PIPE`, and supporting assets where applicable.

### Questions to Answer Before Scoring the Baseline

1. How many tenants, accounts, regions, and production deployments exist?
2. Who counts as a privileged human; where are emergency/break-glass accounts?
3. Which data or keys can workload identities access?
4. Can export/download paths leave the organization?
5. Which data is subject to specific retention/deletion or contractual clauses?
6. Which security event sources are mandatory?
7. Which datasets are subject to RPO/RTO targets?
8. Which settings are customer-managed versus provider-managed?
9. Does CI/CD have rights to alter production and the registry/artifacts?
10. Which scopes cannot be measured due to missing permissions, absent vendor evidence, or tool coverage gaps?

**Missing assets in inventory can make a baseline appear 100% PASS while measuring only the visible slice.** Store population source, collection time, API pagination, and limitations.

## 22. Hands-on Step B — Build an Applicability Matrix

A control does not apply identically to every asset. For example, human MFA does not directly apply to service accounts, while workload identity rules do not suit ordinary end users.

### Condensed Applicability Matrix

| Control | IDP | APP-API | WORKER | DB-GRADES | CI-CD | BACKUP-DR |
|---|---|---|---|---|---|---|
| `SB-IAM-01` (admin MFA) | **A** | **A*** | N/A | A* | A* | A* |
| `SB-IAM-04` (workload privilege) | A* | **A** | **A** | A* | **A** | **A** |
| `SB-APP-01` (object authz) | N/A | **A** | **A** | A* | N/A | N/A |
| `SB-DAT-01` (encryption/key) | A* | A* | A* | **A** | A* | **A** |
| `SB-LOG-01` (audit security actions) | **A** | **A** | **A** | **A*** | **A*** | A* |
| `SB-SUP-01` (artifact provenance) | N/A* | **A** | **A** | N/A* | **A** | N/A* |
| `SB-RES-01` (restore exercise) | A* | A* | A* | **A** | N/A* | **A** |

**Notation:** `A` = applicable; `A*` = applicable only if the asset/flow has that capability; `N/A` = not applicable with rationale; `N/A*` = default example requiring review by deployment technology and scope. This is an **illustrative matrix**, not a set of default conclusions.

For instance, `SB-IAM-01` on `APP-API` may apply to an **interactive support/admin access path**, rather than a process token issued via workload identity.

### N/A Rules

A `NOT_APPLICABLE` record must include:

- Control ID, asset/flow, and environment.
- Evaluated applicability predicate.
- Rationale proving the capability/role does not exist or requirement does not apply.
- Inventory/configuration evidence.
- Authorized reviewer and assessment date.
- Trigger invalidating the N/A conclusion (e.g., adding an admin console or changing data class).

**"Don't know", "cannot read config", and "tool unsupported" are INCONCLUSIVE**, not N/A.

## 23. Hands-on Step C — Write a Versioned YAML Baseline

Below is a **modeling draft**. The YAML intentionally separates **metadata, applicability, normative catalog, test definitions, and governance**, tying the control IDs from Sections 12–17 into an artifact extensible for execution. Values like `example.invalid` or `EXAMPLE_*` are illustrative, not production configs.

### 23.1. Machine-Readable Catalog Example

```yaml
baseline:
  id: LEARNHUB-SECURITY-BASELINE
  version: "1.0"
  module: SECURITY_SECURITY_ASSURANCE
  title: "LearnHub production security baseline"
  status: DRAFT_FOR_REVIEW
  language: vi
  owner_role: security-baseline-owner
  approved_by: null
  effective_at_utc: null
  previous_version: null

scope:
  environments: [production]
  services: [learning-api, grade-db, upload-worker, identity, build-platform]
  assets: [APP-API, DB-GRADES, OBJ-UPLOADS, WORKER, IDP, CI-CD]
  related_assets: [GATEWAY, QUEUE, KMS, LOG-PIPE, BACKUP-DR, VENDOR-MAIL]
  data_classes: [student-records, grades, uploaded-files, audit-events]
  tenant_model: multi-tenant
  population_source: approved-production-asset-inventory
  limitations:
    - "Vendor-internal controls require separately qualified evidence"

requirements:
  - id: REQ-AUTHZ
    source: LearnHub-internal-security-policy
    source_version: "4"
    objective: "No unauthorized cross-tenant data access"
  - id: REQ-ADMIN
    source: LearnHub-internal-security-policy
    source_version: "4"
    objective: "Privileged interactive access must use approved MFA"
  - id: REQ-AUDIT
    source: LearnHub-internal-security-policy
    source_version: "4"
    objective: "Security-critical operations must be attributable"
  - id: REQ-RESILIENCE
    source: LearnHub-business-impact-assessment
    source_version: "2026-11-example"
    objective: "Restore critical grade data within approved RPO/RTO"

parameters:
  approved_mfa_method_ref: approved-iam-methods-v4
  approved_tls_profile_ref: transport-protection-profile-v3
  approved_crypto_profile_ref: data-protection-profile-v3
  log_retention_policy_ref: audit-retention-matrix-v2
  patch_sla_policy_ref: vulnerability-remediation-policy-v3
  restore_objectives:
    DB-GRADES:
      rpo_hours: 4
      rto_hours: 8
      source: "Example LearnHub BIA; not universal targets"

controls:
  - id: SB-IAM-01
    must: true
    statement: "Every scoped interactive human admin path enforces approved MFA"
    applicability: {principal_type: human-admin, environment: production}
    owner: iam-control-owner
    test_id: TEST-ADMIN-MFA
    evidence_type: effective-policy-and-negative-login-test
    on_missing: INCONCLUSIVE
  - id: SB-IAM-02
    must: true
    statement: "Privileged grants have owner, justified scope and review"
    applicability: {asset_group: privileged-identity-systems}
    owner: iam-control-owner
    test_id: TEST-ROLE-REVIEW
    evidence_type: effective-grants-and-review-records
    on_missing: INCONCLUSIVE
  - id: SB-IAM-03
    must: true
    statement: "Identity lifecycle removes access when roles or employment change"
    applicability: {principal_type: human}
    owner: iam-control-owner
    test_id: TEST-IDENTITY-LIFECYCLE
    evidence_type: identity-event-to-access-reconciliation
    on_missing: INCONCLUSIVE
  - id: SB-IAM-04
    must: true
    statement: "Workloads use scoped non-human credentials, not shared human accounts"
    applicability: {principal_type: workload}
    owner: cloud-platform-owner
    test_id: TEST-WORKLOAD-PERMISSIONS
    evidence_type: workload-identity-and-effective-grants
    on_missing: INCONCLUSIVE
  - id: SB-IAM-05
    must: true
    statement: "Support impersonation is approved, scoped and audited"
    applicability: {capability: support-impersonation}
    owner: iam-control-owner
    test_id: TEST-SUPPORT-DELEGATION
    evidence_type: authz-test-and-audit-record
    on_missing: INCONCLUSIVE
  - id: SB-APP-01
    must: true
    statement: "Data object access enforces server-side principal and tenant policy"
    applicability: {asset_group: application-data-access}
    owner: application-control-owner
    test_id: TEST-TENANT-ISOLATION
    evidence_type: positive-and-negative-authorization-tests
    on_missing: INCONCLUSIVE
  - id: SB-APP-02
    must: true
    statement: "Privileged export operations are authorized, bounded and audited"
    applicability: {capability: privileged-or-bulk-export}
    owner: application-control-owner
    test_id: TEST-EXPORT-AUTHORIZATION
    evidence_type: export-permission-test-and-source-audit
    on_missing: INCONCLUSIVE
  - id: SB-APP-03
    must: true
    statement: "Untrusted uploads use size, type and isolation controls per risk"
    applicability: {capability: untrusted-file-processing}
    owner: application-control-owner
    test_id: TEST-UPLOAD-BOUNDARY
    evidence_type: safe-fixtures-and-processing-config
    on_missing: INCONCLUSIVE
  - id: SB-APP-04
    must: true
    statement: "Relevant input and output attack paths have security tests"
    applicability: {asset_group: application-and-worker}
    owner: application-control-owner
    test_id: TEST-INPUT-OUTPUT-SAFETY
    evidence_type: versioned-regression-suite
    on_missing: INCONCLUSIVE
  - id: SB-APP-05
    must: true
    statement: "Issued tokens are validated for issuer, audience, expiry and claims"
    applicability: {capability: token-consuming-service}
    owner: application-control-owner
    test_id: TEST-TOKEN-VALIDATION
    evidence_type: negative-token-tests-and-runtime-config
    on_missing: INCONCLUSIVE
  - id: SB-NET-01
    must: true
    statement: "Network exposure is limited to approved paths and destinations"
    applicability: {asset_group: networked-production-resources}
    owner: platform-control-owner
    test_id: TEST-NETWORK-EXPOSURE
    evidence_type: live-acl-and-authorized-negative-tests
    on_missing: INCONCLUSIVE
  - id: SB-NET-02
    must: true
    statement: "Sensitive in-transit flows use approved transport protections"
    applicability: {data_class: sensitive}
    owner: platform-control-owner
    test_id: TEST-TRANSPORT-PROTECTION
    evidence_type: effective-protocol-config-and-tests
    on_missing: INCONCLUSIVE
  - id: SB-DAT-01
    must: true
    statement: "Scoped stored data is encrypted with controlled key access"
    applicability: {asset_group: sensitive-data-stores}
    owner: data-protection-owner
    test_id: TEST-ENCRYPTION-KEY-ACCESS
    evidence_type: live-encryption-config-and-kms-grants
    on_missing: INCONCLUSIVE
  - id: SB-DAT-02
    must: true
    statement: "Workloads cannot read or write beyond approved data/key scope"
    applicability: {asset_group: data-and-key-operations}
    owner: data-protection-owner
    test_id: TEST-DATA-KEY-LEAST-PRIVILEGE
    evidence_type: effective-grants-and-negative-tests
    on_missing: INCONCLUSIVE
  - id: SB-DAT-03
    must: true
    statement: "Retention and deletion follow applicable data-class requirements"
    applicability: {asset_group: retained-user-data}
    owner: data-protection-owner
    test_id: TEST-RETENTION-DELETION
    evidence_type: lifecycle-and-deletion-test
    on_missing: INCONCLUSIVE
  - id: SB-DAT-04
    must: true
    statement: "Key lifecycle, access and recovery dependencies are controlled"
    applicability: {asset_group: encrypted-critical-data}
    owner: key-management-owner
    test_id: TEST-KMS-RECOVERY-ACCESS
    evidence_type: key-policy-and-recovery-exercise
    on_missing: INCONCLUSIVE
  - id: SB-SEC-01
    must: true
    statement: "Secrets are not embedded in source, artifact or unsafe logs"
    applicability: {asset_group: code-build-runtime}
    owner: devsecops-control-owner
    test_id: TEST-SECRET-LEAK
    evidence_type: secret-scan-and-incident-handling-record
    on_missing: INCONCLUSIVE
  - id: SB-SEC-02
    must: true
    statement: "Build and workload credentials have approved scope and lifecycle"
    applicability: {asset_group: pipeline-and-workloads}
    owner: devsecops-control-owner
    test_id: TEST-SECRET-SCOPE
    evidence_type: workload-identity-and-secret-access-config
    on_missing: INCONCLUSIVE
  - id: SB-SUP-01
    must: true
    statement: "Production artifact identity is verified through build and deploy"
    applicability: {asset_group: production-artifacts}
    owner: build-platform-owner
    test_id: TEST-ARTIFACT-PROVENANCE
    evidence_type: trusted-attestation-and-runtime-digest
    on_missing: INCONCLUSIVE
  - id: SB-SUP-02
    must: true
    statement: "Dependencies are inventoried and vulnerabilities dispositioned"
    applicability: {asset_group: production-artifacts}
    owner: devsecops-control-owner
    test_id: TEST-DEPENDENCY-RISK
    evidence_type: sbom-sca-and-finding-record
    on_missing: INCONCLUSIVE
  - id: SB-SUP-03
    must: true
    statement: "Security-sensitive changes follow approved review and gates"
    applicability: {asset_group: source-and-release-changes}
    owner: build-platform-owner
    test_id: TEST-CHANGE-APPROVAL
    evidence_type: protected-review-and-required-gates
    on_missing: INCONCLUSIVE
  - id: SB-LOG-01
    must: true
    statement: "Security-critical actions produce attributable audit records"
    applicability: {asset_group: audit-critical-operations}
    owner: logging-control-owner
    test_id: TEST-SOURCE-AUDIT
    evidence_type: generated-action-and-source-event
    on_missing: INCONCLUSIVE
  - id: SB-LOG-02
    must: true
    statement: "All required audit sources deliver events to the approved SIEM"
    applicability: {asset_group: production-audit-sources}
    owner: logging-control-owner
    test_id: TEST-SOURCE-TO-SIEM
    evidence_type: source-and-ingest-event-correlation
    on_missing: INCONCLUSIVE
  - id: SB-LOG-03
    must: true
    statement: "Audit collection and alert delivery health are monitored"
    applicability: {asset_group: security-telemetry}
    owner: detection-owner
    test_id: TEST-COLLECTOR-HEALTH
    evidence_type: health-check-and-alert-delivery-test
    on_missing: INCONCLUSIVE
  - id: SB-IR-01
    must: true
    statement: "Incident routing, evidence preservation and response are ready"
    applicability: {environment: production}
    owner: incident-response-owner
    test_id: TEST-INCIDENT-ROUTING
    evidence_type: approved-runbook-and-exercise
    on_missing: INCONCLUSIVE
  - id: SB-CFG-01
    must: true
    statement: "Production configuration is controlled and drift is detected"
    applicability: {asset_group: cloud-and-workloads}
    owner: cloud-platform-owner
    test_id: TEST-CONFIG-DRIFT
    evidence_type: versioned-iac-and-live-snapshot
    on_missing: INCONCLUSIVE
  - id: SB-CFG-02
    must: true
    statement: "Production workloads use approved privilege and runtime limits"
    applicability: {asset_group: containerized-workloads}
    owner: cloud-platform-owner
    test_id: TEST-WORKLOAD-HARDENING
    evidence_type: admission-and-effective-runtime-policy
    on_missing: INCONCLUSIVE
  - id: SB-CHG-01
    must: true
    statement: "Security-significant releases have approved change and postcheck"
    applicability: {asset_group: production-changes}
    owner: release-owner
    test_id: TEST-RELEASE-ASSURANCE
    evidence_type: change-approval-and-postrelease-test
    on_missing: INCONCLUSIVE
  - id: SB-RES-01
    must: true
    statement: "Critical grade data restore meets approved RPO and RTO"
    applicability: {asset_group: critical-recoverable-data}
    owner: data-recovery-owner
    test_id: TEST-RESTORE-RPO-RTO
    evidence_type: restore-run-watermark-and-service-readiness
    on_missing: INCONCLUSIVE
  - id: SB-RES-02
    must: true
    statement: "Critical dependencies have verified response and recovery plans"
    applicability: {asset_group: critical-dependencies}
    owner: sre-control-owner
    test_id: TEST-DEPENDENCY-RECOVERY
    evidence_type: dependency-map-and-recovery-exercise
    on_missing: INCONCLUSIVE
  - id: SB-GOV-01
    must: true
    statement: "Security gaps and exceptions have owners, evidence and expiry"
    applicability: {environment: production}
    owner: security-assurance-owner
    test_id: TEST-FINDING-EXCEPTION-GOVERNANCE
    evidence_type: register-approvals-and-retest-records
    on_missing: INCONCLUSIVE

governance:
  evaluation_results: [PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE]
  default_on_required_evidence_missing: INCONCLUSIVE
  exceptions:
    approval_role: authorized-risk-owner
    requires: [finding_id, scope, residual_risk, conditions, expiry, remediation_owner]
    change_control_result: false
  release_gate:
    required_control_fail: REVIEW_AND_BLOCK_PER_POLICY
    required_control_inconclusive: HOLD_PENDING_EVIDENCE
    nonwaivable_obligation_overrides_exception: true
  recheck_triggers:
    - architecture-or-data-flow-change
    - privilege-or-identity-change
    - new-cloud-account-or-tenant
    - vulnerability-or-incident
    - critical-control-evidence-failure
    - accepted-exception-expiry
    - vendor-or-contract-change
    - policy-or-baseline-change
```

**Important:** the YAML above is a **baseline model in DRAFT_FOR_REVIEW status**, not an approved policy. `source_version` names are fictional internal documents and do not prove existence in a real system. To implement as an engine, learners must add **explicit semantics for `asset_group`/`capability`, test bindings, evidence sources/versions, formal thresholds, override authorization, and combined FAIL/INCONCLUSIVE cases**.

### 23.2. Items to Refine Before Issuing a Real Baseline

- Summary catalog `statement` fields must be detailed via the requirement/acceptance tables in earlier sections and test specifications.
- `scope.assets` must reconcile against an inventory source rather than a static list, clarifying whether `related_assets` are evaluated subjects.
- Log retention limits, key lifecycles, patch SLAs, and token lifetimes must resolve from authoritative policy refs.
- `evaluation_results` is an **enum**, not an evaluation algorithm; reviewers must define PASS, FAIL, INCONCLUSIVE, and N/A per test.
- `risk_owner` must follow service/asset risk authority rather than assuming one role holds authority over all data.
- Maintain separate `baseline_model_version`, `control_version`, and `assessment_version`; version changes must never overwrite history.
- Do not put raw secrets or sensitive logs in YAML; use access-controlled evidence references.

## 24. Hands-on Step D — Write Test Specifications for Three Critical Controls

This section is critical to distinguish a **measurable baseline** from an **unverified wishlist**.

### 24.1. TEST-TENANT-ISOLATION for SB-APP-01

**Claim:** every data read/export operation enforces server-side tenant/object authorization.

| Test case | Sandbox input | Expected |
|---|---|---|
| `AUTHZ-POS-01` | User A authorized for report A | Access allowed |
| `AUTHZ-NEG-01` | User A requests report B from another tenant | Access denied |
| `AUTHZ-NEG-02` | Teacher A requests a report outside their assigned class | Access denied |
| `AUTHZ-NEG-03` | Expired download URL or one not issued to the user | Access denied |
| `AUTHZ-NEG-04` | Worker tries to read an object outside assigned tenant scope | Access denied |
| `AUTHZ-AUD-01` | One legitimate export and one denied request | Appropriate audit events emitted without leaking data |

**Acceptance:** all in-scope negative tests are denied, valid positive cases still function, and data/logs prove exact identity/tenant/report IDs. If a mandatory negative test returns another tenant's data, **FAIL immediately**; do not offset it with PASS counts.

### 24.2. TEST-SOURCE-TO-SIEM for SB-LOG-02

**Claim:** audit events from mandatory sources and operations can be found in SIEM within baseline-approved latency and format.

1. Retrieve the **authoritative source inventory** across cloud accounts, tenants, and app components.
2. Choose authorized test events/actions causing no unintended side effects.
3. Generate a synthetic event with a dedicated test ID or correlation ID at each applicable source.
4. Capture the original source event ID, event time, resource/account ID, and collector state.
5. Locate that exact event in SIEM via a saved query, not just an aggregate dashboard.
6. Verify ingest lag, parsed fields, and access/alert routing per objective.
7. If absent, confirm it wasn't filtered, dropped by retention, delayed in ingestion, or blocked by permissions.
8. Save raw artifacts, timeline, and per-source verdict; open a finding if FAIL.
9. If the collector lacks permissions or total population is unknown, mark **INCONCLUSIVE** for unobserved claims; you may mark **FAIL** for the health control if evidence proves required monitoring was lost.

**Never test against production without authorization.** In the lab, use synthetic events/captured logs simulating sources and SIEM.

### 24.3. TEST-RESTORE-RPO-RTO for SB-RES-01

**Claim:** LearnHub can restore a consistent grades dataset within **4-hour RPO and 8-hour RTO** *per project-specific assumptions*.

| Evidence | Must prove |
|---|---|
| BIA record | RPO/RTO approved by business owner |
| Backup set ID + timestamp | Which backup was selected for the scenario |
| Transaction watermark | Last consistent data point recovered |
| Failure timestamp | Simulated/measured incident timestamp |
| Restore run ID | Workflow, target, operator, and method |
| Key/IAM/network evidence | DR can decrypt and read data |
| Service readiness tests | Application serves required functions |
| Data reconciliation | Data has no discrepancies beyond allowed tolerance |
| Retest reviewer | Independent conclusion and limitations where needed |

**Calculating measured RPO:** interval between the reference incident timestamp and the **last usable consistent data point**.

**Calculating measured RTO:** elapsed time from the BIA-defined disruption/recovery start until the service is **ready per recovery criteria**, not just when the VM boots.

For example, if the simulated incident occurs at 12:00 UTC and the recovery point is 09:00 UTC, actual RPO is **3 hours**, meeting the 4-hour RPO. If service readiness is reached at 17:30 UTC, actual RTO is **5 hours 30 minutes**, meeting the 8-hour RTO. Conclusions apply strictly to the **tested failure scenario, dataset, and environment**, without proving all real incidents will meet targets.

## 25. Hands-on Step E — Build an Evidence Manifest with Provenance and Confidence

Do not copy raw sensitive logs into the baseline. Create a manifest containing only metadata and references to a controlled evidence store.

### Manifest Example

```yaml
evidence_manifest:
  id: EV-MANIFEST-LEARNHUB-001
  baseline_id: LEARNHUB-SECURITY-BASELINE
  baseline_version: "1.0"
  assessment_id: ASSESS-LEARNHUB-20261128
  generated_at_utc: "2026-11-28T06:00:00Z"
  scope:
    environment: production
    tenant_ids: [tenant-a, tenant-b]
    asset_population_ref: "secure-evidence/assessment-001/asset-inventory.json"
  artifacts:
    - evidence_id: EV-IAM-001
      control_id: SB-IAM-01
      asset_id: IDP
      type: effective-policy-plus-test
      collection_method: authorized-admin-path-review
      collected_at_utc: "2026-11-28T05:00:00Z"
      collector_role: assurance-read-only
      raw_ref: "secure-evidence/assessment-001/iam-mfa-test.json"
      scope_limitation: "Support legacy login path not yet tested"
    - evidence_id: EV-APP-001
      control_id: SB-APP-01
      asset_id: APP-API
      type: api-negative-test
      collected_at_utc: "2026-11-28T05:20:00Z"
      collector_role: security-test-runner
      raw_ref: "secure-evidence/assessment-001/authz-report.json"
      scope_limitation: "Tests use authorized synthetic identities"
    - evidence_id: EV-LOG-001
      control_id: SB-LOG-02
      asset_id: LOG-PIPE
      type: source-to-siem-correlation
      collected_at_utc: "2026-11-28T05:30:00Z"
      collector_role: audit-test-runner
      raw_ref: "secure-evidence/assessment-001/log-correlation.json"
      scope_limitation: "Production account prod-b collection unavailable"
  integrity:
    manifest_ref: "secure-evidence/assessment-001/manifest.sha256"
    verified_by: evidence-reviewer
  classification: restricted
```

**In this example, you cannot claim all controls PASS:** `EV-IAM-001` hasn't checked the legacy path; `EV-LOG-001` omits the second account. Limitations must appear in the assessment.

### Evidence Quality Checks Required

| Attribute | Check |
|---|---|
| Relevance | Does the artifact answer the exact assertion and control ID? |
| Scope | Same tenant/account/environment, asset ID, principal type? |
| Freshness | Is the data window valid for the current control/release? |
| Completeness | Full source population and no skipped jobs? |
| Provenance | Who collected it, using what method, version, and permissions? |
| Integrity | Are artifact and manifest protected and change-logged? |
| Reproducibility | Can the method/inputs be rerun or re-reviewed? |
| Independence | Is separate verification performed where risk demands? |
| Confidentiality | Are secrets, student data, and internal details protected? |

A matching hash supports content integrity against a trusted manifest; **it does not ensure the collector polled the right account or queried the right data**.

## 26. Hands-on Step F — Simulate Assessment from Provided Data

Assume learners receive the following observations. These are **fictional facts**, not real system measurements.

| # | Control/asset | Observation | Evidence quality |
|---|---|---|---|
| 1 | `SB-IAM-01/IDP` | MFA policy enabled for admins, but legacy support path untested | Policy evidence exists; test scope incomplete |
| 2 | `SB-IAM-04/WORKER` | Effective role contains `storage:*` violating least-privilege baseline | Read-only IAM export in proper scope |
| 3 | `SB-APP-01/APP-API` | Tenant A user read tenant B report in a negative test | Authorized reproducible API test |
| 4 | `SB-NET-01/DB-GRADES` | DB ingress allowed only from approved subnet/role, negative connection test denied | Effective ACL + test |
| 5 | `SB-DAT-01/DB-GRADES` | DB has encryption at rest; KMS grants/restore unassessed | Partial config evidence |
| 6 | `SB-SEC-01/CI-CD` | Secret scanner succeeded, finding no patterns in scored scope | Qualified result for tested scope |
| 7 | `SB-SUP-01/APP-API` | Scanned digest A, deployment manifest uses digest B | Verified digest mismatch |
| 8 | `SB-LOG-02/LOG-PIPE` | Account A source→SIEM test PASSES, account B collector denied | Coverage gap; collector error present |
| 9 | `SB-LOG-03/LOG-PIPE` | Collector denied in account B with no health alert | Sufficient evidence for health gap |
| 10 | `SB-CFG-01/OBJ-UPLOADS` | Live storage policy differs from approved IaC template | Approved IaC + live config diff |
| 11 | `SB-RES-01/BACKUP-DR` | Backup job SUCCEEDED, no restore test matching failure model | Backup evidence only |
| 12 | `SB-GOV-01/register` | Legacy auth exception expired, no signed renewal | Signed old decision + expiry timestamp |

### Reference Classification Answers

| # | Verdict per evidence above | Why |
|---|---|---|
| 1 | **INCONCLUSIVE** for all-admin-paths control | Policy does not prove the legacy path complies |
| 2 | **FAIL** | Unauthorized effective wildcard grant exists |
| 3 | **FAIL** | Negative authz test confirms cross-tenant exposure |
| 4 | **PASS** within tested scope/period | ACL and negative test support expected state |
| 5 | **INCONCLUSIVE** for full key/data control | Only proves DB encryption at rest |
| 6 | **INCONCLUSIVE** at control level; secret scan check itself **PASSES** in defined coverage | Lacks sufficient evidence for all secret governance criteria in runtime/logs and leak response |
| 7 | **FAIL** | Evaluated artifact differs from artifact to be deployed |
| 8 | **INCONCLUSIVE** for "all accounts collect full logs"; may FAIL collector onboarding if mandatory condition is confirmed | Missing account B coverage |
| 9 | **FAIL** | Health control failed to detect collector denial |
| 10 | **FAIL** if unapproved drift is confirmed | Runtime diverges from approved baseline |
| 11 | **INCONCLUSIVE** on recoverability | Backup job does not prove RPO/RTO |
| 12 | **FAIL** against exception governance requirement | No valid active decision at assessment time |

**Caution on #6:** control `SB-SEC-01` also requires runtime secret management and incident response upon exposure. A clean scan supports only the **scan assertion within coverage**; the overall control verdict is **INCONCLUSIVE** while other mandatory checks are missing. This is one of the project's key traps.

**Caution on #10:** conclude FAIL only once approved baseline/exception scope and effective config are confirmed. If IaC changed under separate approval and inventory lagged, review context and evidence before deciding.

## 27. Hands-on Step G — From Assessment to Findings and Remediation

A PASS/FAIL table is insufficient for governance. Every FAIL or material gap needs a **finding with an owner and testable closure criteria**.

### Sample Findings

| Finding ID | Control | Observation | Finding owner | Testable closure criteria |
|---|---|---|---|---|
| `F-APP-01` | SB-APP-01 | Cross-tenant report access | Application service owner | Cross-tenant negative tests PASS, full API scope and audit |
| `F-IAM-01` | SB-IAM-04 | Worker holds wildcard storage grants | Platform/IAM owner | Minimal effective role + negative permission tests |
| `F-SUP-01` | SB-SUP-01 | Artifact digest mismatch | Build/release owner | Runtime/promotion digest matches trusted subject and provenance |
| `F-LOG-01` | SB-LOG-03 | Collector lost permissions without alert | Logging/detection owner | Collector health alert and end-to-end test on source |
| `F-CFG-01` | SB-CFG-01 | Live storage drifted from approved IaC | Platform owner | Effective config restored or approved per policy |
| `F-GOV-01` | SB-GOV-01 | Expired exception still relied upon | Assurance process owner | Risk/operational disposition under authority, no auto-renewal |

### Sample Remediation Record

```yaml
finding_id: F-APP-01
control_id: SB-APP-01
expected: "Tenant A cannot read tenant B reports"
observed: "Authorized negative test returned a tenant B report"
environment: production-like-lab
severity: high
risk_rationale: "Cross-tenant disclosure of grades"
finding_owner: application-service-owner
assignees: [backend-engineering, qa-security-testing]
root_cause_status: under-investigation
containment: "Restrict report export route under approved change"
permanent_fix: "Server-side tenant/resource authorization"
acceptance:
  - "Cross-tenant negative tests deny access"
  - "Same-tenant unauthorized report access denied"
  - "Authorized positive tests remain functional"
  - "Export audit events contain attributable metadata"
retest:
  validator: security-assurance
  status: PENDING
  evidence_refs: []
risk:
  risk_owner: learning-data-business-risk-owner
  exception_id: null
history:
  - action: finding-verified
    at_utc: "2026-11-28T05:20:00Z"
```

This sample intentionally leaves `root_cause_status` as `under-investigation` and `retest.status` as `PENDING`; do not assume it is fixed or successfully retested.

### Never Alter Detection Date When Reassigning Owners

A finding may pass through multiple assignees and multiple failed retests. Retain `first_seen_at`, `verified_at`, `owner_history`, `due_date_changes`, and `retest_history` so exposure duration is never hidden.

## 28. Hands-on Step H — Handling Exceptions and Residual Risk

An exception should apply only when **actual policies and obligations allow it**, under proper authority. Not every hard-stop (such as confirmed cross-tenant data leakage) can be waived for release.

### Minimum Exception Fields

| Field | Meaning |
|---|---|
| `exception_id` and `finding_id` | Specific proposed deviation |
| `control_id` / `requirement_version` | Original condition |
| `scope` | Service/asset/tenant/environment, risk path |
| `risk_rationale` / `residual_risk` | Impact model and assumptions |
| `compensating_controls` | Tested measures and evidence |
| `risk_owner` / `approver` | Authorized person and audit trail |
| `approved_at` / `expires_at` | Validity window, no silent extension |
| `conditions` | Mandatory limits and revocation triggers |
| `remediation_owner` / `target_due_at` | Path to permanent fix |
| `next_review_due_at` | Reassessment schedule |
| `measured_result` | PASS/FAIL/INCONCLUSIVE independent of approval |

### A Safer Exception Example for Discussion

Suppose staging lacks the new audit aggregation mechanism. Provided **no real data exists, no privileged production access exists, test scope is clear**, and policy permits, a risk owner might consider an exception **for staging only** while deploying the new collector.

This **never authorizes** dropping production logs or accepting data exposure. The record must check staging isolation and expire before enabling the feature in production.

**Two separate decisions:** "control FAIL yet risk accepted in scope" and "control PASS after remediation" are distinct conclusions that must stay separate.

## 29. Hands-on Step I — Evaluating the Baseline via CI/CD and Policy-as-Code

A written baseline should clarify **what can be measured automatically** and **what requires human/independent validation**.

| Control group | Suitable automation | Human/behavioral check |
|---|---|---|
| IAM/config | IAM policy queries, policy-as-code, inventory reconciliation | Privileged negative access tests, exception reviews |
| API/authz | Contract/regression test suites, build gates | Threat-model deltas, cross-tenant abuse cases |
| Network | IaC plan rules, exposure inventory | Effective path tests and approved exceptions |
| Data/key | Encryption config and grants checks | KMS recovery readiness, data/retention assessments |
| Secrets | Secret scanning, protected repo workflows | Credential leak response/rotation |
| Supply chain | SBOM/SCA, provenance/signature verifiers | Vulnerability triage/reachability and risk decisions |
| Logging | Collector health/synthetic event monitors | End-to-end source-to-SIEM assurance |
| Resilience | Backup job/restore workflow evidence extraction | Business continuity exercises, integrity verification |
| Governance | Finding owner/expiry checks | Risk approvals and independent closure |

### Evaluation and Decision Flow

```mermaid
flowchart TD
 A["Baseline v1 + approved applicability"] --> B["Collect authoritative inventory"]
 B --> C["Run required checks + manual evidence"]
 C --> D["Qualify evidence and population"]
 D --> E{"Any verified nonwaivable blocker?"}
 E -->|"Yes"| F["NO GO / containment + finding"]
 E -->|"No"| G{"Required evidence missing?"}
 G -->|"Yes"| H["HOLD / INCONCLUSIVE + collect"]
 G -->|"No"| I{"Other required FAIL?"}
 I -->|"Yes"| J["Remediate or authorized scoped exception"]
 J --> K["Retest + decision review"]
 I -->|"No"| L["Authorized GO for exact release/target"]
 K --> L
 L --> M["Post-deploy monitoring + drift"]
 M --> B
```

This diagram shows **conceptual logic**. Never assume a valid exception equals automatic GO: policy must permit it, conditions/approvals must be verified, and no hard stops may remain. When both nonwaivable FAILs and unknowns exist, report **NO GO with evidence gaps**, rather than just HOLD to obscure blockers.

### Tests for the Baseline Evaluator

- Missing required check → INCONCLUSIVE, not PASS.
- Scan yields 0 findings because job skipped → INCONCLUSIVE.
- One hard-stop FAIL alongside 19 PASSES → cannot average into GO.
- Wrong-tenant or expired exception → not applied.
- Reviewer edits threshold without approval → reject invalid policy version.
- Artifact digest changes post-scan → invalidate evidence tied to old digest.
- Control marked N/A while capability exists → reject N/A.
- Change opens Internet-facing API → trigger threat-model review and retest.
- Model/tests pass staging while targeting production → do not inherit PASS.
- Post-deploy drift → trigger reassessment/finding even if pre-release gate gave GO.

## 30. Hands-on Step J — Control-Level Evaluation Pseudocode

```text
evaluate_baseline(baseline, inventory, evidence_set, assessment_time):
    require_approved_baseline_version(baseline)
    require_authoritative_inventory_and_scope(inventory)
    results = []

    for control in baseline.controls:
        population = resolve_applicable_assets(control, inventory)

        if population.is_unverifiable:
            results.add(INCONCLUSIVE with scope_evidence_gap)
            continue

        if population.empty:
            if applicability_is_verified_and_authorized(control, inventory):
                results.add(NOT_APPLICABLE with rationale)
            else:
                results.add(INCONCLUSIVE with applicability_gap)
            continue

        collected = collect_evidence_for_control(control, population)
        quality = qualify_evidence(collected, population, assessment_time)

        if quality.missing_or_unqualified:
            results.add(INCONCLUSIVE with raw_ref_and_limitations)
            continue

        measured = compare_with_explicit_acceptance_criteria(control, collected)

        if measured.has_verified_failure:
            results.add(FAIL with finding_candidate_and_evidence)
        elif measured.all_required_checks_pass:
            results.add(PASS with full_scope_and_evidence)
        else:
            results.add(INCONCLUSIVE with unresolved_checks)

    return results_with_population_denominators_and_provenance

decide_release(results, policy, candidate):
    if results.any_verified_nonwaivable_hard_stop:
        return NO_GO with blockers_and_unknowns

    if results.any_required_unknown:
        return HOLD with missing_evidence

    if results.any_unresolved_required_failure:
        decisions = verify_scoped_authorized_nonexpired_exceptions(results)
        if not decisions.cover_every_eligible_failure:
            return NO_GO with unresolved_failures

        if not verify_exception_conditions_and_release_authority():
            return HOLD with approval_gaps

        if policy.permits_conditional_go:
            return CONDITIONAL_GO with scope_limits_and_monitoring
        return NO_GO with policy_reason

    if not verify_release_authority_and_artifact_target_match(candidate):
        return HOLD with governance_or_identity_gap

    return GO with baseline_version_and_evidence_manifest
```

**Educational pseudocode**; contains no real cloud or CI provider APIs. Real implementations must define exact semantics per `acceptance_criteria` and combined FAIL plus missing-evidence cases. Never use a single `all_scans_green` boolean in place of evaluating individual security claims.

## 31. Hands-on Step K — Test-to-Evidence Mapping Table

Learners must complete a matrix usable as a **verification plan**:

| Control | Test ID | Artifact/source | How it PASSES | Evidence limitation to note |
|---|---|---|---|---|
| SB-IAM-01 | TEST-ADMIN-MFA | Role inventory + effective IdP + login test | No bypass across all in-scope admin paths | Untested legacy/break-glass paths |
| SB-IAM-04 | TEST-WORKLOAD-PERMISSIONS | Effective IAM policy | No privileges beyond approved scope | Role inheritance/resource policies |
| SB-APP-01 | TEST-TENANT-ISOLATION | API negative test reports | Cross-tenant/class access denied | Download/presigned URLs uncovered |
| SB-NET-01 | TEST-NETWORK-EXPOSURE | Live routing/ACL | No paths outside approved topology | Secondary region/ingress unchecked |
| SB-DAT-01 | TEST-ENCRYPTION-KEY-ACCESS | Data store config/KMS | Encryption and key rights match profile | Backup/DR key dependency |
| SB-SEC-01 | TEST-SECRET-LEAK | Repo/build scans, secret config | No secret violations in scope and leaks handled | Scanner detection coverage |
| SB-SUP-01 | TEST-ARTIFACT-PROVENANCE | Build attestation + runtime digest | Subject/build source and target match | Mutable tags, multi-arch variants |
| SB-LOG-02 | TEST-SOURCE-TO-SIEM | Synthetic source events + SIEM query | All in-scope sources meet ingest criteria | Permission/collector outages |
| SB-CFG-01 | TEST-CONFIG-DRIFT | Approved IaC vs effective config | No unapproved drift | Out-of-band cloud resources |
| SB-RES-01 | TEST-RESTORE-RPO-RTO | Restore run + watermark | RPO/RTO and integrity met | Failure model or sample dataset |
| SB-GOV-01 | TEST-FINDING-EXCEPTION-GOVERNANCE | Findings/exceptions register | Valid owners, approvals, expiry, retests | Register omits external obligations |

After filling it in, add **test steps, input fixtures, expected output, frequency, reviewer, population source, and storage location**. A summary table alone is insufficient for someone else to rerun tests.

## 32. Evaluating Reports Using Metrics with Explicit Denominators

Take the exact **12 control–asset pairs** from Section 26 as the illustrative set and score verdicts at the **full control level**. Assume the reviewer confirmed the runtime discrepancy in #10 is **unapproved drift**, while #6 only passed the secret scan and cannot yet pass the entire control. Then:

- **1** PASS with sufficient in-scope evidence (#4).
- **6** FAIL with evidence (#2, #3, #7, #9, #10, #12).
- **5** INCONCLUSIVE due to coverage/method gaps (#1, #5, #6, #8, #11).
- Zero N/A in this population.

Metrics:

\[
\text{Evidence-qualified coverage}=\frac{1+6}{12}=\frac{7}{12}\approx58{,}33\%
\]

\[
\text{Verified PASS share of scope}=\frac{1}{12}\approx8{,}33\%
\]

\[
\text{Known FAIL share of scope}=\frac{6}{12}=50\%
\]

\[
\text{Unresolved evidence share}=\frac{5}{12}\approx41{,}67\%
\]

**Note:** these percentages reflect the **12 pairs chosen for the exercise**, not all 31 controls multiplied across every production asset. To report on the entire baseline, establish the complete population, verify all acceptance criteria, and never equate test-level PASS with control-level PASS. When new evidence alters a pair's verdict, update all metrics and preserve the assessment version.

A good dashboard reports separately:

- **Assessment coverage:** required controls/assets versus those evaluated with sufficient evidence.
- **Status distribution:** PASS/FAIL/INCONCLUSIVE/N/A with rationale.
- **High/Critical findings:** open, overdue, owner-accepted, and verified closed.
- **Exception health:** active, expired, scope drift, and condition failures.
- **Evidence freshness:** last check window, invalidated by changes.
- **Control drift:** assets altered relative to approved configs.
- **Time to verified closure:** from finding verified to retest PASS, not PR merge date.

**Never use average PASS rate to conceal a hard-stop FAIL.** A baseline with 30 PASSES and one confirmed cross-tenant data leak can still be **NO GO**.

## 33. Baseline Change Mechanism and History Protection

A security baseline changes when:

- Risk appetite/requirements or applicable contracts change.
- Threat modeling reveals a new trust boundary/attack path.
- The system adds tenants, accounts, regions, data classes, or third parties.
- A new incident, penetration test, audit finding, or failure mode arises.
- A control/test becomes ineffective or an evidence collector changes.
- Platform versions upgrade or providers change shared-responsibility scope.
- Business RPO/RTO or retention objectives change.
- Security policies, cryptographic profiles, or build trust policies are re-approved.

### Baseline Change Control Process

1. Create a change request stating rationale, affected controls, and scope.
2. Diff v1/v2 across fields: statement, applicability, acceptance, required evidence, owner, thresholds.
3. Assess impact on services, automation, existing exceptions, and audit history.
4. Obtain authorized reviews/approvals: control owner, security assurance, business/risk, compliance as needed.
5. Publish version/effective date, update test suites and pipeline policies.
6. Do not carry over old-baseline verdicts to the new version without re-evaluating affected claims.
7. Preserve historical baselines, assessments, findings, risk decisions, and periods lacking sufficient evidence.
8. Emit a change trigger to continuous assurance when the new version takes effect.

**A change relaxing a threshold just to let a release PASS** must be distinguished from a justified baseline revision. Never weaken policy right after a check FAILS to make a dashboard look green.

## 34. Continuous Assurance: Keeping the Baseline Accurate After Initial Acceptance

An approved v1 baseline is only the starting line. Afterwards, measure **effective control state** against expected state and manage drift by risk.

```mermaid
flowchart LR
  A["Approved baseline + risk"] --> B["Applicable asset inventory"]
  B --> C["Continuous / triggered checks"]
  C --> D["PASS, FAIL, INCONCLUSIVE + evidence"]
  D --> E["Finding, exception, owner"]
  E --> F["Fix + behavioral retest"]
  F --> G["Update IaC, test, rule, runbook"]
  G --> C
```

### Appropriate Triggers

| Trigger | Controls to re-evaluate |
|---|---|
| New admin/user privilege | IAM-01/02/03, LOG-01 |
| New workload identity | IAM-04, DAT-02, SEC-02 |
| New public endpoint | NET-01/02, APP-01/04, LOG-01 |
| New cloud account/tenant | Inventory, LOG-02/03, CFG-01 |
| CI/CD workflow change | SUP-01/03, SEC-01/02 |
| New data export/vendor | APP-02, DAT-03, GOV-01, third-party review |
| KMS/DR change | DAT-01/04, RES-01 |
| New CVE in runtime dependency | SUP-02, threat/risk assessment |
| Control failure or incident | Related controls, risk/IR process |
| Approved exception expiry | GOV-01, affected failing control |
| Baseline or requirement version change | All affected controls/tests/assurance cases |

**Do not call the whole system PASS because yesterday's snapshot was green** if today's change invalidated old evidence.

## 35. Case Walkthrough: A New API Release Blocked by the Baseline

A LearnHub release adds endpoint `POST /reports/export` and a file-generating worker job. During assessment:

- `SB-SUP-01`: source/provenance and digest match.
- `SB-SEC-01`: secret scan within scope finds no issues.
- `SB-APP-01`: negative test confirms a tenant A student can download a tenant B report.
- `SB-LOG-02`: SIEM does not yet collect events from the new worker.
- `SB-RES-01`: backup metadata exists, no restore test since the KMS change.
- `SB-CHG-01`: change authority has not approved go-live.

### Decision to Make

**NO GO** in this fictional scenario because `SB-APP-01` **FAILED** a hard stop on cross-tenant confidentiality. Evidence gaps in logging/recovery and missing change approval must also be recorded—not marked PASS.

### Auditable Fix Plan

| Action | Owner | Evidence/acceptance |
|---|---|---|
| Block or restrict export path per change/IR process | Application/release | Containment record and deployment authority |
| Fix server-side tenant/resource authz | Backend | Positive and cross-tenant negative tests |
| Restrict worker grants | Platform | Effective IAM and denied unauthorized read tests |
| Onboard worker audit source | Logging/SOC | Synthetic source-to-SIEM event correlation |
| Test KMS/restore path | SRE/DBA | Restore run and data consistency/RPO/RTO |
| Rebuild artifact | DevSecOps | New digest, provenance, and appropriate scan results |
| Re-request release review | Release owner/authority | Gate evaluation and approvals |
| Add regression guard | Application assurance | Required CI test, verified failure fixture |

**Update release status only after sufficient evidence exists.** Merged PRs or "fixed" changelogs are insufficient for `CLOSED_VERIFIED`.

## 36. Hands-on Grading Rubric

Scored out of **100 points** with transparent criteria:

| Criterion | Max points | Passing criteria |
|---|---:|---|
| **Scope, architecture, inventory** | 15 | Clear data flows, assets, trust boundaries, data classes, owners, and exclusions |
| **Risk and requirement traceability** | 15 | Logical threat scenarios, security objectives, and requirement sources/versions |
| **Control statement quality** | 20 | Control ID, applicability, expected state, measurable, unambiguous |
| **Test plan and evidence** | 20 | Test cases, negative tests, population, raw refs, accurate PASS/FAIL/INCONCLUSIVE |
| **Governance and exceptions** | 10 | RACI, findings, risk acceptance under proper authority, expiry/retest |
| **YAML/version and release integration** | 10 | Consistent schema, policy/versioning, CI/runtime binding, drift triggers |
| **Assessment and scoped conclusions** | 10 | Metrics with accurate denominators, known FAILs, unknowns, next actions |
| **Total** | **100** | Work can be re-verified and defended |

### Criteria Requiring Revision Before Passing

Even with a high total score, require rework if:

- Practice occurs on unauthorized systems or leaks real secrets/PII.
- Baseline is declared **compliant** while a verified hard-stop FAIL exists.
- `INCONCLUSIVE` is converted to PASS or N/A simply because a scanner erred.
- Critical controls lack owners, sources, acceptance criteria, or evidence.
- NIST/ISO/CIS compliance is claimed without proper version/scope mapping and corresponding assessment processes.
- Exception/renewal decisions are auto-granted to unauthorized roles.
- Measured state is conflated with risk decisions.
- History is not preserved when editing the baseline or findings.

**These criteria are a lesson rubric**, not an official certification.

## 37. Suggested Session-by-Session Project Schedule

| Session | Objective | Output |
|---|---|---|
| **Session 1 – Discovery** | Understand business risk, architecture, assets, data flows | D1 and assumption register |
| **Session 2 – Control design** | Select requirements, write normative statements, map to assets | Draft D2/D4 |
| **Session 3 – Machine-readable** | Translate catalog to YAML, review schema/owners | Draft D3 |
| **Session 4 – Verification** | Write test specs, evidence manifest, run fictional scenarios | D5/D6 |
| **Session 5 – Assessment** | Score PASS/FAIL/INCONCLUSIVE, open findings, evaluate scope | D7/D8 |
| **Session 6 – Governance** | Integrate release gates, exception workflows, and continuous triggers | D9 |
| **Session 7 – Review** | Peer review, falsification checks, fix errors, present scoped conclusion | D10 and v1 dossier |

This is a **suggested exercise schedule**, not a mandatory time commitment or workload guarantee. For teams, assign roles: architect, developer, SRE, assessor, risk owner, and auditor.

## 38. Cross-Testing and Peer-Reviewing the Baseline

A baseline should be reviewed with questions intentionally hunting for ambiguity:

1. Would an independent reader identify the exact same control population?
2. Does each control have clear **falsification conditions**?
3. If a scanner returns 0 findings without running, does the evaluator report INCONCLUSIVE?
4. When N/A is used, is there evidence proving the applicability predicate?
5. If a release artifact digest changes, is linked evidence invalidated?
6. If an admin has a legacy path bypassing MFA, is the verdict accurately FAIL?
7. If 1/20 SIEM sources aren't onboarded, do the denominator and conclusion show it?
8. If backup SUCCEEDS yet restore FAILS, are operations and recoverability kept distinct?
9. If a vendor does not supply operating effectiveness evidence, are limitations noted?
10. If an exception expires, does the baseline keep measuring FAIL?
11. If the model changes, are prior assessments and control versions preserved?
12. If the baseline author also implements the control, is independent review applied where risk demands?
13. If legal or contractual requirements prohibit exceptions, does the decision flow enforce a hard stop?
14. If a verified authorization leak exists, can 29 other PASSES let the release GO?
15. Post-remediation, are regression tests or config guards in place to curb recurrence?

Saying "checked" is insufficient; peer reviewers need **supporting artifacts, scope, methods, and evidence**.

## 39. Common Mistakes When Writing a Security Baseline

| Anti-pattern | Why it is wrong | Fix |
|---|---|---|
| **Copying checklists from frameworks** | Unclear applicability to the system | Define risks, scope, version, and mapping |
| **Writing vague "secure by default"** | Unmeasurable | Write normative assertions and acceptance tests |
| **Bundling 10 requirements into one control** | Hard to pinpoint where FAIL occurred | Split assertions into independent checks |
| **No authoritative inventory** | Missing denominator | Asset, tenant, role, and dependency source inventories |
| **Treating screenshots as sufficient evidence** | Hides effective behavior/scope | Runtime configs, negative tests, and logs |
| **Treating tool runs as PASS** | Scanners can time out or skip targets | Evidence quality gate + INCONCLUSIVE |
| **Treating 0 CVEs as absolute safety** | Scope/tool and business logic have limits | Combine SCA with threat model, authz, runtime |
| **Requiring MFA on service accounts** | Wrong identity model | Separate human MFA vs workload identity rules |
| **Ignoring key grants in encryption checks** | Ciphertext exists with wrong access/recovery | KMS scope, authorized decrypt/restore |
| **Claiming RPO met from green backup jobs** | Recovery point unproven | Restore + watermark + consistency |
| **Marking N/A due to missing read access** | Hides evidence gap | INCONCLUSIVE and collection remediation |
| **Risk accepted turned into control PASS** | Distorts measured state | Separate risk decision |
| **Auto-renewing exceptions** | Violates duration/authority | Reassess and obtain new approval per policy |
| **Baseline only in unversioned Word/PDF** | Unclear which requirements applied to a release | Versioning and change/approval history |
| **Loosening thresholds for green pipelines** | Policy laundering | Protected baseline review/approval |
| **Assessing only staging** | Wrong scope for production | Runtime/environment binding |
| **Deleting findings on PR merge** | Untested | Verified closure and risk-based independence |
| **No monitoring/triggers** | Baseline goes stale post-deploy | Drift detection + event-driven reassessment |
| **Putting secrets into evidence manifests** | Creates new risk | Artifact IDs, RBAC, redaction |
| **Ignoring legal/compliance constraints** | Over-reaching exceptions | Applicability and authority matrix |

## 40. Final Assignment: Write Baseline v1 for a New Variant

Suppose LearnHub plans to add a feature where **teachers integrate a partner grading system**. Student submissions go out via API, the partner returns grades, and a worker imports them. The feature involves service-to-service authentication, queues, webhooks, and audit trails.

Execute the following:

1. Add `VENDOR-GRADE` and new data flows to the DFD.
2. Identify new data classifications, trust boundaries, and threat scenarios.
3. Write at least **eight new or modified controls**, which must cover:
   - Webhook signature/token validation and replay protection.
   - Scoping workload credentials and access to reports.
   - Data minimization for payloads sent to the vendor.
   - Object/tenant-level authorization for returned results.
   - End-to-end audit/monitoring for grade imports.
   - Integrity/idempotency for grade writes.
   - Vendor/shared-responsibility assurance and exit paths.
   - Error handling and safe retries.
4. Each control must specify ID, owner, applicability, expected state, test ID, acceptance criteria, evidence method, and review triggers.
5. Write at least **two negative tests** and one end-to-end test proving behavior.
6. Reconcile against the `source-of-truth` for tenants, students, and reports; avoid taking SIEM/queue observed record counts as the population.
7. Update YAML version from 1.0 per defined versioning rules, recording diff and approval.
8. Simulate a fake failure: a tenant A webhook writes grades for a tenant B student; score the control result and risk.
9. Create a finding with owner, containment, permanent fix, acceptance, and retest.
10. Create a fictional risk decision for a **non-hard deviation** if policy permits; distinguish it from the verified F-AUTHZ finding.
11. Propose release gates/hard stops, canary monitors, and a rollback/forward-fix plan.
12. Write an assurance conclusion stating clearly **what is proven, what is unknown, and next actions**.

### Short Conclusion Template

> *LearnHub Baseline v1.0 covers the defined control groups in production. The sample assessment yielded findings on authorization, workload privileges, and artifact integrity; some recovery/logging controls lack sufficient-quality evidence. Consequently, the security baseline is not fully satisfied and the associated release does not qualify for GO. Responsible teams must remediate findings, complete evidence collection, and supply properly scoped retests. Risk decisions must be stored separately from measured results.*

This template illustrates honest phrasing only; learners must substitute **actual substantiated results from their own submissions**.

## 41. D1–D10 Acceptance Checklist

Before submitting, check:

- **D1 – Context:** Business objectives, service tiers, risk register, threat scenarios, trust boundaries, and data classifications are clear.
- **D2 – Control catalog:** Each control has ID, statement, scope, expected behavior, owner, source/version, and risk rationale.
- **D3 – YAML:** Includes version, policy metadata, applicability, controls, test IDs, governance, and no secrets.
- **D4 – Applicability:** Asset/tenant/environment population is complete, N/A is justified, unknowns are preserved.
- **D5 – Tests:** Positive/negative/end-to-end tests, acceptance criteria, methods, authorized scope, and failure handling.
- **D6 – Evidence:** Raw refs, collector/source, timestamps, quality, manifest, limitations, and reviewer.
- **D7 – Assessment:** PASS/FAIL/INCONCLUSIVE/N/A, explicit denominators, key findings, no fabricated PASS.
- **D8 – Risk/action:** Finding owners, remediation, deadlines, exception conditions/expiry, and retests.
- **D9 – Continuity:** Baseline reviews, CI/CD policies, effective configs, drift monitoring, and change triggers.
- **D10 – Conclusion:** Tested scope, realistic assurance level, unknowns, blockers, and next actions.
- **Governance:** Never conflate baseline compliance, security assurance, and certification.
- **Safety:** No real data or unauthorized testing; sensitive evidence access-controlled.
- **Audit trail:** Never overwrite prior assessments/approvals.
- **Handoff:** Another person can use control IDs, test specs, and evidence refs to re-verify.

## 42. Summary: A Trustworthy Baseline Connects Reality and Evidence

Writing a security baseline is not naming a checklist and assuming the system is safe. It is the work of **turning objectives and risks into measurable conditions with accountable owners, exact scope, and evidence backing conclusions**.

A strong project outcome establishes a clear chain:

**Business/security objective → threat/risk → requirement → baseline control → applicable assets → test → evidence → measured result → finding/exception → remediation/retest → continuous assurance.**

A genuinely useful baseline operates **pre-release**, **in production**, **during audits**, and **after architectural changes**. It tells the organization what passes, what fails, what remains unknown, and who must act—forming the foundation for evidence-based security assurance rather than mere assertions.
