# Control design

## Control design in information security risk governance

**Control design** is the process of defining the objective, mechanism, scope, responsibilities, and evidence of a control so that it addresses a specific risk cause or consequence. A well-designed control must specify what needs to be prevented, detected, or remediated; who or which system performs it; when and over what scope; what condition is considered passing; and how the organization will demonstrate effectiveness.

In the **SECURITY_GOVERNANCE_RISK** module, control design connects risk identification and assessment results with safeguards that can be implemented, operated, and verified. Controls must be designed according to risk scenarios, assets, business objectives, risk appetite, and applicable obligations. Choosing a new tool or writing a new policy is not enough to prove that risk has been treated; the organization needs to clearly define whether the control changes likelihood, impact, or both, while also defining how results are tested.

For example, the risk of cloud administrative account takeover is not adequately treated merely by requiring “enable MFA”. The design must define which accounts are in scope, which MFA methods are acceptable, how service accounts are handled, who approves exceptions, how long administrative privileges are granted, how access sessions are logged, and what evidence confirms that all relevant accounts are protected.

## Learning objectives

After this lesson, learners can:

- Explain control design and distinguish control design from implementation, operation, and effectiveness testing.
- Translate a risk scenario into a verifiable control objective.
- Select the control type and implementation approach suited to the cause, consequence, and context.
- Define scope, owner, trigger, frequency, passing criteria, exceptions, and evidence.
- Design preventive, detective, corrective, and recovery controls in multiple layers.
- Evaluate the adequacy, feasibility, reliability, and dependencies of a design.
- Build a control specification, risk linkage matrix, and testing plan.

## 1. What is control design?

A control is a measure that maintains or modifies risk. Controls can be policies, procedures, role assignments, technical configurations, automated mechanisms, manual checks, or a combination of multiple approaches. Control design specifies how a measure must operate to achieve its defined objective.

At a minimum, a control design must answer:

- **Objective:** which risk or condition needs to be controlled?
- **Mechanism:** what will the control prevent, detect, limit, or remediate?
- **Scope:** which assets, users, transactions, systems, environments, and vendors are covered?
- **Trigger and frequency:** when does the control run—event-driven or scheduled?
- **Responsibility:** who owns, who operates, who reviews, and who approves exceptions?
- **Criteria:** what condition proves the control has operated properly?
- **Evidence:** what information is stored to verify operation and results?
- **Deviation handling:** what happens when the control fails or an exception is detected?

### Design, implementation, and operation are three distinct phases

| Phase | Question | Example with MFA control |
|---|---|---|
| Design | Is the defined mechanism sufficient to address the risk? | Require phishing-resistant MFA for all human administrative accounts, with separate processes for service accounts and exceptions |
| Implementation | Has the control been configured and deployed across the right scope? | Conditional Access policy has been applied to the tenant and in-scope accounts |
| Operation | Does the control operate consistently as designed over time? | Periodic reports confirm new accounts have the policy applied, exceptions are reviewed, and alerts are handled |

A control can be designed properly yet implemented with incomplete scope. A control can be fully implemented yet fail to operate consistently. Therefore, evidence from one phase should not be used to draw conclusions for the other phases.

## 2. Starting from risks and control objectives

Control design should start from a risk scenario. If a control objective is not linked to a risk, the organization may deploy many activities without reducing significant exposure.

A risk scenario should state:

1. Affected asset or service.
2. Threat actor or source.
3. Weakness, condition, or opportunity leading to the event.
4. Event that may occur.
5. Consequence for the organization, customers, or stakeholders.
6. Scope and assessment timeframe.

Example: “If cloud administrative accounts are not protected by strong authentication and least privilege, exposed credentials could allow an actor to access production resources, modify configurations, or exfiltrate customer data.”

From this scenario, multiple control objectives can be derived:

- Only verified and authorized identities may access administrative functions.
- Administrative privileges are granted only based on need, for a limited duration, and with approval.
- Sensitive changes require independent confirmation.
- Administrative activities must be logged and protected from unauthorized modification.
- Anomalous access must be detected and handled within the defined timeframe.
- There is a capability to revoke privileges and restore configurations when abuse is detected.

One risk may require multiple control objectives. Conversely, a shared control may support multiple risks, but its scope and relationships must be clearly defined to avoid overstating coverage.

### Writing verifiable control objectives

