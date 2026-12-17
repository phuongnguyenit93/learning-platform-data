# Control operation

A policy may require that all privileged accounts be reviewed periodically, but that requirement only has meaning when the organization performs the review with the right scope, at the right time, with accountable owners, and remediates permissions that are no longer appropriate. The gap between a control described on paper and a control taking place in day-to-day work is precisely where control operation becomes critical.

In information security risk governance, control operation is the process of putting a control into practical operation, maintaining its execution, recording evidence, handling exceptions, and monitoring effectiveness. A control can only help reduce risk when it is appropriately designed, implemented within the scope to be protected, and operated consistently. Having a policy, tool, or configuration does not by itself prove that the control has operated as intended.

This lesson presents how to operate a control from defining requirements through execution, evidence retention, monitoring, testing, and improvement. The content places control activities within the risk governance program: protecting assets, meeting obligations, delineating accountability, and providing reliable information for decision-making.

## Learning Objectives

After this lesson, learners can:

- Explain control operation and distinguish between design, implementation, and operating effectiveness.
- Describe the operational lifecycle of a control from requirement definition to improvement.
- Identify the control owner, control operator, monitor, and evaluator.
- Establish execution instructions, frequency, scope, pass criteria, and exception handling.
- Identify required evidence to retain and evaluate evidence traceability.
- Use metrics and testing activities to monitor control effectiveness.
- Handle deviations, changes, and controls not operating as intended.

## 1. What is Control Operation?

**Control operation** is the execution and maintenance of control activities in the manner designed, within the defined scope and frequency, to maintain or modify the level of risk. This activity encompasses people, processes, technology, data, and monitoring mechanisms.

For example, an access review control may include:

- Requiring system owners to verify the list of users and current permissions.
- Reconciling permissions against roles and business needs.
- Identifying excessive permissions, inactive accounts, or conflicting permissions.
- Approving retention, modification, or revocation of permissions.
- Submitting remediation requests to the identity management team.
- Verifying remediation results and archiving review records.

If the account list is only sent to managers without conclusions, without tracking revocation requests, and without verifying results, the control activity is incomplete. Operation must produce verifiable outcomes and help the organization address identified risks.

### 1.1. Distinguishing Design, Implementation, and Operation

These three aspects are related but answer different questions:

| Aspect | Question | Example with Access Review Control |
|---|---|---|
| Design | Is the control designed adequately to achieve the objective? | Clearly defines account scope, reviewers, frequency, and how excessive permissions are handled |
| Implementation | Has the control been put into the actual environment? | Has a list of systems, owners, review schedule, and operating procedure |
| Operating effectiveness | Is the control executed consistently and producing the intended results? | Review cycles are completed, improper permissions are remediated, and evidence exists |

A control may be well designed yet not implemented on certain systems. An implemented control can still fail if operators skip verification steps or exceptions go unhandled. Therefore, assessments need to examine all three aspects.

### 1.2. Control Operation and Risk Management

Controls are selected to act on one or more causes, events, or consequences within a risk scenario. During operation, it is necessary to clearly understand:

- The risk and control objective that the activity supports.
- The assets, systems, data, or processes within scope.
- The conditions required for the activity to be performed properly.
- The expected outcomes and how deviations are identified.
- How to respond when a control does not operate or lacks sufficient effectiveness.

A control may reduce the likelihood of an event, detect an event early, or limit consequences. For example, strong authentication reduces the likelihood of unauthorized account use; login monitoring detects anomalous activity; account lockout and response procedures help limit damage.

## 2. Control Operation Lifecycle

Control activities need to be managed continuously rather than performed only once when drafting policy or preparing for an audit. A basic lifecycle includes the following steps:

1. **Define objectives and risks:** understand which scenario the control addresses and the protective outcome to be achieved.
2. **Design the activity:** describe scope, accountable roles, frequency, inputs, execution steps, and pass criteria.
3. **Approve and assign:** identify the control owner, control operator, monitor, and authority for handling exceptions.
4. **Implement:** prepare necessary tools, data, permissions, instructions, and integrations.
5. **Execute:** carry out the activity on schedule or upon triggering events.
6. **Record evidence:** retain results, timestamps, performer, exceptions, and actions.
7. **Monitor and test:** track metrics, sample, verify quality, and evaluate effectiveness.
8. **Remediate and improve:** address deviations, find root causes, and update design or operating methods.
9. **Review upon change:** reassess when assets, systems, processes, vendors, or threats change.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Objectives and risks"] --> B["Control design"]
    B --> C["Approval and assignment"]
    C --> D["Implementation"]
    D --> E["Activity execution"]
    E --> F["Evidence retention"]
    F --> G["Monitoring and testing"]
    G --> H{"Criteria met?"}
    H -->|Yes| I["Maintain and periodic review"]
    H -->|No| J["Record deviation"]
    J --> K["Root cause analysis and remediation"]
    K --> B
    I --> L{"Significant change?"}
    L -->|Yes| B
    L -->|No| E
</CodeBlock>

This lifecycle can be partially or fully automated. Whether automated or manual, the organization still needs to define responsibilities, inputs, outcomes, and how to handle activity failures.

## 3. Designing Operable Control Activities

A control description that merely states "ensure data security" is not sufficient for operators to know what to do. The activity needs to be specific enough to be executed, tested, and handed over.

### 3.1. Components to Describe

| Component | Content to Define |
|---|---|
| Control ID and name | Unique reference ID and clear name |
| Objective | Control outcome to be achieved |
| Related risk | Risk scenario or risk objective addressed by the control |
| Scope | Systems, data, business units, users, and environments |
| Owner | Role accountable for the design and outcome of the control |
| Operator | Role performing each work step |
| Frequency or trigger event | Daily, monthly, upon change, or upon alert |
| Inputs | Required data, requests, lists, alerts, or records |
| Execution steps | Sequence of actions and approval points |
| Pass criteria | Conditions to determine an acceptable outcome |
| Exception handling | How deviations are classified, reported, approved, and tracked |
| Evidence | Records to create, storage location, access permissions, and retention period |
| Monitoring | Metrics, report recipients, and review frequency |

### 3.2. Writing Clear Control Descriptions

Descriptions should use concrete verbs and clearly state the target, frequency, responsibility, and outcome.

Unclear description:

> Access permissions must be checked regularly.

Operable description:

> Each system owner reviews the list of user accounts and privileged accounts quarterly, reconciles permissions against roles and business needs, records decisions to retain or revoke permissions, forwards remediation requests to the identity management team, and verifies completion before closing the review cycle. Unresolved exceptions must be escalated to the risk owner within the specified timeframe.

The second description helps identify the operator, scope, frequency, actions, outcomes, and handling of incomplete items.

### 3.3. Determining Appropriate Frequency

Control frequency depends on rate of change, risk level, transaction volume, and ability to detect deviations. Operation may be:

- **Scheduled:** quarterly access reviews, daily backup checks.
- **Event-driven:** revoking permissions when employees resign, reviewing after configuration changes.
- **Continuous or near real-time:** alert monitoring, anomalous access detection.
- **Transaction- or sample-based:** approving individual access requests, testing transaction samples.

Too low a frequency can allow deviations to persist for a long time; too high a frequency can create a workload that causes operators to ignore alerts. A balance must be struck between risk level, required response time, and operational capacity.

## 4. Roles and Responsibilities in Control Operation

A control requires clear accountability. If multiple groups are involved without defining who holds ultimate accountability, the activity may be missed or left unresolved when issues arise.

### 4.1. Key Roles

- **Control owner:** accountable for the design, resources, operation, and effectiveness of the control.
- **Control operator:** executes the activity per instructions, generates evidence, and reports deviations.
- **Risk owner:** monitors the risk that the control helps address, reviews residual risk, and makes treatment decisions within authority.
- **Asset or process owner:** defines value, scope, protection needs, and operational impact.
- **Monitor:** tracks progress, metrics, exceptions, and corrective actions.
- **Independent evaluator:** tests design or operating effectiveness within the assigned scope, maintaining appropriate objectivity.

In a small organization, the control owner may simultaneously be the control operator. For critical controls such as approving privileged access, changing security configurations, or validating test results, an independent review mechanism or appropriate segregation of duties should be in place.

### 4.2. Assignment Examples

