# Security questionnaire: Building and evaluating vendor security questionnaires based on evidence

A **security questionnaire** is a structured set of questions used to gather information about the policies, processes, technical measures, and security operations of an organization, product, or service. In **third-party assurance**, the service consumer uses questionnaires to understand and verify a vendor/supplier's level of protection, identify gaps, and make decisions to accept, mitigate, or reject risk.

A questionnaire is not a security certification. An answer of **"Yes — we have MFA"** fails to specify which account types require MFA, on which systems, since when, and whether exceptions exist. Conversely, a **"Partial"** answer accompanied by evidence, scope, compensating controls, and a remediation deadline can be far more useful than an unsubstantiated "Yes" checkmark.

This lesson belongs to the **Third-party assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module. Following the module's approach, assessments must be **evidence-based**, linking security objectives to risks, requirements, security controls, testing, audits, and finding remediation rather than stopping at collecting and filing documents. The central question is: **which service is the vendor delivering, which data and access permissions are in scope, which controls are required, what evidence proves the controls are designed and operating effectively, and who owns the remaining risk?**

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish security questionnaires from certifications, audit reports, technical testing, and risk-acceptance decisions.
2. Identify the subject, service, data, shared responsibilities, and risk tier to select an appropriate questionnaire.
3. Write clear, unambiguous questions specifying applicability conditions, timeframes, assessment periods, and expected evidence.
4. Analyze Yes/No/Partial/Not Applicable/Unknown responses without treating self-attestations as sufficient evidence.
5. Evaluate the quality and limitations of artifacts such as policies, SOC 2 reports, ISO/IEC 27001 certificates, penetration test results, logs, or DR drill reports.
6. Link each gap to a control, business impact, owner, contract, compensating control, deadline, and retest.
7. Establish an initial assessment, change-driven reassessment, and continuous assurance monitoring workflow across the vendor lifecycle.

## 2. What role do security questionnaires play in third-party assurance?

### 2.1. Context of use

An organization may engage third parties to process customer data, operate SaaS software, manage infrastructure, provide APIs, or access internal environments. In doing so, part of the risk and control execution rests with the vendor, yet the consuming organization must still **understand, decide on, and govern those dependencies** within its obligations.

Security questionnaires support:

- **Pre-contract/onboarding:** assessing security capabilities and preconditions prior to granting system or data access.
- **Upon renewal or scope expansion:** verifying controls remain suitable for new data volumes, connection types, and processing scopes.
- **Upon material changes:** reassessing when a vendor switches regions, changes subprocessors, experiences an incident, or alters architecture.
- **Periodically:** confirming control posture, refreshed evidence, exceptions, and open findings.
- **Upon contract termination:** confirming access revocation, data return/deletion, and ongoing obligations.

### 2.2. Where does the questionnaire sit in the assurance chain?

~~~mermaid
flowchart LR
    CONTEXT["Service / data / connectivity"] --> RISK["Risk classification"]
    RISK --> CTRL["Security control requirements"]
    CTRL --> Q["Security questionnaire"]
    Q --> A["Responses + supporting evidence"]
    A --> VERIFY["Verify relevance and effectiveness"]
    VERIFY --> DEC{"Meets requirements?"}
    DEC -- "Yes" --> APP["Approve within scope"]
    DEC -- "Not yet" --> GAP["Finding + risk-reduction plan"]
    GAP --> DECISION["Conditional acceptance / pause / reject"]
    APP --> RECHECK["Monitoring, changes, reassessment"]
    DECISION --> RECHECK
~~~

A result of "100% questionnaire completed" proves only **response completion**. It does not prove 100% of controls pass, that the vendor has had no incidents, nor does it replace controls the customer must deploy on their own side.

### 2.3. Distinguishing related terms

| Term | Role | Do not infer |
|---|---|---|
| **Security questionnaire** | Collects descriptions of controls, data, and supporting artifacts per assessment criteria | All answers are accurate and complete |
| **Self-attestation** | Vendor confirms a statement on its own authority | Independently verified |
| **Evidence / artifact** | Document or output verifiable against requirements | A correctly named file proves full effectiveness |
| **Certification** | Confirmation under a specific program and defined scope | All products, regions, teams, and subprocessors comply |
| **Audit/attestation report** | Assessment output per defined criteria, period, and described scope | Zero exceptions or out-of-scope risks |
| **Penetration-test summary** | Records security testing at a specific scope, time, and methodology | Zero remaining vulnerabilities |
| **Risk acceptance** | Authorized decision to accept residual risk | A failing control becomes PASS |
| **Continuous assurance** | Tracking evidence, changes, and control effectiveness over time | One questionnaire lasts forever |

## 3. Scoping before sending questions

### 3.1. The assessment subject is a specific service

Do not simply ask "Does your company have ISO 27001?" and apply the answer across all products. Determine at minimum:

- **Vendor identity:** contracting legal entity, direct service provider, and subordinate processors if any.
- **Service/product:** exact name, version, or scope of service used; hosting model.
- **Environment/region:** production, test, data storage/processing regions, backup regions.
- **Data:** classification, data types, volume, retention, access permissions, and transmission flows.
- **Integration:** APIs, SSO, VPN, network, webhooks, privileged access, keys, or agents running in customer infrastructure.
- **Operational role:** can the vendor only view data, process it, administer infrastructure, or directly modify configurations?
- **Business criticality:** if the vendor goes down, how are business operations affected?
- **Shared responsibility:** who configures MFA, keys, logs, backups, authorization, data retention, and incident response?
- **Contractual obligations:** requirements from contracts, internal policies, and applicable regulations.

The same vendor may require two separate profiles: a marketing email tool receiving limited data and a production management service with privileged access carry very different risk levels.

### 3.2. Example data flow and control boundaries

Suppose an enterprise uses a SaaS platform for customer support:

~~~mermaid
flowchart LR
    USER["Support staff"] --> SSO["Customer IdP/SSO"]
    SSO --> APP["Vendor SaaS"]
    CUSTOMER["Ticket and contact data"] --> API["API integration"]
    API --> APP
    APP --> STORAGE["Vendor storage / backups"]
    APP --> SUB["Subprocessor: email/analytics"]
    APP --> LOG["Audit and security telemetry"]
    APP --> EXPORT["Export / return / delete data on exit"]
~~~

This diagram raises questions a generic questionnaire cannot answer:

1. Which data enters the SaaS and may be processed by subprocessors?
2. Who provisions/manages SSO, and do local admin accounts still exist?
3. What read/write rights do API tokens hold, and what are their lifecycle and revocation methods?
4. Where are support and admin activity logs stored, and who can access them?
5. Can the vendor access customer data at the infrastructure layer?
6. How are backups, recovery, and post-contract deletion defined?

Examine the boundary between **customer-managed** and **vendor-managed** controls; do not demand the vendor enforce a control the customer must actually configure, nor overlook duties requiring joint coordination.

### 3.3. Risk tiering

Rather than sending one long questionnaire to every vendor, tier by **risk tier**. This is a methodological example, not a mandatory standard:

| Reference tier | Typical criteria | Corresponding assurance depth |
|---|---|---|
| **Critical/High** | Accesses sensitive data, privileged admin access, core services, or outages causing major impact | Questionnaire mapped to key controls, independent evidence, deep review, contract clauses, continuous monitoring |
| **Medium** | Processes internal data, limited integrations, dependencies with fallback options | Focused questions, risk-proportional evidence review, periodic review |
| **Low** | Minimal integration, no significant data processing, low impact | Basic screening, scope confirmation, minimal checks, reassessment triggers |

