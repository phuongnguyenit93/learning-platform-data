# Linking Risks to Controls

## 1. Why Link Risks to Controls?

A **risk register** documents risk scenarios, assessment ratings, accountable owners, treatment decisions, and monitoring statuses. A **control** is a policy, procedure, technical configuration, or activity designed to prevent an event, detect indicators, limit consequences, or support recovery.

Linking risks to controls means explicitly recording which measures act on which risks, at which point in the scenario they operate, who owns each measure, what its implementation status is, and what evidence proves it works. This linkage answers critical questions: what controls currently govern the risk, what gaps remain, whether controls are actually effective, and on what basis residual risk is determined.

For example, the risk “employee account compromised leading to customer record exposure” can link to multiple controls: MFA reduces unauthorized login likelihood; least-privilege access limits data scope; anomalous login alerts aid detection; and incident response and session revocation procedures limit consequences. Conversely, one control can support multiple risks: MFA can apply to employee, administrator, and vendor account compromise risks.

In the **SECURITY_GOVERNANCE_RISK** module, risk-to-control linkage bridges risk assessment, treatment planning, control operations, and residual risk monitoring. Records should help managers see the basis for decisions, implementers understand responsibilities, and auditors trace from scenarios to controls and evidence.

## 2. Distinguishing Risk, Control, and Control Objective

These three concepts are related yet non-interchangeable:

| Concept | Meaning | Example |
|---|---|---|
| Risk | Uncertain situation that could affect objectives | Attacker compromises an employee account and downloads customer data |
| Control objective | Outcome the organization seeks to achieve to manage risk | Only authorized individuals can access customer data |
| Control | Specific measure designed to achieve a control objective | MFA, access reviews, access approvals, and log monitoring |

A statement like “protect customer data” is typically a broad objective or requirement—not a sufficiently concrete control description. To enter the control catalog, specify what activity is performed, who performs it, frequency, scope, trigger conditions, and output evidence.

For example, a control can be written as: “The identity management team reviews access privileges to the customer data warehouse quarterly; unneeded permissions are revoked within the prescribed SLA; review outcomes and exception approvals are retained in the access management system.” This is far more concrete than “periodic access review” because it specifies actor, target, frequency, action, and evidence.

## 3. Relationship Model Between Risks and Controls

In practice, the relationship is **many-to-many**:

- One risk may require multiple controls to address different causes, attack paths, and consequences.
- One control may help reduce multiple risks sharing a mechanism or asset.
- One control may address only part of a scenario rather than covering the entire risk.
- One risk may still retain control gaps even when linked to multiple controls.

Therefore, do not just type a plain text string like `controls: MFA, logging, backup` and treat the risk as controlled. Maintain a dedicated control inventory and explicit risk-control link records stating the link purpose, coverage scope, implementation status, and effectiveness evaluation.

### 3.1. Linking by Cause, Event, and Consequence

A practical approach is mapping each control to its position along the risk scenario:

| Position in Scenario | Role of Control | Example |
|---|---|---|
| Cause or enabling condition | Reduces likelihood of the condition forming | Patching, secure configuration, phishing awareness training |
| Before the event | Prevents harmful actions from occurring | MFA, least privilege, network segmentation, transaction approval |
| During or after the event | Detects activity and limits dwell time | SIEM, anomalous behavior alerts, access monitoring |
| Consequence | Limits damage and supports recovery | System isolation, backups, recovery plans, incident notification |

Example for a phishing-to-data-exposure scenario:

1. Email filtering and user training reduce the likelihood that malicious emails reach users or succeed.
2. MFA reduces the likelihood that stolen credentials yield a successful login.
3. Least privilege limits the number of records a compromised account can access.
4. Bulk-download alerts support early detection.
5. Response procedures enable account locking, session revocation, investigation, and consequence handling.

Measures reinforce one another. Never conclude a single control suffices if other pathways remain capable of producing the same consequence.

### 3.2. Relationship Diagram

