# Do Not Equate Controls with Risk

Controls and risk are closely related in information security governance, yet they describe two distinct concepts. **Risk is the effect of uncertainty on objectives; a control is a measure designed and implemented to maintain or modify risk.** An organization can have many controls yet still face high risk if those measures are unsuitable, fail to cover the right scenario, or do not operate effectively. Conversely, a risk may be rated low in a specific context despite few controls if the scenario has low likelihood and limited consequences under approved criteria.

In the SECURITY_GOVERNANCE_RISK program, distinguishing the two concepts helps the organization describe scenarios accurately, identify risk owners and control owners, assess inherent risk, evaluate control effectiveness, estimate residual risk, and make decisions aligned with risk appetite. Treating controls as risk often leads to assessing risk by control count or control scores while overlooking threatened objectives and potential consequences.

## 1. Risk and Control Answer Two Different Questions

**Risk** answers: what uncertain event could occur and how would it affect objectives? A risk record must state the objective, cause or risk source, plausible event, and consequences. Example: "Because an admin account uses a weak password, an external actor could compromise access to the CRM system, leading to customer data exposure and support disruption."

**Control** answers: what is the organization doing to prevent the event, detect the event, limit consequences, or keep risk within limits? For the scenario above, controls may include multi-factor authentication, privileged account management, remote access restrictions, logging, anomalous login alerts, and response procedures.

| Aspect | Risk | Control |
|---|---|---|
| Nature | Effect of uncertainty on objectives | Measure or mechanism acting on risk |
| Question | What could happen and what are the consequences? | What is done to prevent, detect, or limit consequences? |
| Components | Objective, cause, event, consequence, likelihood, and impact | Control objective, activity, executor, scope, frequency, and evidence |
| Accountable role | Risk owner is accountable for managing the risk | Control owner is accountable for designing and operating the control |
| How evaluated | Likelihood, impact, and risk criteria | Adequacy of design, implementation, and operating effectiveness |
| Outcome | Inherent, current, or residual risk level per methodology | Conclusion on the design and effectiveness of the measure |
| Example | Customer data could be accessed without authorization | Least privilege, MFA, access monitoring, and access reviews |

A control is not a type of risk. Controls can affect the likelihood or impact of a risk, yet the mere existence of a control does not describe the risk level.

## 2. Why Must Controls Never Be Equated with Risk?

Equating the two concepts typically causes errors in risk registers, governance reporting, and investment decisions.

### 2.1. Having Controls Does Not Mean Risk Is Low

An organization may record that a system has MFA, encryption, firewalls, and monitoring. However, if service accounts do not use MFA, encryption keys are stored alongside data, firewall rules are overly broad, or alerts go unhandled, the risk scenario can still occur with severe consequences.

A list of controls only shows that the organization has identified or deployed some measures. To conclude risk decreased, verify that the measures relate directly to the scenario, cover the right scope, are configured properly, and operate effectively.

### 2.2. Having No Recorded Controls Does Not Automatically Prove High Risk

A risk may have low likelihood or limited contextual impact even if no specific control is recorded yet. However, lacking controls can increase uncertainty and leave the organization without evidence that risk is managed. Assess the scenario and actual evidence rather than defaulting to "no control = highest risk."

### 2.3. Control Failure Is an Event or Cause, Not the Whole Risk

"MFA is not working" describes the state of a control. To record a risk, identify which objective is affected, what event could occur, and what consequences could arise. Example: "Because MFA is not applied to remote admin accounts, an attacker could compromise an account and access customer data, leading to information disclosure and service disruption."

### 2.4. Control Count Does Not Reflect Risk Reduction

Ten weak or overlapping controls are not necessarily better than two properly designed and reliably operated controls. Multiple controls relying on one identity source, one approver, or one monitoring platform can fail together when that shared dependency is compromised.

### 2.5. Controls Can Create New Risks

