# Evaluating Compensating Controls

## Lesson Objectives

After completing this lesson, learners can:

- Explain compensating controls and why organizations use them in risk exception governance.
- Distinguish compensating controls from standard alternative controls, corrective actions, and risk acceptance.
- Evaluate how well compensating controls align with the control objective and target risk scenario.
- Inspect the design, coverage scope, implementation level, operating effectiveness, and dependencies of compensating controls.
- Gather evidence and determine residual risk after applying controls.
- Document exceptions, approval conditions, validity periods, remediation plans, and re-assessment requirements.

## 1. What Is a Compensating Control?

**A compensating control is one or more measures designed to reduce the risk arising when a primary control cannot be deployed, cannot yet be fully deployed, or does not fit part of a scope.** Compensating controls must address the control objective or the risk pathway that the primary control was intended to handle.

For example, a legacy server does not support installing the required endpoint protection agent. The organization may isolate the server in a dedicated network zone, allow connections only from managed administrative hosts, restrict executable applications, monitor traffic, and verify file integrity. Together, these measures can reduce intrusion likelihood and detect anomalous behavior. However, the organization must verify whether these measures cover the right attack paths and are genuinely effective in operation.

Compensating controls are typically evaluated within a bounded exception. Exceptions may arise from technical limits, legacy systems, vendor dependencies, operational requirements, or transition timelines. That rationale must be documented and assessed; it does not automatically prove the compensating controls are sufficient.

A control only qualifies as compensating when the organization demonstrates the link between:

- The unmet requirement or primary control.
- The protection objective that the requirement aims to achieve.
- The risk scenario and sequence of events that could occur.
- The proposed compensating controls and their expected effect.
- Evidence showing the measures are deployed and operating.
- Residual risk level, accountable owner, and authorized decision.

Labeling a measure a "compensating control" does not automatically make it effective. Effectiveness must be evaluated against the scenario, scope, and control objective.

## 2. Distinguishing Compensating Controls from Other Measures

Terminology may vary across organizations. In this lesson, distinctions can be drawn by purpose and relationship to the primary control:

| Concept | Purpose | Example |
|---|---|---|
| Primary control | Measure initially selected to meet the control objective. | Endpoint protection agent installed on servers. |
| Compensating control | Bridges the gap when the primary control cannot be applied or fully met. | Isolating the server, restricting access, application allow-listing, and dedicated monitoring. |
| Alternative control | Another way of executing that satisfies the same objective under an approved design. | Using another centralized authentication mechanism to meet strong authentication requirements. |
| Corrective action | Removes the root cause or restores compliance with the requirement. | Upgrading the server to support installing the standard protection agent. |
| Risk acceptance | An authorized decision-maker chooses to retain residual risk within delegated limits. | Approving a time-bound exception after reviewing controls and residual risk. |

An alternative measure may simultaneously act as a compensating control within an exception. The key point is that the record must state which objective is met, which gaps remain, and who approved the approach.

Compensating controls also do not erase the original requirement. If the requirement stems from law, regulation, or contract that prohibits exceptions, the organization must satisfy that obligation or handle it through mechanisms accepted by the governing authority. Internal decisions cannot self-exempt mandatory obligations.

## 3. When to Consider Compensating Controls

An exception may be proposed when there is valid reason showing the primary control cannot currently be executed in the standard manner. Common situations include:

- **Technology limitations:** legacy devices or operating systems do not support current protection mechanisms.
- **Vendor dependencies:** the organization cannot immediately alter a vendor-managed component or faces contractual constraints.
- **Operational requirements:** immediate control changes could disrupt critical services or impact operational safety.
- **Transition phase:** systems are scheduled for replacement, migration, or time-bound upgrades.
- **Specialized scope:** a group of assets or processes has distinct characteristics from standard environments and needs tailored measures.

Before proposing compensating controls, verify that the organization has considered deploying the primary control, upgrading, replacing the system, altering processes, or eliminating the activity. "Time-consuming" or "inconvenient" is not sufficient justification without analyzing impacts and alternatives.

An exception must have a defined scope: affected assets, systems, accounts, locations, data, units, requirements, and timeframe. Do not apply a blanket exception across the entire organization when only certain assets face technical limits.

## 4. Principles for Evaluating Compensating Controls

