# Scope change assessment

## 1. What is scope change assessment?

**Scope change assessment** is the structured process of evaluating the impact of a proposed addition, removal, or modification to a project or product prior to deciding on approval and implementation. The assessment determines how the change alters objectives, functionality, users, data, systems, integrations, suppliers, locations, timelines, or responsibilities; from there, it examines effects on risks, controls, obligations, resources, and acceptance criteria.

In information security risk governance, a scope change can introduce new risks or alter the severity of known risks. For example, a project originally scoped to build an internal portal for employees later adds access for customers and partners. This change can expand the attack surface, introduce new categories of personal data, require external authentication, generate new integrations, and alter monitoring requirements. Simply updating the feature list without evaluating these impacts could lead the organization to deploy an insufficiently controlled scope.

Scope change assessment helps the organization answer:

- What exactly is being added, removed, or modified?
- Have business objectives and benefits changed?
- Which people, systems, data, and suppliers are affected?
- Which risks, obligations, and controls are impacted?
- Are the plan, budget, capacity, and dependencies still feasible?
- What additional conditions, testing, or evidence are required before putting the change into use?
- Who holds authority to approve and who is responsible for tracking?

Within the **SECURITY_GOVERNANCE_RISK** module, scope change assessment connects project and product governance with risk management, control design, supplier management, exceptions, approvals, and residual risk tracking. The objective is to ensure change decisions are well-founded and traceable.

## 2. Project scope and product scope

These two concepts are related but must be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Project scope | Work, deliverables, activities, and boundaries needed to complete the project | Designing, building, testing, and deploying the customer service portal |
| Product scope | Features, characteristics, users, services, and behavior the product provides | Customers logging in, viewing records, submitting requests, and uploading documents |
| Scope baseline | Approved version of scope serving as the basis for change control | Approved list of features, requirements, deliverables, and acceptance criteria |
| Change request | Formal proposal to modify the baseline or committed content | Adding a partner API and enabling bulk data downloads |

A product change usually entails a project change: adding features may require extra design, development, testing, and resources. Conversely, changing project delivery methods can alter product risk even if functionality stays constant—such as migrating data to a new cloud provider or outsourcing operations.

Assessments must examine both perspectives. Reviewing only work scope without inspecting product behavior can miss risks in actual usage. Reviewing only features without inspecting delivery methods can miss risks from environments, suppliers, integrations, and data migration.

## 3. What counts as a scope change?

Scope changes can emerge across multiple dimensions:

1. **Functionality:** adding, modifying, or removing features; altering business flows or operational privileges.
2. **Users and audiences:** expanding from employees to customers, partners, suppliers, or anonymous users.
3. **Data:** collecting additional fields, changing processing purposes, extending retention, exporting data, or handling more sensitive data.
4. **Systems and architecture:** adding services, environments, network zones, APIs, devices, cloud platforms, or shared components.
5. **Integrations:** connecting internal systems, partners, payment gateways, identity services, or analytics platforms.
6. **Suppliers:** adding vendors, subprocessors, outsourced services, or shifting operational responsibilities.
7. **Locations and legal entities:** changing storage locations, opening new markets, changing providing entities, or changing data processing entities.
8. **Operations:** changing support hours, on-call models, recovery procedures, service levels, or incident handling.
9. **Timelines and resources:** altering deployment milestones, budgets, capacity, staffing, or dependencies.
10. **Acceptance criteria:** changing security conditions, performance targets, availability, or required evidence.

Not every change increases risk. Removing an unused interface can shrink the attack surface; switching to stronger authentication can improve controls. Even beneficial changes must still be evaluated to confirm impacts, dependencies, deployment conditions, and controls needing updates.

## 4. Distinguishing scope changes from deviations and clarifications

| Situation | Meaning | Handling approach |
|---|---|---|
| Scope change | Modifying approved content | Create a change request, assess impact, and obtain approval |
| Clarification | Clarifying existing requirements without changing outcomes or commitments | Record the interpretation and confirm with the requirement owner |
| Defect correction | Fixing bugs so the product meets approved requirements | Manage via defect and testing workflows; assess risk if safety/security is affected |
| Scope creep | Gradual scope expansion bypassing formal assessment and approval | Bring changes under control, assess impact, and update the baseline |
| De-scope | Removing or deferring part of the scope | Assess impact on objectives, obligations, controls, and acceptance criteria |
| Emergency change | Urgent change to handle an incident or immediate threat | Use a restricted emergency workflow, log actions, and conduct post-implementation review |