Control measures can also generate side effects. For example, multi-stage approval workflows can slow incident response; a misconfigured DLP system can block legitimate work; centralizing all encryption keys in one service can create a single point of failure or a high-value target. Therefore, the organization must also assess risks introduced by deploying and operating controls.

## 3. Distinguishing Risk, Control Gap, Control Failure, and Control Weakness

These terms often appear together in assessments, yet are not interchangeable.

| Term | Meaning | Example |
|---|---|---|
| Risk | Uncertain scenario that could affect objectives | Account takeover could lead to customer data exposure |
| Control gap | Gap between control requirements and what is currently deployed | Standards require MFA for all admin accounts, yet one account group is not covered |
| Control weakness | Flaw in the design, scope, configuration, or operation of a control | MFA applies only to interactive logins, bypassing high-privilege API tokens |
| Control failure | Control fails to perform its intended function in a case or period | Anomalous access alerts fire without anyone handling them |
| Control deficiency | Shortcoming or defect of a control identified against assessment criteria | Access review procedure lacks owner approval evidence |
| Control exception | Permitted non-compliance with a requirement within a defined scope and timeframe | Legacy system granted an MFA exception during upgrade, with compensating measures |

A control gap or control failure may raise likelihood, impact, or both, depending on the mechanism. However, consequences to objectives must be described to define the risk. Do not write "missing MFA" as a risk title without stating the event and consequences.

## 4. How Do Controls Affect Risk?

Controls are selected to alter one or more components of a risk scenario. They can affect:

- **Likelihood:** reducing the probability of an event occurring or reducing opportunities for causes to lead to the event.
- **Impact:** limiting the scope, severity, or duration of consequences if an event occurs.
- **Detection and response capability:** helping the organization recognize, contain, and resolve early, thereby limiting spreading consequences.
- **Recovery capability:** helping restore operations or data and reducing impact duration.

| Control type | Primary purpose | Examples | Risk component commonly affected |
|---|---|---|---|
| Preventive | Prevent events or reduce occurrence opportunity | MFA, hardening, least privilege, awareness training | Typically reduces likelihood |
| Detective | Recognize events or deviations | SIEM alerts, access monitoring, log reviews | May reduce impact if detected early enough; also increases visibility |
| Corrective | Fix causes or non-compliant states | Vulnerability patching, revoking excess access, fixing configs | Reduces recurrence likelihood or exposure |
| Responsive | Contain and limit post-event consequences | Host isolation, account lockout, token revocation | Typically reduces impact and exposure duration |
| Recovery | Restore operations or data | Backups, restore tests, DR plans | Reduces availability impact and outage duration |
| Directive | Guide behavior and responsibilities | Policies, standards, procedures, training | May influence likelihood via behavior and decisions |
| Compensating | Substitute or supplement when primary controls cannot deploy | Bastion host with MFA instead of direct MFA on legacy systems | Reduces likelihood or impact depending on design |

The classification above describes primary purposes; one control may serve multiple functions. For example, monitoring can detect anomalous access and trigger automatic account lockout, both detecting and limiting consequences.

### 4.1. One Control Can Affect Multiple Risks

MFA can reduce account takeover likelihood across many systems. However, shared controls also create dependencies: if a central identity service is compromised or goes down, many systems can be affected at once. Thus, do not link a control to only one risk; model many-to-many relationships and identify concentration risk.

### 4.2. One Risk May Require Multiple Controls

To manage data exposure risk, an organization may need to combine data classification, data minimization, access control, encryption, DLP, monitoring, response, and vendor management. Each control addresses part of the scenario. Do not assume a single control solves the entire risk if other attack paths or consequences remain uncontrolled.

## 5. Do Not Use Control Scores in Place of Risk Levels

Some organizations score controls by status such as "present," "partial," "absent," or "high/low effectiveness." These scores are useful for managing control programs, yet are not automatically risk scores.

For example, a unit has 90% of controls marked "deployed." That figure does not tell you:

- Whether the missing 10% relate to critical risks.
- Whether the 90% deployed cover the right assets and scenarios.
- Whether controls operate at the right frequency with evidence.
- Whether multiple controls share a dependency and could fail simultaneously.
- Whether residual risk sits within appetite and tolerance.

