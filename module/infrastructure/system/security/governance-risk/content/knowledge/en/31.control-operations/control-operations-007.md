# Control Effectiveness

An organization may issue security policies, purchase monitoring tools, configure multi-factor authentication, and require staff to review access permissions periodically. However, having a measure documented in a policy or listed in a control inventory does not prove that risk has been reduced. A control may be poorly designed, deployed on only a portion of assets, operated inconsistently, or fail to generate sufficiently reliable evidence.

**Control effectiveness** is the degree to which a control is appropriately designed, deployed in the right scope, and operated consistently to achieve its defined control objective. Evaluating effectiveness lets the organization know whether measures truly prevent, detect, or reduce the impact of risk events, where gaps lie, and what needs improvement.

In the **SECURITY_GOVERNANCE_RISK** module, control effectiveness serves as the basis for evaluating residual risk, tracking risk appetite, making treatment decisions, and providing evidence to leadership or auditors. Conclusions must tie to a specific control objective, scope, timeframe, criteria, and evidence. A control should not be concluded "effective" merely because it exists or no incidents have been recorded.

## 1. What is Control Effectiveness?

A control is effective when it achieves its established objective under real operating conditions. Objectives may include preventing unauthorized access, detecting anomalous changes, ensuring backups are recoverable, or revoking access when personnel leave the organization.

Evaluating effectiveness must answer three questions:

1. **Is the design suitable?** If executed properly, does the control address the right cause, event, or consequence needing management?
2. **Has the control been implemented?** Is the measure present on the right systems, accounts, data, processes, and scope?
3. **Does the control operate effectively?** During the evaluation period, was it performed accurately, completely, by the right people, at the right time, and did it produce the expected results?

These three aspects are related yet do not substitute for one another. A well-designed process that remains unimplemented cannot reduce risk. A widely deployed tool with wrong configurations also fails its objective. A control with suitable design and configuration that is frequently skipped still cannot be considered operating effectively.

### Distinguishing effectiveness and cost efficiency

Effectiveness focuses on whether a control achieves its objective. Cost efficiency examines the resources needed to achieve that objective. A control can be highly effective yet demand heavy manual time; an automated control can save resources yet be ineffective if configurations or input data are wrong.

When selecting options, organizations should consider both aspects alongside risk levels, scalability, and operational impact. Critical control objectives should not be sacrificed merely to cut operating costs.

## 2. Defining Control Objectives Before Evaluation

Effectiveness cannot be evaluated without defining what the control must achieve. Names like "access management," "data protection," or "system monitoring" are too broad to serve as test criteria.

A control objective should state:

- **Protected subject:** assets, data, services, accounts, or processes.
- **Risk to address:** events or conditions that could affect objectives.
- **Required action:** approve, authenticate, review, log, alert, revoke, or recover.
- **Accountable roles:** owner, operator, approver, and monitor.
- **Scope:** systems, environments, users, vendors, and transaction types.
- **Frequency or trigger condition:** continuous, event-driven, daily, monthly, or within a specific deadline.
- **Expected outcome:** state or evidence proving the objective is met.
- **Exceptions:** permitted conditions deviating from process, approver, and handling deadline.

For example, the objective "control access permissions" can be concretized into: "All access to sensitive customer data must be approved by the data owner before granting; permissions must align with roles, be logged, and reviewed at least quarterly; unneeded permissions must be revoked within the defined deadline." This objective yields testable criteria.

## 3. Three Dimensions of Control Effectiveness

### 3.1. Design effectiveness

Design effectiveness examines whether the control, if executed exactly as described, is capable of achieving its objective. This evaluates the logic and structure of the measure before concluding on operation.

Key questions:

- Does the control address the right cause or event step to be prevented?
- Does scope cover the right assets, data, accounts, and environments?
- Does frequency match rate of change and risk level?
- Do performers have adequate competence, authority, and information?
- Are approvers sufficiently independent given sensitivity?
- Are decision criteria clear and consistent?
- Are exceptions, emergencies, and failure cases handled?
- Does the control depend on foundational data, tools, or controls?

For example, a process requires access approval yet fails to specify who holds approval authority, which attributes must be checked, or how emergency access is handled. This process has a design gap. Having operators send emails asking for confirmation does not fix the gap if recipients lack authority or lack information to decide.

