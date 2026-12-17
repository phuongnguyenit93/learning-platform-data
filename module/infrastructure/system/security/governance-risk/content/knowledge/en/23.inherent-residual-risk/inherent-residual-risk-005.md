# Gap Between Target and Actual

When an organization selects measures to treat an information security risk, the plan typically states the desired risk level after those measures are deployed. For example, after applying multi-factor authentication, access reviews, and privileged account monitoring, the organization expects account takeover risk to drop to a medium level. However, post-deployment checks may show that many accounts remain uncovered, exceptions have expired, or alerts are not handled within SLA. The actual risk level may therefore remain higher than the target.

**The gap between target and actual** is the difference between the target residual risk level the organization aims to achieve after treatment and the residual risk level determined from actual control status, evidence, and operating context. Gap analysis helps the organization know whether measures produced the expected outcome, where shortfalls lie, and what corrective decisions are needed.

In information security risk governance, inherent risk, target residual risk, and actual residual risk must be clearly distinguished. The goal is to turn treatment expectations into verifiable criteria, then compare them against operational evidence. This supports decisions on resources, deadlines, additional measures, risk acceptance, and reporting to authorized leadership.

## 1. What Are Target and Actual in Risk Governance?

### Target Residual Risk

**Target residual risk** is the remaining risk level the organization expects or aims to achieve after completing selected treatment measures and when those measures operate as designed. The target level must reflect desired outcomes, risk appetite, applicable obligations, and feasibility.

Target residual risk must be tied to a specific scenario and assumed conditions. For example: "After deploying MFA for all privileged accounts, revoking unneeded accounts, and checking alerts daily, unauthorized access risk is expected to decrease to medium." This target requires clear coverage, effectiveness, and assessment-timing criteria.

### Actual Residual Risk

**Actual residual risk** is the remaining risk level assessed at the time of review, based on controls actually deployed, coverage scope, inspection results, and operating evidence. This level reflects the current state of the scenario, including known exceptions, deviations, incidents, and context changes.

Actual residual risk cannot rely solely on whether a project is marked complete or a tool has been installed. It must be verified whether controls operate in the relevant environment and scope, are sustained, and reduce likelihood or impact as expected.

### Inherent Risk

**Inherent risk** is the risk level of the scenario before accounting for the effectiveness of controls. It serves as the reference baseline to understand initial exposure. When analyzing a target–actual gap, inherent risk helps explain the risk reduction the organization expects to achieve after treatment.

| Metric | Meaning | Primary basis |
|---|---|---|
| Inherent risk | Risk before considering control effectiveness | Context, assets, scenario, pre-control likelihood and impact |
| Target residual risk | Desired remaining risk level after treatment | Treatment plan, target controls, risk appetite, and assumptions |
| Actual residual risk | Current remaining risk level | Deployed controls, effectiveness checks, operational data, and current context |

## 2. What Does the Target–Actual Gap Show?

The gap shows how far the current outcome deviates from the desired outcome. If actual residual risk is higher than target residual risk, the organization has not met its risk reduction goal. If actual is lower than target, the current outcome is better than the target, yet it is still necessary to verify that the assessment method and comparison scope are consistent.

With a scale where higher values represent higher risk, the difference can be expressed as:

\[
\text{Risk Gap} = R_{actual} - R_{target}
\]

- **Risk Gap > 0:** actual exceeds target; a shortfall exists relative to the objective.
- **Risk Gap = 0:** actual equals target under the measurement method used.
- **Risk Gap < 0:** actual is below target; results outperform the target on that scale.

This is a simplified representation. Not every risk scale supports mathematically meaningful score subtraction. For qualitative scales or ordinal matrices, compare classification levels, matrix positions, and likelihood/impact dimensions rather than interpreting the difference as an exact quantity of risk.

### Target Is Not Synonymous with Risk Appetite

