# Detective Control

## Introduction: Timely Detection Enables Action

An employee logs into the customer data management system at midnight from a location never seen in their access history. The login itself might be legitimate: the employee could be traveling or using a new network. However, if the account proceeds to download thousands of records within minutes, alter access permissions, and create a new login session, the sequence of behaviors may indicate account compromise. If the organization only stores logs without detection rules, operators may miss the anomaly. If an alert is generated without anyone triaging it, the event may persist. If the alert is detected, triaged, and routed to the right response team in time, the organization has an opportunity to limit access scope, preserve evidence, and reduce consequences.

A **detective control** is a measure designed to identify, determine, or signal that an event, deviation, behavior, or inappropriate state has occurred or is occurring. Detective controls help an organization recognize that a risk may have materialized, another control is not working as intended, or a condition requires investigation.

In the **SECURITY_GOVERNANCE_RISK** module, detective controls are a component of the control framework that monitors exposure and detects signs of operational risk. These controls may rely on logs, technical alerts, data reconciliation, manual reviews, transaction monitoring, or independent inspections. Their value depends on accurate, sufficiently rapid detection, clear accountability, and a follow-up handling process.

An alert does not automatically prove an incident; a log entry does not automatically prove the organization detected an event. A detective control is effective only when it recognizes the condition to be observed, routes the signal to the right person or system, and produces evidence for handling, evaluation, and improvement.

## 1. What Is a Detective Control?

A detective control is a control aimed at identifying an event or deviation after it begins occurring or after an inappropriate condition has emerged. Controls can operate continuously, on a schedule, via sampling, or when triggered by a specific condition.

Information security examples:

- A SIEM detects multiple failed login attempts followed by a successful login from the same account.
- An EDR alerts on suspicious process behavior on a workstation.
- DLP detects a file containing sensitive data being sent to an unauthorized address.
- The IAM team performs periodic reviews and discovers a transferred employee's account still retains old permissions.
- The finance team reconciles balances or transactions and detects anomalous record modifications.
- The operations team checks backup logs and discovers several consecutive failed backups.
- The supplier management team reviews service reports and identifies downtime exceeding commitments.

A detective control typically comprises several elements:

1. **Observed target:** systems, accounts, data, transactions, processes, or states to monitor.
2. **Evidence source:** logs, telemetry, reports, reconciliation outputs, or inspection records.
3. **Detection criteria:** conditions, thresholds, behavioral patterns, or rules defining deviations.
4. **Notification mechanism:** alerts, tickets, exception reports, or notifications to accountable parties.
5. **Triage and handling workflow:** verification, investigation, escalation, remediation, or alert closure.
6. **Operational evidence:** input data, detection outputs, timestamps, responders, and actions taken.

If an essential component is missing, the control may create a false sense of security without helping the organization recognize and address risks in time.

## 2. Distinguishing Detective Controls from Preventive and Corrective Controls

Within a control framework, preventive, detective, and corrective describe different objectives. They frequently complement one another in a defense chain.

| Control Type | Primary Objective | Question | Example |
| --- | --- | --- | --- |
| Preventive control | Prevent an event from occurring or reduce its likelihood | How do we stop the behavior or deviation? | MFA, least privilege, pre-change approval |
| Detective control | Identify an event or deviation that occurred or is occurring | How do we know something abnormal appeared? | Anomalous login alerts, log reviews, transaction reconciliation |
| Corrective control | Fix root causes or recover after an event | How do we remediate and return operations to a proper state? | Access revocation, patching, data restoration, config remediation |

For example, MFA is a preventive control aimed at reducing account takeover via a single password. Anomalous login monitoring is a detective control. Procedures to lock accounts, revoke sessions, and reset credentials are corrective or response actions. The three activities must link together, yet they should not be documented as a single control if their objectives, owners, and evidence differ.

### 2.1. Detection Does Not Equal Prevention

Detective controls typically recognize events after an action has begun. They do not necessarily stop the initial unauthorized access, the first erroneous transaction, or the initial unauthorized viewing of data.

However, timely detection can limit consequences if findings trigger appropriate action. For example, early detection of a compromised account followed by session termination can stop an attacker from moving across additional systems. This impact-reduction capability depends on detection speed, response time, remediation authority, and isolation capability.