### 3.2. Implementation effectiveness

Implementation effectiveness examines whether the control has been deployed into the real environment and covers the right scope. Organizations must verify actual status rather than relying solely on plans or documentation.

Questions to consider:

- Have policies and procedures been approved, communicated, and applied?
- Have technical configurations been deployed across in-scope systems?
- Which assets, accounts, data, environments, or vendors were missed?
- Have performers, approvers, and monitors been assigned?
- Does the control operate in production or actual scope?
- Are there legacy systems, service accounts, or exceptions not yet included?

For example, an organization declares MFA mandatory for admin accounts. Reconciling the account inventory shows most user accounts have MFA enabled, yet some local admin accounts and vendor support accounts remain unconfigured. The control is only partially implemented.

### 3.3. Operating effectiveness

Operating effectiveness examines whether the control was executed accurately, completely, and consistently over the evaluation period. A configuration or process may be present yet fail to work properly in individual executions.

Questions include:

- Was the activity executed at the right frequency and deadline?
- Did performers follow all steps and criteria?
- Were outcomes reviewed by authorized individuals?
- Were deviations recorded, handled, and tracked to completion?
- Was the control disabled, bypassed, or modified without approval?
- Is there reliable evidence for executions?

For example, system owners must review access quarterly. Records across three consecutive periods show permission lists, owner confirmations, revocation decisions, and completion evidence. This supports an operating conclusion. Having only reminder emails without outcomes or revocation evidence is insufficient basis.

| Dimension | What Must Be Proven | Example Evidence |
|---|---|---|
| Design | Measure can meet objective if executed properly | Control objective, procedure, criteria, and role assignments |
| Implementation | Measure is present in actual scope | Configurations, asset inventories, account lists, and deployment records |
| Operation | Measure is executed consistently during period | Logs, approval records, review results, and deviation handling |

## 4. Elements Constituting Control Effectiveness

Beyond those three dimensions, evaluators should examine characteristics that determine control quality.

### Coverage

Does the control apply to all subjects needing protection? Reconcile asset, user, account, data, application, and vendor inventories against control scope. An incomplete denominator can make coverage rates appear higher than reality.

### Frequency and timeliness

Does the control occur often enough and on time? Quarterly access reviews may fit some systems, yet privileged accounts or fast-changing environments may need continuous monitoring and immediate revocation when conditions change.

### Accuracy and consistency

Does the control produce right outcomes and apply the same criteria across similar cases? An approval process might run on time yet remain ineffective if approvers fail to verify whether permissions match roles.

### Competence and segregation of duties

Do performers understand procedures and hold adequate authority? For sensitive transactions, are requesters, approvers, and implementers appropriately separated? If one person can self-request, self-approve, and self-provision access, risks of error or abuse rise.

### Exception handling

Do exceptions have justifications, approvers, expiration dates, compensating measures, and exit conditions? Undated exceptions can nullify primary controls even when standard workflows are well designed.

### Resistance to bypass and dependencies

Can the control be disabled or bypassed? Does it depend on a single identity service, log source, vendor, or operations team? Control layers sharing a single point of failure should not be viewed as independent.

## 5. Control Types and Evaluation Approaches

Control objectives determine testing methods. Common types include:

| Control Type | Objective | Example | Appropriate Evaluation Method |
|---|---|---|---|
| Preventive | Reduce likelihood of event occurrence | MFA, least privilege, network segmentation, pre-change approval | Inspect configs, scope, test access paths, and exceptions |
| Detective | Recognize events or deviations | Anomalous login alerts, log reviews, transaction reconciliation | Check data coverage, rules, alerts, and resolution |
| Corrective | Fix deviations or reduce consequences | Account revocation, patching, config fixes | Check timing, outcomes, and post-remediation verification |
| Directive | Guide behavior and compliance requirements | Policies, standards, procedures, training | Check approvals, communication, understanding, and real application |
| Compensating | Reduce risk when primary control cannot apply | Enhanced monitoring, temporary access limits | Check equivalent objective, duration, evidence, and long-term plan |