Risk appetite describes the amount and type of risk an organization is willing to accept in pursuit of objectives. Target residual risk is the expected outcome of a specific treatment plan. The target typically needs to sit within acceptable limits, but the two concepts are not identical.

For example, appetite may allow medium risk for an internal support system. A control plan sets a target to reduce risk to low. If actual remains at medium, the organization may be within appetite yet still fall short of its committed control target. Conversely, actual exceeding appetite requires treatment or escalation even if the initial target was also set high.

## 3. Conditions for Fairly Comparing Target and Actual

Before concluding a gap exists, ensure both values are determined on the same basis. Comparing two numbers produced from different scopes or methods can lead to wrong decisions.

Conditions to align:

1. **Same risk scenario:** causes, events, and impacts must correspond.
2. **Same assets and scope:** systems, data, users, locations, and dependencies considered must match or have explicit adjustments.
3. **Same time horizon:** e.g., assessed for the next 12 months or for a specific operating cycle.
4. **Same likelihood and impact criteria:** use the same scales, definitions, and thresholds.
5. **Same aggregation method:** same matrix, weights, formulas, or quantitative model.
6. **Same control treatment rules:** clearly state which controls the target assumes are operating and what evidence actual has.
7. **Same units and data sources:** if using currency, frequency, or technical metrics, use identical units and conversion rules.
8. **Documented assumptions:** state conditions regarding vendors, personnel, configurations, resources, and changes that could affect results.

If scope has changed, do not force both levels into a direct comparison. Update the scenario or establish a new baseline while retaining history to explain why the target or actual changed.

## 4. Establishing Verifiable Target Residual Risk

A target is useful only when it describes outcomes and achievable conditions. A goal like "reduce risk to low" is usually not clear enough to verify.

The target should state:

- Risk scenario and scope being treated.
- Desired residual risk level on the approved scale.
- Controls or actions that must be completed.
- Coverage scope and effectiveness criteria for each control.
- Expected date to achieve the target.
- Assumptions, dependencies, and prerequisites to reach the target.
- Accountable person and authority approving the target.
- Measurement methods and required evidence to confirm results.

### Example Target Criteria

Instead of writing "privileged account risk at low level," describe:

> Target residual risk: risk of unauthorized access to critical systems at medium or low level per approved matrix once 100% of in-scope privileged accounts are protected by MFA, unneeded accounts are revoked, permissions are reviewed on schedule, and anomalous login alerts are handled within SLA. Exceptions must have an owner, compensating measures, an expiration date, and approval per authority.

This description links the desired risk level to verifiable control conditions. If coverage criteria are not met, the organization must not automatically record the target as achieved.

## 5. Determining Actual Residual Risk with Evidence

Actual residual risk must reflect the real state of controls. The assessment should examine at least three layers:

### Control Design

Is the control designed to address the true cause or impact of the scenario? For example, does MFA cover high-risk account types, or only regular employees?

### Implementation and Coverage

Has the control been deployed across all required scope? Are legacy systems, service accounts, emergency accounts, contractors, or test environments omitted?

### Operating Effectiveness

Does the control operate consistently over time? Is it monitored, reviewed, maintained, and are exceptions handled? Does evidence show the control achieves expected results?

| Evidence type | Examples | What to verify |
|---|---|---|
| Configuration | MFA policy reports, permission configs, storage settings | Configs apply to proper scope and production environment |
| Coverage | Lists of in-scope accounts, systems, devices, or data | Are any assets or subjects omitted? |
| Operation | Logs, alerts, review results, handling records | Control operates at required frequency and deviations are handled |
| Testing | Login test results, recovery checks, config testing | Results prove to what extent control objectives are met |
| Incidents | Incidents, near misses, errors, and audit findings | Are there events showing assumptions or effectiveness are wrong? |
| Exceptions | Exception lists, approvals, and compensating measures | Are exceptions valid, owned, and time-bound? |

If evidence is missing or unreliable, actual residual risk must reflect that uncertainty. Do not automatically rate risk low simply because no incident data exists.