Therefore, maintain two separate views:

| View | Governance question | Required data |
|---|---|---|
| Risk view | Which risk scenarios does the organization face and at what levels? | Risk scenario, likelihood, impact, risk owner, inherent/current/residual rating, treatment status |
| Control view | Which measures are used and how effective are they? | Control objective, control owner, design, implementation, operating evidence, test result, deficiency |

Both views must link together without merging into a single metric unless the methodology has a clear basis. Dashboards can present both risk levels and control status so leadership understands causes, gaps, and required actions.

## 6. Control Assessment Differs from Risk Assessment

Control assessment examines whether a measure is properly designed, fully deployed, and operating effectively. Risk assessment examines the likelihood and impact of a scenario on objectives. Both activities share some evidence, yet have different questions and conclusions.

### 6.1. Three Dimensions of Control Assessment

| Assessment dimension | Question | Example evidence |
|---|---|---|
| Design effectiveness | If executed properly, does the control address the cause or reduce consequences of the scenario? | Control objectives, requirements, design, flow diagrams, scope analysis |
| Implementation | Has the control been configured or put into use on the right assets and scope? | Configurations, system lists, acceptance minutes, account samples |
| Operating effectiveness | Is the control executed consistently, by the right person, at the right frequency, with proper outcomes? | Logs, review samples, tickets, test results, exception handling evidence |

A signed policy proves requirements were approved, not that users comply. An installed DLP tool proves deployment, not that rules cover the right data or alerts are handled. Control conclusions must rest on evidence suited to each dimension.

### 6.2. Assessing Risk After Understanding Controls

Only after identifying relevant controls and their effectiveness levels do risk owners or assessors examine how they influence likelihood and impact. Risk reduction requires causal reasoning:

1. What causes or pathways does the scenario have?
2. Which controls act on those causes, events, or consequences?
3. Which assets, accounts, data, and environments do the controls cover?
4. What evidence shows controls are deployed and operating?
5. Which parts of the scenario remain plausible?
6. What consequences can still occur if the event happens?
7. What are likelihood and impact levels after considering controls?

Without answers to these questions, do not automatically lower risk ratings just because controls appear in an inventory.

## 7. Inherent Risk, Current Risk, and Residual Risk in Relation to Controls

Risk states must be defined per organizational methodology. Common usage is:

- **Inherent risk:** risk level before accounting for the effect of controls.
- **Current risk:** present risk level when considering controls genuinely operating at assessment time.
- **Residual risk:** remaining risk level after considering treatment measures or controls deployed within assessment scope.
- **Target residual risk:** remaining risk level the organization expects to achieve after a treatment plan.

Some methodologies use "residual risk" to refer to risk after existing controls without separating current risk. Methodology documentation must specify usage clearly. Regardless of terminology, a control remains a measure acting on risk; it is not the risk itself.

```mermaid
flowchart TD
    A[Risk scenario: cause, event, consequence] --> B[Assess inherent risk]
    B --> C[Identify relevant controls]
    C --> D[Evaluate design, implementation, and operation]
    D --> E[Analyze effect on likelihood and impact]
    E --> F[Assess current / residual risk]
    F --> G{Compare with appetite and tolerance?}
    G -->|Within limits| H[Monitor and review]
    G -->|Exceeds limits| I[Add treatment or escalate]
    I --> C
```

### 7.1. Example of a Well-Rated Control Where Residual Risk Remains High

A system storing customer records has MFA and encryption. These controls are deployed and have strong operating evidence. However, the system still has an integration API using long-lived keys, overly broad access permissions, and no data download monitoring. The scenario of extracting data via API still has significant likelihood and high impact. The right conclusion is that some controls work well, yet scenario residual risk remains high due to another access path.

### 7.2. Example of a Weak Control Where Risk Rating Is Not Automatically Highest

