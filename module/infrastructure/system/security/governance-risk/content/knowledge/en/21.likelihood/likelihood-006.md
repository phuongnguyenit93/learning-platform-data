# Detectability

When assessing information security risks, organizations typically consider the event that could occur, the consequences if it occurs, and existing controls. However, two scenarios with the same likelihood and impact can still result in different risk levels: one scenario detected almost immediately can be contained before causing major damage, whereas another persisting silently for weeks allows data to be accessed or services manipulated over a prolonged period.

**Detectability** describes how well an organization can recognize a threat, vulnerability, anomalous behavior, or risk event within a timeframe useful enough to verify, contain, and limit consequences. Assessment must examine whether signals exist, whether systems can observe them, whether alerts are accurate enough, and whether accountable people can act promptly.

In SECURITY_GOVERNANCE_RISK, detectability supports qualitative risk assessment, control effectiveness reviews, monitoring needs identification, and response selection. Results must be linked to assets, risk scenarios, risk appetite, responsibilities, and operational evidence.

## 1. What Is Detectability?

Detectability answers the question: **If a risk event or indicator appears, can the organization recognize it early enough and reliably enough to act?**

Assessment does not merely ask whether monitoring tools exist. A system may log heavily yet lack appropriate detection rules; an alert may fire yet be buried in thousands of noisy alerts; or operations teams may see signals without on-call staffing, triage procedures, and authority to act.

Detectability typically depends on:

- **Observability:** Does the event generate traces or signals the organization can collect?
- **Coverage:** Do log sources, sensors, and rules cover the right assets, accounts, data flows, and environments?
- **Signal quality:** Is data complete, accurate, time-synchronized, and context-rich enough?
- **Analytical capability:** Can systems or people recognize anomalous signs and distinguish them from legitimate activity?
- **Time to detect:** Does the alert appear before impact exceeds acceptable limits?
- **Response capability:** Does the alert reach the right people, and do procedures exist to verify, escalate, and contain?
- **Evasion resistance:** Can the risk actor delete logs, obscure signals, use valid accounts, or operate below detection thresholds?

A detection measure only has value when it operates in real-world conditions and creates an opportunity to act. Design documents, tool licenses, or declared configurations are not sufficient proof of effective detectability.

## 2. Distinguishing Detectability from Likelihood

These two concepts are often confused because both are examined in risk assessment, yet they describe two different issues.

| Aspect | Likelihood | Detectability |
|---|---|---|
| Question | How often or how easily could the event occur? | If indicators or the event appear, will the organization recognize it in time? |
| Focus | Threats, vulnerabilities, exposure, motives, conditions, and history | Observability, coverage, analysis, alerting, and response |
| Example | A privileged account could be compromised due to weak authentication | Will account usage after compromise be recognized? |
| Low score | Event is unlikely within the reference horizon | May be easy to detect if the event appears (when scored on difficulty) |
| High score | Event has high likelihood of occurring | May be hard to detect if the scale scores detection difficulty |

A scenario can have low likelihood yet be very hard to detect, such as rare privilege abuse that generates no logs. Another scenario can occur frequently yet be easy to detect, such as repeated failed logins logged and alerted by an identity system.

The absence of detected incidents should not be used to conclude low likelihood. Having no alerts may mean the event has not occurred, but can also mean the system lacked observability, rules were not configured, or alerts were missed.

## 3. Distinguishing Detection, Prevention, and Response

Control groups are related, yet perform distinct functions.

| Control Group | Objective | Example |
|---|---|---|
| Prevention | Reduce likelihood of an event occurring or make harmful behavior harder | MFA, least privilege, patching, network segmentation |
| Detection | Recognize indicators or events when they appear | SIEM, EDR, access monitoring, DLP alerts |
| Response | Verify, contain, eradicate root cause, and recover | Lock accounts, isolate devices, revoke keys, restore data |
| Recovery | Return services to acceptable operation and reduce prolonged impact | Restore from backups, fail over to standby region, verify integrity |

Strong prevention can reduce likelihood, while strong detection and response usually shorten event dwell time and limit impact. A detection tool should not be treated as a measure that prevents an event from occurring.

### Detecting Before and After an Event Occurs

Signals can be detected at multiple points:

- **Early warning indicators:** Misconfigurations, vulnerabilities, scanning behavior, or unusual permission changes recognized before visible impact.
- **In-progress detection:** Unauthorized access, malware, unusual data transfers, or destructive actions recognized while occurring.
- **Post-event detection:** The organization discovers the event through audits, reconciliations, customer complaints, or forensic analysis after impact has occurred.

Post-event detection remains valuable for investigation and preventing recurrence, though it typically has limited ability to curb damage from an already completed event. When assessing, clarify whether the goal is detecting early signs, detecting during execution, or only recognizing after consequences arise.

## 4. Why Detectability Matters

How long an event goes unnoticed can determine the extent of damage. Attackers can maintain access, escalate privileges, collect data, or destroy backups if the organization fails to detect promptly.

Assessing detectability helps an organization:

- Identify scenarios that could persist silently or be missed.
- Prioritize investments in logging, monitoring, analytics, and response capability.
- Evaluate whether detective controls operate on critical assets.
- Determine whether detection speed aligns with recovery objectives and obligations.
- Identify blind spots across systems, vendors, and environments.
- Evaluate alert quality, alert noise rates, and missed-detection risk.
- Identify needs for detection testing and exercises.
- Support decisions on residual risk and escalation when exceeding risk appetite.

An organization may own many monitoring tools yet still have weak detectability if data is disconnected, alerts lack owners, or response is too slow. Therefore, assessment must examine the entire chain from signal generation to action.

## 5. Components of Detectability

### 5.1. Signal Generation and Collection Capability

Events must leave observable traces. For instance, logins, permission changes, data queries, file downloads, configuration edits, and network connections can generate logs. If an application fails to record critical actions or a device sends no telemetry, the organization may lack data to detect.

Questions to consider:

- Are critical events logged?
- Do logs include account, timestamp, source, destination, and action?
- Can log sources be disabled, modified, or deleted by the very subject being monitored?
- Is data collected from cloud environments, endpoints, APIs, and vendors?
- Is data time-synchronized to reconstruct event timelines?

### 5.2. Monitoring Coverage

A strong detection rule has no effect if assets or activity flows fall outside collection scope. Clearly identify coverage rates by asset, system, account, environment, event type, and data group.

For example, EDR may be installed on workstations but missing on legacy servers; SIEM may ingest logs from identity systems but not applications; DLP may monitor email but not uploads to cloud services.

### 5.3. Data Quality and Integrity

Data missing fields, wrongly formatted, delayed, duplicated, or altered can degrade detection quality. Examine:

- Completeness of data fields.
- Accuracy of timestamps and identifiers.
- Ability to normalize data across sources.
- Retention periods long enough for investigation.
- Access permissions and log protection.
- Mechanisms to detect stopped or altered log sources.

### 5.4. Detection Rules and Analytics

Raw signals must be turned into meaningful alerts. Rules can be based on thresholds, anomalous behavior, multi-source correlation, indicators of compromise, or analytical models. Assess whether rules cover real-world scenarios and are updated when threat behaviors evolve.

An overly broad rule can produce excessive false alarms; an overly narrow rule can miss novel behavior. Both degrade useful detectability.

### 5.5. Detection Speed and Response Time

Detection after several minutes may suffice for some events, yet be far too slow for session hijacking or data deletion. Compare detection time against impact velocity and remaining time to contain.

Detection time must be distinguished from verification time, response time, and recovery time. A fast-firing alert reviewed hours later may still fail to reduce damage.

### 5.6. Human Capability and Processes

Detectability also depends on on-call staffing, analytical skills, access rights, handling playbooks, and coordination capability. If alerts are not routed to an accountable team, lack escalation rules, or lack backup coverage during absences, actual detectability is lower than technical configuration suggests.

### 5.7. Evasion Resistance and Protection of Detection Mechanisms

Risk actors may use valid accounts, act off-hours, split data transfers, use legitimate admin tools, or erase traces. Detection mechanisms must be protected through separation of duties, centralized log storage, change control, alerts when telemetry stops, and independent verification.

## 6. Detectability Rating Scale

The term “detectability” can be interpreted in two directions. Some methodologies score how easy it is to detect, while others score detection probability or capability. These two conventions have opposite score directions.

