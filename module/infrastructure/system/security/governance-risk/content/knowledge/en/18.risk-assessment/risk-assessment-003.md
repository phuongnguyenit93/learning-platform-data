# Assessing Existing Controls

When assessing an information security risk, an organization must determine which measures are already applied to prevent an event from occurring, detect an event, or reduce consequences. However, a control appearing in a policy, having a configuration in a system, or being listed in an inventory is not enough to conclude that the risk is controlled. A control may be improperly designed, deployed across only part of the scope, operated inconsistently, or fail to produce reliable evidence.

**Assessment of existing controls** is the process of identifying, reviewing, and testing existing controls to understand whether they are suitable for the risk scenario, how widely they have been implemented, and how effectively they operate. Results help the organization determine current risk levels, gaps needing remediation, and residual risk levels after accounting for controls that are actually effective.

Within the **SECURITY_GOVERNANCE_RISK** module, control assessment bridges risk scenario identification and response decisions. Assessments must link to assets, objectives, risk owners, risk appetite, and evidence. Conclusions must be clear enough for authorized individuals to decide whether to maintain, improve, supplement, or replace controls.

## 1. Why assess existing controls?

A risk scenario may already have multiple layers of control. For example, an organization protects administrative accounts with multi-factor authentication (MFA), least privilege, session management, logging, and periodic access reviews. Each measure acts on part of the scenario. If one merely notes "MFA is enabled," the organization does not yet know whether MFA applies to all administrative accounts, whether weak methods are permitted, whether users can bypass the policy, and whether activity is monitored.

Control assessment helps answer the questions:

- Which controls are currently used to address a specific risk scenario?
- Do the controls have goals and designs suited to the causes, events, or consequences that need addressing?
- Have the controls been deployed across the entire scope needing protection?
- Are the controls executed accurately, completely, and continuously during the assessment period?
- What evidence proves the controls are operating?
- Are there dependencies, limitations, or weaknesses that reduce control effectiveness?
- If a control fails, does the organization have other protective layers to detect, contain spread, or recover?
- Is the residual risk level within risk appetite and acceptance thresholds?

Assessment results support resource prioritization. One control may exist yet lack sufficient strength; another may be well designed yet require no further investment if the scenario has low impact and the risk is already within limits. Decisions must rest on scenarios, evidence, and agreed risk criteria.

## 2. What is a control and what types exist?

A **control** is a measure that maintains or modifies risk. Controls can be policies, procedures, responsibilities, human activities, technical configurations, technologies, or a combination of factors. A control has a clear objective and must be designed, implemented, operated, and monitored.

### Classification by intended effect

| Control Type | Purpose | Examples |
|---|---|---|
| Preventive | Reduce the likelihood of an event occurring | MFA, least privilege, network segmentation, pre-change approval |
| Detective | Recognize an event or deviation that has occurred or is occurring | Anomalous login alerts, log review, transaction reconciliation |
| Corrective | Reduce consequences or restore state to an appropriate level | Account revocation, patching, backup restoration, configuration fixes |
| Directive | Guide behavior and required compliance | Policies, standards, procedures, mandatory training |
| Compensating | Reduce risk when primary controls cannot yet be applied or lack sufficient effectiveness | Enhanced monitoring, temporary access restrictions, dual approval |

A control may belong to multiple groups depending on its objective. For example, an access review procedure is both detective—because it uncovers inappropriate permissions—and corrective when permissions are revoked. Classification should follow the primary objective in the scenario under assessment.

### Classification by mode of operation

- **Manual:** a human executes a step according to a procedure, such as a data owner approving an access request.
- **Automated:** a system executes according to configured rules, such as locking an account after a defined number of failed login attempts.
- **Hybrid (IT-dependent manual):** a system collects or proposes, and a human reviews and decides, such as a tool detecting anomalous permissions and an owner confirming revocation.

Automated controls are not automatically more effective than manual controls. Configuration quality, input data, rule-change permissions, exception handling, and system monitoring must all be evaluated. Manual controls may suit decisions requiring context awareness, yet are easily missed if assignment, deadlines, and evidence are lacking.

## 3. Three dimensions to assess: design, implementation, and operation

Control assessment must separate three questions. A control may be properly designed yet unimplemented; implemented yet operated inconsistently; or operating yet failing to address the right risk.

### Design effectiveness

Design assessment examines whether the control, if executed as described, can prevent, detect, or reduce risk to the expected level.