One control may span multiple types depending on the objective evaluated. For example, access reviews both detect improper permissions and lead to permission revocation. Clearly state the primary objective and expected outcomes to choose testing methods.

## 6. Manual, Automated, and Hybrid Controls

### Manual controls

Humans perform activities per procedure, such as data owners approving access requests. Evaluation must check competence, independence, workload, frequency, instructions, approval trails, and potential for omissions.

### Automated controls

Systems execute per rules or configurations, such as locking accounts upon specified conditions. Evaluation must check logic, configurations, input data, change permissions, logs, error handling, and supporting IT general controls.

### Hybrid controls

Systems assist by collecting or recommending; humans review and decide. For example, a tool detects anomalous permissions, creates a recommendation list, and owners confirm revocation. Both the automated component and the human review step—including whether recommendations are fully processed—must be evaluated.

Automated controls are not inherently more effective than manual controls. An automated rule can apply consistently yet run faulty logic or use incomplete data. Manual controls can suit decisions needing context yet risk being missed without assignment, deadlines, and monitoring.

### Supporting IT controls

When relying on an application or platform, evaluate supporting controls such as privileged access management, program changes, system operations, backups, configuration management, and monitoring. If users can alter automated rules without approval or logging, conclusions on automated control effectiveness are weakened.

## 7. Building Verifiable Evaluation Criteria

Evaluation criteria describe conditions to conclude whether a control passes or fails. Criteria must be specific, observable or testable, and tied to objectives.

Example for access review control:

- Population comprises all accounts with access to customer data during the period.
- Data owner or delegate reviews at least quarterly.
- Every account has an identified owner, role, and usage purpose.
- Inappropriate permissions must have revocation requests completed within the defined deadline.
- Emergency accounts and service accounts must have separate review procedures.
- Review results and revocation evidence must be archived.

Criteria should separate mandatory requirements from deviation tolerance thresholds. If a control must cover every privileged account, do not set a 95% tolerance rate without an appropriate risk decision. Deviation thresholds must be set before testing and match criticality.

## 8. Methods for Testing Control Effectiveness

No single method suits all controls. Evaluators can combine multiple methods to gather evidence.

### Inquiry

Interview owners and performers to understand objectives, procedures, roles, exceptions, and common issues. Inquiry guides testing, yet verbal assertions should not be the sole evidence for operating conclusions.

### Observation

Directly observe an activity or operation, such as how staff check and approve changes. Observation reflects the point in time observed; performers may act differently when evaluators are absent.

### Inspection of records and configurations

Inspect policies, requests, approvals, logs, reports, configurations, and resolution outcomes. Identify sources, timestamps, scope, and reconciliation criteria.

### Reperformance

Independent evaluators re-execute a control step to see if results match. For example, select several access requests and re-check role reconciliation, approval, and actual provisioned permissions.

### Technical testing

Test configurations, access, alerts, segmentation, or recovery capability within approved scope. Testing needs clear boundaries to avoid impacting live systems, with reproducible results retained.

### Data analysis

Analyze full or partial datasets to spot exceptions, trends, and anomalies, such as unowned accounts, unused permissions, overdue patches, or unhandled alerts. Verify data quality and completeness before concluding.

| Method | Suitable When | Limitations to Note |
|---|---|---|
| Inquiry | Need to understand processes, roles, and exceptions | Relies on statements; requires evidence corroboration |
| Observation | Need to understand practical operations | Reflects only the moment observed |
| Inspection | Approval and execution trails exist | Records may be missing, wrong, or unrepresentative |
| Reperformance | Can reproduce a control step | Not every control can be reperformed |
| Technical testing | Need to verify configurations or system responses | Requires approval and impact control |
| Data analysis | Structured data and reliable population exist | Depends on data quality and coverage |

## 9. Populations and Test Sampling

When controls execute frequently, evaluators may need to sample. Samples must be drawn from a defined population, such as all access requests in a quarter or all production configuration changes on critical systems in a month.

Before sampling, define:

- **Population:** all control executions or transactions within the evaluation period.
- **Sampling unit:** one access request, one review, one change, one alert, or one backup job.
- **Test period:** timeframe to evaluate.
- **Selection method:** random, risk-based, materiality-based, or combined.
- **Sample size:** based on frequency, risk level, required confidence, and methodology.
- **Deviation criteria:** define upfront what constitutes an exception or failure.

