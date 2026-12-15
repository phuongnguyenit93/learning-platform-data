# Risk Owner in Security Governance and Security Assurance

## Learning objectives

After this lesson, learners can:

1. Explain what a **risk owner** is accountable for and why this role must align with business or operational objectives.
2. Distinguish the risk owner from asset owners, system owners, control owners, remediation implementers, and audit functions.
3. Identify the accountable owner for a specific risk, including cross-departmental risks, vendor risks, and risks evolving over time.
4. Maintain risk records, select treatment options, evaluate residual risk, and orchestrate risk acceptance decisions with proper authority.
5. Design an evidence flow demonstrating that governance decisions are well-founded, **security controls** are executed, and findings are tracked through remediation.

Within the **SECURITY_SECURITY_ASSURANCE** module, security governance bridges the goals of protecting systems and proving those goals are met. The risk owner must ensure a risk has an accountable party, clear treatment decisions, verification evidence, and periodic review across development, deployment, and operations.

## 1. Who is a risk owner?

A **risk owner** is an individual or role assigned **accountability for a risk** affecting the objectives they oversee. This person is responsible for ensuring the risk is understood, assessed, given a suitable treatment plan, monitored, and reported or escalated when exceeding authority.

A security risk can be articulated using the form:

> Due to **[threat source or weak condition]**, **[an event may occur]**, leading to **[consequences for a business objective]**.

Example:

> Because refund approval is not bound to the approved data version, a user with edit rights can change the recipient after approval, resulting in misdirected payouts and reputational damage to the payment service.

This risk requires someone accountable for the **business and operational outcomes of the refund workflow**. The Head of Payments may be an appropriate owner if they own the process, hold budget prioritization authority, and can escalate issues to executive leadership. Security may discover the risk and engineering may fix the defect, yet that does **not automatically** make them the risk owner.

### 1.1. "Owning" does not mean doing everything yourself

Risk owners usually do not deploy MFA, patch APIs, configure a SIEM, or run tests directly. They must:

- **Understand consequences:** Which objectives, assets, customers, obligations, or service levels does the risk threaten?
- **Hold decision accountability:** Prioritize treatment, propose resources and timelines, and designate implementers.
- **Know actual posture:** How far have safeguards been implemented, and are they working accurately and sufficiently?
- **Review evidence:** Are there credible testing, assessment, operational, and reconciliation results?
- **Manage residual risk:** After controls are applied, what likelihood and impact remain? Are they within allowed thresholds or do they require escalation?
- **Sustain accountability:** Track until the risk is treated, validly closed, or formally handed over to a successor.

**Principle:** Execution tasks can be delegated to others, yet accountability cannot be implicitly transferred merely by creating a ticket or putting someone else's name on a task board.

### 1.2. Related concepts

| Term | Meaning in risk governance |
|---|---|
| **Risk owner** | Accountable for managing a risk affecting assigned objectives. |
| **Risk source / threat** | Condition or actor capable of causing a harmful event. |
| **Inherent risk** | Estimated risk level prior to considering the effectiveness of controls within assessment scope. |
| **Residual risk** | Estimated risk level after accounting for active controls and their verified effectiveness. |
| **Risk appetite** | Type and amount of risk an organization is willing to pursue or retain to meet objectives, set by appropriate governance. |
| **Risk tolerance** | Allowable variation or limit for a specific risk/metric within risk appetite. |
| **Risk treatment** | Selecting and executing actions such as avoiding, mitigating, partially sharing/transferring consequences, or accepting risk. |
| **Risk acceptance** | An authorized decision, with recorded rationale, agreeing to retain a defined residual risk under specific conditions and timeframe. |

Do not treat "control implemented" as proof that residual risk has decreased. Residual risk must consider **coverage scope and actual control effectiveness**, including unaddressed weaknesses.

## 2. Distinguishing easily confused roles

Multiple people typically participate in governing risk for a system; it is essential to clarify who holds ultimate accountability versus who provides specialist advice or executes tasks.

