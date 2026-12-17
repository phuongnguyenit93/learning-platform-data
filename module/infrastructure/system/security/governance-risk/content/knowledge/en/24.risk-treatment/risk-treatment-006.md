# Selecting Treatment by Objective

## Learning Objectives

After completing this lesson, learners can:

- Explain the relationship between risk treatment objectives, risk appetite, and treatment options.
- Distinguish treatment options: avoid, modify risk, share/transfer, and retain risk.
- Select options based on root causes, likelihood, impact, target risk level, and practical constraints.
- Compare benefits, costs, feasibility, timelines, and emerging risks across options.
- Build a treatment plan with owners, resources, deadlines, metrics, and completion criteria.
- Assess residual risk and submit for approval when risk exceeds authority or appetite.

## 1. Treatment Selection Begins with the Objective

Risk treatment is the process of selecting and implementing measures to modify risk. In information security risk governance, treatment objectives must stem from what the organization seeks to protect or sustain: data confidentiality, transaction integrity, service availability, obligation compliance, human safety, or the ability to achieve business objectives.

A treatment option is meaningful only when it answers: after execution, how must the risk state change to align with approved objectives and limits? If the objective is to reduce customer data breach risk, measures must act on access paths, privileges, data exfiltration ability, or consequences of exposure. If the objective is to sustain payment services, strengthening information security alone without improving recovery capability may fail to address the core issue.

A measure should not be selected merely because the organization already owns a tool or finds it familiar. One must understand the risk scenario, causes, affected assets, current risk level, and the risk level the organization aims to reach. Only then can options be compared and suitable measures identified.

For example, if an HR records system faces unauthorized access risk due to shared accounts, the objective may be to reduce unaccountable access and ensure all sensitive actions are traceable. Options include eliminating shared accounts, issuing individual identities, enforcing strong authentication, limiting privileges, and monitoring. If the objective is to cease processing data entirely in an unneeded application, the appropriate choice may be retiring the application and handling data under approved retention and deletion procedures.

## 2. Defining Risk Treatment Objectives

Before choosing treatment, translate the risk assessment into a verifiable desired outcome. Objectives should tie to specific scenarios, target risk levels, deadlines, and verification criteria.

### 2.1. Clarify What Must Be Protected

Identify business objectives and threatened asset attributes. For information and systems, commonly consider:

- **Confidentiality:** only authorized people or systems can access information.
- **Integrity:** data and configurations are kept accurate and complete, with unauthorized changes detectable.
- **Availability:** services and data are accessible when needed per business requirements.
- **Compliance and privacy:** processing activities satisfy legal, contractual, and policy obligations.
- **Resilience:** the organization can detect, respond, recover, and sustain operations within acceptable limits.

One scenario can affect multiple objectives simultaneously. For instance, ransomware encrypting servers impacts availability while potentially affecting integrity and confidentiality if data was exfiltrated beforehand. Treatment objectives must encompass major consequences rather than addressing only the most visible symptom.

### 2.2. Define Target Risk Level

Target risk is the risk state the organization expects to achieve once treatment measures are deployed and operating as designed. This level must align with approved risk appetite, tolerance, and risk limits.

Example:

| State | Example for Unauthorized Access Risk to HR Data |
|---|---|
| Current risk | Multiple shared accounts, unreviewed privileges; likelihood of unaccountable access is high |
| Treatment objective | Every user has an individual identity, role-based privileges, and all sensitive access is logged |
| Target risk | Likelihood of unauthorized access reduced to a level aligned with appetite; remaining impact controlled via monitoring and response |
| Verification criteria | Zero shared accounts in scope, privileges approved by owners, logs verified, and alerts tested |

Target risk levels should not be set merely to make a scorecard look lower. Target levels must rest on expected measure effectiveness and be confirmed by the risk owner. If target risk still exceeds appetite or limits, consider additional measures, altering the activity, or escalating to proper authority.

### 2.3. Identify Mandatory Conditions

Some requirements cannot be traded off against cost or business benefit. For instance, legal obligations, contractual clauses, data protection rules, or mandatory policies may restrict permissible options. Before comparing options, identify:

- Applicable legal, regulatory, and contractual requirements.
- Enterprise-wide limits or principles that must not be violated.
- Risk levels impermissible to accept under appetite or authority.
- Mandatory deadlines, service commitments, and notification conditions.
- Technical or business dependencies rendering an option infeasible.

