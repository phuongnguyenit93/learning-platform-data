# First line in operations

## Introduction: risk is managed where work happens

An e-commerce company operates ordering, payment, and delivery systems. The product team decides on new features; the development team modifies source code; the operations team deploys releases; customer support accesses order information; the business team works with shipping partners. Every activity can introduce information security risks: overly broad access rights, data sent to the wrong party, misconfigurations, disruptive changes, or vendors processing data outside agreed terms.

If everyone assumes the information security department will handle all risks, many issues may go unidentified or unaddressed in time. The people who understand the work and have the ability to change processes, systems, or how data is used are the ones involved in managing risk in day-to-day operations. That is the core focus of the **first line** in the Three Lines Model.

The first line comprises management roles and personnel directly delivering products and services, executing processes, and running operations. They are accountable for identifying, assessing, and managing risks arising within their scope of work; designing and executing controls; monitoring outcomes; and reporting issues according to authority.

In the **SECURITY_GOVERNANCE_RISK** module, the first line plays an essential role because information security risks are tied to assets, processes, and operational decisions. Asset owners, risk owners, service managers, and engineering teams must collaborate to determine applicable risk appetite, assess impact, select treatment measures, and monitor residual risk. These activities require clear policies, accountability, and evidence to support both management and audit.

## 1. What is the first line in the Three Lines Model?

The Three Lines Model describes how roles within an organization coordinate to govern and manage risk. The model emphasizes the accountability of the governing body, direct management roles, risk support and oversight functions, and an independent internal audit function.

In this model, the **first line** consists of roles tied to delivering products and services and managing operations. They own and manage risks within their assigned scope of responsibility. The first line translates policies and principles into concrete actions across daily processes, systems, and decisions.

Examples of roles that may belong to the first line:

- Business unit managers, product owners, and service owners.
- Process owners and owners of systems, applications, infrastructure, or data.
- Software development, database administration, network, and infrastructure operations teams.
- Customer support, HR, finance, procurement, and other information-processing units.
- Employees and contractors performing work within assigned processes.

An organization does not need to name a department "First Line" or create a new unit to establish the first line. The line is defined by the nature of the role and responsibility. A single manager may be accountable for both business outcomes and operational risk management within their unit.

### The first line is not just frontline operators

The first line also includes management levels with authority to organize work and make decisions within the operational scope. Staff execute controls per process; unit managers ensure controls are designed, resourced, executed, and effective; risk owners are accountable for tracking risk scenarios and treatment plans.

For example, customer support agents must verify identity before providing order details. Team leads ensure the verification procedure is communicated, staff are trained, and exceptions are handled under proper authority. Service owners monitor the risk of unauthorized disclosure and require improvements if controls are ineffective.

## 2. Core responsibilities of the first line

### 2.1. Understand operational objectives and scope

An operating unit must understand what objectives its product, service, or process serves, which assets it depends on, and which stakeholders may be affected. Risk cannot be managed well without knowing what data is being processed, which systems support the service, or which activities depend on vendors.

The first line must maintain foundational information:

- Assets, data, systems, and processes within the unit's scope.
- Owners and individuals accountable for operations.
- Intended use, criticality, and data classification.
- Internal and third-party connections and dependencies.
- Requirements for confidentiality, integrity, availability, and resilience.
- Applicable legal, contractual, and policy obligations that have been communicated.

Asset inventories and dependency information must be updated when new systems are introduced, processes change, partners are integrated, or services are decommissioned. If a new application is put into operation without an assigned owner, responsibility for approving access and tracking vulnerabilities may be left vacant.

### 2.2. Identify and assess risks where they arise

The first line is usually where changes and issues are spotted earliest because they execute the work directly. They must identify situations that could affect objectives, such as:

- Employees holding data access beyond their job duties.
- A shared service account or one lacking an assigned owner.
- Delayed patching on a critical system.
- Configuration changes exposing an administrative interface to the Internet.
- Customer data exported to unprotected files or test environments.
- A vendor failing to meet incident notification timelines.
- Backups failing to restore or missing a dependent component.