| Role | Primary responsibility | Example in refund service |
|---|---|---|
| **Risk owner** | Assesses impact on objectives, prioritizes and tracks treatment, accountable for residual risk and proper escalation | Head of Payments |
| **Asset / information owner** | Determines value, classification, protection needs, and usage rights of information/assets | Transaction data owner |
| **System / service owner** | Accountable for operations, lifecycle, and requirements of a system/service | Payment API service manager |
| **Control owner** | Accountable for designing, operating, and supplying evidence for a specific safeguard | Platform team lead overseeing API authorization |
| **Action owner** | Executes a specific remediation task by an assigned due date | Developer fixing approval-state validation |
| **Security / Risk / Compliance** | Advises on methodology, supports assessments, checks compliance, monitors, and independently challenges | Security assurance team evaluating test results |
| **Risk acceptance authority** | Approves retaining residual risk within delegated scope; may be the risk owner or a higher tier | Business unit director if risk exceeds department head limits |
| **Internal audit / independent assurance** | Evaluates governance/control design and effectiveness per independent mandate | Audit reviewing approval trails and remediation evidence |

One person may hold multiple roles in a smaller organization, yet **conflicts of interest** must be evaluated. For example, if the same individual designs a control, self-assesses it, and approves their own exceptions, assurance conclusions will be weak due to lack of independent challenge. Auditors should never be labeled the "owner" of risks they audit.

### 2.1. Distinguishing accountability and approval authority

**Accountability** means an actor must answer: "Is this risk being properly managed and escalated?" **Authority** defines how far that actor is empowered to decide.

A risk owner may be **accountable for tracking a high risk** yet **lack authority to accept that high risk**. When exceeding delegated limits, they must compile a briefing, propose options, and submit it to the proper approval tier—never self-authorizing indefinite extensions.

Illustrative example of internal delegation (each organization must define its own rules per risk level and legal obligations):

| Residual risk level | Suggested role | Who may accept |
|---|---|---|
| Low, within published thresholds | Risk owner | Risk owner under delegation |
| Medium, impacting multiple teams | Risk owner and security jointly assess | Authorized business unit manager |
| High, exceeding appetite or severe impact | Risk owner prepares package and escalates | Risk committee / authorized executive per policy; may require mitigation instead of acceptance |
| Involving legal mandates or non-waivable obligations | Risk owner coordinates with legal/compliance | Violation cannot be legitimized solely via internal acceptance |

This is an **example governance mechanism**, not a mandatory authority framework applicable to all enterprises.

## 3. Selecting the right risk owner

### 3.1. Start from the affected objective

To select a risk owner, ask these questions in order:

1. **What is threatened?** E.g., payment accuracy, customer record confidentiality, service availability.
2. **Which objective suffers the consequence?** Revenue, customer experience, contractual obligations, user safety, service levels, legal compliance.
3. **Who is accountable for that objective?** Identify the manager of the business process or unit, not the person who happened to discover the flaw.
4. **Can that person mobilize resources and decide within limits?** If not, governance must delegate authority or appoint a suitable owner.
5. **Who must collaborate?** Asset owner, service owner, control owner, vendors, security, legal, and exception approvers.

A suitable risk owner typically meets four conditions: **directly impacted by the outcome**, **understands the process and consequences**, **can coordinate action**, and **has a clear escalation channel**. Never assign a risk to an individual merely because they wrote the report, opened the initial ticket, or happened to be on call.

### 3.2. Cross-departmental and third-party risks

**Cross-departmental risks:** Suppose an outage simultaneously affects payments, infrastructure operations, and customer support. Teams can co-own **multiple actions**, yet a single risk item should have **one clear accountable focal point**. If impacts span distinct independent objectives, the organization may create linked risk entries, each with one owner and shared executive coordination.

**Vendor risks:** Using cloud services, payment gateways, or managed operators **does not automatically transfer full accountability to customers and business objectives** onto the vendor. An internal risk owner must monitor contracts, assurance reports, SLAs, audit rights, incidents, compensating controls, and exit plans. A vendor may serve as control owner for the parts they operate, while the enterprise retains an internal risk owner.

**Project-phase risks:** A product owner or project manager is not automatically the long-term risk owner. When a service transitions to operations, designate the successor and hand over risk records, exceptions, test evidence, and reassessment dates.