```mermaid
flowchart LR
    R[Risk: Account takeover and data exposure] --> C1[Preventive: MFA and email filtering]
    R --> C2[Preventive: Least privilege]
    R --> C3[Detective: Anomalous access alerts]
    R --> C4[Corrective: Session revocation and response]
    C1 --> E1[Authentication and configuration evidence]
    C2 --> E2[Entitlement matrix and review records]
    C3 --> E3[Logs and alert records]
    C4 --> E4[Drill and incident handling records]
    E1 --> A[Assess design, implementation, and effectiveness]
    E2 --> A
    E3 --> A
    E4 --> A
    A --> RR[Reassess risk and residual risk]
```

The diagram depicts governance relationships. Evidence must be verified for scope, currency, and authenticity; merely having a link or document title does not prove a control operates effectively.

## 4. Classifying Controls for Accurate Linking

Controls can be classified in several ways. Organizations should adopt a consistent scheme simple enough for users to apply and detailed enough for coverage analysis.

### 4.1. By Function

| Control Type | Purpose | Example |
|---|---|---|
| Preventive | Stops causes or harmful actions | MFA, authorization, hardening, change approval |
| Detective | Identifies events or anomalous signs | SIEM, IDS, log reviews, DLP alerts |
| Corrective | Fixes conditions or handles detected deviations | Privilege revocation, patching, misconfiguration remediation |
| Recovery | Restores operations to an acceptable state | Backup restoration, failover, business continuity plans |
| Deterrent | Reduces motivation or intent to violate | Disciplinary policies, monitored-use banners, accountability agreements |
| Compensating | Temporarily replaces or supplements when primary control cannot deploy | Enhanced manual monitoring while awaiting MFA integration |

One control may serve multiple functions depending on deployment. For instance, logging primarily aids detection and investigation; if logs are unmonitored or lack response procedures, actual detective value may be minimal.

### 4.2. By Implementation Nature

- **Administrative:** policies, procedures, role assignments, training, and approvals.
- **Technical:** system configurations, software, security appliances, encryption, authentication, and automated monitoring.
- **Physical:** door locks, facility access controls, cameras, and hardware/area protection.

This classification reveals dependencies. A technical control may rely on a change management process; an administrative procedure may require system audit trails to prove execution.

## 5. Designing a Control Catalog

A **control catalog** (or control library / control inventory) is the authoritative repository of standardized descriptions for existing or planned controls. Each control needs a stable ID so it can be referenced across multiple risks, treatment plans, and evidence sets.

Common fields include:

| Field | Content |
|---|---|
| Control ID | Unique code that stays fixed when only the title or wording changes |
| Control name | Short, clear, action-oriented title |
| Control objective | Intended outcome |
| Activity description | Who does what, to which target, when, and how |
| Type and function | Administrative/Technical/Physical; Preventive/Detective/Corrective/Recovery |
| Scope | Covered systems, data, units, environments, or vendors |
| Control owner | Individual or role accountable for design and operation |
| Frequency | Continuous, event-driven, daily, monthly, quarterly, or other schedule |
| Status | Planned, implemented, operating, suspended, or retired per internal rules |
| Evidence | Source, document type, logs, reports, or test results |
| Dependencies | Systems, processes, staff, or vendors needed for the control to function |
| Review date | Scheduled reassessment of description and effectiveness |

### 5.1. Writing Verifiable Control Descriptions

A control description must be concrete enough for an independent party to verify whether the activity occurs. A helpful template:

> **[Responsible role]** performs **[control activity]** on **[asset/scope]** at **[frequency or trigger]**, using **[tool/process]**; results are **[reviewed/approved]** and stored in **[evidence source]**.

Example: “The identity management team reviews privileged accounts on production systems monthly against HR rosters and business justifications; system owners approve retained privileges; invalid access is revoked and evidence is stored in the access management platform.”

Avoid vague phrases such as “ensure security,” “check regularly,” or “monitored.” These fail to specify activity, cadence, scope, or evidence.

### 5.2. Identifiers and Version Management

Control IDs should be stable, unique, and independent of display names. When a description changes substantially, retain version history, effective date, approver, and linked risks. If a control is superseded or retired, apply the appropriate status and preserve historical links so past assessments remain traceable.

