# Governance for Large Enterprises

## Learning Objectives

After completing this case study, learners will be able to:

- Analyze information security risk governance challenges in a conglomerate with multiple legal entities, industries, systems, and vendors.
- Design a governance model that combines centralized direction with governance accountability at subsidiary units.
- Delineate roles among the board of directors, executive management, risk management, information security, business owners, and internal audit.
- Translate risk appetite into thresholds, limits, escalation mechanisms, and risk acceptance decisions.
- Establish cross-entity risk aggregation, shared control management, and vendor risk tracking.
- Build traceable policy, exception, reporting, assurance, and audit mechanisms.
- Develop a governance implementation roadmap aligned with maturity levels and risk priorities.

## 1. Case Study Context

### 1.1. Hypothetical Enterprise Introduction

An Phu Group is a diversified enterprise operating in Vietnam and several regional markets. The group has subsidiaries in retail, logistics, manufacturing, and digital services. Each company has different customers, processes, technology platforms, and contractual requirements. Some services are operated centrally by the Group Technology Center; some systems are managed independently by subsidiaries; many critical platforms are leased from external vendors.

The group is growing through business expansion and acquisitions. Information systems have therefore evolved across multiple phases: legacy applications at subsidiaries, shared cloud platforms, a centralized ERP system, SaaS applications, and partner API integrations. Customer and operational data are exchanged across multiple entities to support delivery, customer care, analytics, and management reporting.

Executive leadership recognizes that information security risks are no longer confined to individual systems. An incident at an identity service, cloud platform, connectivity provider, or centralized management system can simultaneously impact multiple companies. An access provisioning decision at a subsidiary can also expand access to shared group data.

To focus analysis, this case study uses illustrative names and figures. This is not data from a real enterprise and does not represent specific legal requirements of any industry.

### 1.2. Scale and Operating Structure

The group consists of:

- One parent company and six subsidiaries.
- Approximately 8,000 employees plus a seasonal workforce.
- Multiple operating sites, distribution centers, and manufacturing facilities.
- A Group Technology Center managing infrastructure, identity, and several shared platforms.
- IT teams at subsidiaries responsible for local applications and operations.
- Several SaaS services and cloud infrastructures operated by external vendors.
- Customer, HR, financial, order, shipping, manufacturing, and security data.

The current operating model is an informal federation: the parent company issues some general policies, but subsidiaries retain significant autonomy. There is no unified catalog of compliance obligations, risks, and controls across the group.

### 1.3. Events Driving Change

Within one year, the group encountered several issues:

1. A subsidiary discovered that a support vendor's administrative account remained active after the contract ended.
2. A configuration change on a shared platform disrupted multiple applications across different entities.
3. A customer assessment found inconsistent access review evidence across companies.
4. One entity signed a new SaaS contract without completing data, vendor, and access assessments.
5. Executive leadership received risk reports from multiple entities that could not be compared due to differing scoring scales, risk names, and evaluation thresholds.

These events do not necessarily share a single cause, but they show the group lacks a common governance mechanism to identify cross-entity risks, establish accountability, and provide reliable evidence.

## 2. Governance Problems to Solve

### 2.1. Fragmented Risk

Each subsidiary uses different risk assessment templates, asset inventories, and incident classifications. The same risk may be called by different names; a risk spanning multiple companies may appear in multiple registers without an overall owner.

Consequently, leadership struggles to answer:

- What are the most critical information security risks across the entire group?
- How many services depend on the same platform or vendor?
- Which risks exceed appetite and require group-level decisions?
- Which shared controls are working well, and which have gaps?
- Which entity is accountable when an incident originates from a shared service?

### 2.2. Unclear Accountability

The Group Technology Center manages the identity platform, but business owners at subsidiaries decide who needs data access. If permissions are misprovisioned, both sides may assume the other is responsible. Similarly, vendors operate infrastructure, yet the group remains responsible for managing risks to its own services and data.

### 2.3. Policies Not Translated into Operations

The group already has an information security policy, but several requirements have not been translated into procedures, configurations, accountable individuals, and evidence. There is an access management policy but no shared access review mechanism; there is a vendor assessment requirement but no unified approval gate before onboarding a service.

### 2.4. Inability to Aggregate Correlated Risks

Three subsidiaries may depend on the same cloud provider. Each company rates the vendor as medium risk because its own service has local redundancy. However, when aggregated at the group level, an outage at that provider could simultaneously impact sales, shipping, and financial reporting. Cross-entity risk exceeds what individual contract views show.

### 2.5. Status-Oriented Rather Than Decision-Oriented Reporting

Current reports focus on the number of policies issued, training courses completed, or vulnerabilities patched. These metrics are useful, yet they fail to show what risks the organization faces, which limits have been breached, which decisions must be made, and which controls have been verified.

## 3. Governance Design Objectives

Executive management tasks the GRC program with designing a governance model that meets six objectives:

1. **One common risk language:** standardize definitions, taxonomies, assessment methods, and reporting.
2. **Clear accountability at each tier:** define who owns risks, who operates controls, who oversees, and who provides independent assurance.
3. **Reusable common controls:** establish group standards while allowing supplemental requirements by industry, legal entity, and service.
4. **Risk-based governance:** prioritize critical services, sensitive data, privileged access, and vendor dependencies.
5. **Traceable decisions:** record rationale, approvers, conditions, expiration dates, and residual risks.
6. **Action-oriented reporting:** aggregate risks, gaps, trends, thresholds, and decisions requiring leadership action.

The goal is not to create a centralized approval bottleneck for every change. The goal is to set common principles and guardrails, then delegate decisions to the closest appropriate level with sufficient information and authority.

## 4. Selected Governance Model

### 4.1. Federated Model with Common Standards

The group selects a federated governance model. The group level defines baseline policies, risk appetite, methodologies, minimum standards, and reporting requirements. Subsidiaries are responsible for applying them operationally, managing risks within their scope, and meeting additional industry or contractual requirements.

The Group Technology Center operates shared platforms and centralized technical controls. Business owners at each company are responsible for processing purposes, criticality levels, access permissions, and business impact of the services they own.

This model balances three needs:

- The group needs visibility into and management of aggregate risk.
- Subsidiaries need autonomy to meet local operational needs.
- Shared controls require a clear operational owner and consistent evidence.

### 4.2. Design Principles

- Group policies set mandatory minimums.
- Subsidiaries may apply stricter requirements where needed.
- Entities cannot lower group requirements without approved exceptions.
- Risks are owned where operational control and remediation capability reside.
- Cross-entity risks have a designated overall owner.
- Shared services have a service owner and consumers with clearly defined responsibilities.
- Decisions exceeding appetite or authority must be escalated.
- Internal audit remains independent from control design and operation.

### 4.3. Governance Structure

~~~mermaid
flowchart TD
    BOARD[Board of Directors / Risk Committee]
    CEO[Group Executive Management]
    GRC[GRC and Information Security Coordination Committee]
    CISO[CISO / Group Information Security Function]
    CRO[Group Risk Management]
    LEGAL[Legal / Compliance / Privacy]
    SHARED[Technology Center and Shared Services]
    BU1[Subsidiary Executive Management]
    BU2[Business / Service Owners]
    LOCAL[Entity GRC / IT / InfoSec Focal Points]
    AUDIT[Internal Audit]

    BOARD --> CEO
    CEO --> GRC
    GRC --> CISO
    GRC --> CRO
    GRC --> LEGAL
    GRC --> SHARED
    GRC --> BU1
    BU1 --> BU2
    BU1 --> LOCAL
    AUDIT -. Independent Assurance .-> BOARD
    AUDIT -. Independent Assessment .-> GRC
~~~

The diagram depicts reference governance relationships. Internal audit is not an operational approval level and does not replace executive management accountability. Actual reporting lines must align with the enterprise's charter, organizational structure, and governance requirements.

## 5. Committee Structure and Decision Forums

### 5.1. Board of Directors or Risk Committee

The board of directors oversees strategic direction and overall risk levels per corporate governance mechanisms. Matters for review include:

- Information security risk appetite and disruption tolerance.
- Strategic risks, cross-entity risks, and threshold breaches.
- Major investments in resilience and data protection.
- Residual risks requiring high-level acceptance.
- Severe incidents and risk trends.
- Effectiveness of oversight and assurance mechanisms.

The board does not need to approve individual access requests or individual patches. The board needs sufficient information to oversee and make decisions within its authority.

### 5.2. Group Executive Management

Executive management translates direction into objectives, budgets, resources, and accountability. Executive management:

- Approves the GRC program and policies per delegation rules.
- Ensures entities have resources to execute.
- Resolves conflicts between business objectives and control requirements.
- Decides on risks within delegated limits.
- Escalates decisions exceeding authority to the board.

### 5.3. GRC and Information Security Coordination Committee

This committee is a cross-functional coordination forum and does not replace risk owner accountability. Members may include representatives from CISO, CRO, legal, compliance, privacy, IT, procurement, business continuity, and subsidiaries.

Responsibilities:

- Review critical risks and cross-entity risks.
- Track control gaps and remediation actions.
- Review exceptions with impact beyond a single entity.
- Coordinate policy changes and compliance mapping.
- Review major incidents, trends, and lessons learned.
- Propose investments or decisions needed from executive management.

The committee needs a charter, membership, meeting cadence, authority, quorum if required, minutes, escalation mechanism, and an open decision log.

### 5.4. Subsidiary Forums

Each company has an appropriate focal point or forum to manage entity-level risk. This forum reviews business risks, changes, vendors, incidents, controls, and exceptions. Issues exceeding group appetite are escalated to the group level.

### 5.5. Shared Service Coordination Meetings

For platforms used by multiple entities, a dedicated forum is needed among the service owner, Technology Center, business owners, and consumer entity representatives. The forum reviews changes, capacity, incidents, SLAs, dependencies, recovery plans, and cumulative risk.

## 6. Delineating Accountability Using the Three Lines Model

The group applies the three lines model to distinguish management, oversight, and independent assurance responsibilities. This is a functional model; each line does not strictly need to map to a separate department.