| Activity | Control Owner | Control Operator | Monitor or Reviewer |
|---|---|---|---|
| HR system access review | Application owner | Administrator extracts list and processes requests | Department manager and risk governance |
| Security alert monitoring | Security operations lead | Alert analyst | Information security manager |
| Backup restore testing | Service owner | Infrastructure operations team | Business owner confirms results |
| Vendor assessment | Vendor relationship owner | Procurement and information security teams | Risk owner or designated governance level |

### 4.3. Segregation of Duties

Segregation of duties reduces the possibility of a single individual initiating, approving, and concealing a risky action. For example, a person requesting access should not approve that same access; a person modifying a critical configuration should not be the sole person confirming that the change meets requirements.

Sufficient staffing is not always available for complete segregation. When constrained, the organization can apply compensating controls such as independent post-transaction review, tamper-resistant logging, alerts on privileged actions, or additional approvals. Exceptions need to be recorded and reviewed according to risk level.

## 5. Executing Manual, Automated, and Hybrid Controls

### 5.1. Manual Controls

Manual controls rely on humans to evaluate, approve, or perform actions. Examples: managers confirming access permissions, specialists reviewing vendor records, or staff reconciling transactions.

The advantage is flexibility and the ability to handle complex context. The limitation is susceptibility to memory, workload, capability, and consistency of the operator. Clear instructions, reminder schedules, forms, cross-reviews, and outcome evidence are needed.

### 5.2. Automated Controls

Automated controls are executed by software or devices according to configurations, rules, or events. Examples: locking accounts after failed login attempts, checking configurations at deployment, disk encryption, or alerting when anomalous access is detected.

Automation enables consistent execution at scale and generates logs. However, it depends on configuration quality, input data, operational permissions, change management, and the ability to monitor the tool itself. Incorrect rules can generate false alerts, miss events, or block legitimate activities.

### 5.3. Hybrid Controls

Hybrid controls use systems to collect, filter, or recommend, and humans to review or decide. For example, a system detects anomalous account behavior, generates an alert, and an analyst verifies before locking the account.

For hybrid controls, it is necessary to define:

- Which steps the system performs automatically.
- When human review is required.
- Who receives alerts and the response timeframe.
- How to handle situations when alerts are not received or the tool stops working.
- What evidence demonstrates that both the automated and manual parts are complete.

### 5.4. Choosing the Method

Do not automate solely because a tool is available. Consider transaction volume, repetition, decision complexity, cost, integration capability, configuration risk, and the need for explainability. Decisions requiring contextual understanding or involving exceptions typically still require human accountability.

## 6. Control Operation Evidence

Operational evidence demonstrates that the activity was performed and the outcome met criteria. Evidence must be sufficient for another person to understand who did what, at what time, on what scope, what the result was, and how deviations were handled.

### 6.1. Characteristics of Good Evidence

- **Attributed:** identifies the system or creator, verifier, and timestamp.
- **In-scope:** covers the right assets, systems, users, or transactions under control.
- **Complete:** includes inputs, execution steps, results, and related exceptions.
- **Traceable:** links to the control ID, execution period, and accountable person.
- **Protected:** access to and modification of evidence are controlled.
- **Current:** reflects the correct period or state being assessed.
- **Verifiable:** reviewers can reconcile or reproduce the outcome appropriately.

### 6.2. Examples of Evidence by Control Type

| Control | Evidence to Retain | Verification Points |
|---|---|---|
| Access approval | Request ticket, approval, provisioning log | Did the approver have authority? Do granted permissions match the request? |
| Periodic access review | Account list, review results, revocation requests | Does it cover privileged accounts and service accounts? |
| Data backup | Job reports, error alerts, restore test results | Does a successful job report prove restore capability? |
| Change management | Change request, impact assessment, approval, test results | Was the change tested and deployed according to process? |
| Event monitoring | Logs, alerts, investigation and resolution records | Were critical events recorded and responded to on time? |
| Vendor assessment | Due diligence records, contracts, review reports | Does evidence accurately reflect the service and data scope? |

### 6.3. Retaining and Protecting Evidence

