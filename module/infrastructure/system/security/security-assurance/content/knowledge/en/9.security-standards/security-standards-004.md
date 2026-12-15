# System-Specific Security Standards: From General Requirements to Evidence-Backed Controls

## Learning objectives

After this lesson, learners can:

1. Explain a **system-specific security standard** and distinguish it from policies, reference frameworks, shared baselines, operational procedures, and technical guidelines.
2. Define a system's scope, environments, data types, trust boundaries, and **the system's share of responsibility versus the platform or provider**.
3. Translate organization-level requirements and risk assessment results into **mandatory clauses with pass/fail criteria and accountable owners** for a specific system.
4. Link each clause to a **security control, implementation approach, testing, audit evidence, findings, and remediation plans**.
5. Draft a system-specific standard template for an application/API covering authorization, cryptography, secrets management, logging, release, and recovery.
6. Manage exceptions, environmental differences, architectural changes, shared controls, and **residual risk** under proper authority.
7. Design **pre-release and continuous operational** compliance checks, while stating assurance conclusions without overclaiming beyond the evidence.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal does not stop at writing security requirements. A system must **substantiate with evidence** that those requirements are met through risk analysis, security controls, testing, auditing, and finding remediation. A system-specific standard forms the vital bridge between organization-level policy and controls **that can actually be assessed on a concrete system, version, and environment**.

## 1. What does "system-specific standard" mean?

A **system-specific security standard** is a set of technical and operational requirements **defined for a specific system or a clearly characterized class of systems**, derived from organizational policies, business needs, legal/contractual requirements, data, architecture, and risk assessment results.

The standard answers: **"Within this system's scope, what must be met at a minimum, who is accountable, and how is it verified?"**

For example, an organizational policy states:

> Services processing sensitive customer data must enforce appropriate, verifiable access controls.

The system-specific standard for **Partner Invoice API** might translate this into:

> Every invoice read, export, and edit operation must check permissions against the **exact resource and tenant server-side**; negative tests must prove a tenant A account cannot access tenant B data across all active API routes.

One statement is a **broad protective principle**; the other is a **requirement with scope, verifiable behavior, and pass criteria**. Issuing the second statement does not prove compliance by itself: running controls, tests, and corresponding evidence are required.

### 1.1. Document layers that should not be conflated

| Layer | Question answered | Example |
|---|---|---|
| **Security policy** | What does the organization mandate or commit to? | Customer data must be protected from unauthorized access |
| **Reference framework/catalog** | Which objective and control groups exist to select from and evaluate? | Access control, logging, and recovery requirement groups |
| **Shared standard/baseline** | What is the minimum technical bar for an asset/technology class? | Approved TLS configs; secrets management rules |
| **System-specific standard** | Which requirements must a specific system satisfy, on which components/flows? | Object-level authorization across all invoice read paths |
| **Procedure/runbook** | Who executes each step and how are errors handled? | Provisioning service accounts, rotating keys, handling findings |
| **Implementation/configuration** | How does the system actually operate? | IAM policies, authorization middleware, gateway configs |
| **Assurance evidence** | What proves the control operates within scope? | IDOR tests, production configs, deployment records, access reviews |

An organization may reference document families such as **ISO/IEC 27001/27002, NIST SP 800-53, or OWASP ASVS** to build its methodology or requirement catalog. However, **referencing a framework does not mean certification is achieved, the entire standard is satisfied, or controls are secure**. When citing a specific edition, check the active version and real scope in internal governance rules.

### 1.2. "System-specific" does not mean only "OS-specific"

This phrasing can be misunderstood as a Linux or Windows configuration standard. Here it carries a broader meaning: a standard for a **clearly identified service, application, platform, data system, or integration system**.

A system-specific standard typically **inherits**:

- Organization-wide requirements applicable to all systems.
- Technology-type baselines: web apps, APIs, databases, containers, endpoints, cloud infrastructure.
- Enhanced requirements driven by **system criticality, data classification, and unique risk scenarios**.

For example, a public lookup service and a funds transfer execution system may both apply an API baseline, yet the transfer system needs **business invariants, separation between approval and execution, duplicate-processing prevention, reconciliation, and decision traceability**. One cannot copy a server hardening checklist and claim the funds transfer workflow is protected.

## 2. Starting with system scope and security objectives

A standard lacking clear scope creates two hazards: **testing the wrong subject** or **drawing overly broad conclusions**. Before writing clauses, define what the system is and what it depends on.

### 2.1. System identification profile

| Information | Verification question | Illustrative example |
|---|---|---|
| **System ID and purpose** | Which system, serving what goal? | `SYS-INVOICE-01` – Partner Invoice API |
| **System owner** | Who bears overall accountability for scope and evidence? | Head of Billing Platform |
| **Data/business owner** | Who defines value, classification, and consequences? | Billing Business Owner |
| **Data and criticality** | Which customer, invoice, key, or audit data exists? | Sensitive invoices, tenant-scoped data exports |
| **Components** | Which APIs, DBs, caches, queues, workers, batches, pipelines? | API v2, export worker, DB, object storage |
| **Environments** | Production, staging, sandbox, and where does real data live? | Production, plus staging using synthetic data |
| **Trust boundaries** | Who can influence inputs, transmit data, or grant permissions? | Partner → API → DB; API → export storage |
| **Dependencies** | Which IdP, KMS, cloud, vendor, and shared platforms? | Identity service, managed DB, object storage |
| **Inherited standards** | Which shared baselines/policies apply? | API, IAM, storage, and logging baselines |
| **Timeframe** | From which version does the standard apply, when reviewed? | Release 2026-11 onward; reviewed on changes |

