# Preventive Control

A preventive control is a measure designed to prevent an unwanted event from occurring, reduce the opportunity for a cause to lead to an event, or eliminate conditions that could create deviations. In information security, preventive controls help protect assets, data, services, and processes before an incident arises. Examples include multi-factor authentication, least privilege, secure-by-default configuration, network segmentation, change approval, appropriate encryption, and role-based training.

In the SECURITY_GOVERNANCE_RISK program, preventive controls are part of a control framework linked to business objectives, assets, risk scenarios, risk owners, control owners, and evidence. A measure only provides genuine preventive value when it is designed to address the cause or pathway of a specific scenario, covers the right scope, and is consistently implemented. Having a tool or policy on paper is insufficient to conclude that risk has decreased.

## 1. What Is a Preventive Control?

A preventive control is an activity, rule, configuration, or mechanism applied before an event occurs to block, hinder, or reduce the likelihood of that event materializing. Controls may act on people, processes, technology, physical environments, or supplier relationships.

For example, an organization requires MFA for remote access accounts. The control objective is to reduce the likelihood that an attacker uses a stolen password to log in. If MFA is applied only to certain applications while omitting administrative accounts or API tokens, the control scope does not fully cover the scenario.

Preventive controls typically answer three questions:

- **Which event needs to be prevented?** Identify the scenario, cause, and potentially affected assets.
- **Which mechanism reduces the opportunity for occurrence?** Describe the specific action, rule, or configuration.
- **How do we know the control is being applied?** Define scope, accountable owner, and implementation and operational evidence.

### 1.1. Goals of Preventive Controls

- Prevent unauthorized access, use, modification, or disclosure of assets.
- Eliminate weaknesses or exploitable conditions before putting systems into operation.
- Reduce the probability of human error, process deviations, or insecure configurations.
- Limit permissions and blast radius if an account or component is compromised.
- Ensure sensitive activities are performed only by authorized individuals.
- Restrict unnecessary data collection, retention, or sharing.
- Embed information security requirements into system design, procurement, development, and change processes.

### 1.2. Preventive Controls Do Not Guarantee Zero Risk

No control prevents every situation. MFA can reduce the risk of exposed passwords being used, but it does not completely eliminate phishing, session hijacking, or abuse of legitimate privileges. Least privilege can restrict access rights, yet privileged account management and periodic access reviews remain necessary. Encryption protects data in certain states, but it does not stop an authorized user from exporting data through an application.

Therefore, preventive controls are typically combined with detective, corrective, response, and recovery controls. These layers complement one another across the entire risk management lifecycle.

## 2. Distinguishing Preventive Controls from Other Control Types

Control types are distinguished by their primary objective. A single mechanism may perform multiple functions depending on how it is designed.

| Control Type | Primary Objective | Timing of Impact | Example |
|---|---|---|---|
| Preventive | Prevent an event or reduce its opportunity to occur | Before the event | MFA, least privilege, secure configuration, pre-deployment approval |
| Detective | Identify an event or deviation that occurred or is occurring | During or after an event begins | SIEM alerts, access monitoring, log review |
| Corrective | Fix weaknesses or non-compliant states | After a deviation is detected | Patching, fixing configuration, revoking excess rights |
| Response | Contain and limit incident consequences | When an incident occurs | Isolating a device, locking an account, revoking tokens |
| Recovery | Restore services or data | After disruption or damage | Restoring from backup, failing over to a DR site |
| Directive | Guide behavior and mandatory compliance requirements | Before and during operations | Policies, standards, procedures, training |

A policy requiring MFA is a directive control; the system configuration forcing users to complete MFA is a preventive control. Logs recording failed login attempts are a detective control. Automatically locking an account upon detecting risky behavior can act as both a detective and a response control. Controls should be classified by their actual function, not merely by tool name.

## 3. Groups of Preventive Controls

Preventive controls can be deployed across multiple layers. A control framework should combine measures suited to assets, risk scenarios, criticality, and operational capability.

