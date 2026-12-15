# Due diligence in Third-party Assurance: Risk- and evidence-based vendor vetting

## 1. What is due diligence and why is it needed in Security Assurance?

Enterprises increasingly rely on third-party services: cloud, SaaS, payment processors, support partners, software libraries, API providers, and system operators. A vendor may not own the enterprise's product, yet it holds customer data, network connectivity, access privileges, source code, or a critical link in operations. When a third party is breached, suffers an outage, misuses data, or changes subcontractors, risk can propagate directly to the consuming organization.

**Third-party due diligence** is the process of **systematically gathering, verifying, and evaluating information about a partner/vendor** to make informed decisions prior to engagement and at key lifecycle milestones. In **third-party security assurance**, due diligence focuses on how well the third party can protect data, access, integrity, availability, and security obligations within the **actual scope of services procured**.

In the **SECURITY_SECURITY_ASSURANCE** module, the objective is not merely asking "does the vendor have ISO 27001/SOC 2?". Learners must construct an **evidence chain** from risk analysis, requirements, and security controls to evidence inspection, gap assessment, risk-acceptance decisions, contracting, testing/monitoring, and finding remediation. This demonstrates a continuous assurance program across development and operations.

**Example:** an enterprise selects an HR SaaS storing employee records with SSO integration. The vendor submits a valid ISO 27001 certificate. This is positive input, yet the assessor must still ask: does the certification scope cover the exact SaaS service purchased, the data processing regions, and the contracting legal entity? Who has production access? Which fourth parties operate the infrastructure? When an incident occurs, who notifies whom and within what timeframe? Can data be exported and deleted?

### Learning outcomes

After this lesson, learners can:

1. Distinguish due diligence, risk assessment, onboarding approval, third-party monitoring, and auditing.
2. Design **risk-based due diligence** tailored to data sensitivity, access privileges, and service criticality.
3. Read and evaluate limitations of questionnaires, SOC reports, ISO certificates, penetration-test summaries, and technical evidence.
4. Identify fourth-party risk, shared responsibility, cross-border data flows, software supply chain issues, and exit feasibility.
5. Produce an assessment record containing control IDs, evidence, conclusions, limitations, findings, owners, and authorized decisions.
6. Plan continuous monitoring and retesting when the vendor or service usage changes.

## 2. How does due diligence differ from related activities?

| Activity | Core question | Typical output |
|---|---|---|
| **Due diligence** | Before/during engagement, what evidence shows the third party fits the risk level? | Assessment record, gaps, decision recommendation |
| **Inherent risk assessment** | Prior to protective measures, how severe could the impact of this relationship be? | Baseline risk level, required depth of review |
| **Control assessment** | Are required controls present and operating effectively within the right scope? | Control-by-control findings, evidence quality rating |
| **Residual risk assessment** | After factoring in proven controls, what risk remains? | Residual risk, supplemental measures, risk owner |
| **Procurement/contract approval** | Is the organization permitted to sign, integrate, share data, or move to production? | Authorized Go / Conditional Go / No Go decision |
| **Continuous monitoring** | During the partnership, have risks or assurance levels changed? | Periodic reviews, trigger-based reassessments, alerts/findings |
| **Independent audit** | Do processes and evidence satisfy auditable criteria? | Audit workpapers, findings, audit opinion or report |

Due diligence is **not synonymous** with a vendor completing a questionnaire; it **does not replace** integration testing, tenant configuration verification, contract review, or post-signing monitoring. Even a useful independent report holds value only within its tested scope, period, and controls.

**Core focus:** assess the **specific service-usage relationship**, not make blanket judgments that "Vendor X is secure" or "insecure" in every context.

## 3. Subject, scope, and timing of execution

A third party may be an infrastructure provider, SaaS product, professional service, outsourcing operation, or integrated software. A large company may have many products, legal entities, and environments; vetting one product does not automatically prove all its products meet requirements.

| Stage | Why due diligence is needed | Key questions |
|---|---|---|
| **Before shortlisting/signing** | Screen out unacceptable risks early | What data processing rights? Which dependencies? Initial evidence? |
| **Before technical connection** | Prevent opening uncontrolled access paths | Are SSO/API tokens/network scopes restricted? |
| **Before data transfer/production go-live** | Confirm controls and contract terms are ready | Is evidence fresh enough? Are CUECs/customer controls implemented? |
| **Periodically by risk tier** | Controls, products, personnel, and subcontractors evolve | Updated reports, incidents, SLAs, open findings? |
| **Upon major changes** | Prior assessments may become invalid | Changed data, processing region, architecture, or subprocessor? |
| **Upon incidents or breaches of duty** | Re-evaluate control effectiveness and trust relationship | Impact, containment, remediation proof, termination rights? |
| **Before renewal or exit** | Evaluate ongoing usage risk and vendor lock-in | Portability, deletion, retention, transition evidence? |

A vendor might support low-risk work in a test lab yet become critical when introduced into production payment systems. **Risk reclassification** must occur whenever *usage* changes, even if the vendor stays the same.

## 4. Risk-based due diligence model

Do not send the same 300-question survey to every supplier. Due diligence must be **proportional to exposure and consequence**, with escalation paths to deepen review when risks surface.

### 4.1. Risk dimensions to examine