## 6. Common Causes Creating a Target–Actual Gap

A gap can arise from multiple causes. Look for root causes rather than merely recording "project delayed."

### Measures Not Fully Deployed

Some controls are not yet configured, not deployed across all systems, or have incomplete testing. For example, MFA is enabled for primary admins, yet service accounts and emergency accounts remain unaddressed.

### Control Scope Does Not Cover the Scenario

Design may address only part of the causes or one asset group. For instance, monitoring collects application logs without identity provider logs, making anomalous behavior detection weaker than expected.

### Controls Deployed but Operating Ineffectively

Logs are not reviewed, alerts have no handlers, permissions are not reviewed, or backups are untested. Having a tool does not equate to actual control capability.

### Incorrect Plan Assumptions

The target may assume a vendor supports a feature, budget is approved, staff have skills, or legacy systems can be upgraded. When assumptions fail, actual results diverge from the plan.

### Unmanaged Resources and Dependencies

Lack of budget, staff, change windows, approvals, or vendor dependencies delays rollout. Dependencies need their own owners and checkpoints.

### Changing Risk Context

Increased user counts, more sensitive data, new system connections, new attack techniques, or vendor service changes can raise actual residual risk even if initial controls are maintained.

### Unrealistic Target or Flawed Measurement

The target may be overly ambitious, mismatched with resources, or lack measurement criteria. Or target and actual may use different scales, scopes, or assumptions, causing a miscalculated gap.

## 7. Gap Analysis Method

A structured analysis determines discrepancy magnitude, origin, and needed decisions.

### Step 1: Confirm the Baseline

Confirm scenario, scope, timeframe, target, and measurement method. If the baseline changed, document the version and rationale.

### Step 2: Gather Actual State

Collect evidence on design, deployment, coverage, and operating effectiveness of controls. Update changes and new events since setting the target.

### Step 3: Re-Assess Residual Risk

Assess likelihood and impact based on actual conditions. Clearly separate operating controls, in-progress controls, missing controls, and exceptions.

### Step 4: Compare with Target

Place actual alongside target across each dimension, not just the overall score. Identify which dimension exceeds target: likelihood, impact, scope, detection time, recovery capability, or control coverage.

### Step 5: Analyze Root Causes

Classify causes under design, implementation, operation, resources, dependencies, assumptions, data, or context shifts. Identify root causes and check if related risks are affected.

### Step 6: Identify Options and Decisions

Propose additional measures, design changes, resource adjustments, interim measures, justified target revisions, or risk acceptance per proper authority. Never adjust the target simply to make actual appear compliant.

### Step 7: Assign Actions and Track

Each action needs an owner, deliverable, deadline, completion criteria, evidence, and reporting method. Define when to re-assess actual and escalation conditions.

## 8. Measuring the Gap with Scores and Metrics

### Qualitative Matrix Comparison

With qualitative scales, classification levels can be compared directly if definitions and scope are consistent.

| Dimension | Target | Actual | Assessment |
|---|---|---|---|
| Likelihood | 2 – Unlikely | 3 – Possible | Occurrence likelihood higher than target |
| Impact | 3 – Moderate | 4 – High | Potential impact larger than expected |
| Overall level | Medium | High | Target not met; root cause analysis needed |

### Semi-Quantitative Score Comparison

If the organization uses numerical scales, it can express:

\[
G = R_{actual} - R_{target}
\]

Illustrative example: target = 6 points and actual = 12 points, so G = 6 points. The result shows actual exceeds target under the chosen scoring method. However, if scores come from an ordinal likelihood × impact matrix, a "6-point difference" does not mean risk doubled or increased by an exact absolute amount. Examine individual dimensions and classification levels.

### Control Metric Comparison

For controls with operational criteria, specific gaps can be measured:

| Metric | Target | Actual | Gap |
|---|---:|---:|---:|
| Privileged accounts protected by MFA | 100% | 92% | 8 percentage points short |
| Unneeded accounts revoked | 100% | 96% | 4 percentage points short |
| Critical alerts handled within SLA | 95% | 80% | 15 percentage points short |
| Critical systems with passing recovery tests | 100% | 75% | 25 percentage points short |

These metrics do not replace risk assessment by themselves, yet explain why actual residual risk has not met the target. Verify denominators, measurement periods, exceptions, and data quality before concluding.

## 9. Example: Target–Actual Gap for Privileged Account Risk

An organization assesses the risk of privileged account takeover leading to unauthorized access to a system containing customer data. Inherent risk is rated high. The treatment plan includes deploying MFA, reviewing permissions, revoking unneeded accounts, and monitoring anomalous logins.

### Approved Target

Post-treatment, the organization sets target residual risk at medium under these conditions:

- MFA applies to all in-scope privileged accounts.
- Unneeded accounts are revoked.
- Permissions are periodically reviewed by owners.
- Anomalous login alerts are assigned and handled within SLA.
- Exceptions have approval, compensating measures, and expiration dates.

### Actual After Inspection

Inspection results show:

| Component | Target | Actual | Finding |
|---|---|---|---|
| MFA | 100% of privileged accounts | 92% | Several service accounts not yet addressed |
| Access revocation | 100% of unneeded accounts | 96% | Former contractor accounts awaiting owner confirmation |
| Access review | Completed per cycle | 88% completed on time | Two systems lack owner sign-off |
| Alert handling | 95% within SLA | 80% within SLA | Insufficient on-call staff and misclassified alerts |

Because key conditions are unmet, actual residual risk is assessed as high under the illustrative method, exceeding the medium target.

### Root Cause Analysis and Actions

| Root cause | Action | Suggested owner | Closure evidence |
|---|---|---|---|
| Service accounts do not support standard MFA | Design alternative authentication or restrict permissions and access flows | IAM Owner | Configuration, tests, and covered account list |
| Former contractor accounts lack owner confirmation | Reconcile contracts, confirm owners, and revoke unneeded access | Vendor Manager | Permission list and confirmation/revocation records |
| Delayed access reviews | Set schedules, reminders, and overdue escalation | System Owner | Completion report and approved exceptions |
| Slow alert handling | Adjust classification, shift staffing, and check SLA | SOC Lead | Handling time report and sample audit results |

Once actions complete, the organization must re-check metrics and assess residual risk. Actual may be updated only when evidence shows controls meet criteria. If exceptions remain, risk must be evaluated and accepted per proper authority.

## 10. Handling When Actual Exceeds Target

When actual residual risk exceeds the target, the organization chooses actions based on cause, severity, and timeline. Options include:

- **Add controls:** when current design insufficiently addresses causes or impacts.
- **Expand scope:** when controls miss certain systems, accounts, data, or vendors.
- **Improve operations:** when tools exist but lack monitoring, staffing, procedures, or alert handling.
- **Increase resources or adjust roadmap:** when budget, capability, or dependencies slow progress.
- **Apply interim measures:** reduce exposure while awaiting long-term solutions, e.g., restrict access, increase monitoring, or pause risky features.
- **Change operations or avoid risk:** when risk cannot be reduced to acceptable levels by feasible measures.
- **Escalate or accept risk:** only when authorized personnel review rationale, impact, and obligations; acceptance does not erase the gap against target.

If the target is no longer feasible due to context changes, the organization may propose adjusting the target. Adjustments require justification, impact assessment on appetite and obligations, approval per authority, and saved history. Never alter the target merely to hide incomplete plans.

## 11. Handling When Actual Is Lower Than Target

Actual below target can be positive, yet its validity must still be checked:

- Does actual scope cover all assets and scenarios?
- Does it use the same scale, timeframe, and assumptions as the target?
- Does data omit incidents, exceptions, or unmanaged accounts?
- Do controls actually operate or merely exist as configurations on paper?
- Is the lower risk level sustainable when traffic, data, or environments change?