When assessing risk, the first line must describe the risk scenario, affected assets and objectives, root causes, likelihood, impact, existing controls, and residual risk level. Methodologies and rating scales must follow organizationally approved criteria. Operating units may supply data and propose ratings; cases exceeding authority or carrying major impact must be escalated to the appropriate decision-making level.

### 2.3. Design and execute controls

The first line translates policies into controls within processes and systems. Controls may be preventive, detective, or corrective:

| Control type | Purpose | Examples in the first line |
| --- | --- | --- |
| Preventive | Reduce the likelihood of an unwanted event | Pre-grant access approval; environment segregation; code review before deployment. |
| Detective | Identify events or deviations in a timely manner | Log reviews; anomalous access alerts; account list reconciliations. |
| Corrective | Reduce impact and return operations to an appropriate state | Access revocation; patching; data restoration; root-cause remediation and process updates. |

Controls must have an objective, owner, frequency, scope, pass criteria, exception handling, and evidence. Simply marking a task as complete is not enough to prove a control is effective; outcomes must be verified against defined criteria.

### 2.4. Monitor risks and control outcomes

After a control is deployed, the first line monitors whether it operates properly and reduces risk as expected. For example, an access management team must not only provision access upon request, but also periodically review access, identify accounts no longer needed, and revoke them on time.

Monitoring may use:

- Key Performance Indicators (KPIs) for execution progress and quality.
- Key Risk Indicators (KRIs) for exposure levels or risk trends.
- Key Control Indicators (KCIs) for control status and effectiveness.
- Results from sample testing, exercises, reviews, and reconciliations.
- Incidents, findings, user feedback, and corrective actions.

When an indicator breaches a threshold, the first line must analyze root causes, establish action plans, assign owners, and report through agreed mechanisms. Severe issues or breaches of risk appetite must be escalated promptly.

### 2.5. Report and maintain accountability

The first line must provide truthful, complete, and timely information regarding risks, controls, incidents, exceptions, and corrective actions. Reports should state:

- The issue and affected scope.
- Degree of impact on services, data, and objectives.
- Existing controls and verification results.
- Residual risk and how it compares to risk appetite.
- Implemented or proposed treatment options.
- Assigned owner, deadline, and decisions requiring higher-level support.

Accountability means the assigned person can explain the status, rationale, and results within their scope of authority. If sufficient data is lacking, what is unknown and the plan to verify must be stated clearly rather than reporting a passing status without basis.

## 3. Risk, asset, and control owners

"Owner" concepts frequently appear together but are not synonymous:

| Role | Primary responsibility | Example |
| --- | --- | --- |
| Asset owner | Determines asset value, classification, purpose, and protection requirements | Customer data owner approves intended use and authorized access groups. |
| Risk owner | Accountable for tracking the risk scenario, treatment plan, and residual risk | Service manager is accountable for the risk of system disruption. |
| Control owner | Ensures the control is designed, operated, monitored, and supported by evidence | IAM manager is accountable for the access review process. |
| Control operator | Executes control steps per procedure and records results | Administrator runs access reports and sends them to owners for confirmation. |

One person may hold multiple roles if appropriate for organization size and delegation of authority, but clear accountability must be assigned for each risk and control. For sensitive decisions, separating the proposer, approver, and verifier should be considered to reduce conflicts of interest.

The risk owner does not necessarily execute every technical measure personally. They are accountable for ensuring treatment options are decided, assigned to the right people, tracked for progress, and escalated to the proper authority when risk exceeds limits.

## 4. The first line in the risk management lifecycle

A practical risk management workflow can be organized as follows:

1. **Identify assets and activities:** the unit defines systems, data, processes, and objectives in scope.
2. **Identify risk scenarios:** describe threats, vulnerabilities, causes, and potential consequences.
3. **Assess:** use approved criteria to evaluate likelihood, impact, and risk level.
4. **Compare against appetite:** determine whether the risk falls within acceptable limits or requires action or escalation.
5. **Select treatment option:** mitigate, avoid, transfer, or propose acceptance within authority.
6. **Implement controls:** assign owners, resources, deadlines, and completion criteria.
7. **Monitor effectiveness:** collect evidence, verify results, and evaluate residual risk.
8. **Report and review:** update the risk register, report issues, and reassess when context changes.