Judgmental samples focused on sensitive transactions help find issues, yet deviation rates from such samples should not be extrapolated to the whole population as if randomly selected. When using statistical sampling, apply appropriate methods and note limitations.

If the population is incomplete or data unreliable, conclusions must state limitations. One cannot conclude a control covers all assets when input asset or account inventories are missing items.

## 10. Evaluating Control Evidence

Evidence shows how controls were designed, implemented, and operated. Evidence must align with objectives, scope, and evaluation periods.

### Evidence types

- **Governance docs:** policies, standards, procedures, responsibility matrices, and approvals.
- **Technical configs:** MFA settings, firewall rules, authorization policies, backup configs, and monitoring parameters.
- **Transaction records:** access requests, approvals, config changes, handling tickets, and review minutes.
- **System logs:** logins, permission changes, alerts, admin actions, and job outcomes.
- **Operational reports:** vulnerability lists, patching rates, backup results, incidents, and resolution times.
- **Direct observation:** recorded procedural operations or system states.
- **Responsible party attestations:** explanations of operation, scope, and exceptions; corroborate where appropriate.
- **Test results:** recovery tests, alert tests, config checks, or reperformed control steps.

### Evaluating evidence quality

When reviewing evidence, ask:

- Can the source be identified?
- Does timing match the evaluation period?
- Does scope cover the assets and subjects to be tested?
- Is evidence complete, accurate, and protected from unauthorized modification?
- Can it link to performer, approver, and outcome?
- Does evidence show the activity actually occurred or merely that a rule exists?

For example, a screenshot of MFA settings proves a setting at capture time, yet does not prove all in-scope accounts enforce it or that policy went unchanged during the period. Combine account lists, configs, change logs, and sample checks.

### Design, implementation, and operating evidence

An approved policy is evidence of requirements or design. System lists and configs show implementation coverage. Logs, approval records, and periodic check results show activities executed. Pick the right evidence type for each conclusion.

## 11. Evaluating Deviations and Control Deficiencies

Deviations (exceptions/deviations) are cases where controls fail to meet defined criteria. Deviations can stem from design, implementation, operation, input data, or environmental shifts.

Examples:

- Privileged account lacks MFA.
- Access granted before approval.
- Access review missed or performed late.
- Alert generated yet no one acknowledged it.
- Backup reported success yet cannot restore.
- Production change lacks testing or approval evidence.
- Control exception expired yet unclosed.

### Root cause analysis

Do not stop at writing "non-compliant." Identify root causes, such as:

- Process missing steps or unclear criteria.
- Roles and responsibilities unassigned.
- Lack of competence, time, or resources.
- Tool lacks support or is misconfigured.
- Incomplete asset inventories and input data.
- Exceptions lack monitors or expiration dates.
- Technology changes unreflected in controls.
- Intentional control bypass or privilege abuse.

A single deviation may indicate an isolated error; multiple recurring deviations often signal a systemic issue. Consider quantity, severity, duration, scope, and recurrence likelihood.

### Assessing deficiency severity

Deficiency severity should reflect likelihood and impact if the control fails its objective, not merely error counts. Consider:

- Asset and data criticality.
- Sensitivity of permissions or transactions.
- Duration and scope where control was inactive.
- Likelihood of events occurring during the control gap.
- Whether truly effective compensating controls exist.
- Whether deviations repeat or affect multiple systems.
- Whether legal, contractual, or policy obligations were breached.

## 12. Rating Control Effectiveness

Organizations may use qualitative scales to present results. The levels below are illustrative; definitions must be agreed upon in internal governance methodology.

| Rating | Interpretation | Handling Direction |
|---|---|---|
| Effective | Suitable design, full implementation, and consistent operation; sufficiently reliable evidence | Maintain, monitor, and re-evaluate periodically |
| Partially effective | Control has effect yet gaps remain in design, scope, frequency, operation, or evidence | Identify causes, prioritize improvements, and re-evaluate |
| Ineffective | Design fails to address the right risk or control does not operate to the point of missing objectives | Apply interim measures, address causes, and consider raising risk level |
| Not enough evidence | Cannot draw conclusion due to missing data, records, or test scope | Supplement evidence, expand testing, and record uncertainty |
| Not applicable | Control unrelated to defined scope or scenarios | Document exclusion rationale and approve when needed |