If better-than-expected results are verified, the organization may consider reallocating resources or updating the target for the next cycle. However, necessary controls should not be automatically reduced because risk can rise again when context shifts.

## 12. Linking the Gap to Appetite and Governance Decisions

Target–actual analysis must answer two separate questions:

1. Does actual meet the committed target?
2. Does actual sit within approved risk appetite and limits?

The two answers may differ:

| Actual vs. target | Actual vs. appetite | Governance implication |
|---|---|---|
| Meets target | Within appetite | Maintain controls and monitor per plan |
| Short of target | Within appetite | Analyze root causes; decide whether to continue remediation or revise plan with approval |
| Short of target | Exceeds appetite | Prioritize treatment and escalate per authority; consider interim measures |
| Meets target | Exceeds appetite | Target may be set too high or appetite/assessment needs review; never conclude safety merely for meeting target |
| Actual below target | Within appetite | Verify results, maintain controls, and consider resource optimization |

Target is a commitment or expectation of a treatment plan; appetite is a governance boundary. If the target is insufficient to bring risk within appetite, the plan must be redesigned.

## 13. Reporting the Target–Actual Gap

A useful report helps decision-makers understand the gap, causes, impacts, and options needing approval. Reports should contain:

- Scenario, assets, scope, and assessment date.
- Inherent risk, target residual risk, and actual residual risk.
- Methodology, scales, assumptions, and data limitations.
- Comparison of likelihood, impact, overall level, and control metrics.
- Gap causes and supporting evidence.
- Impact if untreated or if delays continue.
- Proposed actions, owner, deadline, resources, and interim measures.
- Decisions requiring governance review, including risk acceptance or target adjustment if appropriate.
- Re-assessment timing and escalation conditions.

### Example Summary Report Structure

| Field | Illustrative content |
|---|---|
| Risk | Privileged account takeover |
| Inherent risk | High |
| Target residual risk | Medium |
| Actual residual risk | High |
| Gap | Actual exceeds target by one classification level |
| Primary causes | Incomplete MFA coverage, delayed access reviews, alerts handled outside SLA |
| Impact | Likelihood of unauthorized access to customer data systems remains higher than target |
| Actions | Remediate service accounts, revoke stale access, improve review and SOC processes |
| Owner | System risk owner and relevant control owners |
| Required decision | Add resources and consider interim measures |

## 14. Metrics for Tracking Gap Closure

Metrics can track progress over time:

| Metric | Measurement method | Meaning |
|---|---|---|
| Actual vs. target level | Compare using identical scale and scope | Shows whether the target has been reached |
| Target control completion rate | Controls meeting criteria divided by total target controls | Tracks deployment and coverage levels |
| Control operating effectiveness rate | Controls passing checks divided by controls checked | Evaluates operational quality |
| Open exceptions count | Count by severity and age | Identifies remaining exposure |
| Gap resolution time | Time from discovery to verified target attainment | Measures remediation speed |
| Extension count | Count of extended actions and causes | Detects unrealistic plans or unresolved dependencies |
| Re-occurrence rate | Gaps reappearing after closure | Assesses sustainability of measures |

Do not game metrics by lowering targets, shrinking check scopes, or excluding exceptions from denominators. Definitions and calculation rules must remain consistent, with change history and review by accountable personnel.

## 15. Evidence and Records to Retain

For gap analysis to be auditable, records should include:

- Approved risk entry and scenario description.
- Inherent risk and initial assessment rationale.
- Target residual risk, measurement criteria, and assumptions.
- Treatment plan, control design, owner, and deadline.
- Implementation evidence, coverage scope, and effectiveness checks.
- Operational data, incidents, exceptions, and test results.
- Actual residual risk and calculation/assessment method.
- Gap analysis, causes, and impacts.
- Decisions to add measures, extend deadlines, adjust target, or accept risk.
- Monitoring reports, result verification, and update history.