Questions to examine:

- Does the control objective link directly to causes, events, or consequences in the scenario?
- Does the control have sufficient scope, frequency, and accuracy?
- Do executors have the right role, competence, and authority?
- Are segregation of duties or independent approvals present when needed?
- Have exception conditions, emergency cases, and failure situations been addressed?
- Does the control depend on other data, systems, or controls?
- If the control fails, is there a subsequent detection or impact-reduction mechanism?

For example, a policy requires approval for sensitive access permissions but does not specify who holds authority or which attributes must be reviewed. This design is not clear enough to ensure permissions are granted appropriately. Sending a confirmation email does not close the gap if the recipient lacks accountability or lacks the information to judge.

### Implementation level

Implementation assessment determines whether the control has been put into practice and covers the proper scope. One can check:

- Have policies and procedures been approved, communicated, and applied?
- On which systems have configurations or tools been deployed?
- Which assets, users, vendors, and environments fall outside scope?
- Have roles, executors, approvers, and monitors been assigned?
- Is the control active in production or the actual target scope?
- Are exceptions or legacy systems identified and managed?

For instance, an organization states that MFA is mandatory for administrative accounts, yet checking the account list shows some legacy servers still permit password-only logins. The control is partially implemented, but coverage does not meet the objective.

### Operating effectiveness

Operating assessment examines whether the control is executed consistently, on time, by the right people, and in accordance with requirements during the assessment period.

Questions include:

- Is the control executed at the proper frequency and deadline?
- Do executors follow the steps and criteria?
- Is there evidence for each execution?
- Are deviations detected, addressed, and tracked?
- Has the control been disabled, bypassed, or modified without approval?
- Are results reviewed by an authorized person?

For example, a system owner must review access permissions every quarter. If records show three consecutive periods executed within the full scope, with an approver, and inappropriate permissions revoked, this provides evidence supporting operating effectiveness. If there is only a reminder email without a permission list and decision results, there is insufficient basis to conclude the control operated.

| Dimension | What Must Be Proven | Core Question |
|---|---|---|
| Design | The control can address the risk if executed properly | Does the measure target the right objective, have adequate scope, and handle exceptions? |
| Implementation | The control is present in the actual environment and scope | Which assets have it applied, and which assets do not? |
| Operation | The control operated consistently during the assessment period | Was it executed properly, completely, on time, and with evidence? |

These three dimensions should not be collapsed into a single "yes/no" status. Separating them pinpoints whether the issue lies in design, coverage, or operational discipline.

## 4. Linking controls to risk scenarios

A control is meaningful only when one knows which part of the scenario it addresses. A risk scenario typically describes conditions or threat sources, plausible events, affected assets, and consequences for objectives. A control may act on one or more components.

Example for the scenario "administrative account is compromised and customer data is exfiltrated without authorization":

| Scenario Component | Potentially Relevant Controls | Expected Effect |
|---|---|---|
| Password exposed | MFA, secrets management, compromised credential detection | Reduce likelihood of password-only login |
| Account holds overly broad permissions | Least privilege, RBAC, access reviews, PAM | Limit scope of action if account is compromised |
| Anomalous access goes undetected | Logging, behavioral analytics, alerting, and monitoring shifts | Shorten detection and response time |
| Data can be exported in bulk | Export limits, DLP, additional approvals, download monitoring | Reduce likelihood or scale of data loss |
| Incident not handled promptly | Response procedures, account locking, session revocation, and investigation | Reduce duration of unauthorized activity and impact |

Listing controls must rest on actual evidence. A planned measure on a roadmap should not be recorded as if it already existed. Nor should a control be attached to every scenario simply because its name sounds relevant.

## 5. Building an inventory of existing controls

Before assessing effectiveness, compile an inventory of controls in use within the scope. Information sources may include policies, standards, procedures, architecture diagrams, system configurations, operational records, monitoring reports, and discussions with owners.

A useful control profile should record:

- Control ID and name.
- Control objective and related risks/scenarios.
- Control type: preventive, detective, corrective, or directive.
- Mode of operation: manual, automated, or hybrid.
- In-scope assets, systems, data, and units.
- Control owner and executors.
- Frequency, timing, trigger conditions, and outputs.
- Dependent systems or data.
- Operating evidence and storage location.
- Exceptions, limitations, and compensating measures.
- Assessment results for design, implementation, and operation.

