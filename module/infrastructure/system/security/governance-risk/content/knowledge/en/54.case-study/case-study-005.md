# Risk for Legacy Systems

## 1. Case Study Objective

This case study analyzes how an organization identifies, assesses, and treats information security risks for a **legacy system** that still supports critical business operations. Legacy systems typically have long lifespans, architectures that are difficult to modify, incomplete documentation, dependencies on aging technologies or vendors, and may no longer receive security patches on a standard cycle.

An aging system is not automatically an insecure system. Risk depends on data, functionality, exposure, access privileges, dependencies, monitoring capability, recoverability, and how long the organization plans to keep using it. An unsupported system may still operate stably, yet the organization must clearly understand which controls are no longer effective, which risks exist, and which conditions must be met before continuing operations.

After studying this case study, learners will be able to:

- Describe the context and boundaries of a legacy system.
- Identify assets, data, owners, and dependencies.
- Construct risk scenarios from weaknesses and operational context.
- Assess likelihood, impact, and risk levels using a chosen methodology.
- Distinguish inherent risk, current controls, and residual risk.
- Compare options to retain, isolate, remediate, replace, or decommission the system.
- Build a treatment plan with owners, deadlines, evidence, and escalation conditions.
- Present governance decisions and tracking mechanisms to leadership.

The case study uses hypothetical data. Figures, ratings, and deadlines only illustrate the reasoning approach; real organizations must substitute approved data, risk appetite, obligations, and authorities.

## 2. Organizational and System Context

The hypothetical enterprise **An Phu Company** provides distribution and settlement services for an agent network. The **Legacy Settlement System (LSS)** was deployed years ago to ingest transactions, calculate settlement amounts, and generate payment files for partner banks.

LSS still supports end-of-day processes. If the system goes down, the business may be unable to confirm agent balances, experience payment delays, and fall back to manual processing. Several long-tenured business staff understand exception handling steps, though operational documentation is not fully updated.

Current state per hypothetical records:

- The application is a monolith running on servers in the company's data center.
- The operating system and several platform components have reached end of standard support.
- The database stores transaction details, agent codes, settlement data, and some identifying data.
- The application connects to the ERP system, internal identity service, file server, and partner banks.
- Several administrative operations rely on service accounts with broad privileges.
- Change deployment processes still depend on a maintenance vendor.
- Recovery testing has been performed, but does not sufficiently cover the full end-to-end process.
- A replacement project for LSS has been proposed, yet lacks a fully approved budget and transition plan.

The system remains operational and has no confirmed evidence of compromise. However, end-of-support status, legacy dependencies, and missing evidence for several controls create exposure that requires assessment.

## 3. Governance Problems to Solve

Executive management poses three questions:

1. Can LSS continue operating while awaiting replacement?
2. Which measures must be deployed immediately to reduce risk during the transition period?
3. What conditions, deadlines, and evidence are required for leadership to approve continued use?

The technology team proposes keeping the system because business workflows depend on LSS and replacement could take months. Information security notes the unsupported platform, broad service privileges, and incomplete monitoring. Business operations worry that rapid changes could distort settlement data or disrupt payment schedules.

This situation requires a risk- and evidence-based decision. One should neither assume the system must be shut down immediately nor permit it to run indefinitely. The organization must define interim measures, residual risk levels, transition deadlines, and the authorized acceptor.

## 4. Defining Boundaries and Intended Use

Before assessing, the team must clearly describe where the system sits in the business process.

**Purpose:** ingest validated transaction data, calculate settlement results, generate reports, and prepare payment data for the next approval step.

**In scope:**

- LSS application and directly supporting platform services.
- Transaction database and configuration data.
- User accounts, service accounts, and administrative privileges.
- Input/output files and data transmission channels.
- Servers, networking, storage, backups, and recovery environments.
- Integrations with ERP, internal identity, and partner banks.
- Operations, reconciliation, exception handling, and vendor support procedures.

**Out of direct scope:** agent point-of-sale systems and partner bank platforms. However, these components remain dependencies or external parties to document in the analysis.