A control objective should describe the outcome to be achieved rather than merely stating an activity. Compare:

| Insufficiently clear description | Clearer control objective |
|---|---|
| Strengthen account security | All human administrative accounts in the production tenant must use an approved MFA method before being granted administrative privileges |
| Review permissions regularly | Access rights of users and service accounts are confirmed by owners on a defined cycle; privileges no longer needed must be revoked within SLA |
| Monitor changes | Every in-scope production configuration change must have a request, approver, executor, and traceable outcome record |
| Back up data | Critical data is backed up on a schedule meeting recovery objectives, copies are independently protected, and recovery capability is tested per plan |

Objectives should use verifiable verbs and conditions such as “only allow”, “must be approved”, “be recorded”, “be reconciled”, “be recovered within timeframe”. Avoid vague words like “adequate”, “regularly”, or “secure” unless accompanied by definitions.

## 3. Control design principles

### 3.1. Risk-based

Controls should address the cause, occurrence path, or consequence of the scenario. A measure not directly tied to the risk may consume resources without producing meaningful risk reduction.

### 3.2. Proportional to criticality

The scope, strength, frequency, and independence of a control should be proportional to asset value, consequences, and risk appetite. A low-impact action may only need simple confirmation; changes to encryption keys or production administrative privileges may require independent approval, testing, and specialized monitoring.

### 3.3. Defense in depth

Do not rely on a single control for a critical scenario. Preventive, detective, response, and recovery controls can be combined so that if one layer fails, other layers still help limit the event or its consequences.

### 3.4. Least privilege and segregation of duties

Users, services, and components should only have the permissions necessary for their tasks. Sensitive activities should separate the initiator, approver, and executor where appropriate to reduce fraud, errors, and privilege abuse.

### 3.5. Secure by default

Designs should default to denying access when unverified, disabling unnecessary functions, limiting initial permissions, and requiring approval before expanding scope. Do not rely on users manually choosing secure configurations.

### 3.6. Measurable and verifiable

A control must produce a verifiable state or evidence. If the organization cannot determine over what scope the control ran, who executed it, and what the result was, concluding effectiveness becomes very difficult.

### 3.7. Appropriate independence

For critical controls, the executor or evidence source needs an appropriate level of independence. For example, a transaction creator should not be the sole approver of the transaction; administrative logs should not be stored only where the same administrative account can delete them.

### 3.8. Operationally sustainable

Design must consider staffing, skills, cost, workload, integration capability, and system changes. An overly complex process may be bypassed or generate numerous exceptions.

### 3.9. Respect privacy and data minimization

Monitoring controls should collect information sufficient for security objectives, with clear access restrictions, retention periods, and usage purposes. Do not over-collect sensitive data merely to generate evidence.

## 4. Classifying controls to select a design

A control can be classified by function, implementation approach, scope, or role. These classifications complement one another.

### 4.1. By function

| Control type | Objective | Example |
|---|---|---|
| Preventive | Prevent a risk event or condition from occurring | MFA, least privilege, pre-deployment approval |
| Detective | Identify an event, deviation, or control failure | Anomalous login alert, reconciliation, log review |
| Corrective | Fix an erroneous state and address the cause | Revoke privileges, fix configuration, remediate vulnerability |
| Recovery | Restore a service or data to a trusted state | Restore backup, failover, configuration recovery |
| Directive | Guide behavior and responsibilities to follow | Policies, procedures, operating guidelines |
| Deterrent | Reduce motivation to perform inappropriate actions | Monitoring notices, disciplinary enforcement per policy |
| Compensating | Reduce risk when a standard control cannot yet be applied | Network isolation and enhanced monitoring for legacy systems |

A single control can serve multiple functions. For example, an anomalous login alert is a detective control; when combined with automatic account lockout, it also helps prevent the event from continuing.

### 4.2. By implementation approach

| Implementation approach | Characteristics | Considerations |
|---|---|---|
| Manual | Performed or reviewed by humans | Can be flexible but error-prone, dependent on capability and evidence |
| Automated | Executed by systems according to rules or configurations | Consistent and scalable, but dependent on logic, configuration, and platform |
| Hybrid | System detects/proposes, humans approve or handle | Must clearly define responsibility boundaries and exception handling |

### 4.3. By scope of application

