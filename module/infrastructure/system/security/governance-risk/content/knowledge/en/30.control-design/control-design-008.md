# Evaluating control design

## 1. What is control design?

**Control design** describes how a control measure is constructed to address a cause, event, or consequence in a risk scenario. Design defines what objective the control must achieve, how it operates, what scope it applies to, who is accountable, when it runs, and what evidence it generates.

**Evaluating control design** is the process of examining whether a control, if implemented and operated as described, is capable of treating the identified risk. The evaluation focuses on the suitability, adequacy, and feasibility of the design against the risk scenario, control objective, risk appetite, and applicable requirements.

For example, an organization wants to prevent unauthorized access to administrative accounts. The control design may require all privileged accounts to use MFA, privileges to be granted only upon approval, access sessions to be logged, and temporary privileges to auto-expire. When evaluating the design, the reviewer must check whether those requirements address unauthorized access paths, cover all privileged account types, handle emergency accounts, and produce verifiable evidence.

A well-described design does not prove a control has been implemented or operated effectively. This distinction must be kept clear throughout the risk governance lifecycle. Design evaluation answers “if done as designed, is the control suitable?”; verifying implementation and operation answers subsequent questions about actual state.

In the **SECURITY_GOVERNANCE_RISK** module, evaluating control design helps determine which controls are adequate to treat risks, which need redesign, and which gaps belong in treatment plans. Results must support reasoned decisions, clarify accountability, and retain evidence for audits.

## 2. Distinguishing design, implementation, and operating effectiveness

Three evaluation layers relate to each other but do not replace one another:

| Evaluation layer | Primary question | Example with MFA control |
|---|---|---|
| Design effectiveness | If executed properly, does the control address the right risk and cover sufficient scope? | Design mandates MFA for all privileged accounts, including vendor and emergency accounts, with clear exception rules |
| Implementation | Has the design been configured or placed into use across the intended scope? | MFA policy is configured on in-scope systems with an applicable account list |
| Operating effectiveness | Is the control executed consistently, at the right time, and handling exceptions properly? | Authentication logs and sample checks show MFA was prompted on privileged logins during the period |

A control can be appropriately designed yet unimplemented. In that case, the design may be judged adequate, yet the control does not reduce current risk. Conversely, a process may run regularly yet be poorly designed for the objective; for instance, a team reviews access monthly but checks only full-time staff while omitting service and vendor accounts. Running on schedule does not cure a design flaw.

## 3. Objectives of evaluating control design

Design evaluation helps an organization:

- Verify whether the control addresses the true cause or consequence of the risk scenario.
- Check scope coverage across assets, data, users, environments, and third parties.
- Detect missing elements in roles, frequency, triggers, approvals, and exception handling.
- Assess whether the control can generate sufficiently reliable evidence for verification.
- Identify dependencies and failure conditions that could reduce expected effectiveness.
- Identify control gaps and actions to redesign or supplement controls.
- Provide a sound basis before investing in deployment or relying on controls during risk assessment.

Design evaluation does not aim to prove every scenario can be stopped. The objective is to determine whether the design is reasonable and proportional to risk, obligations, and resources, while documenting the portion of risk the control cannot address.

## 4. Required inputs

Before evaluating, gather the following information:

1. **Risk scenario:** cause, event, consequence, assets, and affected objectives.
2. **Risk assessment:** risk level, likelihood, impact, confidence, and assessment timeframe.
3. **Control objective:** outcome required to prevent, detect, limit, or recover.
4. **Control description:** activity description, roles, scope, frequency, triggers, and outputs.
5. **Applicable requirements:** policies, internal standards, legal obligations, contracts, and service commitments.
6. **Operational context:** architecture, data flows, dependencies, account types, environments, and vendors.
7. **Limitations and assumptions:** technical capability, resources, timelines, exceptions, and unverified conditions.

If key information is missing, clearly document gaps and who is responsible for supplying it. Do not conclude a design is adequate simply because the control name sounds right or a tool was purchased.

## 5. Design evaluation principles

### 5.1. Start from risks and objectives

Evaluation must start with the scenario and control objective. A control is meaningful only when you can explain how it reduces likelihood, reduces impact, improves detection, or supports recovery.