These boundaries avoid assessing only servers while overlooking data flows, people, processes, and partners. They also clarify exactly which parts the enterprise can configure versus which depend on the vendor.

## 5. Assets, Data, and Owners

The assessment team compiles an initial asset inventory:

| Asset | Function | Hypothetical Classification / Criticality | Owner |
|---|---|---|---|
| LSS application | Calculates and generates settlement results | Critical business system | Payment business owner |
| LSS database | Stores transactions and settlement results | Confidential, high integrity | Business data owner |
| Application server | Runs LSS components | Production critical | IT infrastructure owner |
| Database server | Stores and processes transaction data | Production critical | Database/platform owner |
| Service accounts | Enable application and batch data exchange | Privileged/service identity | IAM owner and application owner |
| Input/output files | Data exchange with ERP and partners | Confidential | Payment operations |
| Backups and copies | Support recovery | Confidential, integrity critical | Backup owner |
| Operational docs | Handling and recovery instructions | Internal | Service owner |
| Support contract | Defines vendor support scope | Contractual record | Vendor manager |

The inventory must be verified against CMDB, cloud/on-prem inventories, database owners, contracts, and active operators. Where an owner is unclear, record the status as unassigned and task someone to clarify; do not arbitrarily assign a random team as owner.

## 6. Data Flow and Dependency Analysis

Hypothetical processing flow:

1. Source systems transfer transaction data to a staging zone.
2. LSS validates data format and integrity.
3. LSS calculates settlement amounts per business rules.
4. Results are stored in the database.
5. Business staff review exception cases.
6. LSS generates output files for the subsequent payment approval step.
7. Reports and logs are retained for reconciliation, investigation, and audit.

Key dependencies:

| Dependency | Impact if Unavailable | Verification Method |
|---|---|---|
| ERP and transaction sources | Input data missing or delayed | Check transfer schedules, reconcile record counts |
| Identity provider | Valid users cannot log in or permissions go unverified | Check authentication, groups, and fallback accounts |
| Network/file transfer | Input/output files cannot be transmitted | Check connection flows and transfer logs |
| Database | Cannot calculate or record results | Check backups, replication, and recoverability |
| Support vendor | Lack expertise to fix platform faults | Check contracts, SLAs, and support contacts |
| Partner banks | Cannot complete payment step | Confirm backup channels and exception procedures |
| Key business personnel | Cannot handle exception cases | Identify backups and document procedures |

The team must also check common dependencies. If ERP, identity, and LSS share the same network infrastructure or power source, a failure at that common point can affect multiple components simultaneously.

## 7. Current Control State Assessment

The team reviews existing controls via configurations, logs, change records, and owner interviews. Hypothetical preliminary results:

| Control Domain | Current State | Gaps to Verify |
|---|---|---|
| Account management | Individual and service accounts exist | Some service accounts have broad privileges; owners unclear |
| Authentication | Internal identity exists | Lack MFA evidence for all administrative access paths |
| Authorization | Application roles exist | Some legacy permissions not reviewed against current roles |
| Hardening and patching | Baseline platform configuration exists | Unsupported OS/components no longer receive standard patches |
| Network segmentation | Network zones exist | Legacy rules and admin flows need re-review |
| Logging | Application and OS logs exist | Missing certain admin events and centralized alerting |
| Backup | Periodic backups exist | End-to-end restore test evidence missing |
| Change management | Change request process exists | Historical change documentation inconsistent |
| Vendor management | Support contract exists | Response times and severe-incident support not fully verified |
| BCP/DR | Recovery documentation exists | Full settlement chain and backlog handling not yet tested |

Do not mark "control does not exist" simply because evidence was not found during a single review. Distinguish between controls not designed, not implemented, not operating, lacking evidence, or not yet tested.

## 8. Identifying Risk Scenarios

The team uses the structure: **cause/condition → risk event → consequence**. This phrasing links weaknesses to affected objectives.

Key scenarios:

| ID | Risk Scenario | Affected Assets/Objectives |
|---|---|---|
| R-01 | Due to an unsupported platform lacking standard patches, unaddressed weaknesses could be exploited, leading to unauthorized access or LSS outage | Confidentiality, integrity, and availability |
| R-02 | Due to service accounts holding broad privileges and unclear owners, leaked or abused credentials could allow actions beyond business need | Transaction data and connected systems |
| R-03 | Due to incomplete logging, unauthorized activity or configuration changes may not be detected promptly | Detection and investigation capability |
| R-04 | Due to vendor dependency and outdated docs, severe faults could prolong when expertise or support is unavailable | Availability and recovery time |
| R-05 | Due to backup/restore lacking end-to-end testing, data or services may fail to recover within required targets | Integrity and business continuity |
| R-06 | Due to legacy file flows and settlement rules being hard to control, data could become corrupted or double-processed upon error/recovery | Integrity and payment accuracy |
| R-07 | Due to emergency or manual changes lacking audit trails, production configuration could drift and cause outages | Stability and traceability |
| R-08 | Due to replacement plans lacking full approval, the system may persist beyond its planned control window | Cumulative risk and long-term dependency |

Do not describe risk merely with labels like "old system" or "insecure." Risk scenarios must show what event can occur, what conditions increase likelihood, and concrete consequences to the service.

## 9. Risk Assessment Methodology

This case study uses an illustrative 5-level qualitative scale:

**Likelihood:**

| Level | Description |
|---|---|
| 1 – Rare | Rare, requires multiple simultaneous conditions and strong controls exist |
| 2 – Unlikely | Low probability in current context |
| 3 – Possible | Plausible, suitable conditions or precedent exist |
| 4 – Likely | High probability during the assessment period |
| 5 – Almost certain | Nearly certain or indicators recur frequently |

**Impact:**

| Level | Description |
|---|---|
| 1 – Insignificant | Very minor effect, handled within daily operations |
| 2 – Minor | Limited effect, minimal impact on customers or obligations |
| 3 – Moderate | Significant disruption or variance, though recoverable within normal capacity |
| 4 – Major | Major impact on services, data, customers, or obligations |
| 5 – Severe | Very severe impact, exceeds tolerance or affects critical objectives |

Reference scores may be computed as \(L \times I\), though this is an ordinal scale rather than exact probability or financial loss. Organizations must use approved matrices and thresholds; do not interpret a score of 20 as twice the risk of 10.

## 10. Inherent Risk Assessment

Before factoring in controls, the team estimates inherent risk based on context and scenarios:

| Risk ID | Likelihood | Impact | Reference Score | Assessment |
|---|---:|---:|---:|---|
| R-01 | 4 | 5 | 20 | Unsupported platform, critical asset, and sensitive data |
| R-02 | 3 | 5 | 15 | Broad privileges magnify impact if credentials are abused |
| R-03 | 4 | 4 | 16 | Logging gaps reduce detection and investigation capability |
| R-04 | 3 | 4 | 12 | Vendor dependency and legacy knowledge could prolong recovery |
| R-05 | 3 | 5 | 15 | Insufficient evidence of full-service restore capability |
| R-06 | 3 | 5 | 15 | Transaction discrepancies could cause financial and reconciliation consequences |
| R-07 | 3 | 4 | 12 | Manual changes could introduce untraceable drift |
| R-08 | 4 | 4 | 16 | Delayed replacement could extend exposure beyond plan |

These scores are hypothetical assessments for discussion. In practice, incident data, relevant threat intelligence, exposure, data types, existing controls, and system lifespan are needed.

## 11. Assessing Current Controls and Residual Risk

The team does not automatically deduct points simply because a control appears in policy. Controls must be assessed on whether design, implementation, and operation have evidence.

Example for R-02:

- **Inherent risk:** service accounts with broad privileges could be abused to access or alter data.
- **Current controls:** credentials stored in internal vault; privileges partially restricted; application logging exists.
- **Gaps:** owners undefined for all accounts, legacy permissions unreviewed, privileged activity logging incomplete.
- **Residual risk:** remains high until owners are confirmed, privileges narrowed, and logs verified.

