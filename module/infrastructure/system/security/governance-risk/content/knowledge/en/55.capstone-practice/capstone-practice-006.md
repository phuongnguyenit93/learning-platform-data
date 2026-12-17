# Selecting Risk Treatment

Selecting risk treatment is the process of determining how an organization will respond to an identified and assessed risk to bring the risk level within acceptable limits or alter operating conditions to protect objectives. Decisions must consider risk appetite, legal and contractual obligations, current control effectiveness, cost, feasibility, implementation time, dependencies, and residual risk.

Risk treatment is not merely picking a technical measure. An option may combine process changes, authorization, technology, contracts, training, monitoring, and business decisions. For example, to reduce the risk of a supplier accessing customer data without authorization, an organization can restrict the data visible to the supplier, enforce named accounts, grant temporary permissions, log access sessions, periodically review permissions, and add contract clauses. Insurance or indemnity clauses can share part of financial consequences, yet do not replace data protection responsibilities.

Within the **SECURITY_GOVERNANCE_RISK** module, this practice exercise connects asset identification, risk assessment, risk appetite, treatment selection, control ownership, risk acceptance, evidence, and governance reporting. Learners work with a digital enterprise scenario, compare options, make justified decisions, and build a trackable implementation plan.

## 1. Learning Objectives and Capstone Deliverables

After completing this exercise, learners can:

- describe a risk using cause, event, and consequence structure;
- identify affected assets, processes, data, and stakeholders;
- distinguish inherent risk, current risk, residual risk, and target risk;
- compare risk levels against appetite and tolerance;
- propose multiple suitable treatment options;
- evaluate trade-offs in effectiveness, cost, time, and feasibility;
- select a primary option and explain why;
- design actions, controls, owners, deadlines, and evidence;
- determine post-implementation residual risk;
- identify approval authorities and risk acceptance conditions;
- design KRIs, warning thresholds, and escalation triggers;
- present decisions to management and the risk committee.

### 1.1. Required Deliverables

A complete capstone record includes:

1. context, scope, and risk statement description;
2. risk assessment and appetite comparison table;
3. at least three treatment options;
4. comparison matrix and selection rationale;
5. treatment plan with owners, deadlines, and evidence;
6. residual risk assessment and acceptance decision if applicable;
7. KRIs, thresholds, triggers, and monitoring plan;
8. governance decision record and executive summary message.

Figures in the scenario are assumed for learning purposes. When applied to an actual organization, substitute approved data, scales, appetite, and authority matrices.

## 2. Scenario Context

### 2.1. Hypothetical Enterprise

Sao Viet Digital operates an online payment platform and customer service portal. The platform processes customer identifying details, transaction records, support history, and certain personal data. The company uses:

- cloud infrastructure to run applications and store data;
- a contact center supplier to handle customer inquiries;
- an identity provider to authenticate employees and customers;
- an internal operations team to manage cloud, networks, and applications;
- a ticketing system to log support requests;
- a provisioning process for supplier agents when transaction lookup is required.

Executive management wants to expand customer support hours yet cannot hire enough internal staff immediately. The company is renewing its contact center contract and considering expanding data access scope to shorten handling times.

### 2.2. Relevant Assets and Activities

| Asset/Activity | Description | Owner |
|---|---|---|
| Customer profile | Customer identifying records and contact details | Data owner |
| Transaction record | Transaction info, status, and reconciliation | Payment service owner |
| Support portal | Application used by contact center agents for lookup | Product owner |
| Identity platform | Employee authentication and identity management | IAM owner |
| Cloud environment | Applications, databases, logs, and network | Cloud platform owner |
| Support process | Receiving, verifying, and resolving requests | Customer operations |
| Supplier relationship | Contact center contract, staff, permissions, and obligations | Vendor owner |

### 2.3. Current Control State

Preliminary assessment reveals:

- some supplier accounts are named individually, yet some shifts still use shared accounts;
- MFA is enabled for most accounts, yet a legacy account group has not migrated;
- permissions are granted by job group without automated expiration;
- supplier agents can view more data fields than necessary;
- access logs are retained for 30 days with no alerting on anomalous behavior;
- access reviews occur inconsistently across teams;
- the contract contains generic security clauses without detailing incident notification timelines or control evidence;
- operations can revoke permissions, yet requires manual requests from the vendor owner.

### 2.4. Risk Statement

**Due to contact center agent permissions not being consistently restricted and monitored, supplier accounts could be misused or compromised to access and disclose customer data beyond support needs, leading to privacy breaches, financial loss, service disruption, and reputational harm.**

This risk statement identifies:

- cause: broad access permissions, shared accounts, inconsistent MFA, incomplete monitoring and reviews;
- event: supplier account misused or compromised;
- consequence: unauthorized access and data disclosure, legal, financial, operational, and reputational impacts.

## 3. Defining Objectives and Decision Criteria

Before choosing a treatment, establish what must be protected and which conditions are non-negotiable.

### 3.1. Business Objectives