### 3.1. Governance and Policy Controls

This group establishes principles, authorities, and conditions before an activity is performed.

- Information security policies define minimum requirements.
- Approval workflows define who has authority to grant access or authorize changes.
- Segregation of duties prevents one person from initiating, approving, and completing a sensitive transaction.
- Contractual clauses specify security requirements for suppliers.
- Onboarding and offboarding procedures control access provisioning and revocation.
- Data classification rules specify how data is handled, stored, and shared.

Governance controls are only effective when communicated, applied, and monitored. A signed policy that is not translated into procedures, configurations, or specific responsibilities will struggle to prevent deviations.

### 3.2. People and Organizational Controls

- Background checks or pre-employment screening within legal limits and suited to the role.
- Role-based awareness training, especially for personnel handling sensitive data or holding privileged access.
- Confidentiality agreements and asset usage rules.
- Clear assignment of responsibilities and job-based permission limits.
- Cross-checks or independent approvals for sensitive operations.

Training should tie to specific behaviors, such as recognizing unusual payment requests, protecting credentials, or verifying recipients before sharing data. Merely recording that employees attended a course does not prove they apply it correctly on the job.

### 3.3. Technical Controls

| Control | How It Prevents | Scope to Define |
|---|---|---|
| MFA | Reduces ability to log in using only a compromised password | Users, privileged accounts, applications, protocols, and access paths |
| Least privilege | Restricts access and operations to necessary levels | Roles, resources, durations, and special permissions |
| Secure configuration | Removes default or insecure settings | Servers, endpoints, cloud services, network devices, and applications |
| Network segmentation | Restricts connection paths between different trust zones | Network zones, allowed flows, admin points, and shared systems |
| Encryption | Protects data confidentiality at rest or in transit as appropriate | Data, protocols, keys, key lifecycle, and copies |
| Application allowlisting | Allows only approved software or components to execute | Endpoints, servers, development environments, and update workflows |
| Input validation | Stops invalid input data from entering processing | APIs, forms, services, and business rules |
| Rate limiting | Limits request rates to curb abuse of certain functions | APIs, accounts, IPs, resources, and appropriate thresholds |
| Secrets management | Prevents keys and secrets from being stored or shared improperly | API keys, tokens, service passwords, certificates, and authorized readers |
| Data minimization | Reduces data collected, retained, or shared | Data fields, purposes, retention periods, and data flows |

### 3.4. Physical and Environmental Controls

- Access control for areas housing equipment and sensitive documents.
- Locks on cabinets, racks, and server rooms; management of keys or access badges.
- Restricting individuals permitted physical access to storage devices.
- Protection of power, HVAC, fire suppression, and operating environments.
- Visitor, receiving, and asset transport procedures.
- Screen privacy, printed document protection, and workspace security.

Physical controls can prevent direct access, theft, or tampering with devices. Consideration must include assets in offices, data centers, branches, leased spaces, and supplier-operated facilities.

## 4. Risk-Based Design of Preventive Controls

Controls should not be chosen simply because a tool is popular or other organizations use it. Controls must be selected based on the objective to protect and the mechanics of the risk scenario.

### 4.1. Start from the Risk Scenario

A scenario should describe cause, event, and consequence. Example:

> Because administrative accounts reuse passwords and do not require strong authentication, an adversary who obtains a password can log into the CRM system remotely, leading to unauthorized access and extraction of customer data.

From this scenario, the design team can consider MFA, privileged account management, remote access restrictions, password screening, session protection, and least privilege. Each control needs a specific objective and an explanation of which cause or pathway it affects.

### 4.2. Define Control Objectives

Control objectives describe the outcome a control must achieve, not merely the solution name. Example:

- Only approved accounts can access administrative systems.
- Privileged accounts must use strong authentication and be centrally managed.
- Sensitive data is shared only with authorized recipients for valid purposes.
- Production configuration changes must be verified and approved before deployment.
- All access rights of personnel or suppliers must be revoked when no longer needed.