Records need versioning, timestamps, author, reviewer, and approver. Evidence regarding systems, accounts, data, and vendors can be sensitive; classify, restrict access, and retain per applicable requirements.

## 16. Roles and Responsibilities

| Role | Responsibility in target–actual analysis |
|---|---|
| Risk owner | Confirms scenario, target, actual, gap causes, and treatment plan |
| Asset/service owner | Provides scope, value, dependencies, and business impact |
| Control owner | Deploys, operates, provides evidence, and remediates control deviations |
| Technology/operations | Provides configurations, logs, test results, and change information |
| Information security | Evaluates security controls, threats, and risk-reduction effectiveness |
| Risk/GRC | Maintains methodology, challenges assumptions, checks consistency, and aggregates gaps |
| Compliance/legal | Identifies obligations and assesses consequences if actual exceeds requirements |
| Executive management/authority | Approves resources, exceptions, target revisions, and risk acceptance per authority |
| Internal audit | Independently evaluates adequacy and effectiveness of governance, measurement, and reporting |

Control implementers must supply evidence, yet risk acceptance decisions must belong to proper authority. Risk/GRC may challenge and oversee; internal audit maintains an independent assurance role.

## 17. Common Deviations

- **Setting vague targets:** lacking coverage criteria, deadlines, or evidence so attainment cannot be verified.
- **Treating target as appetite:** meeting target while actual still exceeds acceptable limits.
- **Treating project completion as actual achieved:** failing to verify coverage and operating effectiveness.
- **Comparing mismatched scopes:** target covers one system group while actual covers all, or vice versa.
- **Using different scales:** changing matrices or definitions without recalibration.
- **Looking only at composite scores:** missing sharp increases in likelihood or impact on one dimension.
- **Ignoring exceptions:** counting controls as complete despite many uncovered accounts or systems.
- **Not updating when context shifts:** actual rises as assets, data, or threats change while reports retain old assumptions.
- **Adjusting target to hide gaps:** lowering targets without basis or approval.
- **Accepting risk outside authority:** substituting control owner sign-off for proper authority approval.
- **Closing actions without evidence:** marking complete without verifying outcomes.

## 18. Alignment with Frameworks and Methodologies

Governance frameworks and standards provide principles for setting criteria, assessing risk, treating, and monitoring results:

- **ISO/IEC 27001** requires organizations to establish information security risk assessment and treatment processes, define acceptance criteria, and retain documented information on results. Target–actual comparison supports tracking treatment effectiveness and improvement.
- **ISO/IEC 27005** provides guidance on information security risk management, including assessment, treatment, acceptance, and monitoring. Gap analysis helps verify whether measures achieve expected outcomes.
- **NIST SP 800-30** supports likelihood and impact assessment; it can be used alongside control data to update actual residual risk.
- **NIST Cybersecurity Framework 2.0** supports defining current profiles, target profiles, and improvement priorities. Comparing current outcomes to targets helps tailor actions to context.
- **COBIT** helps align governance objectives, risk management, and control effectiveness with enterprise objectives.

Reference frameworks do not mandate a single formula for target–actual gaps. Organizations must define scales, criteria, evidence, and approval mechanisms suited to their governance methodology.

## Conclusion

The gap between target and actual shows whether current remaining risk achieves the outcome the organization desired after treatment. Target residual risk must be described with verifiable criteria and assumptions; actual residual risk must rely on deployed controls, coverage scope, operating effectiveness, and current context.

Meaningful analysis compares identical scenarios, scopes, timeframes, and methods; examines likelihood, impact, control metrics, and exceptions; finds root causes; and assigns actions, resources, deadlines, and proper decision authority. Meeting a target does not automatically put actual within appetite, and adjusting a target cannot substitute for closing gaps. Evidence and decision history enable accountability, monitoring, and improvement in information security risk governance.