- sustain customer support during extended hours;
- enable contact center agents to look up precisely required information;
- protect customer data;
- maintain activity traceability;
- meet legal, contractual, and internal policy obligations;
- avoid disrupting service due to untested control changes.

### 3.2. Assumed Risk Appetite

Sao Viet Digital has a low appetite for unauthorized access and personal data disclosure. The company does not accept using shared accounts to access customer data in production. Residual risks involving sensitive data are considered only within defined authority and conditions.

### 3.3. Selection Criteria

| Criterion | Question |
|---|---|
| Appetite/tolerance | Does the option bring risk within thresholds? |
| Mandatory obligations | Does it meet laws, contracts, and policies? |
| Effectiveness | Does it reduce likelihood, impact, or both? |
| Feasibility | Can it be deployed with current capabilities and technology? |
| Time | Does it reduce risk in time before service expansion? |
| Cost | Are total capital and operating costs reasonable? |
| Operational impact | Does it slow or disrupt customer support? |
| Dependencies | Does it introduce new dependencies on tools or suppliers? |
| Verifiability | Is there evidence to verify controls operate? |
| Residual risk | What risk remains post-treatment and who holds acceptance authority? |

Legal obligations and mandatory conditions act as decision constraints. Low cost or high business benefit cannot justify an option that breaches obligations.

## 4. Pre-Treatment Risk Assessment

### 4.1. Distinguishing Risk Levels

- **Inherent risk:** risk level prior to accounting for controls.
- **Current risk:** risk level under current conditions, after accounting for existing and operating controls.
- **Residual risk:** risk remaining after treatment measures are deployed and verified.
- **Target risk:** expected risk level upon completing the treatment plan.

Incomplete plans do not reduce current risk. Target risk must not be recorded as residual risk merely because an owner is assigned or budget is approved.

### 4.2. Illustrative Assessment

Use a 1–5 qualitative scale for likelihood and impact. Composite scores support screening only, not replacing specialist judgment.

| Factor | Rating | Basis |
|---|---|---|
| Inherent likelihood | 4 — High | Many third-party accounts and remote access privileges exist |
| Inherent impact | 5 — Very High | Customer and transaction data could be disclosed |
| Inherent score | 20/25 | Likelihood × Impact, used for screening |
| Current likelihood | 3 — Medium | Partial MFA, role grouping, and basic logs exist |
| Current impact | 5 — Very High | If accessed successfully, data could be exposed at significant scale |
| Current score | 15/25 | Still high and exceeds assumed appetite |

These scores are assumed. Real organizations must define each level's descriptors and scoring basis. Do not treat 15/25 as a probability or monetary loss.

### 4.3. Current Control Assessment

| Control | Design | Operating | Gap |
|---|---|---|---|
| Named account | Partially deployed | Does not cover all shifts | Shared accounts still exist |
| MFA | Present | Not enforced across all | Legacy accounts retain exceptions |
| Role-based access | Permission groups exist | Inconsistent reviews | Broad permissions and hard to expire |
| Access logging | Logging exists | Short retention, limited alerts | Fails to detect anomalous behavior promptly |
| Contractual security | Generic clauses exist | Incomplete evidence | Notification SLAs and controls unclear |
| Access review | Process exists | Executed inconsistently | Lacks owner and fixed schedule |

### 4.4. Assessment Conclusion

Current risk still breaches assumed appetite due to shared accounts, incomplete MFA coverage, broad permissions, and limited detection capability. Treatment is needed to reduce risk quickly while establishing sustainable controls before expanding data scope.

## 5. Risk Treatment Options

Treatment options are often combined. Selection must align with causes, events, consequences, and acceptance limits.

### 5.1. Avoid

Avoid risk by not starting, halting, or altering the activity that creates risk.

Examples:

- disallow supplier access to production data;
- stop sensitive data lookup features from the contact center;
- discontinue a service or supplier failing mandatory requirements;
- bring the process back in-house if external access cannot be controlled.

Benefits include eliminating or sharply reducing a risk source. Trade-offs include losing business benefits, reduced service capacity, or new risks created by changing processes.

### 5.2. Modify Likelihood

Alter conditions so the event is less likely to occur.

Examples:

- eliminate shared accounts;
- enforce mandatory MFA;
- use individual identities and least privilege;
- grant just-in-time access with automatic expiration;
- use privileged access management;
- restrict access by device, network address, or suitable conditions;
- review permissions and revoke accounts no longer needed;
- train supplier agents on procedures and incident reporting.

### 5.3. Modify Impact

Reduce damage severity if the event occurs.

Examples:

- display only minimal data fields;
- mask or tokenize sensitive information;
- segment data and permissions;
- enforce DLP and data export controls;
- apply encryption and key management;
- limit the number of records searchable;
- detect and isolate anomalous access sessions;
- prepare response and notification procedures.

Reducing likelihood and reducing impact complement each other. Preventive controls can fail, so layers limiting consequences are necessary.

### 5.4. Share/Transfer