To avoid confusion, this lesson uses a **detection difficulty** scale: higher scores mean it is harder to recognize in time and the risk warrants greater concern. When an organization uses a “detectability” scale in the sense of detection probability, reverse the scoring direction and document it clearly in the methodology.

### Illustrative Detection Difficulty Scale

| Score | Level | Description |
|---|---|---|
| 1 | Very Easy to Detect | Clear signals collected continuously, near real-time alerts, clear owner, and tested response procedures |
| 2 | Easy to Detect | Most relevant assets and behaviors are monitored; alerts generally arrive promptly with minor coverage or context limits |
| 3 | Moderate | Log sources and detection rules exist, but gaps remain, manual analysis is needed, or significant delay occurs |
| 4 | Difficult to Detect | Incomplete data sources, unstable alerting, many behaviors uncovered, or recognized only after impact |
| 5 | Very Difficult to Detect | Critical telemetry missing, actors can delete or evade traces, no useful alerts, or detected only via post-incident investigation |

These descriptions are examples. Organizations must adapt them to risk levels, asset types, reference timeframes, and monitoring capabilities. Scores should not be assigned without evidence or stated assumptions.

### If Using a Detection Probability Scale

If a methodology assigns high scores to high detection capability, state clearly that a higher score reflects strong detection capability. When mapping into a risk matrix, define how to interpret it: strong detection generally reduces dwell time and impact, while weak detection raises the risk of prolonged consequences. Do not add strong detection scores into risk scores as if they were adverse factors.

### Do Not Mix Scale Directions

Within the same assessment set, do not use score 5 as “very easy to detect” on one form and “very difficult to detect” on another. Field names, score direction, descriptions, and aggregation formulas must be consistent. If changing methodology, manage versioning and conversion guidance.

## 7. How to Assess Detectability for a Scenario

Assessments should start from a specific scenario rather than assigning a generic score to the entire system.

### Step 1: Describe the Event and Impact

State the asset, threat, vulnerability, potential actions, and consequences. For example: an attacker compromises an admin account and accesses customer data. Identify which events require detection: unusual logins, permission changes, large data queries, or data exfiltration.

### Step 2: Determine Required Detection Timing

Clarify whether the organization needs to recognize indicators before the event, while the event is occurring, or after completion. Determine the maximum window to detect while still able to limit consequences.

### Step 3: List Signals and Data Sources

Record observable sources: identity logs, EDR, firewalls, proxies, API gateways, applications, databases, DLP, cloud audit logs, and vendor reports. Explicitly note which sources are absent or unconnected.

### Step 4: Assess Coverage

Map data sources against all assets, accounts, access paths, and actions in the scenario. Identify what is monitored, what is only sampled, and what lacks data.

### Step 5: Inspect Rules and Alerts

Check whether rules detect the right behavior, carry context, and can distinguish legitimate activity. Review alert history, false positives, missed events, and recent changes.

### Step 6: Evaluate Response Time and Process

Measure time from when an event occurs to detection, verification, assignment, and initial action. Review shift coverage, holidays, handling capacity, authority, and escalation paths.

### Step 7: Score Detection Difficulty and Document Rationale

Apply the standardized scale. Record the score, evidence, assumptions, confidence, and unverified limitations. If critical data is missing, reflect uncertainty rather than defaulting to strong detectability.

### Step 8: Propose Improvements and Re-Assess

Identify gaps to remediate, owners, deadlines, and testing methods. After implementation, re-assess using operational evidence to determine whether detection difficulty has decreased.

### Assessment Flow

1. Identify scenario and consequences.
2. Identify indicators to detect and useful timeframe.
3. List data sources.
4. Check coverage and telemetry quality.
5. Check rules, alerts, and evasion potential.
6. Measure detection and response times.
7. Score detection difficulty, record evidence and confidence.
8. Assign improvement actions and re-test.

## 8. Evidence Used in Assessment

Scores must rest on technical and operational evidence. Useful evidence includes:

| Evidence Group | Example | Verification Question |
|---|---|---|
| Monitoring architecture | Log source diagrams, data flows, and SIEM platform | Are critical sources actually connected? |
| Collection configuration | List of logs, EDR, DLP, cloud audit, and retention periods | Are any events unlogged or retained too briefly? |
| Detection rules | Use cases, thresholds, queries, correlation logic | Do rules cover behaviors in the scenario? |
| Alert history | Alerts, priorities, timestamps, and handling outcomes | Are alerts reviewed and triaged on time? |
| Incident records | Timelines, detection time, verification, and containment | Did the organization detect before or after impact occurred? |
| Test results | Purple team, exercises, attack simulations, and alert tests | Did mechanisms detect the simulated behavior? |
| Log source management | Monitoring log-shipping health and config changes | Does the organization know when a data source stops or is altered? |
| Operational capability | On-call schedules, playbooks, assignments, and training | Who receives alerts and do they have authority to act? |
| Vendor evidence | Monitoring reports, SLAs, incident notifications, and access rights | Does the organization receive required signals from third parties? |

A policy stating “continuous monitoring” does not prove events are continuously detected. Inspect actual configurations, operational data, test results, and handling records.

## 9. Metrics for Measuring Detectability

Metrics help evaluate coverage, speed, and detection quality. Each metric needs a definition, scope, data source, accountable owner, and measurement frequency.

### Mean Time to Detect (MTTD)

MTTD is the average time from when an event begins until the organization detects or records it under the chosen definition. Organizations must specify start and end milestones. If the start time is not precisely known, document the estimation method and confidence level.

Low MTTD generally indicates faster detection, but is insufficient to conclude overall detection capability is strong. Examine event types, severity, and the proportion of undetected events.

### Verification and Response Time

Separate:

- Time from alert generation to human acknowledgment.
- Time from acknowledgment to verification as a true event.
- Time from verification to starting containment or blocking.

Separating these intervals helps pinpoint whether bottlenecks lie in tools, processes, or staffing.

### Detection Coverage

Measure the percentage of critical assets, accounts, or event types covered by telemetry sources and corresponding use cases. Clearly define the denominator. Device coverage does not equal behavior coverage; a server running EDR may still lack application or database logs.

### True Positive and Noise Rates

Organizations can track the percentage of alerts verified as meaningful, false positive rates, and unhandled alerts. Distinguish false positives from legitimate alerts that did not cause an incident. Excessive noisy alerts lead to alert fatigue and slow detection of genuine signals.

### Detection Test Success Rate

Measure how many simulated scenarios are detected by monitoring mechanisms and routed to the right people. Results must state scenario scope, test conditions, coverage, and test limitations.

### Example Metric Suite

| Metric | Interpretation | Note |
|---|---|---|
| MTTD by incident severity | Mean or median time to detect | Analyze critical incidents separately from routine events |
| % of critical assets with telemetry | Data source coverage across critical assets | Check log quality and continuity |
| % of use cases tested | Extent to which detection rules are verified | Tests must represent real-world behaviors |
| % of alerts verified on time | Intake and triage capability | Include backlog alerts |
| % of silent log sources detected | Ability to recognize monitoring blind spots | Silent log sources can conceal events |
| % of incidents detected by proactive monitoring | Contribution of monitoring mechanisms | Distinguish from user or external reports |

Do not set one universal MTTD or coverage threshold for every organization. Appropriate thresholds depend on impact velocity, criticality, obligations, resources, and approved objectives.

## 10. Alert Quality and Missed-Detection Risk

Detectability is not simply generating many alerts. A system producing thousands of alerts without indicating what needs priority can reduce the ability to recognize critical events.

### False Positives and False Negatives

- **False positive:** Flagging an activity as suspicious when verification shows it does not meet criteria for a target event.
- **False negative:** An event or behavior requiring detection occurs, yet the mechanism fails to generate an appropriate alert.

Excessive false positives increase workload, cause alert fatigue, and can lead staff to overlook genuine signals. False negatives are dangerous because they create a false sense of security and allow events to persist longer.

It is impossible to measure every false negative precisely from alert data alone, since missed events often remain unknown. They can be estimated via simulation testing, threat hunting, incident reviews, audits, and cross-source data comparisons.

### Improving Alert Quality

- Tune thresholds using data and context.
- Combine multiple signals to reduce context-poor single alerts.
- Enrich with asset info, ownership, sensitivity, and privilege data.
- Prioritize alerts by impact and exploitability.
- Assign owners, deadlines, and playbooks for each alert group.
- Periodically review backlogged, recurring, and outdated rules.
- Test both benign scenarios and attack scenarios.