The inventory must distinguish operating controls from controls under construction, planned controls, and controls existing solely on paper. Status should reflect evidence at the time of assessment.

## 6. Control owners and responsibilities

Controls require someone accountable for maintaining them and people executing specific steps. Without clearly defined roles, activities may be missed or no one may be accountable for resolving deviations.

| Role | Responsibility |
|---|---|
| Risk owner | Define treatment goals, review risk levels, and decide or propose responses per authority |
| Asset owner | Define protection requirements, access scope, and asset impact level |
| Control owner | Design, maintain, assign operations, monitor effectiveness, and remediate control deficiencies |
| Control executor | Perform activities per procedure, retain evidence, and report deviations |
| Information security department | Provide standards, technical advice, assessment support, and risk monitoring |
| Risk governance function | Maintain methodology, aggregate assessments, monitor thresholds, and report |
| Internal audit or independent assessor | Independently evaluate according to assigned scope, criteria, and methodology |
| Authorized leadership | Approve resources, exceptions, and risk acceptance within delegated authority |

The control owner and risk owner may be two different people. The person responsible for operating a control does not inherently hold authority to accept residual risk. When one person both designs and self-assesses a control, the organization must consider self-review risk and add appropriate independent checking steps.

## 7. Collecting and evaluating control evidence

Evidence indicates how a control was designed, implemented, and operated. Evidence must fit the objective, scope, and assessment timeframe. A single document rarely suffices to prove full effectiveness.

### Types of evidence

- **Governance documents:** policies, standards, procedures, responsibility matrices, and approvals.
- **Technical configurations:** MFA settings, firewall rules, permission policies, backup configurations, and monitoring parameters.
- **Transaction records:** access requests, approvals, configuration changes, remediation tickets, and review minutes.
- **System logs:** logins, permission changes, alerts, administrative activities, and job outcomes.
- **Operational reports:** vulnerability lists, patch rates, backup results, incidents, and resolution times.
- **Direct observation:** watching executors follow procedures or inspecting system state.
- **Confirmations from accountable personnel:** explanations of operations, scope, and exceptions; corroborated with other evidence where appropriate.
- **Test results:** recovery tests, alert tests, configuration checks, or reperformance of a control step.

### Evaluating evidence quality

When examining evidence, ask:

- Does the evidence come from an identifiable system or person?
- Does the timing fit the assessment period?
- Does the scope cover the assets and subjects under inspection?
- Is the evidence complete, accurate, and protected against unauthorized modification?
- Can the evidence be linked to the executor, approver, and outcome?
- Does the evidence show the activity actually occurred, or only that a rule exists?

For example, a screenshot of MFA configuration may prove a setting at the moment of capture, but does not prove all in-scope accounts are covered or that the policy was not altered during the period. It must be combined with account lists, configurations, change logs, and sample checks.

### Distinguishing design evidence from operating evidence

An approved policy is evidence of design or governance intent. A list of deployed systems shows coverage. Logs, approval records, and periodic check results show the control was executed. Select the right type of evidence for each conclusion.

## 8. Control testing methods

Testing methods must match control type, risk level, frequency, and required confidence level. Multiple methods can be combined.

### Inquiry

Speak with owners or executors to understand objectives, procedures, roles, exceptions, and common issues. Inquiry is useful for orienting tests, but verbal confirmation should not be the sole evidence for concluding operating effectiveness.

### Observation

Directly observe an activity or process, such as how administrators approve and deploy changes. Observation shows execution at the moment of inspection; consider whether behavior differs when the assessor is absent and whether it represents the entire period.

### Inspection of documents and records

Inspect policies, requests, approvals, logs, reports, and completion records to verify activity. Identify the source, timing, scope, and comparison criteria.

### Reperformance

An independent assessor reperforms a control step to see whether the result matches. For example, select a sample of access requests and recheck role matching, approvals, and actual permissions granted.

### Technical testing

Conduct configuration, access, alerting, or recovery tests within an approved scope. Testing must have clear boundaries to avoid impacting live systems and must save reproducible results.

### Data analytics

Analyze full or partial datasets to find exceptions, trends, or anomalies, such as ownerless accounts, unused permissions, overdue patches, or unhandled alerts. Verify the quality and completeness of input data before drawing conclusions.