**When no owner is yet identified:** Route the risk to the portfolio manager or sponsor empowered to assign ownership. Never leave risks sitting with "TBD," "Security team," or an overly broad group name lacking a named individual past the defined SLA.

### 3.3. Example RACI for a risk

RACI clarifies involvement when multiple teams participate: **R** = Responsible (executes), **A** = Accountable (ultimately answerable for the activity), **C** = Consulted, **I** = Informed.

| Activity | Business risk owner | Technical control owner | Security / GRC | Exception approval tier |
|---|---|---|---|---|
| Determine business impact and priority | **A/R** | C | C | I |
| Assess technical root cause and exploitability | A | R | R | I |
| Select mitigation plan and resources | **A/R** | R | C | I |
| Implement controls | A | **R** | C | I |
| Verify effectiveness and supply evidence | A | R | **R** | I |
| Decide to accept risk above delegation | R (proposes) | C | C | **A** |
| Track deadlines, escalate, and reassess | **A/R** | R | C | I |

This matrix is an **illustrative template** requiring adaptation to internal procedures. Each activity should identify one **A** actor with real authority; it does not mean the risk owner must hold A for every task when the organization separates independent verification or approvals.

## 4. Risk records: the basis for evidence-backed decisions

A risk owner needs records clear enough for others to understand **what the risk is, its current level, who is doing what, and what basis supports the assessment**.

### 4.1. Minimum information to manage

| Information group | Details to record |
|---|---|
| Identity and scope | Unique Risk ID, risk title, system/process/asset, affected objectives |
| Description and causes | Threat actors/conditions, risk event, consequences; key assumptions and dependencies |
| Role assignment | Risk owner role and current incumbent, participating teams, control owner, approver if distinct |
| Assessment | Likelihood, impact, assessment methodology, inherent risk, residual risk, confidence level, and assessment date |
| Controls | Existing controls, scope, operational status, weaknesses, and effectiveness evidence |
| Treatment plan | Option, action owner, target milestones, resources, dependencies, success criteria |
| Decisions | Approval/acceptance/escalation, authorized decision maker, conditions, validity period |
| Evidence | Links to threat models, requirements, tests, audits, logs, monitoring, vendor reports, tickets |
| Lifecycle | Open/in-progress/pending verification/time-bound acceptance/closed status; last and next review dates |

**Good risk description:** "Because authorization checks in the refund API rely solely on role without verifying the beneficiary of the approved order, staff with edit access can alter the payout destination, causing misdirected payments."

**Insufficient description:** "Risky API," "Lacks security," "Needs more authorization." These fail to state *the harmful scenario, impacted objective, and rationale for remediation*.

### 4.2. An illustrative record

```json
{
  "riskId": "RSK-PAY-017",
  "title": "Altering payout recipient after refund approval",
  "businessObjective": "Disburse funds only to the approved beneficiary",
  "affectedService": "Refund Service",
  "riskOwnerRole": "Head of Payments",
  "controlOwnerRole": "Payment Platform Team Lead",
  "riskStatement": "Beneficiary data can be modified post-approval, causing misdirected payouts",
  "inherentRating": "HIGH",
  "currentControls": [
    "API-level authorization",
    "Approval audit logging"
  ],
  "controlGaps": [
    "Approved payload version is not locked",
    "Beneficiary is not re-verified prior to disbursement"
  ],
  "residualRating": "HIGH",
  "treatment": "MITIGATE",
  "actionOwnerRole": "Tech Lead Payment Platform",
  "targetDate": "2026-12-18",
  "evidenceRefs": [
    "THREAT-REFUND-03",
    "TEST-REFUND-INVALID-BENEFICIARY-01",
    "AUDIT-LOG-REVIEW-2026-11"
  ],
  "status": "IN_PROGRESS",
  "nextReview": "2026-12-04"
}
```

These values are **synthetic learning data**, not a real system record. The example uses role names for clarity; real management systems must map to **specific named individuals**, backups, and ownership change history.

### 4.3. Rating risk with appropriate confidence