### Align Closely with the Control Objective

Start from the primary control's objective. If the objective is preventing unauthorized data access, determine along which path the compensating control reduces access likelihood. If the objective is ensuring recoverability, prove data can be restored within acceptable recovery time and data loss limits.

Do not merely compare control names or counts. Three monitoring tools do not necessarily compensate for a missing authentication control if they neither prevent nor detect unauthorized logins.

### Achieve Risk-Commensurate Effectiveness

Compensating controls must provide protection commensurate with the objective and risk level. A measure may lower likelihood somewhat while still leaving severe impact if the event occurs. In such cases, evaluate whether the control suite suffices to bring residual risk within acceptable bounds.

### Cover the Entire Exception Scope

Pinpoint exact assets, users, interfaces, connections, data, and activities under the exception. A measure protecting only corporate office network access will not compensate for a remote administrative path if that path remains open.

### Operate Independently and Reliably

If a compensating control depends on the same flawed component, or if the same account can disable both the primary and compensating controls, overall effectiveness may be low. Evaluate dependencies, single points of failure, and configuration change privileges.

### Be Verifiable

Define evidence and tests prior to approval. If control operation cannot be proven, risk reduction is merely an assumption. Organizations must document evidence limitations and avoid rating effectiveness higher than verified.

### Have a Validity Period and Exit Path

Compensating controls typically accompany a time-bound exception. Records should state an expiry date, a plan to restore the primary control or remove assets from scope, renewal conditions, and accountable owners.

## 5. Compensating Control Evaluation Workflow

Follow this workflow to conduct a structured assessment and generate decision evidence:

```mermaid
flowchart TD
    A[Identify requirement and control gap] --> B[Describe scenario and protection objective]
    B --> C[Propose compensating controls]
    C --> D[Evaluate design, scope, and dependencies]
    D --> E[Verify implementation and operating effectiveness]
    E --> F[Assess likelihood, impact, and residual risk]
    F --> G{Sufficiently effective and proper authority?}
    G -->|No| H[Adjust controls or escalate handling]
    H --> C
    G -->|Yes| I[Approve exception with conditions and validity period]
    I --> J[Monitor, test, and re-assess]
    J --> K[Close exception or request justified renewal]
```

### Step 1: Identify the Requirement and Gap

Document which primary control or requirement is unmet, affected scope, cause, and discovery date. Verify whether the gap arises from design, missing implementation, operational error, or technology limits. Distinguish temporary failures from structural constraints.

### Step 2: Describe Objective and Risk Scenario

State the assets, data, services, and objectives requiring protection. Describe the risk source, potential event, relevant vulnerabilities, and consequences. Clarify which step of the scenario the primary control was expected to block.

Example: a legacy server lacks an endpoint protection agent; malware could exploit an unpatched service or compromised account, execute on the server, and spread laterally to other systems, exposing or encrypting data.

### Step 3: Design the Compensating Control Suite

Select measures that act directly on steps in the risk scenario. Preventive, detective, responsive, and recovery controls may be combined. Each measure requires an objective, scope, owner, configuration, frequency, and operating conditions.

Do not include planned-only measures in the record as active protection. If a control must be deployed before the exception takes effect, clearly mark it as a prerequisite and specify completion evidence.

### Step 4: Evaluate Design and Scope

Check whether the control suite covers all relevant paths, whether single points of failure exist, and whether a single account or component can disable them. Evaluate whether the controls can achieve the objective at an adequate effectiveness level.

### Step 5: Verify Implementation and Operating Effectiveness

Inspect configurations, privileges, logs, procedures, and actual operations. Perform tests aligned with objectives—such as attempting access from unauthorized sources, verifying alerts reach on-call staff, or conducting data recovery drills.

### Step 6: Assess Residual Risk

Estimate likelihood and impact after accounting for verified compensating controls. Document which attack paths are restricted, which remain open, assumptions, and confidence level. Compare results against organizational acceptance criteria.

### Step 7: Submit for Approval and Monitor Exception

Submit the record to the authorized approver. The decision must document scope, controls, conditions, owners, validity period, monitoring metrics, and remediation plan. Post-approval, monitor effectiveness and re-assess upon changes or incidents.

## 6. Evaluating Compensating Control Quality