## 11. Detectability Examples by Risk Category

### Accounts and Access Rights

Events to detect may include logins from unusual locations, out-of-process privilege grants, misuse of service accounts, or logins after account revocation. Data sources include IAM, operating systems, VPN, PAM, and applications.

Common blind spots are shared accounts, legacy accounts without owners, logs that cannot tie back to the actor, or alerts unable to distinguish legitimate administrative activity.

### Data Leakage

Events to detect may include large data downloads, external file sharing, sending data to unapproved services, or anomalous queries. Data sources include DLP, proxies, email, cloud audit, API gateways, and database logs.

Detectability drops if data is encrypted or compressed before leaving the system, sharing channels are unmonitored, or the organization does not know where sensitive data resides.

### Malware and Ransomware

Events to detect include execution of unknown code, mass file encryption, disabling protection tools, lateral movement, or deleting backups. Data sources include EDR, operating systems, networks, backup servers, and identity management platforms.

If alerts focus solely on known malicious files, novel behaviors or living-off-the-land admin tools can be hard to recognize. Combine behavioral detection with log protection.

### Cloud Configuration Changes

Events to detect include making storage buckets public, changing IAM policies, disabling logging, or creating unusual access keys. Data sources include cloud audit logs, baseline configs, posture management tools, and change management systems.

Blind spots can arise when cloud admin accounts sit outside inventories, logs are not shipped centrally, or configuration alerts do not reach service owners.

### Vendors and Outsourced Services

Events to detect include out-of-scope access, vendor incidents, changes in data processing location, or service disruptions. Organizations must define which logs, notifications, and evidence vendors provide, notification timeframes, and escalation paths.

If contracts omit rights to receive information or vendors fail to share needed telemetry, the organization may fail to detect events until customers or third parties report them.

### Insider Abuse

Events to detect include accessing data outside job duties, copying large numbers of records, unauthorized changes, or bypassing approval workflows. Combine access logs, data classification, permission history, separation of duties, and privacy controls.

Insider behavior detection must follow proper authority, legitimate purpose, and data minimization principles. Avoid excessive surveillance or drawing conclusions from a single isolated indicator.

## 12. Testing Detection Capability

Testing verifies that detection mechanisms work in real-world scenarios. Existing configuration does not prove an alert will fire when behavior occurs.

Methods can include:

- **Rule testing:** Generate safe test events to confirm rules trigger alerts properly.
- **Tabletop exercises:** Simulate events and test recognition, triage, escalation, and decision flows.
- **Purple team:** Coordinate attack simulation and defense teams to test scenario-based detection.
- **Threat hunting:** Proactively search logs and telemetry for indicators that did not trigger alerts.
- **Log source checks:** Confirm logs ship continuously, completely, and without loss.
- **Playbook testing:** Verify alerts reach the right people with clear instructions and authority to act.
- **Post-incident review:** Compare actual timelines against when the organization could have detected.

Testing must be approved, scoped, and executed safely. Do not generate activity that disrupts services or affects live data outside authorized scope. Record the scenario, conditions, expected signals, actual signals, timings, and areas for improvement.

## 13. Linking Detectability to Risk Assessment

Detectability can serve as a separate assessment dimension or as a factor affecting impact, depending on the organization’s methodology. What matters is clear rules and avoiding double counting.

### Using as a Separate Dimension

A matrix can evaluate likelihood, impact, and detection difficulty. This helps organizations identify scenarios that could persist silently. The methodology must define how dimensions combine and avoid assuming equal weights.

### Using to Adjust Impact

Some methods do not score detectability separately, instead factoring detection and response capability into estimates of dwell time, blast radius, or damage severity. In that case, clearly state which part of the scenario detection affects.

### Avoiding Double Counting

If impact assessment already assumed long dwell time due to lack of monitoring, do not also add the full penalty of detection difficulty without explicit rules. Conversely, if risk scores do not yet account for detection effectiveness, state clearly how this dimension is applied.

### Distinguishing Inherent and Residual Risk