**A tier is not a permanent label.** When a service transitions from a no-real-data trial to production processing customer data, reclassify before granting expanded access/privileges.

### 3.4. Using conditional questions

Certain branches should appear **only when applicable**:

- If processing personal data: privacy, data subject request handling, retention/deletion, and cross-border transfers where applicable.
- If holding admin access into customer networks: MFA, PAM, session recording, admin workstation management, and break-glass privileges.
- If the SaaS exposes APIs: authentication, token scoping, rate limiting, webhook signatures, logging, and API testing.
- If providing software installed in customer systems: SDLC, SBOM/provenance, patching, vulnerability disclosure, and operational responsibilities.
- If the service is highly critical: business continuity, DR, recovery drills, cloud dependencies, and exit plans.
- If subprocessors exist: list, roles, data, transfer controls, and change-notification duties.

Conditional branching reduces fatigue and improves answer quality, provided branching logic is versioned so auditors know which questions were skipped and why.

## 4. Designing verifiable questions

### 4.1. What makes a good question?

Each question should specify:

1. **ID and control objective:** the requirement being verified.
2. **Scope:** relevant service, assets, accounts, environments, users, or data categories.
3. **Assertion:** the specific state or activity to achieve.
4. **Timeframe:** current state, past 12 months, point in time, or recurring cadence.
5. **Evidence:** artifact type, period, source, operational proof, or testing proof.
6. **Response options:** Yes / Partial / No / Not applicable / Unknown with rationale.
7. **Follow-up:** supplemental prompts when answers include exceptions or lack evidence.
8. **Sensitivity:** guidance on sharing evidence without exposing secrets or excessive internal details.

Poor example:

> "Do you have good security, encrypt data, test regularly, and have an adequate incident response process?"

This bundles multiple controls and lacks scope, thresholds, periods, and evaluation standards. Respondents might mark Yes even if only partially implemented.

Good example:

> "For administrative accounts capable of accessing the production environment of the evaluated service, is MFA enforced across all interactive login paths? If exceptions exist, specify scope, compensating controls, and expiration. Please provide the effective policy and redacted configuration evidence."

### 4.2. Avoiding leading and multi-part questions

| Unsuitable question | Issue | How to improve |
|---|---|---|
| "Do you comply with all security standards?" | Undefined standard and scope | Ask about specific controls, periods, and evidence |
| "Do you use strong encryption?" | "Strong" is undefined | Specify data, at-rest/in-transit states, responsibilities, and key management |
| "Are your backups and DR satisfactory?" | Conflates backup with recovery | Separate backup coverage, RPO/RTO, restore tests, and results |
| "Have you ever been hacked?" | Vague and may conflict with confidentiality obligations | Ask about incident management, notifiable events, and relevant improvement records |
| "Do you have SOC 2?" | Unclear report type, period, and systems | Ask for report covering the service, period, criteria, exceptions, and bridge period |
| "Do you pentest and fix every bug?" | Unclear timing/scope/severity | Ask for scope, date, critical/high findings, remediation, and retest |
| "Are your subcontractors secure?" | Unclear which subprocessors exist | Ask for list, data, responsibilities, evaluation methods, and change handling |

### 4.3. Standardized responses

Responses can be standardized as:

| Status | Meaning | Required evidence or rationale |
|---|---|---|
| **YES** | Assertion holds across the entire queried scope and applicable period | Corresponding artifact and proof of effectiveness where needed |
| **PARTIAL** | Met only across part of scope or with exceptions | Covered/uncovered portions, rationale, risk level, remediation plan |
| **NO** | Control absent or assertion unmet | Impact, compensating controls, and remediation |
| **NOT_APPLICABLE** | Control does not apply due to nature of service/scope | Specific justification, approver, or confirmatory evidence |
| **UNKNOWN** | Respondent cannot determine or lacks data | Investigator assigned, delivery deadline, inconclusive status |

**YES is a vendor assertion**, not the assurance team's verification verdict. Maintain a separate **assessment verdict** field—PASS / FAIL / INCONCLUSIVE / NOT_TESTED / ACCEPTED_RISK—to avoid conflating the two states.

### 4.4. Tying each question to the inspected target

Reference metadata structure:

~~~yaml
question_id: "TPQ-IAM-003"
version: "1.2"
domain: "Identity and access management"
control_objective: "Privileged access requires strong authentication"
scope:
  service: "Customer-support SaaS"
  environments: ["production"]
  accounts: "Interactive privileged identities"
question: >
  Is MFA enforced for all interactive privileged access paths
  to the in-scope production service?
response_options: ["YES", "PARTIAL", "NO", "NOT_APPLICABLE", "UNKNOWN"]
required_explanation:
  - "Authentication methods and enforcement scope"
  - "Known exceptions and compensating controls"
  - "Last reviewed date"
expected_evidence:
  - "Approved access policy effective during the review period"
  - "Redacted enforcement configuration or independent test result"
follow_up_if_partial:
  - "Which privileged paths are not covered and why?"
risk_if_unmet: "Unauthorized privileged access"
reviewer_role: "third-party-security-assessor"
~~~

This is an **illustrative format for learning questionnaire design**, not an official schema of any specific platform. Content can be adapted into forms, risk platforms, or spreadsheets depending on tooling. Never store passwords or secrets in evidence fields.

## 5. Core question domains

Select domains based on service and risk; it is not necessary to send all domains to every vendor.

### 5.1. Governance and accountability

Goal: know who owns risk and how the organization sustains controls.

**Reference questions:**

- Who is accountable for approving security policies and exceptions? On what triggers are policies reviewed?
- Which operations of the evaluated service fall under which security program scope?
- Are risk assessments conducted periodically and upon major changes? Who tracks finding closure?
- Are there personnel screening, onboarding/offboarding, and training processes for staff with customer data access?
- Which metrics, audits, and checks does the vendor use to monitor compliance or control effectiveness?

**Evidence:** versioned policies with scope and approvals, redacted risk registers, appropriate assessment reports.

### 5.2. Identity and access

- Is MFA mandatory for interactive privileged accounts within the production scope?
- Are privileges role-based, least-privilege, and reviewed periodically or upon role changes?
- What workflow disables accounts of departing personnel?
- Does vendor support access to customer data require approval, audit logging, and time limits?
- How are service identities, API keys, and break-glass credentials managed, rotated, and monitored?

**Evidence:** RBAC/IAM policies, redacted configuration snapshots, access review reports, sanitized approval tickets, support access logs.

### 5.3. Data protection and privacy

- What data categories does the service ingest, where are they stored/processed, how long retained, and who can access them?
- At which layers is encryption in transit and at rest enforced, and who manages the keys?
- Are customer/tenant isolation mechanisms implemented and tested for effectiveness?
- Are data retention, export, deletion, backup expiration, and deletion verification policies in place?
- Are there subprocessors, cross-border flows, or personal data obligations requiring approval?

**Evidence:** data flows, data processing terms per applicable obligations, security architecture, key policies, tenant isolation descriptions, and test summaries.

### 5.4. Secure development, change, and vulnerability management

- Does the system undergo security reviews during design and significant changes?
- Do repositories, CI/CD, and artifacts enforce access controls, secret scanning, and reviews?
- Within what scope are SAST, dependency scanning, image/container scanning, or equivalent testing applied?
- Is there a process to intake, triage, and remediate vulnerabilities within risk-based SLAs?
- Are critical/high findings tracked through retesting, or merely ticket updates?
- Are change controls and rollback procedures enforced for production?