| Method | Suitable When | Limitations to Note |
|---|---|---|
| Inquiry | Needing to understand processes, roles, and exceptions | Relies on statements; requires corroborating evidence |
| Observation | Needing to understand actual execution steps | Reflects only the moment of observation |
| Record inspection | Approval and execution trails exist | Records may be incomplete, inaccurate, or unrepresentative |
| Reperformance | A control step can be reproduced | Not every control can be reperformed |
| Technical testing | Needing to verify configurations or system response | Requires scope and approval to avoid disruption |
| Data analytics | Structured data and reliable populations exist | Depends on quality, coverage, and analysis logic |

## 9. Sampling and defining test scope

When a control executes frequently, assessors may need to select samples. Samples must be drawn from a defined population, such as all access requests in a quarter or all configuration changes on critical systems in a month.

Before sampling, define:

- **Population:** all transactions or control executions belonging to the assessment period.
- **Sampling unit:** an access request, a review, a change, an alert, or a backup job.
- **Test period:** the timeframe under assessment.
- **Selection approach:** random, risk-based, high-value, or combined.
- **Sample size:** based on control frequency, required confidence level, risk, and testing method.
- **Deviation criteria:** predefine what counts as an exception or failure.

Judgmental sampling focused on sensitive transactions can be useful for finding issues, but its deviation rate should not be extrapolated to the entire population as though randomly selected. When using statistical sampling, apply appropriate methods and note limitations.

If the population is incomplete or data is unreliable, conclusions must state the limitation. One cannot conclude a control covers all assets when the input asset or account inventory is missing entries.

## 10. Evaluating control effectiveness by level and scope

Assessment results should reflect at least three dimensions: design, implementation, and operation. Qualitative statuses may be used to help readers understand the condition, provided they are clearly defined.

| Reference Status | Interpretation | Handling Direction |
|---|---|---|
| Effective | Suitable design, full-scope implementation, and consistent operating evidence | Maintain, monitor, and reassess periodically |
| Partially effective | Has effect but lacks coverage, frequency, evidence, or exception handling | Identify gaps, prioritize improvements, and reassess |
| Ineffective | Unsuitable design or control fails to operate as required | Address root cause, apply temporary measures, and reassess risk |
| Insufficient evidence | Cannot conclude due to missing data or test scope | Supplement evidence, expand testing, or record uncertainty |
| Not applicable | Control does not relate to the defined scenario or scope | Record basis for exclusion and check if suitable alternative controls exist |

"Insufficient evidence" is not synonymous with "effective" or "ineffective." It is a conclusion about assessment limitations. When a critical control lacks evidence, the organization should not assume risk has been reduced.

Each dimension can be evaluated separately:

| Design | Implementation | Operation | Suggested Overall Assessment |
|---|---|---|---|
| Suitable | Complete | Consistent, with evidence | Grounds to consider the control effective |
| Suitable | Partial | Unstable or incomplete coverage | Partially effective; must address coverage and operation |
| Unsuitable | Complete | Follows current procedure | Still ineffective because design itself does not address the risk properly |
| Suitable | Complete | Lacks evidence or repeated omissions | Cannot yet confirm operating effectiveness |
| Unclear | Unclear | Insufficient data | Must supplement assessment before concluding |

Average scores should not be used to mask a critical deficiency. If a control has a design unsuitable for the scenario, consistent execution does not make it effective.

## 11. Examining control dependencies and limitations

Controls often depend on other components. An access review procedure may rely on a complete account list, accurate HR data, owners having time to review, and a working permission revocation mechanism. If a foundational component fails, the overall control may lose effectiveness.

Dependency types to examine:

- **Data dependencies:** are data sources complete, accurate, current, and protected?
- **Technology dependencies:** are systems supporting the control available, properly configured, and under change management?
- **People dependencies:** do executors have the competence, time, authority, and backups?
- **Process dependencies:** are upstream and downstream steps executed on schedule?
- **Vendor dependencies:** do external services meet commitments and provide evidence?
- **Other control dependencies:** is this control effective only when another foundational control is operating?

For example, anomalous login alerts work only if log sources are collected completely, system clocks are synchronized, alert rules are appropriate, and someone receives them. Inspecting only tool configuration without examining the alert handling procedure under-assesses detection capability.

### Inherent limitations

No control completely eliminates risk. Controls can fail due to misconfiguration, environmental changes, intentional actions, faulty inputs, shared dependencies, or unforeseen situations. Some controls can also be bypassed or create new risks, such as an overly slow approval process prompting users to use unauthorized channels.