### 2.2. Detection and Continuous Monitoring

Continuous monitoring is a way of organizing oversight activities. Detective controls can be performed continuously by tools or periodically by humans. A quarterly access review remains a detective control even though it does not run in real time.

Avoid using the phrase "continuous monitoring" if data sources are only reviewed on a schedule or alerts carry significant latency. Descriptions must accurately reflect actual frequency and scope.

## 3. Role of Detective Controls in Risk Management

**Early event detection.** Controls help organizations spot anomalous behavior, errors, violations, or control degradation before consequences spread.

**Validating preventive controls.** Detection data indicates whether preventive controls are being bypassed, failing, or carrying exceptions.

**Limiting consequences.** When alerts are handled promptly, organizations can lock accounts, isolate devices, halt transactions, or initiate incident response.

**Providing data for risk assessments.** Events, near misses, and alert trends can alter assessments of likelihood, impact, and residual risk.

**Supporting compliance and accountability.** Logs, review reports, and alert records show which requirements the organization monitored, across what scope, and how deviations were addressed.

**Identifying systemic issues.** Repeated alerts of the same type may indicate weak processes, recurring misconfigurations, or unsuitable preventive controls.

Detective controls do not replace preventive controls. If a certain type of event repeats frequently, the organization should analyze root causes and consider preventing the event upfront rather than merely increasing alert volume.

## 4. Types of Detective Controls

Detective controls can be classified by execution method, data source, and event type to detect. One control can span multiple categories.

### 4.1. Automated Technical Detection

Systems automatically collect data and compare it against rules, thresholds, or models:

- SIEM correlating logs from multiple sources.
- EDR detecting anomalous behavior on endpoints.
- NDR identifying suspicious network traffic.
- DLP detecting sensitive data shared or transmitted externally.
- IAM/PAM alerting on privilege changes or anomalous privileged account usage.
- Database monitoring detecting anomalous queries or data changes.
- Configuration monitoring detecting cloud resources exposed beyond standards.

Advantages include speed, high-volume processing, and repeatability. Limitations can include incomplete data, poorly tuned rules, false alerts, configuration dependency, and lack of responders.

### 4.2. Manual Reviews

Accountable individuals inspect records or data on a schedule or upon request:

- Access rights reviews.
- Transaction sampling.
- Administrative log checks.
- Configuration change reviews.
- Supplier record reviews.
- Reviewing exceptions and overdue actions.

Manual reviews can understand context that tools may miss, but they depend on competence, independence, sample scope, and documentation quality.

### 4.3. Reconciliation and Variance Detection

Reconciliation compares two or more independent data sources to detect discrepancies:

- Reconciling IAM accounts against active HR personnel lists.
- Reconciling business system transactions against accounting ledgers.
- Comparing actual configurations against approved baselines.
- Reconciling asset inventories against network scan data.
- Reconciling scheduled backups against actual backup outputs.

Reconciliation is valuable when both sources share compatible definitions and timing. If data lags or uses mismatched identifiers, false discrepancies may appear or real ones may be missed.

### 4.4. Independent Inspection and Periodic Assessment

An independent team or individuals not directly operating a control can sample records, verify artifacts, or assess compliance. Examples:

- Internal audit inspecting access review evidence.
- Security teams assessing configurations against baselines.
- Compliance checking samples of data processing records.
- Quality assurance verifying completion of approval steps.

Independence must match the inspection objective and segregation model. Reviewers should not self-attest their own work where independence is required.

### 4.5. Detection via Reporting and Escalation

Some deviations are identified through reports from users, customers, suppliers, or employees:

- Users reporting phishing emails.
- Customers reporting unrecognized transactions.
- Employees reporting lost devices or misdirected data.
- Suppliers notifying of incidents impacting service.
- Operations staff reporting mismatched manual workflows.

Reporting channels should be accessible, guided, and free of unnecessary barriers. Organizations must protect reporter details and handle reports per procedure.

## 5. Designing Detective Controls Around Detection Objectives