For example, data backups support recovery after data deletion or encryption. However, backups do not directly prevent an authorized user from downloading data externally. If the risk scenario is data leakage, backups should not be evaluated as a leakage-prevention control.

### 5.2. Evaluate against real scope

Scope must include every asset and identity relevant to the scenario. For access controls, consider employees, contractors, vendors, service accounts, admin accounts, and emergency accounts. For backup controls, consider data, systems, copies, storage locations, access rights, and recovery procedures.

### 5.3. Design must be feasible

Controls need appropriate roles, resources, tools, information, and time. A requirement to “review all permissions daily” may be unfeasible with large account counts and no tooling support. Design should reflect criticality, change frequency, and real operational capacity.

### 5.4. Design must generate evidence

If it is impossible to verify whether an activity occurred, the organization struggles to monitor and account for it. Design must specify which logs, reports, tickets, minutes, test results, or approval trails are generated, who reviews them, and where they are stored.

### 5.5. Consider failures and exceptions

Do not evaluate only normal operating conditions. Examine what happens when tools fail, owners are absent, logs fail to deliver, vendors do not respond, emergency accounts are used, or controls are disabled. Good design includes mechanisms to detect, report, and handle these situations.

## 6. Criteria for evaluating control design

The criteria below can be used to review a control. Criteria do not carry equal weight; importance depends on the scenario and objective.

| Criterion | Evaluation question | Signs of adequate design |
|---|---|---|
| Relevance | Does the control address the right cause, event, or consequence? | Linkage to the risk scenario is clearly explained |
| Coverage | Does the control cover sufficient assets, identities, data, and environments? | Scope and exceptions are defined and justified |
| Precision | Does the control accurately identify conditions to prevent or detect? | Clear rules, thresholds, and decision criteria |
| Timeliness | Is the control executed early enough to prevent or limit consequences? | Frequency and response time match risk velocity |
| Ownership | Is someone accountable for execution, review, and exception handling? | Clear roles, authority, and backup mechanisms |
| Feasibility | Are staffing, skills, tools, and resources sufficient? | Process can operate under real conditions |
| Evidence | Does the activity leave verifiable audit trails? | Source, content, timing, and verifier specified |
| Resilience | What happens when the control or a dependency fails? | Alerts, incident handling, fallbacks, or compensating controls exist |
| Consistency | Is the control applied uniformly according to rules? | Standard rules, change control, and clear exception handling |
| Proportionality | Is control strength suited to risk level and requirements? | Protection fits criticality without leaving unacceptable gaps |

## 7. Evaluating design by control type

### 7.1. Preventive controls

Preventive controls aim to stop causes or harmful actions before an event occurs. When evaluating, check:

- Which conditions or actions are blocked?
- Do rules cover all relevant access paths?
- Can the control be skipped, disabled, or bypassed?
- Are privileged accounts, exceptions, and emergency scenarios handled?
- Is the control enforced before the risk materializes?

Example: MFA is a preventive control for certain account-takeover paths. Design must specify authentication methods, account scope, exemption criteria, recovery processes, lost-device handling, and monitoring of authentication-method changes. Requiring MFA only for standard users while omitting admin or service accounts leaves incomplete design coverage.

### 7.2. Detective controls

Detective controls aim to identify events or anomalous signs early enough for action. Check:

- Do data sources cover critical assets and activities?
- Are detection rules tied to behaviors or indicators needing recognition?
- Are alert thresholds tuned to limit false positives and false negatives?
- Who receives alerts, within what timeframe, and via which channel?
- Are triage, investigation, escalation, and alert-closure workflows defined?
- Is log interruption or silent data-source failure handled?

Example: an anomalous data-download alert is useful only if the platform logs export activities adequately, thresholds are role-appropriate, and someone handles the alert. A dashboard merely displaying logs without a handling workflow does not constitute a complete detective control.

### 7.3. Corrective and recovery controls

Corrective controls fix detected deviations or insecure conditions; recovery controls restore services and data to acceptable states. Check:

- Who holds authority to trigger actions and under what conditions?
- What are target response, recovery, and acceptable data-loss limits?
- Does the workflow depend on a single vendor or single individual?
- Are testing, drills, and outcome acceptance criteria defined?
- Is there a mechanism to avoid reintroducing flawed configurations or data?