Assessments must explicitly record limitations and assumptions, rather than portraying controls as absolute guarantees.

## 12. Compensating controls

When a primary control cannot yet be deployed or lacks sufficient effectiveness, an organization may apply **compensating controls** to reduce risk during the interim or within an exception scope.

For example, a legacy system not yet supporting MFA may be temporarily protected by restricting access through a jump host, allowing only managed devices, requiring per-session approval, enforcing tight monitoring, and limiting session duration. These measures are not necessarily equivalent to MFA; one must assess whether they address the scenario and residual risk level.

Compensating controls require:

- Clear description of the risk and primary control gap.
- Reason why the primary control cannot yet be applied.
- Objective and mechanism of the compensating measure.
- Owner, approver, and scope of application.
- Expiration date, revocation conditions, and long-term remediation plan.
- Evidence of implementation, operation, and monitoring.
- Residual risk assessment and escalation mechanism if the compensating measure fails.

An arbitrary measure should not be called "compensating" merely because it coexists alongside the primary control. The measure must have a real link to the scenario and reduce likelihood or impact. If evidence is insufficient, record uncertainty and do not assume risk reduction.

## 13. From control effectiveness to residual risk levels

Control assessment is an input for determining current risk or residual risk. Organizations must distinguish:

- **Inherent risk:** the risk level before accounting for the effect of controls.
- **Current risk:** the risk level under current conditions, considering existing controls and evidence of their effectiveness.
- **Residual risk:** the portion of risk remaining after accounting for implemented controls and treatment measures.

Some organizations use "current risk" and "residual risk" almost synonymously at the time of assessment. What matters is that internal methodology defines them consistently, clearly stating which controls are counted and the timing of assessment.

### How to assess risk reduction

One should not automatically subtract points for each control or sum the effectiveness scores of multiple measures. Consider:

1. Does the control affect likelihood, impact, or both?
2. Does the control cover the right assets, users, environments, and timeframe?
3. Is there evidence of design, implementation, and operation?
4. Are the controls independent, or do they share a common component dependency?
5. Is there any scenario that can still bypass all layers of defense?
6. What is the level of uncertainty in the assessment?

For instance, MFA reduces the likelihood of logging in with compromised credentials, but does not by itself eliminate session hijacking, abuse of valid permissions, or exploitation of application vulnerabilities. Therefore, one cannot conclude customer data risk is low solely because MFA is enabled.

### Comparing against appetite and acceptance thresholds

After assessing controls, the risk owner compares residual risk against approved appetite and thresholds. If within limits, the organization may maintain controls and monitor periodically. If thresholds are exceeded, measures must be supplemented, operations changed, risk shared, or another decision made by proper authority. Acceptance requires rationale, an approver, a timeframe, and review conditions.

## 14. Process for assessing existing controls

The process can be executed through the following steps:

### Step 1: Identify scenario and control objective

Clarify assets, events, causes, consequences, and objectives to achieve. If the scenario is still too generic, make it concrete before selecting controls to avoid evaluating irrelevant measures.

### Step 2: Define scope and criteria

Lock in systems, environments, data, units, period, and user groups. Define criteria for design, deployment coverage, operating frequency, and required evidence. Criteria must align with the organization's policies, standards, and risk levels.

### Step 3: Compile control inventory

Gather existing controls from records, configurations, and interviews. Record control owner, executors, objective, scope, frequency, dependencies, and status. Separate real controls from plans or unimplemented commitments.

### Step 4: Assess design

Examine whether controls address the right scenario, have sufficient scope, assign accountability, and handle exceptions. Record design gaps before checking operations.

### Step 5: Verify implementation

Inspect configurations, asset lists, user groups, and actual records to determine where controls have been applied. Record uncovered systems or exceptions.

### Step 6: Test operation

Select appropriate methods and samples; inspect records, logs, observe, reperform, or run technical tests. Determine whether controls executed properly, completely, and on time within the assessment period.

### Step 7: Document deviations and dependencies

Describe exceptions, causes, scope, impact, and dependent controls. Distinguish isolated deviations from systemic issues. If evidence is insufficient, explicitly state limitations.

### Step 8: Conclude effectiveness

Evaluate design, implementation, and operation separately; determine whether the control is effective, partially effective, ineffective, or has insufficient evidence. State the basis for each conclusion.

### Step 9: Update risk and propose actions

Review countable risk reduction, assess residual risk, and compare against thresholds. Propose maintaining, improving, supplementing, replacing, or conditionally accepting.