## 3. Risk Treatment Options

Common options include avoiding risk, modifying risk through controls, sharing or transferring part of risk, and retaining risk via acceptance decisions. Organizations can combine multiple options within one plan.

### 3.1. Avoid Risk

Avoiding risk means not starting, stopping, or changing an activity that creates risk when other options cannot bring risk to an acceptable level or when the activity's benefit no longer justifies the risk.

Examples:

- Not deploying a data-processing service if mandatory protection requirements cannot be met.
- Retiring outdated applications no longer supported and unable to be securely hardened.
- Removing an unneeded remote access connection.
- Stopping a partner data-sharing workflow lacking valid basis or adequate safeguards.

Risk avoidance can eliminate a specific scenario, yet deciding to halt an activity can introduce other risks such as service outages, switching costs, lost revenue, or contractual impacts. Both shutdown-induced risks and transition plans must be assessed.

### 3.2. Modify Risk

Modifying risk means implementing measures that reduce likelihood, reduce impact, or both. This is the most common option in information security.

**Reducing likelihood** may include:

- Patching vulnerabilities, updating software, and hardening configurations.
- Enforcing multi-factor authentication, least privilege, and segregation of duties.
- Segmenting networks, restricting access, and removing unnecessary services.
- Testing changes, release controls, and source code reviews.
- Training users, validating requests, and tightening process controls.

**Reducing impact** may include:

- Independent backups and restore testing.
- Data segmentation to limit affected scope.
- Appropriate encryption and key management to reduce usability of stolen data.
- Timely monitoring, detection, containment, and incident response.
- Maintaining alternatives, redundancy, and business continuity procedures.

Not every measure reduces both likelihood and impact. Patching may lower the chance of exploiting a specific flaw, yet may not reduce consequences if a valid account is misused. Backups reduce data loss impact but do not prevent data disclosure. Clearly define which part of the scenario a measure affects.

### 3.3. Share or Transfer Risk

Sharing risk involves allocating part of consequences, execution responsibility, or handling capacity to another party via contracts, insurance, outsourcing, or partnership agreements.

Examples:

- Buying cyber insurance to support part of recovery costs or covered liabilities.
- Contracting security monitoring providers to enhance detection capacity.
- Using storage services with commitments on backups, recovery, and service levels.
- Agreeing with partners on data protection duties, incident notification, and response support.

Transfer does not mean the organization is relieved of accountability. The organization may still hold legal obligations, customer responsibilities, vendor oversight duties, and reputational consequences. Contracts also do not guarantee the counterparty can perform during a crisis. Conduct vendor due diligence and review clauses, liability caps, exclusions, insurance scope, notification timelines, and enforceability.

### 3.4. Retain or Accept Risk

Retaining risk is a deliberate decision to keep risk after reviewing options. This may fit when risk sits within appetite, treatment cost is disproportionate to benefit, no more feasible measure exists, or the organization needs a controlled transition window.

Risk acceptance must include:

- Clear description of the scenario and residual risk level.
- Rationale for retaining the risk and options considered.
- Approval by proper authority per the authority matrix.
- Expiration period or re-review conditions.
- Monitoring measures, contingencies, and actions if risk increases.

Internal acceptance decisions must not be used to waive legal obligations, mandatory requirements, or contractual terms. If risk exceeds appetite or limits, escalate to proper authority or alter the activity to bring risk into permissible range.

## 4. Linking Objectives to Treatment Options

One objective may be supported by multiple options. The table below illustrates how issues, objectives, and options connect.

| Objective to Achieve | Potentially Suitable Treatment Option | Verification Question |
|---|---|---|
| Discontinue an activity with uncontrollable risk | Avoid | Can the activity be stopped or changed without creating greater consequences? |
| Reduce likelihood of vulnerability exploitation | Modify risk | Does the measure remove the flaw or block real-world exploitation paths? |
| Reduce outage scope and duration | Modify risk | Are redundancy, containment, and tested recovery options in place? |
| Share part of costs or handling capacity | Share/transfer | Have liability scope, exceptions, and recipient capability been verified? |
| Keep risk within approved limits | Retain/accept | Is risk within appetite, properly authorized, and monitored? |

When an objective spans multiple dimensions, combining options may be necessary. For example, an organization may use a storage vendor to share operational capacity while encrypting data, managing keys independently, and testing service exit plans. Signing a vendor contract alone is insufficient to achieve data protection objectives.