**Evidence:** SDLC descriptions, vulnerability policies, aggregated scan summaries, pentest scopes and remediation summaries, sample change approvals.

### 5.5. Logging, monitoring, and incident response

- Which critical events are logged: authentication, admin actions, data access, configuration changes?
- Who can alter/delete logs, where are logs stored, what are retention and integrity controls?
- Are silent log sources, log loss, clock skew, or detection-system modifications monitored?
- When an incident affects customer data/services, what is the escalation and notification workflow?
- Are response drills, tabletops, or detection tests run regularly within the service scope?
- For severe incidents, can investigative artifacts be supplied within legal/contractual scope?

**Evidence:** logging standards, alert tests, incident playbooks, role assignments, sanitized drill reports, investigative cooperation clauses.

### 5.6. Business continuity, disaster recovery, and resilience

- Do core service functions have RTO/RPO aligned with BIA and customer expectations?
- Which data and configurations are backed up; how are frequency, retention, encryption, and deletion rights protected?
- When was the latest end-to-end restore/failover exercise, within what scope, and what were the measured metrics?
- Are there plans for loss of a region, cloud account, IAM, KMS, or dependent partner?
- Is there a process to verify recovered copies are free of malware or data corruption?
- Upon terminating the service, can data be exported in a practically usable format?

**Evidence:** DR policies, approved RTO/RPO, dependency descriptions, dated test reports with scope and outcomes, exit plans.

### 5.7. Subprocessors, supply chain, and subcontractors

- Which entities process or can access in-scope data/services?
- How does the vendor evaluate subprocessor security/privacy prior to and during engagement?
- Are security requirements flowed down contractually to subprocessors with corresponding audit/incident notice rights?
- When subprocessors change, are customers notified or given impact-review mechanisms per contract?
- Could any dependency cause data or service loss if a subprocessor fails?

**Evidence:** shareable subprocessor register, data-flow descriptions, third-party review policies, contractual flow-down summaries, continuity plans.

## 6. Sample verifiable questionnaire

The table below provides an **illustrative framework** for a SaaS processing customer information. Each item can be expanded with scope, review period, and follow-ups; do not copy verbatim while bypassing risk classification.

| ID | Control question | Evidence to review | Evaluation method |
|---|---|---|---|
| **TPQ-01** | Does the in-scope service have a security owner, risk management, and approved policies? | Policy, owner, review cycle | Verify service name, version, and scope |
| **TPQ-02** | Do production privileged accounts enforce MFA across all interactive login paths? | Enforcement policy, redacted config | Check exceptions and bypass paths |
| **TPQ-03** | Is access to customer data restricted and periodically reviewed? | Role matrix, access review sample | Verify roles and vendor support access paths |
| **TPQ-04** | Are API tokens/service identities scoped and revoked across their lifecycle? | Key policy, lifecycle sample, logs | Verify scope, expiry, owner, and revocation |
| **TPQ-05** | Is in-scope data protected in transit and at rest? | Data flow, encryption design, key policy | Verify processing locations and key custody |
| **TPQ-06** | Does tenant isolation have appropriate controls and testing? | Architecture, isolation test summary | Check isolation depth against data types processed |
| **TPQ-07** | Are vulnerability management processes and risk-based fix SLAs in place? | Vulnerability policy, dashboard summary | Check backlogs, exceptions, and retest proof |
| **TPQ-08** | Are production changes reviewed, traceable, and reversible? | Change workflow, sample records | Check for out-of-pipeline change paths |
| **TPQ-09** | Are critical admin, auth, and data access events logged and preserved? | Logging standard, sanitized event samples | Verify coverage, retention, and deletion protections |
| **TPQ-10** | Are incident response capabilities and customer notification workflows operational? | IR plan, communication flow, exercises | Check triggers, owners, and contractual duties |
| **TPQ-11** | Are backup/DR exercises conducted against service and data criteria? | Restore/failover report, RTO/RPO | Inspect T0/T1, data reconciliation, test limits |
| **TPQ-12** | Are in-scope subprocessors governed and kept current? | Subprocessor list, review approach | Cross-check data flows and change clauses |
| **TPQ-13** | Does the vendor support post-contract export, return/deletion, and access revocation? | Exit procedure, retention/deletion terms | Check feasibility, backup copies, legal holds |
| **TPQ-14** | Are assets processing data managed under patching and baseline configuration? | Asset inventory summary, patch/benchmark results | Check in-scope systems and exceptions |
| **TPQ-15** | Are independent assessments tied directly to the service or critical controls? | SOC 2, scoped certs, test summaries | Check period, subject, exceptions, carve-outs |
| **TPQ-16** | Are response playbooks defined for compromised admin keys/credentials or logging systems? | IR playbook, IAM/key recovery design | Verify revocation paths and independent log sources |
| **TPQ-17** | Are changes to data regions, subprocessors, or major architecture assessed? | Change governance, notification terms | Verify assessment triggers and notices |
| **TPQ-18** | Are findings/exceptions tracked until remediation effectiveness is verified? | Risk/finding register summary, retest evidence | Distinguish "ticket Done" from control PASS |

### 6.1. Example of response-driven follow-up

For **TPQ-11 — Disaster recovery**:

- **YES:** supply the latest drill, which services were tested, failure scenario, target RTO/RPO, achieved measurements, data criteria, and security gates. If only a tabletop occurred, do not conclude restore capability is proven.
- **PARTIAL:** state which databases were restored while APIs/message brokers remain untested; provide plan and deadline for end-to-end drill.
- **NO:** determine business continuity impact, fallback options, and risk-acceptance authority.
- **NOT_APPLICABLE:** demand explanation why the service needs no recovery; cross-check against consumer criticality and BIA.
- **UNKNOWN:** assign an accountable owner, delivery deadline, and temporary INCONCLUSIVE verdict.

This example illustrates how **the same question** branches into very different verification paths. Never drop non-YES handling logic from the assessment workflow.

## 7. Evidence: turning answers into assurance

Evidence must be **directly relevant to the assertion**, credible in provenance, sufficient in scope, and fresh for the assessment period. Not all evidence types demonstrate the same level of effectiveness.

### 7.1. Levels of evidence

| Evidence type | What it helps prove | Common limitations |
|---|---|---|
| **Self-attestation** | Control description and vendor commitment | Not independent verification; may omit exceptions |
| **Policy/procedure** | Control is designed and organizationally approved | Does not prove systems enforce it or staff follow it |
| **Architecture/design** | Data boundaries, mechanisms, and intended duties | May not match production runtime or may be outdated |
| **Configuration export** | Active setting inside a system at a point in time | Does not prove all accounts/regions share the setting |
| **Operational record** | Access reviews, change approvals, logs, incident/drill records | Requires inspecting sample, source, integrity, and period |
| **Test result / retest** | Control executed and yielded results on specific test cases | Represents only tested scenarios, timing, data, and scope |
| **Independent assurance report** | Independent assessment against specific criteria, scope, and period | May carry exceptions, exclusions, or omit the bought service |
| **Live demonstration / interview** | Clarifies workflows, execution capability, and operations | A single demo does not prove continuous adherence |

More "independent" evidence is not automatically more "relevant": a corporate headquarters certification may exclude the SaaS service the customer plans to use. Conversely, a production access configuration snapshot matching the right service and timestamp can be strong direct proof for a narrow assertion, though coverage and mutability still require checking.

### 7.2. Six dimensions of evidence inspection

