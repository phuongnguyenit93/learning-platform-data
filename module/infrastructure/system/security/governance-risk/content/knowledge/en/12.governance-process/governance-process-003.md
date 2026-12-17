# Exception Process

The exception process (exception management) is a controlled mechanism for reviewing and authorizing an internal information security requirement not to be fully applied within a defined scope, conditions, and timeframe. Exceptions may be necessary when legacy systems do not yet support a new control, business operations have specific dependencies, or immediate compliance would cause significant disruption. However, exceptions introduce or sustain risk, so they must have justification, impact assessment, compensating controls, an appropriately authorized approver, and a plan to return the system to a compliant state.

In the SECURITY_GOVERNANCE_RISK program, exception management links directly to risk appetite, impact assessment, treatment decisions, and residual risk tracking. The process helps the organization know which requirements are not being met, why, who is accountable, what risks are temporarily accepted, and when remediation must occur. An exception is not a way to ignore policy indefinitely or replace risk management.

## 1. What is an exception and when is it needed?

An exception is a limited authorization not to apply, or to apply differently, an approved internal requirement. An exception must clearly identify the affected requirement, relevant assets or operations, rationale, duration, risk, compensating controls, and approval authority.

For example, an internal standard requires systems to enforce multi-factor authentication (MFA). A legacy application does not support MFA and cannot be replaced immediately. The operating unit may request an exception during application migration, accompanied by compensating controls such as restricting access through a bastion host, allowing access only from administrative networks, monitoring sessions, and reviewing accounts regularly. The exception must have an expiration date and an upgrade or replacement plan.

Exceptions should only be considered when:

- The applicable requirement is clearly identified and has an owner.
- There is a specific business or technical reason why the unit cannot yet comply.
- Full-compliance alternatives have been evaluated, including process changes, configuration updates, or system replacement.
- The resulting risk can be assessed and managed within authorized limits.
- Feasible compensating controls and an accountable operator exist.
- A remediation roadmap, deadline, and termination conditions exist.

Exceptions should not be used to legitimize lack of budget, lack of planning, or unwillingness to implement controls without root-cause analysis. If a requirement no longer fits current operations or risks, it should enter the policy or standard revision process rather than repeatedly renewing exceptions for the same case.

### 1.1. Distinguishing exception from related concepts

| Concept | Meaning | Key distinction |
|---|---|---|
| Exception | Authorization not to meet an internal requirement within an approved scope and timeframe | Focuses on permitting deviation from an established requirement |
| Deviation | Actual state differing from a requirement or standard | An observed condition; may be unapproved and require handling |
| Waiver | Decision to exempt application of a requirement under defined conditions | May be used as a type of exception; usage must follow internal rules and does not waive legal obligations |
| Risk acceptance | Decision to retain a level of residual risk | A risk decision; may accompany an exception but does not imply blanket permission to violate requirements |
| Compensating control | Alternative or supplementary measure to reduce risk when the primary control cannot yet apply | A treatment measure, not an exception approval decision |
| Corrective action | Action addressing the root cause of a deviation or issue to prevent recurrence | Focuses on remediation and restoring compliance |

An exception may lead to residual risk acceptance, but both decisions must be recorded separately when required by process. Approving an exception does not automatically prove the risk is within appetite; the approver must examine risk level and corresponding acceptance authority.

### 1.2. Which requirements can exceptions apply to?

Exceptions typically relate to internal requirements in policies, technical standards, configuration baselines, or procedures issued by the organization. For advisory guidelines, choosing an alternative approach may not require an exception process if the document allows flexibility. The nature of the requirement must be read carefully before opening a case.

Internal exceptions cannot independently waive obligations imposed by law, regulators, or mandatory contracts. If a requirement stems from legal or contractual obligations, the unit must escalate to legal, compliance, and authorized leadership for assessment. Exemption mechanisms may only be used when the regulation or authorized external party explicitly permits them; an internal decision is insufficient to eliminate external obligations.

## 2. Exception management principles

A sound process must balance operational needs with the level of risk the organization accepts. The following principles should apply throughout:

1. **Justified:** the exception must link to a specific requirement, concrete rationale, and supporting evidence.
2. **Narrowly scoped:** applies only to described systems, assets, units, users, or operations; avoid overly broad group approvals.
3. **Time-bound:** exceptions have a start date, expiration date, and review conditions; no automatic default renewal.
4. **Risk-based:** assess likelihood, impact, existing controls, and residual risk before deciding.
5. **Compensating controls:** mitigate risk during the period the requirement is not met.
6. **Proper authority:** the approver must have authority to accept the corresponding risk level and have no unmanaged conflicts of interest.
7. **Owned:** identify the person accountable for risk, compensating actions, and remediation plan.
8. **Verifiable:** decisions, controls, and reviews must retain verifiable evidence.
9. **Monitored:** track status, conditions, deadlines, and changes that could invalidate the exception.
10. **Properly closed:** when no longer needed, verify the requirement is met or another authorized governance decision exists.