### 2.2. Illustrative boundary diagram

```mermaid
flowchart LR
    P["External partner"] -->|"HTTPS / token"| G["API Gateway"]
    G --> A["Invoice API"]
    A --> I["Identity service"]
    A --> D[("Invoice DB")]
    A --> Q["Export queue"]
    Q --> W["Export worker"]
    W --> O[("Object storage")]
    O --> R["Report downloader"]
    A --> L[("Audit / monitoring")]
    W --> L
    C["CI/CD"] -. "Deploy" .-> A
    C -. "Deploy" .-> W
```

The diagram shows the standard must cover multiple **access paths**. TLS from partner to gateway does not automatically enforce data read authorization at the API. API permission checks also do not automatically protect **exported report files** flowing through object storage and a separate download path.

### 2.3. Scope must include secondary assets and flows

When defining requirements, examine:

1. **Primary paths:** Request/response, resource create/edit/view, executing business actions.
2. **Background paths:** Batch jobs, message queues, scheduled tasks, data syncs, and retry handling.
3. **Copies:** Caches, logs, exports, snapshots, backups, test data, analytics systems.
4. **Permissions and capabilities:** User accounts, service accounts, tokens, keys, admin roles, and deploy rights.
5. **Providers/inherited parts:** Cloud, identity provider, HSM/KMS, CDN, email, or reporting.
6. **Lifecycle:** Data creation, transmission, storage, processing, sharing, recovery, retention, and deletion.

A system-specific standard may explicitly mark items **not applicable**, but must include rationale, scope, and workflow approval. **Omitting a component from a diagram is not proof that it does not exist.**

## 3. Selecting requirements based on policy and risk

Do not start by copying hundreds of template clauses. Select requirements by combining:

- **Organization-level policies** and approved technical standards.
- **Business objectives:** Right recipient, right amount, no data leaks, service meets operational targets.
- **Data classification:** Sensitivity, privacy, retention periods, and processing locations.
- **Threat model and risk scenarios:** Object-level auth flaws, replay, lost logs, misconfigurations, lost keys, inability to restore.
- **Architecture and technology:** APIs, JVM/Java backends, queues, databases, cloud infra, storage, and CI/CD.
- **Contractual commitments or mandatory rules:** Identify only obligations **that truly apply** after review by authorized functions.
- **Operational constraints and resources:** Platform dependencies, vendor rights, automation level, testing and recovery capabilities.

### 3.1. Three requirement categories

| Category | Characteristics | Example |
|---|---|---|
| **Mandatory inherited** | Applies from shared policies or baselines | Manage secrets through approved system; no hardcoding |
| **Risk-based enhancement** | Added due to system-specific value/behavior | Dual independent roles for approving and executing refunds |
| **Justified tailoring or N/A** | General requirement unsuitable, or approved equivalent safeguard needed | No direct user accounts, so user session controls replaced with appropriate service-identity controls |

Do not arbitrarily assign *not applicable* to difficult clauses. There must be **technical/business rationale, an assessor, a decision, a review date, and supporting evidence**. If the organization lacks authority to waive a legal/contractual mandate, recording an internal "exception" does not make that obligation disappear.

### 3.2. Example moving from scenarios to requirements

| Risk scenario | Security objective | Requirement needed in standard |
|---|---|---|
| Partner alters ID to download another tenant's invoice | Confidentiality and proper authority | All data view/export paths must enforce object-level authorization |
| Two workers reprocess the same payment event | Transaction integrity | One business request produces at most one valid payment effect; retries/replays must be tested |
| App account can decrypt all tenants' data | Bound data and key scope | IAM/KMS must restrict decrypt capability by exact purpose and scope |
| Pipeline deploys an image bypassing approval | Software integrity | Production artifacts and configs must trace to approved source/build/change |
| DB loses data and backups cannot be opened | Resilience | Must test restores including key access, meeting approved RPO/RTO |
| Unable to tell who modified recipient details | Accountability | Sensitive events need a protected audit trail linking identity and transaction |

The standard should state **verification cases**, not just configuration rules. For instance, "MFA enabled" does not prove the API checks per-invoice rights; "backups exist" does not prove timely recovery.

## 4. Writing verifiable standard clauses

A good clause is **specific, enforceable, owned, has pass/fail criteria, and produces evidence**.

### 4.1. Recommended structure

