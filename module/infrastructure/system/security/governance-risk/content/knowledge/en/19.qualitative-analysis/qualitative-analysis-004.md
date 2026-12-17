# Risk matrix

## Learning objectives

After this lesson, learners will be able to:

- Explain the purpose and limitations of a risk matrix in qualitative risk assessment.
- Determine likelihood and impact according to agreed criteria.
- Build, read, and use a matrix to prioritize risk treatment.
- Distinguish inherent risk, current risk, and residual risk after treatment.
- Document rationale, assumptions, assessors, and governance decisions so results can be reviewed.

## 1. What is a risk matrix used for?

A risk matrix is a tool that displays the relationship between the **likelihood** of a risk event and its **impact** if that event occurs. Each axis is divided into defined levels. The intersection of two levels indicates the priority zone or risk level according to the methodology approved by the organization.

In information security risk management, a matrix is commonly used to:

- Compare risk scenarios against the same set of criteria.
- Identify issues needing treatment first before allocating resources.
- Communicate assessment results to leadership and relevant units.
- Track trends when likelihood or impact changes.
- Support decisions to treat, accept, transfer, or avoid risks.

The matrix does not on its own determine which risks are acceptable. Results must be compared against risk appetite, risk limits, legal obligations, asset criticality, and decision-making authority. A low score also does not automatically permit ignoring a mandatory obligation or a scenario with exceptionally severe consequences.

The matrix is one part of the qualitative assessment process. Result quality depends on how scenarios are described, input data, scale definitions, assessor understanding, and consistent application of criteria.

## 2. The two axes of the matrix

### 2.1. Likelihood

Likelihood expresses how probable it is for a risk scenario to occur within a defined timeframe or set of conditions. Assessors need to align on the timeframe, system scope, and assumptions before choosing a level.

For example, the question “what is the likelihood of a data loss incident?” is too broad without specifying data type, cause, system, timeframe, and control conditions. A clearer scenario is “likelihood that a cloud administrator account is compromised within the next 12 months, leading to unauthorized access to the customer data repository”.

The five-level scale below is a reference example. Organizations need to calibrate frequency ranges based on incident data, operational scale, and their context.

| Level | Level name | Reference interpretation over a 12-month assessment period |
|---:|---|---|
| 1 | Rare | Unlikely to occur under current conditions; unrecorded or only very exceptional precedent |
| 2 | Unlikely | Could occur but infrequently; requires several unfavorable conditions to occur together |
| 3 | Possible | Realistic basis to expect occurrence; similar events occurred in the organization or comparable environments |
| 4 | Likely | High probability of occurrence; similar events recur or clear signs indicate the threat is present |
| 5 | Almost certain | Currently occurring, occurring frequently, or strong evidence indicating it will occur within the assessment period |

If the organization has sufficiently reliable data, each level can be tied to a specific probability or frequency range. For example, an organization may specify “rare” as under 5% over 12 months and “almost certain” as over 80%. These numbers are meaningful only when calculation methods, data samples, and observation periods are aligned; example thresholds should not be treated as a universal standard for every organization.

When assessing likelihood, consider:

- Incident and near-miss history within the organization.
- Threat prevalence and relevant threat intelligence.
- Exposure level, accessibility, and threat actor motivation.
- Vulnerabilities, configurations, processes, and human capability.
- Actual effectiveness of existing controls.
- Upcoming changes that may increase or decrease likelihood.

An absence of recorded incidents does not equal zero likelihood. The organization may not have detected events, may lack complete logging, or may lack a reporting process. Distinguish “no evidence of the event” from “evidence showing the event is unlikely to occur”.

### 2.2. Impact

Impact expresses the consequence to the organization if the scenario occurs. In information security, consequences are typically examined across confidentiality, integrity, and availability of information or services. Depending on context, also include legal, privacy, financial, operational, contractual, reputational, and human safety impacts.

| Level | Level name | Reference interpretation |
|---:|---|---|
| 1 | Negligible | Minor, localized effect; handled with routine resources without significant operational disruption |
| 2 | Minor | Limited disruption or discrepancy; requires supplementary handling yet primary objectives are maintained |
| 3 | Moderate / Significant | Clear effect on a process or customer group; requires cross-department coordination and may incur costs or reporting obligations |
| 4 | Severe / Major | Disruption of critical services, loss or exposure of substantial data, major financial loss, or broad impact on customers and partners |
| 5 | Catastrophic | Threatens core operations or survival of the organization; causes exceptionally severe legal, financial, reputational, or human safety consequences |