- **Governance controls:** policies, risk appetite, authorization, oversight, and approval mechanisms.
- **IT general controls:** access management, change management, operations, backup, and platform protection.
- **Application controls:** input validation, transaction approval, authentication, reconciliation, and error handling within applications.
- **Data controls:** classification, encryption, integrity checks, retention, and deletion.
- **Physical controls:** area access, equipment, power, and environmental controls.

### 4.4. By position in the processing chain

Controls can be placed at the source, in transit, at the ingress point, at the processing point, or at the output. For example, with a transaction:

1. Authenticate the initiator at the source.
2. Verify signature and validity in transit.
3. Verify limits and permissions at the API.
4. Require approval before ledger posting.
5. Reconcile results and alert on discrepancies.

Placing controls at multiple points can create layered protection, but unnecessary duplication or conflicting rules should be avoided.

## 5. Required inputs before designing

Quality design relies on sufficiently reliable data. Before proposing safeguards, the design team should gather:

- Risk ID, scenario description, causes, and consequences.
- Assets, data, services, owners, and criticality levels.
- Likelihood, impact, current risk level, and confidence.
- Risk appetite, tolerance, limits, and relevant obligations.
- Existing controls, scope, exceptions, and testing results.
- Architecture, data flows, interfaces, and technical dependencies.
- Business, performance, availability, and user experience requirements.
- Staffing capacity, budget, tools, and deadlines.
- Legal, contractual, privacy constraints, and customer requirements.
- Incidents, audit findings, vulnerabilities, and prior lessons learned.

If important information is missing, clearly document assumptions and a verification plan. Do not design controls on the assumption that an asset or account inventory is complete without evidence.

## 6. Control design process

A process can be implemented through the following steps:

1. **Confirm the risk scenario:** align on assets, actors, conditions, event, consequences, and scope.
2. **Define the control objective:** describe the outcome needed to prevent, detect, or reduce consequences.
3. **Identify requirements:** link risk appetite, obligations, policies, standards, and business requirements.
4. **Analyze existing controls:** identify current measures, gaps, exceptions, and dependency points.
5. **Generate options:** consider changes to processes, people, architecture, configuration, and technology.
6. **Evaluate options:** compare risk reduction, feasibility, cost, operational impact, and secondary risks.
7. **Specify the control:** document scope, owner, trigger, frequency, execution steps, passing criteria, evidence, and deviation handling.
8. **Review the design:** check completeness, verifiability, segregation of duties, and dependencies.
9. **Approve and implement:** bring the control into the change management process and allocate resources.
10. **Test and re-evaluate:** verify design, implementation, operation, and residual risk.

~~~mermaid
flowchart TD
    A[Risk scenario and context] --> B[Control objective]
    B --> C[Requirements and obligations]
    C --> D[Analyze existing controls]
    D --> E[Generate design options]
    E --> F[Evaluate effectiveness, cost, and secondary risks]
    F --> G[Specify owner, scope, trigger, and evidence]
    G --> H[Review and approve]
    H --> I[Implement via change management]
    I --> J[Test and assess residual risk]
    J --> K[Monitor, improve, and re-review]
~~~

### Control gap analysis

The design team needs to compare the current state against the target. Gaps may include:

- No control exists for an important cause.
- A control exists, but its scope is incomplete.
- A process exists, but it lacks an owner or independent reviewer.
- A configuration exists, but exceptions are unmanaged.
- Logs exist, but there are no alerts or handling procedures.
- Backups exist, but recovery has not been tested.
- Reports exist, but source data is incomplete or untraceable.

Gaps must be described specifically so the new design solves the right problem. Do not assume that adding a new tool will fix every gap.

## 7. Specifying a control

A control specification is a description detailed enough for implementers, operators, and testers to interpret in the same way. A good specification typically includes the following elements:

| Element | Content |
|---|---|
| Control ID and name | Stable identifier and concise name |
| Control objective | Control outcome to be achieved |
| Risk linkage | Risk ID, causes, and consequences addressed |
| Control activity | Specific steps or mechanism |
| Control type | Preventive, detective, corrective, recovery, or hybrid |
| Implementation | Manual, automated, or hybrid |
| Scope | Systems, accounts, data, transactions, environments, and exclusions |
| Trigger/frequency | Event-driven, time-based, transaction-based, or change-driven |
| Control owner | Person accountable for design and effectiveness |
| Operator/reviewer | Person executing and person reviewing |
| Input/source | Input data or signals |
| Decision rule | Conditions, rules, and handling thresholds |
| Output/action | Outcome, alert, approval, or action |
| Evidence | Records, logs, reports, tickets, or test results |
| Exception handling | How exceptions are requested, approved, bounded, and closed |
| Failure handling | Actions when the control fails to run or detects a deviation |
| SLA/timeliness | Timeframes for execution and finding remediation |
| Dependencies | Platforms, vendors, inventories, and other controls |
| Metrics | Indicators and evaluation thresholds |
| Review date | Review date and update triggers |