Example: backups are only one component of recovery design. Design must also specify backup schedule, data scope, copy protection privileges, isolation, retention periods, integrity checks, restore procedures, and periodic testing.

## 8. Assessing specificity of control descriptions

A control description should answer who does what, to what target, when, how, who reviews, and what evidence is retained.

A useful template:

> **[Role]** performs **[activity]** on **[scope]** at **[frequency/trigger]** using **[tool/process]**; **[review role]** verifies results, exceptions are handled per **[procedure]**, and evidence is stored in **[source]**.

Insufficiently specific example:

> The IT team regularly checks access permissions.

Better example:

> The identity management team reviews privileged rights on production systems on the first business day of each month, reconciling against HR rosters and business requirements. System owners confirm retained rights; invalid rights are revoked within two business days. Review reports, exception approvals, and revocation logs are stored in the access management system.

The second description enables assessing scope, frequency, accountability, action, and evidence. Even so, still examine whether a monthly cycle is timely enough given privilege-change velocity and risk level.

## 9. Control design evaluation process

### Step 1. Define risk scenario and control objective

Pick a sufficiently specific scenario identifying cause, event, consequence, assets, and impacted objectives. Write the control objective in outcome terms, e.g., “only approved identities may access customer data.”

### Step 2. Gather design documentation and descriptions

Collect policies, procedures, architecture diagrams, planned configurations, entitlement matrices, vendor docs, role assignments, and evidence requirements. Separate design documentation from evidence showing implementation.

### Step 3. Map risk–control relationships

Specify whether the control acts on cause, event, or consequence. Identify whether it is preventive, detective, corrective, or recovery. If one control links to multiple risks, assess suitability separately for each scenario.

### Step 4. Inspect scope and exceptions

Reconcile design scope against asset, data, account, environment, and third-party inventories. List exceptions, rationale, approvers, and expirations. Identify uncovered portions.

### Step 5. Evaluate design criteria

Assess relevance, coverage, precision, timeliness, ownership, feasibility, evidence, resilience, consistency, and proportionality. Record strengths, deficiencies, and rationale for each assessment.

### Step 6. Walkthrough – tracing the intended workflow

Discuss with designers and intended operators; trace a scenario end-to-end. For example, for a privileged access request, check how requests are created, approved, provisioned, monitored, revoked, and evidenced. Walkthroughs uncover missing steps, unclear roles, or undocumented dependencies.

Walkthroughs explore design and processing flows. They do not replace testing operational samples across the period to conclude operating effectiveness.

### Step 7. Identify design weaknesses and impact

Document deficiencies, unaddressed parts of the scenario, potential residual risk levels, and consequences if flaws materialize. Prioritize gaps that could neutralize critical controls or create bypass paths.

### Step 8. Conclude and recommend

Issue a conclusion using the organization's approved rating scale. Specify required fixes, redesign actions, accountable owners, and deadlines. If design is adequate yet unimplemented, record the design conclusion separately from implementation status.

```mermaid
flowchart TD
    A[Select risk scenario and control objective] --> B[Gather design documentation]
    B --> C[Map risk-control relationship]
    C --> D[Inspect scope and exceptions]
    D --> E[Evaluate design criteria]
    E --> F[Walkthrough workflow]
    F --> G[Identify design gaps]
    G --> H[Conclude and recommend]
    H --> I[Redesign or proceed to implementation verification]
```

## 10. Design evaluation conclusion scale

Organizations must standardize conclusion scales for consistent cross-team use. Example:

| Conclusion | Meaning | Next step |
|---|---|---|
| Adequate | Design addresses the defined risk objective and scope; key aspects are clearly specified | Proceed to implementation and operation evaluation; record conditions or dependencies to monitor |
| Partially adequate | Design has effect yet lacks scope, conditions, accountability, or evidence in some areas | Supplement design, bound scope, or apply compensating controls |
| Inadequate | Design fails to address critical causes/consequences or has flaws making the control easy to bypass | Redesign before relying on the control to lower risk levels |
| Not assessable | Lacks documentation, scope, or information needed to conclude | Request supplemental info; record provider and deadline |
| Not applicable | Substantiated basis shows the control is unrelated to the scenario or scope | Record rationale and verifier; never use to hide gaps |