A test asset contains no real data, does not connect to production, and can be rapidly rebuilt. An unimplemented control requirement may be a control gap, yet the impact of some scenarios remains contextually limited. The organization still addresses the gap per policy, but should not replace risk assessment with a mechanical rule of "missing control = very high." If the asset is later connected to real data, risk must be re-assessed.

## 8. End-to-End Example: Customer Data Exposure Risk

An enterprise stores customer data in a cloud CRM service. Employees, integrated apps, and vendors hold different access levels.

### 8.1. Risk Scenario Description

"Because an integrated app's API permissions are overly broad and API keys are not rotated on time, an actor obtaining a key could extract customer records, leading to personal data exposure, fraud risks, response costs, and customer trust impact."

This is a risk because it describes cause, event, and consequences for data protection and trust preservation objectives.

### 8.2. Control Identification

| Control | Control objective | Typical owner | Evidence |
|---|---|---|---|
| Least-privilege API scoping | Limit data and actions an integrated app can access | IAM / platform control owner | Scope configurations, access approvals, review results |
| Storing API keys in secret manager | Prevent keys from being stored in source code or insecure config files | Platform control owner | Vault config, secret access logs |
| Periodic and suspected-compromise key rotation | Reduce usability window of compromised keys | Integration control owner | Rotation schedule, tickets, and revocation logs |
| Data export volume monitoring | Detect anomalous extraction behavior | SOC / ops control owner | Alerts, detection rules, and investigation records |
| Data exposure response procedure | Contain, revoke keys, and limit consequences | Incident response owner | Exercise minutes, incident tickets, and response times |

### 8.3. Control Evaluation

The assessment team checks whether API scopes restrict the right data, keys actually reside in the secret manager, rotation cycles execute, and alerts are handled within deadlines. If only process documentation exists without execution logs, there is insufficient basis to conclude operating effectiveness.

### 8.4. Risk Assessment

The risk owner evaluates controls that may reduce unauthorized extraction likelihood while assessing impact if data is still taken. If the API has broad permissions and monitoring is incomplete, likelihood may remain high. If data contains sensitive information or covers a large customer base, impact may be high. Residual risk may therefore exceed appetite even while many other controls work well.

### 8.5. Treatment Decision

The organization can narrow API permissions, isolate keys per app, add rate limits, detect anomalous query patterns, rotate keys, and re-test. The risk owner tracks the risk level once measures genuinely operate; control owners supply control evidence; GRC maintains linkages and reporting.

## 9. Avoiding Double-Counting and Mis-Scoring

When multiple controls address one risk, avoid summing individual effectiveness scores as if they were independent. For example, MFA, conditional access, and device compliance checks may all rely on one identity system. If the identity system is compromised, all three can fail simultaneously.

Principles to follow:

- Do not sum control counts to infer risk reduction.
- Do not subtract control scores from risk scores unless methodology defines the relationship and basis.
- Do not assume controls are independent when they share platforms, data, personnel, or processes.
- Do not credit one control across multiple scenarios unless actual scope covers all of them.
- Do not lower likelihood merely because a detective control exists; check whether the control prevents the event or only detects afterward.
- Do not lower impact merely because backups exist if the scenario is data disclosure; backups primarily support availability recovery and may create extra copies needing protection.
- Do not treat vendor certifications or reports as automatic evidence for all customer-owned configurations and responsibilities.
- Do not conclude residual risk is low before checking critical controls and shared dependencies.

If using quantitative or semi-quantitative models, describe how controls change likelihood, frequency, scope, or loss parameters. If using qualitative scales, record rationale and evidence rather than changing scores by intuition.

## 10. Controls Can Create Their Own Risks

Controls do not only reduce risk; they can also generate risk when designed or operated poorly.