## 6. Creating Risk–Control Link Records

Because risks and controls have a many-to-many relationship, maintain a dedicated junction/link table. Each row represents one link between a specific risk and control within a defined scope.

Key fields include:

- `risk_id` and `control_id`: identify the two linked objects.
- `relationship_purpose`: reason for linking—e.g., reduce likelihood, reduce impact, or improve detection.
- `scenario_step`: step in the scenario affected by the control.
- `coverage`: portion of assets, systems, users, or processes covered.
- `implementation_status`: actual deployment status within this scope.
- `design_assessment`: whether the design suits the risk.
- `operating_effectiveness`: whether the control operates properly and consistently.
- `evidence_refs`: references to concrete evidence.
- `limitations`: remaining exceptions, gaps, and constraints.
- `control_owner` and `last_assessed`: responsible person and assessment date.

Do not rely on one status field to represent everything. “Implemented” only indicates deployment by some definition; it does not prove full coverage or effectiveness. Separate implementation status, design assessment, operating effectiveness, and evidence quality.

## 7. Evaluating Control Coverage

A link is meaningful only to the extent the control actually covers the risk scope assigned to it. Coverage can be evaluated along these dimensions:

1. **Assets:** does the control apply to all in-scope assets or only a subset?
2. **Users and identities:** are employee, vendor, service, and emergency accounts covered?
3. **Environments:** do production, development, cloud, on-premises, and endpoints share the same coverage?
4. **Time:** does the control operate 24/7 or only during business hours or specific inspection windows?
5. **Data and transaction types:** are sensitive data and critical operations appropriately protected?
6. **Exceptions:** are any accounts, systems, or processes exempted; who approved them and when do they expire?

For example, MFA is enabled for corporate employees but not for service accounts or vendor accounts. If the risk scenario encompasses all three identity types, the control provides only partial coverage. The risk register must document that gap instead of marking the control “fully covered.”

### 7.1. Illustrative Coverage Levels

| Level | Description |
|---|---|
| Full | Control covers the entire defined scope, exceptions are governed per policy, and evidence exists |
| Partial | Only a subset of assets, users, environments, or timeframes is covered |
| None | No suitable control is deployed for the risk portion under review |
| Unverified | Insufficient information to confirm deployment scope or results |
| Not applicable | Documented rationale shows the control is irrelevant to this scenario or scope |

“Unverified” does not mean “no risk” or “covered.” Record the verifier, missing information, and completion deadline.

## 8. Assessing Design and Operating Effectiveness

When linking a control to a risk, evaluate at least three layers:

- **Design effectiveness:** if executed properly, does the control address the relevant cause or consequence? Are scope, frequency, and accountability suitable?
- **Implementation:** has the control been configured, issued, or placed into operation across the committed scope?
- **Operating effectiveness:** is the control executed consistently, per procedure, on time, with exceptions properly handled?

A well-designed control not yet deployed does not reduce current risk. A deployed control frequently bypassed also cannot be considered effective. Assessments must rest on evidence suited to the control type and evaluation period.

### 8.1. Control Evidence

Examples of evidence include:

- MFA policy configurations, coverage reports, and authentication logs.
- Entitlement lists, approval requests, review minutes, and revocation logs.
- Alert rules, detected events, triage records, and response times.
- Vulnerability scan reports, patching records, and retest results.
- Recovery drill outcomes, actual recovery times, and post-recovery data validation.
- Training records, test scores, completion rates, and simulation results.
- Contract clauses, vendor reports, independent assessments, and finding remediation logs.

Every piece of evidence needs a source, timestamp, scope, confirmer, and traceability. A point-in-time configuration screenshot does not prove continuous operation. A signed policy does not prove staff follow the procedure.

### 8.2. Sample and Periodic Testing

For recurring controls, sample execution instances across the period. Sample size should reflect frequency, materiality, and risk. For daily controls, checking one day may be unrepresentative; for event-driven controls, define design checks and simulations if no real event occurred during the review window.