| Dimension | Classification question | Signals requiring deeper review |
|---|---|---|
| **Data** | What data types, volumes, and storage locations does the third party handle? | PII, HR records, financial information, trade secrets |
| **Access** | Do they have access to networks, cloud accounts, databases, source code, keys, or CI/CD? | Admin rights, bidirectional connections, shared machine accounts |
| **Criticality** | If the vendor goes down, how are business operations affected? | Services lacking substitutes, tight RTO/RPO |
| **Exposure** | Is the service Internet-facing or handling untrusted inputs? | Public APIs, webhooks, file uploads, code-executing plugins |
| **Regulatory/contractual** | Which legal, contractual, or data restrictions apply? | Data residency, incident notice, audit rights, retention/deletion |
| **Subcontracting** | Does it rely on cloud hosts, support, AI APIs, or subprocessors? | Multi-layer subprocessors, unannounced changes |
| **Operational maturity** | Do controls operate consistently, undergo testing, and respond effectively? | Missing owners, newly deployed controls, unverified execution |
| **Concentration/exit** | Do multiple operations share the same provider; how long would switching take? | Single point of failure, proprietary exports, vendor lock-in |

### 4.2. Inherent risk, control effectiveness, and residual risk

- **Inherent risk** is the risk stemming from the nature of the service and usage before factoring in specific control effectiveness. It guides the required depth of due diligence.
- **Control effectiveness** is the confidence level that a control exists, applies to the exact scope, and operates effectively based on evidence.
- **Residual risk** is the risk remaining after accounting for proven controls and customer-side measures.

Never equate "a policy exists" with high control effectiveness. Never lower residual risk simply because a vendor answered "Yes" or sent an out-of-scope certificate.

### 4.3. Tiering example

| Tier | Illustrative context | Review depth |
|---|---|---|
| **Low** | Tool with no access to critical data/assets, easily replaceable | Intake, basic scope and terms check |
| **Medium** | SaaS processing limited internal data, no elevated privileges | Control-mapped questionnaire, policies, operational descriptions, appropriate evidence |
| **High** | Sensitive data, production integration, or major dependency | Independent report verification, architecture review, IAM/incident/DR/subprocessor review, contract terms |
| **Critical** | Identity management, payments, keys, core infrastructure, or single point of failure | Enhanced due diligence, control testing/verification, continuity/exit exercises, executive-level risk approval |

Tiers are a **methodological example**, not a mandatory scale. Even a low-risk vendor must be blocked if illegal conditions or unacceptable risks exist. Critical tier does not mean automatic rejection; it requires stricter criteria and stronger evidence.

## 5. Due diligence workflow with clear decision gates

```mermaid
flowchart TD
  A["Business need + vendor intake"] --> B["Identify data, access, dependencies"]
  B --> C["Inherent risk tier"]
  C --> D["Select controls + required evidence"]
  D --> E["Collect and verify evidence"]
  E --> F["Control assessment + gap analysis"]
  F --> G{"Residual risk acceptable?"}
  G -->|"Insufficient evidence"| H["Pending / request supplemental info"]
  G -->|"No"| I["No Go or remediate controls"]
  G -->|"Conditionally"| J["Conditional Go + deadlines"]
  G -->|"Yes"| K["Approval / contract / onboarding"]
  H --> E
  I --> D
  J --> L["Monitor conditions + retest"]
  K --> L
  L --> M["Periodic review / triggers / exit"]
  M --> B
```

**Avoid confusion:** control test status (PASS/FAIL/INCONCLUSIVE) and **business decision** (Go/Conditional Go/No Go) are two independent axes. A failing control may be handled via authorized risk acceptance or mandatory pre-go-live remediation; never flip FAIL to PASS to fit a contract signing decision.

At decision gates, clarify **who holds authority to approve exceptions**, which *blocking findings* cannot be waived, and which conditions must complete **before sharing real data**.

## 6. Vendor inventory and required relationship records

A program cannot properly assess third parties without knowing which services it uses. The vendor inventory must tie vendor records to assets, process owners, and actual data flows.

| Field | Meaning |
|---|---|
| `vendor_id`, legal entity name, and contacts | Prevents confusing the contracting legal entity with a product or reseller |
| `service_id`, product/version/tenant | Identifies the exact service and configuration assessed |
| `business_owner`, `technical_owner`, `security_owner` | Parties accountable for usage, integration, and assurance |
| `business_processes` and `criticality` | Establishes outage impact |
| `data_categories`, volume, lifecycle | Determines confidentiality/privacy/retention requirements |
| `access_scope`, auth model, privileges | Captures rights across APIs, cloud, network, and support |
| `processing_locations`, hosting region | Assesses operational footprint and data obligations |
| `subprocessors` and supply-chain dependencies | Identifies fourth-party risk points |
| `contracts`, DPA/terms/SLA, renewal date | Tracks terms and reassessment milestones |
| `inherent_risk`, `residual_risk`, `assessment_date` | Guides review depth and evidence freshness |
| `findings`, `exceptions`, `exit_plan` | Prevents losing track of risks and long-term lock-in |

### Sample intake record

```yaml
vendor_id: VND-023
legal_entity: "Example Supplier Ltd."
service:
  service_id: saas-hr-records
  environment: production
  tenant_id: customer-tenant-example
business:
  owner: people-operations
  criticality: high
  service_dependency: staff-record-management
data:
  categories: [employee-profile, employment-record]
  flow: "SSO + secure API integration"
  locations_under_review: [region-a, region-b]
access:
  identity: federated-sso
  privileged_support_access: "Requires scoped and approved access"
third_parties:
  subprocessors: "Requested from supplier"
assessment:
  inherent_risk_tier: high
  due_diligence_state: evidence_collection
  security_owner: third-party-risk-team
```

This is a **fictional record** and cannot substitute for due diligence results. Items marked "requested" must be tracked until evidence arrives or converted into findings; never fill in "none" for items the vendor has not yet supplied.

## 7. Data flows and shared responsibility at the core

A crucial question is **who controls which segment of the data path**. For example, an enterprise uses a SaaS for records, while the vendor relies on cloud infrastructure and a subprocessor for notifications.

