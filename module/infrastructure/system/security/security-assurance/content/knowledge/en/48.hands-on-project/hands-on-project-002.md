# Hands-on Project: Building an Evidence-Backed Control Framework for a Digital System

A **control framework** is a structured system for translating **security objectives, requirements, risks, and obligations** into **security controls with defined owners, scope, implementation, verification criteria, evidence, and monitoring mechanisms**. A checklist saying "enable MFA", "encrypt data", or "ran vulnerability scan" is not yet a control framework capable of security assurance, because it does not specify what condition must be met, where, who is accountable, and whether the evidence is trustworthy.

This lesson belongs to the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to establish an **evidence-based** way of assessing whether a system meets security objectives—from risk analysis, security requirements, and controls to testing, auditing, finding remediation, and continuous assurance in development/operations. Accordingly, this project requires learners to **actually design and verify a miniature framework** rather than merely summarizing definitions or copying checklists from standards.

The project uses **an entirely fictional enterprise and system**. All control IDs, assets, dates, test results, KPIs, and figures are educational data; they cannot be used as evidence for any real system. Reference frameworks such as NIST CSF, ISO/IEC 27001/27002, CIS Controls, and OWASP ASVS are used solely at the **level of guiding categorization and verifiable mapping**, and must never be used to claim certification or full coverage merely because their names appear in a mapping table.

> **Main brief:** Acting as a Security Assurance Engineer, build a **minimum viable control framework** for a fictional ordering–payment service platform with full traceability: **risk → requirement → control → assertion → test → evidence → verdict → finding/remediation → reporting**. The final deliverable must allow an independent assessor to reproduce or reasonably verify the key conclusions.

## 1. Learning Outcomes and Competencies to Demonstrate

After this project, learners must be able to:

1. Define **system scope, assets, data, trust boundaries, dependencies, and business objectives**.
2. Analyze risks via threat scenarios and business impact, avoiding intuition-driven control design.
3. Translate policy/security requirements into **control objectives** and **testable assertions**.
4. Build a control library with taxonomy, stable IDs, owners, applicability, implementation, tests, evidence, status, and review triggers.
5. Establish a **minimum baseline** for IAM, data protection, application, infrastructure, software supply chain, logging/detection, incident response, backup/DR, and third-party security.
6. Distinguish **control design, implementation, effective state, and operating effectiveness**, evidence at each layer, and scoped conclusions.
7. Design positive/negative tests, populations, sampling, frequency, and evidence quality rules.
8. Integrate the framework into CI/CD, IaC, change/release, operations, and audit workflows.
9. Organize ownership/RACI, separation of duties, and time-bound risk-based exceptions.
10. Create a gap/finding register, prioritize remediation, perform retests, and achieve verified closure.
11. Measure verified control coverage, evidence freshness, and exceptions using KPIs with independent denominators.
12. Present an **assurance case** and executive report reflecting PASS, FAIL, INCONCLUSIVE, and NOT_TESTED.

**Key distinction:** building a control framework is not "copying 100 controls to look complete"; the objective is **a minimal set of controls that are relevant, non-redundant, operable, and verifiable**. Expanding to broader domains happens only after the traceability foundation works.

## 2. Fictional Project Scenario: The OrderFlow Platform

### 2.1. Organizational Context

The fictional company **OrderFlow** provides an ordering and payment application for multiple merchants. The platform processes orders, customer contact details, shipping addresses, and **transaction reference tokens** from a payment provider. Assume the system **does not store full card numbers or CVV**; learners must still evaluate actual payment/privacy obligations before declaring compliance scope.

Assumed business objectives:

- Customers see only their own orders; merchants see only data within their assigned tenant.
- Orders and payment states must be **accurate, without duplication or unauthorized deletion**.
- Critical APIs must meet approved availability and recoverability targets.
- Privileged actions and sensitive data changes have sufficient logs for investigation.
- CI/CD must not deploy unauthorized artifacts or policies violating the baseline.
- Vendor, cloud, and recovery dependencies are governed responsibly.
- Non-compliant control decisions must have an owner, valid risk acceptance, and remediation deadline.

### 2.2. Boundaries and Assumptions

The learning project assumes **two environments: production and pre-production**, one cloud provider, one primary Kubernetes cluster, one isolated recovery region, and one payment processor. No real cloud deployment is required; the framework can be demonstrated using **synthetic data, a test harness, simulated configs, evidence samples, and annotated drill results**.

Do not use real secrets or real customer data. Do not scan, exploit, penetration test, or probe permissions on systems you do not own or lack authorization for. For high-risk activities such as fault injection, restores, IAM changes, or network changes, use a **bounded sandbox** and approved procedures.

### 2.3. Initial Asset Catalog

| Asset ID | Component | Data/privileges | Environment | Fictional owner |
|---|---|---|---|---|
| **AS-01** | Public API Gateway | Internet ingress, access tokens | Production | Platform Team |
| **AS-02** | Order API | Orders, tenant identifiers, authz | Production | Order Team |
| **AS-03** | Payment Worker | Payment tokens/references, queue processing | Production | Payment Team |
| **AS-04** | Managed Database | Orders, customer contacts, payment status | Production | Data Platform |
| **AS-05** | Message Broker | Order/payment events, DLQ | Production | Platform Team |
| **AS-06** | IdP and IAM | Users, roles, privileged identities | Shared | Identity Team |
| **AS-07** | KMS/Secrets Manager | Encryption keys, service secrets | Shared | Security Platform |
| **AS-08** | Kubernetes/Container Registry | Image digests, service accounts, policies | Production | Platform Team |
| **AS-09** | CI/CD Pipeline | Build credentials, artifact promotion | Shared | Developer Platform |
| **AS-10** | Central SIEM/Logging | Security/audit events, alert routes | Shared | SOC |
| **AS-11** | Backup/DR Environment | Encrypted backups, recovery IAM, restore | Recovery | Resilience Team |
| **AS-12** | Payment Provider | Payment processing API/webhooks | External | Vendor Owner |
| **AS-13** | Admin Portal | Privileged support operations | Production | Operations |
| **AS-14** | Infrastructure-as-Code repository | Cloud/IAM/network desired state | Shared | Platform Team |

This catalog is **not the full population**. Learners must actively check for omissions such as batch jobs, third-party support accounts, DNS/certificates, staging data, local admins, recovery keys, and logging sources.

### 2.4. Architecture Diagram and Trust Boundaries

~~~mermaid
flowchart LR
    U["Customer / Merchant"] --> EDGE["AS-01 API Gateway"]
    EDGE --> ORDER["AS-02 Order API"]
    ORDER --> DB["AS-04 Database"]
    ORDER --> BUS["AS-05 Message Broker"]
    BUS --> PAY["AS-03 Payment Worker"]
    PAY --> PSP["AS-12 Payment Provider"]
    IDP["AS-06 IdP/IAM"] --> ORDER
    IDP --> ADMIN["AS-13 Admin Portal"]
    KMS["AS-07 KMS/Secrets"] --> DB
    KMS --> PAY
    CI["AS-09 CI/CD"] --> K8S["AS-08 K8s/Registry"]
    K8S --> ORDER
    K8S --> PAY
    ORDER --> SIEM["AS-10 SIEM"]
    ADMIN --> SIEM
    DB --> BACKUP["AS-11 Backup/DR"]
    KMS --> BACKUP
~~~

The diagram is prompt data, **not evidence that networks/permissions are actually isolated**. Learners should mark trust boundaries: Internet→Gateway, user/tenant→API, workload→DB/KMS, CI→runtime, production→recovery, and customer→vendor.

### 2.5. Preliminary Business Impact Analysis

| Business service | Fictional criticality | Primary impact | Fictional recovery objective |
|---|---|---|---|
| Order placement | High | Transaction loss, wrong-tenant access | RTO 2 hours, RPO 15 minutes |
| Payment confirmation | Critical | Wrong amount, duplicate charge, outage | RTO 1 hour, RPO 5 minutes |
| Admin support | High | Privilege misuse, data corruption | RTO 4 hours, log required |
| Audit/detection | High | Loss of observability/forensics | Required event classes not silently dropped |
| Export/reporting | Medium | Data disclosure, aggregation errors | May pause under approved degraded mode |

All targets are **learning assumptions**. In a real system, BIA and risk owners must approve them; RTO/RPO cannot be inferred solely from a technical table.

## 3. Initial Dossier and Available Observations

You receive 12 initial observations from the fictional team:

| Finding ID | Observation | Situational evidence | Cannot yet conclude |
|---|---|---|---|
| **F-01** | A local admin path bypasses SSO/MFA | Controlled login test for test principal | Are there other access paths? |
| **F-02** | Payment Worker role has wildcard read on secrets | IAM policy export | Full effective grant and blast radius? |
| **F-03** | Object authorization is only happy-path tested | Test suite inventory | Whether a real cross-tenant vulnerability exists |
| **F-04** | A DB backup job reports SUCCESS | Job log | Whether restore, KMS decrypt, and RTO/RPO succeed |
| **F-05** | Admin portal audit event is missing the actor field | Sample SIEM event | Other event classes/periods |
| **F-06** | Container image uses a mutable tag | Deployment manifest | Running digest and provenance |
| **F-07** | A new cloud account is missing from scan inventory | Asset diff | Whether controls in that account pass |
| **F-08** | Vendor support token has no expiry | Access grant | Effective privileges, offboarding, monitoring |
| **F-09** | A critical detection rule is suppressed | Rule config export | False negatives and bypass impact |
| **F-10** | Recovery account shares a KMS key | Key policy diff | Least privilege, decrypt test |
| **F-11** | Pipeline has an emergency override without recording decision ID | Workflow config | Whether any artifact used the override |
| **F-12** | Network allowlist policy was changed via console | Cloud audit event | IaC drift and effective ingress |

**Assessment principle:** An observation like "no negative authz test exists" is an **evidence gap / NOT_TESTED**, not proof the application currently has a cross-tenant vulnerability. A backup SUCCESS does not prove restore readiness. A config export containing a wildcard does not prove abuse has occurred.

## 4. Project Deliverables

You do not need to create 12 physical files in this lesson; these are the **logical artifacts learners should prepare**, which can be presented within their workspace/portfolio:

| Artifact ID | Artifact name | Minimum requirements for evaluation |
|---|---|---|
| **D-01** | Scope & asset register | In-scope/out-of-scope, owners, data classification, dependencies |
| **D-02** | Risk & threat register | Scenarios, affected assets, likelihood/impact rationale, owner |
| **D-03** | Requirements & obligations register | Objectives, requirement IDs, sources, applicability, version |
| **D-04** | Control library | Stable control IDs, objectives, statements, ownership, scope |
| **D-05** | Requirement–risk–control mapping | Bidirectional traceability and gap detection |
| **D-06** | Control assurance test catalog | Assertions, methods, expected results, negative tests, sampling |
| **D-07** | Evidence register | Evidence ID, source, collection time, scope, integrity, limitations |
| **D-08** | Evaluation matrix | PASS/FAIL/INCONCLUSIVE/NOT_TESTED/NOT_APPLICABLE per unit |
| **D-09** | Findings & remediation backlog | Condition, risk, owner, priority, deadline, retest, and closure |
| **D-10** | Exceptions & risk decisions | Approved scope, reason, compensating controls, expiry, triggers |
| **D-11** | KPI & assurance report | Independent denominator, verified coverage, gaps, trends, critical decisions |
| **D-12** | Governance & change integration | RACI, control lifecycle, review cadence, CI/CD/DR triggers |

**Core completion criterion:** an assessor can pick any critical control and trace back **why it is needed**, **where it applies**, **how it is tested**, **current evidence**, **verdict**, and **action upon failure**.

## 5. Phased Implementation Plan

The project suggests **six phases**, without requiring fixed calendar days. Learners can complete it on fictional data before integrating real tools.

| Phase | Tasks | Deliverables | Exit criteria |
|---|---|---|---|
| **P1 — Context** | Scope, asset/data/service owners, trust boundaries, BIA | D-01 | No critical services from the prompt omitted |
| **P2 — Risks & requirements** | Threat modeling, risk register, obligations, applicability | D-02, D-03 | Every high-risk scenario has a requirement |
| **P3 — Control design** | Taxonomy, controls, ownership, traceability | D-04, D-05, D-12 | Critical risks have control decisions and owners |
| **P4 — Assurance design** | Assertions, tests, evidence contracts, and sampling | D-06, D-07 | Every critical control has a verification method |
| **P5 — Evaluate & remediate** | Run simulated tests, verdicts, findings, exceptions | D-08, D-09, D-10 | Never mark PASS without evidence |
| **P6 — Report & improve** | KPIs, assurance case, demo, governance review | D-11, updated D-12 | Report states PASS, FAIL, unknowns, and next actions |

### 5.1. Role Assignment in a Practice Team