"Not enough evidence" does not equate to "effective" or "ineffective." It is an evaluation limitation. For critical controls, organizations should not assume risk is reduced without confirmatory evidence.

### Overall conclusion when dimensions differ

| Design | Implementation | Operation | Suggested Determination |
|---|---|---|---|
| Suitable | Full | Consistent, evidenced | Basis to conclude effective |
| Suitable | Partial | Good within deployed scope | Partially effective due to missing coverage |
| Unsuitable | Full | Follows current procedure properly | Ineffective because design fails to treat right risk |
| Suitable | Full | Unstable or frequently missed | Partially effective or ineffective depending on severity |
| Unclear | Unclear | Missing evidence | Insufficient basis to conclude |

Do not use average scores to mask a severe deficiency. If design does not fit the scenario, steady execution will not make the control effective.

## 13. Linking Control Effectiveness to Residual Risk

Control evaluation results serve as inputs for determining current or residual risk. Organizations must count only controls that are implemented and backed by suitable evidence. Planned or unverified measures cannot be treated as already reducing risk.

When assessing control impact, determine:

1. Does the control affect likelihood, impact, or both?
2. Does the control cover the right assets, users, environments, and timeframes?
3. Is there evidence of design, implementation, and operation?
4. Are controls independent or sharing a dependency on one component?
5. Can any event paths still bypass protective layers?
6. What is the uncertainty level of the conclusion?

For example, MFA reduces the likelihood of logging in with exposed credentials, yet does not by itself eliminate session hijacking, legitimate privilege abuse, or exploiting application authorization bugs. Customer data risk cannot be concluded as low merely because MFA is turned on.

If a critical control is ineffective, revisit scenario likelihood and impact under conditions lacking the control. If a control is only partially effective, clearly note protected scope and remaining exposure. If evidence is insufficient, express uncertainty rather than automatically lowering scores.

## 14. Compensating Controls

**Compensating controls** are supplemental measures aimed at reducing risk when primary controls cannot yet apply or lack sufficient effectiveness. Compensating measures must address the same risk objective or substantially reduce likelihood/impact.

For example, a legacy system lacking MFA support can be protected temporarily by permitting access only through a bastion/jump host, restricting connection sources, per-session provisioning, enhanced monitoring, and extra approvals. These measures are not inherently equivalent to MFA; their suitability and effectiveness must be evaluated separately.

Compensating controls require:

- The gap of the primary control and why it cannot yet apply.
- Objective and impact mechanism of the compensating measure.
- Scope, owner, performer, and approver.
- Expiration date, retirement conditions, and long-term remediation plan.
- Evidence of implementation, operation, and monitoring.
- Residual risk assessment and escalation conditions if the measure fails.

Do not call any arbitrary measure "compensating" merely because it coexists with the primary control. Connection to the scenario and actual risk reduction must be demonstrated.

## 15. Control Effectiveness Evaluation Process

A process can be deployed in the following steps:

### Step 1: Identify objectives and related risks

Clarify the control objective, risk scenario, assets, events, and consequences. If objectives are too broad, concretize them before testing.

### Step 2: Define scope and evaluation period

Lock down systems, environments, data, units, users, periods, and transaction groups. Clearly identify exclusions.

### Step 3: Collect control descriptions and inventories

Record ID, name, objective, control type, operating mode, owner, performer, frequency, dependencies, and expected evidence.

### Step 4: Evaluate design

Examine whether the control addresses the right scenario, covers sufficient scope, has clear accountability, and handles exceptions. Record design gaps.

### Step 5: Verify implementation

Check configurations, asset lists, user groups, environments, and actual records to determine coverage. Identify out-of-scope subjects.

### Step 6: Test operation

Choose suitable methods and samples; check records, logs, observation, reperformance, or technical testing. Determine whether the control was executed properly and consistently during the period.

### Step 7: Evaluate deviations and dependencies