A clarification request can become a scope change if the answer alters features, data, users, architecture, or obligations. Project teams must not self-classify a change as "minor" simply to bypass approval.

## 5. Why can scope changes alter risk?

Risk depends on context, assets, threat sources, weaknesses, controls, and consequences. When scope shifts, one or more of these factors can shift:

- New assets increase the number of targets needing protection.
- New users introduce new identities, privileges, and access patterns.
- New data alters sensitivity, obligations, and breach consequences.
- New integrations create additional transmission paths, credentials, and dependency points.
- New suppliers alter trust boundaries and accountability.
- New environments or locations alter technical controls and applicable requirements.
- Compressed schedules can reduce time for design, testing, or finding remediation.
- Removing a component can eliminate controls or functions relied upon by other components.

For instance, adding a bulk data export feature may not alter the types of data stored, yet increases the speed and volume of data exfiltrable during a single account compromise. Data leakage risk can therefore rise even if storage architecture stays unchanged.

## 6. Impact dimensions to evaluate

Scope change assessment must inspect multiple dimensions concurrently, not merely budget and schedule.

| Impact dimension | Questions to examine | Example evidence or outputs |
|---|---|---|
| Business objectives | Does the change alter goals, benefits, or beneficiary groups? | Updated business case, owner approval |
| Requirements and features | Are there new, removed, or revised requirements or criteria? | Requirement traceability, backlog, specifications |
| Assets and data | Are new data, systems, devices, or classification levels introduced? | Asset inventory, data flows, data classification |
| Security and privacy | Do threats, weaknesses, access rights, or processing purposes change? | Threat model, privacy assessment, risk assessment |
| Architecture and integrations | Are new APIs, connections, network zones, or technical dependencies added? | Architecture diagrams, API inventory, security design |
| Controls | Do existing controls remain suitable and sufficient in coverage? | Control crosswalk, control design assessment |
| Legal and contracts | Are there new obligations, licenses, clauses, or commitments? | Legal/compliance review, contracts, addenda |
| Suppliers | Are new vendors or subprocessors added, or do privileges and data change? | Vendor assessment, evidence, contracts |
| Operations and continuity | Do support, monitoring, backups, RTO/RPO, or response plans change? | Runbooks, BCP/DR, on-call roster, SLAs |
| Resources and schedule | Are budget, skills, time, and testing capacity sufficient? | Plans, estimates, assignments |
| Testing and acceptance | What additional tests are required and who verifies them? | Test plans, acceptance criteria, security tests |
| Residual risk | Post-change, what risks remain and who accepts them? | Risk register, treatment plan, approval record |

Not every dimension requires a separate report. Analysis depth should match the scale and risk of the change. However, explicitly record which dimensions were reviewed, which are irrelevant, and the rationale behind those conclusions.

## 7. Assessing impact on information security

### 7.1. Assets, data, and classification

Identify new or affected data and assets. Check:

- Which data is collected, created, received, stored, transmitted, exported, or deleted?
- Does data contain personal, financial, authentication, trade secret, or other sensitive information?
- Have processing purposes, authorized audiences, or retention periods changed?
- Are new copies, logs, caches, exports, or test datasets generated?
- Who owns the asset and who is responsible for classification?

If the change increases data sensitivity or volume, re-examine encryption, authorization, monitoring, retention, deletion, and incident handling requirements.

### 7.2. Identity and access permissions

When adding users, partners, or administrative features, inspect:

- Authentication and identity federation mechanisms.
- Role-based authorization and least privilege principles.
- MFA, privileged accounts, and service accounts.
- Provisioning, modification, periodic review, and revocation of access.
- Emergency access and exception handling.
- Activity monitoring for users and suppliers.

Adding an external user group typically necessitates dedicated onboarding, identity verification, terms of use, access revocation, and account support designs.

### 7.3. Architecture, connectivity, and attack surface

Review new components, data flows, network ports, APIs, protocols, trust zones, and dependencies. Update architecture diagrams and threat models when changes affect access paths or trust boundaries.