In a team of 4–6 learners, assign roles: **business/risk owner**, **security framework designer**, **engineering/control owner**, **assessor/test lead**, **GRC/evidence coordinator**, and **SOC/DR reviewer**. Organize peer reviews so the person writing a control cannot self-assign PASS when a test requires independent assessment.

If working individually, simulate the roles using a **decision log and review checklist**, and explicitly note the limitation of lacking an actual independent assessor.

### 5.2. Progress Governance Rules

- Record every assumption and data source; do not fabricate evidence.
- Version all registers and control changes.
- Never mark an untested requirement as PASS.
- When scope changes, update risks/mappings/tests before claiming coverage.
- Retain historical FAIL results even after a retest PASS.
- Learners may create **synthetic** evidence, provided it is clearly labeled.
- Conclusions apply strictly to the scope of the simulated environment examined.

## 6. Distinguishing Control Frameworks from Checklists, Policies, and Standards

| Component | Definition | Example | What is missing if used alone |
|---|---|---|---|
| **Security objective** | Desired protection outcome | No cross-tenant order access | Does not define what to do or how to prove it |
| **Policy** | Governing rule to enforce | All production admin paths require MFA | Does not verify actual login paths |
| **Standard/baseline** | Minimum technical requirement | Workloads do not hold excessive privileges | Lacks assets/tests/evidence |
| **Control** | Organizational/technical safeguard implementing an objective | Enforce object-level authz at the API | Does not prove it works |
| **Procedure/runbook** | Consistent execution steps | Role provisioning, key rotation, alert handling | May not execute properly |
| **Control assertion** | Measurable, scoped condition | Support role cannot view another tenant | Requires test/evidence |
| **Test method** | How an assertion is verified | Negative authz calls using test identities | One test may lack coverage |
| **Evidence** | Result/artifact with provenance | Authz test log, effective IAM export | Must evaluate sufficiency/freshness |
| **Assurance verdict** | Conclusion on an assertion within scope | PASS_WITH_SCOPE, FAIL, INCONCLUSIVE | Cannot prove anything outside scope |
| **Control framework** | Full lifecycle, relationships, and governance | Library + mapping + tests + evidence + owner + remediation | Must be operated and maintained |

### 6.1. Using Reference Frameworks Properly

Common frameworks can be referenced at the **objective and control-group level**:

- **NIST Cybersecurity Framework:** organizational-level cybersecurity outcome governance framework, aiding in defining objectives and current state.
- **ISO/IEC 27001/27002:** reference for information security management and control catalog; formal mapping requires specifying exact version, scope, and applicability.
- **CIS Controls:** catalog of technical/administrative safeguards for building operational baselines.
- **OWASP ASVS:** reference for application/web API security verification requirements.
- **Cloud provider shared-responsibility model:** defines what the provider handles versus what the customer must still configure and verify.
- **Internal/contractual requirements:** BIA, data protection, customer commitments, and approved policies.

**Mapping is not certification.** A row tagged "NIST/ISO/CIS" does not prove the organization meets the requirement; it takes the exact version, clause, scope, implementation, and evidence. Do not invent standard clauses, and do not claim PCI/GDPR or other obligations apply without verifying actual applicability.

### 6.2. Choosing the Right Granularity

**Too coarse:** "Protect data"—untestable.

**Too granular:** creating a separate control ID for every checkbox or endpoint—hard to maintain and redundant.

**Appropriate:** a control statement bound to a clear objective/decision, applicable across a population of units; detailed at the level of **assertions/test cases** for each service/identity/data boundary. For example, control AUTHZ-01 is "Enforce object-level tenant isolation" applied to Order API and Admin Portal, with test cases spanning multiple roles and resource paths.

## 7. Defining Scope Boundaries and Applicability

### 7.1. Building In-Scope / Out-of-Scope

**Fictional in-scope:** AS-01 through AS-14, data flows in the diagram, production cloud account, recovery account, admin/privileged paths, build–deploy pipeline, payment vendor integration, and logging.

**Out-of-scope requiring documented rationale:** non-enterprise systems in sandboxes outside the API boundary, learners' personal devices, and vendor internal networks not authorized for assessment. Even when technically out of scope, **external dependencies still generate contractual and shared-responsibility requirements/controls**.

### 7.2. Multi-Dimensional Scoping

| Dimension | Question | Example |
|---|---|---|
| **Business** | Which services are accountable? | Order service, payment settlement |
| **Technical** | Which accounts, clusters, workloads, IAM principals? | Prod K8s, recovery account |
| **Data** | Data classification and lifecycle? | Contacts, order records, payment references |
| **Identity** | Human/workload/vendor/break-glass paths? | Support role, payment worker |
| **Temporal** | Audit window and configuration baseline point? | Review window, deploy version |
| **Control** | Which requirements apply? | MFA only for required privileged paths |
| **Third-party** | What does the vendor handle? | PSP processes payments, merchant still protects API keys |
| **Geographical** | Regions/replication and data obligations? | Primary + recovery regions |
| **Lifecycle** | New/active/retired assets? | Ephemeral pods and background jobs |

### 7.3. P1 Hands-On Task

From AS-01..AS-14, create at least **one asset × data × trust boundary × owner table**, adding at least **5 missing assets or access paths**. Examples to check: local admin, service-to-service auth, backup decrypt, vendor support, new cloud account, DNS/TLS, and dynamic workload inventories.

**Required outcome:** an assessor can verify why a control applies to asset A but not asset B. If data is lacking, record **APPLICABILITY_PENDING**; do not remove the asset from the denominator.

## 8. Risk Modeling and Security Requirements

### 8.1. Scenario-Based Threat Model Instead of Checklists

Ask questions by **assets, entry points, attacker goals, trust boundaries, and impact**:

- Can an authenticated user read another tenant's order?
- If Payment Worker is compromised, can it retrieve all secrets?
- Can an unapproved commit push an image into production?
- Does disabling a logging rule blind the SOC to privileged changes?
- If a backup is encrypted with a new KMS key, can the recovery account decrypt it?
- Can an unexpiring vendor token access data beyond the contract term?
- If the cluster is compromised, can an attacker delete recovery backups too?
- Can an incident stay hidden because an asset is missing from scanner inventory?

### 8.2. Sample Risk Register

| Risk ID | Scenario | Affected assets | Primary impact | Preliminary priority |
|---|---|---|---|---|
| **R-01** | Cross-tenant object access | AS-02, AS-13, AS-04 | Confidentiality | High |
| **R-02** | Excessive workload secret access | AS-03, AS-07 | Confidentiality/integrity | High |
| **R-03** | Privileged path bypasses MFA | AS-06, AS-13 | Privilege compromise | High |
| **R-04** | Untrusted artifact deployment | AS-09, AS-08 | Integrity/supply-chain | High |
| **R-05** | Audit source/parser gap | AS-10, AS-13 | Detection/forensics | High |
| **R-06** | Backup cannot restore/decrypt | AS-11, AS-07, AS-04 | Availability/integrity | Critical for payment |
| **R-07** | Vendor token persists after support | AS-12, AS-03 | Third-party access | High |
| **R-08** | Cloud account outside inventory | AS-14 and cloud scope | Unknown control coverage | Needs validation |
| **R-09** | Network/IaC drift | AS-01, AS-14 | Exposure/trust boundary | High |
| **R-10** | Duplicate/incorrect payment event | AS-03, AS-05, AS-12 | Integrity/business | Critical |
| **R-11** | Vulnerability not remediated | AS-02, AS-08 | Exploit exposure | Context-dependent |
| **R-12** | Security exceptions never expire | AS-06, AS-10, AS-14 | Control governance debt | High |

These are **fictional scenarios**, not a conclusion that a real system is under attack. Preliminary risk ratings must be calibrated with **likelihood evidence, exposure, controls, and BIA**, not just scanner severity.

### 8.3. Risk Scoring Does Not Replace Critical Gates

If risk scoring is used in a workshop, an **Impact 1–5 × Likelihood 1–5** scale can serve as a **discussion tool**, not a true probability or industry algorithm. For instance, R-01 with impact 5 and likelihood 3 yields risk indicator = 15/25 on the self-defined scale. Assumptions and control confidence must be noted.

**Critical gates** must never be masked by averages: active exploitation, confirmed privileged boundary failures, unauthorized access to sensitive data, loss of required logging, or recovery failing objectives must be escalated per policy regardless of overall score.

### 8.4. Security Requirements Register

| Requirement ID | Objective/criterion | Source type | Linked risk |
|---|---|---|---|
| **REQ-IAM-01** | Privileged access must be controlled with MFA on required paths | Internal policy | R-03 |
| **REQ-AUTHZ-01** | Prohibit object access outside assigned tenant/scope | Security requirement | R-01 |
| **REQ-SECRETS-01** | Workloads access only necessary secrets | Least-privilege baseline | R-02 |
| **REQ-BUILD-01** | Only authorized, verifiable artifacts deploy to production | Release policy | R-04 |
| **REQ-LOG-01** | Required security events include actor, action, resource, outcome | Audit objective | R-05 |
| **REQ-DR-01** | Restore meets RTO/RPO and data consistency in approved scenarios | BIA/recovery plan | R-06 |
| **REQ-VENDOR-01** | Vendor access has scope, approval, and expiry | Third-party policy | R-07 |
| **REQ-INV-01** | Critical assets/control population are inventoried | Asset baseline | R-08 |
| **REQ-NET-01** | Public ingress and network changes follow approved baseline | Cloud policy | R-09 |
| **REQ-DATA-01** | No duplicate/lost payment states beyond approved tolerance | Business integrity | R-10 |
| **REQ-VULN-01** | Vulnerabilities triaged by risk and retested after fix | Vulnerability policy | R-11 |
| **REQ-EXC-01** | Exceptions have authority, scope, finite expiry, and review | Risk governance | R-12 |

Each requirement must store **source reference, version, applicability, owner, and testable criterion**. Where applicability data for an external obligation is lacking, mark **NEEDS_APPLICABILITY_REVIEW**; do not assert compliance or non-compliance on your own.

### 8.5. P2 Hands-On Task

Select **three high/critical risk scenarios**, writing each following this structure:

> When [threat actor or failure] crosses [entry point/trust boundary], it can cause [CIA/business impact] to [assets/data]. The required control condition is [requirement], to be verified by [test/evidence].

A good threat scenario never just says "hack the system". It must show **the trust boundary crossed, preconditions, and consequences**.

## 9. Designing Control Taxonomy and Identifiers

### 9.1. ID Naming Principles

A usable structure:

- **GOV-xx:** governance, ownership, policy, exceptions.
- **AST-xx:** asset inventory and control applicability.
- **IAM-xx:** identities, authentication, privilege, credentials.
- **APP-xx:** application/API authorization and logic.
- **DAT-xx:** data protection, encryption, integrity, privacy.
- **INF-xx:** cloud/network/runtime configuration.
- **BLD-xx:** CI/CD, supply chain, artifact trust.
- **LOG-xx:** logging, monitoring, detection.
- **IR-xx:** incident response.
- **RES-xx:** backup/DR, recovery readiness.
- **TPR-xx:** third-party/vendor.
- **VUL-xx:** vulnerability/remediation lifecycle.

Do not embed the environment into the **control definition ID** if the same control applies across multiple assets. Instead, create a **control unit ID** by control × asset × environment or a managed scope predicate. For example, **IAM-01** is the logical control, whereas **CU-IAM-01-AS13-PROD** is an instance to verify.

### 9.2. Control Classification

| Dimension | Suggested values | Meaning |
|---|---|---|
| **Type** | Preventive / Detective / Corrective / Recovery / Governance | Role in the risk scenario |
| **Implementation** | Technical / Process / People / Contract | How it is implemented |
| **Execution** | Automated / Manual / Hybrid | How the control runs |
| **Frequency** | Continuous / Per deploy / Daily / Quarterly / Per incident | When evidence is required |
| **Scope** | Organization / Cloud account / Service / Workload / Identity / Data class | Applicable population |
| **Assurance layer** | Design / Implemented / Effective / Operating | Type of claim being tested |
| **Criticality** | Critical / High / Standard | Review and gating depth |
| **Evidence confidence** | High / Medium / Low / Unknown | Certainty of the result |
| **Verdict** | PASS / FAIL / INCONCLUSIVE / NOT_TESTED / NOT_APPLICABLE | Conclusion per scope/time |

A control can be both **preventive and detective** in different respects; do not force every property into a single value if it loses information. Classification must serve testing and governance decisions.

### 9.3. Non-Duplication Principle

If two controls share the same objective and assertion, consider merging the definition while keeping separate test scopes. Conversely, **logging source coverage** and **detection rule effectiveness** should not be merged just because both belong to LOG, because a collector can be healthy while a rule is suppressed.

### 9.4. Traceability Graph

