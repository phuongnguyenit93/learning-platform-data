# Accepting residual risk

Residual risk acceptance is an informed and properly authorized decision to continue operations while retaining a remaining level of risk after existing controls have been considered. This decision confirms that accountable parties understand the scenario, potential consequences, residual risk level, limits, and monitoring conditions, and agree to retain the risk within permitted bounds.

Accepting residual risk does not mean the risk has vanished, controls are flawless, or the organization is exempt from liability if an incident occurs. It is a deliberate risk treatment option grounded in evidence, risk appetite, applicable obligations, risk capacity, and authority. The decision must clearly specify who accepts, which risk is accepted, within what scope, until when, and what triggers will require review.

Within the **`SECURITY_GOVERNANCE_RISK`** module, accepting residual risk links risk identification, assessment, and treatment outcomes with governance accountability. Enterprises must record decisions so risk owners can track them, the CISO and GRC function can oversee them, executives understand retained exposure, and auditors can trace approval grounds.

## 1. What is residual risk?

Residual risk is the level of risk that still exists after considering controls and treatment measures currently in effect. No system is guaranteed to eliminate every possibility of an incident. Controls can reduce likelihood, limit impact, or improve detection and recovery, yet gaps, human errors, dependencies, and uncertainties may remain.

For example, a customer management system has deployed multi-factor authentication, role-based access control, logging, and login monitoring. These measures reduce account takeover threats and help detect anomalous activity. However, risk may still remain due to sophisticated phishing techniques, excepted privileged accounts, misconfigurations, or slow response.

### 1.1. Distinguishing risk states

| Concept | Meaning | Example |
|---|---|---|
| Inherent risk | Risk before considering controls | Accounts with access to customer data could be compromised |
| Current risk | Risk in the current operating state, accounting for active controls | System has MFA and monitoring, yet some accounts remain exceptions |
| Residual risk | Risk remaining after considering current controls and measures | Accounts could be compromised via phishing or weak recovery workflows |
| Target residual risk | Expected risk level after completing the treatment plan | After removing exceptions and deploying phishing-resistant auth, risk is expected to decrease |

The terms current risk and residual risk may be defined differently across methodologies. Enterprises must mandate consistent usage. The key point is never treating target risk as an achieved result before measures are deployed and verified.

### 1.2. Why does residual risk remain?

Risk may remain because:

- some threats cannot be completely eliminated;
- controls reduce probability or impact rather than eradicating them;
- technology, people, and processes always carry error potential;
- data or understanding of scenarios is incomplete;
- cost, time, or technical constraints limit control depth;
- treatment measures introduce new risks or new dependencies;
- certain activities must continue to achieve business objectives;
- controls may degrade over time or fail to operate in every situation.

Residual risk must therefore be identified, assessed, assigned an owner, and monitored. It is not an automatic sign that the information security program has failed.

## 2. Accepting residual risk is a treatment decision

After assessing risk, organizations typically consider the options:

| Option | Action | When appropriate |
|---|---|---|
| Avoid | Stop or alter the activity creating the risk | Activity is no longer needed or risk cannot be brought to an acceptable level |
| Mitigate | Add or improve controls to reduce likelihood or impact | Feasible measures exist that reduce risk |
| Share / Transfer | Shift part of loss or responsibility by agreement to another party | Insurance, contracts, or external services fit |
| Accept | Sustain activity and monitor residual risk within permitted limits | Risk is understood, within authority scope, and monitorable |

An acceptance decision does not mean doing nothing. The organization can still maintain existing controls, apply compensating measures, impose operating conditions, track metrics, and prepare response plans.

### 2.1. Acceptance differs from ignoring risk