Transfer or share part of the impact via contracts, specialized providers, outsourcing arrangements, or insurance.

Examples:

- require the supplier to bear security and incident notification obligations;
- specify audit rights, evidence, and investigation support;
- agree on contractual indemnities within contract scope;
- purchase appropriate cybersecurity insurance;
- hire specialized monitoring or incident response services.

Transfer does not eliminate the organization's accountability for data, customers, and legal obligations. Insurance has limits, exclusions, and claim procedures; it does not replace technical controls.

### 5.5. Retain/Accept

The organization decides to keep residual risk when it sits within permitted limits or when valid justification exists for acceptance within authority.

The decision must state:

- scenario and scope;
- current/residual rating;
- rationale for acceptance;
- impact on appetite;
- compensating controls;
- risk owner;
- approver;
- timeframe and review date;
- triggers invalidating the decision.

Accepting risk does not mean doing nothing. It may entail maintaining existing controls, tighter monitoring, or accepting partial risk short-term while an approved treatment plan is underway.

### 5.6. Remove the Source

The organization can eliminate the cause or risk source, such as deleting shared accounts, purging unnecessary data, replacing outdated libraries, or terminating unused connections. Verify that removal does not trigger unintended impacts.

### 5.7. Increase Risk to Pursue an Opportunity

In some contexts, an organization may deliberately increase risk acceptance to seize an opportunity while applying control conditions—for example, rolling out a new service channel by customer cohort to validate demand. Increasing risk must remain within appetite, receive approval, and have pilot limits.

### 5.8. Comparing Options

| Option | Primary Effect | Benefit | Limitations / Questions to Check |
|---|---|---|---|
| Avoid | Eliminates activity or risk source | Sharp exposure reduction | Lost benefits, service impact |
| Modify likelihood | Reduces probability of occurrence | Proactive prevention | Controls may be bypassed |
| Modify impact | Reduces consequence if event occurs | Caps loss | Does not fully prevent event |
| Share/transfer | Shares part of impact | Leverages external capacity or financial mechanism | Does not transfer full accountability |
| Retain/accept | Keeps risk within allowed limits | Avoids disproportionate cost | Requires authority, monitoring, and review |
| Remove source | Eliminates concrete cause | Fixes root of one source | Requires dependency checks |

## 6. Developing Options for Sao Viet Digital

### 6.1. Option A — Avoid Risk

Pause production data lookup permissions for the contact center and route sensitive inquiries to internal staff.

**Benefits:**

- sharply cuts external identities able to access data;
- reduces dependence on controlling supplier accounts;
- deployable rapidly if internal processes are ready.

**Limitations:**

- increases load on internal teams;
- may lengthen support handling times;
- leaves other existing supplier permissions unaddressed;
- may degrade service levels during extended hours.

**Conditions:** identify paused data/activity groups, handoff workflow, accountable personnel, and criteria for reopening.

### 6.2. Option B — Reduce Likelihood and Impact via Multi-Layered Controls

Deploy individual identities for every supplier agent, mandatory MFA, least privilege, temporary access, session recording, field-level restrictions, anomaly alerting, and periodic access reviews.

**Benefits:**

- directly addresses key root causes;
- preserves customer support capacity;
- creates audit traceability;
- lowers both unauthorized access likelihood and potentially exposed data volume.

**Limitations:**

- requires system and process changes;
- incurs deployment, monitoring, and support costs;
- requires coordination with the supplier;
- may hurt productivity if temporary access and approvals are poorly designed.

**Conditions:** deploy in phases, test before production, and establish fallback support if provisioning fails.

### 6.3. Option C — Share Partial Risk via Contracts and Insurance

Amend the contract to specify data protection duties, incident notifications, investigation support, evidence delivery, audit rights, subprocessor management, and indemnities. Evaluate suitable insurance.

**Benefits:**

- clarifies supplier obligations;
- strengthens leverage to demand support and evidence;
- may share part of financial losses.

**Limitations:**

- does not prevent unauthorized access;
- indemnities may not cover full impact;
- claims depend on contract/policy terms;
- organization remains accountable to customers and obligations.

**Conditions:** legal review, identify subprocessors, liability caps, and notification procedures.

### 6.4. Option D — Temporarily Accept Current Risk

Keep current access permissions unchanged while awaiting an upgrade program.

**Benefits:**

- no immediate operational disruption;
- avoids short-term change costs.

**Limitations:**

- current risk breaches assumed appetite;
- shared accounts and partial MFA persist;
- lacks monitoring evidence;
- hard to defend the decision as reasonable if an incident occurs.

**Conditions:** considered only with justification, immediate compensating measures, narrow scope, short timeframe, and authorized acceptance. For this scenario, keeping the entire current state is not recommended.

### 6.5. Option E — Combined Approach

During the transition phase:

- suspend shared accounts and access to sensitive data fields;
- permit access only for verified agents with individual identities and MFA;
- restrict permissions and access duration;
- add daily monitoring and reviews during the initial phase;
- amend contract and establish notification duties;
- deploy masking and automated access reviews.