1. **Relevance:** Does the artifact substantiate the exact control, risk, and question, or is it a generic statement?
2. **Scope:** Does it match the legal entity, product, environment, region, systems, subprocessors, and user groups?
3. **Time:** Do the operating window and cutoff date cover the decision point? Were there major changes afterward?
4. **Authenticity/integrity:** Who issued it, and can original source, version, signature, or reasonable provenance be verified?
5. **Completeness:** Are exceptions, excluded systems, customer complementary controls, missing data, or blind spots disclosed?
6. **Operating effectiveness:** Is there only design/policy, or evidence of execution, testing, and finding remediation?

Tie evidence to an **assessment cutoff**. A document from last year is not automatically wrong, yet if a team just changed architecture, permissions, or hosting providers, it may no longer suffice to judge current posture.

### 7.3. Reading reports and certifications without overgeneralizing

**SOC 2:** Type I typically reviews system descriptions and control design at a point in time; Type II includes evaluation of control operating effectiveness over a period. Inspect in-scope services/systems, applicable Trust Services Criteria, testing periods, exceptions, audit opinions, carve-out/inclusive approaches for subservice organizations, and **complementary user entity controls** the customer must implement. A report is not a declaration that all controls pass at all times.

**ISO/IEC 27001:** Certification relates to an Information Security Management System (**ISMS**) within its certified scope. Inspect legal entity, locations, activities, products/services, and validity dates. Certification does not mean every software component is vulnerability-free. Where appropriate, ask about ISMS scope, relevant Statement of Applicability entries, or supporting control evidence the vendor can share.

**Penetration test:** Check scope (app/API/cloud/tenant isolation), test dates, high-level methodology, findings by severity, and remediation/retest status. An "executive letter" stating only "pentest performed" does not prove critical findings were fixed, though raw exploit chains holding sensitive data need not be demanded.

**Vulnerability scanner report:** Check asset sources, coverage, scan dates, exclusion logic, finding age, exceptions, and remediation tracking. Reporting "zero critical vulnerabilities" does not prove zero application flaws or immunity to newly published CVEs post-scan.

**DR exercise report:** Verify against approved RTO/RPO, failure scenario, services/dependencies, data consistency points, and completion timestamps. A tabletop does not prove end-to-end recovery.

**Bridge/gap period:** When an independent report ends prior to assessment date, request explanations of material changes and control status across the uncovered window; never equate a management attestation letter with an independent audit.

### 7.4. Handling overly sensitive documents

Do not force vendors to hand over private keys, database dumps, live account lists, unrestricted detailed pentest exploits, or sensitive network diagrams whose exposure creates risk.

Suitable alternatives:

- Request **redacted versions** preserving fields proving the assertion (scope, timeframe, status, results).
- Conduct supervised reviews in a secure portal or controlled data room, recording **what was inspected** and conclusions without copying sensitive files.
- Use **provenance-backed summary reports**, auditor confirmation letters, or valid excerpts.
- Run demonstrations on approved test accounts or synthetic data.
- Add confidentiality/NDA clauses and time-bounded evaluator access.
- When sufficiently strong evidence cannot be obtained, mark **INCONCLUSIVE** or residual risk and route through authorized decision-making rather than forcing PASS.

### 7.5. Evidence register

~~~yaml
evidence_id: "TP-EV-2026-044"
vendor_id: "vendor-example-17"
service_id: "support-saas"
assessment_id: "TP-ASS-2026-009"
question_id: "TPQ-02"
type: "redacted-configuration-export"
issued_by: "vendor-security-team"
reviewed_at: "2026-11-28T08:30:00Z"
evidence_as_of: "2026-11-25T00:00:00Z"
scope:
  environment: "production"
  systems: ["privileged-identity-platform"]
  excluded: ["legacy-break-glass-local-account"]
reference: "secure-evidence-store/vendor17/mfa-review"
limitations:
  - "Local break-glass path not yet tested"
  - "Export reflects only the stated point in time"
review_result: "PARTIAL_COVERAGE"
reviewer_role: "third-party-security-assessor"
~~~

This is **fictional data**. The key feature is distinguishing traceable genuine evidence from descriptions while transparently documenting exclusions.

## 8. End-to-end questionnaire assessment workflow

### 8.1. Main steps

1. **Intake:** consuming unit describes vendor, service, data flows, integrations, expectations, and business owner.
2. **Risk triage:** determine criticality, privileges, data, dependencies, and applicable legal/contractual requirements.
3. **Scope agreement:** align on legal entity, service, region, environment, and shared responsibilities.
4. **Questionnaire selection:** choose baseline, conditional branches, and critical controls; reuse prior questions if still valid.
5. **Evidence request:** issue questionnaire with formatting rules, cutoff dates, sensitivity guidance, and secure submission channels.
6. **Supplier response:** vendor answers, clarifies scope, attaches evidence, and discloses exceptions.
7. **Assurance review:** inspect answers, verify evidence, and evaluate against control objectives.
8. **Follow-up:** clarify inconsistencies, request supplemental evidence, or hold permitted walkthroughs.
9. **Risk decision:** assess findings and residual risk; approve, conditionally approve, defer, or reject per authority.
10. **Contract/onboarding gate:** embed agreed obligations into contracts/terms, configure permissions, and limit data prior to go-live.
11. **Monitoring/reassessment:** track findings, changes, incidents, review cycles, and exit controls.

~~~mermaid
flowchart TB
    IN["Service / data intake"] --> TIER["Risk tier and scope"]
    TIER --> Q["Select questionnaire"]
    Q --> ANS["Vendor responses + evidence"]
    ANS --> REVIEW["Assessor verification"]
    REVIEW --> GAP{"Gaps found?"}
    GAP -- "No" --> APPROVE["Approve within scope"]
    GAP -- "Yes" --> REM["Finding + remediation/compensation"]
    REM --> DEC["Risk owner conditionally approves, defers, or rejects"]
    APPROVE --> GATE["Contract + onboarding"]
    DEC --> GATE
    GATE --> MON["Monitoring + retest + reassessment"]
    MON --> TIER
~~~

**Never assume all conditional decisions permit go-live.** Critical blockers must be resolved prior to granting access or data; if an exception is accepted, it must follow policy with explicit bounds and approval.

### 8.2. Roles and segregation of duties

| Role | Responsibility |
|---|---|
| **Business/service owner** | Explains business need, outage impact, required permissions, and data |
| **Vendor relationship/procurement** | Confirms legal entity, contracts, contacts, and service changes |
| **Third-party security assessor** | Designs scope/questionnaire, verifies evidence, raises findings |
| **Privacy/legal/compliance** | Evaluates data obligations, contracts, notices, and scoped rights |
| **Architecture/platform/identity** | Assesses connectivity, privileges, logging, shared responsibility, and customer-side controls |
| **Vendor control owner** | Supplies accurate information, evidence, owners, and vendor remediation plans |
| **Risk owner/approver** | Decides residual risk treatment within authority, with deadlines and conditions |
| **Monitoring/audit** | Tracks reassessment cadences, exceptions, evidence, and retests |

The service buyer may request rapid decisions, yet should not both self-verify all controls and approve a high-risk exception outside governance workflows.

## 9. Evaluating responses and risk-based decisions

### 9.1. Separating three distinct outcomes

Records should maintain three separate axes:

1. **Vendor response:** YES / PARTIAL / NO / NOT_APPLICABLE / UNKNOWN.
2. **Assurance verdict:** PASS / FAIL / INCONCLUSIVE / NOT_TESTED / NOT_APPLICABLE, with scope, evidence, and confidence.
3. **Risk decision:** APPROVED / APPROVED_WITH_CONDITIONS / DEFERRED / REJECTED or ACCEPTED_RISK per policy.