| Attribute | Meaning |
|---|---|
| **Requirement ID** | Stable code, e.g., `SYS-INV-AUTHZ-01` |
| **Objective and rationale** | Which asset/risk motivates the requirement |
| **Mandatory statement** | Required behavior or state; avoid undefined "secure", "strong", "adequate" |
| **Scope of applicability** | Components, data, roles, environments, versions, and processing paths |
| **Pass criteria** | Observable conditions and results; if thresholds exist, define units/source |
| **Verification method** | Config inspection, negative/positive tests, reviews, scans, restore drills, or log observation |
| **Control owner** | Who operates/designs the security control |
| **System/risk owner** | Who owns the related scope and risk |
| **Evidence** | Result ID, build/config, run date, outcome, and limitations |
| **Exceptions or dependencies** | Basis for N/A, inherited controls, risk acceptance, or deadlines |
| **Reassessment cycle/triggers** | Which changes or intervals trigger re-verification |

### 4.2. Turning vague sentences into testable clauses

| Insufficient statement | Standardized statement |
|---|---|
| "APIs must be secure" | "All tenant-scoped endpoints must check resource permissions server-side; tests requesting tenant B resources as tenant A must be denied without disclosing data" |
| "Strong encryption" | "Flows carrying sensitive data are protected using transport configurations from the approved cryptographic baseline, with endpoint verification and tests rejecting prohibited configs" |
| "Adequate logging" | "Approval, edit, export, and permission-change operations must log actor, action, target, timestamp, outcome, and correlation ID, with restricted delete/modify access on logs" |
| "Regular backups" | "The system must complete periodic restore exercises proving data and key access meet RPO/RTO approved by the business owner" |
| "No vulnerabilities" | "Findings of defined severity levels are triaged, remediated or formally decided under authority, and retested before the corresponding release gate" |
| "Dependencies checked" | "SBOM/dependency inventory must match the running build; check results are triaged and remaining risks handled per release criteria" |

**Note:** Concrete thresholds such as "15-minute RPO", "180-day log retention", or "90-day key rotation" become actual requirements only once **evaluated and approved for that specific system/asset**. No single set of numbers fits every system.

### 4.3. Standards must separate design, implementation, and effectiveness

Three distinct assertions:

1. **Control defined:** Tenant authorization requirement has been issued.
2. **Control implemented:** Middleware and policies exist on the specific API paths of the running build.
3. **Control effective:** Unauthorized-access tests, export paths, and live operations demonstrate users cannot read out-of-scope data in defined scenarios.

Only mark **compliant** when evidence matches the control type and desired assurance level. A design doc or a `Done` ticket does not fully prove operational effectiveness.

## 5. System-specific clause catalog

Depending on scope, standards can be grouped by domain; below are suggestions for an API system handling sensitive data, **not a mechanical checklist**.

### 5.1. Identity, authentication, and authorization

Questions:

- How are users and services identified? Who can grant, edit, and revoke access?
- Is authorization enforced on **exact data objects**, not just generic roles?
- Are administrative, approval, and execution actions appropriately separated?
- Do service accounts hold only task-minimal privileges? Are there ownerless accounts?
- Does permission revocation take effect on existing tokens or sessions per system requirements?

Example clause:

> `SYS-INV-AUTHZ-01`: All API, export, and batch paths retrieving invoices must verify subject permissions on **each invoice and tenant** server-side prior to revealing content; unauthorized tests must return denial without sensitive data.

Evidence: access-control matrix, cross-tenant negative tests, code/policy reviews, deployment records, access reviews, and revocation test results.

### 5.2. Cryptography, data, and secrets

Clauses should specify:

- Where sensitive data appears: DBs, queues, backups, caches, logs, exports, devices, vendors.
- Which flows need protection in transit, where TLS terminates, and endpoint verification rules.
- Where at-rest protection is needed, who can decrypt, key lifecycle, and recovery testing.
- Whether secrets ever enter repositories, logs, CI artifacts, or error messages.
- Whether export and deletion paths satisfy classification/retention requirements.

Example:

> `SYS-INV-DATA-02`: Invoice files exported to object storage must be protected at rest, enforce tenant-scoped download authorization, and carry defined access/retention expirations; unauthorized download tests and service-account permission checks are mandatory evidence.

Storage encryption **does not replace** download authorization. A client authorized to decrypt under the wrong tenant can still cause leakage if the API omits object checks.

### 5.3. Business and API integrity

Standards must cover **business invariants**, not merely security headers or scanners.

Example:

> `SYS-INV-STATE-03`: An invoice in issued state must not have its amount or recipient changed through normal update paths; adjustments must follow an approved flow with an audit trail.

For payment systems with retries:

> `SYS-PAY-IDEMP-01`: Re-delivering a business request must not create additional valid payment effects; replay and concurrency tests are required on both primary and recovery paths.

Evidence: state-machine tests, integration tests, concurrency/replay tests, DB constraints, reconciliation results, and verification on the deployed version.

### 5.4. Infrastructure, configuration, and supply chain

Requirement groups may include:

- Secure defaults, restricted network ports, and administrative privileges.
- Policy-compliant isolation of secrets and environments.
- Dependency inventory, vulnerability assessment results, and remediation workflows.
- CI/CD permission controls, artifact builds, and provenance/digest storage.
- IaC/configuration drift checks, feature-flag modification permissions, controlled changes.
- Hardening baselines for OS/containers/DB/cloud services within system responsibility.

Example:

> `SYS-INV-DEPLOY-04`: Production accepts only artifacts built by an approved pipeline; deployment records must link to version, artifact digest, commit, and release approver/workflow.

A scanned container image does not prove **that exact image** is running in production; scan results must link to artifact identity and the actual deployment.