Combined options typically reflect reality better than a single choice. Clearly indicate which components are risk reduction, which are sharing, and which are temporary operating conditions.

## 7. Comparing and Selecting an Option

### 7.1. Evaluation Matrix

Score qualitatively 1–5, where 5 is more favorable. For cost, complexity, and operational impact, invert the scale if 5 means costly or adverse. Do not sum scores mechanically when criteria differ in importance.

| Criterion | A: Avoid | B: Modify | C: Share | D: Accept Current State | E: Combined |
|---|---:|---:|---:|---:|---:|
| Direct risk reduction | 5 | 5 | 1 | 1 | 5 |
| Service continuity | 2 | 4 | 4 | 5 | 4 |
| Speed of exposure reduction | 4 | 3 | 2 | 1 | 4 |
| Verifiability | 4 | 5 | 3 | 1 | 5 |
| Impact reduction | 3 | 5 | 1 | 1 | 5 |
| Ability to meet appetite | Possible | Possible | Insufficient alone | No | Possible |

The matrix is a discussion aid. Final decisions must weigh mandatory constraints, risk levels, real costs, and implementation feasibility. Never allow total scores to mask a non-negotiable condition.

### 7.2. Recommended Choice

For this scenario, select **Option E — Combined**, wherein:

1. eliminate shared accounts immediately;
2. temporarily restrict access to sensitive data during transition;
3. enforce named identity, MFA, and least privilege;
4. grant time-bound temporary access with approval;
5. reduce impact via masking, query limits, and export controls;
6. enhance logging, alerting, and access reviews;
7. amend contracts to clarify obligations and evidence;
8. evaluate insurance as supplemental loss-sharing, not a control replacement.

This choice balances maintaining service against a low appetite for unauthorized access. It reduces both likelihood and consequence while improving detection and traceability.

### 7.3. Non-Negotiable Conditions

- shared accounts must not continue in production;
- MFA must apply to all identities with access rights;
- data access permissions must be limited by job duties;
- exceptions must be time-bound and properly authorized;
- sensitive data scope must not expand prior to readiness checks;
- transitioning to the new state requires verification evidence.

## 8. Designing the Treatment Plan

The treatment plan turns the decision into concrete actions. Each action links to a cause, control, owner, deadline, and evidence.

### 8.1. Sample Action Plan

| ID | Action | Treatment Type | Owner | Assumed Deadline | Completion Evidence |
|---|---|---|---|---|---|
| T-01 | Revoke and disable shared accounts | Remove source / Modify likelihood | IAM owner | 7 days | Account list and revocation logs |
| T-02 | Provision individual identities per supplier agent | Modify likelihood | Vendor owner + IAM | 14 days | Identity list and confirmations |
| T-03 | Enforce mandatory MFA for all access accounts | Modify likelihood | IAM owner | 14 days | Policy and coverage report |
| T-04 | Design least-privilege roles by duty | Modify likelihood/impact | Data owner + Product owner | 21 days | Role matrix and test results |
| T-05 | Grant JIT access with automatic expiration | Modify likelihood | Platform team | 30 days | Workflow, grant/revoke logs |
| T-06 | Mask sensitive data fields | Modify impact | Product owner | 30 days | Test cases and masked config screenshots |
| T-07 | Centralize logs and alert on anomalous access | Modify likelihood/impact | SOC owner | 30 days | Log sample, alert test, runbook |
| T-08 | Conduct monthly supplier access reviews | Modify likelihood | Vendor owner | Start within 14 days | Access review minutes |
| T-09 | Update contract and subprocessor clauses | Share | Procurement + Legal | 45 days | Approved contract/addendum |
| T-10 | Exercise access revocation and suspected leak response | Modify impact | SOC + Operations | 60 days | Exercise minutes and action log |

Timelines are illustrative only. Owners must confirm capacity, dependencies, and deployment schedules before committing.

### 8.2. Distinguishing Action from Control

- **Control:** mechanism designed to prevent, detect, or reduce risk impact.
- **Action:** task required to deploy, fix, or improve a control.
- **Evidence:** data proving the action is complete and the control operates.

For instance, "mandatory MFA" is the control; "configuring policy and migrating legacy accounts" is the action; "coverage report and login test results" is the evidence.

### 8.3. Implementation Sequence

Prioritize closing gaps that could allow unauthorized access immediately:

1. halt shared accounts and audit account inventory;
2. revoke unnecessary permissions;
3. enable MFA and verify identities;
4. restrict data fields;
5. deploy JIT and monitoring;
6. finalize contracts, exercises, and effectiveness reviews.

Sequence may adapt to architecture and risk, yet never allow a critical gap to persist merely because a long-term project is unfinished.

## 9. Assessing Residual Risk and Risk Acceptance

Post-implementation, reassess risk level based on evidence.

### 9.1. Assumed Residual Risk

After:

- shared accounts are disabled;
- MFA covers all accounts;
- roles are restricted;
- JIT permissions expire automatically;
- masking and query limits operate;
- logs are centralized and alerts tested;
- access reviews have a schedule and owner;