```mermaid
flowchart LR
  U["Users / employees"] --> Id["Identity provider<br/>customer-managed"]
  Id --> S["SaaS vendor<br/>app + tenant controls"]
  S --> DB["Cloud host / database<br/>fourth party"]
  S --> N["Notification subprocessor"]
  S --> X["Customer export / exit"]
  C["Security assurance"] -. "Verify permissions & SSO" .-> Id
  C -. "Vet SaaS" .-> S
  C -. "Subprocessor risk" .-> DB
  C -. "Retention/deletion" .-> X
```

Explicitly document:

- Which data leaves the organization, via which APIs, and where it is cached/backed up.
- Who owns **IAM**, MFA, access reviews, API tokens, tenant policies, encryption keys, audit logs, and deletion requests.
- Who detects incidents on the control plane/host versus tenant/customer integration misconfigurations.
- Which measures depend on the customer: enabling SSO/MFA, restricting permissions, configuring retention, forwarding events to SIEM.
- Which subprocessors can access data, their support scope, and dependent access rights.
- Mechanisms for export, backup, legal hold, deletion, and contract termination.

**Shared responsibility gap:** a vendor may hold SOC 2 for application infrastructure, yet if the customer disables tenant MFA or issues overly broad tokens, effective access control remains weak. Independent reports commonly list **Complementary User Entity Controls (CUECs)**: conditions the customer must execute for related control descriptions to operate as intended.

## 8. Building a security control verification matrix

A structured due diligence package should map each risk-derived requirement to **control**, **evidence**, **evaluation method**, and **verdict**.

| Control ID | Objective to prove | Evidence to inspect |
|---|---|---|
| `TP-01 Governance` | Security owner, policies, and appropriate independent reviews exist | Policy owner, management reviews, independent reports |
| `TP-02 Identity & access` | Staff/vendor support use least privilege, strong auth, and periodic reviews | SSO/MFA, privileged access workflows, sample audit reviews |
| `TP-03 Data protection` | Data is encrypted, access-controlled, and retained/deleted as committed | Encryption design, KMS roles, retention/deletion testing |
| `TP-04 Network & isolation` | Environments/tenants are isolated with controlled connectivity | Architecture, segmentation, test summaries, exception controls |
| `TP-05 Secure SDLC` | Change management, code review, dependency checks, and pipeline protection exist | SDLC policy, sample workflows, SBOM/provenance per product type |
| `TP-06 Vulnerability management` | Vulnerabilities are detected, triaged, and fixed within risk-based SLAs | Scan coverage, triage process, remediation evidence, exceptions |
| `TP-07 Logging & detection` | Critical events are audited/monitored and alerts reviewed | Event types, retention, rule testing, alert/runbook evidence |
| `TP-08 Incident response` | Detection, handling, notification coordination, and forensics processes exist | IR plan, exercises, incident notification clauses |
| `TP-09 Continuity & DR` | Service can maintain/recover operations per business goals | BIA/RTO/RPO, backup/restore exercises, continuity plans |
| `TP-10 Supply chain` | Subcontractors and external components are governed by risk | Subprocessor register, contracts, flow-down controls |
| `TP-11 Privacy & data rights` | Processing purposes, data, rights, and export/deletion mechanisms are appropriate | DPA, data map, deletion/subject-request workflows |
| `TP-12 Physical/personnel` | Relevant physical access and personnel controls exist | Independent reports, facility/personnel control evidence |
| `TP-13 Customer responsibilities` | Customer-side requirements are clearly specified and implemented | CUECs, configuration checklists, integration tests |
| `TP-14 Exit & portability` | Data can be exported, migrated, and deleted when switching vendors | Data export formats, exit plans, deletion evidence |

Not every control carries equal weight. For a provider holding encrypted data without decryption capability, priorities differ from a managed service holding admin rights. **In-scope / out-of-scope** designations must be confirmed by business and security owners.

## 9. Evidence types and evaluation weight

| Evidence type | What it helps verify | Limitations |
|---|---|---|
| **Vendor questionnaire** | Broad survey, identifying follow-up items | Self-attestation; answers can be generic |
| **Security policy / procedure** | Governance design and intended processes | Does not prove actual execution |
| **Independent assurance report** | Controls in the tested scope and period by an independent party | May exclude the specific service/tenant/region in use |
| **ISO/IEC 27001 certificate** | Organization's ISMS certified within stated scope | Does not certify all data/services are risk-free |
| **SOC 2 report** | System description, controls, and test results per stated criteria and period | Must examine scope, exceptions, CUECs, subservices, and period |
| **Penetration-test executive summary** | Technical scope tested, findings, and remediation | Weaknesses may be excluded; old reports do not represent new versions |
| **Vulnerability-management evidence** | Discovery/remediation process and fix timelines | Aggregate KPIs can hide unresolved critical findings |
| **Sample configuration/export** | Confirms active state of a specific control | Point-in-time snapshot; access scopes/limits must be checked |
| **IR/DR exercise result** | Tests response, recovery, and communication capability | Tabletop exercises do not prove actual restore RTO/RPO |
| **Incident history and remediation** | Learning from incidents and quality of corrective action | Limited public detail; cannot infer a zero-incident future |
| **Customer-side test** | Verifies tenant integration, SSO, RBAC, logs, and exports | Tests only what is observable from the customer side |

**There is no fixed "strongest evidence" ladder.** A high-quality independent report still fails to prove out-of-scope controls; conversely, a well-targeted technical test with timestamps and raw evidence can be more persuasive than a self-attestation for a specific control. Evaluate based on **relevance, independence, freshness, coverage, traceability, and test methodology**.