## 5. Process for Selecting a Treatment Option

### Step 1: Confirm the Risk to Treat

Review risk ID, scenario, assets, owner, causes, likelihood, impact, current risk level, and evidence. Check whether the assessment remains valid or changed due to incidents, technology, vendors, or new controls.

Treatment plans should not be built merely from a title like "ransomware risk" or "data leak risk." Understand intrusion vectors, assets, consequences, and enabling conditions.

### Step 2: Define Objectives and Target Risk Level

Describe the desired outcome in a verifiable way. Example: "Reduce unmanaged privileged accounts to zero within payment systems scope and ensure all emergency accounts are approved, monitored, and reviewed quarterly." Objectives should state scope, timeline, expected risk level, and acceptance criteria.

### Step 3: Identify Constraints

Check legal requirements, contracts, appetite, budget, technical capability, staffing, allowable downtime, and dependencies on other projects. Rule out options that fail mandatory requirements or cannot be safely deployed.

### Step 4: Propose Multiple Options

Present realistic choices, including combined options. Each option must describe measures, scope, risk-modification mechanism, prerequisites, and potential new risks.

Do not assume a technical solution is the only answer. A risk can be treated by altering workflows, minimizing collected data, amending contracts, changing vendors, boosting recovery capacity, or disabling a feature.

### Step 5: Compare Benefits, Costs, and Feasibility

Evaluate each option against these criteria:

- Degree of likelihood and/or impact reduction.
- Alignment with appetite and target risk level.
- CapEx, OpEx, switching, and maintenance costs.
- Implementation time and duration of continued exposure.
- Capability, resources, and vendor dependencies.
- Impact on user experience and business operations.
- New risks introduced by the measure itself.
- Ability to verify effectiveness and sustain long-term.

### Step 6: Select Option and Identify Approver

Select the option best aligned with objectives, appetite, and constraints. Document rationale for selection, rejected options, and accepted trade-offs. Identify the approver based on risk level, impact scope, and budget authority.

### Step 7: Build an Implementation Plan

Turn the choice into concrete actions with owners, deadlines, resources, dependencies, deliverables, and completion evidence. For major measures, split into milestones to lower risk during transition.

### Step 8: Verify and Assess Residual Risk

Post-deployment, verify measures operate across the intended scope and are effective. Reassess likelihood, impact, and residual risk using evidence. If remaining risk exceeds appetite or target, add measures or escalate for an authorized decision.

## 6. Comparing Options by Value and Feasibility

A technically strong option that takes too long to deploy may leave the organization exposed for an extended period. A cheap option that misses the root cause may generate recurring operational costs. Therefore, evaluate both outcomes and execution feasibility.

Example comparison table for unauthorized access risk in a records storage system:

| Option | Primary Benefit | Cost / Trade-off | Conditions to Check |
|---|---|---|---|
| A. Patch and harden existing system | Reduces vulnerabilities and attack surface | Requires maintenance windows, compatibility testing | Does the patch address the flaw; can it roll back on error? |
| B. Replace storage platform | Eliminates legacy architectural limits and improves controls | High switching cost, migration and outage risks | Migration capability, access rights, integrity, and exit plan |
| C. Outsource managed storage service | Adds operational and monitoring capability | Vendor dependency, recurring fees, contract risk | Vendor due diligence, data location, audit rights, incident notice |
| D. Restrict features and access scope | Reduces exposure quickly during transition | May reduce convenience or increase manual steps | Business unit confirms restricted scope and duration |
| E. Time-bound risk acceptance | Avoids immediate disruption while awaiting deployment | Risk persists and requires tight monitoring | Proper authority, rationale, compensating controls, expiration date |

Criteria should not be scored by gut feel and summed without defined weights. If a weighted scoring model is used, agree on criteria, scoring definitions, and approvers upfront. Mandatory conditions can disqualify an option regardless of an attractive total score.

### 6.1. Cost-Benefit Evaluation

Treatment cost is more than tool purchase price. Include deployment, integration, training, operation, monitoring, maintenance, switching, outage, and service exit costs. Benefits may include reduced expected loss, reduced downtime, lower potential liabilities, improved detection, and stronger customer trust.

Not every benefit converts cleanly to currency. When hard to quantify, document grounded qualitative criteria such as reduction in exposed data scope, recovery time, or degree of obligation compliance.