A new integration can create risks from API keys, service-to-service authentication, misconfiguration, data traversing third parties, or unsafe error handling. Inspect both inbound and outbound connections, integration account privileges, secret rotation mechanisms, and monitoring.

### 7.4. Development and release lifecycle

Changes can affect code branches, libraries, build pipelines, repositories, test environments, and release workflows. Review source code controls, change reviews, dependency checks, security scans, secrets management, environment segregation, and rollback capabilities.

If scope expands close to release date, determine whether adequate time remains for security testing and approvals. Never strip out critical checks to preserve a release date without an appropriate risk decision.

### 7.5. Monitoring, response, and recovery

New features must enter logging, alerting, monitoring, and response scopes. Verify whether operations can detect incidents, identify owners, isolate components, and recover the service.

If the change deepens reliance on vendors or cloud services, re-examine redundancy, backups, RTO/RPO, and vendor exit capabilities.

## 8. Assessing impact on requirements and obligations

A change can create or modify legal, contractual, policy, or standard obligations committed to by the organization. Examples:

- Beginning to process a new category of personal data.
- Transferring data to a different location or supplier.
- Opening services to users in a new jurisdiction.
- Adding a subcontractor with data access rights.
- Altering retention periods or data deletion processes.
- Modifying services in ways that affect SLA commitments or incident notification terms.

Project teams must not unilaterally conclude whether a specific regulation applies when specialist interpretation is needed. Forward change details to legal or compliance—specifying legal entities, services, data types, regions, and processing roles—to determine obligations.

Results must be reflected in the requirement register or regulatory mapping. If a new requirement emerges, verify whether existing controls satisfy it, what evidence is needed, and which gaps must be closed before the change takes effect.

## 9. Classifying change severity

Organizations can classify changes to determine assessment depth and approval authority. A reference model:

| Level | Characteristics | Handling approach |
|---|---|---|
| Minor | Does not alter objectives, sensitive data, trust boundaries, or critical controls; limited and reversible impact | Rapid assessment, record classification rationale, and approve within delegated authority |
| Moderate | Modifies certain features, users, integrations, or processes; impacts controls but manageable within current scope | Cross-functional assessment, update risks/controls and test plans |
| Major | Significant shifts in data, architecture, vendors, obligations, access rights, or objectives; may alter the risk profile | In-depth assessment, appropriate senior approval, and pre-release verification |
| Emergency | Urgent change required to handle an active incident, exploited vulnerability, or sustain essential services | Emergency approval, restricted scope, logging, and mandatory post-implementation review |

Criteria and thresholds must be standardized by the organization. Do not classify solely by budget impact or schedule delay. A low-cost change can still be Major if it exposes sensitive data to new audiences.

### 9.1. Signals requiring in-depth assessment

- Adding or altering personal, financial, or sensitive data.
- Exposing Internet access or adding external user groups.
- Adding APIs, integrations, service accounts, or admin privileges.
- Changing storage, processing, or transmission locations.
- Adding vendors, subprocessors, or altering shared responsibility models.
- Impacting critical controls or mandatory requirements.
- Altering RTO/RPO, operational models, or recovery capabilities.
- Related open audit findings, incidents, or unresolved exceptions.

## 10. Scope change assessment workflow

### Step 1. Log proposal and rationale

The requester creates a change request stating the objective, problem solved, benefits, desired timing, and why current scope cannot remain. Assign a tracking ID across the entire lifecycle.

### Step 2. Compare against baseline

Clearly describe additions, removals, and modifications relative to the approved scope. Identify affected requirements, deliverables, acceptance criteria, architecture, and milestones. Avoid generic phrases like "improve experience" without specifying concrete modifications.

### Step 3. Determine affected scope

List involved users, data, systems, processes, suppliers, legal entities, and locations. Identify which teams must participate in the assessment.

### Step 4. Classify change level

Apply minor, moderate, major, or emergency criteria. Record rationale and confirmer. If information is insufficient, do not default to low; request details or apply an appropriately cautious tier.

### Step 5. Conduct multi-dimensional impact assessment

Evaluate objectives, requirements, security, privacy, architecture, vendors, operations, budget, schedule, testing, and obligations. Each dimension needs a conclusion, rationale, and accountable party.

### Step 6. Update risks and controls

Identify new or altered risk scenarios; update likelihood, impact, controls, coverage, and residual risk. Identify control gaps and interim measures if required.