| Line | Role in Case Study | Responsibilities |
|---|---|---|
| Line 1 - Management and Operations | Entity executives, business owners, IT, control owners | Own risks, operate controls, remediate findings, and report |
| Line 2 - Support and Oversight | Risk management, CISO, compliance, privacy | Set methodology, advise, monitor, challenge, and aggregate risks |
| Line 3 - Independent Assurance | Internal audit | Independently evaluate governance, risk management, and control effectiveness |

### 6.1. Line 1 Owns Risk

Business owners understand objectives, customers, data, and service impacts. They must decide access needs, recovery priorities, and risk acceptance within authority. IT and information security operate assigned controls, but do not replace business owner accountability.

### 6.2. Line 2 Sets Methodology and Monitors

The CISO and risk management function develop methodologies, guidance, standards, and reporting. They have authority to request information, challenge unsubstantiated assessments, and escalate issues. Line 2 should not assume ownership for all entity risks, as doing so blurs the accountability of operational managers.

### 6.3. Line 3 Provides Independent Assessment

Internal audit assesses the design and effectiveness of governance, processes, and controls. Audit may issue recommendations and track actions, but should not design or operate controls it must later evaluate.

## 7. Risk Appetite and Decision Authority

### 7.1. From Appetite to Limits

Leadership approves a group-level risk appetite statement. The statement must be translated into concrete limits for data, services, access rights, vendors, disruptions, and exceptions.

Illustrative examples:

- Zero tolerance for intentional unauthorized access to sensitive data.
- Privileged permissions without an owner or monitoring mechanism are prohibited.
- Critical services must have recovery targets and tested plans.
- Critical vendors must be assessed before processing data or operating services.
- Risks exceeding thresholds must be escalated and documented in writing.

These statements must be operationalized through metrics and criteria. "Zero tolerance" does not mean the organization can guarantee an incident will never occur; it means the risk is prioritized for treatment and not accepted as a normal operating state.

### 7.2. Example Thresholds and Escalation Triggers

| Topic | Illustrative Metric / Threshold | Action When Breached |
|---|---|---|
| Privileged access | Privileged account without a clear owner | Temporarily restrict per procedure, verify, and escalate |
| Access reviews | Sensitive permissions overdue for review | Open remediation action, report to owner |
| Data | Sensitive data transferred to an unassessed service | Halt processing expansion, assess scope and risk |
| Vendors | Critical service lacks a viable exit plan | Plan dependency reduction and escalate |
| Continuity | Test results exceed approved RTO/RPO | Identify gaps, invest, or make risk decision |
| Exceptions | Exception expired while access/control deviation persists | Escalate, revoke, or re-approve per authority |

Quantitative thresholds must be built from BIA, operational data, obligations, and actual capacity. A template number should not be copied across every subsidiary.

### 7.3. Authority Matrix

| Decision | Proposing Level | Reference Approval Level |
|---|---|---|
| Risk within appetite, single-service scope | Service owner | Entity leadership per delegation |
| Time-bound control exception, limited impact | Control owner and entity | Entity risk authority |
| Risk affecting multiple companies | Cross-entity risk owner | Executive management / committee per authority |
| Risk exceeding group appetite | Executive management and CRO/CISO present | Governing authority per corporate charter |
| Extended outage of critical service | Service owner and IC during incident | Executive management per emergency matrix |
| Group policy changes | CISO/CRO/Legal propose | Executive management or board per delegation |

The formal matrix must rely on the corporate charter, financial regulations, risk policies, and internal delegations. The table above is a design template for discussion.

## 8. Standardizing Risk Management Methodology

### 8.1. Common Risk Taxonomy

The group builds a shared taxonomy so entities classify consistently:

- Information security governance and strategy.
- Assets and data.
- Identity and access.
- Architecture, infrastructure, and configuration.
- Software development and change.
- Operations, monitoring, and incident response.
- Business continuity and recovery.
- Vendors and supply chain.
- Privacy and data governance.
- Compliance, contracts, and obligations.
- Personnel, awareness, and insider behavior.
- Physical and environmental risks.

The taxonomy must be stable enough for comparison over time while still allowing subcategories for emerging risks.

### 8.2. Risk Record Structure

Each risk requires:

- Identifier and short name.
- Cause - event - consequence scenario description.
- Affected assets, services, data, and entities.
- Risk owner and action manager.
- Detection source and identification date.
- Inherent risk and assessment method.
- Existing controls and effectiveness evidence.
- Residual risk.
- Related appetite/limits.
- Treatment option, deadline, and resources.
- Acceptance or escalation decision.
- Status, review date, and change history.

### 8.3. Scenario-Based Risk Description

Use the structure:

**Due to [cause/condition], [risk event] may occur, resulting in [consequence] for [objective/asset/service].**

Example: "Due to subsidiaries sharing a single identity platform without an independent fallback, an outage or compromise at the platform could disrupt access and simultaneously affect multiple critical services."

This description is more useful than "high cloud risk" because it states the dependency, event, and consequence needed to design treatment measures.

### 8.4. Evaluation and Comparison