### 5.5. Logging, detection, and response

Standards need to state **which events must be logged**, **minimum required fields**, **who can access them**, **how logs are protected**, **how log loss is detected**, and **which alert scenarios must be tested**.

Example:

> `SYS-INV-AUDIT-05`: The system must emit audit events for invoice export and permission changes containing actor, action, target, timestamp, outcome, and correlation ID; ordinary application accounts must not be able to arbitrarily delete archived logs.

Logs containing sensitive data also require classification, restricted access, masking of unneeded fields, and retention management. Do not copy secrets or full customer payloads into logs just to have "enough evidence."

### 5.6. Availability, backup, and recovery

- **RPO/RTO** targets must reflect business impact; never pick arbitrary generic numbers.
- Backups need permission and key protections alongside real restore tests.
- Queues/background jobs need verification of retries, duplicate messages, and post-outage recovery.
- Incident/rollback plans must specify decision authority and post-recovery state verification.

> `SYS-INV-RECOVERY-06`: During periodic recovery drills, operations must demonstrate invoice data can be restored with required keys and configs, reconciled for consistency, and meet approved RPO/RTO.

"Having backup files" is not proof of successful recovery.

## 6. System-specific standard template: Partner Invoice API

The following example illustrates a **hypothetical internal standard** for learning purposes, not a server config directly deployable or a certification against an external standard. Values like deadlines and check schedules are illustrative; organizations must establish them via their own governance.

```yaml
standard:
  id: STD-SYS-INVOICE-01
  title: Partner Invoice API Security Standard
  version: "1.0"
  systemId: SYS-INVOICE-01
  classification: internal
  status: approved-example
  ownerRole: Billing System Owner
  approvedByRole: Security Governance Delegate
  scope:
    environments:
      - production
      - staging-with-sensitive-data
    components:
      - invoice-api
      - invoice-export-worker
      - invoice-database
      - invoice-object-storage
    data:
      - customer-invoices
      - partner-access-tokens
  inheritedBaselines:
    - ORG-API-BASELINE
    - ORG-IAM-BASELINE
    - ORG-DATA-PROTECTION
  reviewTriggers:
    - API or authorization model changes
    - New vendor or sensitive-data flow
    - Critical security finding
    - Release affecting production controls

requirements:
  - id: SYS-INV-AUTHZ-01
    objective: Prevent cross-tenant invoice access
    appliesTo:
      - invoice-api
      - invoice-export-worker
      - invoice-object-storage
    mandatory: true
    ownerRole: Invoice Application Lead
    acceptanceCriteria:
      - Every read/export checks tenant and object authorization
      - Cross-tenant negative tests do not disclose invoice data
    verification:
      methods:
        - integration-security-test
        - authorization-policy-review
      evidenceIds:
        - TEST-AUTHZ-INVOICE-42
        - REVIEW-AUTHZ-07

  - id: SYS-INV-DEPLOY-04
    objective: Deploy only approved and traceable artifacts
    mandatory: true
    ownerRole: Platform Delivery Lead
    acceptanceCriteria:
      - Production artifact matches approved build digest
    verification:
      methods:
        - deployment-record-review
        - artifact-digest-check
      evidenceIds:
        - DEPLOY-INVOICE-RC2

  - id: SYS-INV-RECOVERY-06
    objective: Restore invoice records within approved objectives
    mandatory: true
    ownerRole: Database Reliability Lead
    acceptanceCriteria:
      - Restore exercise meets business-approved RPO and RTO
      - Restored invoice balances pass reconciliation
    verification:
      methods:
        - restore-exercise
        - reconciliation-review
      evidenceIds:
        - RESTORE-INVOICE-2026-11

knownLimitations:
  - Legacy batch importer requires separate assessment
  - Evidence references require scope and result verification

exceptionRegister: SYS-INVOICE-EXCEPTIONS
nextReview: 2026-12-20
```

Key takeaways from the template:

1. **The standard has a version, owner, scope, and governance status.**
2. Each clause has a **stable ID, objective, applicable components, control owner, pass criteria, and verification method**.
3. Shared controls are **referenced**, without turning into an automatic pass conclusion.
4. **Known limitations** are listed and exceptions managed separately.
5. `evidenceIds` are references only; **actual evidence** must be inspected to judge pass/fail.

### 6.1. Example acceptance criteria in Gherkin

A Java/Spring system or any backend can use equivalent behavioral criteria to build integration/security tests:

```gherkin
Feature: System standard - tenant authorization for invoices

  Scenario: An authenticated partner cannot read another tenant's invoice
    Given invoice I100 belongs to tenant B
    And user U1 is authenticated for tenant A only
    When U1 requests GET /invoices/I100
    Then the response must not disclose invoice I100
    And the access decision must be recorded according to audit policy

  Scenario: Export links must not bypass tenant authorization
    Given export E100 contains invoices belonging to tenant B
    And user U1 is authenticated for tenant A only
    When U1 requests to download export E100
    Then the download must be denied
    And no cross-tenant invoice content may be returned

  Scenario: Revoked permission cannot authorize an export
    Given U1 previously had export permission
    And export permission for U1 has been revoked
    When U1 uses an existing session to request a new export
    Then authorization must follow the revocation requirement
```