Describe exceptions, causes, scope, impact, and dependent controls. Distinguish isolated deviations from systemic issues.

### Step 8: Conclude effectiveness

Evaluate design, implementation, and operation separately; determine status as effective, partially effective, ineffective, or not enough evidence. Provide rationale for each conclusion.

### Step 9: Propose remediation

Identify root causes, treatment measures, owners, resources, deadlines, and completion criteria. Consider interim measures if risk is high.

### Step 10: Verify and re-evaluate

Check remediation evidence, re-execute needed steps, and evaluate post-change effectiveness. Update residual risk when sufficient basis exists.

```mermaid
flowchart TD
    A[Identify objectives and risks] --> B[Lock scope and evaluation period]
    B --> C[Collect descriptions and evidence]
    C --> D[Evaluate design]
    D --> E[Verify implementation]
    E --> F[Test operation]
    F --> G[Analyze deviations and dependencies]
    G --> H[Conclude effectiveness]
    H --> I{Objective met?}
    I -->|Yes| J[Maintain and monitor]
    I -->|Partially or no| K[Create remediation plan]
    I -->|Missing evidence| L[Supplement testing]
    K --> M[Verify post-remediation]
    L --> H
    M --> H
```

## 16. Example: Evaluating Access Control Effectiveness

An organization stores customer data in a CRM system. The control objective is that only personnel with business need and approval may access data; permissions must be reviewed and revoked when no longer needed.

### Design

The process requires direct managers to confirm need, data owners to approve sensitive access, IAM to provision by role, and permissions reviewed quarterly. Vendor accounts and emergency accounts have separate procedures.

Evaluators check whether provisioning criteria are clear, roles defined, approvers authorized, and revocation deadlines stated. If the process omits service accounts, that is a design gap.

### Implementation

Reconcile the CRM account inventory with IAM and vendor lists. Configuration checks show most employee accounts are centrally managed, yet some legacy support accounts remain outside the workflow.

Control coverage is incomplete. Identify permissions of out-of-scope accounts and arising risks.

### Operation

Sample provisioning requests, permission changes, and quarterly review outcomes. Some records have full approvals and matching actual permissions. However, one request had permissions granted prior to final approval; one transferred employee's account retained old permissions after the review cycle.

Deviations show inconsistent operation. The team must determine whether the cause is role-transfer workflows not linking to IAM, approvers not being notified, or tools failing to auto-update permissions.

### Conclusion and actions

The control has fundamentally suitable design yet incomplete implementation and operational deviations. The conclusion may be partially effective. Actions include onboarding legacy accounts into IAM, automating permission updates from HR data, blocking pre-approval provisioning, and retesting next period.

Only after actions are deployed, tested, and evidenced does the organization have basis to raise the effectiveness rating.

## 17. Example: Evaluating Backup and Recovery Control Effectiveness

An order processing service must preserve data and operations during malware or system failures. Declared controls include daily backups, isolated backup copies, and recovery procedures.

Design evaluation checks whether backup frequency meets RPO, copies are isolated from primary environments, deletion rights are restricted, and recovery procedures include integrity checks.

Implementation evaluation verifies which servers, databases, and dependent services are actually backed up, where copies reside, and which accounts hold access. Operating evaluation checks job histories, failure alerts, error handling, and restore test results.

A "backup job successful" report is insufficient to prove services can recover within RTO/RPO. Test actual restoration, data consistency, recovery time, and dependent services. If backup jobs run on schedule yet restoration has never been tested, the organization can confirm jobs run yet lacks sufficient evidence of recovery effectiveness.

## 18. Reporting Results and Tracking Metrics

A control evaluation report should contain enough information for others to understand objectives, scope, criteria, methods, evidence, deviations, and conclusions.

### Fields in the record

| Field | Content to Record |
|---|---|
| Control ID and name | Unique identifier and clear name |
| Control objective | Control outcome to achieve |
| Related risk | Risk ID and scenario |
| Owner / performer | Accountable role and operator |
| Scope and period | Systems, assets, users, locations, and timeframe |
| Criteria | Conditions to conclude pass or fail |
| Design | Assessment of suitability and exceptions |
| Implementation | Configuration status and coverage |
| Operation | Methods, population, samples, results, and deviations |
| Evidence | Docs, logs, records, test results, and storage location |
| Dependencies / limitations | Data, systems, people, vendors, and assumptions |
| Conclusion | Effective, partially effective, ineffective, or not enough evidence |
| Actions | Causes, measures, owner, deadline, and verification criteria |
| Risk impact | Basis to update likelihood, impact, or residual risk |