The definitions above must be made specific to the organization's scale and tolerance. Thresholds can be defined by downtime duration, record counts, affected customer counts, loss value, geographic scope, contract breach severity, or recovery time. Numeric thresholds should not be introduced without rationale and approval.

When a scenario has multiple types of consequences, assess each impact dimension. For example, an incident may mildly affect availability while causing severe privacy consequences. Use an agreed rule—typically selecting the highest substantiated impact dimension or applying a specific rule for specialized risks. Do not average dimensions to downplay a severe consequence.

### 2.3. Selecting the assessment period and scope

Likelihood must be tied to an assessment period, such as 12 months, a project lifecycle, or a contract term. The assessment period should match the decision under review. Risks of a three-month project may require an assessment period spanning the entire project; routine operational risks can use an annual cycle with reviews upon major changes.

Do not directly compare likelihood scores of two assessments if one uses a three-month period and the other uses a three-year period without adjustment. Similarly, define the scope of assets, units, locations, data, and services within the assessment to avoid drawing conclusions across different scopes.

## 3. Example five-by-five matrix

The matrix below illustrates one way to combine the two axes. Reference scores are calculated as likelihood level multiplied by impact level. Score bands and risk level labels are conventions of the example and must be approved and calibrated by the organization.

| Likelihood \ Impact | 1 - Negligible | 2 - Minor | 3 - Significant | 4 - Severe | 5 - Catastrophic |
|---|---:|---:|---:|---:|---:|
| 5 - Almost certain | 5 - Med | 10 - High | 15 - High | 20 - Very High | 25 - Very High |
| 4 - Likely | 4 - Low | 8 - Med | 12 - High | 16 - High | 20 - Very High |
| 3 - Possible | 3 - Low | 6 - Med | 9 - Med | 12 - High | 15 - High |
| 2 - Unlikely | 2 - Low | 4 - Low | 6 - Med | 8 - Med | 10 - High |
| 1 - Rare | 1 - Low | 2 - Low | 3 - Low | 4 - Low | 5 - Med |

Level conventions in the example:

| Reference score | Level | Reference interpretation and handling guidance |
|---:|---|---|
| 1-4 | Low | Monitor in routine operations; maintain controls and review upon changes |
| 5-9 | Medium (Med) | Identify appropriate improvement measures; monitor on defined cycle |
| 10-16 | High | Establish treatment plan with owner and deadline; report to management per authority |
| 17-25 | Very High | Prioritize urgent treatment; consider restricting operations and escalate to authorized decision-makers |

This matrix is an example to illustrate the method. An organization may choose different thresholds, such as assigning higher severity to certain impact types or setting dedicated limits for critical services. Record the matrix version, calculation method, and exception rules clearly in the risk assessment methodology.

**Note on scores:** multiplying two ordinal levels produces a reference score for grouping, not an exact probability or loss figure. A score of 20 does not mean the risk is twice as large as a score of 10. Scores should not be used as financial quantities or statistical probabilities without an appropriate quantitative model.

## 4. How to assess and plot a scenario onto the matrix

### Step 1: Describe the risk scenario

A scenario should express the cause or threat, event, and consequence. The following structure can be used:

**Due to [cause/condition], [event] may occur, leading to [consequence to objectives, assets, or services].**

Example: “Due to cloud administrator accounts lacking multi-factor authentication and unreviewed access rights, an attacker could compromise an account, access the customer data repository, and expose personal information.”

Overly generic descriptions like “cybersecurity risk” are insufficient for assessment. One category may contain multiple scenarios with different likelihoods and impacts; split them when bundling loses information needed for decisions.

### Step 2: Identify context and existing controls

Record assets, owners, processes, environment, data scope, threats, and relevant vulnerabilities. List deployed controls and evidence showing they are operating. For instance, having a multi-factor authentication policy is insufficient to prove all administrator accounts have it enabled and monitored.

Distinguish designed controls from operating controls. Without evidence of effectiveness, likelihood scores should not be reduced merely because a control is documented.

### Step 3: Assess likelihood

Compare the scenario with each level's definition, reviewing incident data, threat intelligence, exposure levels, and control effectiveness. Document the rationale for choosing the level, information sources, and key assumptions.

If data is incomplete, state uncertainty clearly. A more conservative level may be chosen when potential consequences are high, or a level range can be used to request additional verification. Do not create false precision by assigning an unsubstantiated number.