Assessing a compensating control requires checking multiple dimensions rather than merely verifying whether it is enabled.

| Dimension | Assessment Question | Example Evidence |
|---|---|---|
| Objective alignment | Does the measure address the missing control objective? | Mapping of control objectives to scenarios and protected steps. |
| Design | Is the mechanism strong enough, clear, and assigned an owner? | Design docs, access rules, handling procedures. |
| Scope coverage | Are all assets, accounts, connections, and data in the exception covered? | Asset inventory, network diagrams, config reports, exception list. |
| Implementation | Has the measure been configured and put into operation? | Actual configs, change tickets, acceptance minutes. |
| Operating effectiveness | Does the measure operate consistently and at the required frequency? | Logs, test reports, alert and handling records. |
| Independence & dependencies | Does the measure depend on components or accounts vulnerable to compromise? | Privilege analysis, dependency diagrams, single-point-of-failure checks. |
| Responsiveness | When a violation is detected, who handles it and within what SLA? | On-call schedule, escalation process, drill records. |
| Sustainability | Can the measure be operated throughout the entire exception period? | Resources, contracts, maintenance schedule, staffing assignments. |
| Verifiability | Are there clear tests and success criteria? | Test plans, results, verifier, and verification date. |

### Three-Layer Evaluation

**Design effectiveness:** does the measure address the cause or step of the scenario, with suitable scope and operating criteria?

**Implementation:** have configurations, resources, access rights, and processes been put into practice across the entire scope?

**Operating effectiveness:** does the measure run continuously, on schedule, and trigger action when deviations are detected?

For example, an organization may have an unauthorized-access alerting rule in design docs. Yet if the excepted server is not shipping logs to the monitoring system, the control is not implemented for that scope. If logs arrive but no on-call staff handle the alerts, operating effectiveness remains unmet.

## 7. Reference Rating Scale

Organizations may use a qualitative scale to describe how adequately compensating controls meet needs. The scale below is an example only; tailor to internal methodology and risk appetite.

| Level | Label | Interpretation |
|---:|---|---|
| 0 | Not met | No suitable measure or measure does not affect the control objective. |
| 1 | Very limited | Measure exists but design is weak, large scope gaps remain, or implementation evidence is lacking. |
| 2 | Partially met | Some risk pathways are addressed; significant exceptions remain or operating effectiveness is not fully verified. |
| 3 | Substantially met | Suitable design, covers most scope, operating evidence exists; minor gaps are managed. |
| 4 | Strongly met | Full coverage of critical scope, stable operation, tested and monitored; exceptions and dependencies are controlled. |

Do not take this rating and subtract it directly from a risk score. The adequacy rating is a judgment about controls; residual risk still requires assessment based on scenario likelihood and impact. Where evidence is missing, record "insufficient data" rather than defaulting to a middle rating.

## 8. Evidence to Collect

Evidence must reflect both implementation and effectiveness. Depending on the control, you may need:

- Asset inventory and exception scope confirmation.
- Network diagrams, data flows, firewall rules, and segmentation configs.
- Account lists, access permissions, allowed login sources, and review results.
- Application allow-list configs, change reports, and execution logs.
- Monitoring logs, alerts, receipt timestamps, response times, and handling records.
- Penetration test results, config tests, access checks, or response drill results.
- Backup reports, restore test results, and evidence of privileges to delete/modify backups.
- Change tickets, acceptance minutes, exception approvals, and owner attestations.
- Plans to upgrade, replace, or remove assets from the exception scope.

Prioritize direct, recent, and in-scope evidence. A config screenshot only proves state at the capture time; historical logs and periodic test results provide stronger evidence of operating effectiveness.

Where multiple evidence sources exist, check consistency. For instance, if the asset list shows 20 excepted servers but the monitoring report shows only 18 servers, the two servers missing logs must be verified before concluding full scope coverage.

## 9. Practical Example: Legacy Server Unable to Run Endpoint Protection Agent

An enterprise uses a legacy server to control a business workflow. The vendor confirms the operating system no longer supports the current endpoint protection agent. Upgrading immediately would disrupt business equipment; a server replacement project is scheduled to finish in four months.

### Gap and Risk Scenario