A clear objective helps determine whether a control is suitable and what evidence proves the outcome.

### 4.3. Define Scope and Enforcement Points

A control must specifically define:

- Assets, data, applications, environments, and units covered.
- Relevant user groups, service accounts, and suppliers.
- Enforcement points: devices, operating systems, applications, APIs, networks, or processes.
- Exclusions and rationale.
- Technical, operational, or third-party dependencies.

Ambiguous scope creates gaps. For example, "MFA is enabled for employees" may leave out administrative accounts, service accounts, emergency access, or integrated applications.

### 4.4. Select Mechanisms and Assess Feasibility

Evaluate controls based on expected effectiveness, cost, complexity, operational impact, scalability, and maintainability. Overly complex controls may prompt users to bypass them or exceed the operations team's ability to maintain.

### 4.5. Design Exception Handling

Every control has cases where it cannot be directly applied. Define how exceptions are requested, who approves them, expiration dates, compensating controls, and closure conditions. Exceptions should not be created by ignoring configurations or arbitrarily removing assets from scope.

## 5. Design Principles for Preventive Controls

### 5.1. Secure by Design and Secure by Default

Information security must be built into design from the beginning. Default configurations should restrict privileges, disable unnecessary services, avoid default credentials, and require configuration changes before going into production. Enabling security after deployment is often expensive and prone to missing dependencies.

### 5.2. Least Privilege and Need to Know

Users and systems are granted only the permissions necessary to perform their duties. Permissions should tie to roles, assets, and time limits; privileged access should be granted under strict controls and be revocable. Need-to-know applies to information: having access within the organization does not mean permission to view all data.

### 5.3. Segregation of Duties

Segregation of duties prevents one individual from controlling an entire sensitive activity. For example, the person initiating a payment request should not simultaneously approve and execute the payment. If organizational scale does not allow complete separation, use independent checks, compensating approvals, or enhanced monitoring.

### 5.4. Defense in Depth

Do not rely on a single layer. Controls can be placed at identity, endpoint, network, application, data, and process layers. If one layer fails, other layers can still restrict pathways or limit impact scope.

### 5.5. Fail Secure and Safe Error Handling

When a control component fails, the system must have a default behavior appropriate to the risk level. For example, if access rights to sensitive data cannot be verified, the system may deny access rather than allowing it by default. However, fail-secure behavior must be balanced against human safety, continuity requirements, and controlled emergency access mechanisms.

### 5.6. Data and Privilege Minimization

Do not collect or retain information simply because it is possible to do so. Reducing data and privileges narrows potential damage if an account, device, or service is compromised.

### 5.7. Controlled Automation

Automation can apply configurations consistently and reduce manual errors, but it requires testing, change control, logging, and rollback mechanisms. A bug in a configuration template or automated pipeline can propagate faster than a single manual error.

## 6. Preventive Control Implementation Lifecycle

Preventive controls must be managed from the moment a need is identified until modification or decommissioning.

```mermaid
flowchart TD
    A[Identify objectives and risk scenarios] --> B[Define control objective]
    B --> C[Design control and scope]
    C --> D[Assess effectiveness, cost, and impact]
    D --> E[Approve and assign owner]
    E --> F[Implement configuration or procedure]
    F --> G[Test and accept]
    G --> H[Operate and retain evidence]
    H --> I[Review, test, and improve]
    I --> J{Changes or control no longer suitable?}
    J -->|Yes| C
    J -->|No| H
```

### 6.1. Identifying the Need

Identify assets, objectives, risk scenarios, causes, and requirements to prevent. Use inputs from risk assessments, data classification, BIA, audits, incidents, and legal or contractual obligations.

### 6.2. Design and Approval

Document the objective, control activity, scope, owner, frequency, trigger conditions, success criteria, dependencies, and exceptions. Assess risks created by the control itself, such as operational disruption or introducing a single point of failure.

### 6.3. Implementation