The group standardizes likelihood scales, impact scales, and risk rating rules. When aggregating, scenario details and individual impacts must be preserved rather than merely summing entity scores. A risk may have low probability at an entity level yet massive group-wide impact because multiple services share the dependency.

## 9. Cross-Entity Risk Aggregation

### 9.1. Why Aggregate?

Entity-level risks may be independent or correlated. The group must distinguish:

- Localized risk affecting only one company.
- Common risk caused by a centralized service supporting multiple companies.
- Correlated risk where multiple entities are impacted by one root cause.
- Cascading risk when an incident at one entity affects another.
- Vendor or technology concentration risk.

### 9.2. Aggregation Steps

1. Standardize taxonomy and risk IDs.
2. Link risks to services, assets, vendors, and entities.
3. Identify common causes or shared points of dependency.
4. Assess impact across the entire affected scope.
5. Designate an overall owner and entity-level owners.
6. Define group-level and local treatment measures.
7. Track one cross-entity risk linked to detailed entity records.

### 9.3. Avoiding Mechanical Score Addition

Do not sum likelihood and impact scores from six companies to create a group score. Doing so risks double-counting, masking shared dependencies, or creating false precision. Aggregate by scenario, scope, impact severity, correlation, recovery capability, and appetite breaches.

## 10. Common Controls and Shared Service Responsibilities

### 10.1. Group Control Catalog

The group establishes a shared control catalog covering:

- Identity, authentication, and privileged access management.
- Data classification and handling.
- Configuration, vulnerability, and patch management.
- Change and release management.
- Logging, monitoring, and detection.
- Incident response and evidence preservation.
- Backup, recovery, and business continuity.
- Vendor and data processor management.
- Policy, training, and awareness management.
- Compliance assessment and assurance.

Each control has an ID, objective, description, scope, owner, operator, frequency, and evidence.

### 10.2. Common Controls and Local Responsibilities

For example, the Group Technology Center operates the IAM platform and ensures provisioning logs are retained. Subsidiaries are responsible for confirming business need, data owners approve access, and entity managers review outcomes. Having provisioning logs without business need confirmation means the control remains incomplete.

### 10.3. Shared Service Responsibility Matrix

| Activity | Technology Center | Subsidiary | Business Owner | CISO/CRO |
|---|---|---|---|---|
| Design shared platform | R/A | C | C | C |
| Operate and monitor platform | R/A | I | I | C |
| Define purpose and criticality | C | A | R | C |
| Approve business access | C | A | R | C |
| Execute access provisioning/revocation | R | C | A/C per process | I |
| Assess shared service risks | R/C | C | C | A/C |
| Platform incident response | R | C | C | A/C and IC per incident |
| Confirm business impact | C | A | R | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Each activity needs one clear A; actual tables may separate technical operational roles from risk owners to avoid overlap.

## 11. Policy and Standards Governance

### 11.1. Document Hierarchy

The group designs a document hierarchy comprising:

1. **Group Policies:** principles, scope, accountability, and mandatory requirements.
2. **Standards:** minimum technical or governance requirements to fulfill policy.
3. **Procedures:** task sequences, roles, inputs, outputs, and approval gates.
4. **Guidelines/Playbooks:** detailed steps for specific scenarios or platforms.
5. **Forms and Evidence:** records of requests, approvals, reviews, tests, and reports.

### 11.2. Group Policy Principles

Policies must:

- State purpose, scope, and applicability.
- Define roles and responsibilities.
- Set verifiable minimum requirements.
- Specify exception and escalation mechanisms.
- Name the document owner, approval authority, and review cycle.
- Link to supporting standards, procedures, and evidence.

### 11.3. Entity-Level Supplemental Requirements

Subsidiaries may issue detailed procedures or supplemental standards. Local documents must not conflict with group policies. When stricter legal or contractual requirements apply, the entity must document the basis and apply the supplemental provisions accordingly.

### 11.4. Version Management

Each document requires an ID, version, effective date, owner, approver, change history, and superseded documents if any. When a policy changes, affected processes, controls, contracts, and training must be identified.

## 12. Group-Level Compliance Mapping

### 12.1. Obligation Register

The group builds a register of requirement sources by legal entity, service, market, data type, industry, and contract. Do not assume every obligation applies uniformly to all subsidiaries.

### 12.2. Standardizing Obligations

Each clause is interpreted into manageable requirements, preserving source references, applicability conditions, effective dates, and confirmers. Similar obligations are linked to the control catalog while preserving differences in scope and frequency.

### 12.3. Crosswalk and Gaps

A single common control can support multiple obligations. However, actual coverage must be assessed: full, partial, design gap, implementation gap, operational gap, or evidence gap. Do not conclude compliance merely because a clause has been mapped to a control ID.

### 12.4. Managing Source Changes

When laws, regulations, contracts, or standards change, GRC identifies affected obligations, applicable subsidiaries, related controls, deadlines, and required actions. Legal/compliance confirms authoritative interpretations.

## 13. Data Governance and Information Classification

### 13.1. One Common Classification Scheme