## 10. How to read SOC 2 reports and ISO 27001 certificates

### 10.1. SOC 2: Type I and Type II

**SOC 2 Type I** evaluates the system description and control design at a single point in time per applicable criteria. **SOC 2 Type II** additionally tests operating effectiveness of controls over a defined period. Do not interpret Type II to mean every control operated flawlessly: read test results, exceptions, in-scope systems, auditor opinions, and party responsibilities.

For an actual SOC 2 report, verify:

1. **Legal entity and service:** Does the report cover the exact product/tenant/API integration being procured?
2. **Trust Services Criteria and objectives:** Which criteria are in scope; never assume all criteria were evaluated.
3. **Report period and end date:** Is there a major gap between period end and decision time?
4. **System description:** Regions, boundaries, system changes, outsourced operations.
5. **Subservice organizations:** **Carve-out** versus **inclusive** method—which parts were excluded from the primary report?
6. **CUECs and customer conditions:** Responsibilities for tenant config, IAM, network, and monitoring.
7. **Tests of controls:** Nature/timing/extent, deviations, exceptions, and management responses.
8. **Qualified opinion / other relevant matters:** Impact on the buyer's security assertions.
9. **Access/confidentiality:** Report distribution terms; store under NDA and share only within authorized channels.

A **bridge letter** (if provided by the vendor) can help explain the post-report period, yet it does not replace a new independent examination. For significant gaps, incidents, or architectural shifts, obtain appropriate supplemental evidence.

### 10.2. ISO/IEC 27001

An ISO/IEC 27001 certificate applies to an **Information Security Management System (ISMS)** within its certified scope, rather than directly guaranteeing every software module, region, and subcontractor satisfies each customer control expectation.

Check at minimum: **certified organization, standard version listed, scope, locations, effective/expiration dates, certification body, and validity verification**, along with alignment to the purchased service. Where appropriate, review relevant Statement of Applicability (SoA) sections or supporting control evidence the vendor can share securely.

**The right question is not "do you have ISO?" but "which controls, of which part of the service, at what point in time do this certificate and supporting evidence substantiate?"**

## 11. Assessing data protection, privacy, and processing flows

Before sending live data to a third party, understand the full data lifecycle. Work with privacy/legal/compliance per applicable obligations and legal scope; never assume a template contract automatically suffices for every jurisdiction or data class.

### Data lifecycle checklist

- **Collection/purpose:** processing purpose, data types, authorized inputs, restrictions on secondary reuse.
- **Transmission:** connectivity, auth, encryption, TLS, and webhook/API design.
- **Processing/access:** data residency, support roles, temporary access, remote support, and event auditing.
- **Storage/backup:** primary and backup locations, retention, encryption keys, cross-region replication.
- **Sharing/subprocessors:** downstream recipients, purpose, locations, notifications/changes.
- **Deletion/return:** export formats, active/copy/backup deletion timelines, confirmation logs.
- **Incident handling:** contacts, timelines, notice contents, forensic cooperation, and remediation actions.
- **Training/secondary use:** if AI/analytics features exist, ask whether data is used for additional purposes, opt-in/opt-out controls, and subprocessor scope.

Avoid pulling samples of personal data or production secrets into evidence packages merely to document the review. Request technical descriptions, independent reports, redacted screenshots, and synthetic-data tests; sensitive originals must remain in appropriately restricted repositories.

## 12. Access assurance: integrating vendors securely

Vendor due diligence must assess **both vendor capability and customer-side integration configuration**.

| Integration scenario | Control question | Appropriate evidence |
|---|---|---|
| SaaS login via SSO | Is MFA enforced at the identity provider, with session controls and offboarding? | Tenant configuration, identity logs, negative test |
| Vendor support accessing internal systems | Is there just-in-time/scoped access, approval, logging, and expiration? | Privileged access records, expiry/disable test |
| API service accounts | Are scopes, token lifetimes, rate limits, and rotation appropriate? | API scopes, secret store, audit logs, revoked-token test |
| Network integration | Are allowlists/tunnels/mTLS enforced as designed? | Data-flow diagram, firewall/mesh policies, connection test |
| SCM/CI/CD access | Can the third party alter source code, pipelines, or artifacts? | Repo permissions, branch protection, signing/provenance |
| Data export/import | Are integrity, mapping, and audit preserved? | Transfer records, checksums, import reconciliation |
| Shared admin accounts | Do they obscure accountability and grant excessive privileges? | Account inventory, individual RBAC, access reviews |

**Red flags:** the vendor demands full cloud-account admin rights "for convenience", lacks scope restrictions, wants static credentials stored in tickets, cannot enumerate audit events, or lacks a way to revoke tokens/sessions upon exit. These issues do not automatically mandate an immediate No Go, but they require findings and remediation conditions prior to granting live access.

## 13. Software supply chain and software component providers

An open-source library, SDK, container image, or source-code hosting service can introduce supply-chain risk even without directly receiving personal data.

Relevant due diligence questions include:

- Who publishes and maintains the artifact, from what download source, and with what integrity verification?
- Is an **SBOM** or dependency inventory available and usable for vulnerability management?
- Are provenance, artifact signing, source reviews, build pipeline protections, and release approvals in place?
- Does the vendor maintain vulnerability disclosure, triage, patching/updates, and version lifecycle policies?
- Does the component run with elevated privileges, arbitrary code execution capability, or access to production environments?
- Does the vendor rely on upstream package maintainers, runners, registries, plugins, or fourth-party services?
- Can you pin versions/digests, roll back, and assess blast radius if a dependency is compromised?