Example:

| Vendor response | Assessor verdict | Possible risk decision |
|---|---|---|
| YES, evidence matches scope and validity | PASS_WITH_SCOPE | Approved if other mandatory controls pass |
| YES, artifact is only a policy lacking operational trace | INCONCLUSIVE | Request supplemental evidence; may defer |
| PARTIAL, missing MFA on one admin path | FAIL for "all paths" assertion | Blocker or conditional with approved compensating controls |
| NO, no DR testing | FAIL if DR test is required | Defer go-live or handle risk via authority |
| NOT_APPLICABLE with rationale conflicting with reality | FAIL/INCONCLUSIVE | Request clarification, update scope |
| UNKNOWN due to unverified configuration | INCONCLUSIVE | Do not treat as passed; investigate further |

### 9.2. Caution with scoring

An internal evidence quality labeling scheme:

| Level | Example |
|---|---|
| **E0 — Unsubstantiated** | Only Yes/No, lacking explanation or wrong scope |
| **E1 — Described** | Clear policy, design, or explanation, lacking operational evidence |
| **E2 — Observed** | In-scope, timely configuration/operational evidence |
| **E3 — Validated** | Independent assessment or appropriate test verifying execution, plus exception tracking |

This is **not an industry standard**, and levels must never be summed to declare "90% secure". An independent source may miss scope; a passing test on one account does not represent all tenants. Confidence must be recorded per assertion, never automatically generalized to the entire vendor.

### 9.3. Critical gates and severity

Never use arithmetic averages to offset a severe deficiency with many positive answers. For example, 17/18 YES responses cannot cancel out the remaining item where **the vendor has production admin rights without MFA or access monitoring**.

An appropriate decision workflow:

1. Classify critical controls based on data types, privileges, and business criticality.
2. Verify those controls hold passing evidence.
3. If unmet, determine risk-reduction paths: fix before go-live, restrict scope, apply compensating controls, conditionally accept, or reject.
4. Non-critical controls still require findings and owners, though post-onboarding schedules may apply per risk.
5. Record **approver, scope, expiration, and revocation conditions** in the decision.

### 9.4. Unknown status does not equal zero risk

A vendor may withhold evidence under NDA limits or lack reporting in the requested format. Record the verdict as **insufficient evidence**. The risk owner weighs the impact of uncertainty, requests alternative verification methods, or limits data/permissions while waiting.

Do not automatically convert UNKNOWN to NO and penalize scores as if control absence were confirmed. Nor convert UNKNOWN to YES merely because of a major brand name.

## 10. Shared responsibility and obligations to cross-check

### 10.1. Vendor answers do not replace customer duties

A vendor may harden its SaaS infrastructure well, yet the customer must still configure IdP/SSO, users, roles, ingested data, and API accounts. Overly broad questions obscure those parts.

Illustrative responsibilities for a fictional SaaS:

| Control | Vendor responsibility | Customer responsibility | Integration check |
|---|---|---|---|
| Platform patching | Patches vendor OS/runtime and services | N/A for SaaS core if unmanaged by customer | Vendor patch evidence and scope |
| SSO integration | Supports protocol and enforcement per design | Configures IdP, user groups, org MFA requirements | Login tests for users/admins and bypass paths |
| Role/access | Provides RBAC and auditing | Assigns least-privilege roles, reviews customer users | Permission testing and periodic reviews |
| Encryption at rest | Vendor-side encryption in scope | Manages customer key if offered and selected | Verify key custody, permissions, and data flows |
| Audit logging | Emits and stores platform logs per service tier | Enables tenant export/retention if configurable | Event test from tenant to monitoring system |
| Backup/DR | Recovers vendor platform within committed scope | Exports/backs up independently if contract requires | Compare RTO/RPO against BIA and restore tests |
| Incident communication | Notifies and cooperates per clauses | Contacts, responds internally, fulfills downstream obligations | Contact/escalation drills |
| Data deletion | Deletes per terms across vendor-controlled copies | Removes integrations, revokes API keys, handles exported copies | Exit checklist, confirmation, retention limits |

This table is an **illustrative sample**; do not assume all SaaS share identical responsibility splits. Verify against actual contracts and architecture.

### 10.2. Subprocessor blind spots

A vendor may reply "we store data in region X", while email delivery or analytics features transfer slices of data to subprocessors. Ask:

- Which subprocessors receive which data categories?
- From which regions is data stored, processed, or accessed, under what conditions?
- Does the primary vendor vet and flow down security obligations to subordinate partners?
- Are customers notified of subprocessor list changes per contract?
- If a subprocessor suffers an incident, do notification paths and investigative rights meet requirements?

Data-location questions must distinguish **primary storage**, **backups**, **support access**, **telemetry**, and **subprocessor processing** to avoid mis-scoped answers.

## 11. Real-world scenario: evaluating a customer-support SaaS

A fictional enterprise wants to procure **HelpDeskCloud** for support tickets. The SaaS will ingest names, email addresses, ticket text, and certain transaction details; it integrates with the enterprise's IdP and a read-limited order management API. The service is classified **high risk** due to customer data handling and prolonged outage impact.

### 11.1. Initial responses

The vendor submits an 18-question survey, mostly marked YES. Supporting files include an independent audit report, a corporate-wide certificate, an MFA policy, a DR description, and a subprocessor list.

Upon deeper inspection, the assurance team finds:

| Topic | Vendor answer | Actual evidence | Verdict |
|---|---|---|---|
| Admin MFA | YES | MFA applies to SSO admins, but local break-glass accounts lack enforcement proof | **INCONCLUSIVE/FAIL** depending on assertion and local-path privileges |
| Audit logs | YES | Admin logs kept 30 days; proposed contract requires 90-day retrieval for an event group | **FAIL** against retention requirement under review |
| DR | YES | Tabletop run six months ago; no end-to-end restore test for the purchased service | **INCONCLUSIVE** on achieved RTO/RPO |
| Independent audit | YES | Report covers vendor platform, but API integration add-on sits out of scope | **PASS_WITH_SCOPE** for covered parts; add-on lacks sufficient evidence |
| Subprocessors | YES | Recently adopted a new email service not yet updated on submitted list | **Finding** on inventory/change notice |
| Vulnerability management | YES | Policy defines fix SLAs; remediation summary supplied for in-scope findings | **PASS_WITH_SCOPE** if period and scope align |

Do not declare "poor vendor security" from an incomplete table. Separate **failing controls** from **controls lacking sufficient evidence**, linking each issue to concrete impact.

### 11.2. Follow-up questions

The assurance team requests:

1. **MFA:** confirm whether local admin paths can actually access production or are recovery-only, current enforcement, approval/break-glass logs, and effective privileges.
2. **Retention:** determine whether log export to customer systems or extended retention can be configured, along with cost and accountability.
3. **DR:** supply scoped restore test results, target/achieved RTO/RPO, data consistency checkpoints, and finding remediation plans.
4. **Audit scope:** clarify which controls govern the API add-on and any direct security testing performed on it.
5. **Subprocessors:** updated register, transferred data categories, terms, and change-notification workflow.

If a gap affects a **critical gate**, the decision may defer production connection even if the questionnaire is nearly complete.

### 11.3. Action register and conditional decision