| Controlled acceptance of residual risk | Ignoring risk |
|---|---|
| Has assessed scenario and risk level | Lacks specific assessment or description |
| Has rationale, assumptions, and evidence | Relies on intuition or assumes incidents will not happen |
| Approver holds proper authority | Unclear who is accountable |
| Has scope, duration, and conditions | Lacks limits or review date |
| Has owner and monitoring metrics | No assigned monitor |
| Has documented file and decision rationale | Only verbal discussions or informal notes |
| Has reassessment triggers | Decision persists despite context changes |

An organization can prove an acceptance decision is responsible only when the elements above are documented and maintained.

## 3. Preconditions for accepting residual risk

Not every residual risk can be accepted. Before submitting for approval, the owner must verify the following conditions.

### 3.1. Risk is fully described and assessed

Records must identify:

- affected assets, services, data, and objectives;
- causes, events, and potential consequences;
- threats, vulnerabilities, exposure, and dependencies;
- likelihood and impact per approved methodology;
- existing controls and evidence of design, deployment, and operation;
- residual risk level and assessment confidence;
- assumptions, missing data, and material uncertainties.

If affected assets, owner, or potential consequences remain unknown, the approver lacks sufficient basis to accept.

### 3.2. Reasonable treatment options have been considered

The owner must state alternatives considered and reasons for non-selection. Options include further mitigation, redesign, scope limitation, alternative services, sharing part of the risk, or stopping the activity.

Acceptance rationales may include treatment costs disproportionate to risk reduction, no feasible measure within timeframe, operational necessity to meet objectives, or risk already reduced within appetite. However, “no budget” or “no staff to implement” alone is insufficient to prove acceptance is reasonable.

### 3.3. Residual risk lies within permitted limits

Residual risk level must be compared against:

- risk appetite for that risk category;
- approved risk tolerance and risk limits;
- organizational risk capacity;
- criticality of assets and services;
- contractual limits, obligations, and mandatory requirements;
- risk acceptance authority matrix.

If residual risk exceeds appetite or limits, the owner must not treat it as acceptable independently. Continue treatment or escalate per policy. Some organizations allow governance levels to review exceptions where laws and obligations permit; such exceptions require separate records, rationale, and specific conditions.

### 3.4. No violation of mandatory obligations

Risk acceptance creates no exemptions from laws, regulations, regulatory orders, or contractual obligations. If a control is mandatory, the organization must comply or resolve via valid legal/compliance mechanisms. Internal approvers cannot legitimize non-compliance merely by signing a risk acceptance form.

When applicable obligations are unclear, obtain legal or compliance input before deciding. Never treat silence or lack of response as confirmation that no obligation exists.

### 3.5. Owner, conditions, and monitoring plan exist

Identify who monitors the risk, warning metrics, reporting frequency, escalation conditions, and review date. If risk shifts rapidly, continuous or event-driven monitoring is needed rather than annual review alone.

### 3.6. Approver holds proper authority

The authorized party must be determined by risk type, risk level, impact scope, and delegation matrix. Risk owners may propose and remain accountable for monitoring, yet do not inherently hold authority to accept every risk level.

## 4. Linking residual risk to appetite, tolerance, and capacity

Risk appetite expresses the type and level of risk an enterprise is willing to accept in pursuit of objectives. Tolerance and limits concretize fluctuation ranges and action thresholds; capacity is the maximum risk an organization can bear before threatening objectives or survival.

| Comparison level | Handling direction |
|---|---|
| Residual risk within appetite and control conditions met | May submit for acceptance per authority, with monitoring |
| Residual risk within appetite yet trending upward or near limit | Consider conditional acceptance, heighten monitoring, and prepare treatment |
| Residual risk exceeds tolerance or limit | Requires escalation and treatment plan; no automatic acceptance at operational level |
| Residual risk exceeds appetite | Normally must mitigate, avoid, or escalate to authorized governance level if mechanism allows |
| Residual risk threatens capacity or vital objectives | Requires senior decision, emergency plan, or halting operations |
| Risk involves unmet mandatory obligations | Handle per obligation; internal acceptance does not replace compliance |