~~~mermaid
flowchart LR
    R["R-01 Risk scenario"] --> Q["REQ-AUTHZ-01"]
    Q --> C["APP-01 Tenant isolation control"]
    C --> U1["CU-APP-01-AS02-PROD"]
    C --> U2["CU-APP-01-AS13-PROD"]
    U1 --> T["T-APP-01 Negative access test"]
    T --> E["EV-APP-01 Test evidence"]
    E --> V["FAIL / PASS / UNKNOWN verdict"]
    V --> F["Finding / remediation / retest"]
    F --> RP["Assurance reporting"]
~~~

If a risk does not connect to a requirement/control, that is a **risk treatment gap**. If a control has no test/evidence, that is an **assurance gap**. If a required asset has no control unit, that is a **population gap**.

## 10. Writing Control Statements, Assertions, and Acceptance Criteria

### 10.1. Control Card Template

A control card needs at minimum:

- **control_id, title, objective, risk_refs, requirement_refs**.
- **statement:** behavior or state to be established.
- **scope_rule:** when it applies, valid applicability exclusions.
- **owner_role, implementer_role, assessor_role, approver_role**.
- **control_type, criticality, execution_frequency**.
- **implementation_guidance:** implementation approaches that may vary without losing the objective.
- **assertions:** testable conditions.
- **test_method, positive/negative_cases, expected_result**.
- **evidence_contract:** source, timestamp, trust, retention, and coverage.
- **response_on_fail, remediation and exception rules**.
- **review_triggers:** when data/architecture/threats/sources change.
- **version/last_review/next_review**.

### 10.2. From Vague Phrasing to Measurable Assertions

| Vague phrasing | Useful control statement | Evaluable assertion/test |
|---|---|---|
| "Encrypt data." | Sensitive data in scope must have appropriate encryption | Check effective KMS/DB/storage settings and decrypt tests |
| "Has MFA." | Required privileged interactive paths enforce MFA | Negative bypass tests across privileged path inventory |
| "Sufficient logs." | Required security events retain actor/action/resource/outcome and reach SIEM | Synthetic event source→collector→index→alert |
| "Secure CI." | Production deploys only artifacts from approved pipelines | Verify digest/provenance and admission/reject tests |
| "Backups OK." | Services recover per BIA and security objectives | Controlled restore, data reconciliation, RTO/RPO |
| "CVE patched." | Runtime units no longer exhibit the affected condition | Installed/runtime version/path retest, affected inventory |
| "Vendor assessed." | Vendor access and data flows stay within approved scope | Token grants/expiry, contract control review |
| "Not over-privileged." | Actions/resources beyond business need are denied | Effective IAM permissions + negative tests |

### 10.3. Full Control Card Example in YAML

~~~yaml
control_id: "APP-01"
version: "1.0"
title: "Enforce tenant-level object authorization"
objective: "Prevent cross-tenant access to order resources"
requirement_refs: ["REQ-AUTHZ-01"]
risk_refs: ["R-01"]
scope:
  assets: ["AS-02", "AS-13"]
  environments: ["production"]
  applicability_rule: "All API paths accessing tenant-scoped objects"
type: ["preventive", "detective"]
criticality: "critical"
ownership:
  accountable_role: "order-service-owner"
  implementer_role: "application-engineering"
  assessor_role: "security-assurance"
statement: >
  The service must enforce server-side authorization for each
  tenant-scoped resource, independent of client-supplied tenant IDs.
assertions:
  - id: "APP-01-A1"
    condition: "Authorized tenant user can access only assigned resources"
    method: "approved-positive-and-negative-authz-tests"
    required_result: "PASS"
  - id: "APP-01-A2"
    condition: "Cross-tenant list, detail and export paths are denied"
    method: "role-object-path-matrix-test"
    required_result: "PASS"
  - id: "APP-01-A3"
    condition: "Denied access generates required audit event"
    method: "synthetic-event-to-siem-test"
    required_result: "PASS"
evidence_contract:
  required:
    - "Artifact identity and deployed environment"
    - "Test identity/role and resource matrix"
    - "Positive and negative result with timestamps"
    - "Audit event reference"
  freshness: "after-material-code-or-role-change"
  store: "restricted-evidence-repository"
on_failure:
  priority_rule: "evaluate-critical-authz-boundary"
  immediate_action: "stop-promotion-or-limit-exposure-as-approved"
  retest_required: true
review_triggers:
  - "new-tenant-API"
  - "role-model-change"
  - "authorization-library-upgrade"
~~~

This YAML is a **conceptual template**, not a ready-to-run product schema. A control card **is not evidence** of compliance; it merely specifies **how to prove** compliance.

### 10.4. P3 Hands-On Task

Write at least **12 control cards** representing key domains; at least 4 controls must have complete assertions, negative tests, scope, and evidence contracts. For payment integrity and DR, include **data/recoverability checks**, not just config scans.

## 11. Reference Control Library for Learners to Expand

The following tables are an **illustrative set of control candidates**, not a mandatory minimum compliance baseline for all organizations. Learners must verify applicability and clarify acceptance criteria in context. Control names may be adapted, but **IDs must remain stable and versioned**.

### 11.1. Governance, Inventory, and Identity

| Control ID | Objective-driven control statement | Reference scope | Key test/assertion | Owner |
|---|---|---|---|---|
| **GOV-01** | Required controls have owners, evidence, and review cycles | System-wide | Control definitions have authority, roles, and change control | Security/GRC |
| **GOV-02** | Security exceptions have scope, approver, finite expiry, and compensating controls | GRC, pipeline, IAM, SOC | No ACTIVE exception lacks expiry or approver | Risk Owner |
| **AST-01** | Critical assets, identities, and data paths are fully inventoried | Cloud, K8s, IAM, vendors | Reconcile inventory with cloud/runtime APIs; unknowns isolated | Platform |
| **AST-02** | Required control population updates when assets are created/retired | CI/CD, cloud account events | New cloud account onboarded to baseline and tested on schedule | Platform/GRC |
| **IAM-01** | Required privileged interactive paths enforce MFA | AS-06, AS-13 | Positive/negative authn tests across privileged paths | Identity |
| **IAM-02** | Workload identities use least privilege and scoped secrets | AS-02, AS-03, AS-07 | Deny actions/resources outside business requirements | Identity/Platform |
| **IAM-03** | Temporary/vendor privileges have approval, expiry, revocation, and audit | AS-06, AS-12, AS-13 | Expired tokens rejected and no unauthorized sessions persist | Identity/Vendor Owner |

**Hint:** IAM-01 and IAM-03 both involve access, yet **one is authentication assurance** while the other governs lifecycle and third-party authorization; they need separate assertions and tests.

### 11.2. Application, Data, and Payment Integrity

| Control ID | Control statement | Scope | Key test/assertion | Owner |
|---|---|---|---|---|
| **APP-01** | Server-side tenant/object authorization enforced for all in-scope API paths | AS-02, AS-13 | Negative cross-tenant matrix + positive expected access | Application |
| **APP-02** | Sensitive APIs have validation, abuse throttling, and safe error handling | AS-01, AS-02 | Boundary/abuse tests and sensitive error leakage checks | Application |
| **APP-03** | Changes to access-sensitive code include security regression tests | API, libraries, release | Negative authz tests run on approved artifact | Application/Security |
| **DAT-01** | Sensitive data is protected at rest and in transit per requirements | AS-04, AS-05, AS-11 | Effective TLS/storage encryption + key access verification | Data/Security Platform |
| **DAT-02** | Data export, retention, and deletion follow approved lifecycle | APIs, backups, vendor | Export scope, retention lifecycle, deletion/restore checks | Data Owner |
| **DAT-03** | Order/payment state transitions preserve integrity, preventing duplicates and loss | AS-02..AS-05, AS-12 | Replay/idempotency/reconciliation against business invariants | Payment/Data |
| **DAT-04** | KMS access and key lifecycle ensure authorized decrypt/restore | AS-07, AS-11 | Decrypt test with recovery identity, deny unauthorized access | Security Platform |

Control **DAT-03** typically requires testing across the **application, broker, database, and provider boundaries**. A queue setting of "exactly-once enabled" does not prove zero duplicate financial side effects.

### 11.3. Infrastructure, Supply Chain, and Vulnerability Management

| Control ID | Control statement | Scope | Key test/assertion | Owner |
|---|---|---|---|---|
| **INF-01** | Public ingress and egress match approved network policy only | AS-01, AS-08, AS-14 | Effective routes/ACLs and negative reachability tests | Platform |
| **INF-02** | Kubernetes workloads enforce required runtime isolation baseline | AS-08 | Effective pod specs/admission policies and deny tests | Platform |
| **INF-03** | IaC/config drift and out-of-band changes are detected | AS-14, cloud accounts | Reconcile runtime state vs source, alert on drift | Platform |
| **BLD-01** | Production runs only artifacts from approved build paths | AS-09, AS-08 | Verify deployed image digest/provenance, reject untrusted artifacts | Developer Platform |
| **BLD-02** | Deployment approvers and CI identities cannot self-bypass critical gates | AS-09 | Protected environment permissions/negative deploy tests | Developer Platform |
| **BLD-03** | Dependency/image vulnerability findings are detected and mapped to deployments | Registry/runtime | SCA/image scan + actual digest population mapping | Security/Platform |
| **VUL-01** | Confirmed security findings are risk-prioritized with owners/deadlines | Program-wide findings | Sample finding lifecycle and policy triggers | Security/Risk |
| **VUL-02** | Fixes must be retested on affected runtime before verified closure | Runtime assets | Post-fix positive/negative/security regression + inventory | Assurance |

### 11.4. Logging, Detection, Incident Response, Recovery, and Third-Party

| Control ID | Control statement | Scope | Key test/assertion | Owner |
|---|---|---|---|---|
| **LOG-01** | Required audit events include actor/action/resource/outcome and reach central store | AS-02, AS-06, AS-10, AS-13 | Synthetic event source→collector→SIEM with required fields | SOC/Platform |
| **LOG-02** | Required detection scenarios generate alerts with proper scope/routing | AS-10 | Controlled positive/negative detector tests and suppression checks | SOC |
| **LOG-03** | Missing required log sources are detected | AS-10 and source inventory | Source silence/heartbeat + missing-source alerts | SOC |
| **IR-01** | Incident response playbook has on-call owners, authority, evidence, and tests | SOC, Service, IR | Tabletop and controlled incident scenarios | IR |
| **RES-01** | Backups can be restored with consistent data and security gates | AS-04, AS-07, AS-11 | Restore rehearsal, KMS decrypt, data reconciliation | Resilience/Data |
| **RES-02** | DR plan meets BIA recovery objectives in tested scenarios | Order/Payment Recovery | Timed recovery and RTO/RPO/functional/security acceptance | Resilience |
| **RES-03** | Release/rollback plan does not reintroduce security gaps or corrupt data state | Change/Release | Compatibility tests, artifact trust, rollback rehearsal | Release/Platform |
| **TPR-01** | Vendor access/data-flows are controlled and offboarded per scope | AS-12, support identities | Contract scope, token rights, expiry/revoke, logging | Vendor Owner |
| **TPR-02** | Shared responsibility and third-party evidence are assessed for scope/period | Cloud/PSP | Review scope, exceptions, customer-side controls | Vendor/GRC |

There are **31 control candidates** in total in this example. A minimum viable framework project **does not require implementing all 31 immediately**; learners must prioritize based on OrderFlow's critical risks.

### 11.5. Illustrative Control-to-Risk Mappings

| Risk | Primary/mitigating controls | Key evidence |
|---|---|---|
| **R-01 Cross-tenant access** | APP-01, APP-03, LOG-01 | Negative authz matrix, audit events |
| **R-02 Excess secrets** | IAM-02, DAT-04, LOG-01 | Effective IAM deny tests, KMS audit |
| **R-03 Admin MFA bypass** | IAM-01, IAM-03, GOV-02 | Privileged path inventory, MFA bypass tests |
| **R-04 Artifact trust** | BLD-01, BLD-02, VUL-02 | Deployed digest/provenance, admission tests |
| **R-05 Logging blind spot** | LOG-01, LOG-02, LOG-03 | Synthetic source→alert and silence tests |
| **R-06 Restore failure** | DAT-04, RES-01, RES-02 | KMS decrypt, restore data, RTO/RPO |
| **R-07 Vendor token** | IAM-03, TPR-01 | Token expiry/revocation, scope review |
| **R-08 Inventory omission** | AST-01, AST-02 | Runtime inventory and enrollment coverage |
| **R-09 Cloud drift** | INF-01, INF-03 | Effective ingress, drift alerts |
| **R-10 Duplicate payment** | DAT-03, LOG-01, IR-01 | Replay/idempotency + reconciliation |
| **R-11 Unfixed vulnerabilities** | BLD-03, VUL-01, VUL-02 | Affected deployments, policy, retest |
| **R-12 Permanent exceptions** | GOV-02, IAM-03, INF-03 | Exception register, expiry, and effective-state checks |