A good detective control starts with a clear objective. "Monitor the system" is too broad to evaluate effectiveness. It is necessary to specify which event must be recognized, using which data, within what timeframe, and who must receive the result.

### 5.1. Identify the Risk Scenario

Start with a cause–event–impact scenario:

> Because privileged accounts may be abused, unauthorized actors can access customer data and export it in bulk, leading to information disclosure and incident response obligations.

From this scenario, the organization can identify indicators to detect:

- Privileged logins from unusual locations or devices.
- Account usage outside business hours or job duties.
- Unapproved privilege changes or new account creation.
- Data queries or exports exceeding normal usage.
- Disabling or altering logging configurations.
- Accessing multiple data repositories within a short window.

### 5.2. Define the Control Objective

Objectives should describe the expected outcome, for example:

"High-risk privileged account activities on the CRM system are logged, detected, and routed to the responsible team within the defined SLA for verification and handling."

This objective is more specific than "monitor admin accounts" because it states the target, activity, outcome, and routing requirement.

### 5.3. Define Scope and Data Sources

Specify:

- Systems, accounts, data, and locations in scope.
- Event types to monitor.
- Log or report sources.
- Minimum required data fields.
- Collection frequency and acceptable latency.
- Retention period and evidence retrieval method.
- Uncovered systems or accounts.

If a data source does not record an activity, a detection rule cannot recognize it. Therefore, telemetry scope is part of control design.

### 5.4. Define Detection Criteria

Criteria can be based on:

- Volume or rate thresholds.
- Behavioral patterns or event sequences.
- Baseline comparisons.
- Allowlists or denylists.
- Cross-source reconciliation rules.
- Conditions on time, location, account, or data type.

Thresholds must be tested against real data. Thresholds set too low create excessive noise; thresholds set too high may miss anomalous behavior. Rules require owners and change procedures.

### 5.5. Define Recipients and Next Actions

Every alert needs:

- Receiving team or role.
- Priority level and response SLA.
- Triage and verification instructions.
- Escalation conditions.
- Authority to take initial actions.
- Documentation of outcomes and alert closure rules.

An alert without a recipient, SLA, or handling procedure does not create effective detection capability.

## 6. Telemetry Sources and Data Quality

Telemetry is observational data generated by systems, devices, applications, networks, or processes. Detective controls depend on the quality and coverage of data sources.

### 6.1. Common Sources

| Source | Observed Data | Detection Example |
| --- | --- | --- |
| IAM/Directory | Logins, account changes, groups, and permissions | Unusual account lock/unlock, unapproved privilege escalation |
| PAM | Privileged sessions, approvals, and admin commands | Sessions outside approved hours or lacking a ticket |
| EDR | Processes, file behavior, and device activity | Suspected encryption or execution behavior |
| SIEM | Multi-source correlated logs | Anomalous login, privilege change, and data export chains |
| Firewall/Proxy/DNS | Network connections and domain lookups | Connections to inappropriate destinations or anomalous traffic |
| DLP | Content or attributes of transmitted data | Sensitive data shared over wrong channels |
| Database audit | Queries, modifications, and data access rights | Reading or modifying bulk records |
| Cloud audit/configuration | Resource and permission changes in cloud platforms | Storage bucket exposed publicly |
| ITSM/Change management | Tickets, changes, approvals, and incidents | Unapproved production changes |
| HR/IAM feed | Personnel status and permissions | Accounts still active after employee departure |
| Finance/ERP | Transactions, reconciliations, and approvals | Duplicate transactions or value discrepancies |

### 6.2. Data Quality Requirements

- **Completeness:** sources capture all in-scope systems, accounts, and event types.
- **Accuracy:** data fields truthfully reflect events and identities.
- **Timeliness:** data reaches monitoring systems within acceptable latency.
- **Consistency:** timestamps, formats, asset IDs, and identifiers are standardized.
- **Traceability:** source, timestamp, and transformations are known.
- **Integrity:** logs are protected against unauthorized modification or deletion.
- **Availability:** data is accessible when needed for investigation or inspection.

### 6.3. Time Synchronization