Preliminary assessment after reviewing controls:

| Risk ID | Inherent Risk | Current Controls | Hypothetical Residual Risk | Rationale |
|---|---|---|---|---|
| R-01 | Critical | Partial network segmentation, restricted remote access | High | End-of-support remains; compensating controls cannot replace patches |
| R-02 | High | Vault and incomplete provisioning process | High | Broad privileges and unclear owners |
| R-03 | Critical | Basic logs and partial monitoring | High | Missing critical log sources and alerts |
| R-04 | High | Support contract and internal ops team | Medium-High | Vendor knowledge dependency and insufficient docs |
| R-05 | High | Periodic backups | High | End-to-end restore capability unproven |
| R-06 | High | Manual reconciliation and business checks | Medium-High | Need to verify integrity, deduplication, and traceability |
| R-07 | High | Change requests and partial approvals | Medium-High | Historical records and configurations out of sync |
| R-08 | High | Replacement proposal exists | High | Approved budget, owner, and transition milestones missing |

Residual risk must be evaluated against appetite and authority. For critical systems, aggregate scores alone cannot decide if a scenario could severely harm customers or obligations.

## 12. Identifying Gaps Against Risk Appetite

Assume the approved risk appetite states:

- Zero tolerance for confirmed unauthorized access to transaction data.
- Zero tolerance for critical systems operating without defined minimum detection and investigation capability for privileged changes.
- Every critical service must have recovery plans tested within approved limits.
- Continued use of unsupported technology requires risk assessment, compensating controls, an owner, expiration date, and proper approval.

Preliminary comparison:

| Appetite Condition | LSS Current State | Gap |
|---|---|---|
| Data access must be controlled | Role permissions exist, but legacy rights not fully reviewed | Insufficient evidence of least privilege |
| Privileged activity must be traceable | Logs do not cover several admin activities | Fails full monitoring objective |
| Recovery capability must exist | Backups exist, but full-service restore untested | Unproven to meet targets |
| Unsupported tech must be exception-managed | Identified, yet transition dossier incomplete | Missing expiration, conditions, and formal approval |

Conclusion: LSS has residual risks exceeding or unproven against appetite. The organization must open actions and escalate decisions. Absence of confirmed incidents does not remove the need to fix control gaps.

## 13. Root Cause Analysis

The team analyzes causes across three layers:

**Technical Causes**

- Monolithic architecture difficult to update component by component.
- Underlying platform technologies unsupported with no compatible upgrade path.
- Logging and monitoring designed around older requirements.
- Service accounts accumulated privileges across multiple changes.

**Process Causes**

- No clear end-of-life lifecycle for applications and platforms.
- Configuration, data flow, and operational docs not kept current.
- Restore testing focused on backup job success rather than verifying end-to-end business workflows.
- Incomplete historical change records hinder tracing certain configurations.

**Governance Causes**

- No single end-to-end owner accountable for the replacement plan.
- Budget and transition milestones remain undecided.
- No thresholds for tracking legacy risk or periodic reporting mechanisms.
- Knowledge concentrated in a few individuals and a vendor.

Root causes must be verified via interviews, records, logs, and prior decisions. Do not blame individuals simply because a system aged; determine why technology lifecycle and controls were not updated.

## 14. Comparing Treatment Options

The organization evaluates five options:

| Option | Description | Benefits | Risks/Costs |
|---|---|---|---|
| A. Retain as-is | Continue operating as currently configured | Low short-term cost and change | High residual risk, hard to prove controls |
| B. Retain with compensating controls | Isolate, narrow privileges, boost monitoring, test restores, and time-bound use | Reduces exposure while sustaining business | Does not remove end-of-support risk; requires disciplined operations |
| C. In-place upgrade | Upgrade platform and app components within current architecture | Can extend lifecycle and reduce some risks | Compatibility risks, testing time, and vendor dependency |
| D. Phased replacement | Build new platform, migrate functions/data incrementally, run parallel reconciliation | Reduces legacy dependency and can improve long-term controls | Cost, migration complexity, and data discrepancy risk |
| E. Decommission | Shut down LSS and shift business to alternatives | Eliminates legacy system dependency | Feasible only if alternative workflows are ready; could disrupt operations |