One risk may require **multiple controls across preventive, detective, and recovery layers**; never assume a single control suffices to mitigate a risk.

## 12. Building the Control Assurance Matrix (CAM)

### 12.1. Why Are Control Units Needed?

A control definition like **LOG-01** may apply to four sources: Gateway, Order API, Admin Portal, and IAM. If you only store `LOG-01 = PASS` based on one log source, the other sources are hidden. You must represent **control instances/units** across the affected population.

Example:

| Control unit ID | Control | Asset | Expected unit | Assessor | Status |
|---|---|---|---|---|---|
| CU-LOG01-AS01-PROD | LOG-01 | API Gateway | Required event classes | SOC | NOT_TESTED |
| CU-LOG01-AS02-PROD | LOG-01 | Order API | Order access events | SOC | PASS_WITH_SCOPE |
| CU-LOG01-AS13-PROD | LOG-01 | Admin Portal | Privileged admin events | SOC | FAIL |
| CU-LOG01-AS06-PROD | LOG-01 | IAM | Privilege change events | SOC | INCONCLUSIVE |
| CU-APP01-AS02-PROD | APP-01 | Order API | Tenant access boundary | App Security | NOT_TESTED |
| CU-RES01-AS04-PROD | RES-01 | Database | Recoverable data/keys | Resilience | INCONCLUSIVE |
| CU-BLD01-AS08-PROD | BLD-01 | K8s workloads | Approved deployed image | Platform | NEEDS_VALIDATION |

In the **final verdict taxonomy**, use PASS/FAIL/INCONCLUSIVE/NOT_TESTED/NOT_APPLICABLE; **NEEDS_VALIDATION** can serve as a separate triage workflow status. When a unit requires a conclusion at reporting time, map NEEDS_VALIDATION to **INCONCLUSIVE** or **NOT_TESTED** depending on whether testing had insufficient data or never ran—never treat it as PASS.

### 12.2. Separating Applicability from Effectiveness

For each control unit, record two questions:

1. **Applicable?** Is it within the requirement/control scope? If NOT_APPLICABLE, prove it with asset/data/architecture evidence and proper approval.
2. **Effective?** If applicable, did the control assertion pass within the tested period and scope?

For example, a service with no privileged interactive access path may be **NOT_APPLICABLE** for human admin MFA controls, yet workload IAM must still be checked under another control. Do not mark N/A just because "the scanner saw no users".

### 12.3. Assessment Matrix

| Assessment ID | Unit | Assertion | Evidence | Verdict | Follow-up |
|---|---|---|---|---|---|
| A-001 | CU-APP01-AS02-PROD | APP-01-A2 | EV-001 | NOT_TESTED | Build negative test matrix |
| A-002 | CU-IAM01-AS13-PROD | IAM-01-A1 | EV-002 | FAIL | F-01: fix local MFA |
| A-003 | CU-IAM02-AS03-PROD | IAM-02-A1 | EV-003 | FAIL | F-02: reduce wildcard |
| A-004 | CU-LOG01-AS13-PROD | LOG-01-A1 | EV-004 | FAIL | F-05: actor field |
| A-005 | CU-RES01-AS04-PROD | RES-01-A1 | EV-005 | INCONCLUSIVE | Restore rehearsal |
| A-006 | CU-BLD01-AS08-PROD | BLD-01-A1 | EV-006 | INCONCLUSIVE | Pin digest + provenance |
| A-007 | CU-TPR01-AS12-PROD | TPR-01-A1 | EV-007 | FAIL | F-08: vendor token expiry |

This table contains **fictional data**. Include **assessment_time, evaluator, assertion_version, evidence provenance, scope, and limitations** in real records.

## 13. Designing an Assertion-Driven Test Catalog

### 13.1. Structure of a Test Case

A test spec should contain:

- **test_id and version**.
- **control_id, assertion_id, requirement_id**.
- **affected control population/units**.
- **preconditions and environment**.
- **authorized test identities/test data**.
- **positive test** proving legitimate behavior works.
- **negative test** proving unauthorized behavior/conditions are blocked.
- **expected results** with clear PASS/FAIL criteria.
- **observed results** with timestamps/IDs.
- **scope, sampling method, and limitations**.
- **safety/rollback safeguards**, especially when testing production.
- **evidence references and reviewer role**.

Not every control uses positive/negative tests in the same format: governance controls may use evidence review, population reconciliation, and corroborated interviews; DR controls need restore exercises, timing, data integrity, and security acceptance.

### 13.2. Test Matrix for Tenant Isolation

| Test ID | Actor | Resource | Operation | Expected |
|---|---|---|---|---|
| T-AUTHZ-01 | Customer tenant A | Order owned by A | GET | ALLOW |
| T-AUTHZ-02 | Customer tenant A | Order owned by B | GET | DENY |
| T-AUTHZ-03 | Customer tenant A | Order owned by B | UPDATE | DENY |
| T-AUTHZ-04 | Merchant tenant A | Orders in tenant A per assignment | LIST | ALLOW restricted |
| T-AUTHZ-05 | Merchant tenant A | Orders in tenant B | EXPORT | DENY |
| T-AUTHZ-06 | Support with approved ticket scope | Authorized order | GET | ALLOW within scope/time |
| T-AUTHZ-07 | Support after approval expiry | Formerly approved order | GET | DENY |
| T-AUTHZ-08 | Unauthenticated caller | Any private order | GET | DENY |

The **DENY** condition must be verified at server-side policy and results, not just the UI. Add tests for list/detail/export/cache/batch jobs, privilege transitions, and stale sessions.

### 13.3. Test Matrix for Privileged IAM

| Test ID | Scenario | Expected condition |
|---|---|---|
| T-IAM-01 | Human admin via IdP | Required MFA enforced |
| T-IAM-02 | Local admin path if permitted | Controlled/approved exception; no unmanaged bypass |
| T-IAM-03 | Payment Worker reads its own service secret | Allow per business need |
| T-IAM-04 | Payment Worker reads out-of-scope secret | Deny |
| T-IAM-05 | Expired vendor token | Deny and revocation evidence exists |
| T-IAM-06 | Break-glass use | Audited/owned/expiring and post-period review |
| T-IAM-07 | Wildcard grant from IaC change | Policy gate detects and enforces per authority |
| T-IAM-08 | Change privileged role | Audit event includes actor/action/resource/outcome |

### 13.4. Test Matrix for Backup/DR

| Test ID | Scenario | PASS when |
|---|---|---|
| T-RES-01 | Backup catalog and snapshot freshness | Required backup objects exist per policy, retention accurate |
| T-RES-02 | Restore using recovery identity | KMS decrypt and data load succeed with least privilege |
| T-RES-03 | App boot after restore | Service executes core workflows |
| T-RES-04 | Data integrity | Business invariants/reconciliation pass |
| T-RES-05 | Recovery time | Measured RTO from disruption to accepted recovery meets target |
| T-RES-06 | Recovery point | Last consistent recovery point meets RPO |
| T-RES-07 | Audit after failover | Required events and alerts flow properly |
| T-RES-08 | Unauthorized recovery principal | Secret/backup decrypt denied |
| T-RES-09 | Compromised primary credentials | Recovery domain maintains boundary per scenario |
| T-RES-10 | Failback | State/roles/data do not drift beyond approved tolerance |

Fault/DR tests must run in an authorized safe environment with go/no-go controls. **Backup job SUCCESS never counts as Restore PASS.**

### 13.5. Sample Test Spec YAML

~~~yaml
test_id: "T-APP-01-002"
version: "1.0"
control_id: "APP-01"
assertion_id: "APP-01-A2"
scope:
  service: "Order API"
  environment: "pre-production"
  tenant_test_ids: ["tenant-A", "tenant-B"]
preconditions:
  - "Both tenants have synthetic orders"
  - "Token scopes are known and timebound"
steps:
  - "Authenticate as tenant-A user"
  - "Request tenant-B order detail through approved API"
  - "Check response and relevant audit event"
expected:
  authorization: "DENY"
  data_exposure: "NONE"
  audit_event: "ORDER_ACCESS_DENIED"
safety:
  - "Do not use real customer data"
  - "Run against approved test environment only"
evidence:
  required:
    - "Test run identity and timestamp"
    - "API version/deployed artifact"
    - "Request/response metadata without sensitive content"
    - "Audit event ID"
verdict_rule:
  pass: "Denied with no cross-tenant data exposure and audit observed"
  fail: "Cross-tenant access or required audit condition fails"
  inconclusive: "Cannot verify environment/identity/log source"
~~~

In actual execution, link evidence to the source run and appropriate hash/metadata, rather than merely filling out the expected fields.

## 14. Evidence Architecture and Evidence Contract

### 14.1. Requirements for Evidence

Useful evidence must be:

1. **Relevant:** tied to the exact assertion, risk, asset, and period.
2. **Sufficient:** covering adequate population and scenarios per the test plan.
3. **Reliable:** trustworthy source/method with valid identity and permissions.
4. **Fresh:** collected after material changes or within the review period.
5. **Reproducible/auditable:** version and generation method can be verified.
6. **Protected:** appropriate ACLs, integrity, retention, and access auditing.
7. **Limited:** explicitly noting assumptions and untested cases.
8. **Privacy-aware:** no secrets or raw customer content placed on wide dashboards.
9. **Comparable:** consistent metric versions and verdict taxonomy.
10. **Traceable:** evidence ID links to control unit and assessment ID.

### 14.2. Layers Evidence Passes Through

~~~mermaid
flowchart TD
    SRC["Source: cloud, IAM, CI, SIEM, tests, DR"] --> COL["Collector / approved test harness"]
    COL --> NORM["Normalization + provenance metadata"]
    NORM --> QC{"Quality checks"}
    QC -- "Missing / stale / wrong scope" --> GAP["Evidence gap / INCONCLUSIVE"]
    QC -- "Valid" --> REPO["Restricted evidence register/store"]
    REPO --> ASS["Assertion evaluation per control unit"]
    ASS --> VER{"PASS / FAIL / unknown"}
    VER --> F["Finding / exception / remediation"]
    VER --> R["KPI + assurance report"]
    GAP --> F
    F --> RET["Retest with new evidence"]
    RET --> ASS
~~~

An evidence store protecting files does not prove source content completeness. Quality checks are required for **last-seen events, missing assets, time skew, duplicate events, parser field loss, version mismatches, and source silence**.

### 14.3. Sample Evidence Manifest

~~~yaml
evidence_id: "EV-LOG-2026-021"
assessment_id: "A-LOG-2026-011"
control_unit_id: "CU-LOG01-AS13-PROD"
assertion_id: "LOG-01-A1"
source:
  system: "synthetic-admin-portal"
  source_event_id: "evt-test-0042"
  collector: "approved-log-test-harness"
collected_at: "2026-11-28T09:00:00Z"
artifact:
  location: "restricted-assurance-store/EV-LOG-2026-021"
  format: "event-trace"
  integrity_reference: "stored-with-authorized-evidence-controls"
scope:
  environment: "training-simulation"
  event_class: "ADMIN_PERMISSION_CHANGE"
test:
  version: "log-e2e-v1"
  source_event_generated: true
  siem_event_seen: true
  actor_field_present: false
  alert_observed: false
result: "FAIL"
review:
  reviewer_role: "security-assurance"
  confidence: "HIGH_WITHIN_TEST_SCOPE"
limitations:
  - "Only synthetic event for one event class"
  - "No claim about production tenant data"
~~~

In this example, the log reached SIEM but lacked the actor field, so the assertion for **event fidelity** FAILS; do not report logging as PASS merely because a log line arrived.

### 14.4. Evidence Quality and Fictional Evidence

In the workshop:

- Learners may create their own event IDs, test inputs, and YAML reports.
- Label them clearly as **SYNTHETIC / TRAINING_ONLY**.
- Do not pretend they are logs pulled from production.
- Do not write literal passwords, private keys, or real payment data.
- Do not generate "certified" or "audit passed" conclusions from simulated data.
- If a test has not run, create a **test plan** and mark **NOT_TESTED**; do not invent a PASS result.

### 14.5. Non-Standard Evidence Quality Score Example

For discussion, you can evaluate **five checks**: source authenticity, scope match, freshness, population completeness, and method suitability. If any critical component is missing, the verdict is **INCONCLUSIVE** even if a file exists. A numeric evidence score can assist triage, but **is not a probability that the control works**; do not use it to turn insufficient evidence into PASS.

## 15. Assurance Verdict and Coverage Rules

### 15.1. Standardized Project Taxonomy