The primary control is an endpoint protection agent capable of preventing, detecting, and aiding remediation of malware on servers. The gap is that the server lacks this protection agent. Risk scenario: malware could enter via a connection or compromised account, execute on the server, and spread laterally to related systems, causing disruption or tampering with business data.

### Compensating Control Suite

| Measure | Objective | Verification Method |
|---|---|---|
| Isolate in a dedicated network zone | Reduce reachability of the server from unnecessary zones. | Inspect network diagrams, firewall rules, and test connections from unauthorized zones. |
| Allow connections only from controlled admin hosts | Restrict administrative access sources. | Check source lists, access configs, and admin session logs. |
| Application allow-listing and approved changes | Restrict execution of unauthorized programs. | Check policies, app lists, block logs, and approval workflows. |
| Monitor network traffic and server logs | Detect anomalous activity. | Confirm log sources, trigger test alerts, and inspect handling records. |
| Integrity checking and protected backups | Detect unauthorized changes and support recovery. | Check reconciliation results, backup logs, and recovery drills. |

### Effectiveness Assessment

The assessment team must verify whether controls cover all network interfaces and admin accounts. If the server still has direct Internet connectivity or an admin account can disable allow-listing, the suite is not tight enough. If logs are not collected continuously or nobody handles alerts, detection benefits are limited.

Suppose testing confirms the server communicates only with permitted systems, admin sessions traverse an MFA-enabled bastion, unlisted apps are blocked, and alerts are handled within SLA. These measures can significantly lower intrusion likelihood and detection time. However, they do not necessarily provide all prevention and remediation capabilities of an endpoint protection agent.

The team must document residual risk—for instance, malware traversing an allowed connection, unpatched zero-days, or abuse of legitimate changes. Authorized leadership decides whether to accept this risk level for four months or require additional controls.

### Exception Conditions

The record may require:

1. Keeping the server in the isolated network zone and prohibiting direct Internet connectivity.
2. Permitting administration solely via an MFA-protected bastion with session logging.
3. Checking allow-lists and network rules weekly; retaining results.
4. Continuous alert monitoring during defined operating hours with an on-call responder.
5. Scheduled backup and restore testing, verifying recovery time.
6. Completing server replacement before expiry; any scope change requires re-assessment.

If a condition fails, the owner must report and escalate per process. Exceptions do not auto-renew at expiry.

## 10. Assessing Dependencies and Risks Introduced by Compensating Controls

Compensating controls can introduce new risks if poorly designed or operated. Consider:

- **Privilege concentration:** a bastion host or admin account becomes an overly broad access point.
- **Tool dependencies:** monitoring systems, log servers, or alerting services going down renders controls ineffective.
- **People dependencies:** measures requiring manual checks lack backups or proper on-call rotations.
- **Attack surface expansion:** adding bastions, management ports, or connections may create new access paths.
- **Alert fatigue:** excessive alerts or unclear criteria cause critical events to be missed.
- **Configuration conflicts:** network rules, allow-lists, or emergency procedures may be modified without review.

A control suite is only trustworthy when critical dependencies are also managed. For instance, if all alerts go to a single employee, that person taking leave could eliminate response capability. If a bastion can reach every server using shared credentials, it can become a severe single point of failure.

## 11. Recording Exceptions and Decisions

The exception record must contain enough detail for approvers and auditors to understand why compensating controls were chosen and what risk remains.

| Field | Information to Record |
|---|---|
| Exception ID | Unique identifier for cross-referencing. |
| Primary requirement/control | Unmet requirement and protection objective. |
| Scope | Assets, systems, accounts, data, units, and environments. |
| Exception justification | Technical limits, dependencies, operational needs, or transition phase; with evidence. |
| Risk scenario | Source, event, vulnerability, and potential consequences. |
| Compensating controls | Objective, owner, scope, config, and operation of each measure. |
| Effectiveness assessment | Design, implementation, operation, dependencies, and test results. |
| Evidence | Logs, configs, reports, test records, and attestations. |
| Residual risk | Likelihood, impact, risk level, assumptions, and confidence level. |
| Risk owner | Person accountable for monitoring the exception and actions. |
| Approver | Authorized tier per approval matrix. |
| Conditions and duration | Monitoring metrics, check frequency, expiry date, and renewal conditions. |
| Remediation plan | Actions to restore the primary control or remove assets from scope. |