### Step 7. Develop options and conditions

Compare full approval, conditional approval, phased rollout, scope reduction, deferral, or rejection. Specify costs, dependencies, benefits, risks, and acceptance conditions.

### Step 8. Assign owners and resources

Designate accountable parties for each action, control, and risk. Confirm budget, capacity, time, suppliers, and decision authority.

### Step 9. Approve prior to implementation

Submit to the appropriate tier per change level and authority matrix. Decisions must specify approved scope, conditions, exceptions, owners, and effective dates.

### Step 10. Implement, test, and update records

Execute within approved scope; update requirements, designs, plans, risk registers, control crosswalks, vendor registers, and operational docs. Test new impacts, verify criteria, and archive evidence prior to release or live use.

### Step 11. Post-change monitoring

Monitor metrics, incidents, defects, exceptions, and user feedback post-deployment. Re-evaluate if outcomes diverge from assumptions, incidents arise, or further changes occur. Close the change request once deliverables and conditions are verified.

~~~mermaid
flowchart TD
    A[Proposed change] --> B[Compare with scope baseline]
    B --> C[Identify affected scope]
    C --> D[Classify severity level]
    D --> E[Multi-dimensional impact assessment]
    E --> F[Update risks, controls, and gaps]
    F --> G[Select option and conditions]
    G --> H[Assign owners and resources]
    H --> I[Approve]
    I --> J[Implement and test]
    J --> K[Update records and monitor]
    K --> L[Close or reopen request]
~~~

## 11. Evaluating options and change decisions

After assessing impact, approval or rejection is rarely the only binary choice. Options to compare include:

| Option | When appropriate | Conditions to consider |
|---|---|---|
| Approve | Impacts are understood, risks within thresholds, and resources ready | Scope, owners, criteria, and test schedules confirmed |
| Approve with conditions | Risks manageable via pre- or post-deployment conditions | Conditions must be measurable, owned, time-bound, and release-gated if unmet |
| Phase | Large scope or unready dependencies | Initial phase restricts features, data, and users; each phase holds an approval gate |
| Defer | Additional evidence, resources, or gap remediation required first | Interim management measures and review date established |
| Reduce scope | Part of the change is too risky or unfeasible | Define excluded items, goal impacts, and dependency handling |
| Reject | Unmanageable risks, obligation breaches, or lacking resources | Record rationale, communicate decision, and note alternatives |

Conditional approval must not become a bypass for security conditions. If conditions are mandatory before live service use, enforce explicit verification gates and verifiers. Never push a change to production first with plans to finish critical controls later without a valid emergency decision.

## 12. Integrating change assessment with risk governance

Scope changes must link directly to risk governance components:

- **Risk register:** create or update risk scenarios, owners, ratings, and review dates.
- **Control library:** identify new controls, affected controls, or controls needing redesign.
- **Risk-control mapping:** update links between risks and controls, coverage scope, and evidence.
- **Treatment plan:** create gap remediation actions, owners, deadlines, and completion criteria.
- **Risk exception:** log bounded deviations if permitted and properly authorized.
- **Vendor register:** update vendors, subprocessors, services, data, and criticality.
- **Regulatory mapping:** review new requirements and applicability.
- **Project/product records:** update baselines, backlogs, architecture, test plans, and release docs.

A single change can impact multiple risks. For instance, migrating to a new cloud platform can affect security, availability, key management, access control, suppliers, and recovery. Record cross-links so teams do not evaluate pieces in isolation without a holistic conclusion.

## 13. Practical example: expanding a customer service portal

### 13.1. Initial scope

A project builds an internal portal for customer service staff to look up records and update ticket statuses. Approved scope covers:

- Users are employees authenticated via internal identity systems.
- Displayed data includes customer name, ticket ID, and processing status.
- No bulk data download functionality.
- Portal accessible only via internal network.
- Access logs forwarded to the monitoring system.

### 13.2. Proposed change

The business unit proposes opening the portal to customers and partners, adding document upload/download, and allowing partners to update statuses via API. The goal is reducing handling times and enabling self-service.

This change impacts users, authentication, authorization, data, connectivity, testing, support, and contractual obligations. Assessors therefore classify the change as Major under internal criteria.

### 13.3. Scope comparison table