The broader, longer-lasting, or more critical the assets involved in an exception, the stricter the review, monitoring, and approval authority must be.

## 3. Roles and responsibilities

Exception management typically involves multiple parties. The requesting unit understands operational reasons; the risk owner is accountable for the risk; the control owner defines compensating controls; the GRC or information security function checks methodology and completeness; authorized management decides.

| Role | Responsibility in the exception process |
|---|---|
| Requester | Describes the unmet requirement, scope, rationale, desired duration, and provides evidence |
| Business / system owner | Confirms need, operational impact, alternatives, and remediation resources |
| Risk owner | Accountable for assessment, treatment plan, residual risk, and exception monitoring |
| Control owner | Assesses control impact, proposes and operates compensating measures |
| Information Security / GRC | Advises on methodology, checks records, challenges assessments, and tracks the exception register |
| Legal / Compliance / Privacy | Identifies legal, industry, contractual obligations, and non-waivable limits |
| Approver | Decides within authority, reviewing risk, conditions, duration, and resources |
| Auditor / assurance function | Independently assesses process design and operation within assigned scope; does not replace the approver |

Requesters should not self-approve their own exceptions if doing so undermines independence or violates the delegation matrix. The risk owner and control owner may be the same person in some cases, but responsibilities must be clearly documented and appropriate independent checks considered.

### 3.1. Reference RACI matrix

| Activity | Requester | Risk owner | Control owner | GRC / InfoSec | Approver | Legal / Compliance |
|---|---|---|---|---|---|---|
| Identify requirement and scope | R | A | C | C | I | C |
| State rationale and alternatives | R | A | C | C | I | C |
| Assess risk | C | A/R | C | C | I | C |
| Propose compensating controls | C | A | R | C | I | C |
| Check external obligations | C | A | I | C | I | R |
| Approve exception | I | R (submit) | C | C | A | C |
| Operate and monitor compensating controls | I | A | R | C | I | I |
| Review and propose renewal or closure | C | A/R | R | C | I | C |
| Approve renewal, revocation, or closure requiring sign-off | I | R (submit) | C | C | A | C |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. The matrix must be tailored to the organizational model; each activity must have one clear Accountable role.

## 4. Lifecycle of an exception request

The process should be implemented as a lifecycle with clear statuses and approval gates. Steps may be supported by a request management system or risk register, but tools do not replace assessment and decisions by authorized roles.

```mermaid
flowchart TD
    A[Identify unmet requirement] --> B[Create exception request]
    B --> C[Check record and requirement source]
    C --> D{Legal or contractual obligation?}
    D -->|Yes or unclear| E[Legal / Compliance determines applicability]
    D -->|No| F[Assess risk and alternatives]
    E --> G{Permissible basis?}
    G -->|No| X[Reject and create compliance plan]
    G -->|Yes| F
    F --> H[Design compensating controls and remediation plan]
    H --> I[Submit to proper approval level]
    I --> J{Decision}
    J -->|Reject| X
    J -->|Request more info| C
    J -->|Conditional approval| K[Log in register and implement]
    K --> L[Monitor and conduct periodic review]
    L --> M{Expired or trigger event?}
    M -->|No| L
    M -->|Yes| N{Requirement met?}
    N -->|Yes| O[Verify and close exception]
    N -->|No| P[Re-assess, renew, or escalate]
    P --> I
```

### 4.1. Step 1 – Identify unmet requirement

Exception requests may arise from risk assessments, audits, configuration checks, new projects, system changes, vendor assessments, or operations. The identifying unit must record the specific requirement, issuing source, document version, and evidence showing current non-compliance.

Do not simply write "cannot comply with policy." Identify which clause or control is affected, which assets it applies to, who owns them, and when the deviation began.

### 4.2. Step 2 – Create exception request

The requester compiles the record and defines the minimum necessary scope. The record must describe the rationale, impact if denied, requested duration, alternatives considered, accountable owner, and plan to restore compliance.

Requests must not be written broadly like "waive MFA for accounting system." Specify the exact system, environment, accounts or user groups, access paths, relevant data, and scenarios excluded from the exception.

### 4.3. Step 3 – Verify validity and requirement source