### Step 4: Assess impact

Consider consequences if the scenario occurs across relevant dimensions: confidentiality, integrity, availability, privacy, legal, financial, operational, contractual, reputational, and human safety. Record scope, duration, affected groups, and recovery capability.

Base the assessment on plausible consequences in the specific context. Do not default to the worst imaginable consequence, yet do not ignore substantiated severe consequences simply because they have never happened.

### Step 5: Determine level and position on the matrix

Map the two selected levels onto the matrix, recording the reference score and risk level label. If special priority rules apply—such as human safety impact or breach of mandatory obligations—apply those rules and clearly document the reason for adjustment.

### Step 6: Compare with appetite and decide treatment

Compare the risk level against approved appetite and limits. Select an appropriate treatment: mitigate, avoid, transfer, or accept within delegated authority. The matrix risk level is an input to the decision; the final decision must consider costs, benefits, controllability, obligations, and other qualitative factors.

### Step 7: Document and review

Save results, rationales, assessors, reviewers, assessment date, decisions, and actions. Re-review when controls change, incidents occur, new information emerges, or operational context shifts significantly.

## 5. Inherent, current, and residual risk

The matrix can be used at different points in risk assessment. Clearly label which state the score represents so readers do not make invalid comparisons.

| State | Interpretation | Assessment question |
|---|---|---|
| Inherent risk | Risk level before accounting for applied controls | Without relevant controls, what are the scenario's likelihood and impact? |
| Current risk | Risk level under actual conditions, factoring in existing controls and their effectiveness | Given operating controls, what is the current risk level? |
| Residual risk | Risk level remaining after treatment measures have been executed | After treatment and control verification, what level of risk remains? |
| Target risk | Expected risk level to be achieved when the treatment plan completes | If planned measures are executed properly, how far will the risk drop? |

Target risk is projected, not achieved. Transition to residual risk status only after measures are deployed and backed by appropriate evidence of effectiveness. If a control only reduces likelihood without changing consequences when the event occurs, do not arbitrarily lower the impact level. Conversely, recovery measures or measures reducing the scope of affected data can alter impact if substantiated.

### Example assessment before and after controls

A customer data repository is accessed via cloud administrator accounts. Before considering controls, the team rates compromise likelihood at level 4 and data exposure impact at level 5. The inherent reference score is 20, falling in the Very High zone per the example matrix.

The organization deploys mandatory multi-factor authentication, least privilege access, anomalous login alerts, and an account revocation procedure. After checking operational evidence, the team rates likelihood down to level 3. Because the data can still cause severe consequences if exposed, impact remains at level 5. The current reference score is 15, falling in the High zone.

Next plans add data segmentation and encryption, along with testing detection, isolation, and response procedures. Only after these measures are deployed, verified, and proven to reduce impact scope will the organization re-evaluate the impact level. Target scores must not be recorded as though controls were already operating.

## 6. Handling special cases

### 6.1. Very severe impact but low likelihood

A rare scenario may still need high priority if it can cause catastrophic consequences, breach critical obligations, or threaten human safety. A numeric matrix may rank this scenario lower than governance judgment warrants. Therefore, escalation rules or mandatory reporting criteria are needed for special consequence types.

For example, the likelihood of losing identification data for a small group may be rated low, yet if the data pertains to vulnerable populations or carries special legal obligations, dedicated impact and reporting criteria must apply.

### 6.2. Missing data or uncertain assessment

Document missing data, confidence level, and the effect of uncertainty on results. Inventory checks, testing, configuration reviews, metric collection, or further owner interviews may be required. For high-consequence risks, consider interim measures while verifying.

### 6.3. Disagreements among assessors

Assessors may select different levels due to experience, assumptions, or criteria interpretation. Compare rationales and check each definition rather than averaging levels. If unresolved, record the assessment range, reasons for disagreement, and refer to an authorized person or review committee.

### 6.4. Multiple risks sharing one root cause

A single vulnerability can generate multiple scenarios, or multiple assets can be affected by a single event. Avoid double-counting when aggregating the portfolio. At the same time, do not bundle distinct scenarios so broadly that separate owners, consequences, or treatments are obscured.

### 6.5. Risks changing over time

Assessment scores reflect information only at the documented time and scope. A new system exposed to the Internet, a vendor changing architecture, or a newly disclosed vulnerability can rapidly shift likelihood. Off-cycle reviews are required when trigger events occur.