**Testing note:** The last scenario must specify the **effective timeframe for revocation** mandated by the standard; never implicitly assume every system has instant token invalidation. Test cases should verify business outcomes and returned payloads, not solely a fixed HTTP status code.

### 6.2. Data fields that do not belong inside the standard

A standard should not store **passwords, private keys, live access tokens, unnecessary personal data**, or sensitive exploit details that do not aid implementation. Store **references to access-controlled evidence repositories** rather than copying full evidence into a standard file.

Values such as specific API URLs or network ports can live in version-controlled configuration appendices/records. Avoid turning the standard into an easily outdated configuration copy; keep the standard stable at the **requirement level**, while implementation state lives in inventories, configurations, and evidence.

## 7. Linking the standard to security assurance

### 7.1. Traceability chain from objectives to conclusions

```mermaid
flowchart TD
    A["Business objectives<br/>and security objectives"] --> B["Risk scenarios,<br/>data classification"]
    B --> C["Applied policies<br/>+ baselines"]
    C --> D["System-specific standard<br/>and pass criteria"]
    D --> E["Security controls<br/>with owners"]
    E --> F["In-scope release/config<br/>deployment"]
    F --> G["Testing, auditing,<br/>operational evidence"]
    G --> H{"Sufficient basis to pass?"}
    H -- "Not yet" --> I["Finding / exception / remediation<br/>and retest"]
    I --> E
    H -- "Yes" --> J["Assurance conclusion<br/>with scope & limitations"]
    J --> K["Change, drift, incident<br/>triggers review"]
    K --> B
```

A standard may **align with policy on paper** yet fail operational reality; technical controls may also work properly while **failing another mandatory obligation**. Hence both **standard design and actual execution/effectiveness** must be evaluated.

### 7.2. Control and evidence matrix

| Requirement | Required control | Required verification | Suitable evidence |
|---|---|---|---|
| `SYS-INV-AUTHZ-01` | Server-side object/tenant authorization in API and exports | Test cross-tenant, legacy paths, and revoked permissions | Negative test results, policy/code reviews, deployment records |
| `SYS-INV-DATA-02` | Storage protection and export download authorization | Test unauthorized downloads, check storage/KMS scope and retention | Config snapshots, IAM reviews, test reports |
| `SYS-INV-STATE-03` | State machine and mutation guards | Test invalid updates, concurrency, and batch paths | Integration tests, DB constraints, change records |
| `SYS-INV-DEPLOY-04` | Pipeline deploys only approved artifacts | Reconcile digest against build and production | Build provenance, artifact ID, deployment record |
| `SYS-INV-AUDIT-05` | Audit events and privilege-separated log store | Test events, test edit/delete permissions, log-loss alerts | Masked log samples, access reviews, alert tests |
| `SYS-INV-RECOVERY-06` | Backups, keys, and recovery runbooks | Restore drills and result reconciliation | Exercise records, measured RPO/RTO, reconciliation |

A good question for each row: **"If this control fails, what evidence would allow us to detect that exact failure?"** If the answer is merely "the tool ran green," add behavioral and scope criteria.

### 7.3. Distinguishing assessment levels

| Status | What can be claimed? | Must not be inferred |
|---|---|---|
| **Specified** | Requirement approved and owner assigned | System has implemented it |
| **Implemented** | Control exists on the stated environment/version | Control is effective in all cases |
| **Tested** | Designated test suite executed with results | All scenarios or processing paths pass |
| **Verified / effective within scope** | Appropriate evidence exists for the defined requirement and scope | Entire system is unconditionally secure |
| **Exception accepted** | Authorized person accepts residual risk under defined conditions | Technical requirement was met |
| **Justified Not Applicable** | Does not apply per valid decision/assessment | Never needs rechecking when scope changes |

**Standard compliance** and **security risk level** are related but not identical. A standard might not yet cover a new threat; an approved exception may be valid in governance yet **does not turn an unmet control into a met control**.

### 7.4. Evidence record structure

For each test/audit result, retain:

- **Requirement/Control ID** and applicable standard edition.
- **System, component, endpoint, tenant/role, environment, and release/build/config**.
- **Timestamp, performer, tool source, and execution method**.
- **Expected vs. actual result**, pass/fail determination, and coverage limitations.
- **Links to findings, risk IDs, change requests, and retests** if any.
- **Evidence integrity/traceability**: access controls, retention, appropriate modification history.

Do not copy raw secrets or customer data into reports as "evidence." Redact sensitive data while preserving verifiability.

## 8. Inherited controls and shared responsibility

A system rarely owns all controls. Identity, logging, database platforms, CI/CD, cloud, and KMS are often **shared services**. System-specific standards must specify **what is inherited and what still requires verification at the application layer**.

### 8.1. Shared control matrix

| Control | Shared control owner | Additional checks by system owner |
|---|---|---|
| MFA for IdP admin accounts | Identity team | Confirm system accounts are actually covered by policy with no bypass paths |
| TLS at API gateway | Platform networking | Gateway-to-backend connections, client certificate verification |
| DB encryption at rest | Data platform/cloud control owner | Export/log/backup copies, decrypt rights, and application IAM |
| Backups operated by DB team | Database reliability | Restore **application data** and check business invariants/RPO/RTO |
| Centralized logging | Observability | Application emits required audit events and detects log loss |
| Container scanning in CI | DevSecOps platform | Deployed artifact matches scanned build; findings are triaged |