Qualitative scales such as **Low / Medium / High** or multi-tier scales can be used, provided the organization defines clear criteria. For example, "High" impact may relate to misdirected funds, loss of critical data, or outages exceeding tolerance. Likelihood should consider **exploitability, exposure, incident history, and control effectiveness**, rather than intuition alone.

Example for RSK-PAY-017:

- **Before considering controls:** High likelihood, high impact → high inherent risk.
- **Current state:** Authentication and logging exist, yet binding between approval and final executed payload is missing → residual risk remains high.
- **After remediation and verification:** If tests prove any recipient change invalidates approval, authorization checks work, and reconciliation detects mismatches, the risk owner can **propose** lowering the likelihood rating. Potential impact of a single error does not necessarily drop alongside it.

Matrix scores only aid **consistent prioritization and communication**; they are not exact physical measurements. Document assumptions, uncertainties, and missing evidence—especially for high-impact risks with limited historical data.

## 5. Risk decision and treatment workflow

```mermaid
flowchart TD
    A["Identify objectives and risks"] --> B["Appoint risk owner<br/>and create record"]
    B --> C["Assess inherent risk, current controls,<br/>and residual risk"]
    C --> D{"Within risk appetite<br/>and delegated authority?"}
    D -- "No" --> E["Propose mitigate/avoid/share<br/>or escalate decision"]
    D -- "Yes" --> F["Decide treatment<br/>and approve per policy"]
    E --> F
    F --> G["Execute actions,<br/>test, and store evidence"]
    G --> H["Evaluate effectiveness and<br/>residual risk"]
    H --> I{"Meets treatment<br/>criteria?"}
    I -- "Not yet" --> E
    I -- "Yes" --> J["Monitor, reassess,<br/>and report"]
    J --> C
```

### 5.1. Four categories of treatment options

| Option | When appropriate | What the risk owner must do |
|---|---|---|
| **Avoid** | Stop or change the risk-creating activity when consequences are unacceptable | Assess business impact; propose scope reduction or feature suspension |
| **Mitigate / Reduce** | Likelihood or impact can be lowered via controls | Assign actions, secure resources, set deadlines, verify effectiveness, and reassess |
| **Share / Partially transfer** | Contractual, insurance, or partner mechanisms absorb part of the loss/operation | Examine contractual limits, dependency risks, and retained organizational accountability |
| **Accept / Retain** | Residual risk falls within delegated authority or holds valid exception approval | Document rationale, approver, conditions, duration, and triggers requiring review |

**Leaving a weakness unfixed due to budget constraints** does not automatically constitute a valid risk acceptance decision. Without sufficient resources, the risk owner must articulate consequences, interim mitigations, and escalate the decision.

### 5.2. What grounds does risk acceptance require?

A risk acceptance request should answer:

1. **Exact scope:** Systems, environments, data, features, and applicable duration; avoid vague organization-wide waivers.
2. **Expected consequences:** Impact on customers, operations, compliance, and linked risks.
3. **Residual risk assessment:** Assumptions, active controls, evidence limitations, and reviewer.
4. **Alternatives considered:** Why not avoid or further mitigate right now? Which alternatives were weighed?
5. **Interim safety conditions:** Enhanced monitoring, transaction limits, manual approval gates, narrowed access, kill-switch/recovery plans.
6. **Decision maker and authority:** Who signs, under which policy, and does it breach risk appetite or legal constraints?
7. **Expiration date and reopening triggers:** Architecture changes, incidents, new vulnerabilities, breached thresholds, or waiver expiry.

**Illustration:** An organization needs to pilot a refund feature capped at **200,000 VND per transaction** before automated reconciliation controls finish. The risk owner proposes limiting access to an internal test group, dual manual approvals, daily alerting, and disabling the feature if even one mismatched transaction appears. An authorized executive may allow a **time-bounded exception** if aligned with policy. Beyond that deadline, the exception **does not auto-renew** and does not replace remediation requirements.

### 5.3. Residual risk and closure decisions

Conclude "risk reduced to level X" only when evidence confirms corresponding controls are **deployed on the right version/environment**, **cover the intended target objects**, and **operate effectively**. Distinguish:

- **Action completed:** Developer reports code has been fixed.
- **Control implemented:** Fix is integrated and deployed across the right scope.
- **Control effective:** Testing or operational observation shows the control actually prevents/detects the defined threat case.
- **Risk reassessed:** Risk owner updates residual risk based on evidence, reviewed per governing mechanism.
- **Risk closed/retired:** Risk no longer applies or meets closure criteria per policy; if accepted risk remains, maintain appropriate status and monitoring cadence.

Closing an engineering ticket does not equal closing a risk; self-marking "resolved" without verification destroys governance traceability.

## 6. Risk owner in the security assurance program

Security assurance must prove **security objectives translate into requirements, controls, tests, audits, and finding remediation**. The risk owner does not necessarily produce the evidence directly, yet must ensure traceability from the business problem to the conclusion.

### 6.1. Traceability from risk to evidence

| Step | What must be asserted | Suitable evidence types | Contributing roles |
|---|---|---|---|
| Objective | Refunds pay only the approved recipient | Process description, business requirements, approval invariants | Business/risk owner |
| Risk | Recipient can be altered post-approval | Threat model, data flow diagram, risk assessment report | Security + service owner |
| Security requirement | Any post-approval change invalidates and requires re-approval | Requirement with ID, acceptance criteria | Risk owner + business analyst |
| Control | Server validates approved payload version and executor permissions | API design, authorization policy, deployment config | Control owner |
| Verification | Cannot disburse altered payload or duplicate execution | Integration/security test results, concurrency/replay tests | QA + security assurance |
| Operations | Anomalies are detected and handled within SLA | Dashboards, audit logs, alerts, reconciliation reports | Operations + control owner |
| Remediation | Defects are fixed and re-verified | Tickets, root cause, commits, deployment build, re-test | Action owner + verifier |
| Conclusion | Residual risk is accurately assessed with a valid decision | Risk register entry, decision record, evidence links | **Risk owner** + authorized approver |

Example of a simple **assurance argument**:

- **Claim:** Within the refund portal scope, a staff member with edit permissions cannot redirect an approved order to a different beneficiary without re-approval.
- **Argument:** The server locks the approved payload version, re-checks it at execution time, and maintains immutable logs.
- **Evidence:** Tests modifying recipient post-approval, privilege-escalation tests, state-transition rule review, deployment verification of the live version, and reconciliation reports.
- **Limitation:** If a legacy integration path has not run the corresponding test suite, the claim **does not yet cover** that path; the risk owner must log and address the gap.

Evidence must capture requirement/control ID, version, environment scope, timestamp, accountable party, and results. A generic "All tests passed" message or an unlabeled dashboard screenshot without system/version context cannot support a risk-wide conclusion.

### 6.2. Responsibilities during audits

When audited, a risk owner must be able to:

- Explain why the risk relates to unit objectives and why it carries its current priority.
- Point out which controls mitigate the risk, their control owners, applicability limits, and effectiveness evidence.
- Explain open findings, resources, remediation milestones, exceptions, and authorized decision makers.
- Supply historical changes in risk rating, ownership, treatment decisions, and re-verification evidence.
- Cooperate in investigating new findings while allowing independent assessors to **challenge conclusions** as needed.

The person accountable for closing a risk should not unilaterally alter audit reports or suppress unfavorable findings. Evidence repositories require access controls, version history, and proper retention.

## 7. Continuous governance cycle: who does what and when?

An effective program combines **scheduled** reviews with **event-driven** reassessments.

### 7.1. Recommended operating cadence

| Moment | Tasks to perform | Verifiable outputs |
|---|---|---|
| Feature design or project kickoff | Identify assets/objectives, initial risk assessment, appoint owner | Risk register, role assignment, security requirements |
| Architecture freeze or pre-deployment | Review trust boundary shifts, controls, verification criteria | Threat model, control design, test plan |
| Pre-release | Evaluate residual risk, open findings, exception authority | Verification record, release / conditional exception decision |
| In production operations | Review KRIs, drift, incidents, control efficacy, action deadlines | Dashboards, logs, tickets, review minutes |
| Major change or incident | Reassess impact/likelihood, update owners and plans | Updated risk register, control updates |
| Defined periodic cycle | Audit record quality, evidence, acceptance authority, expiring exceptions | Governance report, list of decisions to renew/terminate |