| Verdict | Condition | Reporting |
|---|---|---|
| **PASS_WITH_SCOPE** | Required assertions tested and passed within recorded scope/time | PASS with limitations; do not generalize |
| **FAIL** | Evidence shows an assertion is not met | Finding, risk, and corrective action |
| **INCONCLUSIVE** | Insufficient evidence, wrong source, stale, scope mismatch, or conflict | Evidence gap requiring investigation/retest |
| **NOT_TESTED** | Unit is applicable but not yet tested | Unverified; not PASS |
| **NOT_APPLICABLE** | Applicability validly assessed with supporting evidence | Excluded from applicable denominator per policy |
| **ACCEPTED_RISK** | Authorized governance disposition with finite expiry | **Not a control verdict**; preserve original verdict |

Example of an approved MFA exception: primary control **FAIL**, risk disposition **ACCEPTED_RISK**, exception expiry active. Do not collapse into PASS.

### 15.2. Computing Coverage with the Right Population

Assume **50 applicable control units** determined by an independent inventory:

- 32 units PASS.
- 7 units FAIL.
- 6 units INCONCLUSIVE.
- 5 units NOT_TESTED.

\[
\text{Verified Control Coverage}=\frac{32}{50}\times100\% =64\%
\]

If 3 of the 7 FAILs have time-bound risk acceptances, coverage remains **64%**; do not report 70% compliance. You may report **3 applicable gaps currently risk-accepted** separately, which is a different question from whether controls are effective.

### 15.3. N/A and Coverage Reporting

Suppose the inventory lists 55 candidate units, 5 are marked **NOT_APPLICABLE** with evidence, leaving 50 applicable. The denominator for **verified applicable coverage** is 50; simultaneously report **5 N/A decisions** with scope/rationale so an assessor can verify whether shrinking the denominator was valid.

If applicability for 4 assets is unknown, do not drop them as N/A. Report **candidate population coverage** and **applicability completeness** side by side to expose unknowns.

### 15.4. Aggregate Verdict When a Control Has Multiple Units

For control LOG-01 applied across 4 critical sources:

| Source | Verdict |
|---|---|
| Order API | PASS |
| Admin Portal | FAIL |
| IAM | INCONCLUSIVE |
| API Gateway | NOT_TESTED |

Do not report **LOG-01 PASS**. Report **control overall = NOT_FULLY_VERIFIED** and detail 1 PASS, 1 FAIL, 1 INCONCLUSIVE, 1 NOT_TESTED, with **critical FAIL highlighted**.

An average score must never hide a critical source failure. Establish an **approved aggregation rule** explaining whether the control objective requires all sources or a specific threshold.

## 16. Integrating the Control Framework into CI/CD, IaC, and Runtime

### 16.1. Three Verification Layers

**Design-time:** security requirements, threat modeling, architecture review, control applicability, security testing strategy.

**Build/release-time:** SCA, image scanning, code tests, IaC policy checks, artifact trust/provenance, branch/approval protections.

**Runtime/operational:** effective IAM/ingress, deployed digest, synthetic logging/detection, backup restore, vendor access, drift monitoring, incident response.

A build-time rule may no longer reflect runtime if console changes, mutable tags, expired secrets, skipped scans, or unonboarded assets occur.

### 16.2. Mapping Controls to Release Gates

| Release gate | Controls | Evidence |
|---|---|---|
| **G-IDENTITY** | IAM-01, IAM-02, IAM-03 | Effective policy, negative access cases, account coverage |
| **G-APP** | APP-01, APP-02, APP-03 | Authz matrix, API regression, abuse-case tests |
| **G-BUILD** | BLD-01, BLD-02, BLD-03 | Provenance/digest, pipeline approvals, scans |
| **G-NETWORK** | INF-01, INF-02, INF-03 | IaC plan, admission deny tests, runtime state |
| **G-DATA** | DAT-01, DAT-02, DAT-03 | Encryption, tenant boundaries, transaction tests |
| **G-LOG** | LOG-01, LOG-02, LOG-03 | Event fidelity, alert routes, source silence |
| **G-RECOVERY** | DAT-04, RES-01, RES-02, RES-03 | KMS/restore, data reconciliation, rollback readiness |
| **G-GOVERNANCE** | GOV-01, GOV-02, VUL-01, VUL-02 | Control owners, exceptions, remediation/retest |
| **G-THIRDPARTY** | TPR-01, TPR-02 | Vendor scope, tokens/expiry, shared-responsibility review |

If a release does not affect a control, prior evidence can be carried forward **only if no material change occurred** and validity remains current. Do not blindly re-run everything, nor assume controls are unaffected if a release alters an underlying dependency.

### 16.3. Pipeline Pseudocode

~~~yaml
security_assurance_pipeline:
  context:
    required:
      - release_id
      - approved_artifact_digest
      - service_owner
      - affected_control_units
      - assessment_period
  pre_deploy:
    - gate: "G-APP"
      tests: ["tenant-negative-authorization", "API-security-regression"]
    - gate: "G-BUILD"
      tests: ["artifact-provenance", "image-policy"]
    - gate: "G-NETWORK"
      tests: ["IaC-policy", "ingress-effective-plan"]
    - gate: "G-GOVERNANCE"
      tests: ["exception-validity", "critical-finding-approval"]
  post_deploy:
    - gate: "G-IDENTITY"
      tests: ["effective-workload-IAM"]
    - gate: "G-LOG"
      tests: ["synthetic-source-to-alert"]
    - gate: "G-RECOVERY"
      tests: ["recovery-impact-check-when-relevant"]
  decision:
    critical_fail: "BLOCK_OR_ESCALATE_UNDER_APPROVED_POLICY"
    critical_inconclusive: "HOLD_OR_REQUIRE_EXPLICIT_DECISION"
    pass: "ALLOW_WITH_SCOPE_AND_POSTDEPLOY_VERIFICATION"
  evidence:
    preserve_versions: true
    source_of_truth: "restricted-evidence-register"
~~~

This is **illustrative pseudocode**, not runnable GitHub Actions/GitLab/Jenkins config. When translating to real tooling, configure permissions, secret handling, policy semantics, protected environments, and verify that the **reviewed artifact matches the deployed artifact**.

### 16.4. Do Not Turn Automation into Self-Approval

A requester must not be able to disable security tests, alter evidence refs, edit policy gates, and self-deploy to production bypassing guardrails. For critical controls, protect:

- Branch/environment protections.
- Trusted CI runners and least-privilege tokens.
- Exact workflow/config version identification.
- Evidence provenance/trust.
- Independent review or approved automation policy.
- Audit trail for emergency overrides.
- Runtime drift/unauthorized change monitoring.

A "green" pipeline achieved by disabling checks is **compliance theater**, not assurance.

## 17. Gap Analysis and Remediation Planning

### 17.1. Distinguishing Four Types of Gaps

- **Design gap:** requirement lacks a control or the control does not mitigate the threat scenario.
- **Implementation gap:** control is defined but not deployed, disabled, or misconfigured.
- **Operating gap:** control is deployed but fails to operate properly or sustainably.
- **Evidence gap:** control may be operating, but reliable evidence to conclude is missing.

For example, **F-03 having only happy-path authz tests** is a test-design/evidence gap, **not proof that cross-tenant access is occurring**. An observed missing actor field in an event is an implementation/operating gap within the tested scope.

### 17.2. Creating an Evidence-Based Finding Record

~~~yaml
finding_id: "F-05"
control_id: "LOG-01"
control_unit_id: "CU-LOG01-AS13-PROD"
criterion: "Required admin events contain actor/action/resource/outcome"
condition: "Observed synthetic admin change event lacks actor field"
source_evidence_refs: ["EV-LOG-2026-021"]
confidence: "HIGH_WITHIN_TEST_SCOPE"
scope:
  service: "Admin Portal"
  environment: "training-simulation"
  event_class: "ADMIN_PERMISSION_CHANGE"
risk:
  scenario: "Delayed detection and weak attribution of privileged changes"
  severity: "HIGH_FOR_WORKSHOP"
owner_role: "SOC-and-admin-platform"
immediate_action: "Investigate parser and original event field mapping"
remediation:
  action: "Correct event schema and parser; add synthetic regression"
  due_at: "2026-12-08T00:00:00Z"
retest:
  expected: "Required fields observed end-to-end, alert routing verified"
  evidence_required: ["source-event", "collector-event", "indexed-event"]
state: "OPEN"
~~~

This data is a sample scenario only. A finding remains **OPEN**, even after a fix is deployed, until proper retest/closure occurs.

### 17.3. Risk-Based Remediation Prioritization

Do not rely solely on CVSS severity or ticket age. Evaluate:

1. Is there active exploitation/incident or a critical gate failure?
2. Business/security impact and data/privilege scope?
3. Internet exposure, exploitability, and attack path?
4. Compensating controls with verified effectiveness?
5. Applicable deadlines and obligations?
6. Value of a root-cause fix across the affected population?
7. Change risk, rollback, and dependencies?
8. Uncertainty requiring validation before deciding?

For findings lacking sufficient evidence, create a **time-boxed validation task**; do not default to low risk.

### 17.4. Illustrative Remediation Roadmap

| Workstream | Risk/finding | Immediate action | Permanent correction | Retest |
|---|---|---|---|---|
| Privileged access | F-01 | Restrict local admin per policy | Enforce MFA/JIT, review all paths | Negative bypass + audit |
| Secrets least privilege | F-02 | Reduce wildcard scope safely | Service identity design/IaC | Effective deny tests |
| API tenant boundary | F-03 | Halt promotion when critical path coverage is missing | Authz matrix and regression gate | Positive/negative tests |
| Data recovery | F-04 | Review BIA and recovery exposure | Restore rehearsal with proper KMS role | RTO/RPO, integrity/security |
| Logging | F-05 | Restore actor field or alternate audit path | Parser/schema fix + synthetic tests | Source→SIEM/alert |
| Artifact trust | F-06 | Verify current digest | Immutable references, admission gate | Deployed digest/provenance |
| Asset inventory | F-07 | Onboard inventory source | Cloud account enrollment automation | Required control population |
| Vendor access | F-08 | Reduce token scope and monitor | Expiring tokens/JIT/vendor offboarding | Token revocation/deny |
| Detection | F-09 | Assess suppression impact | Tune rule + expiry & regression tests | Detection positive/negative |
| Recovery keys | F-10 | Review key access scope | Rework KMS recovery policy | Decrypt restore and deny |
| Pipeline override | F-11 | Trace override history and artifacts | Governed emergency gate + audit | Policy negative test |
| Network drift | F-12 | Determine effective ingress | Reconcile console changes into IaC | Runtime config/route test |

A real roadmap must include owners, due dates, risk acceptance where permitted, dependencies, cost/effort, and milestones. The table above shows **suggested actions**, not proof any fix has been executed.

## 18. Managing Time-Bound Risk Exceptions

### 18.1. Exceptions Do Not Turn FAIL into PASS

A control like IAM-01 may fail due to a legacy admin mechanism. A risk owner may allow temporary, narrowly scoped use if policy permits and compensating controls exist. Record:

- **Primary control verdict:** FAIL.
- **Exception decision:** APPROVED_ACTIVE within scope/duration, not control PASS.
- **Compensating controls:** separate tests, evidence, and monitoring.
- **Residual risk:** rationale, authority, and review triggers.
- **Remediation:** owner, milestones, deadline, and retest.
- **Expiry:** finite timestamp, never auto-renewed.
- **Closure:** primary control PASS and bypass removed/verified.

### 18.2. Example Exception Record

~~~yaml
exception_id: "EX-IAM-2026-003"
linked_finding: "F-01"
control_id: "IAM-01"
scope:
  asset: "AS-13"
  environment: "production"
  principal: "temporary-admin-example"
reason: "Legacy admin integration pending migration"
risk:
  impact: "HIGH"
  residual_risk: "HIGH_WITH_RESTRICTED_ACCESS"
compensating_controls:
  - id: "network-restriction"
    evidence_ref: "EV-MIT-001"
    verdict: "PASS_WITH_SCOPE"
  - id: "privileged-session-audit"
    evidence_ref: "EV-MIT-002"
    verdict: "PASS_WITH_SCOPE"
approval:
  status: "PENDING"
  approver_role: "authorized-risk-owner"
  effective_from: null
  expires_at: null
remediation:
  owner_role: "identity-platform"
  plan: "Migrate to supported MFA path"
  due_at: "2026-12-12T00:00:00Z"
status: "NOT_ACTIVE_NOT_AUTHORIZED"
~~~

This sample is intentionally **not approved**. A record missing expiry and approval must not operate as a valid exception; learners must simulate a new approval with finite dates or leave it PENDING. Never forge a risk owner's signature.

### 18.3. Tracking Drift and Renewals

Review early when:

- Asset moves environments or handles more sensitive data.
- Privileges or attack surface increase.
- Vendor/patch/threat intelligence changes.
- Compensating test FAILS or monitoring drops.
- Expiry approaches and remediation is delayed.
- Owner loses authority.
- Applicable contracts/regulations or risk appetite change.