The group adopts one shared data classification scheme so subsidiaries maintain a consistent understanding of protection levels. Examples include Public, Internal, Confidential, and Restricted. Final definitions must fit the group's data, obligations, and operations.

### 13.2. Data Owners

Data owners define purpose, classification tier, authorized access, retention periods, and sharing conditions. The Technology Center provides platforms and technical controls; it does not decide business purposes on behalf of owners.

### 13.3. Intercompany Data

When data is shared between subsidiaries, the sender, recipient, purpose, data fields, processing roles, legal basis, transmission channel, and retention period must be defined. An internal agreement does not automatically supersede legal or customer contractual obligations.

### 13.4. Derived Data and Copies

Reports, exports, logs, backups, and test data must be evaluated based on content and linkability. Do not assume copies or aggregated data carry lower sensitivity than source data.

## 14. IAM Governance and Segregation of Duties

### 14.1. One Common JML Process

The group standardizes the Joiner-Mover-Leaver process to provision, modify, and revoke access. Entities confirm business need; system or data owners approve; IAM executes; sensitive privileges are independently reviewed.

### 14.2. SoD in Sensitive Processes

The group builds a conflict matrix for activities such as vendor creation and approval, transaction creation and approval, development and deployment, access provisioning and self-approval, and administration and log deletion. Rules are enforced in IAM/IGA or applications depending on context.

### 14.3. Privileged Access

Administrative privileges require dedicated accounts, approval, time limits, session monitoring, and independent logging. Emergency access requires justification, alerting, expiration, and post-use review.

### 14.4. Access Reviews

System owners certify access periodically based on risk level. Revocation decisions must be executed and verified. Reporting "reviewed" is insufficient if actual access remains active.

## 15. Vendor Governance and Concentration Risk

### 15.1. Vendor Tiering

The group tiers vendors by criticality, data type, access level, dependency level, substitutability, and disruption impact. Vendors supporting core processes or managing sensitive data require commensurate due diligence and oversight.

### 15.2. One Vendor Lifecycle Process

The process comprises:

1. Business request and scope definition.
2. Criticality and data tiering.
3. Information security, privacy, and continuity due diligence.
4. Contract and liability review.
5. Approval prior to connection or data transfer.
6. Performance, incident, change, and evidence monitoring.
7. Renewal or service change review.
8. Service exit, data export, and deletion confirmation.

### 15.3. Visibility into Deep Dependencies

The group requires information on infrastructure, subprocessors, and shared services commensurate with criticality. Multiple direct vendors may rely on the same platform or infrastructure region; isolated contract lists cannot expose concentration.

### 15.4. Group-Wide Concentration Risk

A shared vendor needs an overall risk owner. Reports must aggregate dependent services, entities, data, and processes; substitutability; test results; and impact if a simultaneous outage occurs.

## 16. Change and Architecture Governance

### 16.1. Change Classification

Standard, normal, and emergency changes need corresponding criteria and approval flows. Changes affecting sensitive data, privileged access, connectivity, vendors, or critical services require security impact assessments.

### 16.2. Pre-Change Impact Assessment

Proposers describe before/after states, assets, data, processing flows, permissions, dependencies, controls, and rollback plans. Information security, service owners, and relevant functions assess risks; authorized approvers set deployment conditions.

### 16.3. Emergency Change Controls

Emergency changes may use an expedited process to restore service or prevent damage. Rationale, approver, minimum safeguards, logs, rollback criteria, and post-implementation review within defined timelines must be recorded.

### 16.4. Architecture and Exceptions

Architects and the CISO maintain architectural principles, trust zones, segmentation, and baseline standards. Architecture exceptions must state rationale, scope, risk, compensating controls, approver, and expiration date.

## 17. Enterprise-Scale Incident Governance

### 17.1. Command Model

The group maintains an incident command mechanism with an Incident Commander (IC) designated by severity. The IC coordinates overall response; technical leads investigate and propose actions; business owners assess impact; legal/privacy evaluate obligations; communications manage messaging; executives decide matters exceeding authority.

### 17.2. Cross-Entity Incidents

When an incident affects multiple companies, a group IC is designated as the overall command lead per policy. Each entity designates a local focal point to provide status, execute actions, and confirm impacts. Legal and operational accountabilities of each legal entity must still remain clear.

### 17.3. Common Operating Picture

The group maintains a Common Operating Picture containing:

- Incident ID, severity, and current IC.
- Affected services, data, entities, and customers.
- Verified facts, hypotheses, and unknowns.
- Containment, investigation, remediation, and recovery actions.
- Decisions made and issues requiring escalation.
- Notification obligations and approval status.
- Involved vendors and dependencies.
- Owners, deadlines, and next update time.

### 17.4. Evidence Preservation and Communication

Entities must follow evidence preservation procedures and use approved sharing channels. External communications must go through designated spokespersons and approvers. Legal and privacy determine obligations per scenario rather than applying a uniform deadline to every incident.

## 18. Resilience and Business Continuity

### 18.1. Service-Level BIA

Every critical service needs a BIA identifying time-based impacts, customers, data, obligations, dependencies, and minimum operating levels. Results establish MTPD, RTO, RPO, and MBCO.