GRC or the assigned intake contact verifies:

- Is the requirement still effective and applicable to the proposed subject?
- Is the requirement mandatory under policy/standard or merely advisory?
- Does it involve laws, regulations, contracts, or customer commitments?
- Can the unit comply via an alternative approach without an exception?
- Have the requester, risk owner, and prospective approver been identified?

If the requirement involves external obligations or waivability is unclear, legal and compliance must be consulted before proceeding. Do not approve internal exceptions to bypass mandatory external obligations.

### 4.4. Step 4 – Risk assessment

The risk owner collaborates with stakeholders to assess the risk caused by the unmet requirement. Analysis must consider:

- Affected assets, data, services, and business objectives.
- Threats, vulnerabilities, and plausible scenarios.
- Likelihood and impact within the exception scope.
- Existing controls, control weaknesses, and evidence of effectiveness.
- Inherent risk and residual risk after applying compensating measures.
- Dependencies on other systems, units, vendors, or environments.
- Consequences if the exception is abused, prolonged, or not closed on time.

Results must be compared against risk appetite and escalation thresholds. If risk exceeds limits or could cause severe impact, the record must be submitted to a higher authority or rejected.

### 4.5. Step 5 – Evaluate alternatives and compensating controls

Before accepting an exception, evaluate whether the requirement can be met via architectural changes, upgrades, system replacement, restricting features, adjusting processes, or applying other controls.

If an exception remains necessary, compensating controls must provide tangible risk reduction. For example, when a system lacks MFA, access can be restricted through a hardened jump host, limited to managed admin devices, restricted to specific accounts, session-recorded, and alerted on anomalous behavior. The independence and effectiveness of compensating controls must be verified; do not merely list measures without identifying who operates them and what evidence confirms operation.

### 4.6. Step 6 – Approval according to authority

The record is submitted to the authorized level based on risk level, request type, scope, and duration. The approver reviews rationale, impact, alternatives, compensating controls, residual risk, and remediation feasibility.

Decisions may include:

- **Approved:** authorizes the exception within the defined scope and duration.
- **Approved with conditions:** takes effect only when specified controls or conditions are met prior to or within a deadline.
- **More information required:** record lacks sufficient details or needs further assessment.
- **Rejected:** unacceptable risk, invalid rationale, or more feasible compliance options exist.
- **Escalated:** issue exceeds authority limits or requires higher-level decision.

Approvals must record the decision-maker, date, rationale, conditions, duration, risk owner, and review date. For electronic approvals, retain identity trails, timestamps, and the exact approved content.

### 4.7. Step 7 – Record and implement

After approval, GRC updates the exception register and links the record to related assets, risks, controls, findings, or projects. The control owner implements compensating controls; the risk owner monitors; operations retains evidence. An unapproved exception must not be treated as valid merely because a request was submitted or queued.

If prerequisite conditions remain incomplete, status must clearly reflect that the exception is not yet effective or deviated operation is not yet permitted. Parties must establish interim measures to avoid leaving control gaps.

### 4.8. Step 8 – Monitoring during the exception period

Monitoring must check whether compensating controls operate on schedule, whether scope has changed, and whether residual risk has increased. Events such as incidents, architectural changes, vendor changes, newly introduced sensitive data, or control degradation must trigger immediate re-assessment.

The risk owner must report when approval conditions are no longer met, compensating controls fail, or remediation deadlines become unfeasible. GRC tracks deadlines and alerts ahead of expiration to allow adequate decision time.

### 4.9. Step 9 – Review, renewal, or closure

Before the expiration date, the unit must demonstrate compliance or submit a new renewal request. Renewals are never automatic; they require re-assessing risk, reasons for remediation delay, compensating control effectiveness, new duration, and approval authority. Repeated renewals should be treated as a signal that the remediation plan or underlying requirement needs governance-level review.

Once the requirement is met, the responsible party verifies evidence, updates status, and closes the exception. If risk remains but the organization decides to maintain it long-term, consider revising the requirement or creating a formal risk acceptance decision per process, rather than keeping a temporary exception indefinitely.

## 5. Minimum content of an exception record

The exception register helps the organization track open, approved, expiring, overdue, or closed cases. Each record should have a unique identifier and at minimum the following fields:

| Field | Required content |
|---|---|
| Exception ID | Unique identifier |
| Requester and unit | Requester, department, and contact info |
| Original requirement | Affected policy, standard, clause, version, and requirement item |
| Scope | Related systems, assets, data, environments, accounts, locations, and users |
| Rationale | Business or technical reason, evidence, and alternatives considered |
| Risk owner | Person accountable for the resulting risk |
| Risk assessment | Scenario, likelihood, impact, risk level, and assumptions |
| Existing controls | Current measures and evidence of effectiveness |
| Compensating controls | Compensating measures, control owner, frequency, and required evidence |
| Treatment plan | Remediation actions, resources, dependencies, and completion milestones |
| Residual risk | Remaining risk level after compensating measures |
| Approval | Approver, authority, decision date, and conditions |
| Validity period | Start date, expiration date, and review schedule |
| Status | Draft, pending review, pending approval, approved, rejected, overdue, closing, closed, or revoked |
| Evidence and history | Supporting records, change history, reviews, renewals, and closure |

Records must link to the risk register. An exception may relate to multiple risks, but relationships and risk owners for each risk must be clearly defined. Do not bundle unrelated systems or requirements into one record if they differ in risk level, owner, or duration.

## 6. Assessing risk and determining duration

Exception duration must be long enough to address the root cause yet as short as practically possible. Do not set overly long durations merely to reduce renewal effort, as doing so reduces risk review frequency.

When setting duration, consider:

- Sensitivity and criticality of the asset or data.
- Exploitability of the weakness and impact severity if an incident occurs.
- Effectiveness and reliability of compensating controls.
- Pace of environmental change and external dependencies.
- Realistic timeline to upgrade, replace, or redesign the system.
- Relevant obligations, commitments, or mandatory deadlines.
- Monitoring and detection capability when risk rises.

Organizations may set maximum duration limits by risk tier, but these limits must be approved by authorized leadership and must not replace case-by-case assessment. High risks may require shorter durations, more frequent monitoring, or disallow exceptions altogether.

### 6.1. Compensating controls need verifiable criteria

A sound compensating control must describe:

1. Which risk or root cause the measure addresses.
2. Where the measure is deployed and what scope it covers.
3. Who executes it and who is responsible for maintaining it.
4. Execution frequency and trigger conditions.
5. What evidence proves the measure operated.
6. How failures or loss of effectiveness are detected.
7. Response actions when deviations are detected.

For example, "increase access monitoring" is insufficiently specific. Specify log sources, alerted events, on-call reviewer, response time, alert handling procedure, and reports proving monitoring occurred.

## 7. Emergency exceptions

In some situations, the organization must act urgently to maintain services or resolve incidents. An emergency process may shorten preparation steps but must retain minimum controls and proper approval.

Emergency exceptions must have:

- Recorded urgent event and rationale.
- Scope and duration limited to the minimum necessary.
- Accountable owner and authorized emergency approver.
- Immediate compensating controls and monitoring upon activation.
- Logged start time, changes, and actor.
- Retrospective review within a timeframe defined by the organization.
- Transition to standard process, closure, or revocation once the emergency ends.

If prior approval is impossible due to threats to human safety or service continuity, the process must clearly define who may act temporarily and who must ratify afterward. Retrospective review must not be used to legitimize intentional unauthorized actions.

## 8. Renewal, revocation, and closure of exceptions

### 8.1. Renewal

Renewal requests must be submitted sufficiently ahead of expiration for assessment. The renewal record must explain:

- Why the remediation plan was not completed.
- Work performed and evidence of progress.
- Current risk and compensating control effectiveness.
- Impact of continuing versus terminating the exception.
- New duration, intermediate milestones, and required resources.
- Approver per proper authority.

Repeated renewals must be escalated to examine root causes, plan feasibility, management accountability, and potential changes to the underlying requirement.

### 8.2. Revocation or early termination

An exception may be revoked early if compensating controls fail, scope changes, an incident occurs, risk exceeds thresholds, initial information was inaccurate, or the approver determines conditions are no longer appropriate. Upon revocation, the organization must determine immediate actions to restore compliance or restrict operations until a valid solution exists.

### 8.3. Closure

An exception may only be closed when:

- The original requirement is met with verified evidence; or
- A new authorized governance decision replaces it, such as an appropriately approved requirement revision with full impact assessment.

The closing party must verify that compensating controls can be safely removed, temporary configurations are cleaned up, documentation and registers are updated, and stakeholders are notified. Closure records must retain full history for traceability and audits.

## 9. Tracking, reporting, and metrics

GRC or the assigned focal point must maintain exception reporting so risk owners and leadership see high-risk, expiring, or prolonged cases. Reference metrics include:

| Metric | Governance meaning |
|---|---|
| Active exceptions by risk level | Indicates exposure caused by unmet requirements |
| Expiring exceptions count | Helps prioritize review, remediation, or renewal submission |
| Overdue exceptions count | Shows whether expiration and escalation mechanisms are working |
| On-time exception closure rate | Measures ability to restore compliant state |
| Repeated renewal rate | Warns of prolonged remediation plans or unsuitable baseline requirements |
| Rate of compensating controls with complete evidence | Reflects monitoring quality during the exception period |
| Exceptions involving critical assets | Helps leadership prioritize resources and decisions |
| Average time from request to decision | Tracks processing efficiency; must be viewed alongside review quality |
| Exceptions revoked due to control failure | Shows operational risk and quality of compensating controls |

Each metric needs a definition, scope, data source, accountable owner, frequency, and alert threshold. Do not merely set targets to reduce exception counts, as that can discourage units from reporting deviations. Encourage honest reporting and evaluate decision quality, lifespan, residual risk, and control effectiveness.

### 9.1. Review cadence

Review frequency should match risk level and approval conditions. High-risk exceptions or those with complex compensating controls may require weekly or monthly checks; lower-risk cases may follow longer cycles where appropriate. Beyond scheduled reviews, incidents, system changes, vendor changes, or signs of control degradation must trigger immediate review.

## 10. Practical example: MFA exception for a legacy system

An organization operates a long-standing warehouse management system. It processes order data and connects to several internal services. The information security standard requires MFA for all remote access accounts, but the legacy application does not support it. The vendor estimates six months to upgrade.

### 10.1. Request and assessment

The system owner requests an exception during the upgrade period. The record clearly defines the production environment, remote support account group, access paths, and accessible data. The risk owner evaluates account takeover scenarios, likelihood, and impacts on warehouse operations and order data. GRC confirms MFA is an internal standard requirement, and legal confirms no external obligation is being waived by this request.

### 10.2. Compensating plan

The parties propose:

- Allow access only through a managed bastion host with MFA.
- Permit only registered, patched, standard-protected admin endpoints.
- Issue individual accounts, restrict privileges, and enforce access time windows.
- Approve each remote session individually for privileged accounts.
- Log sessions, alert on anomalous access, and review logs on schedule.
- Revoke vendor access immediately upon task completion.
- Execute phased upgrade milestones and check progress monthly.

### 10.3. Decision and monitoring

The authorized approver reviews residual risk, compensating control effectiveness, and the six-month duration. The decision documents account scope, conditions, risk owner, control owner, start date, expiration date, and review schedule. If compensating controls fail or an incident occurs, the exception must be revisited or revoked.

Once the upgrade completes, the organization tests MFA, verifies all in-scope accounts and access paths, retains evidence, and closes the exception. If the project slips, the unit must submit a renewal before expiration with a new risk assessment; the exception does not auto-extend.

## 11. Common mistakes

- **Approving exceptions for convenience:** failing to assess risk or alternatives.
- **Overly broad scope:** exempting entire systems or unrelated units from a requirement.
- **Missing expiration date:** temporary exceptions become permanent states.
- **No risk owner assigned:** no one is accountable for tracking residual risk.
- **Paper-only compensating controls:** lacking operator, frequency, or evidence.
- **Confusing exception approval with risk acceptance:** failing to verify proper authority and appetite thresholds.
- **Using internal exceptions to bypass laws or contracts:** creating breaches of external obligations.
- **Automatic renewals:** failing to re-assess context, control effectiveness, and remediation plans.
- **Ignoring trigger events:** risk increases while the exception remains unchanged.
- **Closing upon task completion alone:** failing to verify the original requirement is actually satisfied.
- **Missing decision and evidence records:** unable to explain decisions during audits or incidents.

## 12. Exception process self-check

When reviewing an exception record, ask:

- Are the original requirement, issuing source, and applicable scope accurately identified?
- Is this an internal requirement or a legal, regulatory, or contractual obligation?
- Is the exception rationale supported by evidence, and have compliance alternatives been reviewed?
- Are assets, data, services, and risk scenarios clearly described?
- Has residual risk been compared against risk appetite and escalation thresholds?
- Do compensating controls have an operator, frequency, criteria, and evidence?
- Do the risk owner and approver have proper authority and no unmanaged conflicts?
- Are exception scope and duration limited to what is strictly necessary?
- Are there a remediation plan, resources, interim milestones, and an expiration date?
- Are alerting, review, renewal, revocation, and closure mechanisms in place?
- Can records and decisions be retrieved when needed for audit?

The exception process enables the organization to handle situations of temporary non-compliance transparently and accountably. When every exception is assessed by risk, strictly bounded in scope and duration, backed by compensating controls and clear owners, the organization can maintain operations under special conditions while tracking residual risk and restoring compliance.