### Tracking metrics

| Metric | Meaning | Note |
|---|---|---|
| % of critical controls with owners | Clarity of accountability | Verify owners genuinely accept accountability |
| % of controls implemented across required scope | Coverage | Denominator must rely on complete asset inventories |
| % of on-time executions | Frequency compliance | Clearly define what counts as on-time |
| % of samples with deviations | Operating effectiveness signal | Interpret per sampling method and deviation severity |
| Count of unresolved exceptions | Remaining gaps | Analyze severity and duration |
| % of controls with full evidence | Verifiability of activity | Evidence must match objectives and periods |
| % of verified actions | Closure of gaps with evidence | Do not rely solely on self-reported status |
| Count of critical control failures | Signals of degradation or bypass | Analyze causes and impacts |

Metrics need definitions, data sources, scope, frequency, owners, and action thresholds. Do not measure only form completion rates; a control may be logged 100% complete yet still fail to treat the right risk.

## 19. Remediation and Re-Verifying Effectiveness

When deficiencies are found, identify causes and corresponding treatments. Corrective actions should contain:

- Description of deficiency and related risk.
- Root cause and affected scope.
- Short-term measures to limit risk while awaiting long-term fixes.
- Corrective actions and expected outcomes.
- Owner, performer, resources, and deadline.
- Evidence required to verify completion.
- Retesting criteria and action closure conditions.

Do not close an action merely because an owner updates status to "Done." Accountable personnel must verify configurations, records, or test results showing the control improved. For periodic controls, tracking several execution cycles may be needed before concluding effectiveness has stabilized.

If critical controls are ineffective and risk is high, consider interim measures, operational limits, or escalation within authority. Risk acceptance must be decided separately, with justification and expiration; it must not be inferred from delayed corrective actions.

## 20. Common Mistakes

- **Equating policies with effectiveness:** documents state requirements, whereas effectiveness must be verified via implementation and operation.
- **Only interviewing performers:** verbal statements must be corroborated against records, logs, configurations, or observation.
- **Testing only a single point in time:** point-in-time snapshots do not prove consistent operation across the whole period.
- **Failing to define populations:** test samples may omit unlisted accounts, systems, or transactions.
- **Conflating design and operation:** a steadily executed process can still fail to treat the right risk.
- **Ignoring dependencies:** controls can fail due to related data, systems, or vendors.
- **Automatically lowering risk scores upon seeing controls:** evaluate evidence and real impact before adjusting risk levels.
- **Treating compensating controls as equal to primary controls:** evaluate risk reduction and limits separately.
- **Ignoring recurring minor deviations:** many small exceptions may signal systemic design flaws or resource shortages.
- **Closing actions upon commitments alone:** verify controls are deployed and operating per criteria.
- **Not updating upon change:** controls can degrade when assets, architectures, permissions, or threat landscapes shift.

## 21. Applying Evaluation to a Control

When evaluating a specific control, responsible personnel can sequentially answer:

1. What are the control objective and related risk scenario?
2. What are the scope, evaluation period, and population to test?
3. Does design fit the cause or event to address?
4. Is the control deployed across the entire required scope?
5. Who owns, executes, and monitors it, and at what frequency?
6. What evidence proves activity during the evaluation period?
7. Are testing methods and samples sufficient to support conclusions?
8. Are there deviations, dependencies, limitations, or compensating controls?
9. What are the conclusions on design, implementation, and operation?
10. How do deficiencies affect residual risk?
11. Who is accountable for remediation, by what deadline, and how is it verified?

Control effectiveness indicates whether governance and technical measures truly achieve objectives in operational environments. By separately evaluating design, implementation, and operation; using clear criteria; inspecting suitable evidence; examining deviations and dependencies; and linking results to residual risk, organizations gain a basis to sustain or improve controls, prioritize resources, and justify governance decisions.