Not every control needs the same level of detail. Automated controls may require specifying logic, configuration, and error handling; manual controls may require operating instructions, sampling criteria, approval evidence, and independence requirements.

## 8. Designing scope and coverage

A control is only effective for what is within scope and actually covered. Design must clearly define the population, applicability conditions, and how omissions are detected.

### Scope questions

- Which systems, environments, and accounts are in scope?
- Does it include privileged accounts, service accounts, emergency accounts, and vendor accounts?
- Does it include data copies, data warehouses, logs, and test environments?
- Which types of transactions or changes require control?
- Are any units, geographic regions, or vendors excluded?
- Which authoritative inventory is used to define the population?
- Who confirms inventory completeness and on what cadence?

### Coverage is not just configuration percentage

For example, a report shows that 98% of accounts have MFA enabled. That figure does not indicate whether the remaining 2% are highest-privilege administrative accounts. If the omitted group carries high impact, 98% coverage may still fail to meet the objective.

Coverage should be analyzed by criticality, account type, environment, and privilege level. Exceptions must have an owner, justification, compensating controls, and an expiration date.

## 9. Designing trigger, frequency, and control timing

Control frequency should match the rate of risk change and the duration the organization can tolerate before detecting or handling a deviation.

Trigger types:

- **Event-driven:** when creating an account, changing privileges, deploying code, or modifying sensitive data.
- **Transaction-based:** for individual transactions, payment orders, or requests exceeding a threshold.
- **Scheduled:** daily, weekly, monthly, or per review cycle.
- **State-driven:** when an indicator crosses a threshold or an underlying control becomes ineffective.
- **Change-driven:** when architecture, vendors, data, or obligations change.

For example, administrative privilege approval must run before granting access; access reviews can run on a schedule; anomalous access alerts need to run near real time; privilege revocation must be triggered when an employee leaves or changes roles.

Frequency should not be chosen solely for the convenience of the operations team. Compare frequency against detection time, potential exploitation time, propagation speed, and service objectives.

## 10. Designing rules, thresholds, and exception handling

A control must define what conditions are considered normal, what conditions trigger alerts, and what conditions must be blocked or escalated.

Example for privilege changes:

- Requests must have an approved ticket or record.
- Requesters must not self-approve their own requests.
- Privileges are granted by role and for a defined duration.
- Emergency access must have a justification, approver, and post-use review.
- Expired privileges must be automatically revoked or generate an alert for handling.
- Every exception must have an owner, compensating controls, and an expiration date.

### Exception handling

The design must specify:

1. Who is allowed to request an exception?
2. What information and evidence must be provided?
3. Who evaluates and who approves?
4. What scope and duration does the exception apply to?
5. What compensating controls are required?
6. Who tracks conditions and expiration dates?
7. What happens when an exception expires or its conditions fail?

Exceptions must not become the default way of operating. If an exception recurs frequently, review the control design, process, or architecture to address the root cause.

## 11. Designing control evidence

Evidence must prove that the control is designed, implemented, and operating across the defined scope. Good evidence must include source, timestamp, scope, responsible party, and traceability.

| Evidence type | Example | What needs to be verified |
|---|---|---|
| Policy/procedure | Access provisioning rules, change process | Version, approval, effective date, and scope |
| System configuration | IAM policy, firewall rule, baseline | Configuration source, extraction time, and target objects |
| Log/audit trail | Login logs, privilege changes, deployments | Completeness, time synchronization, tamper/delete protection |
| Ticket/approval | Change request, transaction approval | Requester, approver, timestamp, and outcome |
| Control report | Access review report, reconciliation result | Population, criteria, exceptions, and deviation handling |
| Test result | Restore test, access test, failover test | Scope, conditions, result, and verifier |
| Training/attestation | Training completion, policy acknowledgment | Target audience, content, timestamp, and completion rate |

### Evidence must match the objective