| Finding | Risk | Recommended action | Owner | Closure criteria |
|---|---|---|---|---|
| **TP-F01: local admin** | Bypass of strong auth into production | Enable MFA/PAM or disable unneeded local paths, monitor break-glass | Vendor IAM owner | Effective policy + controlled verification |
| **TP-F02: audit retention** | Loss of investigative trail within required window | Configure export/retention and reconciliation rights | Vendor + customer security | Test events + retrieval and retention policy |
| **TP-F03: DR test** | RTO/RPO unproven | Run restore drill covering service scope and dependencies | Vendor resilience owner | Test report with T0/T1/data checks |
| **TP-F04: add-on scope** | API feature excluded from audit report | API testing/architecture review or alternate evidence | Vendor engineering | Scoped evidence and finding treatment |
| **TP-F05: subprocessor** | Data sent to unassessed subordinate party | Update registry and flow-down controls | Vendor privacy/TPRM | Approved list + obligations review |

Suppose the risk owner permits only a **sandbox with zero real customer data** while TP-F01 and TP-F02 remain open. Once evidence verifies resolution of those two critical gates, limited go-live may be considered; TP-F03/F04/F05 are tracked under conditions, deadlines, and compensating controls if policy allows.

This illustrates **tiered decision-making**, not guidance to automatically push a vendor with severe gaps into production.

### 11.4. Interpreting results accurately

Key distinctions:

- "18 questions answered" reflects survey completion progress.
- "13 questions backed by acceptable evidence" reflects assertions verified within that scope.
- "2 critical gates unmet" drives the go-live decision even when overall completion is high.
- "Vendor permitted in sandbox" is a restricted decision, not approval to process sensitive production data.
- "Finding fixed" holds value only after **retesting** or verification on the correctly scoped configuration.

A questionnaire is most valuable when it helps an organization **constrain risk during decision-making**, rather than merely generating vendor scores.

## 12. Questionnaire record template and assurance results

### 12.1. Separating questions, answers, and conclusions

A questionnaire management system should maintain distinct entities:

- **Question template:** ID, version, domain, control objective, applicability, evidence expectations.
- **Assessment:** vendor, service, scope, risk tier, period, owner, cutoff timestamp.
- **Response:** respondent, status, explanation, exceptions, response date, references.
- **Evidence:** artifact ID, provenance, scope, period, secure storage path, reviewer.
- **Reviewer observation:** what was verified, what fell short, confidence, follow-up questions.
- **Finding:** unmet assertion, impact, owner, due date, actions, retest outcome.
- **Decision:** authority, access/data conditions, residual risk, validity window, reassessment triggers.

Separation prevents a common error: a vendor updating an answer to YES after fixing a control and inadvertently overwriting historical proof that a finding previously existed.

### 12.2. Complete assessment record — YAML example

~~~yaml
assessment_id: "TP-ASS-2026-009"
service:
  vendor_id: "vendor-example-17"
  name: "Customer-support SaaS"
  environments_in_scope:
    - "production"
  processing:
    data_classes: ["customer-contact", "support-ticket"]
    customer_api_access: "read-only"
  hosting_regions: ["region-example-a"]
  business_criticality: "HIGH"
assessment:
  type: "initial-onboarding"
  risk_tier: "HIGH"
  questionnaire_version: "tpq-baseline-v3"
  started_at: "2026-11-20T00:00:00Z"
  cutoff_at: "2026-11-28T09:00:00Z"
  business_owner: "customer-support-owner"
  security_reviewer: "third-party-assurance-team"
responses:
  - question_id: "TPQ-02"
    vendor_response: "PARTIAL"
    vendor_explanation: >
      MFA applies to SSO admins; emergency local access
      has a documented exception.
    evidence_refs: ["TP-EV-2026-044"]
    assurance_verdict: "FAIL"
    scope_limitation: "Emergency local admin access"
    finding_id: "TP-F01"
  - question_id: "TPQ-11"
    vendor_response: "YES"
    vendor_explanation: "DR runbook reviewed in tabletop"
    evidence_refs: ["TP-EV-2026-052"]
    assurance_verdict: "INCONCLUSIVE"
    scope_limitation: "No end-to-end restore demonstration"
    finding_id: "TP-F03"
decision:
  status: "DEFER_PRODUCTION"
  allowed_interim_scope: "sandbox-with-synthetic-data-only"
  authority: "designated-third-party-risk-owner"
  decision_at: "2026-11-28T10:00:00Z"
  conditions:
    - "Resolve TP-F01 before production privileged access"
    - "Validate logging and retention for customer-data scope"
  next_review_on: "2026-12-15"
  change_triggers:
    - "new-subprocessor"
    - "privileged-access-change"
    - "security-incident"
evidence_store: "restricted-tprm-repository"
~~~

This is a **fictional data sample**. Vendor response, verdict, and risk decision form three distinct layers. A vendor may answer YES on DR because of a tabletop, while the assessor keeps INCONCLUSIVE for end-to-end restore testing. Real records must use verified IDs, deadlines, scopes, vendors, and approvals.

### 12.3. Linking requirement → question → evidence → finding

Example traceability chain:

~~~mermaid
flowchart TD
    R["Requirement: production admins cannot use weak auth"] --> C["Control: MFA on all interactive admin paths"]
    C --> Q["TPQ-02: question and scope"]
    Q --> A["Vendor response: PARTIAL"]
    A --> E["Evidence: SSO MFA + local exception path"]
    E --> V["Assurance verdict: FAIL for full-scope assertion"]
    V --> F["TP-F01: finding and risk"]
    F --> ACT["Remediation: fix local path/PAM"]
    ACT --> TEST["Retest effective auth controls"]
    TEST --> DEC["Risk owner reviews decision"]
~~~

Such traceability supports audits: reviewers can identify which evidence underpinned the final decision and locate the exact artifact during re-examination.

### 12.4. Versioning and record integrity

Never silently overwrite old answers, evidence files, or decisions. When a vendor submits new evidence:

1. Tag the version/cutoff of the current assessment.
2. Store the new artifact with provenance metadata and effective date.
3. Document which assessment observations changed.
4. Retest the relevant assertion; retain previous results as history.
5. Route updated decisions to authorized approvers if residual risk changes.
6. Log change events to the audit trail and notify relevant stakeholders.

Retention and access-control policies for questionnaires should match sensitivity. Vendor security reports need not be kept indefinitely once legitimate purposes and obligations end.

## 13. Contracts and onboarding conditions

### 13.1. Translating requirements into enforceable obligations

A questionnaire is an assessment and communication tool; however, key requirements must be codified in contracts, security addenda, or shared-responsibility matrices. Clauses typically reviewed—subject to law and service type—include:

- **Data protection:** purpose, data types, processing rights, locations, permissions, and deletion/return rules.
- **Security baseline:** mandatory service controls, exceptions, and maintenance duties.
- **Incident notification:** definition of reportable incidents, recipients, channels, timelines, and required details per applicable duties.
- **Audit/assurance:** periodic evidence deliverables, shareable independent reports, alternative verification methods, and confidentiality safeguards.
- **Subprocessors:** conditions for engaging subprocessors, change notices, flow-down duties, and objection handling per agreement.
- **Vulnerability management:** remediation responsibilities, disclosure coordination, and notice of customer-impacting changes.
- **Resilience:** agreed service/data targets, continuity, RTO/RPO, or recovery commitments.
- **Exit/transition:** data export, access revocation, copy deletion, and transition assistance where feasible.

Terms must **fit the agreed service**, avoiding vague phrasing like "vendor guarantees absolute security". Legal, privacy, or sector-specific issues must be reviewed by qualified specialists rather than inferred from questionnaires.

### 13.2. Onboarding approval goes beyond signing the contract

Before granting production access or data, verify customer-side operational readiness:

| Condition | Example check |
|---|---|
| SSO/identity | Users and admins log in via proper IdP with no out-of-scope bypass paths |
| Least privilege | API keys/roles scoped to exact actions and resources, backed by deny tests |
| Data minimization | Only necessary fields are transmitted to the vendor |
| Network integration | Endpoints/egress, webhook verification, certificates, and logging match design |
| Log/audit | Test events appear in monitoring with accurate timestamps and actors |
| Contract obligations | Key terms approved and archived under correct version |
| Finding gate | Critical blockers resolved or covered by authorized risk decisions |
| Owner/contacts | Service owner, support, incident channels, and escalations established |
| Exit readiness | Know how to export/delete data, revoke tokens, and sever connections |

A vendor with strong evidence still poses major risk if the customer issues full-admin API tokens or uploads unnecessary sensitive data. This is why **third-party assurance must include shared-responsibility checks**.

### 13.3. Practical limits on audit rights

Some vendors only provide independent reports or security portals and prohibit direct testing against production environments. That does not automatically imply poor security. Buyers should evaluate alternative evidence, access limits, and negotiable terms. Never conduct unauthorized penetration testing or scanning against vendor infrastructure without explicit permission.

## 14. Continuous assurance post-signing

Risk does not stop when a questionnaire is approved. Vendors may change administration teams, infrastructure, cloud regions, subprocessors, authentication methods, or data processing workflows.

### 14.1. Reassessment triggers

A mature process tracks:

1. **Approved schedule:** refresh risk tier, key evidence, exceptions, and owners.
2. **Service changes:** new products/add-ons, deeper integrations, new privileges, or higher data volumes.
3. **Vendor changes:** legal entity changes, subprocessors, hosting regions, processing methods, or key custody.
4. **Security incidents:** incident notices, breaches, outages, or vulnerabilities affecting the service.
5. **Audit/test outputs:** new reports with exceptions, scope shifts, or critical findings.
6. **Evidence expiration:** older reports no longer cover the period or meet freshness rules.
7. **Unmet obligations:** breached SLAs, incident communication, investigative support, or finding remediation.
8. **Customer risk shifts:** data becomes more sensitive or the service becomes a critical dependency.
9. **Exit preparation:** evaluate data, privileges, and integrations prior to terminating engagement.

Minor changes do not require re-running the entire questionnaire from scratch. Use a **delta assessment** targeting impacted controls alongside scope and risk-tier reviews; always document why unaffected controls remain unchanged.

### 14.2. Tracking findings

A finding is never closed simply because the vendor reports "fixed". Require:

- Description of the unmet assertion and pre-fix scope.
- Change records or concrete evidence of the modification.
- Verification that the control operates within the right service and timeframe.
- Cross-check of remaining unfixed scopes, exceptions, and compensating controls.
- Updates to status, owner, risk decision, and review schedule.
- Customer-side re-checks when applicable, such as integration rights, log exports, or data flows.

An MFA fix on a vendor employee portal does not resolve a finding involving service-account tokens or local admin paths if those were the affected scope.

### 14.3. When a vendor relationship ends

Third-party assurance must also ensure clean **offboarding**:

- Revoke SSO apps, API keys, OAuth grants, VPN, SSH, or vendor support access.
- Halt data streams and webhooks.
- Export/verify data usability before vendor-side deletion.
- Request data handling per retention, backup, and mandatory storage clauses.
- Verify subprocessors and dependent systems are addressed per contractual scope.
- Archive confirmations/records and post-exit verification evidence.
- Update inventory, assets, contacts, and monitoring to remove vendor dependencies.

A "data deleted" notice should specify data categories and valid retention exceptions—such as backups awaiting scheduled expiration—rather than implying every byte vanishes instantly.

## 15. Measuring security questionnaire program effectiveness

### 15.1. KPIs with denominators and limitations

| KPI | Suggested measurement | Common misinterpretation |
|---|---|---|
| **Assessment coverage** | Third-party services requiring assessment with current evaluations / total services requiring assessment | Inventory missing shadow SaaS skews denominator |
| **Critical control coverage** | Critical controls verified PASS / total applicable critical controls | Do not count self-attested YES as PASS |
| **Evidence coverage** | Assertions backed by scoped, timely evidence / mandatory assertions | Artifact existence does not prove quality |
| **Response completion rate** | Questions validly answered by vendor / total required questions | Measures progress, not mitigated risk |
| **Inconclusive backlog** | Assertions lacking evidence by age and severity | UNKNOWN never equals zero risk |
| **Overdue findings** | Overdue findings lacking passing retest / total due findings | Vendor "Done" may remain unverified |
| **Exception expiry** | Expired unrenewed exceptions / total due exceptions | Missing owner or expiry is itself an issue |
| **Reassessment timeliness** | Assessments reviewed on time / total due | Segment by tier/risk criticality |
| **Vendor change responsiveness** | Time from change trigger to updated scope/decision | Depends on trigger detection capability |
| **Incident communication performance** | Notifiable events handled within requirements / total qualifying events | Requires ground truth and agreed timelines |
| **Exit completion** | Offboarded vendors with revocation and data-handling evidence / total exited vendors | Clicking "cancel subscription" is insufficient |

A "95% YES" metric creates false comfort. If the remaining 5% involves critical gates, the assurance program still carries high risk. Report **by domain, risk tier, service criticality, and critical finding count**.

### 15.2. Distinguishing types of coverage

Suppose in one cycle:

- 20 third-party services require assessment.
- 18 services submitted completed questionnaires.
- 16 services completed security review.
- 13 services hold sufficient evidence for all in-scope critical controls.
- 3 services await resolution of major findings.

Then:

- **Questionnaire response coverage:** 18/20 = 90%.
- **Assessment completion coverage:** 16/20 = 80%.
- **Service-level verified critical control coverage:** 13/20 = 65%, given the denominator of 20 mandatory services.

Never use 16 or 13 as the denominator without declaring the definition. Nor infer that 65% of the enterprise's vendors are "secure" in an absolute sense; this is solely the share of services substantiating key assertions within the assessment scope.

### 15.3. High quality does not mean longer questionnaires

Overly long questionnaires push vendors toward boilerplate answers and leave reviewers insufficient time to verify evidence. An effective program measures **actionable findings, decision turnaround, risk reduction achieved, and passing retests**, not just question counts dispatched.

Maintain a **reusable baseline questionnaire** mapped to control frameworks and risk tiers, supplemented by service/data-flow specifics. When reusing evidence, check scope, dates, and changes; never reuse stale files based solely on matching filenames.

## 16. Common mistakes when using security questionnaires