When exceptions surface, determine root cause, scope, duration, potential impact on risk, and remediation. Never discard a failed sample merely because it appears rare.

## 9. Evaluating a Control's Contribution to Risk Level

Controls can reduce likelihood, reduce impact, or improve detection and recovery. When assessing post-control risk, articulate each control's actual contribution and avoid double-counting.

Examples:

- MFA reduces the likelihood of account takeover via compromised passwords.
- Least privilege reduces the scope of accessible data if an account is compromised.
- Anomaly alerting shortens detection dwell time.
- Tested backups reduce recovery time after data destruction.

Do not mechanically subtract fixed points per control. Consider design quality, coverage, operating effectiveness, remaining risk pathways, and inter-control dependencies. Multiple controls may rely on a single identity provider; if that provider fails, multiple controls can degrade simultaneously.

### 9.1. Inherent Risk and Residual Risk

**Inherent risk** is the risk level before factoring in relevant controls. **Current risk** reflects the posture under currently operating controls. **Residual risk** is the remaining risk after treatment measures are deployed or following an acceptance decision.

The risk register must clarify which risk state is recorded. If a control is only planned, never use its expected effect to lower current risk. Only after controls are deployed and verified does the risk owner have grounds to reassess. If coverage is partial, the uncovered scope must still be reflected in residual risk.

### 9.2. Avoiding Double-Counting Effectiveness

Suppose both MFA and a privileged access management system address unauthorized login risks. If both depend on the same authentication source, do not assume they deliver two fully independent reductions. Analyze dependencies, common-cause failure modes, and how the controls interact.

## 10. Identifying Control Gaps

A **control gap** is a portion of a risk's cause, pathway, or consequence not adequately controlled. Gaps arise when:

- No suitable control exists for a major cause.
- A control covers only part of assets, users, or environments.
- A control is designed but not deployed.
- A control is deployed but not operated at the required cadence.
- Evidence is insufficient to confirm effectiveness.
- Exceptions linger or lack proper approval.
- A control depends on a system or vendor carrying its own risk.
- A detective control generates alerts without responders or an incident process.

When a gap is identified, document its severity, affected risk portion, remediation action, assignee, and deadline. Create a new treatment action or link to an open plan. If the gap pushes risk above appetite, escalate per workflow.

## 11. Workflow for Linking Risks to Controls

An eight-step workflow may be used:

### Step 1. Select a Specific Risk Scenario

Confirm Risk ID, scope, cause, event, consequence, and rating. Do not link controls to an overly broad label like “technology risk” before defining the scenario being managed.

### Step 2. Define Control Objectives

Specify the desired outcome at each scenario point: prevent access, restrict privileges, detect anomalies, limit damage, or restore operations.

### Step 3. Identify Existing or Planned Controls

Search the standard control catalog, interview control owners, and inspect systems or procedures. Distinguish operating controls from planned controls, compensating controls, and unapproved measures.

### Step 4. Create the Risk–Control Link

Record both IDs, link purpose, affected scenario step, coverage scope, implementation status, and limitations. One risk may have multiple links; one control may link to multiple risks.

### Step 5. Confirm Owners and Evidence

The risk owner confirms the link's relevance to the scenario. The control owner confirms description, scope, and operating status. Attach evidence references so reviewers can verify.

### Step 6. Assess Design and Effectiveness

Check whether the control is suitably designed, fully deployed, and operating effectively. Record test method, evaluation period, sample selected, findings, and confidence level.

### Step 7. Identify Control Gaps and Actions

Document uncovered risk scope or failing controls. Select supplemental measures, assignees, deadlines, and acceptance criteria.

### Step 8. Reassess Risk and Maintain Links

When new evidence or significant changes arrive, reassess current and residual risk. Review links whenever systems, processes, vendors, control owners, or control statuses change.