The first line performs most of the work in this lifecycle because they own operations and controls. Second-line specialist and oversight functions may guide, support, monitor, and challenge; the governing body sets direction and oversees; internal audit provides independent assurance within its assigned scope.

### Four risk treatment options

| Option | Meaning | Examples implemented by the first line |
| --- | --- | --- |
| Mitigate | Apply controls to reduce likelihood or impact | Add MFA, network segmentation, backups, and monitoring. |
| Avoid | Stop or alter the activity creating the risk | Stop collecting an unnecessary data type; decommission a component that cannot be adequately protected. |
| Transfer/share | Shift part of the obligation or impact via contract, insurance, or service | Require the vendor to assume responsibility under agreement and establish incident support mechanisms. |
| Accept | Accept residual risk by an authorized party | Submit an exception approval with scope, rationale, expiration, and monitoring conditions. |

Transferring risk does not eliminate all organizational accountability. For example, hiring a data hosting vendor does not remove the organization's responsibility for defining purpose, managing access, monitoring, and fulfilling its obligations.

## 5. Relationship among the first, second, and third lines

The Three Lines Model distinguishes roles to ensure risk is managed in operations, appropriately supported and overseen, and independently evaluated. The lines collaborate and exchange information; they are not three isolated silos or three management hierarchy tiers.

| Line/role | Focus | Example in information security |
| --- | --- | --- |
| Governing body and executive management | Direction, oversight, and overall governance accountability | Approve strategy, risk appetite, delegation of authority, and review material risks. |
| First line | Product/service delivery and operational risk management | System owners implement access controls, patching, backups, and report risks. |
| Second line | Risk expertise, support, monitoring, and challenge | Information security, risk management, and compliance set standards, advise, and monitor. |
| Third line | Independent assurance on governance, risk management, and controls | Internal audit independently assesses design and effectiveness of mechanisms and reports findings independently. |

In some organizations, the information security function may participate in multiple activities: developing policies, advising on design, monitoring compliance, and operating certain technical controls. Each role must be clearly delineated to avoid conflicts between owning/operating a control and independently overseeing that same control.

### How the first line collaborates with the second line

The second line generally provides methodologies, standards, advisory support, and an organization-wide risk view. The first line provides practical understanding of processes, systems, and unit-level risks; executes controls; and provides feedback on feasibility.

For instance, the information security department issues a privileged account management standard. System owners identify in-scope accounts, perform reviews, revoke unnecessary access, and retain evidence. The second line may aggregate results, analyze trends, and challenge non-compliant cases. Accountability for managing accounts within the system remains with the assigned operating unit.

### How the first line collaborates with the third line

Internal audit may request records, conduct interviews, perform sample testing, and carry out independent assessments. The first line must provide complete information, explain processes, respond to findings, and establish remediation plans. Internal audit should not become a control operator or make decisions on behalf of unit management; doing so could impair independence in subsequent evaluations.

## 6. Integrating first-line responsibilities into operational workflows

Risk accountability must appear in actual working workflows, not just organizational charters. Several key integration points include:

### Change management

Before changing a system or process, the owner must define scope, impact, risks, testing requirements, approvals, and a rollback plan. Implementers record results; management confirms readiness for production. Emergency changes require a dedicated process and post-implementation review.

### Access management

Business managers confirm need; data or system owners approve; administration teams provision access within scope; access is reviewed periodically and revoked when no longer needed. Privileged access and third-party access require stricter controls.

### Vulnerability and patch management

Engineering teams identify and classify vulnerabilities, assess affected assets, propose remediation timelines, and deploy patches. Service owners evaluate operational impact and confirm change windows. If patching cannot meet deadlines, the risk owner proposes compensating controls and submits an exception for approval.

### Data management

Data owners define classification, purpose, and usage rights; operating units apply encryption, access controls, backups, retention, and disposal. Sharing with third parties must be reviewed against policies and contracts.

### Incident response

Staff and operations teams detect, report, and take initial containment actions per procedure. Service managers coordinate operational impact; risk owners and relevant functions evaluate decisions requiring escalation. Post-incident, the first line participates in root-cause analysis, remediation, and effectiveness verification.

### Vendor management