### 14.1. Why Not Retain As-Is?

Retaining as-is fails to resolve identified gaps. Continuing to run does not prove resilience or forensic capability during an incident. This option may only be considered briefly under extraordinary justification, immediate safeguards, and proper approval.

### 14.2. Why Not Shut Down Immediately?

Turning off LSS without a ready replacement could halt reconciliation and payments, creating greater business harm. Shutdown decisions must rely on impact assessments, transition feasibility, and recovery plans. If an active severe threat emerges, the organization may still need to isolate or partially halt operations per incident response and authority.

### 14.3. Recommended Option

The case study selects **Option B combined with D**:

- Deploy compensating controls immediately to lower risk during transition.
- Approve a phased replacement program with an owner, budget, milestones, and acceptance criteria.
- Set a clear legacy end-of-life date and strict renewal conditions.
- Prohibit scope expansion or new features on LSS without assessment and approval.

This is a hypothetical illustrative decision. Real organizations must compare costs, impacts, obligations, and capabilities before choosing an option.

## 15. Designing Compensating Controls

While awaiting replacement, the team proposes the following measures:

| Domain | Compensating Measure | Required Evidence | Owner |
|---|---|---|---|
| Network | Isolate LSS zone, permitting only necessary flows from defined sources | Network rule review, flow logs | Network owner |
| Remote access | Restrict admin access through a controlled bastion/intermediary | Access configuration, session logs | Infrastructure owner |
| IAM | Review accounts, narrow service privileges, assign owners, apply stronger auth where feasible | Access review, service account inventory | IAM owner |
| Logging | Collect OS, app, database, and privileged activity logs centrally | Log source coverage, alert test | SOC/logging owner |
| Endpoint/server | Increase monitoring, software control, and server change control | Monitoring reports, change records | Server owner |
| Vulnerability | Assess weaknesses, apply feasible mitigations, and track exceptions | Assessment, remediation/exception records | Security owner |
| Data protection | Restrict data exports, protect exchange files, and verify access rights | Data flow review, access logs | Data owner |
| Backup/restore | Protect copies and test restoration of the complete business workflow | Restore test, reconciliation evidence | Backup and business owner |
| Change governance | Tightly control changes, testing, and rollback | Approved changes, test results | Change manager |
| Vendor | Verify contacts, response times, support access, and knowledge transfer plan | Contract/SLA review, support test | Vendor manager |

Compensating controls require effectiveness criteria and verification schedules. Writing "monitoring increased" is insufficient; specify log sources, coverage, alert handlers, and test evidence.

## 16. Phased Replacement Plan

The replacement plan is divided into gated phases:

### Phase 0 – Stabilize and Control Transitional Risk

- Confirm inventories, owners, data flows, and permissions.
- Complete high-priority compensating measures.
- Test restore and reconciliation procedures.
- Establish KRIs, exceptions, and periodic reporting.
- Approve charter, budget, and owner for the replacement program.

**Exit gate:** residual risk assessed, urgent measures evidenced, and replacement plan approved.

### Phase 1 – Design the New Platform

- Define business, data, security, and operational requirements.
- Design architecture, IAM, logging, backups, resilience, and integrations.
- Assess vendors and shared responsibility if using external services.
- Build data migration and reconciliation testing plans.

**Exit gate:** design reviewed, risk assessment completed, and critical controls assigned owners.

### Phase 2 – Build and Test

- Build functionality by scope increments.
- Test functionality, security, performance, integration, and recovery.
- Reconcile calculation outputs between LSS and the new platform.
- Verify traceability and exception handling.

**Exit gate:** acceptance criteria met; critical findings resolved or decided under proper authority.

### Phase 3 – Controlled Cutover

- Migrate data per approved plan.
- Run in parallel for a defined period if appropriate.
- Reconcile record counts, total amounts, and transaction statuses.
- Maintain rollback or cutover-halt plans.
- Monitor closely post-cutover.