Apply configurations, update procedures, train users, or modify architecture. Manage changes carefully, test in an appropriate environment, and prepare a rollback plan in case the control causes unintended impact.

### 6.4. Pre-Production Verification

Verify the control covers the right targets, operates as designed, creates no uncontrolled bypass paths, and generates evidence. Test valid cases, invalid cases, and exceptions.

### 6.5. Operation and Monitoring

The control owner ensures activities run on schedule, configurations are not altered without authorization, and deviations are resolved. Whenever assets, users, architecture, or threats change, re-evaluate scope.

### 6.6. Review and Improvement

Evaluate periodically and after incidents, major changes, or control failures. If a control no longer addresses the root cause or does not suit new technology, redesign it, add another layer, or replace it.

## 7. Writing Verifiable Control Descriptions

Control descriptions must be specific enough for operators to understand what to do and for assessors to test.

A control description should include:

1. **Control ID and name:** stable identifier and clear name.
2. **Control objective:** desired outcome to achieve.
3. **Activity:** actual action or mechanism.
4. **Scope:** systems, data, users, and environments covered.
5. **Owner and operator:** accountable owner and direct executor.
6. **Frequency / trigger:** schedule or triggering event.
7. **Criteria:** pass/fail determination criteria.
8. **Evidence:** records, logs, configurations, or outputs to retain.
9. **Exception handling:** how non-applicability or control failures are handled.
10. **Linked risks:** risk scenarios the control helps treat.

Example of an insufficient description: "Enable MFA for the system."

Example of a verifiable description:

> For all user and administrative accounts capable of remote access to the CRM production environment, the IAM platform enforces MFA before granting a session. The IAM control owner reviews account reports and authentication policies monthly; non-compliant accounts must be blocked or handled under an approved exception. Policy configurations, in-scope account lists, authentication reports, and exception records are stored in the evidence repository.

This description specifies objective, scope, mechanism, owner, frequency, criteria, and evidence. An assessor still needs to verify in practice that the control is implemented and operating properly.

## 8. Evaluating Effectiveness of Preventive Controls

Control evaluation should separate three questions: whether the design is suitable, whether the control has been properly implemented, and whether the control operates effectively.

| Evaluation Dimension | Question | Example Evidence |
|---|---|---|
| Design effectiveness | If executed properly, does the control block the cause or pathway of the risk scenario? | Control objective, design, scope analysis, technical requirements, and procedures |
| Implementation | Has the control been configured or put into use on the right assets and targets? | Configurations, system lists, deployment outputs, acceptance records |
| Operating effectiveness | Does the control operate consistently, by the right people, at the right frequency, and handle exceptions? | Logs, review reports, tickets, test samples, approval records, and test results |

### 8.1. Design Testing

Evaluate whether the control addresses the right cause. If the risk scenario involves API account abuse, requiring MFA for interactive users may not cover API tokens. Identify actual enforcement points and remaining pathways.

### 8.2. Implementation Testing

Reconcile configurations against approved scope. For instance, extract a complete list of privileged accounts from an authoritative source and check whether any account is excluded from the MFA policy. Do not rely solely on a screenshot of one sample account.

### 8.3. Operating Testing

Sample periodic evidence to verify whether exceptions are approved, alerts are handled, and changes are logged. An automated control still requires checking configurations, administrative rights, data sources, and execution errors.

### 8.4. Conclusions and Link to Risk

Control evaluation results do not automatically become a risk rating. The risk owner must consider how the control affects the scenario's likelihood or impact, then evaluate current or residual risk per the organization's methodology. If a control is well-designed but does not cover all assets, risk may remain high.

## 9. Real-World Examples of Preventive Controls

### 9.1. Preventing Account Takeover

**Risk scenario:** An adversary may use stolen credentials to access internal systems.

**Preventive controls:**

- MFA for user and privileged accounts.
- Blocking common or compromised passwords within platform capabilities.
- Restricting access to managed devices and approved locations.
- Granting role-based and time-bound permissions.
- Managing privileged accounts through a centralized control mechanism.