the assumed assessment could be:

| Factor | Pre-Treatment | Expected Post-Treatment |
|---|---|---|
| Likelihood | 3 — Medium | 2 — Low |
| Impact | 5 — Very High | 4 — High |
| Illustrative Score | 15/25 | 8/25 |
| Appetite | Breaches | Needs re-comparison against approved thresholds |

The 8/25 score is merely an example. Never confirm this residual risk until actions complete and control evidence is verified.

### 9.2. Reassessment Conditions

- inspect identity inventory and MFA coverage;
- sample roles and verify effective permissions;
- test JIT provisioning and verify automatic expiration;
- test masking across data types;
- simulate anomalous access to verify alerts;
- verify logs cover required sources, accurate timestamps, and cannot be altered by routine operators;
- inspect access review minutes;
- verify contract and notification contacts.

### 9.3. When Is Risk Acceptance Required?

If post-treatment risk remains beyond elimination feasibility, determine:

- residual risk level;
- extent of appetite breach;
- reasons further reduction is currently infeasible;
- compensating measures;
- acceptance timeframe;
- owner and approver;
- triggers invalidating acceptance.

If residual risk breaches the organization's low appetite, escalate per the authority matrix. Never automatically treat a lower score than before as acceptable.

### 9.4. Risk Acceptance Template

~~~text
Risk ID:
Risk statement:
Scope / affected assets:
Current risk:
Treatment completed:
Evidence reviewed:
Residual risk:
Appetite/tolerance status:
Reason for acceptance:
Compensating controls:
Risk owner:
Approving authority:
Approval date:
Expiry / review date:
Trigger for reassessment:
Conditions:
~~~

### 9.5. Limits of Risk Acceptance

Risk acceptance is a governance decision on residual risk within permitted bounds. It does not waive legal obligations, licensing terms, or mandatory contractual commitments. Requesters must not self-approve their own risks when the authority matrix requires another tier to decide.

## 10. KRIs and Post-Treatment Monitoring

Post-treatment, track whether controls sustain effectiveness and whether risk creeps back up.

### 10.1. Proposed KRIs

| KRI | Definition | Illustrative Threshold | Action |
|---|---|---|---|
| Shared account count | Active shared accounts | 0 | Block access and escalate |
| MFA coverage | Share of supplier identities with MFA | 100% | Revoke access for non-compliant accounts |
| Excess privilege | Permissions exceeding approved roles | 0 unexcepted permissions | Revoke and review |
| Expired access | Expired sessions/permissions still active | 0 | Auto-revoke and investigate |
| Access review overdue | Permission groups overdue for review | 0 critical groups | Escalate to vendor owner |
| Abnormal access alert | Critical alerts unresolved within SLA | 0 past SLA | Trigger SOC playbook |
| Data export anomaly | Data exports exceeding baseline | Per calibrated threshold | Investigate and restrict session |
| Supplier incident notification | Time from detection to contract notification | Within SLA | Escalate and assess obligations |

Thresholds must be calibrated with real data. KRIs need sources, owners, frequencies, calculation rules, and false-positive handling.

### 10.2. Leading and Lagging Indicators

- Leading: MFA coverage, overdue permissions, overdue access reviews, anomalous alerts.
- Lagging: unauthorized access incidents, exposed record counts, losses, and complaints.

Leading indicators catch degradation before incidents occur. Lagging indicators reflect consequences already realized. Monitor both.

### 10.3. Reassessment Triggers

- discovery of new shared accounts;
- subprocessor changes;
- expansion of data fields or features;
- incidents or near misses;
- KRI threshold breaches;
- legal or contractual changes;
- IAM/PAM or logging tool unavailability;
- changes in operating model or access regions.

## 11. Governance, Roles, and Authority

### 11.1. Key Roles

| Role | Responsibility |
|---|---|
| Executive sponsor | Approves resources and decisions exceeding operational authority |
| Business owner | Defines business impact and service priorities |
| Risk owner | Owns risk statement, assessment, and treatment plan |
| Control owner | Designs, operates, and provides control evidence |
| CISO/security | Evaluates security risk and control requirements |
| Data owner | Defines data classification, access permissions, and data minimization |
| IAM/platform team | Deploys identities, MFA, JIT, logging, and guardrails |
| Vendor owner | Manages supplier relationship, personnel, and control effectiveness |
| Procurement/Legal | Evaluates contracts, liabilities, and obligations |
| SOC/Operations | Monitors, responds, and verifies controls |
| Internal audit | Independently assesses governance design and effectiveness |

### 11.2. Reference RACI

| Activity | Business owner | Risk owner | CISO | IAM/Platform | Vendor owner | Legal |
|---|---|---|---|---|---|---|
| Confirm scope and objectives | A | R | C | I | C | I |
| Assess risk | C | A/R | R | C | C | C |
| Propose treatment | C | A/R | R | R | R | C |
| Deploy IAM/MFA/JIT | I | C | C | A/R | C | I |
| Masking and data restriction | A | C | C | R | I | C |
| Amend contract | C | C | C | I | R | A |
| Verify controls | I | A | R | R | R | C |
| Accept residual risk | A per authority | R | C | I | C | C |
| Monitor KRIs | C | A | R | R | R | I |