A screenshot may show a configuration at a single point in time, but it does not prove that the configuration covers all accounts or is maintained. A signed review minute does not prove the reviewer inspected the full list. Evidence must be linked to the population, criteria, and exception handling.

### Protecting evidence

Evidence may contain personal data, system information, or sensitive details. Design must specify:

- Access rights and separation of creator, modifier, and viewer.
- Retention period and deletion method per policy.
- Integrity, timestamps, and traceability.
- Independent storage location when required.
- How sensitive data is masked or minimized in reports.

## 12. Evaluating design adequacy and effectiveness

**Design effectiveness** is the assessment of whether, if the control is implemented and operated as described, it is capable of achieving its objective and treating the risk.

Design reviewers should ask:

- Is the control objective clearly linked to the risk cause or consequence?
- Does the control address the true occurrence path of the scenario?
- Does the scope cover all critical assets and cases?
- Can it be bypassed, disabled, or circumvented using other permissions?
- Are the executor and approver appropriately segregated?
- Are the trigger and frequency fast enough relative to the risk velocity?
- Are rules and thresholds clear, consistent, and non-contradictory?
- Are there mechanisms for handling exceptions and operational failures?
- Can evidence demonstrate operation and results?
- Does the control depend on a single platform or a single person?
- Are there secondary risks or adverse business impacts?

### Scenario-based testing

Walkthroughs or tabletop exercises can be used to test the design:

1. Select a realistic risk scenario.
2. Simulate the triggering condition.
3. Trace whether the control runs within the right scope and timing.
4. Check who receives alerts, who decides, and who acts.
5. Observe what evidence is generated.
6. Simulate control failure or unavailability of dependent platforms.
7. Record gaps and adjust the design.

Walkthroughs help uncover logic flaws before implementation. However, they do not replace actual configuration checks and post-implementation operational testing.

## 13. Distinguishing design effectiveness, implementation, and operating effectiveness

These three aspects must be evaluated separately:

| Aspect | What is checked | Example evidence |
|---|---|---|
| Design effectiveness | Is the design sufficient to achieve the objective if operated properly? | Control specification, risk analysis, walkthrough, design approval |
| Implementation | Has the control been configured or embedded into processes as designed? | Production configuration, published procedure, scope list, deployment record |
| Operating effectiveness | Does the control run accurately, completely, and consistently over time? | Transaction samples, logs, periodic reports, exception tickets, and remediation results |

For example, a procedure requiring quarterly access reviews may be appropriately designed. If the source account list omits service accounts, implementation is incomplete. If owners fail to complete the review on time for three consecutive quarters, operating effectiveness is not met.

## 14. Control design by risk domain

### 14.1. Identity and access

The objective may be that only verified identities with business need and approval are granted appropriate privileges.

Design should consider:

- Authoritative identity source and verification process.
- Role-based authorization and least-privilege principle.
- MFA based on sensitivity level and identity type.
- Time-bound privilege granting and revocation upon role change.
- Segregation of requester, approver, and provisioner.
- Periodic reviews, handling of inactive accounts, and exceptions.
- Logging and alerting for privileged activities.

### 14.2. Change and release management

The objective is that changes are controlled, tested, and traceable.

Design should specify:

- Change request with purpose, scope, and impact assessment.
- Independent approval based on criticality.
- Testing and acceptance criteria before deployment.
- Separation of development privileges and production deployment privileges.
- Version, artifact, and dependency management.
- Rollback plan and post-deployment verification.
- Handling emergency changes and post-execution review.

### 14.3. Data integrity

The objective is that data and transactions are created or modified only according to rules and authority.

Design may include:

- Format, value-range, and business-constraint validation.
- Source authentication, signatures, or message integrity where appropriate.
- Dual approval for sensitive changes.
- Reconciliation between source and receiving systems.
- Independent change logs and version history.
- Mechanisms to detect anomalous modifications, duplicate transactions, or replay.
- Reliable error correction and data recovery procedures.

### 14.4. Availability and recovery

The objective is that services can be maintained or recovered within defined limits.

Design should link to criticality, RTO, RPO, dependencies, and service objectives. Consider redundancy, backups, copy protection, restore testing, failover, operational capacity, and failback conditions.

Creating backups should not be treated as sufficient evidence of recovery capability. It is necessary to test that data can be restored to the required point in time and is not affected by the same incident cause.

