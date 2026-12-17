# Control Monitoring

An information security control may be designed properly yet gradually lose effectiveness as systems change, staff fail to follow procedures, input data is incorrect, or alerts go unhandled. Therefore, organizations must track control activities throughout their operational lifecycle to know whether controls are executing as intended and continuing to help manage risk.

**Control monitoring** is the activity of collecting, reviewing, and evaluating information about the design, implementation, and operation of controls to identify deviations, trends of declining effectiveness, and remediation needs. Monitoring helps control owners detect issues promptly, supplies information to risk owners, and generates evidence for leadership, risk governance, and audit.

In the SECURITY_GOVERNANCE_RISK module, control monitoring connects control objectives with practical operation: organizations identify assets and risks, select treatment measures, assign accountable owners, track outcomes, and assess residual risk. This lesson presents how to design monitoring activities with clear objectives, metrics, evidence, alert thresholds, and deviation handling processes.

## 1. What is Control Monitoring?

Control monitoring is the process of determining whether a control:

- Is deployed on the right defined systems, data, processes, and scope.
- Is executed per design, by the right people, at the right frequency, and under the right conditions.
- Achieves its control objective and addresses the related risk scenario.
- Has complete, reliable, and retrievable evidence.
- Remains suitable as assets, technology, processes, vendors, or threats change.
- Exhibits deviations, exceptions, weaknesses, or trends that increase residual risk.

For example, a backup control may be described as "transaction data must be backed up on schedule and recoverable within approved limits." Monitoring does not merely check whether the system ran a backup job. It must check whether data scope is complete, jobs succeeded, copies are protected, restore tests meet requirements, and errors are resolved on time.

Monitoring typically occurs in daily operations or periodically. It can use automated alerts, reports, manual reviews, sample checks, testing, or independent assessments. The approach depends on risk level, control nature, and data collection capability.

Monitoring is not about collecting as many metrics as possible. Each monitoring activity must answer a governance question: what information tells us whether the control is meeting or failing its objective, who must act, and when must escalation occur?

## 2. Distinguishing Control Monitoring from Security Monitoring and Audit

These activities may share data sources yet differ in focus and scope.

| Activity | Focus | Example |
|---|---|---|
| Control monitoring | Is the control designed and operated to achieve its objective? | Tracking on-time access review completion rates and unresolved improper permissions |
| Security monitoring | Do systems show signs of suspicious events or behaviors? | Analyzing anomalous login alerts and malware indicators |
| Control testing | Does the control meet criteria within a specific test scope and period? | Sampling access provisioning records to verify prior approval |
| Risk assessment | How has current or residual risk changed? | Reassessing likelihood and impact after a control fails |
| Internal audit | Are governance, risk, and controls established and operating appropriately within audit scope? | Independently evaluating the access management process and evidence quality |

Security monitoring can generate input alerts for control monitoring. For example, numerous alerts on privileged accounts may indicate that access management or access monitoring controls need re-evaluation. Conversely, control monitoring may detect that a system is not sending complete logs, reducing security monitoring capability.

Control testing usually has a more specific scope, methodology, period, and criteria. Testing results can feed into continuous monitoring or periodic evaluations. Internal audit must maintain independence per organizational policy; a control owner cannot substitute self-certification of control effectiveness for independent evaluation.

## 3. What Aspects Should Be Monitored?

A comprehensive monitoring program should examine design, implementation, operation, and outcomes.

### 3.1. Design Suitability

Check whether the control still addresses the right risk scenario. Questions to ask:

- Is the control objective still aligned with assets and business goals?
- Does the scope cover critical systems, environments, and data?
- Are the frequency and execution method sufficient to reduce risk?
- Are responsibilities, authorities, and escalation mechanisms clear?
- Does the control rely on assumptions or data that have changed?

For example, an access review process designed for an internal application may become insufficient when the application is opened to vendors and external users. The control objective may remain valid, yet the scope and monitoring criteria need updating.

### 3.2. Implementation Status

Verify whether the control is deployed across the entire intended scope. Examine:

- Which systems have enabled the control?
- Are any assets omitted?
- Does actual configuration match design?
- Have operating personnel been trained and granted needed permissions?
- Are technical and vendor dependencies ready?

A policy may mandate MFA for all admin accounts, yet if some legacy systems are not integrated, the objective is not fully implemented. Reports must clearly show uncovered scope.

### 3.3. Operating Effectiveness

Check whether the control is executed on schedule and produces outcomes as designed. Examples:

- Are access provisioning requests approved before execution?
- Are access review reports confirmed by managers and improper permissions remediated?
- Do backup jobs run on schedule and are errors fixed?
- Are alerts triaged and resolved within deadlines?
- Are configuration changes tested and logged?

Evidence from multiple points in time or multiple samples aligned with control frequency must be examined. A single successful execution does not prove a control is always effective.

### 3.4. Outcomes on Risk

A control may be executed per procedure yet still fail to achieve outcomes if design is insufficient or the environment changed. Therefore, monitoring must examine impacts on likelihood, consequence severity, and residual risk.

For example, a high backup success rate paired with repeatedly failing restore tests shows recovery objectives are unmet. Similarly, an on-time access review completion rate has limited meaning if improper permissions are identified yet never revoked.

## 4. Forms of Monitoring

Multiple forms can be combined to fit risk levels and control characteristics.

| Form | Execution Method | Suitable When |
|---|---|---|
| Continuous or near real-time monitoring | Systems collect events, check conditions, and trigger alerts | Control has machine-readable data and requires rapid detection |
| Frequent monitoring | Operators check reports, queues, statuses, or exceptions on short schedules | Activity occurs daily or fluctuates frequently |
| Periodic review | Control owners or managers review results weekly, monthly, or quarterly | Control has a clear cycle or requires trend assessment |
| Control self-assessment | Units self-assess design, operation, and evidence against questionnaires or criteria | Perspective from activity-owning units is needed |
| Sample testing | Select a sample of records or transactions and test against criteria | Quality of execution within a period needs verification |
| Independent assessment | A function with independent assurance duties tests within assigned scope | Critical controls, assurance requirements, or objective evaluation needed |

Automated monitoring increases coverage and detection speed, yet quality depends on data sources, configurations, rules, and alert handling. Manual monitoring can understand context better yet is vulnerable to workload, errors, and inconsistency.

Do not use a single form for every control. A transaction approval control may require automated monitoring and sample checks; a vendor assessment control may require periodic record reviews and reviews upon contract changes.

## 5. Designing a Monitoring Plan for Each Control

Before choosing tools or metrics, define monitoring questions and required evidence. A minimum plan should contain these components:

| Component | Content to Define |
|---|---|
| Control ID and name | Unique identifier and short description |
| Control objective | Outcome to achieve |
| Related risk | Affected scenario and assets |
| Control owner | Accountable role |
| Monitoring performer | Person or team collecting and reviewing data |
| Scope | Systems, data, units, environments, and assessment period |
| Criteria | Pass conditions, fail conditions, and permitted exceptions |
| Data sources | Logs, reports, HR systems, tickets, configurations, or records |
| Method | Automated, review, sampling, testing, or hybrid |
| Frequency | Continuous, event-driven, daily, weekly, monthly, or periodic |
| Metrics and thresholds | Formulas, alert levels, and corresponding actions |
| Evidence | Results, timestamps, validators, and storage location |
| Escalation | Notification recipients, response deadlines, and decision levels |
| Plan review | Timing or events requiring monitoring plan updates |

The plan must tie to the control objective. If the objective is detecting anomalous privileged access in a short time, checking quarterly reports alone will not suffice. If the objective is confirming vendor assessments before contract renewal, continuous monitoring of every transaction may be unnecessary.

### Example monitoring plan for an access provisioning control

| Item | Illustrative Design |
|---|---|
| Control ID | AC-PROV-01 |
| Objective | Only personnel with business need and valid approval are granted privileged access |
| Scope | Admin accounts on production systems |
| Owner | IAM manager |
| Data sources | Access request system, account inventory, and IAM logs |
| Metrics | % of requests with prior approval; count of orphaned privileged accounts |
| Method | Automated data reconciliation and record sample checks |
| Frequency | Event-driven alerts; formal monthly review |
| Evidence | Requests, approvals, reconciliation results, deviation lists, and actions |
| Escalation | Critical deviations or unowned privileges escalate to risk owner and authorized management |