| Component | Baseline | New proposal | Impact |
|---|---|---|---|
| Users | Internal employees | Customers and partners | Requires external identity management, onboarding, and revocation |
| Access | Internal network | Internet | Expands attack surface and perimeter protection needs |
| Data | Status and ticket ID | Added file attachments | May introduce sensitive data and retention rules |
| Features | Internal lookup and update | File downloads, partner API updates | Requires data export controls, API auth, and rate limiting |
| Integrations | Internal identity system | Partner APIs | Creates machine-to-machine credentials and new dependencies |
| Monitoring | Employee logs | Customer, partner, and API logs | Requires expanding log sources and alert rules |
| Support | Internal business hours | Potential after-hours support | Alters on-call schedules, SLAs, and response |

### 13.4. Risk and control assessment

Risk scenarios to evaluate:

1. Customer account compromise leading to viewing or downloading others' records.
2. Partner API abuse or leaked integration credentials.
3. Attached files containing sensitive data shared with wrong recipients.
4. Internet-facing service attacked, disrupting the portal.
5. Logs failing to cover external activity, delaying detection.

Controls to consider include MFA or risk-appropriate authentication, identity verification, object- and record-level authorization, document access checks, API rate limiting, key management, WAF, monitoring, penetration testing, and response workflows.

The team must also determine legal and contractual requirements around customer data, retention periods, incident notification, and data processors. If a new vendor is needed for file storage, execute a supplier assessment prior to transferring data.

### 13.5. Decision and conditions

Suppose the team proposes phased approval:

- Phase 1 opens lookup only for verified customers, keeping file downloads disabled.
- MFA or enhanced authentication deploys per risk classification.
- Partner APIs activate only after passing authentication, authorization, and rate-limit tests.
- Customer, partner, and API activity logs must feed into the monitoring system.
- Security testing and access reviews must pass criteria before each expansion.
- The risk owner confirms residual risk and authorized leadership approves pre-release.

Decisions require dates, owners, release-blocking conditions, and acceptance evidence. If a critical condition fails, the corresponding phase must be deferred or narrowed.

## 14. Managing emergency changes

Emergency changes may be necessary when facing actively exploited vulnerabilities, incidents, data loss threats, or service restoration needs. Emergency workflows may abbreviate approval steps while preserving core principles:

- Modify only what is needed to resolve the situation.
- Identify personnel authorized for emergency approval.
- Log rationale, scope, duration, and temporarily accepted risks.
- Perform minimum verification commensurate with urgency.
- Retain deployment logs and evidence.
- Maintain rollback or isolation options if unintended impacts occur.
- Conduct post-implementation review, update docs, and re-assess risks within defined deadlines.

Never use the Emergency label to legitimize changes delayed by poor planning. Track and analyze emergency workflow usage trends to improve governance.

## 15. Managing rejected, deferred, or reduced-scope changes

Even when a change is rejected, the organization must preserve the decision and impact assessment:

- Clearly record what part of the change was rejected or deferred.
- State rationale such as risk exceeding appetite, unmet obligations, resource shortages, or unready dependencies.
- Assess impacts on business goals and current commitments.
- Record alternatives or conditions for reconsideration.
- Set a review deadline if the decision is temporary.
- Update baselines and notify relevant teams.

If reducing scope removes a vital feature or control, evaluate whether original goals remain achievable. Do not delete security requirements from the backlog merely because a change was rejected; retain the rationale and decision status.

## 16. Post-change acceptance criteria

Before closing a change request, verify that the change achieved its goals and control conditions. Criteria may include:

- New features meet approved requirements.
- Inventories of assets, data, users, and integrations are updated.
- Security designs and threat models are updated where needed.
- Controls are deployed across the proper scope.
- Functional, security, privacy, and operational tests pass.
- Critical findings are resolved or governed by authorized risk decisions.
- Logs, alerts, support, backups, and recovery are verified.
- Contracts, vendor evidence, and relevant obligations are updated.
- Runbooks, user docs, and training are ready.
- Risk owner confirms residual risk and review schedule.

Define criteria prior to implementation so changes are not marked complete simply because code shipped or UI elements appeared.

## 17. Post-deployment monitoring

A change may produce effects visible only under real users or live load. Post-deployment, monitor:

- Security errors, anomalous alerts, and incidents linked to new features.
- Rate of users or accounts outside controlled scope.
- Count and age of exception access rights.
- Load, errors, latency, and availability.
- Rate of logs successfully shipped and processed.
- Findings from vulnerability scans, tests, or configuration reviews.
- Events involving vendors and integrations.
- Complaints, support tickets, or process deviations.

Establish baselines and alert thresholds before scaling. If metrics breach thresholds or assessment assumptions fail, reopen the change evaluation or initiate a follow-up change request.

## 18. Roles and responsibilities

- **Change requester:** describe the change, rationale, benefits, scope, and desired timing.
- **Project manager:** coordinate assessments, schedule/resource/dependency impacts, and baselines.
- **Product owner:** confirm goals, features, users, priorities, and acceptance criteria.
- **Risk owner:** assess risks, decide treatments within authority, and track residual risk.
- **Control owner:** confirm affected controls, design, deployment, and evidence.
- **Security architect/information security team:** assess architecture, threats, controls, and security tests.
- **Data owner:** confirm classification, purposes, access scope, and data lifecycle.
- **Legal/Compliance:** review legal, contractual, and applicability obligations.
- **Vendor manager/procurement:** evaluate suppliers, contracts, subprocessors, and dependencies.
- **Operations owner:** confirm operational capacity, monitoring, support, backups, and recovery.
- **Change authority/steering committee:** decide on changes per authority and impact level.

In small projects, one person may wear multiple hats, but responsibilities and approval rights must be clearly documented. The requester should not self-approve high-risk changes when governance requires independent review.

## 19. Change request and impact assessment template

The following YAML example illustrates how to record a scope change. Data, IDs, and dates are educational examples and must be replaced with real information.

~~~yaml
change_id: CHG-PRODUCT-EXAMPLE-01
title: Expand customer service portal to partners
requester: Product Owner
project_id: PRJ-CUSTOMER-PORTAL-01
product: Customer Service Portal
request_date: 2026-12-03
change_type: Major

baseline:
  users:
    - Internal employees
  access: Internal network
  data:
    - Ticket ID
    - Processing status
  functions:
    - Record lookup
    - Internal status updates

proposed_change:
  additions:
    - Customer login from the Internet
    - Partner status updates via API
    - File attachment downloads
  removals: []
  modifications:
    - Expand authentication and authorization mechanisms
    - Expand logging and monitoring

business_rationale: Reduce handling time and enable self-service
affected_scope:
  users:
    - Customers
    - Partners
  data:
    - Customer records
    - File attachments
  systems:
    - Service portal
    - API gateway
    - Identity system
  vendors:
    - Document storage provider if selected

impact_assessment:
  security: Major
  privacy: Requires review
  compliance: Requires applicability review
  architecture: Major
  operations: Moderate
  schedule: Requires re-estimation
  budget: Requires approval
  testing: Expanded security and integration tests

risks:
  - risk_id: RSK-EXTERNAL-ACCESS-01
    scenario: Customer account compromise and unauthorized record access
    owner: Service Owner
    treatment_required: true
  - risk_id: RSK-PARTNER-API-01
    scenario: Partner API abuse or leaked integration credentials
    owner: Integration Owner
    treatment_required: true

controls_to_review:
  - MFA and identity verification
  - Authorization and object-level access checks
  - API authentication and rate limiting
  - Logging and alerting
  - Data retention and secure file handling
  - Incident response and recovery

conditions:
  - API and authorization tests meet criteria
  - External user logs sent to monitoring system
  - Vendor evidence evaluated before data transfer
  - Risk owner confirms residual risk

owners:
  requester: Product Owner
  project_manager: Project Manager
  risk_owner: Service Owner
  security_reviewer: Information Security Team
  data_owner: Customer Data Owner

decision:
  status: Pending
  approver: Change authority per delegation matrix
  date: null
  conditions: []

implementation:
  target_release: Pending approval
  acceptance_criteria:
    - Features meet approved requirements
    - Security controls verified
    - Evidence and operational docs updated
  rollback_plan: Must be defined prior to release

review_triggers:
  - Changes in data types or user groups
  - Adding vendors or APIs
  - Critical security findings
  - Unmet approval conditions
~~~

Real records must link to the risk register, controls, requirements, vendor assessments, and traceable evidence. Never treat Pending statuses or illustrative values as finalized approvals.