### 14.5. Vendors and third parties

The objective is that external services meet security and continuity requirements within the agreed scope.

Design may include:

- Vendor tiering by criticality.
- Due diligence prior to signing and before granting access.
- Security clauses, incident notification, audit rights, and investigation support.
- Control over vendor accounts and remote access.
- Monitoring changes, subcontractors, and data processing locations.
- Periodic assurance assessments and finding remediation.
- Exit plan, data export, and access revocation.

## 15. Choosing manual, automated, or hybrid controls

There is no single best implementation approach for every case. Selection should be based on frequency, volume, complexity, explainability, and degree of judgment required.

| Criterion | Manual | Automated | Hybrid |
|---|---|---|---|
| High volume | Can be labor-intensive | Suitable if data and rules are stable | Automated screening, human handling of exceptions |
| Contextual judgment | More flexible | Difficult if rules cannot be codified | Human decides within clear boundaries |
| Consistency | Dependent on training and guidance | Can be consistent if configured properly | Requires managing both logic and manual decisions |
| Error risk | Operational mistakes or omissions | Logic, configuration, or platform errors | May reduce some errors while increasing dependencies |
| Evidence | Minutes, checklists, approvals | Logs, configurations, machine reports | Must link automated evidence and approvals |
| Scalability | Limited by headcount | Typically scales well | Dependent on exception-handling capacity |

For automated controls, design change management for rules, access rights, failure monitoring, input data validation, and handling when the control system is unavailable. Automation does not eliminate governance needs; it shifts part of the risk to logic, configuration, and the execution platform.

## 16. Shared controls and dependencies

A control can be used by multiple systems, such as IAM, logging, endpoint protection, vulnerability management, or backup. Design must define per-system scope and the risk if the control platform fails.

Questions to consider:

- Does the shared control cover every system and environment?
- Are there unit-specific configurations or exceptions?
- Who is the platform owner and who is responsible for each consuming system?
- Does evidence distinguish scope per system?
- If the shared platform goes down, what fallback control is triggered?
- Can administrative privileges of the control platform be separated from production systems?
- Is there independent testing of critical components?

For example, a centralized logging platform helps detect anomalous activity across multiple systems. If the logging admin account has permission to delete logs for all systems, an identity incident could simultaneously undermine both detection capability and forensic evidence. Design must separate privileges, maintain independent copies, and monitor logging configuration changes.

## 17. Secondary risks created by controls

A control can reduce one risk while creating another. Side effects must be evaluated in the design.

| Control | Potential secondary risk | How to address in design |
|---|---|---|
| Multi-step approval | Slows down urgent work | Provide emergency flow, limits, and post-event review |
| Mandatory MFA | Loss of authenticator can lock out users | Provide controlled identity recovery process |
| Expanded logging | Generates additional sensitive data and storage cost | Data minimization, access restrictions, and retention limits |
| Automatic account lockout | Mistakenly locks critical service accounts | Testing, controlled allowlist, and unlock mechanism |
| Encryption | Key loss can render data unreadable | Key lifecycle management, backup, and recovery testing |
| Network segmentation | Legitimate traffic blocked, impacting services | Flow testing, change management, and error monitoring |
| External security service | Creates vendor dependency | Due diligence, SLA, exit plan, and alternatives |

Secondary risks should be entered into the risk register or design record for assessment and treatment. Never assume a control brings only benefits without side effects.

## 18. Roles and responsibilities in control design

Control design typically requires coordination across multiple roles:

| Role | Responsibility |
|---|---|
| Risk owner | Defines the risk to be treated, objectives, and residual risk level |
| Control owner | Accountable for designing, maintaining, and providing control evidence |
| Control designer/architect | Translates objectives into mechanisms, scope, logic, and technical requirements |
| Process owner | Confirms business process, triggers, exceptions, and operational impact |
| System/asset owner | Confirms assets, architecture, dependencies, and applicability scope |
| Security/risk function | Provides methodology, challenges design, and evaluates suitability |
| Operator | Executes the control according to procedure |
| Reviewer/assurance | Checks design, implementation, or operation with appropriate independence |
| Approver | Approves design, resources, exceptions, and risk acceptance per authority |

### Reference RACI