### 6.2. Examining Risks Introduced by Treatment

Treatment measures can generate new risks. For example, deploying strong authentication can cause disruption without account recovery procedures; migrating data to a new vendor introduces migration risks; centralizing monitoring on one platform creates a new dependency point; encrypting data can prevent recovery if keys are lost.

Each option needs a step to identify emerging risks, assess them, and plan controls. Emerging risks may need to be logged as separate scenarios in the risk register.

## 7. What Should a Treatment Plan Include?

A risk treatment plan should be clear enough for implementers to know what to do and for reviewers to verify results.

| Field | Content |
|---|---|
| Risk ID | Link to the assessed risk record |
| Treatment objective | Desired outcome and target risk level |
| Treatment option | Avoid, modify, share/transfer, retain, or combined |
| Specific measures | Controls, workflow, contract, technology, or operational changes required |
| Action owner | Person accountable for completing each action |
| Approver | Authority over the plan and residual risk |
| Resources and budget | Staffing, tools, cost, and time needed |
| Timeline | Start date, intermediate milestones, completion deadline, and review date |
| Dependencies | Systems, vendors, projects, or other decisions required beforehand |
| Metrics and evidence | How deployment and measure effectiveness are verified |
| Emerging risks | New risks created by treatment and how they are handled |
| Residual risk | Expected level and post-deployment assessment results |
| Status | Not started, in progress, pending verification, completed, or overdue |

Plans must be updated when scope, timelines, resources, or control effectiveness change. Completing a task does not automatically mean the risk is treated; verify outcomes and reassess the risk.

## 8. Practical Example: Selecting Treatment for Customer Data

An enterprise stores customer data on a cloud platform. Assessment reveals several accounts hold broad privileges, access rights are not reviewed regularly, and logs are insufficiently monitored. The risk scenario is an attacker compromising an account to access and exfiltrate customer data. Potential impact includes personal data exposure, response costs, notification obligations, and loss of trust.

**Treatment objective:** reduce likelihood of unauthorized access, limit exfiltratable data volume, detect anomalous behavior, and ensure timely response capability. Target risk level must fall within approved appetite.

**Options considered:**

1. **Modify risk:** remove unnecessary accounts, issue individual identities, enforce multi-factor authentication, least privilege, and periodic access reviews.
2. **Reduce impact:** classify data, cap data exports, apply appropriate encryption, segregate storage zones, and control keys.
3. **Enhance detection:** enable comprehensive logging, centralize anomalous access alerts, and test response workflows.
4. **Share partial risk:** re-evaluate vendor contracts and security capability, requiring investigation support, incident notice, and control evidence.
5. **Partially avoid activity:** stop collecting unneeded data fields and purge expired data per approved retention procedures.

**Selection:** combine risk modification, impact reduction, and improved detection. Hiring a vendor does not replace the enterprise's responsibility for data. Halting redundant data collection also narrows consequence scope. If any accounts cannot be removed immediately due to technical dependencies, enforce restricted rights, heightened monitoring, and time-bound exceptions.

**Plan and verification:** the platform owner removes redundant accounts and configures authentication; the data owner approves access roles; information security verifies logs and alerts; legal/procurement reviews vendor clauses. Completion evidence includes account inventories, access review results, authentication configurations, alert tests, data export check records, and approval decisions.

Post-deployment, reassess likelihood and impact using evidence. Even if privileges are narrowed, if bulk data can still be exported via one valid account, consider export caps, anomaly detection, and workflow controls. Close the plan only when objectives are met or residual risk has been decided by proper authority.

## 9. Managing Residual Risk and Acceptance Decisions

Residual risk is the risk remaining after treatment measures are deployed. It can exist due to technical limits, cost, dependencies, human factors, or irreducible uncertainty.

When assessing residual risk:

- Verify measures are deployed in the right scope with operating evidence.
- Reassess likelihood and impact using the same prior methodology.
- Examine risks introduced by treatment.
- Compare against approved appetite, tolerance, and limits.
- Identify the authority to accept or require additional treatment.
- Record expiration period, re-review conditions, and monitoring metrics.

Distinguish target risk from actual residual risk. Target risk is a planning expectation; residual risk is recorded only after controls are deployed and verified. Do not lower risk scores simply because a plan was approved or a tool was purchased.

If residual risk falls within appetite, the authorized person still confirms per organizational process. If it exceeds appetite or limits, add treatment, alter the activity, or escalate to higher levels. Acceptance requires an expiration period and review when conditions change.