```mermaid
flowchart TD
    A[Select risk scenario] --> B[Define control objective]
    B --> C[Identify existing and planned controls]
    C --> D[Create risk-control link]
    D --> E[Confirm owners and evidence]
    E --> F[Assess design, scope, and operation]
    F --> G{Coverage and effectiveness satisfactory?}
    G -- No --> H[Record control gap and treatment action]
    H --> I[Implement and verify]
    I --> F
    G -- Yes --> J[Reassess current/residual risk]
    J --> K[Monitor and review upon change]
```

## 12. Real-World Example: Linking Risks to Controls for Customer Data

### 12.1. Risk Scenario

An enterprise stores customer records on a cloud platform. Customer support staff can query and export data to handle requests. The scenario is recorded as:

> Attackers send phishing emails and steal employee credentials. Because some accounts lack MFA and export privileges are broad, attackers could access the platform, download customer records, and expose personal information—leading to investigation costs, regulatory/remediation obligations, complaints, and loss of trust.

Assume the risk owner rates current risk as High on the internal scale. This is illustrative only; actual ratings must rely on evidence and approved methodology.

### 12.2. Relevant Control Catalog Entries

| Control ID | Control | Function | Control Owner |
|---|---|---|---|
| CTL-IAM-01 | Enforce MFA for platform access accounts | Preventive | Identity Management Team |
| CTL-IAM-02 | Review and restrict role-based data export privileges | Preventive | Application Owner |
| CTL-SEC-03 | Alert on anomalous logins and bulk data downloads exceeding thresholds | Detective | Information Security Monitoring Team |
| CTL-IR-04 | Procedure to lock accounts, revoke sessions, and investigate suspicious access | Corrective | Incident Response Team |
| CTL-BC-05 | Scheduled data backup and recovery testing | Recovery | Data Operations Team |

### 12.3. Risk–Control Link Table

| Risk ID | Control ID | Link Purpose | Illustrative Scope | Initial Assessment |
|---|---|---|---|---|
| RSK-CUST-01 | CTL-IAM-01 | Reduce likelihood of login via stolen credentials | Employees and admin accounts; exceptions remain | Partial coverage, exceptions need checking |
| RSK-CUST-01 | CTL-IAM-02 | Reduce scope of exportable data | Customer support team | Deployed, actual privileges need verification |
| RSK-CUST-01 | CTL-SEC-03 | Detect anomalous logins and bulk downloads | Accounts sending logs to SIEM | Coverage across all accounts unconfirmed |
| RSK-CUST-01 | CTL-IR-04 | Limit dwell time and handle incidents | Data incident response process | Process exists, drill testing needed |
| RSK-CUST-01 | CTL-BC-05 | Support data recovery after destruction | Customer database | Supports availability/integrity; does not prevent data leakage |

The table illustrates that not every control addresses the same consequence. Backups support recovery after deletion or encryption, but cannot prevent authorized users from exfiltrating data. If linking backups to a leakage scenario, document the limitation and do not credit it as reducing disclosure likelihood.

### 12.4. Identifying Gaps and Supplemental Plans

Upon review, the organization discovers that several service and support accounts are missing from MFA reports, export privileges were not reviewed in the latest cycle, and download alerts lack tailored thresholds per user group. Gaps translate into actions:

1. Compile a complete inventory of human and machine identities, identifying MFA exceptions and approvers.
2. Enable MFA or suitable equivalent authentication for uncovered accounts.
3. Review export privileges, revoke unneeded access, and retain approval minutes.
4. Tune alerts to user behavior and data sensitivity; test alert-handling workflows.
5. Run drills on locking accounts and revoking sessions upon signs of takeover.

The risk owner oversees the overall risk; control owners confirm deployment and evidence. After completing actions, verify scope and effectiveness before reassessing risk.

## 13. Risk–Control Data Model Sample

Risk catalogs, control catalogs, and link tables can be managed as three distinct entities. The YAML sample below illustrates structure and relationships; it does not represent approved assessment data.