When assessing inherent risk, determine whether the methodology assumes zero controls or a specific baseline set of conditions. When assessing residual risk, examine detective controls actually operating with evidence. Never reduce risk merely because the organization purchased a tool not yet deployed or tested.

## 14. From Assessment Findings to Improvement Plans

If a scenario is difficult to detect, the organization must identify specific weaknesses and appropriate actions. Not every case requires buying another tool; sometimes the issue lies in ownership, processes, or configuration.

Improvement measures can include:

- Adding logging for sensitive actions and privileged accounts.
- Connecting critical log sources to a centralized monitoring platform.
- Standardizing timestamps, identifiers, and data fields.
- Protecting logs from alteration and monitoring log-source health.
- Building use cases for priority behaviors and scenarios.
- Tuning alert thresholds and correlation.
- Expanding coverage of EDR, DLP, IAM, cloud audit, or network monitoring.
- Adding threat hunting and detection testing.
- Defining on-call shifts, alert recipients, and escalation routes.
- Improving playbooks and emergency containment authority.
- Specifying information-provision obligations and notification timelines with vendors.
- Reviewing whether data retention suffices for investigation.

Each action requires an owner, deadline, resources, expected outcome, and verification method. Post-deployment, re-assess the scenario to confirm whether detection difficulty changed.

## 15. Roles and Responsibilities

Detectability involves multiple groups, from asset owners to security operations and risk governance.

| Role | Typical Responsibility |
|---|---|
| Asset / service owner | Identify critical events, impact, and detection requirements for the asset |
| Risk owner | Assess detection difficulty, residual risk, and treatment plans |
| InfoSec / SOC | Design use cases, monitor, analyze alerts, and coordinate response |
| IT / operations team | Configure log sources, ensure telemetry, maintain systems, and assist containment |
| Application development team | Log application events, protect audit trails, and fix observability gaps |
| Data / privacy owner | Define data access behaviors needing monitoring and limits on monitoring data |
| Vendor management | Specify rights to receive logs, alerts, evidence, and notification deadlines |
| Risk governance | Maintain methodology, aggregate assessments, and track appetite breaches |
| Legal / compliance | Advise on retention, monitoring, notification obligations, and legal limits |
| Internal audit | Independently assess design and operating effectiveness of detective controls |

### Illustrative RACI

RACI stands for Responsible (executes), Accountable (ultimately accountable), Consulted, and Informed.

| Activity | SOC / InfoSec | IT / Operations | Asset Owner | Risk Governance | Management |
|---|---|---|---|---|---|
| Identify scenarios needing detection | R | C | A | C | I |
| Configure telemetry sources | C | R | A | I | I |
| Build and test use cases | R/A | C | C | I | I |
| Assess detection difficulty | R | C | A | C | I |
| Track KRIs and gaps | R | C | C | A | I |
| Approve improvement resources | C | C | R | C | A |
| Accept residual risk | C | C | R | C | A per authority |

The matrix should be tailored to organizational structure. Tool operators are not inherently risk owners or authorized to accept risk.

## 16. Detectability Assessment Records and Evidence

Records should let others understand which scenario was assessed, which signals require detection, what evidence supports the rating, and what actions are needed.

| Field | Required Content |
|---|---|
| Scenario ID | Identifier linked to the risk register |
| Asset / service | Affected subject |
| Events to detect | Behavior, indicators, or changes to recognize |
| Required detection timing | Before, during, or after event; useful timeframe |
| Data sources | Logs, telemetry, sensors, and providers |
| Coverage | Assets, accounts, environments, and behaviors monitored |
| Rules / alerts | Use cases, thresholds, correlations, and priority levels |
| Timing | MTTD, acknowledgment, verification, and response times |
| Quality | Completeness, accuracy, false positives, and missed-detection risk |
| Detection difficulty score | Rating and scale definition |
| Rationale | Evidence, assumptions, limitations, and confidence |
| Gaps | Missing log sources, rules, processes, or capabilities |
| Actions | Owner, deadline, resources, and completion criteria |
| Re-assessment | Test date and results after improvement |

Records must be stored under appropriate information classification and access controls. Details about detection rules can be sensitive because exposing them could help risk actors evade monitoring.

## 17. Real-World Example: Detecting Privileged Account Takeover