**Evidence:** IAM policy, MFA configuration, account lists, permission reports, provisioning records, and exceptions.

### 9.2. Preventing Data Leakage via Email

**Risk scenario:** An employee accidentally sends a file containing customer data to an external recipient.

**Preventive controls:**

- Data classification and labeling.
- DLP inspecting recipients, data types, and sharing conditions.
- Restricting external auto-complete where appropriate.
- Requiring confirmation or approval for sensitive data.
- Permitting sharing only via approved channels.

**Evidence:** DLP configuration, rule sets, scenario tests, approval records, and change logs.

### 9.3. Preventing Unauthorized Changes in Production

**Risk scenario:** Untested changes may cause service outages or introduce security vulnerabilities.

**Preventive controls:**

- Approval prior to deployment.
- Separation of developers, approvers, and deployers.
- Security and functional testing before release.
- Pipelines allowing only verified and signed artifacts.
- Restricting direct modification access in production.

**Evidence:** change tickets, test results, approvals, pipeline logs, artifact signatures, and deployment access lists.

### 9.4. Preventing Unauthorized Physical Access

**Risk scenario:** Unauthorized individuals gain physical access to storage devices or server rooms.

**Preventive controls:**

- Access badges by role and zone.
- Prior approval for visitors and contractors.
- Locks on racks, cabinets, and storage devices.
- Reconciling physical access lists with active personnel lists.

**Evidence:** access lists, badge issuance records, entry logs, visitor approvals, and physical inspection records.

## 10. End-to-End Example: Preventive Design for a CRM System

An organization uses a CRM to store customer records, transaction history, and support requests. Internal staff, integrated applications, and suppliers access different parts of the system. The goal is to prevent unauthorized access and restrict exporting data beyond authorized scope.

### 10.1. Identifying the Scenario

Because API permissions are overly broad and integration keys are insecurely managed, someone who obtains a key can extract customer data, causing privacy violations, fraud, and loss of trust.

### 10.2. Designing Controls

| Control Objective | Preventive Control | Scope | Evidence |
|---|---|---|---|
| Grant only necessary permissions | Restrict API scopes to required data and operations | All CRM-integrated applications | Scope configurations, approvals, and review results |
| Protect integration secrets | Store API keys in a secret manager and restrict read access | Keys and service accounts | Vault configuration, access policies, and audit logs |
| Limit exposure window | Rotate keys on schedule and upon signs of compromise | API keys, tokens, and certificates | Rotation schedule, tickets, and revocation logs |
| Restrict data exports | Allow only approved roles to export required fields | CRM users and applications | Permission matrix, approvals, and testing |
| Prevent unauthorized config changes | Change management and approval before modifying integrations | Production environment | Change records, test results, and deployment logs |

### 10.3. Pre-Production Testing

The implementation team verifies each application holds only required scopes, no API keys reside in source code, secret manager access is restricted, and data export functions are restricted by role. Test cases include unauthorized accounts, expired keys, applications requesting out-of-scope fields, and unapproved changes.

### 10.4. Monitoring Effectiveness

The control owner periodically reviews API permissions, integration keys, and export privileges. The risk owner reviews changes or findings affecting the scenario. If a new application is integrated or scopes are expanded, control scope and the risk assessment must be updated.

## 11. Metrics for Monitoring Preventive Controls

Metrics should reflect coverage, status, and preventive capability of controls. Organizations should not merely count tools purchased or policies published.