```yaml
risk:
  risk_id: RSK-CUST-01
  title: Employee account takeover and customer data exposure
  scenario: >-
    Attackers compromise employee credentials, access the platform, and export
    customer data due to incomplete MFA or privilege boundaries.
  current_rating: High
  risk_owner: Customer service owner

controls:
  - control_id: CTL-IAM-01
    name: MFA for platform access accounts
    objective: Prevent logins relying solely on compromised passwords
    function: Preventive
    owner: Identity management team
    frequency: Continuous
    status: Operating
  - control_id: CTL-IAM-02
    name: Data export privilege review
    objective: Restrict data accessible and exportable by accounts
    function: Preventive
    owner: Application owner
    frequency: Quarterly and upon role change
    status: Operating
  - control_id: CTL-SEC-03
    name: Anomalous login and data export alerting
    objective: Detect behaviors indicating account takeover
    function: Detective
    owner: Information security monitoring team
    frequency: Continuous
    status: Implemented

risk_control_links:
  - link_id: LNK-001
    risk_id: RSK-CUST-01
    control_id: CTL-IAM-01
    relationship_purpose: Reduce unauthorized login likelihood
    scenario_step: Login with compromised credentials
    coverage: Partial; exception accounts require verification
    design_assessment: Suitable for risk pathway
    operating_effectiveness: Not yet fully verified
    evidence_refs:
      - MFA coverage report
      - Authentication logs
    limitations:
      - Missing evidence for all service accounts
    last_assessed: 2026-12-03
  - link_id: LNK-002
    risk_id: RSK-CUST-01
    control_id: CTL-IAM-02
    relationship_purpose: Reduce scope of exportable data
    scenario_step: Customer record access and export
    coverage: Customer support team
    design_assessment: Suitable
    operating_effectiveness: Need to check latest review sample
    evidence_refs:
      - Entitlement matrix
      - Access review minutes
    limitations:
      - Privileges of all support groups unconfirmed
    last_assessed: 2026-12-03

control_gaps:
  - gap_id: GAP-001
    risk_id: RSK-CUST-01
    description: Service accounts lack evidence of MFA coverage
    severity: High
    action_owner: Identity management team
    due_date: 2026-12-20
    status: Planned

residual_risk:
  rating: Pending reassessment
  rationale: Awaiting verification of control coverage and effectiveness
  approval: Not approved
```

In production systems, fields such as `status`, `function`, `coverage`, and `design_assessment` must use standardized value enumerations. Dates, names, evidence IDs, and statuses here are purely illustrative. Avoid copying them as real conclusions without inspection.

## 14. Reporting Control Coverage and Posture

The risk register can aggregate metrics helping leadership spot risks lacking controls or relying on weak controls. Useful metrics include:

- Count of risks with no linked controls.
- Count of risks with only partial coverage.
- Count of risks with critical controls not yet deployed.
- Count of controls lacking a control owner.
- Count of controls overdue for assessment or missing evidence.
- Percentage of controls with suitable design but ineffective operation.
- Count of control gaps past remediation deadline.
- Count of risks with residual risk above appetite despite linked controls.
- Count of exceptions lacking expiration dates or approvals.

When reporting percentages, state denominators and scope clearly. For example, “90% of risks have linked controls” does not mean 90% are effectively controlled—a risk might link only to undeployed controls. Separate link counts, coverage levels, deployment statuses, and operating effectiveness in reporting.

## 15. Maintaining Links Through Change

Risk–control links must be reviewed whenever:

- Scenarios, assets, processes, or criticality change.
- Systems are upgraded, migrated, or re-architected.
- Controls are modified, replaced, suspended, or retired.
- Control owners, vendors, or operating procedures change.
- Incidents, audit findings, or test results indicate control ineffectiveness.
- New exceptions arise or account, data, and user scopes expand.
- Treatment plans complete or control objectives shift.

When a control is retired, identify dependent risks and check for replacement measures. Do not delete legacy links if they underpinned prior assessments; retain history, effective end date, and change reason. When a new control replaces an old one, create a new link and record the transition date.

## 16. Common Mistakes When Linking Risks to Controls