Frequencies and thresholds in this example are illustrative. Organizations must set them according to risk appetite, criticality, and internal requirements.

## 6. Metrics Used in Control Monitoring

Metrics turn control objectives into trackable information. Distinguish among metric groups.

**KPIs (Key Performance Indicators)** measure activity execution level or output. Example: percentage of access requests processed on time.

**KRIs (Key Risk Indicators)** reflect exposure levels or risk trends. Example: count of unowned privileged accounts or overdue unrevoked access permissions.

**KCIs (Key Control Indicators)** reflect control health or effectiveness. Example: percentage of control tests passing criteria, backup job success rate, or percentage of alerts handled on time.

Naming and grouping may vary across organizations. What matters is clearly defining purpose, formula, scope, data sources, and actions when metrics change.

### 6.1. Building Verifiable Metrics

A metric requires:

- Name and measurement purpose.
- Numerator, denominator, or calculation rule.
- Units and scope.
- Data sources and cutoff time.
- Update frequency.
- Metric owner and validator.
- Normal, warning, and action thresholds.

For example, "access review completion rate" can be calculated as:

```text
Completion rate =
(Number of in-scope systems completing review on time
 / Total number of systems due for review) x 100%
```

It is necessary to define what "complete" means. Simply sending a report to managers is not enough; manager confirmation, assigned remediation for deviations, and action closure evidence may be required. If the denominator excludes systems missing from the inventory, the metric can create a false sense of security.

### 6.2. Do Not Interpret Metrics Out of Context

A 99% rate may be acceptable for low-criticality activities yet insufficient for controls protecting critical assets. Falling alert counts may indicate a stable environment, or they may indicate lost log sources or disabled detection rules.

Consider:

- Trends across multiple periods.
- Scope and data completeness.
- Severity of remaining exceptions.
- Causes of changes.
- Quality and reliability of measurement sources.
- Impact on objectives and risks.

## 7. Thresholds, Alerts, and Escalation

Metrics are only useful when paired with clear thresholds and actions. Three levels can be designed:

- **Normal:** control operates within limits; continue scheduled monitoring.
- **Warning:** metric approaches limits, shows signs of degradation, or deviations arise requiring investigation.
- **Critical:** critical control fails, approval conditions are breached, or risk exceeds limits; prompt action and escalation required.

Example for termination access revocation control:

| Level | Illustrative Condition | Action |
|---|---|---|
| Normal | Permissions revoked within defined deadline with evidence | Archive results and continue monitoring |
| Warning | Some requests near overdue or HR data out of sync | Control owner verifies and requests remediation |
| Critical | Departed employee's account still accesses critical systems | Restrict or revoke access immediately per procedure, assess impact, and escalate |

Thresholds must reflect objectives and risk levels. Do not set thresholds merely because a tool has default settings. When critical events occur, trigger incident response if appropriate; control monitoring does not replace response.

### Escalation rules

Escalation procedures should specify:

1. Who receives the alert first?
2. Who verifies accuracy and severity?
3. What is the maximum response time?
4. When must the risk owner or leadership be notified?
5. Who has authority to halt operations, restrict permissions, or accept residual risk?
6. Where are evidence and decisions stored?

Backup mechanisms are needed when the primary recipient fails to respond. For critical controls, lacking on-call coverage or backups is itself an operational risk requiring review.

## 8. Collecting and Evaluating Evidence Quality

Monitoring must rely on verifiable evidence. A status report or verbal confirmation can be an input, yet confidence depends on source, generation method, and testability.

### 8.1. Evidence Sources