| Mistake | Consequence | Remedy |
|---|---|---|
| Sending the same 200 questions to every vendor | High burden, lower answer quality | Risk-based tiers and conditional branching |
| Asking "Do you have MFA?" without specifying admins/systems | YES hides bypass paths | Specify all access paths and identity scopes |
| Accepting "Yes" as PASS | Zero proof of effectiveness | Require evidence and separate reviewer verdicts |
| Treating a certificate as covering the entire vendor | Misses services outside ISMS scope | Check legal entity, product, region, period |
| Mistaking SOC 2 reports for absolute assurance | Overlooks exceptions and customer controls | Read scope, period, conclusions, and CUECs |
| Accepting DR tabletop reports instead of restores | Unproven RTO/RPO | Require end-to-end tests or mark INCONCLUSIVE |
| Not asking about subprocessors | Blind spots in data flows and duties | Data flows, sub-registries, update triggers |
| Averaging scores to offset critical FAILs | Go-live with unmitigated severe risks | Separate critical gates and risk acceptances |
| Marking NOT_APPLICABLE without rationale | Hides required controls | Require justification and scope review |
| Treating UNKNOWN as NO or YES | Inaccurate conclusions | Mark INCONCLUSIVE with evidence-collection plan |
| Demanding raw secrets/detailed pentest exploits | Increases leak risk | Redaction, controlled reviews, tailored summaries |
| Ignoring customer-side controls | Shared-responsibility gaps | Responsibility matrices and onboarding checks |
| Storing reports in broad-access folders | Leaks architectures, flaws, and vendor data | Restricted evidence store, retention, audit access |
| Assessing only at contract signing | Control drift and overdue findings | Trigger-based and periodic reassessments |
| Closing findings when vendor claims fixed | Control effectiveness unproven | Retest in scope and retain evidence |
| Ignoring exit controls | Tokens or data linger post-contract | Offboarding checklists and credible confirmations |

## 17. Self-check exercises

**Q1.** A vendor answers YES to "Is data encrypted at rest?" and sends a corporate encryption policy. Can we mark PASS immediately?

**Hint:** Not yet. Verify in-scope data and service, storage locations, key-management duties, actual configurations, or period- and scope-aligned evidence. A policy proves only part of control design.

**Q2.** An independent audit report shows no major findings, yet its scope excludes the API add-on the customer plans to buy. What is a sound conclusion?

**Hint:** The report applies to covered components; the API add-on requires separate evidence or testing. Do not extrapolate PASS to the whole service.

**Q3.** A vendor claims DR meets a 1-hour RTO because they ran a tabletop. What follow-up questions should you ask?

**Hint:** Failure scenario, scope, target RTO/RPO, T0/T1 timestamps, data consistency, end-to-end service tests, and security control verification. A tabletop is not proof of achieved restore times.

**Q4.** A vendor answers YES to 98% of questions yet lacks MFA for privileged production support accounts. Is an average-score evaluation appropriate?

**Hint:** No. Evaluate critical gates based on privileges, data, and exploitability; defer go-live or limit scope pending remediation and retesting.

**Q5.** A vendor marks NOT_APPLICABLE for personal data management, yet data flows show they receive customer emails and tickets with personal data. How do you handle this?

**Hint:** Require explanation of the contradiction, update the data inventory, and re-evaluate applicability; do not allow NOT_APPLICABLE when real data is in scope.

**Q6.** Evidence shows SSO MFA is enabled, yet local break-glass admin accounts are unassessed. Should we mark YES/PASS?

**Hint:** If the assertion covers all interactive admin paths, the reviewer cannot pass full scope. Document an exception or INCONCLUSIVE/FAIL per verified facts; require checking local paths.

**Q7.** A customer uses a full-privilege API key to access a SaaS even though the vendor meets all platform controls. Who owns the risk?

**Hint:** Examine shared responsibility. The customer may be responsible for least-privilege token scoping and credential protection, while the vendor is responsible for providing scoping/monitoring capabilities per agreement.

**Q8.** A vendor adds a new subprocessor after assessment approval. Must the entire questionnaire be re-sent from scratch?

**Hint:** Not necessarily; assess change impact, data scope, notification clauses, and affected controls. Use a traceable delta assessment and update the risk decision.

## 18. Hands-on exercise: building a questionnaire for a sensitive-data service

Suppose you belong to the third-party assurance team. A department wants to purchase a SaaS platform to analyze customer feedback. The service will receive names, email addresses, and support messages; it uses import/export APIs, SSO, and an analytics subprocessor. After three months, the department plans to add direct internal database connectivity.

**Tasks:**

1. Diagram data flows and list in-scope data zones, identities, log sources, and subprocessors.
2. Establish an **initial risk tier**, explaining business criticality, privacy, credential access, and outage impact factors.
3. Select at least ten questions from TPQ-01..TPQ-18; tailor scope, timeframe, applicability, and expected evidence.
4. Write two additional questions covering import/export APIs and subprocessor data scope.
5. Propose separate status sets for vendor responses, reviewer verdicts, and risk decisions.
6. Given three hypothetical responses—**YES without evidence**, **PARTIAL with MFA exception**, and **NOT_APPLICABLE contradicting data flow**—document handling and follow-up requests.
7. Build an evidence register, finding register, and a restricted onboarding decision if critical gates fail.
8. Define a **delta assessment** trigger when the department requests adding internal database connectivity.
9. Design an offboarding checklist to revoke credentials and handle data copies.

**Evaluation criteria:**

| Criterion | Meets expectations when |
|---|---|
| Scope | Accurately defines service, data, roles, regions, and subprocessors |
| Measurability | Questions are unambiguous with explicit periods and evidence |
| Analysis | Does not auto-convert YES to PASS; records limitations and evidence gaps |
| Prioritization | Critical controls evaluated by risk, not masked by averages |
| Traceability | Question ID → evidence → verdict → finding → remediation → retest |
| Governance | Assigns risk owner, access conditions, exception expiries, and change triggers |
| Lifecycle | Includes reassessment and exit verification |

## 19. Security questionnaire assurance implementation checklist

- [ ] Vendor service and legal entity are recorded in an owned inventory.
- [ ] Data flows, data classes, regions, privileged integrations, and shared responsibilities are documented.
- [ ] Risk tier classified and tailored questionnaire selected, avoiding rigid one-size-fits-all templates.
- [ ] Each question carries ID, control objective, scope, period, status options, and expected evidence.
- [ ] Conditional branches for privacy, APIs, privileged access, subprocessors, and resilience are defined.
- [ ] Vendor responses are separated from assurance verdicts and risk owner decisions.
- [ ] Evidence is checked for scope, freshness, provenance, exceptions, and effectiveness.
- [ ] SOC 2 reports, ISO certificates, and test summaries are interpreted within exact scope, period, and limits.
- [ ] Secrets or excessive artifacts are not requested; evidence is submitted via secure channels.
- [ ] Critical YES responses trace to appropriate evidence, not self-attestation alone.
- [ ] UNKNOWN and NOT_APPLICABLE include explanations and are never auto-converted to PASS.
- [ ] Critical gates are enforced independently without averaging out failures.
- [ ] Control mappings distinguish vendor versus customer responsibilities.
- [ ] Findings document risk rationale, owner, deadline, compensating controls, and retest evidence.
- [ ] Onboarding decisions state permitted data/access scope, approver, and conditions.
- [ ] Contracts/addenda reflect security and notification duties to maintain per agreement.
- [ ] Reassessment triggers cover service, data-flow, region, or subprocessor changes and incidents.
- [ ] KPI reports include inventory denominators and separate unverified items.
- [ ] Exit workflows revoke access and handle data, copies, and subprocessors.
- [ ] Audit trails preserve versions of questions, responses, evidence, findings, and decisions.

## Conclusion

**A security questionnaire is a starting tool for collecting and verifying vendor security evidence, not an independent security certification.** Assessment quality depends on accurately describing service, data, and access scopes; writing testable questions; gathering relevant, current, and sufficiently strong evidence; spotting incomplete or contradictory responses; and executing authorized risk decisions.

Within **SECURITY_SECURITY_ASSURANCE**, an effective process connects **risk → security requirement → question → response → evidence → verification → finding → remediation → retest → risk decision**. Embedding change monitoring, renewals, and offboarding into the vendor lifecycle transforms security questionnaires into part of a **continuous third-party assurance** program—enabling the organization not just to ask what vendors do, but to substantiate that key controls genuinely meet security objectives.