The scale above is illustrative. Some organizations use different tiers or per-criterion conclusions. What matters is defining the meaning, conditions, and approval authority for each rating. Do not add ordinal scores and interpret them as probabilities or quantitative risk reduction if the methodology does not support it.

### 10.1. Recording confidence

Design conclusions and confidence in the conclusion should be recorded separately. For example, a design may be rated “Partially adequate” with high confidence because documentation and walkthroughs are thorough; or “Not assessable” with low confidence because data-flow diagrams are missing and account scope is undefined.

Confidence can reflect completeness, currency, provenance, and verifiability of information. Do not lower risk ratings merely because evidence is lacking; missing evidence warrants further verification and a conservative approach.

## 11. Practical example: privileged access control design

### 11.1. Risk scenario and control objective

An organization hires a vendor to support an order-processing system. Remote support accounts hold administrative privileges in production. If credentials are compromised or misused, unauthorized individuals could access servers, alter configurations, or disrupt service.

**Control objective:** only verified and approved identities hold privileged access; rights exist only while needed; all sessions are logged and investigable.

### 11.2. Proposed control design

| Control ID | Design description | Function |
|---|---|---|
| CD-01 | Each vendor account ties to a named individual identity; shared accounts are prohibited for privileged access | Preventive and traceable |
| CD-02 | Every session requires a ticket, internal approver, specific purpose, and time limit | Preventive |
| CD-03 | Just-in-time provisioning via privileged access management; auto-revoke at session end | Preventive |
| CD-04 | Mandatory MFA and connection restriction to approved devices or networks | Preventive |
| CD-05 | Session logging or recording; alerts on off-schedule logins, sensitive actions, and log delivery failures | Detective |
| CD-06 | Procedures to lock accounts, revoke sessions, and investigate upon anomalies | Corrective |

### 11.3. Illustrative design evaluation results

| Criterion | Finding | Conclusion |
|---|---|---|
| Relevance | Controls address paths from credential compromise to production access | Adequate |
| Coverage | Design covers vendor accounts yet omits emergency accounts and service accounts | Partially adequate |
| Accountability | Internal approval exists yet no backup approver is defined when the primary is absent | Partially adequate |
| Timeliness | Rights auto-revoke at session end, yet revocation SLA upon urgent alerts is undefined | Partially adequate |
| Evidence | Tickets, session logs, and alerts exist, yet retention period and reviewer are unspecified | Partially adequate |
| Resilience | No rules exist when the privileged access management or logging system is disrupted | Inadequate on this point |

**Illustrative overall conclusion: Partially adequate.** The design covers core paths yet leaves gaps in special accounts, backup approvers, system outage handling, and evidence management. Before relying on the control to lower risk, supplement these conditions.

### 11.4. Design improvement actions

1. Bring emergency and service accounts into scope with dedicated provisioning and monitoring rules.
2. Designate backup approvers and a time-bounded emergency procedure.
3. Define actions when the privileged access management system fails: pause remote access or use an approved compensating workflow.
4. Define log retention periods, reviewers, alert criteria, and handling when log sources drop.
5. Define revocation timeframes upon anomaly detection and evidence confirming revocation.

Once the design is updated, re-evaluate the deficient criteria. Only when design passes requirements should implementation configure it and proceed to test actual operations.

## 12. Methods for collecting design evidence

Design evaluation can combine multiple complementary methods:

- **Document review:** reading policies, procedures, configuration standards, diagrams, entitlement matrices, and architecture docs.
- **Interview:** speaking with designers, control owners, risk owners, and intended operators to clarify roles and edge cases.
- **Walkthrough:** tracing a hypothetical transaction or scenario from initiation through completion, approval, monitoring, and evidence retention.
- **Design inspection:** inspecting sample configurations, rules, thresholds, forms, approval workflows, and designed error handling.
- **Scenario analysis:** testing edge cases such as emergency accounts, absent approvers, log disruptions, or vendor changes to spot gaps.
- **Mapping:** reconciling control objectives against risk scenarios, internal requirements, and applicable obligations to uncover unmet areas.