Example: a cloud vendor provides a managed database and infrastructure control assessment reports. That **does not** prove the application's service account permissions are least-privilege or CSV exports are properly tenant-scoped.

### 8.2. Clause for inherited controls

Instead of writing "IAM: covered by platform," write:

> `SYS-INV-IAM-07`: The system uses identity mechanisms from Identity Service per the IAM baseline; the System owner must verify all admin accounts fall within policy scope, service identities hold task-scoped permissions, and exceptions are tracked.

Evidence can be split:

- **Platform provides:** Policies, configs, operational reports, and test results of Identity Service.
- **System provides:** List of active identities used, permission mappings, integration tests, and proof of no bypass paths.

**Validity limits:** Shared evidence holds only when **matching the exact service, version, period, and usage scope**. If platform policies or dependent components change, the system needs reassessment.

## 9. Standard governance: accountability, approvals, and exceptions

### 9.1. Who does what?

| Role | Primary responsibility |
|---|---|
| **Organizational policy/standard owner** | Maintain general rules, baselines, approval workflows, and reviews |
| **Business/data owner** | Define objectives, classification, impact levels, and data obligations |
| **System owner** | Define scope, coordinate clauses, and own system governance/evidence state |
| **Security architect / GRC** | Help choose risk-based requirements, challenge suitability, and assess exceptions |
| **Control owner** | Design, implement, operate, and provide evidence for a control |
| **Risk owner** | Manage a specific risk, decide treatment, or escalate when exceeding authority |
| **Action owner** | Remediate a finding per assigned criteria and deadline |
| **Security assurance / QA** | Verify/assess within scope, log findings, and retest |
| **Internal audit** | Independently assess within assigned scope without owning implementation |
| **Authorized risk acceptor** | Approve retaining residual risk within delegated limits and defined conditions |

One person may wear multiple hats in small organizations, yet **exception approval authority** and **assessment independence** must not be inferred solely from job titles.

### 9.2. Illustrative RACI

RACI: **R** = Responsible (executes), **A** = Accountable (ultimately accountable for the activity), **C** = Consulted, **I** = Informed.

| Activity | System owner | Control/engineering owner | Security/GRC | Risk owner | Approver |
|---|---|---|---|---|---|
| Define system scope and applicable standard version | **A/R** | R | C | C | I |
| Select controls per threat model and policy | **A** | R | R/C | C | I |
| Implement/configure controls | A | **R** | C | I | I |
| Organize evidence collection | **A/R** | R | C | I | I |
| Assess finding risk | C | C | R/C | **A/R** | I |
| Decide exception exceeding delegation | R | C | C | R | **A** |
| Confirm an independent assessment meets scope | C | C | **A/R** | I | I |

This matrix is a work-organization example, not fixed delegation. Each activity needs **one single A who actually holds authority**, rather than forcing a System owner to approve risks outside their delegation.

### 9.3. Exceptions must have a lifecycle

When a legacy system cannot fully implement the standard, the exception record needs:

1. Unmet **Requirement ID, system, component, environment, and data flow**.
2. **Root cause and evidence** demonstrating non-compliance; avoid generic statements like "infeasible."
3. **Residual risk:** event, likelihood, impact, uncertainty, and affected subjects.
4. **Alternatives:** upgrade, disable legacy path, narrow scope, compensating controls, migrate vendor.
5. **Remediation plan:** action owner, milestones, resources, and retest criteria.
6. **Authorized decision:** who approved, under what conditions, expiration date.
7. **Reassessment triggers:** incident, new exploit, data change, expiry, or design change.
8. **Compensating control evidence:** logging, segmentation, restricted permissions, reconciliation, or other preventive mechanisms.

**Never mark "compliant" just because an exception was signed.** Use distinct statuses like *Noncompliant—Accepted exception* and *Noncompliant—Remediation in progress* to preserve technical truth.

## 10. Pre-release checks and operational monitoring

A standard stays effective when embedded in the **change and ongoing monitoring pipeline**, not just during audit season.

### 10.1. Checks at different stages

| Stage | Activities required | Output |
|---|---|---|
| **System initiation/acquisition** | Define scope, data, baselines, and owners | Initial system-specific standard |
| **Architecture design** | Threat modeling, control selection, responsibility split | DFD, risk mapping, control matrix |
| **Development** | Code, config, dependency checks; unit/integration security tests | PR reviews, test results, scan findings |
| **Pre-release** | Reconcile mandatory applicability, test results, and exceptions | Release security evidence package |
| **Deployment** | Verify exact artifact/config/environment | Build digest, deployment/change record |
| **Operations** | Monitor drift, permissions, vulnerabilities, backups, audit logs | Dashboards, access reviews, alerts |
| **Post-incident/finding** | Reassess scenarios, controls, and assumptions | Risk updates, remediation, retests |
| **Major change/decommission** | Review scope, dependencies, retention, permissions, and evidence | Standard revision, decommission evidence |