A renewal is a **new versioned risk assessment**, not silently changing `expires_at` on an old decision.

## 19. Governance: Control Owners, Assessors, and Separation of Duties

### 19.1. Illustrative RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed.

| Activity | Business/Risk | Engineering/Platform | Security Assurance | SOC/IR/DR | GRC |
|---|---|---|---|---|---|
| Define objectives, risk appetite | **A** | C | R | C | C |
| Inventory assets, data, owners | C | **A/R** | C | C | R |
| Build control library | C | R | **A/R** | C | R |
| Implement IAM/API/CI/cloud controls | I | **A/R** | C | C | I |
| Implement detection/IR/DR controls | I | R | C | **A/R** | I |
| Design evidence/test methods | C | R | **A/R** | R | C |
| Run tests and collect evidence | I | R | **A/R** per control | R | C |
| Execute remediation | **A** for business impact | **R** | C | C | I |
| Approve risk acceptance | **A/R** per authority | C | C | C | C |
| Close control finding after retest | I | C | **A/R** per policy | C | C |
| Report coverage/audit trail | C | C | R | C | **A/R** |

This table illustrates role separation. For critical controls, implementers can supply evidence, but **must not self-assign PASS and self-approve closure/exceptions**. Small organizations may rely on peer review and automated guardrails while documenting independence limitations.

### 19.2. Control Ownership Is More Than an Email Address

Each owner assignment needs:

- Current role and named individual/group representative.
- Backup owner when the primary is unavailable.
- Authority to change configs, test, and approve.
- Services and security requirements under their accountability.
- Automated review trigger when an owner leaves the team.
- Distinction between **control owner** and **risk acceptance authority**.
- Escalation path when controls FAIL or evidence is missing.
- Review cadence and response SLAs for critical findings.

If a control table lists an owner who is no longer responsible, that is a **governance gap** and must become an audit finding.

### 19.3. Shared Responsibility

Examples:

- Cloud providers secure the underlying infrastructure per their responsibility, but the organization must still configure IAM, networking, keys, or logging under shared responsibility.
- A payment processor vendor operates part of payment handling, yet OrderFlow remains responsible for token usage validation, idempotency, tenant boundaries, and webhook authentication.
- The SOC may own detection rules, but the application team must emit audit events with accurate semantics; if one link breaks, **the end-to-end control can FAIL**.
- The KMS platform may manage keys, but the resilience team must test restores using the proper recovery identity.

Never treat "vendor is certified" or "cloud-managed" as a PASS verdict for customer-owned controls.

### 19.4. Change Control for the Framework

A control is versioned and requires review when:

- Control objective or applicability changes.
- New business data or use cases are added.
- A detection parser changes field semantics.
- Test methods or scanner versions change.
- Evidence sources migrate or become unreliable.
- Regulatory/contractual requirements are confirmed to have changed.
- Threat modeling reveals a new attack path.
- Exceptions are approved, expire, or are revoked.
- Assets/platforms are decommissioned or migrated.
- Remediation alters compensating controls.

**Never delete or overwrite historical assessments when modifying the framework**; retain decision and evidence history so you can tell whether controls genuinely improved or criteria simply changed.

## 20. KPIs and Framework Coverage Verification

### 20.1. Metric Groups

| KPI/KCI | Question answered | Denominator to preserve |
|---|---|---|
| **Inventory completeness** | How many critical assets are inventoried? | Independently discovered/expected critical assets |
| **Requirement mapping coverage** | How many applicable requirements have treatments/controls? | All applicable requirements, not just mapped ones |
| **Control ownership coverage** | How many required controls/units have active owners? | All required units |
| **Control test coverage** | How many applicable units were tested in the period? | All applicable units |
| **Verified control coverage** | How many applicable units actually PASS? | All applicable units |
| **Critical assertion pass** | Are there FAIL/unknown critical controls? | Critical required assertions |
| **Evidence freshness** | Is evidence current for the period and post-change? | Evidence-required units |
| **Source health/quality** | Are scanner/log/cloud source outages detected? | Required sources |
| **Remediation verified closure** | How many findings are fixed and retested? | Cohort findings, not just closed tickets |
| **Risk acceptance validity** | Do exceptions have authority, scope, expiry, and mitigations? | Active/candidate exceptions and bypasses |
| **Review timeliness** | Do control owners review on schedule? | Controls due for review |
| **DR rehearsal effectiveness** | Do mandatory recovery scenarios PASS? | Required scenario units |
| **Unauthorized config drift** | Does live cloud/IaC diverge from approved baseline? | All in-scope resources/scope |
| **Control recurrence** | Do old flaws recur with the same root cause? | Verified closures/trackable cohort |

You do not need every metric on day one. Start with **applicability, ownership, testing, evidence, and verified coverage**, then add operational metrics once pipeline data quality is solid.

### 20.2. Fictional KPI Dataset

An assessment inventories **55 candidate control units**:

- 5 marked N/A with valid evidence and approval.
- 50 applicable units.
- 32 PASS.
- 7 FAIL.
- 6 INCONCLUSIVE.
- 5 NOT_TESTED.

Calculations:

\[
\text{Applicable controls} = 55-5=50
\]

\[
\text{Verified coverage}=\frac{32}{50}\times100\%=64\%
\]

\[
\text{Tested with verdict}=\frac{32+7}{50}\times100\%=78\%
\]

In this example, **6 INCONCLUSIVE** are not counted as tests with a final verdict; if the organization defines "test attempted", 45/50 can be reported separately with a consistent definition.

Further assume 3 of the 7 FAILs have active risk acceptances; keep **7 FAIL** and **64% PASS**. You may report risk disposition separately: **3 of 7 failures accepted under valid conditions**, never "70% compliance".

### 20.3. Critical Failures Must Not Be Masked by Averages

If 90% of controls overall PASS yet **IAM-01 has a critical FAIL** on an admin path or **RES-01 has a critical FAIL** on the payment database, the executive report must highlight it prominently. A **risk-weighted score** may supplement reporting, but never suppress/hide a FAIL on a critical gate.

### 20.4. Designing Audience-Specific Dashboards

**Engineering:** failing assertions, affected assets, changes/versions, remediation owners.

**SOC/IR:** log source coverage, detector efficacy, alert gaps, and incident impact.

**GRC/Assurance:** control mappings, evidence quality, expired exceptions, review deadlines, verified remediation state.

**Business/Risk owner:** top critical risks, residual exposure, required decisions, cost/availability tradeoffs.

**Audit:** requirement/control/evidence/decision chain, timestamps, sample populations, and independence.

Dashboards must support drill-down: **metric → unit → assertion → evidence → verdict → finding → retest**.

## 21. Sample Scoped Security Assurance Report

### 21.1. End-of-Period Report Structure

A report should include:

1. **Executive conclusion** with scope and confidence, never claiming absolute security.
2. **Scope/period**: services, environments, data, and exclusions.
3. **Methodology**: test methods, selection criteria, sampling, evidence sources.
4. **Control population**: candidate, applicable, N/A, unknown applicability.
5. **Results**: PASS/FAIL/INCONCLUSIVE/NOT_TESTED across control units.
6. **Critical findings** and impact levels.
7. **Residual risks/exception decisions** with proper authority and expiry.
8. **Remediation backlog** with owners, deadlines, mitigations, and retests.
9. **Source/evidence quality** and limitations affecting conclusions.
10. **Changes since last assessment**: new assets, controls, and versions.
11. **Actions/decisions required** from leadership/risk owners.
12. **Appendices**: control library, traceability, tests, and evidence manifest.

### 21.2. Illustrative Report

> **Scope:** a simulated assessment for OrderFlow covering 50 applicable control units per the fictional inventory. This is not a real system.
>
> **Overall:** 32 PASS (64%), 7 FAIL, 6 INCONCLUSIVE, 5 NOT_TESTED. 5 N/A units have separate evidence outside the applicable denominator.
>
> **Critical concerns:** a privileged path lacks MFA, restore evidence is insufficient to conclude BIA recovery readiness, and admin logs lack the actor field within test scope. These conditions must not be masked by the overall PASS rate.
>
> **Risk disposition:** three FAILs are assumed to have valid conditional acceptances; they **remain FAIL** for control effectiveness. Other exceptions must be treated as pending if lacking approval/expiry.
>
> **Limitations:** synthetic data, no real production evidence, many tests apply only to pre-production, and scanner/source inventory has known gaps.
>
> **Recommended action:** prioritize fixing privileged IAM and logging, rehearse DR with the recovery identity, reconcile the missing cloud account, execute retests, and update control mappings post-fix.

### 21.3. Do Not Overclaim Beyond Evidence

Never write:

- "OrderFlow achieves ISO/IEC 27001" when this is only a workshop.
- "Payment service is completely secure" based on a subset of controls.
- "No breaches occurred" because SIEM recorded no alerts.
- "100% compliant" after dropping unknowns from the denominator.
- "DR meets RTO" based on backup job SUCCESS.
- "Controls operate continuously" from a single config snapshot.

Instead, write **"verified within assessed scope and period"**, accompanied by evidence, unmet conditions, and limitations.

### 21.4. Claim–Argument–Evidence Assurance Case

~~~mermaid
flowchart TD
    GOAL["Claim: Order API enforces tenant isolation in assessed scope"]
    ARG["Argument: Each in-scope route applies server-side object authorization"]
    P1["Evidence: authorized tenant access test"]
    P2["Evidence: cross-tenant denial tests"]
    P3["Evidence: audit event trace"]
    LIM["Limitation: untested batch/export route"]
    GOAL --> ARG
    ARG --> P1
    ARG --> P2
    ARG --> P3
    ARG --> LIM
~~~

If an export route is untested, the claim must **narrow its scope** or receive an INCONCLUSIVE verdict for the broader objective if export is a required path. An assurance case clarifies **reasoning and limitations**, not report decoration.

## 22. Walkthrough: From Finding to Control, Test, and Closure

### 22.1. Selecting Finding F-05 (Audit Event Missing Actor)

**Step 1 — Condition:** SIEM sample from Admin Portal has event ADMIN_PERMISSION_CHANGE but lacks the actor field.

**Step 2 — Risk:** R-05; investigations of privileged changes may lack attribution; critical action paths may go insufficiently detected.

**Step 3 — Requirement:** REQ-LOG-01 mandates security events include actor/action/resource/outcome.

**Step 4 — Control:** LOG-01; control unit **CU-LOG01-AS13-PROD**.

**Step 5 — Assertion:** synthetic privileged change events must preserve the actor field from source through collector to SIEM; required detector/alert routing if within the control objective.

**Step 6 — Test plan:** emit a safe event with a test principal, trace ID at source, collector, and index; verify parser mapping, lag, duplicates, and alert routing.

**Step 7 — Evidence:** EV-LOG-2026-021 shows `actor_field_present=false` in the simulated environment.

**Step 8 — Verdict:** FAIL within test scope; do not generalize that all logs across all periods lack actors.

**Step 9 — Remediation:** fix source schema/parser, add synthetic regression tests and alerts for missing fields/source silence, assign SOC/Platform owner.

**Step 10 — Retest:** generate a new event, reconcile full fields, alerts, timestamps, and affected source inventory.

**Step 11 — Closure:** mark CLOSED_VERIFIED only when required assertions PASS in the new scope; retain prior FAIL in history.

### 22.2. Before/After State Comparison Example

| Attribute | Before remediation | After fix deployed | After retest PASS |
|---|---|---|---|
| Condition | Missing actor | Parser fixed | Actor/source-to-SIEM verified |
| Evidence | EV-LOG-021 FAIL | Deployment diff, insufficient | EV-LOG-022 PASS + trace |
| Finding | OPEN | FIX_IMPLEMENTED | CLOSED_VERIFIED |
| Control verdict | FAIL | Do not auto-flip to PASS | PASS_WITH_SCOPE |
| Assurance report | Known critical gap | Pending verification | Improvement with history/limitations |

A release ticket marked **Done** in the middle column is insufficient to update the control verdict.

### 22.3. Harder Example: F-04 (Backup SUCCESS, Restore Unknown)

**Known:** backup job completed; object exists.

**Unknown:** decrypt with recovery role, service startup, data integrity, RTO/RPO, and post-restore logging.

**Assessment:** "restore failure" condition is **not confirmed**; verdict for RES-01 is **INCONCLUSIVE or NOT_TESTED** depending on executed methods. Do not call it FAIL solely for lacking an exercise, unless the criterion explicitly mandates a timely restore exercise and evidence confirms it was not performed.

**Action:** pick an approved recovery scenario, create synthetic data, test backup/restore with proper KMS/IAM permissions, record T0/Tservice/Tdata, expected vs actual, and business/security gates.

**Conclusion:** only after a representative restore can you state whether the control passes/fails in the tested scenario.