### 18.2. Consistent Recovery Targets

RTO must be short enough to recover within tolerance limits; RPO must align with acceptable data loss; MBCO must describe minimum viable functionality. Targets must be tested end-to-end at the service level, including vendors, identity, network, data, and personnel.

### 18.3. Continuity and DR Plans

The group develops overarching plans and specific plans for critical services. Plans must define activation triggers, commanders, recovery sequence, resources, communication channels, manual workarounds, and exit criteria.

### 18.4. Testing and Gaps

Test results are compared against approved thresholds. If unmet, gaps, root causes, residual risk, interim measures, owners, and remediation deadlines must be recorded. Targets must not be altered merely to legitimize poor test results.

## 19. Assurance and Audit

### 19.1. Three Levels of Evidence

The group distinguishes:

- **Design:** approved policies, procedures, architectures, and responsibility matrices.
- **Implementation:** established configurations, roles, tools, and resources.
- **Operating:** logs, tickets, review minutes, test results, and actual actions showing controls operated during the period.

A signed policy does not prove a process operated. A configuration screenshot does not prove that configuration covers the entire estate or operated consistently over the period.

### 19.2. Risk-Based Assurance Plan

The group prioritizes independent assessment for:

- Critical services and data.
- Privileged access and SoD.
- Common controls affecting multiple companies.
- High-concentration vendors.
- Overdue or prolonged exceptions.
- Recovery plans that failed exercises.
- High-impact compliance gaps.

### 19.3. Evidence Reuse

Shared evidence can be reused across assessments if scope, period, and criteria match. For example, a centralized IAM testing report may support multiple subsidiaries if it covers the relevant tenants, configurations, and permissions. Do not reuse a shared report to draw conclusions for local systems outside its scope.

### 19.4. Finding Tracking

Each finding has a severity, root cause, owner, action, deadline, and closure criteria. Closure verifiers must examine evidence rather than relying solely on statuses updated by the action owner.

## 20. Information Architecture and GRC Platform

### 20.1. Governance Data to Link

The GRC platform must link entities:

- Legal entities, business units, services, and processes.
- Assets, data, and vendors.
- Obligation sources and clauses.
- Risks, scenarios, and ratings.
- Control objectives and controls.
- Owners, operators, and approvers.
- Evidence, assessments, findings, and actions.
- Exceptions, acceptance decisions, and expiration dates.
- Incidents, changes, and exercise results.

### 20.2. Integrated Data Sources

| System | Integrated Data | Purpose |
|---|---|---|
| HRIS | Personnel, units, titles, employment status | Identity lifecycle and accountability |
| IAM/IGA/PAM | Accounts, permissions, approvals, access reviews | Access governance and SoD |
| CMDB/Asset inventory | Systems, services, dependencies, and owners | Risk and control scope |
| ITSM | Changes, incidents, tickets, and approvals | Operational traceability |
| SIEM | Events, alerts, and logs | Monitoring evidence |
| Vulnerability management | Vulnerabilities and remediation status | Technical risk |
| Vendor management | Contracts, assessments, and renewals | Third-party risk |
| Document management | Policies, procedures, and records | Version and evidence management |
| Backup/DR | Backups, recoveries, and exercises | Resilience assurance |

### 20.3. Controlled Automation

Automation can send review reminders, collect evidence, detect exceptions, compare versions, and generate reports. However, decisions regarding legal applicability, risk ratings, risk acceptance, and assurance conclusions require confirmation by authorized personnel.

### 20.4. Data Quality

A GRC platform is only useful if identifiers, owners, scope, and statuses are accurate. Authoritative sources per field, sync rules, data stewards, and handling of duplicate or stale records must be defined.

## 21. Governance Reporting for Leadership

### 21.1. Reporting Is More Than Count Dashboards

Leadership needs to understand exposure, trends, impacts, and required decisions. Reports should combine quantitative metrics with contextual explanations.

### 21.2. Quarterly Report Structure

1. Group-wide critical risks and changes from prior period.
2. Risks exceeding appetite, thresholds, or limits.
3. Severe incidents and verified impacts.
4. Vendor, technology, and shared-service concentration risks.
5. Critical control status and gaps.
6. Active, expiring, or overdue exceptions.
7. Resilience and exercise results.
8. New compliance obligations and source changes.
9. Behind-schedule remediation actions.
10. Decisions, budgets, or escalations requiring leadership action.

### 21.3. Group-Level Metrics

| Metric | Interpretation |
|---|---|
| Residual risks exceeding appetite | Indicates issues needing decisions or priority treatment |
| Cross-entity risks with an overall owner | Shows governance coverage of shared dependencies |
| Percentage of critical controls with timely operating evidence | Shows ability to prove control effectiveness |
| Overdue exceptions | Shows accepted risks not remediated on time |
| Unreviewed privileged permissions | Indicates access control gaps |
| Critical vendors without tested exit plans | Indicates hard-to-replace dependencies |
| Critical services failing RTO/RPO in tests | Indicates insufficient recovery capability |
| Overdue audit actions | Indicates unaddressed findings |
| Incident detection and coordination time | Shows detection and command effectiveness |
| Percentage of mapped obligations confirmed and assessed | Shows compliance requirement management maturity |