| Metric | Meaning | Significance |
|---|---|---|
| MFA coverage | Percentage of in-scope accounts with MFA enabled and enforced | Detects authentication gaps |
| Privileged access review coverage | Percentage of privileged accounts reviewed on schedule | Tracks maintenance of least privilege |
| Secure baseline compliance | Percentage of assets applying approved baseline configurations | Measures hardening deployment |
| Unapproved change rate | Unapproved changes over total inspected changes | Detects change process deviations |
| Critical asset control coverage | Percentage of critical assets with mandatory preventive controls | Measures coverage on high-value assets |
| Exception age | Duration exceptions remain open | Detects prolonged non-application of controls |
| Control test pass rate | Percentage of test samples meeting criteria | Tracks testing outcomes; review alongside scope and sample quality |
| Secret rotation compliance | Percentage of secrets rotated per policy | Tracks key and token management |
| Policy bypass count | Confirmed instances of bypassing or circumventing preventive mechanisms | Identifies unsuitable user behavior or control design |

Each metric needs a defined numerator, denominator, scope, data source, frequency, owner, and alert threshold. For example, MFA coverage must clarify whether service accounts, emergency accounts, and supplier accounts are included. A high rate does not guarantee control effectiveness if many exceptions exist or mechanisms can be bypassed.

## 12. Limitations and Risks Created by Preventive Controls

Preventive controls can fail or create side effects. Limitations should be considered prior to deployment.

| Limitation or Side Effect | Example | How to Manage |
|---|---|---|
| Bypass | MFA does not cover API tokens or legacy accounts | Inventory access paths, retire legacy accounts, and verify scope |
| Misconfiguration | Firewall rules or DLP policies too broad or too permissive | Peer review, testing, and change management |
| False positive | DLP blocks legitimate transactions | Tune rules, exception processes, and impact monitoring |
| Operational friction | Overly slow approvals cause users to circumvent processes | Design suitable flows and controlled emergency mechanisms |
| Single point of failure | Centralized IAM service goes down | Redundancy, restore testing, and protection of admin access |
| Control fatigue | Too many confirmation prompts lead users to ignore warnings | Prioritize meaningful alerts and improve user experience |
| Shared dependency | Multiple controls rely on the same identity or configuration source | Analyze dependencies and add independent controls where needed |
| Incomplete coverage | Devices or suppliers missing from inventories | Inventory, discovery, and owner confirmation |

Do not assume preventive controls stop every event. Detective controls are needed to spot bypassed measures, response controls to contain incidents, and recovery controls to restore operations when consequences occur.

## 13. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Risk owner | Define scenarios, risk levels, treatment requirements, and track residual risk |
| Control owner | Accountable for control design, implementation, maintenance, and providing evidence |
| Control operator | Execute control activities per procedure and retain evidence |
| Asset / service owner | Confirm assets, business purpose, scope, and operational impact |
| Information Security | Advise on technical requirements, threats, vulnerabilities, and review design |
| GRC / Risk management | Maintain methodology, control framework, risk-control links, and reporting |
| IT / Engineering / Operations | Implement, configure, operate, and manage changes |
| HR / Procurement / Legal / Compliance | Participate in personnel, contractual, obligation, and related process controls |
| Internal Audit / Assurance | Independently evaluate design and effectiveness within assigned scope |
| Senior management | Approve resources, resolve escalations, and oversee critical controls |

### 13.1. Reference RACI Matrix

| Activity | Risk Owner | Control Owner | Operator | GRC / InfoSec | Leadership |
|---|---|---|---|---|---|
| Define scenarios and objectives | A/R | C | I | C | I |
| Design controls | C | A/R | C | R/C | I |
| Approve critical controls | C | R (submit) | I | C | A |
| Implement controls | I | A | R | C | I |
| Pre-production verification | C | A | R | R/C | I |
| Operate and retain evidence | I | A | R | C | I |
| Evaluate effectiveness | C | R | C | A/R as assigned | I |
| Re-assess residual risk | A/R | C | I | C | I or A per authority |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. The matrix must be tailored to actual organizational structure; each activity needs one clearly accountable role.

## 14. Records and Evidence

A control register should capture sufficient details to link controls with risks, assets, owners, and evidence.