If systems record different timestamps, reconstructing event sequences can fail. Organizations must synchronize clocks, store time zones or normalize timestamps, and monitor synchronization status. During investigations, analysts must know whether a log timestamp represents source host time, ingestion time, or processing time.

### 6.4. Detecting Telemetry Loss

No alerts does not mean no events. Log sources can stop sending, sensors can be disabled, or data can be dropped. Controls are needed to detect telemetry loss, such as alerting when a source stops sending within an expected window, checking heartbeats, and reconciling record counts.

## 7. Detection Rules and Alert Quality

A detection rule turns data into a signal requiring review. Rules must be sensitive enough to catch critical events yet accurate enough not to overwhelm operators.

### 7.1. Common Rule Types

- **Threshold-based:** alerts when values cross a threshold, such as failed login counts.
- **Pattern-based:** identifies a known pattern or sequence of behavior.
- **Correlation-based:** combines multiple events from disparate sources.
- **Baseline/anomaly-based:** detects deviations from normal behavior.
- **Reconciliation-based:** detects variances between two data sources.
- **Policy-violation-based:** identifies activities violating rules.

No single rule type fits all scenarios. Threshold rules are easy to explain but can miss slow, distributed activity. Anomaly detection can catch novel patterns but often produces hard-to-explain alerts.

### 7.2. False Positives and False Negatives

A **false positive** is an alert triggered that, upon verification, represents no event or deviation requiring action under the criteria. A **false negative** is an event requiring detection for which the control fails to generate a signal.

| Case | Meaning | Consequence |
| --- | --- | --- |
| True positive | Event requiring detection occurs and control detects it | Opportunity to handle per procedure |
| False positive | No actionable event exists, yet an alert fires | Wastes triage time, increases noise |
| False negative | Event occurs, yet control misses it | Event may persist or cause consequences |
| True negative | No event occurs and no alert fires | No additional action needed under that rule |

Organizations must balance detection capability against false alert volume. For events with severe consequences, more sensitive alert thresholds may be accepted, provided sufficient verification and handling capacity exists.

### 7.3. Precision and Recall

In technical evaluations, these formulas may be used:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

Where TP is true positives, FP is false positives, and FN is missed events within a defined evaluation set.

High precision shows a high proportion of valid alerts among evaluated alerts. High recall shows the control detects most events within a known test set. Both metrics depend on label quality and test data scope; one cannot claim zero false negatives simply because missed events have not yet been found.

### 7.4. Managing Thresholds and Rules

Each rule should have:

- Associated objective and risk scenario.
- Data sources and required fields.
- Logic, thresholds, and scope.
- Priority level and escalation conditions.
- Rule owner.
- Deployment date, version, and review schedule.
- Test results and approved changes.

Threshold adjustments require rationale and impact assessment. A noisy rule should not be turned off without determining whether false alerts stem from data, logic, or actual operations.

## 8. Alert Handling Process

Detection is only the first step. Organizations need workflows for intake, triage, verification, escalation, and outcome logging.

### 8.1. Triage — Initial Classification

The recipient must determine:

- Where did the alert originate and is there sufficient data?
- Which assets, accounts, or services are involved?
- What is the criticality and potential impact scope?
- Is this legitimate activity, operational deviation, or a sign of an incident?
- Is immediate action needed to preserve evidence or limit impact?

Triage is not a full investigation. Its goal is to determine priority, assignee, and next steps.

### 8.2. Verification and Investigation

The handling team cross-checks sources, inspects related activity, determines scope, and documents evidence. Observed facts must be distinguished from hypotheses. If signs of an incident appear, trigger the corresponding incident response process.

### 8.3. Escalation

Escalation criteria may include:

- Privileged accounts or critical assets affected.
- Potential exposure of sensitive or personal data.
- Spreading or uncontained event.
- Signs of fraud, sabotage, or targeted attack.
- Detection controls or log sources disabled.
- Handling time exceeding SLA.
- Notification obligations or decisions exceeding authority.

### 8.4. Post-Detection Actions

Actions may include locking accounts, revoking sessions, isolating devices, blocking data flows, halting transactions, restoring configurations, or notifying owners. Actions must follow authority and procedures; automated actions capable of disrupting critical services should not run without approved conditions.