An SBOM helps **identify components**; it does not prove they are secure or vulnerability-free. Image signing/provenance attestations verify origin and build workflow per design, without proving the code is bug-free. For API/SaaS-only services, demanding source code or detailed pentest exploits may be inappropriate and create disclosure risk; prioritize targeted evidence, executive summaries, and NDA-covered review mechanisms.

## 14. Fourth-party and concentration risk

**Fourth parties** generally refer to entities providing services to a third party, such as cloud hosting, AI API providers, support firms, or email processors. The consuming organization may have no direct contract with fourth parties yet still suffer impact if they fail or leak data.

### Questions to ask the vendor

1. Which subprocessors/subservices access data or support operations of the selected service?
2. Which data categories does each handle, where, for what purpose, and under what retention limits?
3. What security/privacy/resilience commitments flow down into subordinate contracts?
4. Does the vendor conduct subprocessor due diligence, monitoring, and change notifications?
5. When a fourth party suffers an incident, who detects it, who notifies the customer, and who owns remediation?
6. Does a shared upstream provider expose **multiple customer vendors** to the same single fault?
7. Are alternatives, backups, exports, or continuity plans ready if a primary upstream provider fails?

For example, two seemingly independent SaaS vendors may both depend on the same identity platform or cloud region. This creates **concentration risk** invisible in isolated single-vendor scores.

When a vendor cannot disclose all subprocessors for security or contractual reasons, assess whether independent reports, notice clauses, data classification, and compensating controls suffice for the risk tier. Never treat "undisclosed" as "none".

## 15. Verifying evidence quality, freshness, and applicability

A vendor-submitted file may be authentic yet **insufficient to prove current controls**. Assess quality across these dimensions:

| Dimension | Question | Failure indicator |
|---|---|---|
| **Authenticity** | Who issued it, and can source/version be verified? | Unattributed screenshots, unverifiable certificates |
| **Relevance** | Does the document address the exact control under review? | Generic governance cert used instead of API auth proof |
| **Scope** | Does it match the product, region, legal entity, tenant, and environment? | Report covers a different service |
| **Freshness** | Are the reporting period and current state still valid? | Report predates a major architectural overhaul |
| **Depth** | Are there tests/observations, or just policy statements? | Vendor answers "Yes" without verification |
| **Independence** | Is the evaluator independent and qualified? | Self-attestation presented as an independent audit |
| **Completeness** | Are exceptions, exclusions, CUECs, and pending fixes included? | Sending only a certificate cover page, omitting qualified opinions |
| **Traceability** | Are control mappings, timestamps, sources, and artifact refs present? | Cannot trace back to the claim |
| **Confidentiality** | Are NDAs and appropriate access controls applied? | Sending reports containing secrets over public channels |

An **evidence gap** may yield `INCONCLUSIVE` for a control while preventing residual risk reduction. Never record `PASS` based on an assumption that a vendor "surely has" controls because they are a large enterprise.

If a report states the system underwent a pentest without stating scope and date, request an **authorized executive summary**, remediation status, service coverage, and test dates. Do not request artifacts containing credentials, exploit chains, or sensitive data beyond due diligence needs.

## 16. Reading findings and organizing remediation

Due diligence outcomes typically consist of specific areas for improvement rather than a single "vendor score". Findings must be separated by **control, scope, evidence, and risk level**.

### Minimum finding fields

- **Finding ID**, vendor/service ID, control ID, asset/data scope.
- **Requirement:** evaluable criterion sourced from BIA/policy/contract.
- **Observation:** actual data and timestamp, known/unknown causes.
- **Impact:** risk scenario, affected customer scope, assessed likelihood/impact.
- **Root cause:** only when supported by evidence; do not assert root cause from a single symptom.
- **Remediation:** required vendor/customer actions, owner, deadline, verification milestone.
- **Compensating controls:** supplemental measures and effectiveness evidence, not just promises.
- **Risk decision:** approver, expiration, rationale, and review triggers.
- **Retest:** new evidence, post-fix verdict, and who signed off closure.

### Risk treatment options

| Decision | When appropriate | What must be preserved |
|---|---|---|
| **Remediate before go-live** | Mandatory control missing or unacceptable risk | Do not grant access or transfer data before fixing |
| **Compensate** | Risk can be reduced using customer-side measures | Owner and testing of compensating controls |
| **Conditional approval** | Gaps can be addressed within defined timelines/conditions | Binding conditions, milestones, review triggers |
| **Formal risk acceptance** | Risk within authorized appetite and time bounds | Never convert `FAIL` to `PASS` |
| **Alternative supplier/design** | Insufficient control or excessive dependency | Evaluation of alternate vendors/designs |
| **Reject/No Go** | Unacceptable blocker violations or failure to supply mandatory evidence | Clearly state blocking criteria and authorized decision |

Never close a finding based on an email saying "fixed" when criteria require behavioral proof. For example, a finding regarding overdue incident notification requires a test demonstrating compliance with approved timelines, not merely an updated vendor policy.

## 17. Contractual assurance: turning requirements into enforceable obligations

Technical vetting cannot be separated from legal/contractual terms. Coordinate with legal and procurement; clauses depend on service, risk, and applicable law. The list below outlines **topics to examine**, not universal legal templates.