## 7. Roles and responsibilities

Assessment may require multiple areas of expertise, but accountability must be clearly assigned.

| Role | Responsibility in using the matrix |
|---|---|
| Risk owner | Accountable for scenario, assessment rationale, treatment plan, and risk acceptance proposal |
| Asset or process owner | Provides information on value, criticality, dependencies, and business consequences |
| InfoSec / risk management team | Guides criteria, supports analysis, checks consistency, and consolidates portfolio |
| Technical / operations team | Provides evidence on configurations, vulnerabilities, logs, controls, and recovery capability |
| Authorized leadership | Approves treatment or accepts risk within delegated scope; decides cases exceeding authority |
| Internal audit | Independently assesses methodology, evidence, and process compliance |

Those assisting with scoring are not automatically accountable for the risk. The risk owner must confirm results and take responsibility for treatment proposals. Approvals must follow authority delegated by the organization.

## 8. Assessment records to retain

An assessment record should provide enough information for others to understand why the risk was placed at that position on the matrix and what decisions were made.

| Information field | Content |
|---|---|
| Risk ID and scenario name | Unique identifier, cause–event–consequence description |
| Objectives, assets, and scope | Processes, systems, data, units, and assessment period |
| Risk owner | Accountable individual or role |
| Existing controls | Relevant controls and evidence of effectiveness |
| Likelihood level | Score, applied definition, and rationale |
| Impact level | Per-dimension scores and overall aggregation rule |
| Score and matrix zone | Reference score, level label, and any escalation rules |
| Risk state | Inherent, current, target, or residual |
| Assumptions and confidence | Missing data, uncertainty, and assessment limitations |
| Treatment decision | Measures, approver, deadline, and resources |
| Review date | Assessment date, reviewer, and triggers for re-assessment |

Records must link to evidence such as incident reports, test results, logs, interview notes, configurations, permission review results, or approval documents. Copying all evidence into the record is unnecessary if references point to a controlled repository.

## 9. Common mistakes

- **Overly generic risk descriptions:** unable to clearly determine likelihood and consequences of a specific scenario.
- **Inconsistent assessment periods:** renders likelihood levels incomparable across risks.
- **Using intuition instead of rationale:** scoring by gut feeling without explaining data, assumptions, or controls.
- **Treating multiplied scores as exact measurements:** interpreting reference scores as actual probabilities or loss values.
- **Averaging impact dimensions:** can mask severe privacy, legal, or human safety consequences.
- **Reducing scores due to policies:** without checking whether controls are deployed and operating effectively.
- **Equating target risk with residual risk:** recording benefits of unexecuted plans as achieved results.
- **Ignoring exceptions:** letting scenarios with exceptionally severe consequences rank low solely because likelihood is rated low.
- **Failing to update assessments:** continuing to use old scores after assets, threats, or controls have changed.
- **Letting the matrix decide on its own:** failing to compare against appetite, obligations, authority, and business context.

## 10. Self-check exercise

**Scenario:** An HR record management system stores identification details, contracts, and salary data. The system has multi-factor authentication for administrators, but several shared business accounts have not been reviewed in six months. Access logs are stored but automated alerts are not yet enabled. The HR unit relies on continuous system availability to run payroll on time.

Perform the following requirements:

1. Write a risk scenario using the cause, event, and consequence structure.
2. Select an assessment period and identify data to gather before scoring likelihood.
3. Assess impact across confidentiality, integrity, availability, and relevant obligations.
4. Use the example matrix in this lesson to determine the reference score; explain the rationale for each level.
5. Propose treatment measures and specify which factors could alter likelihood or impact.
6. Identify the risk owner, approver, and timing for re-assessment.

A quality solution must consider permissions of shared accounts, logging and detection capability, the payroll process, data sensitivity, consequences if data is altered or exposed, and recovery capability. Enabling multi-factor authentication for administrators is a helpful control but insufficient to conclude the entire system is low risk. Final results must clearly note assumptions and missing evidence.

## Conclusion

A risk matrix helps organizations classify and compare scenarios based on likelihood and impact under agreed criteria. For results to be valuable, assessors need clear scenario descriptions, appropriate assessment periods, evidence on threats and controls, documented uncertainty, and comparison against risk appetite and authority. The matrix supports prioritization and decision communication; risk treatment still requires considering context, obligations, and the organization's governance accountability.