### 8.5. Alert Closure and Record Updates

Upon completing handling, record:

- Verification outcome.
- True event or false alert.
- Affected assets and scope.
- Actions executed.
- Detection, acknowledgement, and handling timestamps.
- Root cause or contributing factors if determined.
- Evidence and links to incident records/tickets.
- Needed improvements or rule updates.

An alert should not be closed solely because it was forwarded to another team. Confirm the receiving party acknowledged it or track it via an owned ticket.

## 9. Detection Speed and Impact Reduction

Timing is critical for many detective controls. An alert generated after consequences have fully materialized may still aid investigations, yet offers little chance of limiting ongoing impact.

Trackable timestamps include:

- **Time to detect:** time from event start to detection.
- **Time to acknowledge:** time from alert generation to human intake.
- **Time to triage:** time from intake to classification and determining next steps.
- **Time to contain:** time from detection to containing the event.
- **Time to recover:** time from event occurrence to service restoration per criteria.

Definitions must be standardized. For example, detection time could mean when a tool generates an alert, when the SOC confirms it, or when the organization learns of the event via another source. Reports must specify which milestone is used.

### 9.1. How Early Detection Reduces Consequences

Suppose an account is compromised:

1. System identifies an anomalous login.
2. Alert routes to SOC.
3. SOC verifies the account and behavior.
4. IAM team revokes sessions and locks credentials.
5. Response team checks accessed data.

If this chain finishes before data is exfiltrated or privileges are escalated, consequences can be limited. If the alert is ignored, the event may prolong and impact grows. Thus, actual effectiveness results from both detection and response capability.

### 9.2. Limitations of Average Times

Mean times can hide individual events that linger for extended durations. Review medians, high percentiles, SLA breach counts, and critical asset groupings. Analyze severe alerts separately rather than reporting a single organization-wide figure.

## 10. Lifecycle Design of Detective Controls

A detective control must be designed, implemented, tested, operated, and improved.

### 10.1. Design

- Identify risks and events to detect.
- Define objective, scope, and data sources.
- Define criteria, thresholds, and logic.
- Define owner, recipients, and SLAs.
- Define escalation conditions and actions.
- Define evidence to retain and retention period.

### 10.2. Implementation

- Connect data sources.
- Verify scope and completeness.
- Configure rules and alerting channels.
- Assign access permissions and manage changes.
- Establish on-call schedules, recipients, and backup coverage.
- Document handling playbooks.

### 10.3. Pre-Production Testing

- Use approved test scenarios to confirm rules generate alerts.
- Verify alerts reach the right team at the right priority.
- Validate timestamps, asset info, and contextual fields.
- Test behavior when data sources stop sending or fields are missing.
- Evaluate false alerts and potential missed cases.
- Check access permissions, retention, and evidence protection.

### 10.4. Operation and Review

- Monitor data source health.
- Review alerts and triage outcomes.
- Review thresholds and rules upon changes.
- Check SLAs, shifts, and recipient capacity.
- Analyze trends in false positives, false negatives, and recurring alerts.
- Sample closed records.

### 10.5. Improvement

When controls miss events or generate excessive false alerts, identify the cause: data sources, logic, thresholds, uncovered assets, missing context, insufficient capacity, or handling workflows. Material changes must be tested and approved.

## 11. Evaluating Detective Control Effectiveness

Effectiveness evaluation must examine both design and operation. A tool may be running while the control remains ineffective if it does not cover the right assets or alerts go unhandled.

### 11.1. Design Effectiveness

Is the control designed to detect the right events and deviations in the scenario?

Check:

- Is the objective clear and linked to risk?
- Are detection criteria sufficiently specific?
- Can data sources observe the event?
- Are scope and frequency appropriate?
- Are thresholds grounded in rationale?
- Are handling workflows, SLAs, and escalations defined?
- Are accountable owners and resources assigned?

### 11.2. Implementation and Coverage Effectiveness

Has the control been deployed across the entire required scope?

- Are all critical systems and accounts sending data?
- Are there uninventoried or unconnected assets?
- Are rules enabled in the right environments?
- Do alerts reach the right queues and recipients?
- Are there gaps in retention or data synchronization?
- Are exceptions and unavailable sources tracked?