## 10. Monitoring Treatment Effectiveness

Monitoring tracks not just whether actions finished, but whether risk actually declined. Combine execution metrics with outcome metrics.

| Metric Type | Example | What Needs Proving |
|---|---|---|
| Progress | On-time action completion rate | Plan is executing per commitments |
| Coverage | Percentage of privileged accounts reviewed | Measures apply across the intended target scope |
| Effectiveness | Rate of alerts tested successfully | Controls operate per design objectives |
| Risk outcome | Number of accounts with excess privileges; unhandled anomalous accesses | Exposure or likelihood is decreasing |
| Recovery | Actual restore time in drills | Impact and outage duration can be limited |
| Exceptions | Number of overdue or unapproved exceptions | Residual risk is governed under proper authority |

Metrics need definitions, data sources, frequency, accountable owners, and action-trigger thresholds. A high completion rate does not prove effective treatment if measures miss root causes or operate improperly.

Review plans upon incidents, architectural changes, vendor changes, audit findings, regulatory shifts, or indicators showing control degradation. If measures miss objectives, revise the plan and reassess risk.

## 11. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Risk owner | Proposes objectives, selects options, monitors risk, and owns acceptance proposals |
| Asset/process owner | Defines protection needs, scope, criticality, and business impact |
| Action implementer | Executes measures, supplies evidence, and reports deviations |
| InfoSec / risk management | Advises on methodology, assesses suitability, tracks metrics, and challenges assumptions |
| Procurement / legal / vendor mgmt | Reviews terms, obligations, insurance, liabilities, and enforceability |
| Authorized leadership | Approves plans, budgets, exceptions, and risk acceptance within delegated limits |
| Internal audit | Independently assesses design, implementation, and effectiveness of treatment mechanisms |

Control implementers do not automatically hold authority to accept residual risk. Advisory teams do not replace risk owner accountability. Separate proposers, approvers, implementers, and verifiers to avoid role conflicts.

## 12. Common Mistakes

- **Choosing tools before defining objectives:** buying familiar solutions that miss scenario causes or consequences.
- **Focusing solely on likelihood reduction:** overlooking impact limitation, detection, and recovery measures.
- **Treating transfer as total relief:** neglecting vendor oversight, contract terms, and remaining duties.
- **Accepting risk without authority:** failing to check appetite, limits, and approval matrices.
- **Ignoring emerging risks:** new measures introduce new points of failure, dependencies, or disruptions.
- **Treating target risk as achieved outcome:** lowering scores before measures are deployed and verified.
- **Lacking owners and deadlines:** plans exist on paper with no one accountable for delivery.
- **Using completion rate as sole evidence:** failing to verify control operation and risk reduction.
- **Not managing exceptions:** letting interim measures drag on without hard deadlines or re-approval.
- **Not reassessing after changes:** sticking to old options despite changed risks, tech, or context.

## 13. Self-Check Exercise

**Scenario:** An organization uses an on-premises server to store contract records. The server is end-of-support, has unpatched flaws, and access rights have not been reviewed. Business units still need the data for six months to finish migrating to a new system. Powering off the server immediately would disrupt workflows and potentially impact retention duties.

Complete the following tasks:

1. Define treatment objectives for the six-month transition and target risk state.
2. Propose at least three treatment options, potentially combining avoid, modify, share, or retain.
3. Compare benefits, costs, timelines, feasibility, and emerging risks for each option.
4. Identify immediate interim measures to reduce exposure.
5. Identify action owners, exception approvers, and required evidence.
6. Describe how to assess residual risk and conditions to decommission the legacy server.

A strong plan may restrict server access, isolate networks, back up and test restores, heighten monitoring, and review accounts while executing a time-bound migration plan. Keeping the server running for six months requires business justification, risk assessment, compensating controls, authorized approval, and review milestones. Once the new system is fully validated, migrate data, reconcile, handle retention, and decommission the legacy server per approved procedures.

## Conclusion

Selecting treatment by objective keeps organizations focused on required outcomes rather than deploying measures out of habit. Evaluators must understand the scenario, set target risk levels, check constraints, compare avoid, modify, share, or retain options, and build plans with owners and evidence. Post-deployment, effectiveness must be verified, residual risk assessed, and any acceptance decisions kept within approved appetite and authority.