### 10.2. Turning requirements into automated checks where appropriate

Pipeline/IaC policy checks can:

- Reject a public object storage configuration when the bucket holds sensitive data, per defined policy.
- Detect service accounts granted overly broad privileges.
- Enforce mandatory conditions on artifacts, image versions, or production changes.
- Verify secrets are absent from source code, container images, or logs.
- Tie authorization/API test results to release gates.
- Detect actual configuration changes relative to approved baselines.

However, **not every clause fits a linter**. Business correctness (e.g., each approval pays only the rightful recipient) requires **behavioral tests, integration tests, reconciliation, and assessment of the real system**. Scanners do not replace risk analysis or expert assurance.

### 10.3. Assessment status model

Track each requirement ID using clear, meaningful statuses:

| Illustrative status | Condition |
|---|---|
| **NOT_ASSESSED** | No result matching the evaluated period/deployment |
| **PASS** | Fresh, in-scope evidence satisfies criteria |
| **FAIL** | Evidence shows non-compliance |
| **IN_PROGRESS** | Fixing or awaiting retest; not eligible for PASS |
| **EXCEPTION_ACTIVE** | Unmet yet covered by conditional/time-bound approved exception |
| **NOT_APPLICABLE** | Justified/approved that requirement does not apply to current scope |
| **EXPIRED_EVIDENCE** | Prior results no longer reliable after changes/assessment window |

A product may display different status names; the essence is **never converting "unassessed" into "passed" and never hiding exceptions**.

### 10.4. Calculating compliance rates without misleading

Hypothetical example: A standard has **20 applicable clauses** for production; 14 have PASS evidence, 3 FAIL, 2 have active exceptions, and 1 is unassessed. Measuring *evidence-backed PASS rate* across all applicable clauses:

```text
Evidence-backed PASS rate = 14 / 20 = 70%
```

Do not report "80% compliant" by adding the two exceptions as if technically met. Report governed exceptions and assessment coverage **separately**. If *NOT_APPLICABLE* items are excluded from the denominator, disclose **exclusion criteria and evidence**.

The PASS rate also cannot replace evaluating **severity of failed clauses**: one cross-tenant access flaw may outweigh passing many low-impact controls.

## 11. Scenario: General API standard misses legacy export path

A company operates **Partner Invoice API** with: API v2, CSV export worker, object storage, and a legacy batch path. The shared API standard requires TLS, authentication, and logging. After testing, the release team reports "system passes API standard."

The follow-up assurance assessment finds:

- API v2 checks tenant permissions, yet **legacy v1 endpoints** check only whether the user is logged in.
- The worker creates **multi-invoice CSVs**, storing them in object storage with long-lived download URLs and no tenant re-check on download.
- Sensitive data is encrypted in the main DB, yet the **report export path** lacks appropriate authorization evidence.
- The pipeline has source scan results, yet **fails to link results to the running artifact** and current feature flags.

### 11.1. Why was the initial report insufficient?

The shared API baseline primarily held **transport/application-layer controls**; it did not fully prescribe **invoice-data authorization conditions for this specific system**. Even when every shared baseline item passes, a business path can still leak data.

This reveals three gaps:

1. **Requirement selection gap:** Failed to add tenant authorization clauses covering all export paths.
2. **Scope gap:** Omitted API v1, object storage, and the download flow.
3. **Evidence gap:** Tests/scans were not properly linked to the production deployment and feature flags.

### 11.2. Added system-specific clauses

| ID | System-specific clause | Verification method |
|---|---|---|
| `SYS-INV-AUTHZ-01` | All invoice read/export paths must check tenant and object permissions | Cross-tenant tests on v1/v2, batch, export, and download |
| `SYS-INV-EXPORT-08` | Exported files must enforce access controls and retention per data classification | Expired-link tests, unauthorized downloads, IAM/storage reviews |
| `SYS-INV-DEPLOY-04` | Scan results and approvals must bind to running artifact/config | Build/deploy identity, digest, feature-flag snapshot |
| `SYS-INV-AUDIT-05` | Exports and denied accesses must log required events | Sample logs, log emission tests, log-pipeline-loss alert tests |

### 11.3. Assignment and handling

The **System owner** reviews scope and tracks fulfillment; **business/data owner** states impact of invoice exposure; **control owners** for API/worker/storage remediate weaknesses and provide evidence; **risk owner** evaluates and decides treatment or escalation. Security assurance retests within defined scope and states remaining uncovered areas.

If v1 cannot be fixed immediately, the team must consider **disabling the endpoint, restricting access, reducing data scope, or a time-bound exception approved by proper authority**. Writing "legacy v1" does not grant permission to bypass mandatory authorization controls.

### 11.4. A responsible assurance conclusion

> **Claim:** API v2 meets tenant authorization clauses for the tested routes and roles on the specified deployment.
>
> **Evidence:** Negative cross-tenant tests, policy reviews, build identifier, and config confirmation.
>
> **Limitation:** Cannot conclude the entire Partner Invoice System complies for data access because v1 paths and export/download still have open findings under remediation.
>
> **Follow-up:** Risk owner manages remaining decisions; control owners remediate; assurance performs retests and updates conclusion scope.

A conclusion with clear limitations is **far more valuable** than a generic "PASS" unsupported by evidence.