RACI must align with the organization's authority matrix. Risk owners are accountable for tracking risks yet do not automatically hold authority to accept every level of residual risk.

### 11.3. Segregation of Duties

Access requesters should not self-approve access; implementers should not solely certify full effectiveness independently; contract owners must coordinate with legal and security. For small teams, use dual approval, immutable logs, and independent post-audits as compensating controls.

## 12. Reporting Treatment Decisions to Leadership

A strong report states the issue, options, trade-offs, requested decisions, and consequences of inaction.

### 12.1. Executive Brief Structure

1. risk statement;
2. impact on objectives and data;
3. current risk and appetite status;
4. key control gaps;
5. options considered;
6. recommended option and rationale;
7. cost, timeline, and operational impact;
8. expected residual risk and acceptance conditions;
9. owners, resources, and deadlines;
10. decisions needed from leadership.

### 12.2. Decision Record Template

~~~text
Decision ID:
Risk ID:
Decision date:
Decision authority:
Risk statement:
Current risk / appetite status:
Options considered:
Selected treatment:
Reasons and trade-offs:
Actions / owners / due dates:
Required resources:
Expected residual risk:
Acceptance required?:
Conditions / expiry:
KRI / escalation trigger:
Evidence required:
Next review:
~~~

### 12.3. Example Message to Leadership

"Customer data access risk via the contact center currently exceeds appetite due to shared accounts, partial MFA coverage, and broad access rights. The team recommends halting shared accounts immediately and deploying individual identities, MFA, JIT, masking, and anomaly monitoring, while amending the contract to clarify incident notifications and evidence. The option maintains service via verified agents during transition. Leadership approval is requested for IAM/PAM resources, transition timelines, and escalation mechanisms if mandatory conditions are missed."

## 13. Risk Treatment Selection Process

~~~mermaid
flowchart TD
    A[Understand objectives and scope] --> B[Verify risk statement and assessment]
    B --> C[Compare with appetite and obligations]
    C --> D[Develop multiple treatment options]
    D --> E[Compare effectiveness, cost, time, and dependencies]
    E --> F[Select option and check feasibility]
    F --> G[Build treatment plan]
    G --> H[Approve per authority]
    H --> I[Implement and collect evidence]
    I --> J[Assess residual risk]
    J --> K{Within appetite?}
    K -- Yes --> L[Monitor KRIs and review]
    K -- No --> M[Escalate / add treatment]
    M --> D
    L --> N[Reassess on trigger]
~~~

### Step 1. Confirm Context

Define objectives, scope, stakeholders, assets, data, and obligations. If context changes, update the assessment before selecting options.

### Step 2. Verify Risk Statement

Check cause, event, consequence, and specificity. Avoid picking treatments for a broad label like "cyber risk" without knowing the scenario.

### Step 3. Assess Risk Level

Examine inherent/current/residual risk, likelihood, impact, velocity, control effectiveness, and appetite.

### Step 4. Identify Constraints

Verify legal, contractual, licensing, policy, and technical limits. Mandatory conditions rule out certain options upfront.

### Step 5. Develop Options

Generate multiple options covering avoid, modify likelihood, modify impact, share/transfer, and retain/accept. Consider combinations.

### Step 6. Compare

Evaluate effectiveness, cost, time, capacity, dependencies, business impact, and verifiability.

### Step 7. Select and Plan

Pick the primary option, document trade-offs, actions, owners, deadlines, resources, and evidence.

### Step 8. Approve

Submit to the right authority tier. Out-of-appetite risks require escalation.

### Step 9. Implement and Verify

Deploy through change management, test, and gather evidence. Never lower ratings solely because an action is marked complete.

### Step 10. Assess Residual Risk

Reassess once controls operate. If outside appetite, add treatment or escalate; if within thresholds, continue monitoring.

## 14. Additional Scenarios for Practicing Treatment Selection

### 14.1. Legacy Server with Critical Vulnerability

An old server no longer supported by its vendor runs an internal service and cannot be patched immediately due to application dependencies.

Options:

- Avoid: retire the service or decommission the server;
- Modify likelihood: network isolation, access restriction, allowlisting, and monitoring;
- Modify impact: minimize data, backups, recovery plans;
- Share: hire specialists to support migration or purchase supplemental protection services;
- Retain: consider only temporarily with a timeframe, owner, and compensating measures.

A suitable option may be immediate isolation, permission reduction, heightened monitoring, and a replacement plan. If risk still breaches appetite, escalate for a senior decision on halting the service or accepting a time-bound exception.

### 14.2. SaaS Provider Lacking Restore Test Evidence

A supplier processes customer data yet provides only backup claims without recovery test evidence.

Options:

- Avoid: do not place sensitive data in the service;
- Modify: require evidence, test export/restore, and establish an independent copy if feasible;
- Share: add audit rights, SLAs, and recovery support;
- Retain: limit data and usage scope during due diligence.

Do not treat a contract SLA as technical proof that data can be restored.

### 14.3. Employee Accidentally Emails Data to Wrong Recipient

Recurring incidents due to complex sharing workflows and users picking wrong recipients.

Options:

- Modify likelihood: recipient confirmation, DLP, external-recipient warnings;
- Modify impact: encryption, data minimization, and recall capability;
- Avoid: prohibit email sharing for specific data types;
- Share: use a managed sharing platform;
- Retain: only for low-sensitivity data within policy bounds.

User retraining alone may fail if interfaces and workflows keep enabling misdirected sends.

## 15. Common Mistakes When Selecting Treatment

- **Picking solutions before understanding risk:** measures fail to address root cause or consequence. Verify the risk statement.
- **Having only one option:** blindsides trade-offs. Develop multiple alternatives.
- **Reducing only likelihood:** ignores impact if preventive controls fail. Address consequences too.
- **Using insurance instead of controls:** mistakes financial transfer for eliminating accountability. Maintain internal controls.
- **Choosing accept due to budget shortage:** overlooks appetite and authority. Escalate and document conditions.
- **Accepting risk indefinitely:** exceptions become permanent states. Require expiry and reviews.
- **Assessing residual risk prematurely:** rating lowered before actions finish. Require operating evidence.
- **Ignoring operating costs:** solutions with low purchase prices prove unsustainable. Calculate total lifecycle cost.
- **Overlooking business impact:** treatment renders the service inoperable. Coordinate with business owners.
- **Ignoring dependencies:** a new control introduces a single point of failure or vendor lock-in. Analyze dependencies.
- **Lacking owners:** actions sit unowned. Assign specific owners.
- **Lacking closure criteria:** unclear when an action is effective. Define acceptance criteria.
- **Counting a contract as full risk transfer:** the organization retains accountability for data and customers. Distinguish accountability from financial loss.
- **Failing to monitor post-deployment:** controls decay undetected. Establish KRIs and reviews.

## 16. Risk Treatment Selection Checklist

Before selecting:

- risk statement clearly specifies cause, event, and consequence;
- asset, data, process, and stakeholder scope defined;
- current risk and appetite status assessed;
- existing controls backed by evidence;
- mandatory obligations and contracts reviewed;
- dependencies and cross-unit impacts identified.

When comparing options:

- multiple treatment options evaluated;
- avoid, modify likelihood, modify impact, share, and accept examined;
- effectiveness and residual risk assessed;
- capital/operating costs examined;
- deployment time and capacity reviewed;
- business and customer impacts considered;
- dependencies and new risks identified;
- rationale for chosen and rejected options recorded.

When implementing:

- treatment plan documented;
- actions have owners and deadlines;
- controls have effectiveness criteria;
- changes approved and tested;
- evidence retained;
- KRIs and triggers established;
- exceptions have expiry and authority.

Post-implementation:

- verify actions completed;
- verify controls operating;
- assess residual risk;
- compare against appetite;
- escalate if breaching thresholds;
- update risk register;
- report decisions and remaining actions.

## 17. Risk Treatment Selection Record Template

~~~text
Treatment Decision ID:
Risk ID:
Business objective:
Scope / assets / data:
Risk statement:
Risk owner:
Current risk:
Risk appetite / tolerance:
Current controls and evidence:
Mandatory obligations:

OPTIONS CONSIDERED
Option A:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

Option B:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

Option C:
Treatment type:
Expected likelihood effect:
Expected impact effect:
Cost / time:
Operational impact:
Dependencies / new risks:

SELECTED OPTION
Selected treatment:
Reason and trade-offs:
Actions:
Action owners:
Due dates:
Required resources:
Evidence / acceptance criteria:
Expected target risk:
Residual risk after verification:
Risk acceptance required:
Approving authority:
KRI / thresholds:
Escalation triggers:
Review date:
Decision record:
~~~

## 18. Capstone Assignment for Learners

Assume the role of Sao Viet Digital's GRC team and prepare a treatment proposal for the customer data access risk via the contact center.

### Task 1 — Confirm Risk

Rewrite the risk statement following cause – event – consequence structure. Identify at least:

- three affected assets or activities;
- two stakeholder groups;
- two obligations or policies to verify;
- one critical dependency.

### Task 2 — Assess Risk

Assess inherent risk and current risk using the provided scale or a team-defined scale. State:

- likelihood;
- impact;
- existing controls;
- weaknesses and evidence;
- appetite status;
- assessment confidence level.

### Task 3 — Develop Options

Propose at least three options, which must include:

- one option to avoid or remove the risk source;
- one option to reduce likelihood or impact;
- one option to share or conditionally accept.

Detail benefits, limitations, costs, timelines, and new risks for each option.

### Task 4 — Select Treatment