| Clause group | What to specify | Example evidence/checkpoint |
|---|---|---|
| **Security requirements** | Baseline and control scope committed by vendor | Security schedule, service description |
| **Data processing/privacy** | Purpose, data categories, roles, subprocessors, and relevant rules | DPA/annex, data flows, and approved locations |
| **Access & confidentiality** | Data protection, support access, least privilege, duration | Access policy, auditability, staff obligations |
| **Incident notice & cooperation** | Triggers, timelines, contents, contacts, and investigative support | Playbook, escalation test, contact roster |
| **Audit/assurance rights** | Rights to request reports, supplemental evidence, reasonable audits | Contract clause, report delivery workflow |
| **Vulnerability/remediation** | Remediation duties, escalation, and critical vulnerability notices | SLAs, tickets, remediation verification |
| **Availability/BC/DR** | SLAs, continuity commitments, RTO/RPO scope, exclusions | BIA mapping, DR summary, exercises |
| **Change/subprocessors** | Notice, consent, and objection rights upon changes | Subprocessor notification mechanism |
| **Exit/data return/deletion** | Formats, timelines, backup retention, deletion attestation, transition support | Exit plan, export/deletion tests |
| **Liability/termination** | Consequences of breach and termination rights | Legal review, risk decision |

**Do not infer RPO from an availability SLA:** a 99.9% uptime SLA says nothing about whether data can be lost. "Vendor will notify of incidents" also requires defining **which events trigger notice, when the clock starts, communication paths, and bilateral duties**.

Especially for sensitive data, verify protection requirements across **backups, copies, logs, support environments, and post-termination retained data**.

## 18. Bilateral responsibilities: vendors do not carry customer configurations

Example responsibility matrix for SaaS usage:

| Control | Vendor | Customer | Combined evidence |
|---|---|---|---|
| Service infrastructure security | Operates platform, hosts, and patching per commitment | Selects appropriate service and monitors reports | Independent reports, service scope |
| Tenant SSO/MFA | Provides integration capability | Configures identity, groups/roles, offboarding | Vendor docs + tenant configuration test |
| Logging | Generates and exposes audit events per service tier | Enables export, protects logs, monitors alerts | Event catalog + SIEM ingestion test |
| Data encryption | Protects data at vendor layer per design | Selects key modes and supplemental config if offered | Encryption design + tenant config |
| API integration permissions | Provides scopes and token lifecycle | Grants least privilege, rotation/revocation | API permissions + negative tests |
| Incident response | Investigates and notifies impact on vendor side | Triages impact, handles downstream stakeholder notices | IR plans + escalation and case evidence |
| Business continuity | Recovers service per commitment | Designs manual/exit fallbacks, protects exported data | DR report + customer exercise |
| Data deletion | Executes deletion per terms and retention limits | Submits authorized requests, validates export and revocation | Deletion records + validation |

Shared responsibility varies across IaaS/PaaS/SaaS models and contracts. Never "offload" all security responsibility onto the vendor or claim the customer needs no checks simply because the vendor holds certifications.

## 19. Continuous monitoring and reassessment conditions

Initial due diligence is a **risk baseline**, not an indefinite certificate. Monitor changes that could weaken previously verified controls.

### Trigger-based reassessment

- Material security incident or availability outage impacting the leased service.
- Vendor changes legal entity, ownership, or subprocessors with data access.
- Increases in data classification, volume, regions, or admin/integration privileges.
- New SOC report shows exceptions or certificates expire.
- Spike in critical vulnerabilities, overdue remediation, or missed incident communication SLAs.
- Changes to service, APIs, architecture, crypto/key models, or SDLC/hosting.
- Failed DR/BC testing, SLA degradation, or rising exit risk.
- Contract renewal milestones, periodic reviews, or changing legal obligations.

**Monitoring is more than re-sending questionnaires.** Examine observable operational sources: tenant permissions, audit events, SLAs, incident notices, control reports, findings, continuity test schedules, and data export readiness.

### Timeframes that must remain distinct

- Date/period of **evidence** from the vendor.
- Date of **assessor review** and decision.
- Date *controls were implemented/tested*.
- Date **exceptions expire**.
- Dates for **contract renewal** and change triggers.

Never use old evidence to claim current posture if the vendor subsequently underwent major architectural changes; evaluate freshness and impact.

## 20. Conclusion models and due diligence coverage

An assurance program must separate **control conclusions** from **relationship decisions**.

| Control result | Used when | Action |
|---|---|---|
| `PASS` | In scope, backed by credible and fresh evidence meeting criteria | Archive evidence and review triggers |
| `FAIL` | Clear evidence that the control fails requirements | Finding, remediation, risk decision, retest |
| `INCONCLUSIVE` | Missing docs, mismatched scope, expired data, or unverifiable | Request supplemental evidence; never auto-mark PASS |
| `NOT_APPLICABLE` | Inapplicable per confirmed and approved service/data flow | Record rationale, scope, and approver as needed |
| **Exception/risk accepted** | Authorized person accepts risk for a bounded time | Keep measured status unchanged; track exception separately |

| Relationship decision | Meaning |
|---|---|
| **GO** | Meets onboarding eligibility per approved requirements |
| **CONDITIONAL GO** | Specific conditions, restricted usage scope, and tracked milestones/owners |
| **PENDING** | Insufficient data or approval; do not proceed automatically with gated steps |
| **NO GO** | Fails blocking criteria or risk exceeds approval authority |

### Coverage requires explicit denominators

Suppose **20 High/Critical vendors** require review in a cycle. Among them:

- 12 vendors completed assessment with valid, current conclusions.
- 8 vendors lack sufficient review/evidence.
- Among the 12 reviewed, 9 are eligible for approval under current conditions; 3 have findings needing further decisions.

Valid review coverage is **12/20 = 60%**. The rate "9/12 = 75%" represents eligibility **within the reviewed group**, not "75% of all High/Critical vendors are secure". Report Conditional Go terms, findings, exceptions, and evidence age separately.

## 21. Sample auditable assessment record

A valuable assessment links **control → expectation → evidence → observation → conclusion → decision/risk owner**. The template below uses **fictional data**, not an assessment of a real vendor.