| Source | Example | What to Check |
|---|---|---|
| System logs | Login logs, config changes, backup jobs | Logging scope, timestamps, integrity, and retrievability |
| Workflow systems | Requests, approvals, tickets, and corrective actions | Performer, timestamp, status, and change history |
| Automated reports | Configuration compliance, endpoint status, or IAM reports | Report generation rules, coverage, and excluded data |
| Manual records | Review minutes, confirmation lists, checklists | Preparer, approver, date, and basis |
| Test results | Restore tests, config checks, or transaction sampling | Method, scope, criteria, and outcomes |
| Third-party sources | Assurance reports, incident notices, and service records | Report scope, coverage period, and limitations |

### 8.2. Assessing Reliability

When using evidence, examine:

- **Relevance:** does evidence directly support conclusions about the control objective?
- **Completeness:** does it cover the entire assessment scope and period?
- **Accuracy:** has data been reconciled or reasonableness-checked?
- **Timeliness:** does evidence reflect the state within the period under assessment?
- **Integrity:** can data tampering or omissions be detected?
- **Traceability:** can source, creator, timestamp, and history be identified?

A screenshot may illustrate configuration at a single point in time yet fail to prove the configuration held throughout the period. To conclude on continuous operation, sufficient data sources and history are needed for verification.

### 8.3. Retaining Evidence

Records should include control ID, monitoring period, scope, data sources, performer, reviewer, results, deviations, actions, and completion date. Access to evidence must be restricted based on business need and retention policy.

Do not store more sensitive data than necessary. Reference IDs, pseudonymized data, or limited extracts can be used to support verification, depending on requirements and policy.

## 9. Sampling in Monitoring Activities

It is not always possible to check every transaction or record. Sampling allows evaluating a portion of activity at reasonable cost, yet conclusions must reflect sample limitations.

Methods available:

- **Random sampling:** every item in the population has a chance of selection via a defined method.
- **Risk-based sampling:** prioritizing transactions, systems, accounts, or timeframes with higher risk.
- **Stratified sampling:** dividing the population into groups such as critical systems, permission types, or units, then sampling from each group.
- **Full population testing:** suitable when the population is small or automated controls can reconcile completely.

When planning sampling, define:

1. The population to test and the source generating it.
2. Time period and sampling unit.
3. Selection method and sample size.
4. Pass/fail criteria.
5. Handling of exceptions and sample expansion.
6. Limitations of conclusions.

For example, testing 25 access provisioning records in a quarter helps detect deviations, yet does not automatically prove all records are compliant. If many errors or high-severity errors are found, consider expanding the sample, analyzing root causes, and reassessing control scope.

Do not pick samples solely from easily accessible records or let operators self-select without rules, as samples may be biased. If the input population is incomplete, sampling results are also unreliable.

## 10. Deviation Analysis and Control Issue Management

Monitoring does not end when a deviation is found. Causes, impact severity, accountability, and remediation must be determined.

### 10.1. Classifying Deviations

Deviations can be classified by nature:

- **Missing implementation:** control not applied to part of the scope.
- **Non-execution:** activity that should have run was skipped.
- **Improper execution:** actions taken did not follow criteria or procedures.
- **Insufficient evidence:** cannot verify the activity occurred.
- **Inadequate design:** control fails to address risk or is no longer suitable.
- **Dependent control failure:** data source, vendor, or supporting system failed.
- **Out-of-bounds exception:** variance outside approved scope or expiration.

Classification helps pick appropriate actions. Missing evidence may require checking data sources and storage; inadequate design may require changing the control; failed controls in high-impact situations may require urgent handling.

### 10.2. Root Cause Evaluation

Do not simply write "employee forgot." Look at deeper causes:

- Is the process overly complex or lacking clear accountability?
- Do staff have adequate time, skills, and authority?
- Do tools route alerts to the right person?
- Is input data complete and accurate?
- Are there competing priorities or resource shortages?
- Does control design create error-prone manual steps?
- Did system changes cause the control to be bypassed?

Root cause analysis prevents errors from recurring and avoids blaming individuals when issues stem from design or governance.

### 10.3. Remediation Plan

A corrective action should include:

| Field | Content |
|---|---|
| Issue ID | Unique identifier linked to the control |
| Deviation description | What failed criteria and affected scope |
| Severity | Impact, risk level, and urgency |
| Cause | Direct cause and root cause |
| Immediate action | How to limit risk while awaiting remediation |
| Long-term action | Changes to design, process, tools, or resources |
| Owner | Person accountable for completion |
| Deadline | Execution milestones and completion date |
| Closure evidence | Test results confirming action effectiveness |
| Verifier | Person checking results post-remediation |

Closing a ticket does not mean the issue is fixed. Verify that the action was deployed, the control is operating again, and risk has been assessed.

## 11. Linking Monitoring Results to Residual Risk

Control monitoring supplies inputs for risk assessment. When controls work well, likelihood or impact may decrease per defined assumptions. When controls fail, current risk may rise.

Examples:

- Slow access revocation controls increase how long improper accounts can retain access.
- Backup control failures increase the risk of unrecoverable data.
- Incomplete log monitoring scope reduces detection and investigation capability.
- Weak change management increases misconfiguration or unauthorized change risks.

When deviations occur, risk owners must revisit likelihood, impact, and risk ratings per organizational methodology. Do not automatically keep prior risk scores if evidence shows controls are no longer operating.

If risk exceeds appetite or limits, escalate and consider treatment options: mitigate, avoid, transfer, or accept within authority. Decisions require justification, deadlines, and accountable owners. Having a future remediation plan does not automatically reduce current risk.

## 12. Roles in Monitoring Activities

Effective monitoring requires delineating responsibilities among owners, performers, evaluators, and decision-makers.

| Role | Responsibilities |
|---|---|
| Control owner | Defines monitoring plan, ensures resources, reviews results, and addresses deviations |
| Control operator | Executes activities, retains evidence, and reports errors |
| Monitoring performer | Collects and reconciles data, runs checks, and compiles reports |
| Risk owner | Assesses overall impact, decides or proposes residual risk treatment |
| GRC / Risk team | Develops methodology, aggregates indicators, tracks exceptions, and escalates |
| Security Operations (SOC) | Monitors security events and provides related alerts |
| Independent testing / assurance | Evaluates within appropriate independent scope and methodology |
| Authorized leadership | Decides resources, accepts risk above thresholds, or resolves critical issues |

One person may hold multiple roles in small organizations, yet responsibilities must be documented and conflicts of interest managed. Operators should not independently self-certify effectiveness of their own work when assessments require independence.

### Illustrative RACI for control monitoring

| Activity | Control Owner | Operator | GRC | Risk Owner | Independent Evaluation |
|---|---|---|---|---|---|
| Develop monitoring plan | A/R | C | C | C | I |
| Execute control | A | R | I | I | I |
| Collect data and evidence | A | R | C | I | I |
| Review metrics and deviations | A/R | C | C | I | I |
| Assess impact on risk | C | I | C | A/R | I |
| Track remediation | A | R | C | C | I |
| Independent testing | I | I | C | I | A/R |

RACI must be adjusted to actual governance models and delegation of authority. An activity needs clear accountability; the table does not replace authority rules and handling procedures.

## 13. Monitoring Automation and Limitations

Automation increases coverage, reduces repetitive tasks, and detects deviations faster. Examples include:

- Reconciling accounts against HR data to detect invalid accounts.
- Checking system configurations against approved standards.
- Collecting backup statuses and alerting on failed jobs.
- Tracking patch deadlines and exceptions.
- Reconciling production changes against approved requests.
- Aggregating metrics from ticketing, IAM, SIEM, and asset management platforms.

However, automation has limitations:

- Missing or faulty source data yields faulty outputs.
- Monitoring rules go un-updated when systems change.
- Too many alerts cause fatigue and slow resolution.
- Service accounts or integrations may encounter permission errors.
- Some criteria require contextual judgment and human reasoning.
- Monitoring tools can become dependencies or new risk sources.

Therefore, manage monitoring tools themselves: control access, configuration changes, check data sources, track collection health, and validate alerts. Periodically test whether monitoring systems miss events or produce false positives.

## 14. Monitoring Vendor and Third-Party Controls

When part of a control is operated by a vendor, organizations must still track whether services meet relevant objectives and commitments.

Examine:

- Service scope and responsibilities delineated in contracts.
- Which controls the vendor executes and which the organization must execute itself.
- Which services and periods vendor assurance reports cover.
- Exceptions, findings, and corrective actions in reports.
- Notification mechanisms for incidents, changes, and service degradation.
- SLA metrics, response times, and resolution outcomes.
- Audit rights, evidence requests, and escalation mechanisms.
- Dependency risks, subcontractors, and service termination capability.

A certification or assurance report does not automatically prove all organizational controls are effective. Check scope, reporting period, exceptions, customer responsibilities, and controls the organization must deploy itself.

For example, a cloud provider may be accountable for physical infrastructure protection, while the customer remains accountable for permission configurations, data classification, key management, and monitoring activity on its own accounts. Monitoring plans must reflect these responsibility boundaries.

## 15. Monitoring Reports for Management and Audit

Reports should help recipients understand control status, risk trends, and decisions required. A periodic report may cover:

| Content | Questions to Answer |
|---|---|
| Monitoring scope | How many critical systems, units, and controls were covered? |
| Control status | Which controls pass, fail, are unimplemented, or lack evidence? |
| Metrics and trends | How have metrics changed across periods? |
| Deviations and findings | Which deviations are critical or recurring? |
| Residual risk | Have any risks increased or exceeded appetite/limits? |
| Corrective actions | Who owns them, what are the deadlines, and current progress? |
| Exceptions | Which exceptions are expiring soon, overdue, or breaching conditions? |
| Decisions needing support | What budget, control changes, escalations, or risk acceptances are needed? |

Leadership reports should focus on risks, trends, impacts, and decisions. Operator reports need more detail on errors, tickets, data sources, and actions. Audit records require traceability from conclusions to criteria, data sources, test samples, evidence, and validators.

Do not present aggregate percentages alone while hiding critical exceptions. A control with a 99% pass rate may still harbor a critical deviation involving admin accounts or sensitive data. Present both overall figures and critical exceptions.

## 16. Practical Example: Monitoring Backup and Recovery Controls

An online service enterprise must protect transaction data and customer records. The control objective is ensuring critical data is backed up, protected, and recoverable within approved RTO/RPO limits.

### 16.1. Defining Monitoring Questions

A "backup job succeeded" metric is insufficient. The plan must answer:

- How many critical systems are in scope?
- Is backed-up data complete and on schedule?
- Are copies protected and appropriately isolated?
- Do restore tests meet RTO/RPO?
- How are backup and restore errors handled?
- Have any system changes caused backup scope gaps?

### 16.2. Metrics and Evidence

| Metric | Source | Frequency | Evidence |
|---|---|---|---|
| Backup job success rate | Backup platform | Daily | Job logs and error lists |
| % of critical systems with valid backups | Asset inventory and backup platform | Weekly | Scope reconciliation report |
| Restore test pass rate | Test records | Per approved schedule | Test minutes, timings, and results |
| Actual restore time vs. RTO | Recovery records | Each test or incident | Timestamps and confirmation results |
| Data loss vs. RPO | Data records and restore results | Each test or incident | Reconciliation minutes |
| Count of overdue unresolved errors | Ticketing and alert systems | Daily | Ticket list and handling history |

### 16.3. Handling Failed Results

Suppose reports show 98% backup job success, yet a critical transaction database lies in the remaining 2% with no valid backup. The control cannot be concluded as passing based solely on the overall rate.

The control owner must verify affected data, time since last successful backup, restore capability, and failure cause. The risk owner must evaluate operational impact, determine whether interim measures or escalation are needed, and decide residual risk treatment within authority.

Post-remediation, verify jobs resume operating and perform appropriate restore testing. Close the issue only when evidence confirms outcomes, not merely because a ticket transitioned to complete.

## 17. Common Mistakes

**Tracking only activity counts.** Counts of checks or generated reports do not prove controls achieve objectives. Evaluate outcomes and evidence quality.

**Relying on a single aggregate metric.** Good rates can mask a critical deviation. Analyze by criticality and exceptions.

**Failing to define denominators.** Completion rates can be skewed if asset inventories or transaction populations are incomplete.