**Exit gate:** business owner confirms results and data, risk owner confirms residual risk, change authority approves transition.

### Phase 4 – Decommission Legacy

- Confirm no workflows or integrations still depend on LSS.
- Revoke accounts, keys, and connections.
- Archive or destroy data per policy and obligations.
- Deprovision resources per approved procedures.
- Terminate or amend support contracts.
- Update inventories, CMDB, risk register, and operational docs.

**Exit gate:** decommission evidence exists, no active dependencies remain, and records are updated.

## 17. Action Plan and Prioritization

Actions must be ordered by risk severity, mitigation capability, and dependencies:

| ID | Action | Priority | Owner | Hypothetical Deadline | Completion Criteria |
|---|---|---|---|---|---|
| A-01 | Verify and narrow service account privileges | Critical | IAM/Application owner | 10 days | Accounts have verified owners, purposes, and least privilege |
| A-02 | Complete network segmentation and allowed flows | High | Network owner | 20 days | Out-of-scope flows blocked with verification logs |
| A-03 | Add admin logging and test alerts | Critical | SOC/Logging owner | 10 days | Critical log sources covered and alerts tested |
| A-04 | Test end-to-end restore and reconciliation | Critical | Backup/Business owner | 30 days | Restore results and data confirmed by business owner |
| A-05 | Review data, file flows, and export rights | High | Data owner | 20 days | Data flows and access review approved |
| A-06 | Assess vendor support and knowledge transfer | High | Vendor manager | 30 days | Contacts, SLAs, and support docs confirmed |
| A-07 | Approve LSS replacement program | Critical | Executive sponsor | 45 days | Charter, budget, owner, and milestones approved |
| A-08 | Establish KRIs and legacy risk reporting | Medium | Risk function | 15 days | Dashboard and escalation triggers approved |

Deadlines in the table are hypothetical illustrations. Organizations must set deadlines based on exposure, resources, and implementation capacity. If unable to finish on time, owners must report root causes, interim risks, and temporary safeguards.

## 18. KRIs and Tracking Mechanisms

To prevent transitional controls from becoming a one-off task, the organization establishes tracking metrics:

| KRI | Measurement | Illustrative Threshold/Alert | Action |
|---|---|---|---|
| Ownerless service accounts | Count of inventory accounts lacking owners | Target zero for accounts with production access | Escalate to IAM and service owner |
| Critical log sources silent | Count of disconnected sources and outage duration | Any critical source missing logs past approved window | SOC verifies and restores |
| Overdue Critical/High findings | Findings lacking verified remediation | Per approved appetite threshold | Escalate to risk owner |
| Restore test pass rate | Percentage of tests meeting criteria | Failure on any critical criterion | Open remediation and retest |
| Unplanned vendor dependencies | Critical dependencies lacking owner/contingency | Zero tolerance for unassessed critical dependencies | Vendor manager and business owner act |
| Replacement progress | Delayed milestones and extended legacy runtime | Delay past approved decision gate | Executive sponsor reviews resources and breaches |

Formal thresholds must tie to the risk appetite statement. Reports must distinguish missing data, erroneous data, and passing results; do not treat missing metrics as zero risk.

## 19. Hypothetical Governance Decision

After reviewing the analysis, hypothetical executive management decides:

1. Permit LSS to operate conditionally during the transition period.
2. Approve high-priority compensating controls and require verification via evidence.
3. Prohibit functional expansion or new data flows without change assessment.
4. Assign an executive sponsor and a service owner accountable end-to-end for the replacement program.
5. Require charter, budget, and milestone submission within the set deadline.
6. Log residual risks in the risk register and report periodically to authorized leadership.
7. All exceptions must have scope, owner, compensating controls, expiration date, and approver.
8. If critical controls fail, compromise indicators appear, or impact tolerance is threatened, trigger escalation/incident processes and evaluate service restriction or suspension.

This decision is neither a declaration that the system is secure nor blanket risk acceptance. It is a conditional continuation within controlled scope and timeframe, carrying reporting accountability and review conditions.