```yaml
assessment_id: tp-assurance-20261128-003
vendor:
  vendor_id: VND-023
  legal_entity: "Example Supplier Ltd."
  service_id: saas-hr-records
  tenant_scope: customer-production
business:
  owner: people-operations
  criticality: high
  data_categories: [employee-profile, employment-record]
review:
  date_utc: "2026-11-28T05:00:00Z"
  assessor: third-party-risk-reviewer
  methodology_version: tprm-assessment-v3
  inherent_risk: high
  review_trigger: initial-onboarding
controls:
  - control_id: TP-02
    requirement: "Scoped vendor support access with MFA and audit"
    evidence:
      - ref: "secure-evidence/VND-023/access-summary.pdf"
        type: vendor_control_summary
        period_end: "2026-09-30"
    observation: "MFA and time-bound support workflow described"
    result: INCONCLUSIVE
    limitation: "Production support access evidence not yet verified"
  - control_id: TP-08
    requirement: "Incident notice and cooperation are contractually defined"
    evidence:
      - ref: "secure-evidence/VND-023/contract-security-annex.pdf"
        type: contract_draft
    observation: "Notice time and contact not yet agreed"
    result: FAIL
    remediation_owner: procurement-legal
  - control_id: TP-14
    requirement: "Customer data can be exported and deletion verified"
    evidence:
      - ref: "secure-evidence/VND-023/export-test.json"
        type: controlled_test
    observation: "Export succeeded; deletion test pending"
    result: INCONCLUSIVE
decision:
  state: PENDING
  decision_owner: business-risk-owner
  reason: "Required incident terms and deletion evidence incomplete"
  production_data_access_allowed: false
findings:
  - id: TP-FIND-041
    control_id: TP-08
    owner: procurement-legal
    due_on: "2026-12-15"
  - id: TP-FIND-042
    control_id: TP-14
    owner: vendor-integration
    due_on: "2026-12-12"
follow_up:
  reassessment_trigger: "After contract amendment and deletion test"
  evidence_manifest: "secure-evidence/VND-023/sha256-manifest.txt"
```

Never change `INCONCLUSIVE` to `PASS` simply because the vendor promises post-signing evidence. If the organization chooses **Conditional Go**, specify which controls and data types are temporarily permitted, what remains prohibited, who accepts the risk, and when it expires.

### Dedicated evidence register

| Metadata | Why it is needed |
|---|---|
| Vendor/service/legal entity and scope | Pinpoints the exact subject |
| Evidence ID, source, date/period, document version | Establishes provenance and freshness |
| Control ID and expected criterion | Matches the right evidence to the right claim |
| Reviewer, reviewed_at, methodology | Enables assessment reproducibility |
| Exceptions/exclusions/CUECs | Prevents missing buyer-side duties |
| Result, uncertainty, and limitations | Distinguishes missing evidence from true FAIL |
| Raw evidence location, access classification, checksum | Ensures retrieval and integrity protection |
| Finding/decision/approval and expiry | Tracks authorized risk decisions |
| Reassessment trigger and retest record | Closes the continuous assurance loop |

**Preventing leaks from the records themselves:** SOC reports, architectures, pentest summaries, contracts, subprocessor details, and audit artifacts can hold sensitive commercial/security data. Store in access-controlled repositories, segregate public/redacted copies, enforce NDAs, retention, and access logs. Hashes detect tampering when manifests are protected, though they do not prove authenticity if the original source is wrong.

## 22. Hypothetical case study: SOC 2 present, yet insufficient for GO

**Context:** an enterprise wants to procure a SaaS as a customer record store, syncing data via API and granting support access for troubleshooting. The service is slated for production. The vendor supplies a corporate SOC 2 Type II report and declares itself "compliant", yet the following facts emerge.

| Observation | Due diligence analysis | Preliminary conclusion |
|---|---|---|
| SOC 2 Type II has a clear audit window, but scope names Product A rather than Product B being purchased | Does not directly prove controls for Product B | `INCONCLUSIVE` for report-dependent controls |
| Support API requires a token with read/write access to all records, no expiry specified | Privilege exceeds purpose; API scope and expiry must be narrowed | `FAIL` if baseline prohibits overly broad credentials |
| Vendor discloses hosting subprocessor but omits analytics subprocessor | Cannot complete data-flow/processing assessment | `INCONCLUSIVE`; request details |
| Daily backups described, no restore/RPO test for Product B | Continuity targets unproven | `INCONCLUSIVE` for specific recovery capability |
| Contract has generic security clauses without defined incident notice triggers and contact paths | Lacks enforceable duties per approved controls | `FAIL` or blocker depending on requirements |

**Handling workflow:** the business owner and security owner classify the system as High tier. The assessor requests **product-specific reports/statements, data-flow diagrams, subprocessor lists, token scoping mechanisms, incident terms, and DR test summaries**. If the vendor cannot support scoped tokens, architecture evaluates a customer-side proxy/token broker or an alternative product; any compensating control must be tested.

**Decision:** `PENDING` / deny production data connection until blocking criteria are resolved or authorized risk acceptance is formally documented. Even a report with "accurate legal entity and period" does not substantiate controls outside the described scope.

**Retest:** post-remediation, verify tokens cannot access out-of-scope records, verify revocation, review updated reports/data flows, test export/deletion on synthetic data, and verify incident notification routes within authorized scope. Archive raw evidence, assessor, timestamps, and versions. Never close findings based merely on a generic vendor confirmation letter.

## 23. Common due diligence mistakes