## 12. Common mistakes

| Mistake | Why it creates risk | Improvement |
|---|---|---|
| Copying a general checklist verbatim for every system | Misses business invariants and system-specific data paths | Add requirements from threat models and business objectives |
| Writing "good security", "strong encryption" | No pass/fail criteria | State scope, behavior, verification method, and approved baseline |
| Conflating policy, standard, and implementation | Unclear whether reviewing documents or live controls | Separate document layers and link evidence |
| Omitting version/tenant/environment | Using staging tests to conclude for production | Tie results to build/config, environment, and processing paths |
| Assuming cloud-provided controls cover everything | App/customer responsibilities may go unverified | Manage inherited controls and consumer-side verification |
| Marking PASS because code merged | Unverified in the running build | Testing, deploy verification, monitoring, and retesting |
| Using scans as proof of total correctness | Scanners miss business invariants | Combine unit/integration/security tests and expert assessment |
| Marking exceptions as compliant | Conceals unmet state and residual risk | Report exception status separately with expiry and authority |
| Skipping NOT_APPLICABLE reviews | Easy to mis-exclude needed controls | Record rationale and approval; revisit when scope changes |
| Reporting PASS rates without criticality | Many passes do not offset one critical flaw | Segment by risk level, critical controls, and coverage |
| Failing to update standards on releases or new vendors | Requirements diverge from reality | Establish review triggers in change/incident workflows |
| Lacking control owners and remediation leads | Nobody supplies evidence or fixes findings | Assign system/risk/control/action owners and escalation paths |

## 13. Practical exercises

### Exercise 1 — Translating general policy into a specific standard

An **HR Payroll Service** stores salary tables, receives attendance data, sends payment files to banks, and serves HR reports. Corporate policy states "Sensitive data must have access controls and protection at rest and in transit."

**Requirement:** Write at least **six system-specific clauses** with ID, scope, pass criteria, control owner, and evidence. Cover salary-table authorization, data ingest channels, export files, bank credentials, logging, recovery, or approval workflow changes.

**Hint:** Distinguish HR's right to view salaries, accounting's right to export reports, the service account sending to the bank, and permissions to alter payout results. A single "logged in" criterion cannot apply to all.

### Exercise 2 — Analyzing inherited controls

Order API uses a shared Identity platform with MFA, shared logging, and a managed database with encryption at rest.

**Requirement:** Build a table with **Inherited control – Platform owner – What the system must still verify – Evidence to collect – Conclusion limitations**. Propose one negative test proving the app does not misuse or bypass Identity controls.

**Hint:** Identity MFA evidence does not prove Order API's object-level authorization.

### Exercise 3 — Assessing an exception

API v1 must stay live for two more months without tenant-level authorization. The System owner suggests "marking compliant since a fix ticket is planned for next sprint." The system handles sensitive customer data.

**Requirement:** Determine the accurate status, required decision-maker, residual risk, immediate mitigation options, and mandatory conditions before considering a time-bound exception.

**Hint:** A planned ticket **is not evidence of an effective control**; risk must be assessed and escalated within proper authority.

### Exercise 4 — Verifying an assurance conclusion

A report claims "100% system complies with standard" based on TLS and dependency scans of API v2. Production also runs a batch worker, object storage, and a DB recovery flow excluded from the scan.

**Requirement:** Rewrite the **properly scoped claim**, identify three missing evidence sources, propose additional tests/checks, and explain how to adjust the compliance report's denominator.

**Hint:** Know the **total number of applicable clauses for the whole system**, those with PASS evidence, exceptions, and unassessed parts. Never assume unscanned components passed.

## 14. Pre-issuance or compliance confirmation checklist

- **Scope:** Are System ID, owners, data flows, environments, deployments, legacy APIs, and dependencies clear?
- **Requirement sources:** Is there traceability to policies, shared baselines, data classification, obligations, and threat models?
- **Customization:** Have system-specific risks/invariants been converted into dedicated clauses?
- **Measurability:** Does every clause have an ID, pass/fail criteria, owner, and appropriate verification method?
- **Inheritance:** For shared controls, is it clear what the provider proves vs. what the system must verify?
- **Implementation:** Do clauses map to security controls and the exact running components/versions?
- **Verification:** Are negative tests, business tests, configuration checks, and operational evidence aligned with control types?
- **Limitations:** Are out-of-scope paths, tenants, regions, copies, vendors, or data known?
- **Exceptions:** Are FAIL, IN_PROGRESS, EXCEPTION_ACTIVE, and justified NOT_APPLICABLE properly separated?
- **Risk:** Do risk owners see findings, assess residual risk, and escalate under proper authority?
- **Auditing:** Can one trace objective → requirement ID → control owner → test/audit → evidence → finding/remediation/retest?
- **Continuity:** Do releases, incidents, IAM/config drift, vendor changes, or data changes trigger reassessment?

**Remember:** A **system-specific security standard** is neither a copied checklist nor proof of absolute security. It is a **concrete set of accountable, scoped, and verifiable requirements** derived from the system's own objectives, policies, and risks. In security assurance, a standard's value is proven only when **security controls operate, evidence matches scope, and gaps are managed through remediation or valid governance decisions**.