Service owners define needs, data types, and dependency levels; procurement and legal support due diligence and contracting; engineering teams validate connectivity and access requirements. In operations, the service-owning unit tracks service levels, incidents, findings, and vendor changes.

## 7. Authority and decision limits of the first line

The first line has authority to decide and act within its assigned scope, but not every risk can be accepted at the operational level. Organizations must establish thresholds and escalation mechanisms.

Cases typically requiring higher-level reporting or approval include:

- Residual risk exceeding risk appetite or acceptance thresholds.
- Exceptions involving sensitive data, critical systems, or legal obligations.
- Treatment measures requiring budgets or changes beyond unit authority.
- Incidents with major impact on customers, services, reputation, or regulators.
- Critical vendors failing requirements or showing signs of inability to deliver services.
- Key controls failing or unable to be implemented within deadlines.

A risk acceptance decision must include at minimum:

1. Description of the risk, assets, and affected objectives.
2. Assessment results and rationale.
3. Existing controls and compensating measures.
4. Residual risk level and justification for proposed acceptance.
5. Approver with proper authority.
6. Scope, expiration term, and review date.
7. Trigger conditions for reporting or terminating the exception.

The first line must monitor expiration dates and conditions. A time-bound acceptance decision does not automatically become permanent when the expiration date approaches.

## 8. Evidence the first line must maintain

To demonstrate that responsibilities are fulfilled, the first line must retain evidence appropriate to each control and decision:

| Activity | Typical evidence | What can be verified |
| --- | --- | --- |
| Asset management | Asset inventory, owners, classification, dependency diagrams | Scope and accountability have been defined. |
| Risk assessment | Risk register, assumptions, impact and likelihood ratings | Risks are identified and assessed per methodology. |
| Access approval | Requests, approvals, provisioning/revocation logs, and review results | Access is granted under proper authority and remains appropriate. |
| System changes | Change tickets, risk assessment, testing, approvals, and rollback plan | Changes are controlled and traceable. |
| Vulnerability management | Scan reports, triage, remediation plans, patching and verification evidence | Weaknesses are remediated or exceptions approved. |
| Backup and recovery | Backup logs, test results, exercise minutes | Backups and recovery capability are verified. |
| Incident response | Incident logs, timelines, decisions, root causes, and actions | Incidents are handled and lessons translated into improvements. |
| Vendors | Assessments, contracts, SLAs, service reports, and review minutes | Third-party risks are monitored. |
| Risk acceptance | Approval records, conditions, duration, and review schedule | Decisions fall under proper authority and are tracked. |

Evidence must show origin, timestamp, performer, and verifier where appropriate. Record integrity must be protected and access restricted. Saving a standalone screenshot may be insufficient if it is unclear when the screenshot was taken, from which system, and who verified it.

## 9. Measuring first-line effectiveness

Metrics should reflect the quality of risk management and control execution in operations rather than just counting closed tasks. Reference indicators include:

| Objective | Suggested indicator | How to use |
| --- | --- | --- |
| Asset visibility | Percentage of critical assets with active owners and valid classifications | Identify assets lacking an accountable owner. |
| Access management | Percentage of access reviewed on schedule; count of overdue unrevoked access | Identify excess access exposure. |
| Change management | Percentage of critical changes with assessment, approval, and testing | Monitor change process adherence. |
| Vulnerability handling | Percentage of critical vulnerabilities on critical assets remediated on time | Prioritize high-impact weaknesses. |
| Risk management | Percentage of material risks with owners and up-to-date treatment plans | Assess completeness of risk management. |
| Exception tracking | Count of expired exceptions not closed or re-approved | Detect risk acceptances running past expiration. |
| Resilience | Percentage of recovery tests meeting RTO, RPO, and data integrity | Evaluate actual recovery plan outcomes. |
| Incident response | Time to detect, report, contain, and recover | Find operational bottlenecks. |
| Vendor management | Percentage of critical vendors reviewed on schedule with finding remediation actions | Track third-party risk. |
| Control effectiveness | Percentage of tested samples meeting control criteria | Assess actual execution, stating sampling methodology clearly. |

Each metric requires a definition, scope, denominator, data source, owner, frequency, target, and reporting threshold. Groupings by criticality should be used so an overall percentage does not mask risks on critical systems.