Do not set targets to reduce every metric to zero. For instance, rising finding counts may reflect improved monitoring. Examine finding quality, severity, trends, and remediation capacity.

## 22. 12-Month Implementation Plan

The group does not deploy all components simultaneously. The roadmap is phased to build foundations, address priority risks, and scale.

| Phase | Focus | Deliverables |
|---|---|---|
| Months 1–2 | Mandate and governance design | Charter, roles, authority matrix, entity and critical service inventory |
| Months 3–4 | Methodology standardization | Taxonomy, risk scales, appetite, risk register templates, and escalation mechanism |
| Months 5–6 | Controls and obligations | Control catalog, obligation register, priority mappings, baseline policies |
| Months 7–8 | Shared risks | Dependency map, critical vendors, IAM/SoD, and shared service controls |
| Months 9–10 | Assurance and operations | Testing plan, evidence collection, reporting, and finding tracking |
| Months 11–12 | Effectiveness review and scaling | Independent review, improvements, next-year plan, and rollout across entities |

### 22.1. Phase 1: Mandate and Design

Executive management approves objectives, scope, resources, and sponsors. The CISO and CRO collaborate to build the governance model, committee charter, authority matrix, and reporting mechanism.

### 22.2. Phase 2: Methodology Standardization

Align on taxonomy, rating scales, inherent/residual risk definitions, appetite, thresholds, and record templates. Select several critical services to pilot the methodology before broad rollout.

### 22.3. Phase 3: Controls and Obligations

Build the control catalog, map priority requirement sources, and assign owners and evidence. Do not try to map every clause immediately; prioritize sources with imminent deadlines, high impact, and broad scope.

### 22.4. Phase 4: Shared Dependencies

Map services, platforms, vendors, data, and failure domains. Focus on addressing privileged access, SoD, identity services, backups, and vendors with cross-entity impact.

### 22.5. Phase 5: Assurance and Operations

Establish design/operating assessment procedures, evidence collection, and finding management. Pilot dashboards and reports with a leadership group before expanding.

### 22.6. Phase 6: Effectiveness Review

Verify whether governance produces timely decisions, clear accountability, and reduced gaps. Adjust structure, methodology, tooling, and resources based on results.

## 23. Difficult Decisions During Implementation

### 23.1. Standardization or Flexibility?

If the group standardizes every process down to keystrokes, entities may struggle to address local specifics. If every entity decides independently, the group cannot aggregate risks. The right approach is standardizing outcomes and minimum requirements while allowing varied implementation methods when equivalent or higher protection is proven.

### 23.2. Centralization or Delegation?

Shared services need a central owner, while business and data decisions must reside with accountable entities. Emergency powers may be centralized per the authority matrix, provided limits and post-incident reviews apply.

### 23.3. One GRC Tool or Multiple Tools?

A shared platform improves aggregation, yet it does not necessarily replace specialized tools. The group must define authoritative sources, common identifiers, and integration interfaces. Do not purchase tools before processes, data, and accountabilities are defined.

### 23.4. Remediate Legacy Risks or Design Governance First?

Both must happen in parallel. Severe risks need immediate treatment; governance must be established to sustain controls and prevent recurrence. Do not wait for the entire framework to finish before fixing misprovisioned privileged access or a vendor lacking essential controls.

### 23.5. Accept Exceptions or Halt Operations?

Decisions must weigh impact, appetite, obligations, alternatives, and authority. Exceptions require expiration dates, compensating controls, and an accountable acceptor. If no effective measures exist or obligations forbid it, restricting or halting the activity may be necessary.

## 24. Expected Outcomes After 12 Months

If properly implemented and operated, the group expects:

- An approved governance mechanism with clear forums and authorities.
- Each subsidiary has risk owners and GRC focal points.
- Unified taxonomy, assessment methodology, and risk appetite.
- Cross-entity risks and shared dependencies identified.
- Critical controls have owners and evidence.
- Priority obligations mapped to controls and assessed.
- Privileged access and SoD conflicts tracked.
- Critical vendors assessed with appropriate continuity plans.
- Major incidents managed with an IC, operating picture, and decision log.
- Critical services have impact tolerances, RTO/RPO/MBCO, and test results.
- Leadership reporting focused on risks, trends, and decisions.
- Findings and exceptions have owners, deadlines, and closure verification.

These outcomes do not mean every risk is eliminated or every obligation is automatically met. They demonstrate the organization possesses a verifiable mechanism for identification, decision-making, control, monitoring, and improvement.

## 25. Case Study Analysis Exercise

### 25.1. Extended Scenario

After governance is designed, the group prepares to consolidate the identity platforms of six companies into one shared IAM service. The project standardizes authentication and lowers operational costs, but increases dependency on a single platform and central administration team.

During piloting, the project team discovers:

- Several legacy applications do not fully support strong authentication.
- One subsidiary has service accounts with unknown owners.
- A support vendor requires administrative access during the transition.
- IAM recovery plans have not been tested alongside critical applications.
- Several business owners have not completed access reviews.
- No unified process exists for emergency access if the primary IAM platform goes down.

The project team wants to deploy within the current quarter to meet consolidation targets.

### 25.2. Analysis Requirements

1. Identify stakeholders and risk owners at the group, subsidiary, and shared-service levels.
2. Develop at least five risk scenarios for the IAM consolidation project.
3. Distinguish concentration risk, transition risk, privileged access risk, and SoD risk.
4. Propose approval gates and pre-deployment conditions.
5. Design responsibilities among the Technology Center, business owners, IAM, CISO, CRO, and vendors.
6. Propose a plan for managing ownerless service accounts and vendor privileges.
7. Define requirements for recovery testing, emergency access, and operating capability during a primary IAM outage.
8. Identify residual risks needing escalation and the authorities qualified to accept them.
9. Propose monitoring metrics during transition and post-launch operations.
10. List evidence to retain for auditing the deployment decision.

### 25.3. Solution Guidance

A strong plan treats shared IAM as a critical service with cross-entity dependencies. Do not evaluate login features alone; evaluate provisioning, revocation, recovery, service accounts, vendor access, logging, SoD, and dependent applications.

Pre-deployment conditions may include:

- Identity and service account inventory with assigned owners.
- Vendor access scoped, time-bound, approved, and monitored.
- Business owners complete reviews of critical permissions.
- Legacy applications have approved compensating controls.
- End-to-end IAM and application recovery tests meet criteria.
- Protected break-glass process with post-use audit in place.
- Administrative logs forwarded to an independent repository.
- Rollback plan, phased rollout, and stop-work criteria established.

If a critical condition is unmet, the project team must assess impact and submit decisions per the authority matrix. Meeting schedule targets is not automatic grounds for accepting risks beyond appetite.

### 25.4. Learner Deliverables

Learners should prepare:

- Governance diagram and RACI matrix.
- Risk register for the IAM consolidation project.
- SoD conflict matrix.
- Go/no-go criteria table.
- Risk treatment and exception plan.
- Testing and recovery plan.
- A SITREP or decision paper for executive management.
- List of evidence and monitoring metrics.

## 26. Executive Decision Paper Template

The following template helps turn risk analysis into a traceable decision.

~~~text
TITLE: Decision to Deploy Shared IAM Service
SUBMITTER: Program Owner / CISO
DATE: [Submission Date]
SCOPE: [Legal entities, services, systems]

1. OBJECTIVE AND CONTEXT
2. SCOPE AND STAKEHOLDERS
3. OPTIONS
4. RISKS AND IMPACTS
5. CONTROLS AND TEST RESULTS
6. GO / NO-GO CONDITIONS
7. RESIDUAL RISKS AND EXCEPTIONS
8. RESOURCES AND COSTS
9. RECOMMENDATION
10. AUTHORIZED APPROVER AND DECISION
11. CONDITIONS, DEADLINES, AND REVIEW DATE
12. ATTACHED EVIDENCE
~~~

A decision paper must present both options and consequences. If proposing conditional deployment, clearly state which conditions are mandatory pre-launch, which can be completed post-launch with interim controls, who verifies them, and consequences if unmet.

## 27. Common Mistakes in Large Enterprise Governance

- **Centralizing every decision:** creates approval bottlenecks and blurs entity accountability.
- **Delegating without common standards:** prevents risk aggregation and control effectiveness comparison.
- **Treating the CISO as owner of all risks:** business owners and operational units shirk accountability.
- **Assuming the parent company is liable in place of all entities:** ignores entity-specific scope and obligations.
- **Creating committees without authority:** frequent meetings without decisions, owners, or deadlines.
- **Reporting only risk scores:** ignores scenarios, dependencies, impacts, and correlated risks.
- **Mechanically summing risk scores:** double-counts or obscures simultaneous-impact events.
- **Counting policies:** fails to verify whether controls are implemented and operating.
- **Buying GRC tools before standardizing data:** automates inconsistency.
- **Equating mapping with compliance:** links exist without operating effectiveness evidence.
- **Ignoring vendors and subprocessors:** blindsides shared points of dependency.
- **Failing to manage exceptions:** risks are accepted without expiration or compensating controls.
- **Letting internal audit operate controls:** compromises assurance independence.
- **Skipping end-to-end service testing:** individual components pass while the overall service fails recovery targets.
- **Failing to track actions:** findings and lessons do not translate into real change.

## 28. Conclusion

Governance for large enterprises must establish a unified accountability and decision system across the group while preserving appropriate autonomy for each subsidiary. A federated model with baseline policies, common methodologies, entity-level risk owners, and centralized oversight addresses fragmentation without turning every activity into a centralized approval queue. Governance effectiveness is demonstrated through cross-entity risk aggregation, translating appetite into limits, managing controls and obligations, overseeing vendors, coordinating incidents, testing resilience, and providing evidence. GRC tools and reporting create value only when data quality is sound, accountability is clear, and decisions are tracked through completion.