Choose a primary or combined option. Explain:

- why it fits appetite;
- why it meets obligations;
- why it is feasible;
- accepted trade-offs;
- rejected options and rationale.

### Task 5 — Build Treatment Plan

Define at least five actions. Each action has:

- control or gap addressed;
- owner;
- deadline;
- resources/dependencies;
- evidence;
- completion criteria.

### Task 6 — Residual Risk and Acceptance

Estimate target risk and list conditions needing verification before confirming residual risk. If risk still breaches appetite, identify approval tier and acceptance or escalation conditions.

### Task 7 — KRIs and Monitoring

Design at least three KRIs, each with a definition, source, owner, frequency, threshold, and breach action.

### Task 8 — Present to Leadership

Draft an executive brief of at most one page covering the issue, selected option, resources, residual risk, and decisions needing approval.

## 19. Capstone Evaluation Rubric

| Criterion | Max Points | Strong Achievement |
|---|---:|---|
| Risk statement and scope | 10 | Clear cause, event, consequence, and assets |
| Risk assessment and appetite | 15 | Justified ratings; distinguishes current/target/residual |
| Treatment options | 15 | Multiple choices properly categorized |
| Comparison and selection | 15 | Covers trade-offs, obligations, cost, and feasibility |
| Treatment plan | 15 | Actions have owners, deadlines, evidence, and closure criteria |
| Residual risk/acceptance | 10 | Assessed post-verification; proper authority |
| KRIs and monitoring | 10 | Measurable metrics with thresholds and actions |
| Governance reporting | 10 | Concise, clear decisions and accountability |
| **Total** | **100** | |

### 19.1. Grading Principles

- Do not award high marks if selected treatment fails mandatory obligations.
- Do not treat risk acceptance as a way to bypass appetite.
- Do not record lower residual risk without effectiveness evidence.
- Do not award full points for actions missing owners or deadlines.
- Reward explicit documentation of assumptions, missing data, and new risks.

## 20. Suggested Reference Solution

The solution below illustrates reasoning; it is not the sole answer.

### 20.1. Risk Statement

Due to contact center agent permissions not being individually identified, restricted, and monitored adequately, supplier accounts could be misused or compromised to access customer data beyond support needs, leading to privacy breaches, losses, and reputational harm.

### 20.2. Assessment

- Inherent risk: likelihood 4, impact 5 — very high.
- Current risk: likelihood 3, impact 5 — high.
- Appetite: low for unauthorized access to personal data.
- Key gaps: shared accounts, incomplete MFA, broad permissions, ineffective logs and access reviews.

### 20.3. Selection

Select a combined option:

- eliminate shared accounts;
- enforce named identities and MFA;
- least privilege, JIT, and auto-expiration;
- masking and query limits;
- logging, alerting, and access reviews;
- contract clauses and notification procedures.

Rationale: addresses both likelihood and impact, preserves support operations within controlled bounds, produces evidence, and aligns with appetite post-verification.

### 20.4. Residual Risk

Assess residual risk only after verifying all critical actions. If risk still breaches appetite, continue reducing or escalate to authorized leadership. Never use target risk scores as proof that controls are effective.

### 20.5. KRIs

- active shared account count: target 0;
- MFA coverage: 100%;
- overdue access permissions: target 0;
- critical access alerts unresolved within SLA: target 0;
- on-time access review completion rate: per approved threshold.

### 20.6. Decisions Required from Leadership

- approve IAM/PAM budget and resources;
- approve transition timeline and temporary operating limits;
- hold business owner, CISO, and vendor owner accountable;
- define escalation tier if mandatory conditions fail;
- require progress and residual risk reporting at the next meeting.

## 21. Challenge Questions for Groups

1. If JIT cannot deploy within 30 days, what interim measure reduces risk immediately?
2. If MFA disrupts supplier shifts, what emergency support procedure remains secure?
3. If the supplier refuses to supply session logs, how does that affect treatment selection?
4. If masking prevents agents from verifying customers, how must the workflow be redesigned?
5. If an agent needs after-hours access, who approves it and when does it expire?
6. If the contract assigns liability yet the supplier lacks evidence, can risk be considered transferred?
7. If residual risk still breaches appetite, who holds decision authority and can the service continue?
8. If KRIs lack reliable data, what alternative evidence is required?
9. If a new control creates dependency on a single IAM provider, what risks must be assessed?
10. What conditions invalidate a risk acceptance?

## 22. Conclusion

Selecting risk treatment is a governance decision based on context, risk assessment, appetite, obligations, control effectiveness, and deployment feasibility. Decision-makers must compare avoid, modify likelihood, modify impact, share, and accept options; multiple options may be combined to address both causes and consequences. Treatment plans require owners, deadlines, resources, evidence, and completion criteria. Residual risk is confirmed only after controls are deployed and verified; anything exceeding appetite requires further treatment or escalation under proper authority. KRIs and reviews sustain effectiveness over time. A sound treatment decision protects business objectives, clarifies accountability, and generates defensible audit evidence.