Review cadence can vary by risk severity. Critical risks require faster review than low risks. Specific frequencies must be defined by the organization based on business operations and applicable rules.

### 7.2. Reassessment triggers

The risk owner must revisit the risk whenever any of the following occur:

- A critical vulnerability, active exploit, or incident impacts related assets.
- Changes in code, architecture, permission models, configurations, vendors, or data storage locations.
- Significant growth in user count, transactions, data sensitivity, or business scope.
- Tests reveal a control has lost effectiveness or fails to cover new systems.
- Operational metrics breach thresholds, reconciliations show discrepancies, or log-loss alerts trigger.
- Exceptions approach expiration, remediation tasks slip, or the owner changes roles.
- New legal, contractual, or governance policy requirements affect prior decisions.

### 7.3. Metrics for monitoring and reporting

| Metric | Risk owner's interpretation / action |
|---|---|
| **Percentage of risks with a valid owner** | Ownerless risks must be assigned or escalated |
| **Overdue high risks** | Demand root-cause explanation, support resources, and re-decide |
| **Expiring or overdue exceptions** | Reassess prior to expiration; never allow silent renewals |
| **Percentage of critical controls with test evidence on live builds** | Uncover gaps between design and deployed reality |
| **Audit findings unverified post-fix** | Never treat merged code as complete remediation without re-testing |
| **Reconciliation mismatches, duplicate transactions, invalid state transitions** | Leading indicators close to payment integrity objectives |
| **Time to detect and handle anomalies** | Assess detection, response, and impact-reduction capability |

Metrics must carry **context and coverage scope**. Dropping alert counts might be good news or indicate a broken monitoring pipeline. Rising counts of "closed" risks do not prove program progress if records were closed without evidence.

## 8. Practical scenario: handling misdirected-refund risk

An enterprise runs a refund API. During assessment, security discovers support staff can modify the `beneficiaryAccount` field after a manager approves the refund order. The service runs on a cloud provider; the Payment Platform team owns the API, Accounting handles reconciliation, and the Head of Payments is accountable for payout accuracy.

### Step 1 — Designate the right owner

The risk owner should be the **manager accountable for refund accuracy** with authority to coordinate process changes. Depending on the org chart, this may be the Head of Payments or an equivalently mandated role.

Security is the discoverer and assessor. Payment Platform is the control owner for API checks. Accounting handles reconciliation. The cloud provider operates committed infrastructure; the enterprise **still requires an internal risk owner** for misdirected-refund risk.

### Step 2 — Define risk level and objective

- **Objective:** Disburse refunds solely to the approved recipient, amount, and details.
- **Weak condition:** Approval decisions are not bound to the executed payload version.
- **Possible event:** Authorized staff alters payout destination post-approval.
- **Consequences:** Misdirected payouts, financial loss, customer complaints, reconciliation and investigation overhead.
- **Current assessment:** High residual risk in this illustrative scenario because current role-based checks fail to block post-approval modification.

The risk owner cannot lower the risk rating based merely on a promise to "fix it next sprint"; they may only log a **planned mitigation** and continue managing current risk.

### Step 3 — Assign actions and pass criteria

| Action | Implementer | Required evidence |
|---|---|---|
| Bind approval decision to the reviewed refund payload version | Payment Platform | Design, commit, review, tests modifying fields post-approval |
| Re-verify permissions and version prior to execution | Payment Platform | Integration tests, concurrency/replay results |
| Add reconciliation between actual payee and approved payee | Accounting + platform | Reconciliation reports, sample mismatch tests |
| Add immutable logging for changes and approvals | Platform/Operations | Log samples, permission/retention configs, tamper/deletion tests |
| Reassess risk post-deployment | **Risk owner**, advised by security | Risk register update, review evidence, residual decision |

### Step 4 — Decide if not fixed before launch

The risk owner must present clear options: **delay launch**, **reduce scope**, **temporarily disable automated refunds**, or **request a time-bound risk acceptance with compensating controls**, if policy permits. For example, processing refunds solely via two-person manual approval with low caps and daily reconciliation. A department head casually saying "okay to ship" is invalid if risk exceeds delegated authority.