An organization operates a customer service platform. Administrators can remotely access the identity system and database. The risk scenario is an attacker compromising administrator credentials, logging in, escalating privileges, and accessing customer data.

### Identifying Events to Detect

The organization identifies key indicators:

- Logins from previously unseen devices or locations.
- Repeated failed authentications followed by success.
- Permission changes or creation of new privileged accounts.
- Data queries far exceeding normal activity.
- Large data downloads or after-hours access.
- Disabling logs, altering monitoring configs, or stopping telemetry shipping.

### Evaluating Data Sources

| Source | Status | Gap |
|---|---|---|
| IAM | Has login and permission-change logs | Some service accounts lack assigned owners |
| PAM | Records administrative sessions | Does not yet cover some legacy servers |
| Database | Has query logs | No alerts yet for anomalous queries |
| SIEM | Ingests IAM and server logs | Does not correlate logins with data downloads |
| SOC | Has shift staffing | Playbook does not clarify emergency account-lock thresholds |

### Scoring Detection Difficulty

Using the illustrative scale, the scenario is rated Level 4 – Difficult to Detect. Some signals are captured, yet coverage is incomplete, correlation is missing, and response procedures have gaps. Having SIEM and PAM is insufficient for an easy-to-detect rating when components do not cover all accounts and behaviors.

### Improvement Actions

- Complete the service account inventory and assign owners.
- Extend PAM to in-scope servers.
- Add database query logging and anomaly alerts.
- Correlate privileged logins with data download activity.
- Create alerts when log sources stop shipping or are altered.
- Update playbooks and drill account locking and evidence preservation.
- Re-measure MTTD and detection test success rate.

### Re-Assessment

After deployment, the organization tests unusual logins, permission changes, and large data query scenarios. If alerts fire accurately, reach the right team, and are handled within an appropriate timeframe, detection difficulty can be reduced. Results must rely on testing and operational evidence, not merely on completing configuration.

## 18. Common Mistakes

- **Equating detectability with likelihood:** Failing to separately evaluate whether an event can be recognized in time.
- **Treating zero incidents as easy to detect:** Ignoring the possibility that systems lack observability or events go unreported.
- **Checking only whether tools are installed:** Failing to inspect coverage, data quality, and alert effectiveness.
- **Equating having logs with having detection:** Raw data does not automatically generate useful alerts.
- **Failing to align scale direction:** High scores can be misread as either easy or difficult to detect.
- **Ignoring response time:** Fast alerts without someone to handle them still fail to curb consequences.
- **Failing to check disabled log sources:** Actors can erase traces without the organization noticing.
- **Counting alert volume instead of quality:** High counts may reflect noise and overload.
- **Failing to test for false negatives:** Checking only existing alerts without hunting for missed behaviors.
- **Overlooking vendors:** Missing third-party logs or notifications causes late detection.
- **Double-counting impact and detectability:** Causing risk levels to be artificially inflated or understated.
- **Failing to update assessments after improvements:** Risk scores no longer reflect current detection capability.

## 19. Detectability Assessment Checklist

Before finalizing an assessment, the accountable person can verify:

- Scenario and events requiring detection are clearly described.
- Required detection timing and useful timeframe are defined.
- Relevant data sources and telemetry are listed.
- Coverage across assets, accounts, and environments is verified.
- Log quality, integrity, and retention are reviewed.
- Detection rules and alerts are verified with evidence.
- Detection, acknowledgment, verification, and response times are distinguished.
- False positive, missed-detection, and evasion risks are considered.
- Scale direction and score aggregation method are documented.
- Rating is supported by rationale and confidence level.
- Gaps have owners, deadlines, and remediation criteria.
- Improvement results are tested and re-assessed.

## 20. Conclusion

Detectability reflects whether an organization can recognize risk indicators or events early enough, reliably enough, and with enough context to act. This capability depends on observability, coverage, telemetry quality, analytical rules, detection speed, people, and response processes.

To assess consistently, organizations must distinguish detectability from likelihood, clarify scale direction, use operational evidence, and test detection mechanisms. Results should lead to concrete actions such as adding logs, improving alerts, expanding monitoring, updating playbooks, or strengthening vendor coordination. When linked to risk appetite, accountability, and governance records, detectability helps organizations shorten event dwell time, limit consequences, and strengthen accountability.