Interview findings must be corroborated when used as key basis. Published documents must be checked for version and effective scope. A design slide deck alone does not prove actual deployed configurations.

## 13. Identifying and managing design gaps

A design gap is a missing element in design that prevents a control from meeting its objective or adequately covering risk. Gaps typically fall into these categories:

| Gap category | Example | Remediation direction |
|---|---|---|
| Wrong or unclear objective | Control fails to address the scenario's primary consequence | Rewrite control objective and risk–control linkage |
| Incomplete scope | Omits service accounts or cloud environments | Expand scope, build inventory, and formalize exceptions |
| Missing control step | Approval exists without revocation | Add missing step and checkpoint |
| Unsuitable frequency | Annual access review despite continuous privilege changes | Adjust cadence or add event-driven triggers |
| Unclear accountability | No one handles after-hours alerts | Assign owner, backup, and escalation path |
| Insufficient evidence | Logs unretained or no approval trail | Design evidence sources and retention rules |
| Unhandled exceptions | Emergency accounts can bypass controls | Design exception workflow, monitoring, and post-audit |
| Not fault-tolerant | When tool fails, operations continue uncontrolled | Define fail-safe, compensating measures, and stop conditions |

Each gap needs an ID, description, linked risk, severity, owner, action, deadline, and closure criteria. Critical gaps may require interim measures and escalation before redesign completes.

## 14. Control design evaluation record template

The YAML sample below illustrates how to record an evaluation. Values illustrate structure only, not approved results.

```yaml
design_assessment_id: CDA-EXAMPLE-01
risk_id: RSK-THIRD-PARTY-ACCESS-01
control_id: CTL-PAM-01
title: Vendor privileged access control design evaluation
scope:
  - Remote support accounts
  - Production order-processing servers
risk_scenario: >-
  If vendor credentials are compromised, unauthorized individuals could
  access production and disrupt service.
control_objective: >-
  Only approved identities hold privileged access for the duration needed;
  sessions are logged and investigable.
design_description:
  - Each vendor uses an individual identity
  - Sessions require tickets and approvals
  - Just-in-time access with auto-revocation
  - MFA and source connection restrictions
  - Session logs, alerts, and emergency revocation process
assessment_criteria:
  relevance: Adequate
  coverage: Partially adequate
  precision: Adequate
  timeliness: Partially adequate
  ownership: Partially adequate
  feasibility: Adequate
  evidence: Partially adequate
  resilience: Inadequate
overall_design_conclusion: Partially adequate
confidence: Medium
design_gaps:
  - gap_id: DG-01
    description: Handling for emergency accounts and service accounts not specified
    owner: Privileged access management team
    action: Add scope and dedicated monitoring procedures
  - gap_id: DG-02
    description: No plan when the privileged access management system fails
    owner: Platform owner
    action: Design fail-safe and bounded compensating workflow
evidence_reviewed:
  - Access provisioning procedure documentation
  - Remote support connectivity diagram
  - Roles and responsibilities matrix
limitations:
  - Actual deployed configurations not yet verified
risk_owner: Order-processing service owner
control_owner: Privileged access management team
assessor: Risk governance and information security function
assessment_date: 2026-12-03
next_review_trigger:
  - Access architecture changes
  - Adding account types or vendors
  - Discovering related incidents
```

Real records must state sources, versions, effective dates, and evidence references. If configurations or operations were not checked, state the limitation explicitly; never use a design conclusion to claim a control operates effectively.

## 15. Roles and responsibilities

- **Risk owner:** confirms scenario, objective, risk level, and design suitability for the risk.
- **Control owner:** provides description, scope, resources, procedures, and confirms operational feasibility.
- **Control designer or architect:** designs mechanisms, rules, data flows, dependencies, and error-handling plans.
- **Information security team:** assesses security requirements, threats, weaknesses, and technical adequacy.
- **Risk management function:** maintains criteria, methodology, conclusions, and risk register linkages.
- **Business or data owner:** confirms impact, scope, operational needs, and criticality.
- **Legal or compliance:** advises on relevant obligations and mandatory requirements.
- **Approver:** approves designs or accepts remaining risk per authority.
- **Internal audit:** independently evaluates processes and evidence within assigned scope.