| Mistake | Consequence | Right practice |
|---|---|---|
| Equating ISO/SOC with "absolute security" | Overlooks scope, exceptions, CUECs, and expirations | Map each claim to report/control details |
| Collecting questionnaires only | Unverified self-attestations | Require evidence commensurate with risk |
| Not understanding service/data flows | Wrong baseline and missed permissions | Intake and architecture/data mapping |
| Scoring the vendor rather than each service | Another product's report used to infer PASS | Scope by service ID/legal entity/region/tenant |
| Ignoring fourth parties | Unknown data storage or system dependencies | Subprocessor/supply-chain review |
| Allowing admin APIs prior to review | Creates lateral movement and leak paths | Least privilege, integration testing, revocation |
| Mixing inherent and residual risk | Risk lowered by "Yes" answers | Reduce only with credible control evidence |
| Marking `INCONCLUSIVE` as `PASS` | Masks assurance gaps | Pending review and explicit decision gates |
| Hiding exceptions inside pretty scores | Blocking control FAILs go unseen | Control-specific findings/decisions |
| Reusing old SOC reports after major migrations | Misjudges current posture | Review freshness and trigger reassessments |
| Ignoring CUECs | Customer fails to enable required safeguards | Shared-responsibility matrix, tenant tests |
| Signing contracts before locking incident/exit terms | Lacks remediation duties or data extraction rights | Procurement/legal review before go-live |
| Skipping data export/deletion tests | Vendor lock-in and lingering data | Exit exercises and deletion evidence |
| Reviewing only once | Control drift goes undetected | Risk-based and event-triggered reviews |
| Storing sensitive reports in public folders | Assurance artifacts cause leaks | Access-controlled evidence repository and NDAs |
| Closing findings when vendor says "fixed" | Unverified whether control works | Retest against criteria with raw evidence |

## 24. Hands-on exercise: vendor due diligence for a learning platform

A company operating an **online learning platform** wants to adopt three external services:

- **Vendor A:** sends transactional emails, receives email addresses and notification metadata, no access to the production database.
- **Vendor B:** grades assignments via API, receives answer content and returns scores; requires reviewing data sensitivity, retention, and use of data for model improvement.
- **Vendor C:** managed database operating infrastructure storing learning results and orders; downtime directly disrupts the product.

The company's baseline mandates MFA and least privilege for support accounts, data encryption, incident notification per approved terms, subprocessor management, export/delete support, and recovery testing for critical services.

### Learner tasks

1. Build a **vendor-service inventory** for all three services, identifying business owners, data flows, access scopes, dependencies, and criticality.
2. Assign inherent risk tiers and explain why a party handling little data yet holding high technical privileges can still pose major risk.
3. Build a **control-evidence matrix**: specify which evidence each service requires, to what depth, and any controls justified as not applicable.
4. Draft follow-up questions where A sends only a questionnaire, B provides a valid legal-entity certificate with unclear data-use purposes, and C holds a Type II report whose DR test excludes the active region.
5. Evaluate **shared responsibility**: SSO, API scopes, audit exports, database encryption keys, data retention, and termination revocation.
6. Recommend **Go / Conditional Go / Pending / No Go** per relationship, documenting decision authority and preconditions before sending production data.
7. Draft a finding with owner/deadline, risk-reduction plan, retest, and change-triggered reassessment schedule.
8. Design an **exit test**: export sample data, verify format/completeness, revoke API tokens, and validate deletion mechanisms.

### Self-check questions

- What distinguishes inherent risk from residual risk in a SaaS vendor?
- Why does a SOC 2 Type II report for Product A not prove Product B was tested?
- What is a CUEC and why does it matter to the customer?
- What can an ISO/IEC 27001 certificate prove, and what can it not prove?
- When a vendor answers "no subprocessors" without data-flow evidence, what conclusion should be drawn?
- Is a vendor having a DR plan without a restore test sufficient to conclude RPO is met?
- When must due diligence be reassessed even if the contract has not expired?
- Why are `CONDITIONAL GO` and a control's `PASS` not synonymous?
- How can security capability be verified without requiring the vendor to share secrets, tokens, or full pentest exploits?
- Why must data portability, deletion, and exit conditions be reviewed **before signing a contract**?

## 25. Checklist for delivering a credible due diligence file

Before submitting for approval or permitting production integration, the assessor must be able to answer:

- **Is the exact subject identified?** Legal entity, service/product, tenant, region, data, access, and business processes.
- **Is the risk tier justified?** Impact, data, access, availability, legal obligations, dependencies, and concentration risk.
- **Is evidence in scope and fresh?** Questionnaires, SOC reports, ISO certificates, technical artifacts, and exclusions.
- **Were critical controls assessed individually?** IAM, encryption, vulnerability, audit, IR, BC/DR, privacy, subprocessors, SDLC, exit.
- **Are CUECs and customer controls implemented?** Tenant config, SSO/MFA, API scopes, log exports, and incident runbooks.
- **Are findings/uncertainties clear?** PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE with rationale and proper evidence.
- **Is the decision properly authorized?** Go/Conditional Go/Pending/No Go, blocking criteria, exception owner, and expiration.
- **Do contract clauses reflect risk?** Incident, audit, subcontractors, data rights, continuity, and termination/exit.
- **Is the record auditable?** Control mappings, evidence IDs, report periods, assessor, timestamps, raw refs, and data protection.
- **Are monitoring/retests scheduled?** Incidents, data transfers, subprocessor changes, privilege increases, architecture shifts, renewals, and exits.

**Due diligence in third-party assurance** is neither a contest to hoard documents nor choosing vendors with the most certification logos. It is an activity of **making decisions grounded in risk, specific scope, and verifiable evidence**, where gaps and exceptions are transparently documented, bilateral responsibilities are clear, and outcomes are re-evaluated as usage conditions evolve. In doing so, the organization establishes grounds to demonstrate that supply-chain security controls contribute to security objectives throughout development and operations.