A single risk score is insufficient for deciding. Severe consequences, trends, assessment confidence, risk concentration, and related obligations must also be examined.

### 4.1. Do not confuse appetite with approving a specific risk

Appetite is an overarching governance stance. Accepting residual risk is a specific decision on a scenario, asset, service, and duration. A category having medium appetite does not mean every risk in that category is automatically accepted.

For example, an enterprise may accept medium risk for technology testing in an isolated environment. This does not automatically permit accepting medium risk when testing with live customer data or connecting to payment systems.

## 5. Authority to accept residual risk

Authority must match impact severity and scope. A reference structure:

| Level | Typical role | Decision scope |
|---|---|---|
| Process / system owner | Unit head or service owner | Proposes, confirms context, and accepts within delegated limits |
| Executive management / risk committee | CEO, COO, CIO, CISO, or mandated committee | Reviews material, cross-unit, or above-operational-limit risks within delegated authority |
| Board of Directors / Board committee | Charter governance body | Oversees and decides matters within enterprise-level authority |

This is an example only. Enterprises must rely on charters, risk governance policies, delegation matrices, and internal rules to determine actual approvers.

### 5.1. Delegation principles

- Approvers must hold authority over affected objectives and resources.
- Approval level rises with risk level, appetite breach degree, and impact scope.
- Cross-unit risks require consulting relevant owners.
- Proposers should not self-approve where policy mandates segregation of duties.
- CISO/GRC advises, checks methodology, and monitors; does not inherently accept business risk on behalf of business owners.
- Legal/compliance confirms obligations and related limits.
- Internal audit maintains independence and does not replace management decision-makers.

### 5.2. Reference RACI responsibility matrix

RACI comprises R (Responsible), A (Accountable), C (Consulted), and I (Informed).

| Activity | Risk owner | CISO/GRC | Legal/Compliance | Approver | Control owner |
|---|---|---|---|---|---|
| Describe scenario and scope | A/R | C | C | I | C |
| Verify controls and evidence | A | C | I | I | R |
| Assess residual risk | A/R | C | C | I | C |
| Propose acceptance | A/R | C | C | I | C |
| Check obligations and authority | C | C | R | A | I |
| Approve acceptance | R | C | C | A | I |
| Monitor and report | A | C/R | I | I | R |
| Review or revoke acceptance | A/R | C | C | A | C |

Each activity requires a clear A role. The matrix must be tailored to actual organizational structure and does not replace the formal authority matrix.

## 6. Forms of residual risk acceptance

Enterprises may classify decisions to simplify management and oversight. The forms below represent practical organization rather than mandatory terminology across every framework.

### 6.1. Acceptance in routine operations

Applies when residual risk is understood, within appetite, appropriate controls are operating, and retaining the risk is part of approved operations. Decisions still require an owner and review schedule.

### 6.2. Conditional acceptance

Approvers agree to retain risk provided specific conditions are met, such as restricting scope, increasing monitoring, completing a compensating control, or maintaining recovery plans. Conditions require owners, deadlines, and evidence.

### 6.3. Time-bound acceptance

Applies when operations must continue for a defined interval, e.g., awaiting system upgrades or vendor replacement. Decisions must carry a mandatory expiration date or review date. Expiration does not mean automatic renewal.

### 6.4. Temporary acceptance during treatment

Covers cases where residual risk is retained while approved treatment is being implemented. Requires a treatment plan, progress milestones, compensating measures, owners, and escalation if milestones slip.

### 6.5. Long-term acceptance

Appropriate only with sustainable rationale, risk within permitted bounds, and enduring monitoring mechanisms. Requires periodic review since technology, threats, obligations, and appetite can change.

Do not create “indefinite acceptance” decisions lacking review triggers. If the organization chooses not to set an expiration date, clear evaluation cadences and revocation conditions are still required.

## 7. Residual risk acceptance process

A workflow may comprise nine steps:

~~~mermaid
flowchart TD
    A[Identify residual risk] --> B[Verify evidence and controls]
    B --> C[Compare appetite, limit, and obligations]
    C --> D[Review treatment options]
    D --> E[Prepare acceptance proposal record]
    E --> F[GRC, legal, and stakeholder review]
    F --> G{Proper authority and conditions met?}
    G -- No --> H[Supplement info or escalate]
    H --> F
    G -- Yes --> I[Approve with conditions/duration]
    I --> J[Register and monitor]
    J --> K{Trigger or review due?}
    K -- Yes --> A
    K -- No --> J
~~~

### Step 1. Identify residual risk

The risk owner confirms the scenario, assets, scope, likelihood, impact, existing controls, and residual risk level. Clearly distinguish current risk from target risk post-treatment.

### Step 2. Verify evidence and control effectiveness

Confirm controls are deployed and operating. Review test results, logs, review files, exceptions, and audit findings. Do not accept based on controls existing only on paper.

### Step 3. Compare with appetite, limits, and obligations

Measure residual risk against appetite, tolerance, limits, capacity, and obligations. If exceeding thresholds, identify escalation paths and risk-reduction options. Verify no mandatory requirements remain unmet.

### Step 4. Consider treatment options

Evaluate feasibility of further mitigation, avoidance, sharing, or operational changes. Document costs, benefits, duration, feasibility, and secondary risks. If proposing acceptance, explain why this option fits the current context.

### Step 5. Draft proposal record

Record Risk ID, scenario, residual risk level, basis, rationale for acceptance, scope, conditions, duration, owner, monitoring metrics, and proposed approval level.

### Step 6. Cross-functional review

CISO/GRC checks methodology and controls; legal/compliance clarifies obligations; service owners confirm impact; dependent units are consulted as needed. Document differing opinions and unresolved issues.

### Step 7. Approve with proper authority

The authorized party reviews information, questions alternatives, and decides to accept, reject, or request additions. Approvals must explicitly reflect conditions and duration, not merely a signature at the bottom of a form.

### Step 8. Register and monitor

Enter the decision into the risk register or GRC system. Assign owner, set metrics, reporting cadence, warning thresholds, and review date. Notify parties responsible for fulfilling conditions.

### Step 9. Review, renew, modify, or revoke

Upon the review date or trigger occurrence, reassess residual risk and control effectiveness. Decisions to continue, renew, add treatment, or revoke acceptance must be documented under proper authority.

## 8. Residual risk acceptance record

The record proves the decision was informed and properly authorized. At minimum, a record should contain:

| Information field | Required content |
|---|---|
| Decision ID | Unique identifier linked to risk register and treatment record |
| Risk ID | Identifier of accepted scenario |
| Assets and scope | Systems, data, services, units, environments, and third parties |
| Scenario | Causes, event, and consequences |
| Assessment | Inherent/current/residual risk, likelihood, impact, and confidence |
| Controls | Existing controls, effectiveness, evidence, and exceptions |
| Appetite and obligations | Related thresholds, limits, and mandatory requirements |
| Alternative options | Treatments considered and selection rationale |
| Acceptance rationale | Business, technical, operational, and resource basis |
| Decision scope | What is accepted and what lies out of scope |
| Conditions | Compensating measures, operational limits, and mandatory actions |
| Duration | Approval date, effective date, expiration date, or review date |
| Accountability | Risk owner, control owner, monitor, and approver |
| Monitoring | Metrics, warning thresholds, reporting frequency, and escalation |
| Approval | Decision, approver, title, and authority basis |
| History | Modifications, renewals, reviews, incidents, and revocations |

### 8.1. Acceptance proposal template

~~~text
Decision ID:
Risk ID:
Proposal date:
Unit/service:
Risk owner:

1. Risk scenario:
2. Assets and scope:
3. Likelihood and impact:
4. Current residual risk:
5. Control evidence:
6. Relevant appetite / tolerance / limit:
7. Applicable legal/contractual obligations:
8. Treatment options considered:
9. Rationale for proposing acceptance:
10. Conditions and compensating measures:
11. Acceptance scope and limits:
12. Duration / review date:
13. Monitoring metrics and thresholds:
14. Escalation / revocation triggers:
15. Monitoring owner:
16. CISO/GRC input:
17. Legal/compliance input:
18. Proposed approval level:
19. Decision and approval conditions:
20. Review history:
~~~

### 8.2. Approval evidence

Evidence may include meeting minutes, GRC system decision logs, electronic signatures, approval tickets, assessment files, and consultation opinions. Ensure evidence identifies the exact person, file version, scope, and timestamp of decision.

An “approved” email is insufficient if it cannot identify the sender’s authority, the exact content agreed to, and applicable conditions. If electronic approval is used, retain logs linked to the exact approved record version.

## 9. Conditional and time-bound acceptance

Conditional acceptance helps when the organization must sustain operations while constraining risk. Conditions must be verifiable.

Examples:

- permit only a specific user group or environment;
- maintain strong authentication and periodic access reviews;
- prohibit processing sensitive data categories until assessment finishes;
- add monitoring and alerting while awaiting upgrades;
- maintain backups and test recovery;
- complete a compensating measure before a specific date;
- cap transaction counts, access levels, or operating hours;
- notify immediately upon signs of threshold breach.

Each condition must define:

1. content and completion criteria;
2. accountable owner;
3. due date;
4. evidence to submit;
5. verifier;
6. consequences if unmet.

If conditions are not met on time, the decision may require escalation, authorized renewal, supplemental treatment, or stopping the related activity.

### 9.1. Expiration does not auto-renew

When expiration arrives, the decision must be reviewed. If no new decision exists, apply pre-defined rules such as halting the exception, escalating, or requiring interim measures. Do not allow systems to default to continued acceptance merely because no one updated a form.

Renewal requires reassessment, new evidence, rationale for continuation, and approval under proper authority. Repeated renewals must be examined as a signal of flaws in the treatment plan or resourcing.

## 10. Monitoring residual risk after acceptance

Acceptance holds valid only under reviewed conditions. When exposure, threats, controls, or context shift, residual risk can exceed thresholds. Monitoring is therefore a mandatory part of the decision.

### 10.1. Monitoring metrics

Metrics depend on the scenario, yet may include:

- count of events, alerts, and near misses;
- exposure level and affected asset count;
- control coverage or effectiveness rates;
- number of exceptions and duration active;
- detection, response, and recovery times;
- overdue treatment actions;
- trends in likelihood, impact, and residual risk;
- counts approaching appetite, tolerance, or limits;
- changes in vendors, configurations, privileges, and dependencies.

Do not track only past incidents. Leading indicators such as overdue vulnerabilities, unreviewed access privileges, or degraded controls can signal rising risk before losses occur.

### 10.2. Reassessment triggers

Review acceptance decisions when:

- a related incident or near miss occurs;
- new threats alter likelihood;
- assets, data, services, or user scope change;
- controls fail, degrade, expire, or fail testing;
- critical vulnerabilities or new exploitation evidence emerge;
- vendors, contracts, or dependencies change;
- legal or contractual obligations change;
- appetite, tolerance, or limits are adjusted;
- approval conditions go unfulfilled;
- review cycle or expiration date arrives.

### 10.3. Post-review outcomes

Following review, the organization may:

- continue acceptance within approved scope and duration;
- renew conditionally after reassessment and re-approval;
- require adding or strengthening controls;
- shift to avoidance, mitigation, or sharing;
- revoke acceptance and halt related operations;
- escalate when residual risk exceeds limits.

All changes must be logged in the record and risk register. Do not alter risk scores or expiration dates without preserving history.

## 11. Accepting residual risk and policy exceptions

Accepting residual risk and approving policy exceptions are related yet distinct.