### Step 10: Track and reassess

Assign owners and deadlines for actions; verify completion evidence; reassess when controls change, incidents occur, or the risk environment shifts.

```mermaid
flowchart TD
    A[Identify scenario and control objective] --> B[Lock scope, period, and criteria]
    B --> C[Compile inventory of existing controls]
    C --> D[Assess design suitability]
    D --> E[Verify implementation and coverage]
    E --> F[Test operating effectiveness]
    F --> G[Evaluate evidence, deviations, and dependencies]
    G --> H[Conclude control effectiveness]
    H --> I[Assess residual risk]
    I --> J{Risk within threshold?}
    J -->|Yes| K[Maintain and monitor]
    J -->|No| L[Supplement or improve controls]
    L --> I
    K --> M[Revisit upon change]
    M --> C
```

## 15. Example: assessing privileged account access controls

Suppose an organization has a customer management system containing personal data. The risk scenario is administrative accounts being compromised or abused to view, export, or modify data without authorization.

### Declared controls

The organization states it has the following measures:

- MFA for administrative accounts.
- Administrative accounts separated from regular work accounts.
- Permissions approved by the system owner.
- Administrative activities logged.
- Permissions reviewed quarterly.

### Design assessment

The assessment team checks whether measures cover remote access, vendor accounts, service accounts, and emergency accounts. Does the approval procedure specify authorized approvers and least-privilege criteria? Do logs record user, timestamp, action, and outcome? Does the quarterly review require revoking inappropriate permissions and include a completion deadline?

Results show the control objectives are generally suitable, but the procedure does not clearly state how service accounts and emergency accounts are handled. This is a design gap needing supplementation.

### Implementation verification

The team reconciles the list of privileged accounts from the identity management system against the server inventory and customer management system. Results show MFA is enabled on most user accounts, yet several local admin accounts and vendor support accounts fall outside policy scope.

The control is partially implemented. It is necessary to determine what permissions out-of-scope accounts hold and whether any compensating measures are active.

### Operating testing

The team samples access grant requests, quarterly review records, and usage logs during the period. Some requests have complete approvals and permissions were granted properly. However, one vendor account remained active after the support request closed; one quarterly review lacked evidence confirming inappropriate permissions were revoked.

Results show inconsistent operations and remaining deviations. It is necessary to determine whether the root cause is that the support ticket closure process is not linked to permission revocation, responsibilities are unclear, or the tool does not auto-expire accounts.

### Conclusion and actions

The organization concludes the control has a basically suitable design, yet coverage and operating effectiveness are incomplete. The risk of administrative account compromise remains higher than expected. Actions may include bringing local and vendor accounts under centralized management, requiring strong MFA, setting time limits, automating revocation, improving reviews, and monitoring administrative activities.

Once actions are complete, the assessment team must verify new evidence and reassess residual risk. Risk levels should not be lowered solely on promises that tools were purchased or configurations planned.

## 16. Example: assessing backup and recovery controls

An organization faces the risk of order data being lost or encrypted by malware. Existing controls include daily backups, storing backups in a separate environment, and a recovery procedure.

Design assessment examines whether backup frequency aligns with RPO, whether copies are isolated from the primary environment, whether delete permissions are restricted, and whether the recovery procedure includes integrity checks. Implementation assessment verifies which databases and servers are actually backed up, where copies are stored, and which accounts have access rights.

Operating assessment inspects job history, failure alerts, error handling, recovery test results, and actual recovery duration. A "backup job successful" report is insufficient to prove the organization can restore data and services within RTO/RPO. One must inspect recovery test outcomes, whether data is consistent, whether copies are clean, and whether dependent services work after restoration.

If the organization has only successful backup logs without ever having tested recovery, one can conclude backup jobs run on schedule, yet evidence of recovery capability is insufficient. This gap must be recorded in the control assessment and affects the residual risk level.

## 17. Recording results in control records

An assessment record should provide enough information for others to understand which controls were examined, which criteria were applied, which evidence was inspected, and why conclusions were reached.

Reference information fields template:

| Field | Content to Record |
|---|---|
| Control ID | Unique identifier |
| Name and objective | What the control does and which part of the scenario it addresses |
| Related risk | Risk ID and scenario description |
| Owner / executor | Accountable role and executing personnel |
| Type and mode | Preventive/detective/corrective; manual/automated/hybrid |
| Scope | Systems, assets, users, locations, and applicable period |
| Design | Criteria, frequency, conditions, and exception handling |
| Implementation | Configuration status and coverage |
| Operation | Test results, samples, deviations, and trends |
| Evidence | Documents, logs, records, test results, and storage location |
| Dependencies / limitations | Data, systems, people, vendors, and assumptions |
| Conclusion | Effective, partially effective, ineffective, or insufficient evidence |
| Actions | Gaps, accountable party, deadline, and verification criteria |
| Effect on risk | Basis for adjusting current/residual risk |

An example finding can be structured as:

> **Criteria:** Third-party administrative accounts must be provisioned per request, time-limited, and revoked upon support completion.  
> **Condition:** Record inspection showed a support account remained active after the request was closed.  
> **Cause:** The support request closure procedure did not trigger the permission revocation step and lacked a designated person to confirm.  
> **Risk:** An account no longer needed could still be used to access the system.  
> **Action:** Link the support procedure with identity management, enforce time limits, and require revocation confirmation; assign a specific owner and deadline.

## 18. Metrics for tracking control effectiveness

Metrics help track trends and detect control degradation. Each metric needs a definition, data source, scope, frequency, owner, and action threshold.

| Metric | Meaning | Note |
|---|---|---|
| % of critical controls with an owner | Clarity of accountability | Must verify the owner genuinely accepts responsibility |
| % of controls deployed across required scope | Deployment coverage | Denominator must rest on a complete asset inventory |
| % of control executions on time | Frequency compliance | Must define what counts as on-time and exceptions |
| % of tested samples with deviations | Indicator of operating effectiveness | Interpret according to sampling method and deviation severity |
| Number of unresolved exceptions | Remaining control gaps | Categorize by risk level and age |
| % of controls with sufficient evidence | Verifiability of activity | Evidence must match objective and assessment period |
| % of remediation actions verified | Closure of gaps with evidence | Do not rely solely on owner self-updated status |
| Count of critical control failures or bypasses | Indicator of degradation or circumvention | Must analyze root cause and impact |

One should not merely set targets to increase control counts or form completion rates. Metrics must reflect risk-reduction capability. A high execution rate can still conceal an unsuitable design; a low deviation rate from a small sample is insufficient to prove control effectiveness across the entire scope.

## 19. Common mistakes

- **Equating having a policy with an effective control:** policy states requirements, whereas effectiveness must be verified through implementation and operation.
- **Only interviewing executors:** verbal confirmations must be corroborated with records, logs, configurations, or observation.
- **Checking only a single point in time:** point-in-time snapshots do not prove the control operated consistently across the entire period.
- **Failing to define the population:** test samples may miss accounts, systems, or transactions outside the list.
- **Conflating design and operation:** a procedure executed regularly may still fail to address the right risk.
- **Ignoring dependencies:** controls may fail due to related data, systems, or vendors.
- **Automatically lowering risk scores upon seeing a control:** evidence and actual effect must be evaluated before adjusting risk levels.
- **Treating compensating controls as equal to primary controls:** risk reduction and specific limitations of compensating measures must be assessed separately.
- **Overlooking small recurring deviations:** multiple small exceptions may indicate systemic design flaws or resource shortages.
- **Closing actions upon commitment alone:** verify that controls have been deployed and operate per criteria.
- **Letting control owners self-attest without proper checks:** consider conflicts of interest and required independence based on risk.

## 20. How to apply when assessing a control

When reviewing a specific control, the assessor can answer sequentially:

1. What are the risk scenario and control objective?
2. Does the control act on causes, likelihood, or consequences?
3. Is the design suitable and does it handle exceptions?
4. Has the control been deployed across the entire required scope?
5. Who owns, executes, monitors, and at what frequency?
6. What evidence proves activity within the assessment period?
7. Are testing methods and samples sufficient to support conclusions?
8. Are there deviations, dependencies, limitations, or compensating controls?
9. What are the conclusions on design, implementation, and operation?
10. Does residual risk align with appetite and acceptance thresholds?
11. Who needs to decide actions, deadlines, and verification methods?

Assessing existing controls helps an organization know which measures genuinely contribute to risk reduction and which gaps remain. By separating design, implementation, and operation; verifying appropriate evidence; examining dependencies and limitations; and linking results to residual risk, the organization has a sound basis to maintain or improve controls, prioritize resources, and justify governance decisions.