## 20. Common mistakes in scope change assessment

| Mistake | Consequence | Improvement |
|---|---|---|
| Assessing only cost and schedule | Misses security, data, and obligation impacts | Use multi-dimensional assessments with specialist owners |
| Not comparing against baseline | Fails to identify what actually changed | Explicitly list additions, removals, and modifications |
| Treating small functional changes as low risk | Can still expand data, users, or attack surface | Classify by impact, not merely work size |
| Assessing post-implementation | Hard to prevent risks and raises rework costs | Assess and approve before execution, barring emergencies |
| Overlooking vendors and integrations | Unclear trust boundaries and accountability | Update vendor assessments, architecture, and contracts |
| Failing to update the risk register | Risk records fail to reflect new scope | Create or update risk scenarios and owners |
| Treating conditional approval as ready to ship | Critical conditions may still be unmet | Enforce verification gates and verifiers pre-release |
| Skipping acceptance criteria checks | Features ship while controls fall short | Tie acceptance criteria to tests and evidence |
| Unmanaged emergency changes | Exceptions become routine bypass paths | Log rationale, approvals, post-reviews, and trends |
| Neglecting post-deployment monitoring | Misses impacts appearing only in live operations | Define KRIs, thresholds, and re-evaluation triggers |

## 21. Practical exercise

A project deploys an HR record management platform initially serving only internal HR staff. After completing most features, executive management proposes opening access to branch managers, integrating a payroll service provider, and allowing HR reports to be downloaded onto personal laptops.

Complete the following tasks:

1. Compare initial and proposed scope, listing additions, removals, and modifications.
2. Classify the change level and justify your reasoning.
3. Identify affected data, users, systems, and vendors.
4. Analyze impacts on authentication, authorization, data export, logging, and endpoint protection.
5. Identify obligations or clauses requiring legal/compliance verification.
6. Propose risk scenarios, control gaps, and interim measures.
7. Compare full approval, phased rollout, scope reduction, or deferral.
8. Establish approval conditions, owners, acceptance criteria, and evidence.
9. Propose post-deployment monitoring metrics and triggers to reopen assessment.

**Analysis hint:** Expanding to branch managers increases identities and access scope; integrating a payroll vendor creates new data flows and dependencies; downloading reports onto personal devices increases risks of device loss, copying, and uncontrolled storage. The change may be classified Major if sensitive data and a new vendor are in scope. Verify role-based access, MFA, device encryption, DLP or equivalent safeguards, download logging, data processing agreements, and access revocation. A phased approach could restrict manager access by branch, allow downloading only approved reports, and defer vendor integration until due diligence finishes. Release only when permission, logging, export, and vendor tests pass; the risk owner confirms residual risk under proper authority.

## 22. Pre-approval scope change checklist

- [ ] Change request has objective, rationale, and requester.
- [ ] Baseline is defined and additions/removals/modifications are clearly described.
- [ ] Both project scope and product scope are examined.
- [ ] Affected users, data, assets, systems, integrations, and vendors are listed.
- [ ] Change severity is justified and matches proper authority.
- [ ] Security, privacy, obligation, and operational impacts are evaluated.
- [ ] Risk scenarios, controls, and residual risks are updated.
- [ ] Control gaps have actions, owners, deadlines, and closure criteria.
- [ ] Resources, budget, schedule, and dependencies are confirmed.
- [ ] Alternatives, phasing, or scope reductions are evaluated.
- [ ] Approval conditions and pre-release gates are explicitly recorded.
- [ ] Testing, rollback, monitoring, and support plans are ready.
- [ ] Decision is approved and audit trail retained.
- [ ] Project, product, risk register, and control mapping records are updated.
- [ ] KRIs, review schedules, and post-deployment re-evaluation triggers exist.

## 23. Conclusion

Scope change assessment enables organizations to fully understand the impacts of adding, removing, or modifying project and product contents prior to deployment. The process must compare against baselines, map affected scope, classify severity, and evaluate security, data, obligations, suppliers, operations, resources, and testing. Results must link to the risk register, controls, treatment plans, and approval decisions. When acceptance criteria, owners, evidence, and monitoring activities are clearly defined, organizations can control changes while achieving project and product goals within accepted risk limits.