For example, a 98% access review completion rate sounds strong, yet the remaining two percent could include administrative accounts on the payment system. Reports should state absolute counts, affected systems, overdue duration, and specific actions.

## 10. Practical scenario: managing access to customer data

A financial services company allows customer support agents to access records to resolve inquiries. A review discovers that several employees who transferred departments still retain their old permissions; a support vendor's account can also access more data fields than required.

**Step 1 — Identify and assign owners.** The data owner identifies sensitive fields, access purposes, and systems storing the data. The service manager confirms which staff groups and vendors require access.

**Step 2 — Assess risk.** The first line identifies the risk of unauthorized viewing, exporting, or sharing of data. Impacts could include privacy breaches, complaints, financial loss, and notification obligations.

**Step 3 — Check current controls.** Operations reconciles system permissions against HR rosters and vendor contracts. Results show the access revocation workflow does not receive department transfer notifications in time.

**Step 4 — Select treatment.** The service owner requires revoking unneeded permissions, restricting the vendor's accessible data fields, enforcing individual accounts, strong authentication, and periodic reviews. HR and the vendor are integrated into the personnel change notification workflow.

**Step 5 — Implement and retain evidence.** The IAM team records requests, approvers, grant/revocation timestamps, and verification results. The data owner confirms the new permission scope.

**Step 6 — Monitor and report.** The first line tracks overdue permissions, review outcomes, and anomalous access alerts. If unauthorized access or a threshold breach is detected, the issue is reported via the incident process and escalation mechanism.

**Step 7 — Verify improvement.** After one cycle, the unit performs sample testing to confirm permissions were revoked on time and the HR notification workflow operates properly. If recurrences are found, the process owner must address the root cause rather than merely revoking individual accounts.

This scenario shows that the first line is accountable for managing access within its service. The information security team may provide standards and oversight; the first line must still determine need, approve appropriately, execute, and verify controls in operations.

## 11. Common pitfalls

- **Pushing all risk responsibility onto the information security department.** Specialist functions support and monitor, whereas operating units understand the work and are accountable for managing risk within their assigned scope.
- **Treating the first line as mere procedure followers.** Unit managers must ensure processes and controls are suitable, resourced, and continuously improved.
- **Failing to assign owners.** Risks or controls without an accountable person are easily overlooked during staff or system changes.
- **Reporting completion without verifying effectiveness.** A logged patch does not mean the vulnerability was remediated across all affected assets.
- **Accepting risk beyond authority.** Units must understand risk appetite, thresholds, and escalation paths; they must not self-approve exceptions outside assigned limits.
- **Lacking coordination with the second line.** Failing to share issues or data deprives the organization of visibility into trends and cross-unit risks.
- **Treating internal audit as a control implementation team.** Doing so can impair independence when audit evaluates the very work performed.
- **Storing fragmented evidence.** Records lacking source, timestamp, or verifier make results hard to validate.
- **Failing to update risks when operations change.** New systems, data, vendors, and processes can alter exposure levels.

## 12. First-line role self-check

When evaluating an operating unit, ask:

1. Does the unit clearly know the assets, data, services, and dependencies in its scope?
2. Does every material risk have an assigned owner and someone accountable for tracking it?
3. Are controls designed, executed, and verified for effectiveness against clear criteria?
4. Do employees know how to report incidents, exceptions, and threshold breaches?
5. Do risk owners understand risk appetite and authority limits?
6. Is residual risk assessed and escalated to the proper level when necessary?
7. Is evidence of decisions, controls, and actions traceable?
8. Does the unit use second-line feedback and audit findings to improve?

If these cannot be answered clearly, identify the missing accountability or information, who needs to be involved, and the actions required to address it.

## Conclusion

The first line consists of roles directly delivering products and services and managing operations. They are accountable for identifying, assessing, and managing risks within their assigned scope; implementing controls, tracking outcomes, reporting issues, and accounting for decisions. This responsibility must be embedded into actual workflows—from asset, access, and change management to incident response, vendors, and recovery.

When the first line performs its role well, risks are handled close to where they arise, information reaches governance levels on time, and evidence is generated naturally during operations. The second line can support and challenge, the third line provides independent assurance, and accountability for managing operational risk remains with the roles that own those operations.