| Control or implementation choice | New risk that may arise | How to manage |
|---|---|---|
| Centralizing authentication in one identity service | Identity service becomes a single point of failure or high-value target | Redundant design, privilege protection, monitoring, and recovery testing |
| Encrypting all data | Key loss can make data inaccessible; weak key management voids security benefits | Duty separation, secure key backup, recovery procedures, and rotation |
| Automated DLP blocking | False-positive blocking of legitimate work, disrupting critical processes | Rule testing, exception workflows, and false-positive monitoring |
| Multi-level approvals | Delays emergency access or incident handling | Controlled emergency flows and retrospective reviews |
| Broad log collection | Concentrates sensitive data, raising cost and log exposure risk | Log data minimization, access control, encryption, and retention limits |
| Centralized backups | Backups become an attack target or data exposure point | Isolation, immutable backups, encryption, and access reviews |

Control-induced risks should be recorded as separate risk scenarios when they significantly affect objectives. Avoid merely writing "control is bad" if consequences can be concretely described.

## 11. Linking the Risk Register with the Control Register

Risk registers and control registers serve two distinct management purposes. They must be linked via identifiers to enable traceability from scenarios to measures and evidence.

### 11.1. Fields in a Risk Register

| Field | Content |
|---|---|
| Risk ID | Risk identifier |
| Objective / asset | Affected objective, service, asset, or data |
| Scenario | Cause, event, and consequences |
| Inherent rating | Risk level before considering controls per methodology |
| Existing controls | Relevant controls and reference IDs |
| Current / residual rating | Current or remaining risk level per organizational definition |
| Risk owner | Person accountable for managing the risk |
| Treatment | Option and treatment actions |
| Acceptance / escalation | Acceptance or escalation decision |
| Review date | Next assessment date |

### 11.2. Fields in a Control Register

| Field | Content |
|---|---|
| Control ID | Control identifier |
| Control objective | Objective the control must achieve |
| Description | Description of control activity |
| Type | Preventive, detective, corrective, responsive, recovery, or appropriate type |
| Scope | Covered assets, systems, data, and environments |
| Control owner | Person accountable for the control |
| Operator / frequency | Executor and frequency |
| Design / implementation | Design and deployment evaluation results |
| Operating evidence | Operating evidence and inspection results |
| Deficiency / exception | Related gaps, weaknesses, or exceptions |
| Linked risks | List of Risk IDs the control helps address |

### 11.3. Relationship Between the Two Registers

One risk can link to many controls and one control can support many risks. Relationships should be managed via IDs, coverage scope, and owner roles. When a control changes, linked risks must be reviewed to determine whether likelihood, impact, or residual risk changed.

```mermaid
flowchart LR
    R1[Risk R-01: Account takeover] --> C1[Control C-01: MFA]
    R1 --> C2[Control C-02: Access review]
    R2[Risk R-02: Data exposure] --> C2
    R2 --> C3[Control C-03: DLP]
    R3[Risk R-03: Service disruption] --> C4[Control C-04: Backup and restore test]
    C1 --> E1[Evidence]
    C2 --> E2[Evidence]
    C3 --> E3[Evidence]
    C4 --> E4[Evidence]
```

## 12. Roles and Responsibilities

| Role | Responsibility for risk | Responsibility for control |
|---|---|---|
| Risk owner | Describes scenario, confirms assessment, chooses treatment, and monitors residual risk | Ensures suitable controls are identified and assigned an owner; need not operate directly |
| Control owner | Provides information on control's effect on risk | Accountable for designing, maintaining, monitoring, and supplying operating evidence |
| Control operator | Reports events or weaknesses affecting risk | Executes control activities per procedure and retains evidence |
| GRC / Risk management | Guides methodology, checks consistency, and aggregates risk profile | Maintains control mapping, tracks deficiencies and test results |
| Information Security | Advises on scenarios, threats, weaknesses, and treatment options | Builds standards, designs or evaluates technical controls |
| Internal Audit / Assurance | Independently evaluates risk management processes | Inspects control design and effectiveness within audit scope |
| Senior management | Approves appetite, decides on acceptance or treatment beyond authority | Allocates resources and oversees critical controls |