Designers can explain how controls work, yet evaluation requires appropriate review from risk owners and stakeholders. For critical controls, include independent review to reduce the risk of self-certifying one's own design.

## 16. Common mistakes when evaluating control design

| Mistake | Consequence | How to improve |
|---|---|---|
| Reviewing only control name or generic goal | Unclear whether mechanism addresses the scenario | Trace each cause, event, and consequence step |
| Confusing design with implementation | Understates risk when control is not active | Record design, implementation, and operating effectiveness separately |
| Ignoring exception accounts or assets | Coverage is overstated | Reconcile asset, identity, and environment inventories |
| Overlooking execution timing | Control may react too slowly | Compare frequency and response time against risk velocity |
| Not defining handlers | Alerts or exceptions go unacted upon | Document owner, backup, and escalation authority |
| Failing to design evidence | Unable to verify control execution | Specify logs, reports, approvals, and storage locations |
| Ignoring failure scenarios | Control may silently disable without anyone knowing | Design fail-safes, alerts, and compensating measures |
| Using walkthroughs to conclude operating effectiveness | Lacks evidence across the full period | Perform separate implementation checks and operational sample tests |
| Using mechanical scores | Obscures critical flaws | State conclusions by criterion with rationale and apply escalation rules |
| Failing to update when risk scenarios change | Design becomes outdated | Review upon asset, threat, architecture, or obligation changes |

## 17. Practical exercise

An enterprise stores customer data on a cloud platform. The control owner proposes a “quarterly access review” control. Current documentation states only that admins export a user list and send it to department heads for confirmation. It omits how to review service accounts, vendor accounts, shared links, revocation deadlines for unneeded access, or evidence retention.

Complete the following tasks:

1. Define a control objective linked to the unauthorized customer data access scenario.
2. Evaluate the current design against relevance, coverage, timeliness, ownership, and evidence criteria.
3. Point out design gaps and explain each gap's impact.
4. Rewrite the control description specifically enough to be verifiable.
5. Propose how to handle service accounts, vendor accounts, and shared links.
6. Specify required evidence and the reviewer.
7. Distinguish what can be concluded at the design stage versus what must await implementation and operation checks.

**Analysis guide:** The objective is to ensure only approved identities and entitlements can access necessary data. The current design has a relevant goal yet incomplete scope, lacks revocation deadlines, and fails to specify exception-handling evidence. The description can be expanded so admins export privilege lists for users, service accounts, vendors, and shared links at the start of each quarter; data owners confirm business need; invalid rights are revoked within a defined timeframe; exceptions carry an owner and expiration date; and reports, approvals, and revocation logs are retained. Once design is adequate, verify configurations and sample review cycles to confirm actual operation.

## 18. Checklist before concluding design

- [ ] Risk scenario, assets, and control objective are clearly defined.
- [ ] Control addresses the relevant cause, event, or consequence.
- [ ] Control description states executor, activity, scope, and frequency.
- [ ] Accounts, data, environments, and third parties are adequately considered.
- [ ] Rules exist for exceptions, emergency accounts, and special cases.
- [ ] Execution timing and response times suit risk velocity.
- [ ] Roles, authority, backups, and escalation mechanisms are defined.
- [ ] Design is feasible with existing resources, tools, and skills.
- [ ] Evidence, storage location, and reviewer are specified.
- [ ] Failure scenarios, dependencies, and failure conditions are considered.
- [ ] Design conclusion is kept separate from implementation status and operating effectiveness.
- [ ] Design gaps have owners, actions, deadlines, and closure criteria.
- [ ] Confidence level and evaluation limitations are documented.
- [ ] Re-review triggers exist when risk scenarios or environments change.

## 19. Conclusion

Evaluating control design determines whether a control, if implemented and operated as described, is suitable to address a risk scenario. Evaluation must examine objective, relevance, coverage, precision, timing, accountability, feasibility, evidence, and failure handling. Conclusions must clearly separate design from implementation and operating effectiveness; gaps must be logged as actions with owners and deadlines. When designs are evaluated against scenarios and evidence, organizations can decide which controls are sufficient, which need improvement, and when grounds exist to re-assess residual risk.