The organization needs to define storage locations, access permissions, retention periods, naming/ID conventions, and management responsibilities for evidence. Evidence may contain personal data, configuration details, vulnerabilities, or customer data; appropriate classification and access restrictions are required.

Multiple fragmented copies should not be stored without identifying the authoritative copy. If evidence resides in another system, the control record should contain reference IDs, protected links, and version information. When evidence is superseded or updated, an audit trail must be maintained per policy so results can be traced as of the testing point in time.

## 7. Monitoring and Measuring Operating Effectiveness

Monitoring helps determine whether controls are executed on time, whether deviations exist, and whether risk has changed. Monitoring may occur continuously, periodically, or upon events.

### 7.1. Layers of Monitoring

- **Execution tracking:** checking whether activities are completed on schedule and within scope.
- **Outcome tracking:** checking whether control criteria are met and exceptions are addressed.
- **Trend tracking:** identifying rising error rates, resolution times, exception counts, or backlogs.
- **Independent monitoring:** another role reviewing evidence samples or re-checking results.
- **Risk monitoring:** reviewing whether the control remains suitable for current scenarios and risk levels.

### 7.2. Operational Metrics

Metrics should measure what matters to the control objective. Example for access review:

| Metric | Interpretation | Action When Abnormal |
|---|---|---|
| Percentage of systems completing reviews on time | Planned coverage level | Identify missed systems and unresponsive owners |
| Percentage of permissions slated for revocation actually processed | Completion rate of post-review actions | Follow up on overdue requests and assess exposure |
| Median time to revoke permissions | Speed of permission change processing | Analyze bottlenecks in handoffs and approvals |
| Number of accounts without an identified owner | Identity management quality | Verify, restrict, or remediate accounts per process |
| Number of overdue exceptions | Unresolved backlog level | Report to appropriate authority and reassess risk |

Metrics need definitions, data sources, scope, frequency, and accountable owners. High percentages do not by themselves prove effectiveness: if the initial account list omits many accounts, a 100% review completion rate may still fail to reflect the full scope.

### 7.3. KRIs and KPIs

**KPIs (Key Performance Indicators)** typically measure activity execution performance, such as the percentage of reviews completed on time. **KRIs (Key Risk Indicators)** track signals of risk levels, such as the number of orphaned privileged accounts or anomalous access counts.

A single metric can serve multiple purposes depending on how it is defined. It is necessary to specify whether it measures control performance or a risk signal, along with alert thresholds and actions when thresholds are breached. Avoid using too many metrics, which causes operators to focus on reporting rather than resolving issues.

## 8. Control Testing and Evaluation

Day-to-day operational monitoring and control evaluation are related but not identical. Monitoring is usually performed by the control owner or operational management. Evaluation may be performed by internal control, risk governance, information security, or audit teams with appropriate scope and independence.

### 8.1. Design Testing

Design evaluation examines whether the control addresses the right risk and is capable of achieving its objective. Evaluators look at:

- Is the control objective linked to a risk scenario?
- Does the scope cover relevant assets and systems?
- Is the frequency sufficient to detect or prevent deviations in a timely manner?
- Are roles and authorities clear?
- Are pass criteria, exceptions, and corrective actions defined?

### 8.2. Implementation and Operating Testing

Implementation testing verifies that the control has been put into operation. Operating testing examines whether evidence over a period of time demonstrates that the control is executed consistently.

Example with change approval:

1. Select a number of changes in the period using an appropriate sampling method.
2. Reconcile each change against the request, impact assessment, and approval.
3. Check test results and deployment trails.
4. Verify that performers had the appropriate role and authority.
5. Note exceptions, emergency changes, and post-implementation reviews.

Test samples must match the population and objective. Examining only a single favorably selected transaction cannot support a conclusion that the control operated well throughout the entire period.

### 8.3. Distinguishing Isolated Errors from Systemic Issues

A single instance of missing evidence may be an isolated error or a sign of a process problem. Evaluators need to look at scope, frequency, cause, and impact. If multiple consecutive periods go unexecuted, the cause may lie in insufficient resources, unclear accountability, or lack of tool support.

Testing results should clearly state criteria, evidence examined, sample selected, findings, limitations, and conclusions. Avoid drawing conclusions broader than the scope tested.