| Activity | Risk owner | Control owner | Designer/engineering | Security/risk | Approver |
|---|---|---|---|---|---|
| Define control objective | A/R | C | C | C | I |
| Propose options | C | A | R | C | I |
| Specify scope and activity | C | A | R | C | I |
| Review design | C | A | C | R/C | I |
| Approve design and resources | R/propose | C | C | C | A |
| Implement | I | A | R | C | I |
| Test effectiveness | C | C | C | R or independent reviewer | I |
| Assess residual risk | A/R | C | C | C/challenge | I or A per threshold |

RACI must be tailored to organizational structure. For critical controls, the approver should not simultaneously be the sole person self-verifying control effectiveness.

## 19. Metrics for evaluating design and control quality

Metrics should reflect design quality, coverage, operating effectiveness, and deviation-handling capability.

| Metric | Meaning | How to use |
|---|---|---|
| Percentage of critical controls with complete specifications | Completeness of design documentation | Identify controls lacking owner, scope, or evidence |
| Percentage of in-scope assets/accounts covered | Coverage level | Detect omitted critical groups |
| Percentage of controls with assigned owner and reviewer | Clarity of accountability | Reduce reliance on a single individual |
| Percentage of automated controls with failure monitoring | Ability to detect when automated mechanisms fail | Monitor platform and configuration health |
| Percentage of active exceptions | Degree of reliance on exceptions | Review root causes and expiration dates |
| Percentage of findings remediated within SLA | Responsiveness after deviation detection | Identify operational bottlenecks |
| Number of recurring design defects | Design quality and improvement | Perform root-cause analysis |
| Percentage of controls tested on schedule | Assurance discipline | Track testing coverage |
| Verified residual risk reduction | Risk governance outcome | Reconcile against evidence, not just project status |

Do not measure only the number of controls or published documents. A system with many controls can still have gaps if measures fail to cover critical scenarios or rely on the same platform.

## 20. Practical example: control design for cloud administrative accounts

An organization operates a CRM system on the cloud and stores customer data. Risk assessment indicates that some administrative accounts have broad privileges, are accessible from the Internet, and are not reviewed regularly. The scenario is credential compromise, allowing an actor to access production, alter configurations, or exfiltrate data.

### Step 1: Control objectives

- Only verified administrative identities may access.
- Administrative privileges are granted based on need and time limits.
- Sensitive operations are approved and traceable.
- Anomalous activities are detected and handled.
- Privileges can be revoked quickly during incidents or role changes.

### Step 2: Designing control layers

| Layer | Control | Objective |
|---|---|---|
| Preventive | Phishing-resistant MFA and Conditional Access | Reduce likelihood of using compromised credentials |
| Preventive | Just-in-time access and least privilege | Reduce duration and scope of privileged access |
| Preventive | Independent approval for sensitive operations | Reduce privilege abuse and errors |
| Detective | Administrative session logging and anomalous behavior alerts | Detect out-of-pattern access or unusual changes |
| Corrective | Revoke sessions and privileges upon signs of compromise | Limit continued access |
| Recovery | Restore configuration and data from verified sources | Reduce impact when configurations or data are altered |

### Step 3: Specifying a control

**Control ID:** IAM-PRIV-01  
**Name:** Strong authentication for human administrative accounts  
**Objective:** Prevent human administrative accounts from accessing the production tenant unless they satisfy an approved authentication method.  
**Scope:** All human administrative accounts in the production tenant, including internal and vendor accounts.  
**Activity:** Apply Conditional Access policy requiring phishing-resistant MFA; block non-compliant methods; log sign-ins and exceptions.  
**Trigger:** Every sign-in and every new grant or modification of administrative roles.  
**Owner:** IAM control owner.  
**Reviewer:** Security assurance or independently assigned reviewer.  
**Evidence:** Account list from IAM source, policy reports, sign-in logs, exception list, and test results.  
**Exceptions:** Only proposed with technical justification, compensating control, owner, and expiration date; approved per policy.  
**Deviation handling:** Block access or revoke privileges, create ticket, investigate, and notify risk owner.  
**Passing criteria:** All in-scope human accounts comply; all exceptions are recorded, approved, bounded, and reviewed on schedule.

### Step 4: Reviewing the design

The review team verifies whether the account inventory includes vendor accounts and administrative accounts across subscriptions; checks whether policies can be bypassed via local accounts; reviews the recovery process when a user loses their authentication device; and checks whether logs are stored independently from production administrative privileges.

### Step 5: Checking implementation and operation