### 11.3. Operating Effectiveness

Did the control operate properly during the evaluation period?

Evidence may include:

- Data source logs and connectivity status.
- Rule history and configuration changes.
- Actual alerts and triage results.
- Tickets, investigation records, and escalations.
- Periodic test results.
- Evidence of on-call intake and alert handling.
- Exception reports and corrective actions.

Do not conclude control effectiveness from a point-in-time configuration screenshot alone. Inspect operational samples across a representative timeframe.

### 11.4. Testing Methods

| Method | Purpose | Example |
| --- | --- | --- |
| Inquiry | Understand how the control operates | Interviewing SOC on alert intake and triage |
| Inspection | Examine documentation and configurations | Reviewing rules, log source lists, permission matrices |
| Observation | Observe operators performing tasks | Observing a triage session |
| Reperformance | Re-execute verification steps independently | Re-running a query or sample reconciliation |
| Sampling | Inspect a sample of period records | Selecting alerts to verify handling times and outcomes |
| Scenario test | Test scenario-based detection capability | Using approved simulated scenarios to confirm alerting |

Test samples should reflect risk level, volume, and control frequency. Do not sample solely from successfully handled alerts; examine overdue alerts, misclosed alerts, dropped data sources, and unalerted test cases.

## 12. Metrics for Evaluating Detective Controls

Metrics should reflect observation, detection, triage, and routing capabilities. Reference metrics:

| Group | Metric | Meaning |
| --- | --- | --- |
| Coverage | Percentage of critical assets with appropriate telemetry sources | Verifies whether scope is observed |
| Availability | Percentage of time data sources send logs normally | Detects blind spots from data loss |
| Timeliness | Latency from event to data availability | Evaluates ability to detect on time |
| Detection | Percentage of test scenarios detected | Evaluates scenario recognition capability |
| Quality | Precision and recall on labeled evaluation sets | Examines valid alerts and missed cases in test scope |
| Processing | Mean/median time to acknowledge and triage | Evaluates intake and classification speed |
| Response | Time to contain or percentage of critical alerts escalated within SLA | Evaluates consequence-limiting capability |
| Noise | False positive rate or alerts closed with no action needed | Tracks rule quality and operational load |
| Completeness | Percentage of alerts with outcome, owner, and evidence | Evaluates traceability |
| Improvement | Number of rules updated after incidents or tests | Tracks learning and improvement |

Each metric needs a definition, formula, denominator, data source, reporting period, owner, and action threshold. For instance, "detection rate" must state the test scenario set, representativeness, and what defines a valid detection.

### 12.1. Do Not Optimize a Single Metric in Isolation

If the sole goal is reducing false positives, operators may raise thresholds too high and miss events. If the sole goal is increasing alert counts, systems may generate excessive unhelpful signals. Balance detection quality, handling time, coverage, and event severity.

## 13. Detective Controls and Control Framework Components

Detective controls must align with policies, procedures, responsibilities, technology, and assurance activities.

### 13.1. Link to Control Objectives

A control objective must state the desired state. Example:

"Changes to security configurations of critical systems are logged and detected when lacking valid approval."

A detective control can compare actual changes against change management records, flagging changes lacking tickets or deviating from baselines.

### 13.2. Link to Control Owner

Each control needs an owner accountable for design, scope, operation, evidence, and improvement. Day-to-day operators may belong to a different team; final accountability must still remain clear.

### 13.3. Link to Risk Register

Detective controls must map to one or more risk scenarios. When alerts show a scenario materialized or is trending upward, risk owners must re-evaluate likelihood, impact, residual risk, and treatment plans.

### 13.4. Link to Incident Management

When a signal is verified as an incident, transition to the incident management process. Alert records and incident records should cross-reference IDs to preserve the chain of evidence from detection to resolution.

### 13.5. Link to Assurance and Audit

Assurance or audit functions can inspect design, scope, alert samples, handling times, and rule change history. Records must suffice to reconstruct how the control detected events and how the organization responded.

## 14. Practical Example: Detecting Anomalous Access to Customer Data