## 9. Handling Deviations and Control Failures

Deviations may include activities not performed, performed late, wrong scope, failed outcomes, missing evidence, or disabled controls. Every deviation needs to be recorded and evaluated according to risk level.

### 9.1. Handling Process

1. **Detect and record:** describe the occurrence, timing, scope, and detection source.
2. **Assess impact:** identify affected assets, risks, and objectives.
3. **Apply immediate measures:** restrict permissions, isolate components, or add monitoring if needed.
4. **Analyze root cause:** determine whether the failure stems from design, people, process, technology, or third parties.
5. **Create corrective actions:** specify tasks required, owner, due date, and expected outcomes.
6. **Verify completion:** verify that actions addressed the root cause and the control is operating again.
7. **Update risk:** reassess residual risk and determine whether risk acceptance decisions need to change.

### 9.2. Deviation Example

During an access review cycle, one system had no one confirm its account list. The operations team recorded the deviation and determined the root cause was that the application owner had transferred roles without a designated replacement.

Actions may include appointing a new owner, reviewing the account list, temporarily restricting certain special privileges, and updating the responsibility register. Upon completion, approval evidence must be checked and it must be confirmed that unneeded permissions were remediated. Simply sending reminder emails is not sufficient to close a deviation.

### 9.3. CAPA

CAPA (Corrective and Preventive Action) is a structured approach to managing corrective and preventive actions. Corrective action addresses the problem that occurred and its cause; preventive action aims to reduce the likelihood of a similar problem appearing in other areas.

A CAPA record should capture the finding, cause, action, owner, due date, completion evidence, and effectiveness verification results. A CAPA should not be closed merely because a task was marked complete; it is necessary to verify that the cause has been addressed and the deviation does not recur.

## 10. Managing Changes to Controls

Controls can lose effectiveness when systems, processes, data, or vendors change. Therefore, changes must be assessed for their impact on control design and operation.

Events that may require a review:

- Deploying a new application, infrastructure, or environment.
- Changing permissions, roles, organizational structure, or vendors.
- Changing data flows or types of data processed.
- Updating regulations, contracts, or policies.
- Emergence of new vulnerabilities, threats, or incidents.
- Upgrading, replacing, or decommissioning a control tool.
- Metrics indicating control degradation or numerous exceptions.

When changes occur, it is necessary to identify which controls are affected, re-verify scope, update instructions, notify operators, and retain testing evidence. For emergency changes, the organization must define how exceptions are approved and reviewed post-implementation.

## 11. Manual Control: Access Review Example

An organization has an HR records management system. The control objective is that only personnel with a valid business duty may access HR data. The control owner is the application owner; the identity management team supports extracting and modifying permissions.

### 11.1. Activity Description

| Component | Illustrative Design |
|---|---|
| Frequency | Quarterly and upon major role changes |
| Scope | User accounts, privileged accounts, and service accounts with access to HR data |
| Inputs | Account list, roles, current permissions, and HR roster |
| Reviewer | Data owner or delegated individual |
| Criteria | Each permission must have a business need and owner confirmation |
| Outcomes | Retain, modify, revoke, or request verification |
| Evidence | List with conclusions, approvals, remediation requests, and completion confirmation |
| Exceptions | Accounts without an identified owner are escalated for resolution within the specified timeframe |

### 11.2. Operational Steps

1. Identity management extracts the account list from the designated source and records the extraction timestamp.
2. Reconcile the list against system scope and HR data.
3. Send the list to authorized owners for review.
4. Owners confirm each permission or request changes, with justification if needed.
5. Identity management executes the changes and records the request ID.
6. The reviewer or assigned role verifies remediation results.
7. The control owner closes the cycle once all items are processed or have approved exceptions.

### 11.3. Cycle Closure Criteria

The review cycle should only be closed when:

- The in-scope list has been identified and reconciled.
- Authorized individuals have confirmed permissions to retain.
- Permissions needing change or revocation have remediation requests submitted.
- Remediation results have been verified.
- Open exceptions have an accountable owner, due date, and appropriate approval.
- Evidence is stored in the designated location and is retrievable.

## 12. Automated Control: Anomalous Login Alert Example