After deployment, the team checks tenant configuration, samples accounts, and tests sign-ins across allowed and blocked cases. In subsequent periods, the team reviews new accounts, exceptions, alerts, and deviation-handling times. Only when evidence demonstrates that scope and operation meet objectives does the organization re-evaluate residual risk.

## 21. Control specification template

The following template can be used when designing a new control or improving an existing one:

| Field | Content to record |
|---|---|
| Control ID/name | Control identifier and name |
| Linked risk(s) | Risk IDs and scenarios addressed |
| Control objective | Outcome to be achieved |
| Risk mechanism | Cause/occurrence path/consequence impacted by the control |
| Control type | Preventive, detective, corrective, recovery, or hybrid |
| Implementation type | Manual, automated, or hybrid |
| Scope | Assets, systems, data, accounts, environments, and transaction types |
| Activity/logic | Steps, rules, thresholds, and decisions |
| Trigger/frequency | Trigger condition and cadence |
| Owner/operator/reviewer | Owner, executor, and reviewer |
| Inputs/outputs | Input data and output results |
| Evidence | Evidence, source, storage location, and retention period |
| Exception process | Conditions, approvals, compensating controls, and expiration date |
| Failure response | Action when the control fails to run or fails to pass |
| Dependencies | Systems, data, vendors, and dependent controls |
| Metrics/thresholds | Indicators, thresholds, and SLAs |
| Design review | Reviewer, date, and result |
| Implementation/operation test | Implementation and operation testing plan |
| Review trigger | Changes or events requiring re-evaluation |

## 22. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Starting from tools instead of risk scenarios | Tool may fail to address the primary cause or consequence | Define risk scenario and control objective first |
| Overly generic control objectives | Cannot be tested or accepted | Describe specific outcome, scope, and passing criteria |
| Not defining the population | Some accounts, systems, or transactions are omitted | Use an owned authoritative inventory and verify completeness |
| Preventive controls only | Failures go undetected when prevention fails | Add appropriate detective, response, and recovery controls |
| Same person requesting and approving | Increases fraud and error risk | Design segregation of duties and independent checks |
| Not designing exceptions | Exceptions become a control bypass path | Establish process, owner, compensating controls, and expiration |
| Treating logs as sufficient evidence | Logs may be incomplete, altered, or unacted upon | Protect logs, verify scope, and link alerts to actions |
| Automating without failure monitoring | Control can stop running without anyone knowing | Monitor health, alert, and handle platform failures |
| Designing without analyzing dependencies | A single platform failure causes multiple controls to fail | Map dependencies and fallback options |
| Closing the project as concluding control effectiveness | Lacks operational evidence over time | Separate design, implementation, and operating effectiveness |
| Ignoring secondary risks | Control creates disruptions or new single points | Assess side effects before and after deployment |
| Not updating when architecture changes | Control no longer fits the scope | Tie design reviews to change management |

## Self-check

Before approving a control design, ask yourself:

- Are the risk scenario and control objective clearly linked?
- Does the control affect likelihood, impact, or both?
- Are the control type and implementation approach suited to the context?
- Does the scope cover critical assets, environments, accounts, and dependencies?
- Are triggers, frequencies, thresholds, and SLAs clear enough?
- Are requester, approver, executor, and reviewer appropriately segregated?
- Are exceptions, control failures, and emergency situations handled?
- Can evidence demonstrate scope, timing, and results?
- Does the shared control have dependencies or single points of failure?
- Have secondary risks and business impacts been evaluated?
- Are there ways to test design effectiveness, implementation, and operating effectiveness?
- Have owner, metrics, and re-review triggers been defined?

If answers are missing, explicitly document gaps and the person responsible for completing them. A good control design must be explainable, implementable, operable, testable, and adjustable as context changes.

## Conclusion

Control design is the process of turning risk scenarios into control objectives and mechanisms that can be implemented, operated, and verified. Design must be grounded in risk causes and consequences, criticality, appetite, obligations, architecture, and operational capability. It must clearly specify control type, scope, triggers, frequency, owner, rules, exceptions, evidence, and failure handling.

Organizations need to separate design effectiveness from actual implementation and operation; combine preventive, detective, corrective, and recovery layers; account for shared controls, dependencies, and secondary risks; and verify effectiveness with appropriate evidence. When design is linked to the risk register and reviewed upon change, controls become an accountable part of the information security risk governance system.