| Field | Content |
|---|---|
| Control ID | Unique identifier |
| Control name | Control name |
| Control objective | Desired outcome |
| Control description | Specific activities, mechanisms, and rules |
| Control type | Preventive or related functional types |
| Scope | Assets, data, users, environments, and units |
| Linked risk IDs | Addressed risk scenarios |
| Control owner | Accountable individual |
| Operator | Executing person or system |
| Frequency / trigger | Frequency or triggering condition |
| Design / implementation status | Results of design and implementation evaluations |
| Operating evidence | Operational evidence and inspection results |
| Exceptions | Exceptions, scope, duration, and approvals |
| Last tested / next review | Last test date and next review date |
| Deficiency / action | Deficiencies and corrective actions |

Evidence may include policies, procedures, configurations, logs, review reports, tickets, approval minutes, test results, and exception records. Evidence must identify source, timestamp, creator, scope, and retention period. A point-in-time configuration screenshot does not replace operational evidence across an entire period.

## 15. Common Mistakes

- **Buying tools without defining objectives:** tools are not linked to specific scenarios and scopes.
- **Overly vague control descriptions:** "secure," "periodic check," or "MFA enabled" without owner, scope, and criteria.
- **Omitting exception accounts and assets:** applying controls only to employees while forgetting service accounts, suppliers, or test environments.
- **Equating implementation with effectiveness:** having configurations without testing actual operation.
- **Not checking bypass paths:** primary controls are applied while alternate access paths remain open.
- **Neglecting change management:** secure configurations are altered without impact assessment.
- **Creating excessive friction:** users circumvent controls because procedures are too difficult.
- **Ignoring shared dependencies:** multiple controls fail together when one platform goes down.
- **Using preventive controls in place of all layers:** lacking monitoring, response, or recovery when controls are bypassed.
- **Not retaining evidence:** inability to prove controls were executed on schedule.
- **Not reassessing risk:** ratings are lowered simply because a control is listed in the register.

## 16. Preventive Control Quality Self-Check

When designing or reviewing a preventive control, ask:

- Is the control linked to a specific risk scenario and objective?
- Does the objective describe a desired outcome rather than merely naming a tool?
- Does the mechanism act on the event's cause or pathway?
- Does the scope cover relevant assets, accounts, data, environments, and suppliers?
- Are owner, operator, frequency, and success criteria defined?
- Have bypasses, exceptions, and special accounts been checked?
- Was the control tested before entering production?
- Is there evidence of design, implementation, and operation?
- Have false positives, disruptions, and shared dependencies been evaluated?
- When the control fails, are detective, response, and recovery controls in place to support it?
- Does the risk owner re-evaluate likelihood, impact, and residual risk based on evidence?
- Is there a review mechanism when assets, threats, technology, or obligations change?

## 17. Applied Exercise

A company discovers employees can download customer data from the CRM to personal devices. The system currently enforces MFA for user logins, encrypts data in transit, and runs anti-malware on endpoints. However, many employees hold bulk export permissions, integrated APIs use long-lived keys, and there is no approval process for permission changes.

Complete the following:

1. Write a risk scenario structured by cause, event, and consequence.
2. Define control objectives for restricting data exports and protecting API keys.
3. Propose at least four preventive controls, distinguishing governance, people, and technical measures.
4. Define scope, owner, operator, frequency, and evidence for each control.
5. Identify ways MFA or export restrictions could be bypassed.
6. Design pre-production tests before deploying the controls.
7. Propose metrics to measure control coverage and effectiveness.
8. Explain which risks remain and which detective/response controls should be added.

A strong solution links each control to specific mechanisms in the scenario, specifies verification evidence, and avoids concluding residual risk is low based solely on the number of controls.

Preventive controls help organizations prevent risk events by addressing causes, restricting privileges, and establishing safe conditions before operations occur. When controls are designed from risk scenarios, cover the right scope, have owners, are tested, and are backed by evidence, organizations can reduce incident likelihood and support residual risk decisions. Preventive effectiveness must be evaluated alongside detection, response, and recovery layers so the control framework operates end-to-end.