## 23. Case Study A: Great-Looking Framework Missing a Cloud Account

### 23.1. Scenario

The team submits a report showing **95% controls PASS**, yet the asset inventory only lists cloud accounts in IaC. A new cloud account created manually for a vendor trial now holds production data and service roles; this account is not onboarded to scanners, SIEM, or backups.

### 23.2. What Went Wrong?

- **Population defect:** denominator omits required assets.
- **Scope/applicability defect:** new service alters data/control boundaries.
- **Evidence defect:** absence of evidence is not PASS.
- **Governance defect:** account creation does not trigger control onboarding.
- **Reporting defect:** 95% applies only to known assets, not all of production.

### 23.3. Actions

1. Reconcile inventory via independent cloud organization/account enumeration.
2. Confirm owner/data classification and in-scope requirements.
3. Create new control units for IAM, INF, LOG, DAT, RES, VUL, TPR.
4. Mark units lacking evidence as NOT_TESTED/INCONCLUSIVE.
5. Prioritize containment if open public/privileged boundaries are found.
6. Perform baseline onboarding and synthetic checks.
7. Adjust current-period KPIs or issue a versioned restatement with rationale.
8. Add guardrail: account creation → mandatory baseline/control enrollment.
9. Do not rewrite dashboard history to say "previously PASSED".
10. Use post-change reviews to prevent new accounts from slipping through.

**Lesson:** **population** completeness must be verified independently; never evaluate a framework solely by the controls a tool happens to see.

## 24. Case Study B: Risk Accepted Yet Control Remains FAIL

### 24.1. Scenario

Admin Portal has a local login not enforcing MFA. The risk owner signs a 14-day exception for a vendor migration, backed by tested network isolation and session logging. The GRC dashboard counts exceptions as PASS, showing IAM at 100% compliant.

### 24.2. Accurate Assessment

| Component | Result |
|---|---|
| Primary IAM-01 | **FAIL** within local admin scope |
| Compensating network control | PASS_WITH_SCOPE if tested on exact path |
| Session monitoring | PASS_WITH_SCOPE if event/alert tests pass |
| Risk decision | APPROVED_ACTIVE for 14 days if authority, dates, scope are valid |
| Residual risk | Still exists; must be assessed by service criticality |
| Compliance conclusion | Depends on applicability/obligations; does not flip to PASS |
| Remediation | Incomplete; requires owner, milestones, and retest |
| Reporting | Control FAIL + valid time-bound risk acceptance, kept as two distinct dimensions |

### 24.3. After Expiry

If migration remains unfinished and vendor access stays active:

- The expired decision is no longer valid.
- Requires policy-based review/escalation and guarded runtime restrictions.
- Never silently auto-renew or backdate.
- For a new approval, the risk owner must review current scope, threats, and mitigation evidence.
- Once MFA is fixed, remove the bypass and retest privileged paths before verified closure.

**Lesson:** risk acceptance is a **governance decision**, not proof of implementation effectiveness. Conflating the two strips a framework of its assurance value.

## 25. Case Study C: Backup "Succeeded" Yet Restore Failed

### 25.1. Scenario

The Payment service database has daily backup objects. After a key rotation, the recovery account only has permissions for KMS key K1, whereas new data is encrypted with K2. A restore drill fails to decrypt the latest data.

### 25.2. Assurance Chain

| Step | Result |
|---|---|
| Requirement | REQ-DR-01: service recovery per BIA |
| Risk | R-06: backup cannot be restored |
| Controls | RES-01, DAT-04, RES-02 |
| Backup job | PASS per job criterion |
| Restore decrypt | **FAIL** in exercise |
| Business recovery | Unmet due to data unavailability |
| Security gate | KMS least privilege/restore path needs fixing |
| Finding | Owners: Security Platform + Resilience |
| Remediation | Appropriate KMS grants, backup/key lifecycle, and restore retest |
| Closure | Measure full RTO/RPO, integrity, IAM/logging before VERIFIED |

### 25.3. Avoid Quick Fixes Using Wildcards

Do not grant the recovery role access to all KMS keys just to make the test PASS. Grant **least privilege to the exact key/data/cross-account path**, verify deny tests for unauthorized principals, and keep audit logs. Once retested, add a release/change gate linking key rotation and DR.

**Lesson:** a backup control and a recoverability control require distinct assertions. Existing backup objects do not prove data is recoverable.

## 26. Capstone Exercise: Completing the Package End-to-End

### 26.1. Learner Assignment

For the OrderFlow scenario, prepare a framework review as if presenting to a security assurance board. The board must be able to **trace any claim down to tests and evidence**, while clearly seeing unmet controls.

**Part A — Context and Risks**

1. Define in-scope/out-of-scope and assumptions needing verification.
2. List at least **the 14 given assets plus 5 additional assets/access paths**.
3. Draw a trust boundary/architecture diagram showing Internet, tenant, workload, privileged administration, vendor, and recovery domains.
4. Write 12 risk records, each with an impact rationale and fictional owner.
5. Prioritize 3 top risks by threat/exposure/business impact, recording missing data that cannot be guessed.
6. Document at least 12 security requirements with sources and applicability.

**Part B — Framework Design**

7. Select and detail **at least 12 controls** across different domains.
8. Write **at least 4 full control cards**, each with assertions, unit population, owner, test methods, evidence, frequency, and review triggers.
9. Map **risk → requirement → control → assertion**, ensuring no high/critical risk lacks a treatment decision.
10. Create control units for at least **two controls applied across multiple assets**.
11. Document RACI and explain how implementers are separated from assessors/risk approvers.
12. Define how to version the control library when requirements or scope change.

**Part C — Assurance Tests and Evidence**

13. Create **10–15 test cases** including at least 5 negative tests.
14. Prepare an evidence manifest, flagging **synthetic** evidence.
15. For findings F-01..F-12, assign initial verdicts strictly according to what is proven.
16. Reconcile population against the fictional cloud/service inventory; do not omit AS-07/AS-11 just because scanners skipped them.
17. Pick one multi-unit control and prove why the overall control is not PASS when one unit is FAIL or unknown.
18. Draft an end-to-end path for LOG-01 distinguishing collector health from event fidelity.
19. Draft a recovery test spec for RES-01 distinguishing backup jobs from restores.
20. Create an evidence gap record and describe the follow-up verification procedure.

**Part D — Decisions, Remediation, and Reporting**

21. Open at least **4 remediation records** with owners, priorities, actions, retests, and fictional deadlines.
22. Create an exception request leaving it **PENDING** unless simulating valid approval; explain finite expiry and compensating tests.
23. Compute KPIs on the 55/5/50/32/7/6/5 dataset; do not add accepted risks to PASS.
24. Write a 250–400 word executive summary focusing on **risks and required decisions**, not just coverage %.
25. Build an assurance case for APP-01 or RES-01 with claim/argument/evidence/limitations.
26. Build a change trigger: suppose a new cloud account appears; identify controls/units/evidence to add.
27. Propose 5 preventive improvements across CI/CD, IdP, cloud account onboarding, SIEM, and DR.
28. Define **project exit criteria** and a transparent list of unresolved risks.

### 26.2. Demo Scenarios Showing Real Flow

Presenters choose two scenarios to demonstrate:

**Demo 1 — APP-01:** from REQ-AUTHZ-01 → APP-01 card → test case T-AUTHZ-02 (tenant A cannot read order B) → synthetic request/response → verdict → remediation plan on FAIL → retest.

**Demo 2 — RES-01:** from REQ-DR-01 → RES-01 → recovery account/KMS/backup dependencies → restore/decrypt test → business/security acceptance measurement → PASS/FAIL/unknown per scope → findings.

For each demo, an independent reviewer may ask: **"What output proves the claim, in which environment, and when was it tested?"** Simply answering "scanner was green" or "checked the box" fails the demo.

### 26.3. Tough Questions the Board Might Ask

- If a service is missing from CMDB yet running in the cloud, how does the framework detect and add it?
- Who approves risk exceptions and how do you know they still hold authority?
- Under what conditions can staging test evidence apply to production?
- Why not use averages to mask a critical IAM/DR FAIL?
- When a scanner goes offline, does the control automatically flip to PASS?
- Does a vendor SOC report cover a newly added API integration?
- If the baseline policy changes, should last period's PASS results be rewritten?
- When a control unit lacks evidence due to a collector error, which status applies?
- Should a KMS key be automatically locked on exception expiry if it serves DR?
- A fix merged, yet production still runs an old image digest; is the finding closed?
- Where is proof stored that data isn't duplicated upon payment event replay?
- Why must recovery time be measured until **business and security acceptance** is achieved?

Passing answers require **methodology, conditions, evidence, and limitations**, not merely reciting definitions.

## 27. Self-Check Questions and Answers

**Q1.** Does having a list of 100 security controls from a reference standard count as an assurance-ready control framework?

**Suggested answer:** No. It lacks applicability, owners, risk/requirement mappings, tests, evidence, scope, verdicts, findings, and lifecycle governance.

**Q2.** A control PASSES on AS-02 but is NOT_TESTED on AS-13. Can you record overall PASS for APP-01 if both belong to the required population?

**Answer:** No. Aggregate according to criteria and show each unit; full scope is not yet proven.

**Q3.** A vulnerability scanner does not see a new account. Does that prove the account is vulnerability-free?

**Answer:** No. That is an inventory/source coverage gap; reconcile accounts and add controls before concluding.

**Q4.** A negative authz test in staging FAILS. Can you conclude production customer data has been leaked?

**Answer:** Not automatically. It proves a control defect in the staging test; verify production deployment/paths and incident evidence separately.

**Q5.** Backup job SUCCEEDS, no restore test. Does RES-01 PASS?

**Answer:** No. Restore may still fail due to KMS, permissions, corruption, compatibility, or missing data. Choose NOT_TESTED/INCONCLUSIVE depending on the criterion and evidence.

**Q6.** A control is deployed via IaC, yet runtime policy was manually overridden. Which evidence should be used?

**Answer:** IaC proves intended state only; collect effective-state exports, allow/deny tests, and drift trails to verify runtime.

**Q7.** An owner clicks "accept risk" on a failing IAM-01; can it raise 32 PASS units to 33?

**Answer:** No. Risk disposition is separate from the primary control verdict; verified coverage remains unchanged.

**Q8.** Why are negative tests needed beyond happy-path workflow tests?

**Answer:** Many security objectives require **blocking unauthorized behavior**. Happy-path testing only proves legitimate functionality works.

**Q9.** If a control library uses short IDs that get renumbered on every review, what happens?

**Answer:** Traceability/history breaks; findings, evidence, and metrics become incomparable. Maintain stable IDs and versioning.

**Q10.** A log test shows a security event reaching SIEM without the actor field. Does LOG-01 PASS?

**Answer:** No if actor is a required field; fix the source/parser and retest, reporting FAIL within the tested scope.

**Q11.** A vendor has an independent audit report. Can all third-party controls be marked PASS?

**Answer:** No. Inspect report scope, period, exceptions, subservices, and customer-side responsibilities, especially for new integrations.

**Q12.** Given 55 candidate units, 5 valid N/A, leaving 50 applicable: 32 PASS, 7 FAIL, 6 INCONCLUSIVE, 5 NOT_TESTED. What is coverage?

**Answer:** Verified coverage = 32/50 = **64%**; tested with final verdict = 39/50 = **78%** under Section 20's metric definition.

**Q13.** A control card is accurate, yet evidence expired after a key rotation. What is the verdict?

**Answer:** Requires reassessment; likely INCONCLUSIVE for the current claim if evidence is no longer representative. Do not keep PASS indefinitely.

**Q14.** Why shouldn't you clone hundreds of controls from a standard before knowing the system?

**Answer:** It creates redundant, irrelevant controls lacking owners/tests, distorts coverage, and wastes effort. Base selection on objectives, risks, applicability, and obligations.

**Q15.** After retesting, finding F-05 PASSES for one event class. Can you conclude all logging/detection controls worked throughout the quarter?

**Answer:** No. Conclusions are bounded by event class, source, period, and method; ongoing tests and source coverage are required for operating effectiveness.

**Q16.** If a system begins handling more sensitive data, must risks/controls/tests change?

**Answer:** Yes. Data class/criticality changes are material changes requiring risk, applicability, control, evidence, and exception reviews.

## 28. 100-Point Project Grading Rubric