**Treating alerts as resolution.** Alerts are merely signals. Human verification, action, and closure evidence are needed.

**Setting the same frequency for all controls.** Frequency must reflect risk levels, rate of change, and control objectives.

**Relying solely on self-attestation.** Attestations need supporting data and checks; critical controls may require independent evaluation.

**Not managing monitoring data quality.** Missing or faulty sources render monitoring outcomes unreliable.

**Not linking findings to risk.** Deviations must be evaluated for impacts on likelihood, impact, and residual risk.

**Closing issues upon ticket completion.** Verify corrective actions are effective and controls meet objectives again.

**Not reviewing monitoring plans.** System, asset, vendor, and threat changes can make old metrics or methods unsuitable.

## 18. Case Study Exercise

An e-commerce company has an access review control for customer data. Unit managers must confirm staff permissions monthly; IAM executes changes; SOC monitors access alerts. Monthly reports show 100% of units submitted confirmations, yet sample checks detect several transferred employees still retaining old permissions. Several revocation requests were created yet remain incomplete.

### Tasks

1. Identify the control objective and related risks.
2. Explain why "100% of units submitted confirmations" does not prove control effectiveness.
3. Propose at least three monitoring metrics with clear formulas or definitions.
4. Identify data sources and evidence to reconcile.
5. Classify the deviations and identify immediate actions.
6. Define the roles of control owner, control operator, risk owner, and GRC.
7. Propose alert thresholds and escalation conditions.
8. State conditions to check before closing corrective actions.

### Analysis Hints

The control objective could be: access to customer data must align with current roles and business needs; inappropriate permissions must be detected and revoked within defined timeframes.

The 100% confirmation submission metric only measures form submission. It does not prove accurate review content, detected deviations, or revoked permissions. Add:

- % of in-scope accounts confirmed by managers on time.
- Count of improper permissions detected and % revoked on time.
- Time from HR change to permission update.
- Count of overdue revocation requests.
- % of sampled records with complete approval and processing evidence.

Data sources to reconcile include HR systems, actual account and permission lists, review records, IAM tickets, and access logs. Control owner is accountable for design and effectiveness; IAM executes revocations; risk owner assesses overall impact; GRC tracks indicators and escalates.

For accounts accessing sensitive data without business need, prioritize verification and revoke or restrict permissions per process. Then evaluate whether the accounts used permissions during the inappropriate window, retain evidence, and confirm remediation. Do not close the issue merely because a ticket completed if actual permissions have not been verified.

## 19. Self-Check Knowledge Quiz

**Q1.** What is the purpose of control monitoring?

- A. Only counting security alerts.
- B. Determining whether controls are designed, implemented, and operated to achieve their objectives.
- C. Replacing all audit activities.
- D. Only confirming operators completed forms.

Answer: **B**. Monitoring must evaluate design, scope, operation, evidence, and impact on risk.

**Q2.** Why is a high backup job success rate insufficient to prove recovery capability?

Suggested answer: Job success does not guarantee backups are complete, intact, or recoverable within RTO/RPO limits. Restore testing and scope verification are needed.

**Q3.** How do KRIs differ from KPIs in monitoring?

Suggested answer: KPIs measure activity execution or output; KRIs reflect exposure levels or risk trends. A metric may be classified differently depending on organizational usage and definition.

**Q4.** When a critical control fails, should we wait until the next reporting period?

Answer: **No**. Verify, limit impact, escalate, and trigger appropriate handling immediately per defined severity and deadlines.

**Q5.** Why must the population be defined before sampling?

Suggested answer: If the population is missing or flawed, samples will not represent the scope under evaluation and conclusions may be misleading.

**Q6.** What conditions are required before closing a control issue?

Suggested answer: Actions implemented, cause addressed, control operating again, evidence verified, and residual risk assessed.

---

Control monitoring helps organizations know whether designed measures actually work under operating conditions. When monitoring plans align with objectives, risks, metrics, evidence, thresholds, and remediation accountability, organizations can detect effectiveness degradation early, remediate deviations with evidence, and supply reliable information for residual risk decisions.