| Mistake | Consequence | How to Improve |
|---|---|---|
| Typing only control names on the risk | Unclear which part of the scenario is mitigated | Record purpose, affected step, and coverage scope |
| Assuming one control covers every risk | Unaddressed pathways and consequences are missed | Assess each risk–control link individually |
| Treating a link as proof of effectiveness | Current risk is underestimated | Verify design, deployment, operation, and evidence |
| Blurring risk owner and control owner | Risk management and control operation accountabilities collide | Record separate roles and clear points of contact |
| Using vague control descriptions | Impossible to verify actual execution | Specify actor, action, scope, frequency, and output |
| Ignoring exceptions and uncovered scope | Risk is under-rated | Record coverage, exceptions, approvers, and expirations |
| Mixing detective and preventive controls | Misunderstands impact on likelihood vs. impact | Classify by function and scenario position |
| Double-counting dependent controls | Residual risk is artificially pushed too low | Analyze dependencies and common-cause failures |
| Failing to update when controls go offline | Register no longer reflects reality | Trigger immediate review and reassessment on change |
| Reporting link rate as effective control rate | Leadership misreads protection posture | Report links, coverage, deployment, and effectiveness separately |

## 17. Practice Exercise

An online booking provider logs a risk of unauthorized access to customer data via APIs. The risk scenario states an actor could exploit an unthrottled API endpoint using a service account with broad read privileges to retrieve excessive data. Current measures include: WAF, API logging, SIEM alerts, annual access reviews, and an incident response process. However, operations has not verified whether the WAF covers every API; logs from some services do not reach the SIEM; and the last access review occurred 14 months ago.

Complete the following:

1. Write control objectives for the scenario.
2. Link each control to the cause, event, or consequence it addresses.
3. Classify each control as preventive, detective, corrective, or recovery.
4. Assess coverage, implementation status, and required evidence.
5. Identify at least three control gaps and propose action owners.
6. Explain why having a WAF and SIEM does not suffice to conclude the risk is effectively controlled.
7. Describe how to reassess residual risk once gaps are remediated.

**Analysis hints:** A WAF may block certain malicious requests, but requires verifying all APIs are in scope with suitable rules. API logs and SIEM aid detection, yet unmonitored services create blind spots. Annual access reviews may be too slow for rapidly changing service accounts; current entitlements and review timing need verification. Response workflows work only if on-call responders receive alerts, hold authority to revoke credentials, and run drills. Gaps include missing API inventory, missing log ingestion on some services, overdue access reviews, and unverified alert-handling capacity. Action owners could include the API team, SIEM team, application owners, and IAM team. After remediation, verify scope, test WAF rules, confirm log ingestion, conduct access reviews, and run response drills; the risk owner then reassesses likelihood and impact from evidence and escalates for approval if needed.

## 18. Risk–Control Linkage Review Checklist

- [ ] Risk scenario has clear ID, scope, cause, event, and consequence.
- [ ] Control objectives align with risk management goals.
- [ ] Every control has a stable ID and verifiable description.
- [ ] Risk–control links specify purpose and affected scenario step.
- [ ] Coverage scope, exceptions, and limitations are documented.
- [ ] Implementation status is separated from operating effectiveness.
- [ ] Risk owner and control owner are designated separately.
- [ ] Evidence includes source, timestamp, scope, and confirmer.
- [ ] Control gaps have actions, owners, deadlines, and completion criteria.
- [ ] Control impact on likelihood or impact is explicitly explained.
- [ ] Dependent controls are not double-counted.
- [ ] Residual risk is reassessed based on deployed and verified controls.
- [ ] Links are reviewed when risks, controls, assets, or vendors change.
- [ ] Reporting separates link count, coverage, status, and effectiveness.

## 19. Conclusion

Linking risks to controls enables an organization to prove which concrete measures govern each risk, which parts of a scenario they cover, and what gaps remain. Risk–control relationships must be managed explicitly with IDs, purpose, scope, owners, statuses, and evidence. Assessments must distinguish design, deployment, and operating effectiveness; only verified evidence justifies adjusting current and residual risk levels. When linkage is maintained across the lifecycle of both risks and controls, the risk register becomes a reliable tool for decision-making, treatment coordination, and executive or audit accountability.