| Aspect | Accepting residual risk | Policy exception |
|---|---|---|
| Focus | Accepting the remaining risk level | Permitting a specific case not to meet a particular policy requirement within allowed scope |
| Basis | Assessment of scenario, controls, appetite, and authority | Policy clauses, exception rationale, and approval workflow |
| Output | Decision accepting a residual risk | Exception decision with scope, conditions, and duration |
| Relationship | May form part of the basis for an exception | May create or sustain residual risk |

A policy exception may create residual risk requiring assessment and acceptance. Conversely, residual risk can exist even when complying with every policy requirement, because controls cannot remove all risk.

Exception approval does not automatically replace a residual risk acceptance decision if process requires both. Clarify who approves each decision type and how records link together.

## 12. Accepting residual risk in third-party environments

When services or data depend on vendors, enterprises must understand residual risk within both their own scope and third-party scope.

Questions to examine:

- what data the vendor processes and where;
- who holds access and how privileges are controlled;
- whether the vendor relies on subcontractors or other platforms;
- whether assurance reports cover the exact service and timeframe;
- how response, notification, and remediation responsibilities are divided;
- whether the enterprise holds audit rights and receives evidence;
- whether backup, data portability, and service exit plans exist;
- whether concentration risk affects multiple critical services.

Contracts or insurance may share part of financial consequences yet do not eliminate the enterprise’s responsibility for data, customers, and applicable obligations. Authorized parties must clearly understand what is transferred and what remains with the organization.

## 13. Example: accepting residual risk of a customer management system

An enterprise operates a customer management system with MFA, role-based access, encryption, logging, and login monitoring deployed. Some support staff and vendors still require remote access to handle after-hours requests.

### 13.1. Scenario and risk level

Scenario: over the next 12 months, support accounts could be compromised via phishing or abused account recovery workflows, leading to customer data access.

The assessment team confirms:

- MFA is deployed for most accounts, yet several technical exceptions remain;
- access is restricted by role, yet privileged support accounts exist;
- logs are collected with anomalous login alerts;
- vendors hold access under contract requiring periodic review;
- customer data carries material privacy and reputational impact.

Residual risk is rated medium on the internal scale, with medium confidence because some vendor account evidence is outdated. This rating is illustrative only; real results must rely on enterprise methodology and data.

### 13.2. Options considered

| Option | Pros | Cons / costs |
|---|---|---|
| Immediately replace entire access mechanism | Eliminates current exceptions and raises protection | Requires integration and testing time; may disrupt after-hours support |
| Maintain status quo and accept | Causes no migration disruption | Keeps exceptions and remote access risk unchanged |
| Conditional short-term acceptance | Sustains service while restricting privileges and heightening monitoring | Requires monitoring owner, conditions, and explicit duration |

### 13.3. Decision

The enterprise selects conditional acceptance for 60 days, subject to:

- restricting vendor accounts to approved individuals and timeframes;
- reviewing privileged access weekly;
- heightening session monitoring and anomalous login alerting;
- verifying MFA for all in-scope accounts;
- completing the exception elimination plan before expiration;
- reporting immediately upon anomalous access signs or breached conditions.

The system owner is accountable for tracking; CISO/GRC reviews evidence; the authorized party per the approval matrix decides acceptance. The record documents residual risk, scope, conditions, 60-day duration, and review date.

### 13.4. Review after 60 days

If all conditions are met and new controls verified, the team reassesses residual risk and submits the subsequent decision. If exceptions persist or evidence is insufficient, escalate, add treatment, or halt related access. Do not auto-renew merely because the service operated normally.

## 14. Example: accepting disruption risk of a low-criticality service

An internal reporting tool may suffer several hours of downtime during vendor maintenance. Impact analysis shows teams can use a manual fallback workflow, no data is lost, and no external service commitments are affected.

The enterprise may accept residual risk if:

- risk level sits within approved appetite;
- fallback procedures are tested;
- users know how to switch to manual workflows;
- downtime and user scope are bounded;
- an owner tracks maintenance notices and incidents;
- the decision is reviewed if the tool becomes critical or new dependencies emerge.

This example shows acceptance depends on context and criticality, not merely technology type.

## 15. Reporting accepted residual risk

Executive reporting must convey both risk level and decision status. A summary table may include:

| Field | Reported content |
|---|---|
| Risk ID | Identifier and record link |
| Risk category | Cybersecurity, data, third-party, availability, compliance... |
| Asset / service | Affected scope |
| Residual risk | Level and trend |
| Appetite / limit | Status within or outside thresholds |
| Acceptance status | Proposed, approved, expiring soon, overdue, revoked |
| Risk owner | Accountable person |
| Approver | Approved level |
| Conditions | Actions and compensating measures |
| Duration | Expiration date or review date |
| Metrics | Trends and alerts |
| Required decision | Renewal, treatment, escalation, or shutdown |

Do not report only the count of accepted risks. Analyze materiality, age, conditional rate, overdue count, and appetite breach trends.

## 16. Common mistakes

- **Confusing acceptance with non-treatment:** lacking analysis, owner, or monitoring. Requires clear records and conditions.
- **Accepting inherent risk instead of residual risk:** ignoring active controls or failing to verify effectiveness. Assess residual risk based on evidence.
- **Failing to compare with appetite:** accepting out-of-bounds levels at an unauthorized tier. Escalate per matrix.
- **Treating a signature as sufficient:** lacking scope, rationale, duration, or conditions. Require full records and approval evidence.
- **Open-ended acceptance:** failing to review despite context shifts. Set expiration dates or triggers and review cycles.
- **Using lack of budget as sole rationale:** failing to evaluate alternatives or mandatory obligations. Analyze treatment and obligations.
- **Treating insurance/outsourcing as eliminating risk:** ignoring remaining consequences and enterprise accountability. Assess risk remaining post-transfer.
- **Using acceptance to waive obligations:** internal approval does not replace legal or contractual rules. Check with legal/compliance.
- **Failing to assign a monitor:** decisions lack operational ownership. Designate risk owner and control owner.
- **Automatic renewal:** expired records remain effective because nobody acts. Use reminder workflows and escalation.
- **Failing to revoke when conditions change:** risk rises while old decisions remain relied upon. Establish triggers and revocation mechanisms.
- **Making the CISO bear all acceptance accountability:** decoupling decisions from business owners. Separate advisory roles from decision authority.

## 17. Pre-acceptance checklist for residual risk

Before signing a decision, proposers, reviewers, and approvers can check:

1. Are the scenario, assets, scope, and consequences clearly described?
2. Is residual risk assessed based on evidenced controls?
3. Are likelihood, impact, and confidence recorded?
4. Does the risk fall within appetite, tolerance, and limits?
5. Are there unmet legal, contractual, or mandatory control obligations?
6. Have avoidance, mitigation, sharing, and acceptance options been weighed?
7. Is the acceptance rationale evidence-based and aligned with objectives?
8. Does the approver hold proper authority?
9. Are scope, conditions, duration, and compensating measures clear?
10. Have risk owner and control owner been assigned?
11. Are metrics, monitoring cadence, and escalation thresholds defined?
12. Do triggers exist for review, renewal, change, or revocation?
13. Are records and approval evidence traceable?

If a material condition is unmet, supplement info, treat, or escalate before deciding.

## Conclusion

Accepting residual risk is an informed decision to sustain a level of remaining risk within permitted bounds. Decisions must rely on evidenced assessment, comparison against appetite and limits, verification of obligations, evaluation of alternatives, and approval by proper authority. Records must specify scope, rationale, conditions, duration, owners, and monitoring methods. When context, controls, or exposure shift, organizations must review, renew, add treatment, or revoke decisions so residual risk stays actively governed.