The approval decision must state clearly whether the exception is approved, conditionally approved, or rejected. Risk owners and control owners must be notified of their obligations. Assessors may recommend an effectiveness rating but do not implicitly hold authority to accept risk.

## 12. Monitoring and Re-Assessment

Compensating controls can lose effectiveness when systems, configurations, staff, or environments change. Re-assess when:

- Assets, OS, applications, data flows, or connections change.
- Exception scope expands or new accounts/devices appear.
- A compensating control is disabled, fails, or fails testing.
- An incident or indicator shows controls failed to prevent/detect events as expected.
- Vendors change support conditions or release an upgrade enabling the primary control.
- Operators, resources, or control providers change.
- New threat techniques reduce the effectiveness of the control suite.
- The exception reaches expiry or approval conditions are not met.

Reviews must determine whether to continue, adjust, justify renewal, or close the exception. When renewing, re-assess justification, effectiveness, residual risk, and authority; do not copy prior approvals without reviewing fresh evidence.

Exceptions should be closed once the primary control is deployed and verified, the system is replaced, or assets leave scope. Upon closure, save completion evidence, closure date, and verifier.

## 13. Common Mistakes in Evaluating Compensating Controls

- **Relabeling measures:** calling an existing measure "compensating" without proving its link to the control objective.
- **Counting quantity instead of effectiveness:** multiple measures do not equal equivalent protection; assess actual effect.
- **Missing risk pathways:** controls protect one interface while assets remain exposed via another path.
- **Failing to check independence:** compensating controls depend on the same compromised account or component.
- **Relying on docs over operations:** policy is published, but configs or processes are not executed.
- **Accepting alerts without response:** detection provides no impact reduction without intake and handling.
- **Counting planned measures:** future plans are counted as active controls.
- **Omitting residual risk:** assuming compensating controls eliminate risk completely.
- **No time limits:** temporary exceptions become permanent without remediation plans.
- **Ignoring mandatory obligations:** using internal approval to replace legal or contractual requirements.

## 14. Applied Exercise

A financial organization uses a legacy application to process several internal transactions. The application does not support MFA and the vendor has no upgrade planned for the next six months. Operations accounts have access to transaction data; the app connects to a database and a reporting service. The organization can place the app in an isolated network zone, restrict access via a bastion host, monitor queries, and record admin sessions.

**Tasks:**

1. Identify the unmet primary control, control objective, and exception scope.
2. Write a risk scenario if credentials are leaked or accounts are abused.
3. Evaluate each compensating control across design, implementation, operating effectiveness, and scope.
4. Identify remaining access paths and dependencies of the bastion host and monitoring system.
5. Propose evidence and tests to verify control suite effectiveness.
6. Estimate residual risk, stating assumptions and confidence level.
7. Propose conditions, duration, owners, approval tier, and exception closure plan.

**Analysis hints:**

- The bastion host must be protected with MFA, least privilege, session management, and monitoring; if reachable directly or sharing accounts, compensating effectiveness drops.
- The isolated network zone must be verified via network rules and unauthorized-source tests; verify connections to both the database and reporting service.
- Query monitoring is effective only when data is fully collected, alert thresholds are appropriate, and responders act within SLA.
- Admin session recording supports traceability but does not itself block unauthorized actions; combine with access controls and blocking mechanisms.
- The exception should expire upon upgrade release or after six months; if vendor delays further, re-assess and submit for new approval.

## Key Takeaways

- A compensating control bridges the gap of a primary control by addressing the relevant control objective or risk pathway.
- Assessment must start from the requirement, objective, scenario, and exception scope.
- Check design, implementation, operating effectiveness, scope coverage, dependencies, and response capability.
- Evidence must be direct, recent, and in-scope; controls on paper do not prove effectiveness.
- Residual risk must be assessed separately; never assume compensating controls eliminate risk.
- Exceptions require owners, properly authorized approvers, monitoring conditions, expiry dates, and remediation plans.
- Re-assess when context or control effectiveness changes, and close exceptions when the primary control is restored or assets are removed.

Evaluating compensating controls helps organizations navigate real-world constraints while maintaining risk governance discipline. Decisions are only sound when compensating controls are verified, residual risk is clearly understood, and exceptions are managed through closure.