An organization stores customer data in a CRM platform. The risk scenario is that a valid account is compromised and used to access or export data without authorization.

### 14.1. Defining the Objective

Detective control objective:

"Anomalous access and export behaviors involving customer data on the CRM are logged, detected, and routed to the SOC within the defined timeframe for verification."

### 14.2. Data Sources

- Login and authentication logs.
- Privileged account usage logs.
- Data query and export logs.
- Account, role, and organizational unit inventories.
- Access request records or support tickets.
- Device and access location details per policy.

### 14.3. Detection Indicators

- An account logging in from multiple unusual environments within a short span.
- An account accessing data volumes significantly above baseline.
- Privileges elevated without a corresponding approval.
- Downloading data outside normal hours or job duties.
- Logging disabled or unexplained log gaps.

These indicators serve as investigation criteria, not automatic proof of malicious intent. An employee might have a valid duty requiring a large export; alerts must be cross-checked against context and approvals.

### 14.4. Handling Workflow

1. SIEM ingests data from CRM, IAM, and administrative platforms.
2. Detection rules trigger alerts when suspicious activity sequences appear.
3. SOC intakes the alert, checking account, device, timing, and business requests.
4. If activity is legitimate, document rationale and close the alert per procedure.
5. If signs of compromise appear, escalate to incident response, IAM, and the data owner.
6. Authorized teams revoke sessions, restrict accounts, or isolate relevant components.
7. Incident response determines data scope and preserves evidence.
8. Risk owner updates records, assesses residual risk, and tracks improvement actions.

### 14.5. Evidence

- Log source configurations and covered CRM scope.
- Rule versions and test results.
- Alerts, timestamps, and contextual metadata.
- Triage records, verification outcomes, and handlers.
- Escalation tickets and response actions.
- Investigation results, data scope, and incident reports if applicable.
- Lessons learned and post-event rule updates.

### 14.6. Evaluating Effectiveness

The control team can sample period alerts, inspecting data sources, alert generation times, intake times, triage completeness, and escalations. Simultaneously, the organization uses approved test scenarios to verify whether rules recognize defined behaviors.

If rules work yet export logs are missing for certain accounts, control scope is incomplete. If alerts generate yet SOC fails to receive or handle them within SLA, the control chain is also ineffective.

## 15. Change Governance and Detection Rule Lifecycle

Detection rules can become obsolete as systems, user behaviors, threats, or processes change. Lifecycle management is required:

1. Propose a new rule or modification.
2. State risk, objective, data sources, and scope.
3. Assess operational and alerting impact.
4. Test on suitable data or in a test environment.
5. Approve and deploy under change management.
6. Monitor false positives, false negatives, and operational effectiveness.
7. Periodically review, tune, or retire rules with justification.

When retiring a rule, evaluate whether a new detection gap emerges and what alternative control applies. Do not delete rules or history simply because alerts occur infrequently.

### 15.1. Exception Management

Certain accounts or systems with special behaviors may need exceptions from general rules. Exceptions require:

- Specific rationale and scope.
- Approver and owner.
- Expiration date or review date.
- Alternative controls if needed.
- Evidence and closure conditions.

Do not add accounts to exclusion lists indefinitely merely to lower false alerts. Examine whether rules can be refined with context, grouping, or explicit legitimate conditions.

## 16. Risks and Limitations of Detective Controls

Detective controls can also fail or create new risks:

- **Loss of data sources:** systems stop recording or forwarding logs.
- **Insufficient coverage:** certain assets, accounts, or data flows are unmonitored.
- **High latency:** alerts appear after consequences have already spread.
- **Excessive false alerts:** operators become overwhelmed and overlook critical signals.
- **Missed events:** rules fail to recognize new techniques or behaviors.
- **Faulty context:** legitimate behavior is treated as malicious or vice versa.
- **Lack of responders:** alerts land in unmonitored queues.
- **Lack of action authority:** recipients cannot lock accounts or escalate promptly.
- **Loss of evidence integrity:** logs can be altered, deleted, or desynchronized.
- **Supplier dependency:** external monitoring services go down or miss SLAs.
- **Abuse of monitoring privileges:** monitoring data may contain personal data requiring protection.