Risk owners and control owners communicate frequently without blurring accountability. The risk owner is accountable for decisions regarding the risk; the control owner is accountable for the specific measure. One person may hold both roles if formally assigned and subject to appropriate oversight.

## 13. Writing Risks and Controls Clearly

### 13.1. Risk Writing Template

Use the structure:

> Because [cause or condition], [unwanted event] could occur to [asset, service, or objective], leading to [consequences].

Example:

> Because vendor admin accounts are not reviewed and revoked on time, individuals no longer assigned duties could retain access to the CRM system, leading to viewing or extracting customer data and affecting data protection obligations.

### 13.2. Control Writing Template

A control description should state:

- Control objective.
- Action or mechanism executed.
- Scope of assets, users, or systems.
- Accountable person and direct executor.
- Frequency or trigger conditions.
- Evidence generated.
- How failures are detected and handled.

Example:

> Monthly, the IAM control owner reconciles CRM admin account lists against active employee and vendor rosters; any unneeded access must be revoked within the defined deadline. Review reports, owner confirmations, and revocation tickets are retained as evidence.

### 13.3. Phrasing to Avoid

| Poor phrasing | Problem | Better phrasing |
|---|---|---|
| Risk: No MFA | States only a control gap, lacking event and consequence | Because admin accounts lack MFA, an actor obtaining a password could access the system and extract customer data |
| Risk: Weak firewall | Unclear objective or impact | Because firewall rules allow overly broad access, admin services could be reached from untrusted networks, leading to system compromise |
| Control: Good security | Lacks activity, scope, and evidence | The system requires MFA for privileged accounts; configs and authentication reports are reviewed monthly |
| Control: Has backup | Fails to state scope, frequency, and recovery capability | Transaction data is backed up daily, copies are isolated, and restore tests run on an approved schedule |
| Risk: Has 5 controls so low | Substitutes control count for risk assessment | Evaluate each control by scope and effectiveness, then examine impact on scenario likelihood and impact |

## 14. Self-Check: Are Risk and Control Properly Distinguished?

When reviewing a record, ask:

- Does the risk description state objective, cause, event, and consequences?
- Is the risk title merely naming a missing or failed control?
- Which scenario does each linked control genuinely affect?
- Does the control reduce likelihood, reduce impact, or only improve detection?
- Does deployment scope cover all relevant assets, accounts, and environments?
- Is there evidence of design, implementation, and operating effectiveness?
- Are there shared dependencies that could cause multiple controls to fail simultaneously?
- Does the control introduce new risks or side effects?
- Is residual risk assessed from scenario and control effectiveness rather than control scores alone?
- Are risk owner and control owner clearly separated?
- When controls change or fail, are linked risks re-assessed?
- Is the conclusion compared against appetite, tolerance, and acceptance authority?

## 15. Applied Exercise

An organization discovers that employees can download customer lists from the CRM system to personal computers. The system has MFA, transport encryption, and endpoint anti-malware. However, data export permissions are broadly granted and there are no alerts for bulk downloads.

Complete the tasks:

1. Write a risk scenario with clear cause, event, and consequences.
2. List existing controls and classify each control's objective.
3. Identify remaining control gaps or weaknesses.
4. State evidence to collect to evaluate design, implementation, and operating effectiveness.
5. Explain which part of the scenario MFA, transport encryption, and anti-malware affect.
6. Propose additional controls to restrict data export permissions and detect anomalous downloads.
7. Identify who is the risk owner, control owner, and operator of the measures.
8. Explain why residual risk cannot be concluded low merely because the system has three controls.

A strong answer separates risk descriptions from control descriptions, states causal relationships, and uses evidence to explain why likelihood or impact levels change. It must clarify what risk remains after considering current measures.

Distinguishing controls from risk is essential for substantiated risk governance. Risk describes uncertainty that can affect objectives; controls describe measures the organization uses to act on that scenario. When both concepts are recorded separately yet linked by scope, owners, and evidence, the organization can assess inherent and residual risk more substantively, avoid scoring by control count, and make decisions aligned with risk appetite.