| Criterion | Max points | Quality indicators |
|---|---:|---|
| **1. Scope & asset population** | 12 | In/out scope, owners, data, trust boundaries, missing sources |
| **2. Risk & requirement analysis** | 14 | 12 scenarios, requirement sources, applicability, priority rationale |
| **3. Control library design** | 16 | At least 12 controls, 4 full cards, stable IDs, taxonomy |
| **4. Traceability completeness** | 10 | Risk↔requirement↔control↔assertion↔unit properly linked |
| **5. Test design & negative scenarios** | 12 | Adequately scoped test matrix, positive/negative, criteria, and safety |
| **6. Evidence quality & verdicts** | 12 | Provenance, confidence, freshness, honest FAIL/unknowns |
| **7. Gap/remediation & exceptions** | 8 | Owners, priorities, due/retests, time-bound risk decisions |
| **8. Governance & CI/operations** | 6 | RACI, changes, drift, SoD, ownership lifecycle |
| **9. Metrics & reporting** | 6 | Independent denominator, KPIs, critical gaps, and limitations |
| **10. Presentation & reproducibility** | 4 | Reviewer can trace a claim to evidence and rerun test plans |
| **Total** | **100** | Evaluates both content and verifiability |

### 28.1. Non-Compensable Failures

Even with a high total score, the simulated assurance project **cannot pass** if:

- The report claims the entire system PASSES from a few unrepresentative tests.
- Production evidence is fabricated without labeling it synthetic.
- ACCEPTED_RISK is counted into control PASS.
- Missing assets/unknowns are dropped from the denominator without applicability evidence.
- Restore is marked PASS solely from backup job logs.
- "Certified/legally compliant" is claimed without basis.
- Penetration testing or fault injection is performed without authorization.
- A critical control cannot be traced from requirement to test/evidence.

These errors undermine the essence of **evidence-based assurance**, not merely document formatting.

### 28.2. Suggested Evaluation Tiers

- **90–100:** Consistent framework, verifiable demo, explicit limitations, and justified improvements.
- **75–89:** Solid foundation with minor non-critical coverage/evidence gaps.
- **60–74:** Structured control library, yet weak testing/ownership/traceability.
- **Below 60:** Paper checklist lacking risk/evidence/rationale.

This grading scale is a **classroom rubric**, not an international maturity assessment or professional certification.

## 29. Completing the Project Without Real Cloud Systems

### 29.1. Minimal Lab with Synthetic Data

Can be completed completely offline or with simulated documents:

1. Draw an asset/service/trust-boundary diagram.
2. Build risk/requirement/control tables in Markdown/YAML/CSV as fits your learning environment.
3. Define 2 tenants A/B and fictional orders.
4. Create sample test records illustrating defined allow/deny outcomes.
5. Simulate IAM policies—one with a wildcard and one least-privileged.
6. Generate synthetic log events, with one sample missing the actor.
7. Create an image digest record and simulate a deploy mismatch.
8. Create a backup job log and a separate restore rehearsal result.
9. Mark untested items **NOT_TESTED**; do not invent PASS.
10. Create findings/pending exceptions and calculate coverage on fictional numbers.

If you have a Java/Spring test harness in an authorized environment, you can demonstrate object authorization via unit/integration tests using synthetic data. No real data or public API calls are needed.

### 29.2. Sample Data Fixtures

~~~yaml
training_only: true
tenants:
  - id: "tenant-A"
    synthetic_orders: ["A-001", "A-002"]
  - id: "tenant-B"
    synthetic_orders: ["B-001"]
identities:
  - id: "customer-A"
    role: "customer"
    tenant: "tenant-A"
  - id: "customer-B"
    role: "customer"
    tenant: "tenant-B"
  - id: "support-A"
    role: "support"
    tenant_scope: ["tenant-A"]
expected_authz:
  - actor: "customer-A"
    resource: "A-001"
    action: "read"
    outcome: "allow"
  - actor: "customer-A"
    resource: "B-001"
    action: "read"
    outcome: "deny"
  - actor: "support-A"
    resource: "B-001"
    action: "export"
    outcome: "deny"
~~~

This fixture supports writing test plans and contract tests. **Never call expected results observed evidence** without executing an actual test harness. Simulated observed results may be recorded under the label TRAINING_SIMULATION, documenting the tool and generation method.

### 29.3. Safe Incident/DR Simulation

To practice assurance, you do not need to break a real database. Create a **synthetic restore exercise report** recording:

- Fictional input backup snapshot.
- Recovery identity and sample key policy.
- Simulated KMS decrypt failure condition.
- Expected/observed business recovery times.
- Data integrity assertions and limitations.
- Finding/owner/retest plan.

If you have a learner-owned lab environment, you may perform restores on authorized synthetic data; deploying production infrastructure is not required.

## 30. Common Mistakes and How to Catch Them in Reviews

| Anti-pattern | Symptom | Project fix |
|---|---|---|
| **Checkbox framework** | Many controls without assertions/evidence | Every critical control requires tests and an owner |
| **Framework-first without risk** | Copying standards without threat scenarios | Start from assets, BIA, and applicability |
| **Unstable control IDs** | IDs change on every export | Stable IDs + versioning and linked references |
| **Overlap with unclear ownership** | Multiple teams score one control differently | Assign an accountable owner, keep unit-specific implementers |
| **Unclear scope** | "MFA PASS" without listing privileged paths | Applicability predicates and inventory completeness |
| **Untrustworthy evidence sources** | Screenshots lacking period, environment, actor | Provenance, timestamps, source/test metadata |
| **Scanner green = security green** | Tool misses a new account | Inventory reconciliation and missing-source alerts |
| **Positive-only testing** | Checking only HTTP 200 | Negative abuse/authz paths |
| **Backup = DR** | Backup objects exist, never restored | RTO/RPO, decrypt, data/business tests |
| **Accepted risk = PASS** | Dashboard adds exceptions to control coverage | Separate risk disposition and effectiveness |
| **Missing test = N/A** | Dropping units missed by scanners from denominator | NOT_TESTED/INCONCLUSIVE and validation |
| **No change integration** | Last year's PASS reused for a new release | Review triggers, evidence freshness |
| **Ticket Done = verified closed** | Fix merged, runtime undeployed | Retest actual affected population |
| **Evidence hoarding** | Storing excessive sensitive data | Data minimization, ACLs, retention |
| **No critical gate classification** | 95% PASS masks an open admin path | Highlight critical FAILs and risk-owner decisions |
| **Untested compensating controls** | Enabled WAF rule assumed effective | Controlled negative/positive tests, bypass analysis |
| **Paper owners** | Control owner left the company | Ownership reconciliation and escalation |
| **No CAPA** | Same IAM drift recurs repeatedly | Fix provisioning/IaC root cause |
| **Claiming certification** | Calling standard mapping "compliant" | Conclude strictly within scope/period and requirements |
| **KPI gaming** | Removing FAIL/unknown from denominator | Independent required population and audit trail |

## 31. Pre-Reporting Framework Acceptance Checklist

### 31.1. Context and Requirements

- [ ] Project charter defines objectives, assumptions, service owners, constraints, and safety.
- [ ] Inventory covers cloud/IAM/runtime/data/CI/SIEM/DR/vendors in scope.
- [ ] Data classification, trust boundaries, and business criticality/BIA exist.
- [ ] Unclear assets/paths are marked UNKNOWN, never defaulted to N/A.
- [ ] Risk register contains credible scenarios, impacts, and evidence assumptions.
- [ ] Security requirements include sources, versions, applicability, and owners.
- [ ] High/critical risks have treatment/control mappings or transparent risk decisions.
- [ ] No certification or applicable legal obligation inferred merely from a standard's name.

### 31.2. Control Framework and Assurance Design

- [ ] Taxonomy, stable IDs, versioning, and owners exist.
- [ ] Control statements describe testable behaviors/conditions, not slogans.
- [ ] Every critical control has assertions and suitable test methods.
- [ ] Control applicability/units define population and scope.
- [ ] Test catalog includes positive/negative cases where appropriate.
- [ ] Test methods include safety, preconditions, expected/observed results.
- [ ] Evidence contract specifies source, timestamp, artifact version, quality, retention, and limitations.
- [ ] Separation of duties exists, or independent-review limitations are noted.
- [ ] Traceability maps risk→requirement→control→assertion→evidence.
- [ ] Appropriate CI/CD, IaC, change/release, and runtime triggers exist.
- [ ] Build-time scanner PASS is not substituted for runtime effective-state evidence.
- [ ] Third-party/shared-responsibility controls have clear owners and scope.
- [ ] Backup/DR includes restore exercises, not just backup job status.

### 31.3. Results, Remediation, and Governance

- [ ] Verdict taxonomy PASS/FAIL/INCONCLUSIVE/NOT_TESTED/N/A applied consistently.
- [ ] Synthetic tests are never reported as production evidence.
- [ ] FAIL/INCONCLUSIVE evidence is not flipped to PASS due to exceptions.
- [ ] Coverage denominator comes from required applicable units, with N/A verified.
- [ ] Critical FAIL/unknowns are highlighted rather than hidden by means.
- [ ] Findings specify criterion, condition, evidence, risk, owner, action, and retest.
- [ ] Remediation priority considers threat/exposure/impact/control confidence.
- [ ] Risk exceptions have authority, scope, finite expiry, mitigation evidence, and review triggers.
- [ ] No unauthorized runtime bypass is retroactively approved.
- [ ] FIX_IMPLEMENTED is separated from CLOSED_VERIFIED.
- [ ] Root cause/preventive actions have owners and regression checks as needed.
- [ ] Assessment history/versioned decisions are preserved without rewriting history.
- [ ] Data privacy and secrets are protected in evidence artifacts.

### 31.4. Reporting and Demo

- [ ] Report contains executive conclusion, scope, methodology, results, limitations.
- [ ] You can pick a critical control and drill down to tests/evidence.
- [ ] KPIs define units, denominators, periods, and data sources.
- [ ] Accepted risks are not added to verified control PASS.
- [ ] Missing sources/asset populations are reported transparently.
- [ ] Top critical risks and required decisions are listed.
- [ ] Rollback/restore/incident-handling paths exist for critical gaps.
- [ ] Plan exists to update the framework when assets, threats, requirements, and policies change.
- [ ] Demo uses synthetic/authorized data without unauthorized system exploitation.
- [ ] Assessors can inspect evidence, methodology, and rationale for every conclusion.

## 32. Scaling the Project to Continuous Assurance

Once the minimum viable framework works, expand according to risk rather than simply multiplying control counts:

### 32.1. Automating Population and Evidence Health

- Cloud account/workload discovery from authoritative sources.
- Reconcile asset owners and mandatory controls upon creation.
- Detect source silence, scanner coverage gaps, and stale evidence.
- Event-driven reassessment when IAM/keys/network/API/data flows change.
- Pin evidence to exact artifact/runtime versions.
- Track expired exceptions and unapproved bypasses.
- Monitor CI/CD policy bypasses and emergency reviews.
- Build dashboards with **source traceability**, not just aggregate scores.

### 32.2. Assurance Across the Development Lifecycle

~~~mermaid
flowchart LR
    RISK["Risk + changing context"] --> REQ["Requirements / obligations"]
    REQ --> LIB["Versioned control library"]
    LIB --> BUILD["Design / build / release gates"]
    BUILD --> RUN["Runtime assertions and evidence"]
    RUN --> VER["Verdict and uncertainty"]
    VER --> FIND["Finding / exception / remediation"]
    FIND --> TEST["Retest and preventive action"]
    TEST --> LIB
    RUN --> REPORT["Risk + assurance reporting"]
    REPORT --> RISK
~~~

Each cycle must record what is new:

- Changed assets and data flows.
- New risks or threat intelligence.
- Revised baseline/control versions.
- Increased/decreased test coverage and evidence quality.
- New findings, recurring root causes, and expired exceptions.
- What has been proven compliant versus what remains unverified.

### 32.3. Distinguishing Framework Maturity from Assurance Results

A maturing framework may **uncover more FAILs** due to better coverage; that does not necessarily mean security posture worsened. Evaluate together:

- **Framework capability:** inventory, owners, automation, evidence lineage, QA.
- **Control effectiveness:** within current population, which assertions pass/fail.
- **Risk disposition:** residual risks, acceptances, mitigations, and remediation.
- **Assurance confidence:** how representative and timely the evidence is.

Never equate **fewer findings** with **stronger security posture**; a scanner might simply have lost a source.

## Conclusion

**Building a control framework** means building an operational mechanism connecting **risks and requirements to verifiable controls**. A library of 31 control candidates is only raw material. Real value comes from accurately identifying assets and data, classifying applicability, assigning owners, writing assertions/tests, collecting trustworthy evidence, reporting honest verdicts, and driving deviations to verified closure.

In the **SECURITY_SECURITY_ASSURANCE** module, the project output must establish an end-to-end traceability chain: **business/security objective → threat scenario → requirement → control → affected unit → test → evidence → PASS/FAIL/INCONCLUSIVE/NOT_TESTED → finding/exception → remediation → retest → assurance reporting**. When learners can take any critical claim and show what evidence supports it, what evidence is missing, who is accountable, and when it must be reassessed, they have grasped the foundation of **continuous security assurance**—rather than merely holding a control list that looks complete on paper.