## 20. Risk Acceptance Conditions and Stop Criteria

If the organization accepts residual risk during transition, records must state:

- Risk scenario and affected assets.
- Inherent risk and residual risk levels.
- Gap against risk appetite.
- Why risk cannot be eliminated immediately.
- Compensating controls and effectiveness evidence.
- Accountable person and approval level.
- Acceptance duration and review date.
- Mitigation/transition plan.
- Conditions for revoking the decision.

Immediate stop or escalation conditions may include:

- Credible evidence of unauthorized access or data alteration.
- Inability to monitor critical privileged activities beyond threshold duration.
- Failed recovery tests with no viable workaround.
- Discovery of a severe-impact weakness lacking effective compensating measures.
- Vendor unable to provide timely support with no substitute capability.
- Service breaching impact tolerance or threatening obligation violations.

When a stop condition occurs, the incident commander, service owner, and authorized leadership must apply appropriate playbooks. Do not wait for the next reporting cycle.

## 21. Evidence to Retain

Assessment and decision records should include:

- Service description, boundaries, and architecture diagrams.
- Inventories of assets, data, accounts, and dependencies.
- Data flows and classification.
- Risk assessment results, assumptions, and methodology.
- Current control evidence and control gaps.
- Vulnerability/end-of-life records and vendor assessments.
- Access, log, network, and backup check results.
- BIA minutes, restore tests, and business reconciliations.
- Risk treatment plan and KRIs.
- Approval decisions, exceptions, and conditions.
- Remediation and retest evidence.
- Replacement, cutover, and decommission progress.

Every piece of evidence needs a source, timestamp, scope, version, and verifier. Records containing transaction data or personal information must be classified, access-restricted, and retained per policy.

## 22. Legacy Risk Assessment Record Template

The YAML below illustrates governance structure. All IDs, ratings, dates, and values are hypothetical.

~~~yaml
assessment:
  assessment_id: LSS-RISK-2026-01
  title: Legacy Settlement System Risk Assessment
  service: SECURITY_GOVERNANCE_RISK
  assessment_date: 2026-12-03
  assessor: Security and enterprise risk team
  status: Draft for governance review

system:
  system_id: LSS-001
  name: Legacy Settlement System
  business_purpose: Transaction calculation and settlement support
  business_owner: Payment business owner
  technical_owner: IT infrastructure owner
  lifecycle_status: End-of-support components
  environment: Production
  data_classification:
    - Confidential
  criticality: High

dependencies:
  - ERP
  - Internal identity provider
  - File transfer service
  - Banking partner
  - Legacy support vendor

risks:
  - risk_id: R-01
    scenario: Unsupported platform exploited leading to unauthorized access or outage
    inherent_likelihood: 4
    inherent_impact: 5
    inherent_score: 20
    current_controls:
      - Partial network segmentation
      - Restricted remote access
    gaps:
      - No routine vendor security patch for unsupported components
      - Compensating controls need validation
    residual_rating: High
    owner: Infrastructure owner
    treatment: Mitigate and replace

  - risk_id: R-02
    scenario: Over-privileged service accounts abused
    inherent_likelihood: 3
    inherent_impact: 5
    inherent_score: 15
    current_controls:
      - Internal credential store
    gaps:
      - Owner inventory incomplete
      - Privileges not fully reviewed
    residual_rating: High
    owner: IAM owner
    treatment: Reduce

  - risk_id: R-05
    scenario: Backups fail to restore service and data within target
    inherent_likelihood: 3
    inherent_impact: 5
    inherent_score: 15
    current_controls:
      - Scheduled backup
    gaps:
      - End-to-end restore test incomplete
    residual_rating: High
    owner: Backup and business owner
    treatment: Test and improve

transitional_controls:
  - control_id: TC-01
    description: Narrow allowed network flows
    owner: Network owner
    evidence_required: Approved rule review and flow logs
  - control_id: TC-02
    description: Review service accounts
    owner: IAM owner
    evidence_required: Inventory, owner and access review
  - control_id: TC-03
    description: Restore centralized admin logging
    owner: SOC/logging owner
    evidence_required: Coverage report and alert test
  - control_id: TC-04
    description: Test restore and reconciliation
    owner: Backup and business owner
    evidence_required: Restore report and reconciliation sign-off