An organization configures a monitoring system to alert when a privileged account logs in from an unusual location or device. The objective is early detection of activity that may indicate account abuse.

The control activity must describe log sources, event types, alert rules, recipients, analysis timeframe, triage classification, and actions when an incident is confirmed. Evidence may include rule configurations, input logs, alerts, investigation records, and resolution outcomes.

Having a screenshot of the alert configuration alone does not prove the control is operating. It is necessary to check whether data is sent completely, rules execute, alerts reach the right team, and recipients process them within the timeframe. Approved test events can be used to verify the alert pipeline.

If the monitoring system stops receiving data, this is also a deviation that must be detected. The organization should have alerts on log source health, fallback procedures, and an owner accountable for recovery.

## 13. Common Mistakes in Control Operation

| Mistake | Consequence | How to Improve |
|---|---|---|
| Overly generic control description | Operators do not know the required steps and expected outcome | Clearly state scope, roles, frequency, and criteria |
| No control owner | Activity is missed or not improved | Assign an accountable role and backup |
| Executing without retaining evidence | Cannot demonstrate or trace execution | Define required records and storage location before operation |
| Retaining evidence without checking quality | Records are incomplete or fail to reflect reality | Check source, scope, timestamp, and outcome |
| Measuring only completion rate | Ignores control quality and effectiveness | Combine execution metrics, outcomes, and risk signals |
| Long-lived exceptions | Risk increases without re-evaluation | Set expiration dates, approvers, and closure conditions |
| Not verifying corrective actions | Deviations may recur | Verify results and effectiveness after remediation |
| Not updating upon change | Control no longer covers new systems | Embed control review into the change management process |
| Lack of segregation of duties | One person can self-execute and self-verify | Add independent review or compensating controls |

## 14. Self-Check

### Question 1

An organization has a policy requiring quarterly access reviews and a tool to export account lists. Why are these two factors insufficient to prove the control has operating effectiveness?

**Hint:** it is necessary to determine whether the list is complete, who reviews it, whether that person has authority, how results are recorded, whether improper permissions are remediated and verified, whether exceptions are tracked, and whether evidence is retrievable.

### Question 2

Distinguish between design testing and operating effectiveness testing for a backup control.

**Hint:** design testing checks whether scope, frequency, storage location, copy protection, and recovery objectives are appropriate. Operating testing checks whether jobs ran during the period, errors were resolved, copies were protected, and restore tests achieved required results.

### Question 3

A security alert was generated automatically, but no one acknowledged it for two days. Where does the deviation lie and what factors need to be examined?

**Hint:** the detection component may be working, but the intake and response stages failed. Check the recipient list, on-call schedule, escalation mechanism, response timeframe, queue backlog alerts, and control owner accountability.

### Question 4

Why should a corrective action not be closed immediately when the assignee reports it as complete?

**Hint:** completion evidence and verification are required to confirm that the action addressed the root cause, the control is operating again, and the deviation has not recurred. Updating a task status is not sufficient proof of effectiveness.

### Practical Exercise

Select a control in a hypothetical system or process—such as access approval, data backup, change management, or alert monitoring. Write a short operating guide following the table below:

| Item | Requirement |
|---|---|
| Objective and risk | State the control objective and related risk scenario |
| Scope | Identify systems, data, accounts, or transactions |
| Roles | Assign owner, operator, and reviewer |
| Frequency | Define schedule or triggering event |
| Steps | Write the execution sequence and approval points |
| Pass criteria | Describe expected outcomes and how to recognize deviations |
| Evidence | Specify records to create, storage location, and access permissions |
| Exceptions | Define how to report, approve, and track |
| Monitoring | Choose metrics, thresholds, and actions when unmet |

Afterward, ask another person to read the guide and simulate execution. If they cannot tell where to start, what output to produce, or when to report an exception, clarify the control description.

## Key Takeaways

Control operation is the process of putting a control into practical operation and maintaining its effectiveness. A control requires an objective, scope, owner, operator, frequency, pass criteria, evidence, and exception handling. Organizations must monitor execution, evaluate design and operating effectiveness, remediate deviations, and review when context changes. Complete and traceable evidence helps demonstrate that controls are supporting information security risk governance.