Organizations must evaluate these risks as part of the detective control itself. Additional controls may be needed to monitor log source health, protect logs, audit alert queues, and assess on-call capacity.

## 17. Evidence for Governance and Audit

To prove detective controls are designed and operated, organizations should retain:

- Control objectives and related risk scenarios.
- Descriptions of scope, data sources, and covered assets.
- Rule catalogs, logic, thresholds, and owners.
- Approval records and rule change history.
- Evidence of connectivity, completeness, and telemetry health.
- Scenario test and periodic inspection results.
- Actual alerts, classifications, triage, and verification outcomes.
- Related tickets, escalations, and response records.
- SLA reports, time-to-detect, and time-to-handle metrics.
- Analysis of false positives, false negatives, and missed alerts.
- Evidence of exception handling and exclusion list reviews.
- Effectiveness reports, audit findings, and improvement actions.

Each piece of evidence must include source, timestamp, scope, executor, and control linkage. Logs and records may contain sensitive information and therefore require access restrictions, integrity protection, and policy-driven retention.

### 17.1. Traceability from Risk to Evidence

Assessors should be able to trace the chain:

```text
Risk ID
  -> Risk scenario
    -> Control ID
      -> Detection objective
        -> Data sources and rule version
          -> Alert / review record
            -> Triage and response ticket
              -> Evidence and outcome
                -> Control effectiveness assessment
```

This linkage chain explains why the control is considered appropriate and whether operational outcomes support the effectiveness conclusion.

## 18. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| Control owner | Accountable for objective, design, scope, effectiveness, and control improvement |
| Control operator | Monitor, intake alerts, perform reviews, and record outcomes |
| SOC/Monitoring team | Operate monitoring sources, triage, and escalate per procedure |
| System/Asset owner | Confirm asset scope, operational context, and in-system actions |
| Incident response | Investigate and handle alerts verified as incidents |
| Data owner | Confirm data classification, access rights, and related consequences |
| Risk owner | Update scenarios, likelihood, impact, and residual risk |
| GRC/Internal control | Establish methodology, track exceptions, and consolidate effectiveness reporting |
| IT/Engineering | Maintain telemetry sources, configurations, and technical integrations |
| Legal/Privacy/Compliance | Advise on obligations, privacy, and monitoring limits |
| Internal audit | Independently assess within audit scope and plan |

One person may hold multiple roles depending on organizational size, but ultimate accountability, approval authority, and execution must be clearly defined. In particular, alert operators do not automatically hold authority to accept risk or alter monitoring scope.

## 19. Detective Control Self-Check

When evaluating a detective control, ask:

1. Does the control have a clear objective linked to a risk scenario?
2. Have specific events or deviations to detect been defined?
3. Are data sources complete, accurate, timely, and traceable?
4. Is the scope of assets, accounts, data, and services covered?
5. Were rules and thresholds tested against appropriate scenarios?
6. Is there a mechanism to detect lost data sources or telemetry gaps?
7. Do alerts have priorities, owners, SLAs, and escalation conditions?
8. Are false positives handled and false negative risks assessed?
9. Do recipients have authority and resources to verify and act?
10. Is there evidence of triage, handling, outcomes, and rule changes?
11. Were design and operation evaluated across a representative period?
12. Does the detective control link to response workflows and the Risk Register?
13. Are logs, monitoring data, and privacy protected?
14. Do metrics reflect quality and outcomes rather than merely counting alerts?

If answers are unclear, identify gaps in data, scope, rules, accountability, or evidence and assign an owner to remediate them.

## Conclusion

A detective control is a measure for recognizing events, behaviors, or deviations that have occurred or are occurring. Within an information security control framework, it helps organizations spot risk indicators, verify preventive control effectiveness, support incident response, and supply data to update risk assessments.

An effective detective control requires a clear objective and scope, reliable data sources, suitable detection criteria, assigned recipients, SLAs, triage workflows, and operational evidence. Organizations must evaluate design, coverage, timeliness, and real-world effectiveness while tracking false alerts, missed events, and telemetry loss. Only when detection results connect to response, risk owners, and control improvement does a detective control help limit consequences and uphold accountability.