decision:
  proposed_option: Controlled operation with compensating controls and phased replacement
  approver: Authorized executive risk authority
  approval_status: Pending
  conditions:
    - High-priority controls verified
    - Residual risk formally reviewed
    - Replacement charter and funding approved
    - No scope expansion without change approval

review:
  next_review_date: 2027-01-15
  triggers:
    - Security incident
    - Critical control failure
    - Restore test failure
    - Replacement milestone delay
    - New legal or contractual requirement
~~~

This template does not replace the official risk register. Actual records must link to asset, control, evidence, action, and decision IDs stored in the organization's governance system.

## 23. Lessons Learned

The case study yields key lessons:

1. System age is a signal to evaluate, not a risk conclusion.
2. Assess the business service and outcomes, not merely servers or applications.
3. End-of-support alters vulnerability handling; compensating controls require evidence.
4. Service privileges, logging, and recoverability are typically early verification priorities.
5. Successful backups do not mean successful service recovery.
6. Vendor and single-person dependencies can create business continuity risks.
7. Decisions to continue operating require conditions, deadlines, and approval authority.
8. Replacement plans must be governed as programs with owners, budgets, and decision gates.
9. Residual risk must be reassessed when controls change or new evidence emerges.
10. Decommissioning also requires governance: revoking access, data, connections, and contracts.

## 24. Discussion Questions

1. Why can a legacy system not be concluded high risk based solely on age?
2. If a system cannot be patched, which compensating controls can reduce exposure and limit impact?
3. What evidence is needed to conclude network segmentation and monitoring are truly effective?
4. When should an organization upgrade in place, replace in phases, or shut down a system?
5. Who holds authority to accept residual risk, and which conditions cannot be waived?
6. If restore testing fails while the system remains live, how must the organization escalate?
7. How can single-person or single-vendor dependencies be detected?
8. When migrating data to a new platform, how must integrity and reconciliation be controlled?
9. Which metrics help leadership recognize rising legacy risk?
10. When must a decision to continue operating be immediately re-evaluated?

## 25. Legacy System Assessment Checklist

- [ ] Purpose, boundaries, and business services clearly described.
- [ ] Business owner, technical owner, data owner, and risk owner assigned.
- [ ] Inventories of assets, data, accounts, and dependencies verified.
- [ ] Support lifecycles of OS, applications, and components identified.
- [ ] Data flows and connections mapped.
- [ ] User rights, service accounts, and privileged access reviewed.
- [ ] Network segmentation and remote access verified.
- [ ] Logging, alerting, and investigation capability checked.
- [ ] End-to-end backup, restore, and reconciliation tested.
- [ ] Vendor support, contracts, and knowledge transfer evaluated.
- [ ] Risk scenarios, likelihood, impact, and residual risk recorded.
- [ ] Gaps against risk appetite identified.
- [ ] Treatment options and compensating controls defined for transition.
- [ ] Exceptions have owners, conditions, expiration dates, and approvals.
- [ ] Replacement/decommission plan has budget, milestones, and decision gates.
- [ ] KRIs, escalation triggers, and review schedules established.
- [ ] Evidence and decisions retained traceably.
- [ ] Stop or re-evaluation conditions defined when risk rises.

## 26. Conclusion

Legacy system risk governance requires organizations to clearly understand business services, assets, data, dependencies, and controls that actually operate. The case study shows that unsupported platforms, broad service privileges, monitoring gaps, and incomplete recovery testing can produce residual risks exceeding appetite even when no incident has been recorded. Organizations must verify evidence, deploy time-bound compensating controls, assign owners, establish KRIs, and approve replacement plans with clear decision gates. A decision to continue operating is justified only when scope, conditions, accountability, and escalation paths are defined—alongside a concrete plan to end legacy dependency and verify complete decommissioning.