### Step 5 — Re-verify and update records

Post-deployment, testers verify that editing the recipient invalidates approval, the API rejects execution upon version mismatch, and duplicate requests follow idempotency rules. The risk owner reviews evidence, assesses residual risk, updates status, and sets follow-up cadence. If a legacy batch path remains untested, keep the corresponding risk open or create a linked entry; do not claim coverage across the entire service.

## 9. Common pitfalls

| Pitfall | Why it is dangerous | Remediation |
|---|---|---|
| Every security risk is assigned to the CISO/security team | Business accountability is detached from those deciding objectives | Assign risk owners by affected objective; security advises and oversees |
| Assigning risks to team names without a named individual | Hard to coordinate, escalate, and trace decisions | Specify role title, current incumbent, and successor |
| Risk owner holds accountability without decision channels | Actions stall on budgets and authority | Establish delegation tiers, escalation paths, and response SLAs |
| Assigning a ticket to engineering and assuming risk ownership transferred | Technical fixes do not cover impact assessment or residual acceptance | Separate risk owner, control owner, and action owner |
| Accepting risk without expiration or scope | Temporary waivers become permanent defaults | Mandate expiration, conditions, and reassessment triggers |
| Collecting implementation evidence without testing effectiveness | Config exists, yet no proof it blocks the risk | Perform behavioral testing, operational monitoring, reconciliation, and independent checks |
| Lowering risk rating based on future plans | Reports understate actual current risk | Separate *current* and *target* posture; re-rate only after evidence |
| Transferring full responsibility to vendors | No one internally manages objectives and dependency risk | Keep an internal risk owner; assess vendor commitments and evidence |

## 10. Self-assessment exercises

### Exercise 1 — Selecting an owner

An HR system stores payroll data in the cloud. The cloud team manages storage encryption, HR defines who can view/edit salaries, security runs tests, and the cloud provider operates infrastructure.

**Questions:** Who should own the risk "employees can view or modify payroll outside authorized scope"? Who owns the IAM and encryption controls? If risk exceeds HR's tolerance, who must do what?

**Guidance:** Tie the risk owner to the party accountable for payroll process/data, assign control owners per safeguard, and escalate to higher approval authority. Security and audit supply evaluations, not substitutes for business ownership.

### Exercise 2 — Evaluating an acceptance decision

A project team discovers missing authorization checks on a critical API. The ticket says "Accepted by developer, fix next quarter," lacking residual risk level, approver, scope, or review date.

**Questions:** What information is missing from the record? Is this a valid acceptance decision? What treatment options should be presented before production?

**Guidance:** Write a cause–event–consequence risk statement, confirm the risk owner, assess impact, propose mitigation or disabling the feature, and escalate to authorized approvers; any exception must bound duration/scope and record conditions and evidence.

### Exercise 3 — Designing assurance evidence

A patch was merged, yet it is unclear if it runs in production. The control owner closed the ticket, while audit demands proof the flaw is no longer exploitable.

**Questions:** What are at least five types of evidence the risk owner should require before re-rating the risk?

**Guidance:** Link requirements and test cases, code reviews, artifact identifiers, production deployment logs, test results on the live version, monitoring status, and re-test results from a sufficiently independent party.

## 11. Quick checklist for risk owners

Before approving any plan or reporting status, verify:

- [ ] **Do I own the right objective suffering consequences?** If not, has it been handed over to the right owner?
- [ ] **Is the risk clearly described with cause, event, and impact?**
- [ ] **Have existing controls and residual risk been verified with current evidence?**
- [ ] **Does every action have a clear implementer, due date, pass criteria, and resources?**
- [ ] **Do exceptions or acceptances carry proper authority, scope, and expiration dates?**
- [ ] **Are monitoring signals, reassessment schedules, and escalation paths established for changing conditions?**
- [ ] **Can I trace from objective → risk → requirement → security control → test/audit → remediation → residual decision?**

Only when these questions have verifiable answers and evidence does the risk owner truly contribute to a **continuous security assurance** program, rather than being just a name on a risk spreadsheet.
