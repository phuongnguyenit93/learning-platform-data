# Treatment Cost and Effectiveness

Risk treatment is the selection and implementation of options to alter risk levels—such as avoiding, mitigating, sharing/transferring, or accepting risk. Every option consumes resources and produces different outcomes. Evaluating treatment cost and effectiveness helps enterprises identify options capable of bringing risk into alignment with appetite, fulfilling obligations, and using resources sensibly.

Treatment cost is not merely the tool purchase price or vendor fee. It also includes design, deployment, integration, training, operation, maintenance, monitoring, transition disruption, and solution decommissioning costs. Effectiveness is likewise not merely the count of installed controls. One must assess likelihood reduction, impact reduction, residual risk, compliance fulfillment, and sustainability of the control in practice.

In the **SECURITY_GOVERNANCE_RISK** module, cost and effectiveness analysis connects risk assessments to investment decisions, budget allocation, response selection, and residual risk tracking. Decisions must rely on scenarios and evidence while factoring in risk appetite, legal obligations, operational impact, and estimation uncertainty.

## 1. Why Evaluate Treatment Cost and Effectiveness?

Enterprises routinely face multiple risks needing treatment while budgets, staffing, and time are limited. One measure may reduce risk substantially yet be expensive, hard to deploy, or disruptive to services. Another may be inexpensive yet remove only a small fraction of exposure. Without evaluating both cost and outcome, an organization can invest in pricey solutions that miss root causes, or pick cheap options that leave risk above appetite.

Evaluating treatment cost and effectiveness helps:

- Compare options sharing the same objective;
- Determine total cost across the measure's full lifecycle;
- Estimate risk reduction and residual risk;
- Weigh financial, operational, legal, and trust benefits;
- Assess whether a measure is feasible within current capabilities;
- Prioritize budgets for critical risks;
- Justify decisions to leadership, risk owners, and auditors;
- Track post-deployment whether measures deliver expected results.

This evaluation does not seek to convert every information security benefit into money. Certain legal, contractual, or appetite limits are mandatory conditions. In those cases, cost analysis helps select a suitable and sustainable way to comply; it never creates a right to skip obligations.

## 2. Distinguishing Cost, Effectiveness, Efficiency, and Suitability

These concepts are often used loosely yet answer distinct questions.

| Concept | Meaning | Primary Question |
|---|---|---|
| Cost | Resources expended to select, deploy, and sustain an option | How much money, time, staffing, and effort are required? |
| Effectiveness | Degree to which a measure achieves the treatment objective | Has risk decreased to the required level? |
| Efficiency | Relationship between achieved outcome and resources consumed | For the resources spent, how strong a result does the option deliver? |
| Suitability | Fit of the option with context, obligations, architecture, and operating capacity | Can the option be applied and meet requirements? |

A solution may be technically effective yet unsuitable for legacy systems or operating capacity. A low-cost solution may show poor efficiency if it barely lowers risk. Assess each dimension separately before making an overall decision.

## 3. Treatment Options and Cost Implications

There are typically four option groups. One plan can combine multiple options for the same scenario.

| Option | How It Changes Risk | Costs to Consider |
|---|---|---|
| Avoid | Stops, eliminates, or alters the activity creating risk | Service shutdown, switching, lost opportunity, contract termination, and workflow replacement costs |
| Mitigate | Adds or improves controls to lower likelihood or impact | Design, technology, staffing, integration, operation, testing, and maintenance |
| Share/transfer | Shifts part of consequences or financial liability to another party | Insurance premiums, service fees, contract clauses, due diligence, and recipient oversight |
| Accept | Retains residual risk within permitted scope and monitors | Monitoring, contingency, response, remediation, and potential loss costs |

Transfer does not eliminate all risk. For example, insurance may help offset certain financial losses but does not restore data, reputation, or customer trust. Outsourcing operations likewise does not automatically transfer the enterprise's governance accountability and obligations.

Accepting risk does not mean zero cost. The organization still pays for monitoring, maintains response readiness, and may suffer losses if the event occurs. Only authorized parties may accept risk per the approval matrix.

## 4. Scoping Treatment Costs

For fair comparisons, calculate costs across identical scope, time horizon, and assumptions. An option with a low purchase price but high integration or operating fees can cost more over its lifecycle.

### 4.1. Direct Costs

- Software licenses, hardware, infrastructure, or service fees;
- Consulting, architecture design, and deployment;
- Configuration, development, integration, and data migration;
- Testing, independent assessment, and acceptance sign-off;
- Training for users and operations teams;
- Support, maintenance, update, and renewal fees;
- Dedicated internal personnel assigned to the project.

### 4.2. Indirect and Transition Costs

- Staff and management time spent on the project;
- Reduced productivity during transition;
- Service downtime or maintenance windows;
- Process and documentation updates;
- Coordination with vendors, legal, procurement, and audit;
- Running legacy and new systems in parallel;
- Retraining when roles or workflows shift;
- Troubleshooting bugs, compatibility, and rework.

### 4.3. Lifecycle and Exit Costs

Some costs surface only after a solution is live:

- Monitoring, configuration administration, and alert handling;
- Upgrades, patching, and compatibility testing;
- Scaling capacity, user counts, or asset scope;
- Vendor assessments and compliance checks;
- Replacing technology or migrating to another platform;
- Exporting data, deleting data, revoking access, and terminating contracts;
- Managing vendor lock-in or service exit costs.

### 4.4. Opportunity Cost

Opportunity cost is the value of the best forgone alternative when committing resources to an option. For instance, an engineering team focused on deploying a monitoring platform may have to delay upgrading an identity system. Opportunity costs do not always translate cleanly into money, yet should be stated when resources are scarce.

### 4.5. Total Cost of Ownership (TCO)

TCO aggregates ownership and operating costs over a defined timeframe.

A simple calculation:

\[
TCO = C_{initial} + \sum_{t=1}^{n} C_{operating,t} + C_{transition} + C_{exit}
\]

Where:

- \(C_{initial}\): initial investment cost;
- \(C_{operating,t}\): operating cost in period \(t\);
- \(C_{transition}\): transition, integration, or parallel-run cost;
- \(C_{exit}\): decommissioning, replacement, or exit cost;
- \(n\): number of evaluation periods.

When comparing multiple options, use identical timeframes and formulas. If one option has a 3-year lifecycle and another has 5 years, normalize or explain residual value.

## 5. Measuring Treatment Effectiveness

Effectiveness must be defined from the risk treatment objective. Before selecting measures, record current risk, target level, and acceptance conditions.

### 5.1. Likelihood Reduction

Preventive measures can lower the chance of an event occurring. Examples:

- Strong authentication reduces account takeover likelihood from leaked passwords;
- Patching lowers exploitation likelihood for known weaknesses;
- Network segmentation limits lateral movement paths;
- Least privilege reduces action scope if an account is abused;
- Change control lowers the chance of misconfigurations entering production.

Effectiveness must be verified via configurations, testing, operating data, and coverage rates. Purchased license counts do not prove controls protect the target assets.

### 5.2. Impact Reduction

Impact-reduction measures limit consequences when an event occurs:

- Backups and restore testing cut data-loss damage;
- Redundancy and failover shorten outage duration;
- Encryption and key management reduce data readability if devices or backups leak;
- Privilege limits and data segregation shrink blast radius;
- Response plans shorten detection, containment, and recovery times.

One control can influence multiple dimensions. Describe exact impact mechanisms and avoid double-counting the same benefit.

### 5.3. Residual Risk Level

After factoring in deployed controls backed by effectiveness evidence, the organization reassesses residual risk. Distinguish:

- **Inherent risk:** risk level before considering controls;
- **Current risk:** risk level in the current operating state;
- **Residual risk:** risk level after accounting for operating controls;
- **Target risk:** expected risk level after completing treatment.

Target risk is an expectation, not an achieved outcome. Update to residual risk only after measures are deployed, tested, and backed by adequate evidence.

### 5.4. Measuring Control Operating Effectiveness

A well-designed measure that is poorly operated will not deliver expected outcomes. Inspect:

- Coverage across assets, users, and environments;
- Rate of proper configuration and sustained compliance;
- Execution cadence of controls;
- Rate of alerts handled on time;
- Detection, response, and recovery times;
- Number of exceptions and exception aging;
- Results of tests, drills, and independent reviews;
- Reduction in related incidents or deviations.

## 6. Cost-Benefit and Cost-Effectiveness Analysis

These two analytical methods serve different purposes.

### 6.1. Cost-Benefit Analysis

Cost-benefit analysis converts quantifiable costs and benefits into a common currency and time horizon. Benefits may include avoided expected loss, lower response costs, reduced downtime, lower insurance premiums, or preserved revenue.

A basic approach using Annualized Loss Expectancy:

\[
ALE = \sum_i P_i \times L_i
\]

Where \(P_i\) is the annual probability of scenario \(i\) and \(L_i\) is the loss if the scenario occurs. When only qualitative data exists, do not invent precise probabilities to compute ALE.

Expected loss-reduction benefit can be estimated as:

\[
Benefit_{risk\ reduction} = ALE_{before} - ALE_{after}
\]

Over multi-year horizons, account for control lifespan, environmental shifts, sustainability, and the time value of money.

### 6.2. Cost-Effectiveness Analysis

When benefits are hard to monetize, compare costs to achieve a defined outcome. Examples:

- Cost to increase the percentage of privileged accounts protected by strong authentication;
- Cost to reduce service recovery time;
- Cost to extend monitoring coverage to a target count of critical assets;
- Cost to reduce overdue exceptions;
- Cost to achieve compliance with mandatory requirements.

Metrics can be cost per unit of outcome—such as cost per protected account, per hour of downtime reduced, or per critical asset monitored. Exercise caution: these units do not represent total risk value and should only be compared when scope, quality, and effectiveness are equivalent.

### 6.3. When to Use Each Approach

| Situation | Appropriate Analysis |
|---|---|
| Probabilities and losses can be estimated with reliable data | Cost-benefit, with uncertainty analysis |
| Benefits are hard to monetize yet objectives are measurable | Cost-effectiveness |
| Mandatory obligations must be met | Identify feasible compliant options; use cost to compare execution paths |
| Multiple objectives and multiple options | Combine cost-effectiveness, multi-criteria analysis, and risk assessment |
| Severe-consequence, sparse-data risks | Scenario analysis, estimation ranges, and conservative criteria |

## 7. Common Financial Metrics

Financial metrics support decisions only when paired with transparent assumptions.

### 7.1. Net Benefit

\[
Net\ Benefit = Total\ Benefit - Total\ Cost
\]

Positive net benefit indicates quantified benefits exceed costs under the chosen model and horizon. Results alone do not prove suitability if obligations, non-financial impacts, or deployment risks remain.

### 7.2. Benefit-Cost Ratio (BCR)

\[
BCR = \frac{Present\ Value\ of\ Benefits}{Present\ Value\ of\ Costs}
\]

A BCR greater than 1 indicates present value of quantified benefits exceeds costs under assumptions. BCR does not fully reflect hard-to-quantify benefits or severity differences across scenarios.

### 7.3. ROI

\[
ROI = \frac{Benefit - Cost}{Cost} \times 100\%
\]

ROI expresses net benefit relative to cost. State clearly which benefits are counted, the timeframe, how operating costs are treated, and whether values are pre- or post-discounting.

### 7.4. Net Present Value (NPV)

When comparing cash flows across years, discount to present value:

\[
NPV = \sum_{t=0}^{n} \frac{B_t-C_t}{(1+r)^t}
\]

Where \(B_t\) is benefit in period \(t\), \(C_t\) is cost in period \(t\), \(r\) is the discount rate, and \(n\) is the number of periods. Positive NPV shows estimated net benefit flow exceeds zero at the chosen discount rate. Discount rates and assumptions must align with finance.

ROI or NPV should never be the sole reason to reject a mandatory measure. They are economic comparison tools within the set of valid options.

## 8. Estimating Benefits and Avoiding Double Counting

Treatment benefits can include:

- Reduced expected financial loss;
- Reduced downtime duration;
- Lower incident response, investigation, and remediation costs;
- Lower obligation breach risk and associated handling costs;
- Preserved revenue, services, and resilience;
- Reduced manual work or errors;
- Improved customer and partner trust;
- Stronger ability to pass audits and meet contract terms.

Some benefits can overlap. For instance, lost revenue during downtime and service recovery costs might already include part of staffing costs or contract penalties. Define boundaries for each item and avoid adding the same consequence under multiple labels.

Reputational benefits rarely translate neatly to currency. Describe them by scenario, severity tier, trust recovery time, or customer metrics, stating limitations rather than fabricating false precision.

## 9. Multi-Option Analysis and Trade-Offs

Never compare only one solution against the status quo. For significant risks, evaluate multiple viable options.

Example for privileged account compromise risk:

| Option | Expected Risk Reduction | Cost / Trade-off | Required Conditions |
|---|---|---|---|
| A. Strengthen MFA and access reviews | Reduces account takeover likelihood and abuse scope | License, deployment, and user support costs | Account coverage, exception handling, access recovery |
| B. Deploy full PAM | Controls privileged sessions, JIT access, and logging | CapEx, integration, operational changes, governance capacity | Complete account inventory, owners, provisioning workflow |
| C. Outsource additional monitoring | Improves detection and response | Recurring fees, log integration, vendor dependency | Monitoring scope, SLAs, access rights, coordination workflow |
| D. Reduce privileged account count | Shrinks attack surface and exposure | May slow support or require process redesign | Task analysis and emergency break-glass access |

Options can be combined. If one option lowers likelihood while another shrinks impact scope, evaluate residual risk across both dimensions.

### 9.1. Multi-Criteria Analysis

When multiple criteria exist and benefits cannot be monetized, use a multi-criteria matrix. Example:

| Criterion | Evaluation Question |
|---|---|
| Risk reduction | How far does the option reduce likelihood and/or impact? |
| Lifecycle cost | What is the TCO over the evaluation horizon? |
| Deployability | Does it fit architecture, staffing, and deadlines? |
| Operability | Can the team maintain it and handle errors? |
| Compliance | Does it satisfy mandatory obligations and clauses? |
| Flexibility | Can the solution scale, swap, or exit? |
| Dependencies | Does it add concentration risk or vendor lock-in? |
| Experience | Does it hinder operations or users? |

If assigning weights and scores, publish weighting rationale, tier definitions, and approvers. Never let a composite score hide mandatory conditions or severe impacts.

## 10. Assessing Feasibility and Treatment-Induced Risks

Treatment measures can generate new risks. A centralized monitoring system can increase the volume of sensitive data needing protection. Outsourcing creates vendor dependency. Stricter authentication can lock out users if recovery options are weak.

Before approving, evaluate:

- Technical risks during integration or architectural changes;
- Operational risks as workflows and roles shift;
- Data risks from additional collection, storage, or sharing;
- Third-party and supply chain risks;
- Disruption risks during transition;
- Scalability, maintainability, and supportability;
- Staffing capacity and key-person dependencies;
- Contingency, rollback, and exit plans.

An option with high expected effectiveness that misses deployment deadlines can leave an exposure gap during the wait. Interim controls, owners, and clear deadlines are required.

## 11. Process for Evaluating Treatment Cost and Effectiveness

A process can involve nine steps:

~~~mermaid
flowchart TD
    A[Identify risk and treatment objective] --> B[Propose options]
    B --> C[Estimate lifecycle costs]
    C --> D[Estimate effectiveness and residual risk]
    D --> E[Analyze benefits, uncertainty, and emerging risks]
    E --> F[Compare options and verify obligations]
    F --> G[Submit for approval and allocate resources]
    G --> H[Deploy, accept, and measure]
    H --> I[Review actual cost and effectiveness]
    I --> D
~~~

### Step 1. Identify Risk and Treatment Objective

Describe scenario, assets, owner, current risk level, appetite, limits, and rationale for treatment. State desired outcomes such as lowering likelihood, capping impact, or bringing residual risk inside appetite.

### Step 2. Propose Options

Consider avoidance, mitigation, sharing/transfer, and acceptance; combinations are allowed. Each option needs scope, controls, dependencies, deadlines, and success conditions.

### Step 3. Estimate Lifecycle Costs

Gather quotes, staffing, integration, training, operating, maintenance, transition, and exit costs. Use identical timeframes and assumptions when comparing.

### Step 4. Estimate Effectiveness and Residual Risk

Describe likelihood- or impact-reduction mechanisms, coverage, expected effectiveness, and verification methods. Estimate residual risk once measures are operating.

### Step 5. Analyze Benefits, Uncertainty, and Emerging Risks

Estimate financial and non-financial benefits. Provide low/baseline/high ranges if data is uncertain. Evaluate costs and new risks created by the measure itself.

### Step 6. Compare Options and Verify Obligations

Compare TCO, risk reduction, feasibility, deployment time, user impact, obligations, and appetite alignment. Disqualify options failing mandatory requirements.

### Step 7. Submit for Approval and Allocate Resources

Submissions present the recommended option, alternatives, assumptions, residual risk, costs, benefits, resources, deadlines, and owners. Approve per the authority matrix and risk level.

### Step 8. Deploy, Accept, and Measure

Track progress, actual costs, coverage scope, and acceptance criteria. Confirm effectiveness only after obtaining testing and operating evidence.

### Step 9. Review Actual Cost and Effectiveness

Compare actual costs and outcomes against plan. Analyze variances, update residual risk, and decide whether to sustain, adjust, expand, or replace the measure.

## 12. Example Cost-Benefit Calculation for Ransomware Mitigation

An enterprise relies on an order management system. Ransomware risk could halt operations, incur recovery expenses, and impact customers. The team proposes deploying immutable backups, improving network segmentation, and conducting recovery drills.

The figures below are purely illustrative assumptions to demonstrate the calculation method. Enterprises must use real loss data, probabilities, horizons, and vendor quotes.

### 12.1. Estimating Expected Loss

Suppose internal modeling estimates annual expected loss before treatment at 1.2 billion VND. After deploying and testing measures, remaining expected loss is estimated at 450 million VND per year.

\[
Benefit_{annual} = 1{,}2 - 0{,}45 = 0{,}75 \text{ billion VND/year}
\]

Modeled annual loss-reduction benefit is 750 million VND per year. This figure is not guaranteed cash saved in a given year; it is the modeled change in expected loss based on assumptions.

### 12.2. Calculating Three-Year Lifecycle Cost

| Expense Item | Assumed Cost |
|---|---:|
| Initial design, equipment, and deployment | 300 million VND |
| Annual operation, testing, and maintenance | 180 million VND |
| Evaluation horizon | 3 years |
| Total undiscounted cost | 840 million VND |

\[
TCO = 300 + (180 \times 3) = 840 \text{ million VND}
\]

### 12.3. Comparing Benefits and Costs

Assuming the 750 million VND expected loss reduction holds across all three years:

\[
Total\ Benefit = 750 \times 3 = 2.250 \text{ million VND}
\]

\[
Net\ Benefit = 2.250 - 840 = 1.410 \text{ million VND}
\]

\[
BCR = \frac{2.250}{840} \approx 2{,}68
\]

Under simple undiscounted assumptions, estimated quantified benefits exceed costs. Before deciding, the team must check multi-year sustainability of effectiveness, scaling costs, deployment time, emerging risks, and probability/loss data quality.

### 12.4. Sensitivity Check

If effectiveness reaches only half of the expected level, three-year benefit drops to 1,125 million VND; net benefit drops to 285 million VND before discounting. If operating costs rise or deployment drags out, results shift. Therefore, present at least low, baseline, and high scenarios alongside key assumptions.

### 12.5. Non-Financial Outcome Checks

Beyond loss modeling, the team must verify:

- Does actual recovery time meet targets?
- Are backups protected against unauthorized alteration/deletion?
- Is the system backup scope complete?
- Do drills validate procedures and accountable owners?
- Does network segmentation contain spread during tests?
- Does the operations team have capacity to sustain controls?

If these criteria fail, expected risk reduction cannot be treated as an achieved result.

## 13. Evaluating When Benefits Cannot Be Monetized

Benefits such as compliance, privacy, human safety, reputation, or trust retention are hard to quantify precisely. In these cases, combine:

- Degree of fulfillment of obligations and standards;
- Impact reduction on an approved scale;
- Coverage across assets and target groups;
- Detection, response, and recovery times;
- Count of remaining exceptions or deviations;
- Testing results and independent assessments;
- Judgments from business owners and stakeholders.

For instance, an enterprise must deploy controls to satisfy data protection obligations. ROI need not prove the obligation is worth doing. Economic analysis can compare two compliant paths—an internal solution versus an external service—provided both meet requirements.

## 14. Post-Deployment Effectiveness Tracking

Treatment effectiveness must be measured after controls go live. Define baselines, targets, data sources, cadence, owners, and action thresholds.

| Metric Category | Example | Meaning |
|---|---|---|
| Cost | Actual cost vs. budget, TCO, cost per protected asset | Tracks resource consumption |
| Progress | Milestone completion rate, deployment time, delayed items | Evaluates ability to operationalize |
| Coverage | Percentage of assets/users/systems controlled | Identifies scope gaps |
| Control effectiveness | Test results, configuration compliance rate, alert handling rate | Verifies control operates as designed |
| Risk reduction | Shift in likelihood, impact, or residual risk | Checks treatment objective |
| Exceptions | Count, duration, and overdue exception rate | Identifies unaddressed risk |
| Operational impact | Downtime, user errors, added manual effort | Checks side effects |
| Realized benefit | Reduced response cost, shorter recovery time, modeled avoided loss | Compares against initial assumptions |

Do not measure only progress or license counts. An on-time project can still fail to lower risk if controls miss critical assets or go unoperated.

## 15. Uncertainty and Scenario Analysis

Cost and effectiveness estimates always carry uncertainty. Vendor pricing, integration duration, event probabilities, losses, and control effectiveness can all shift.

### 15.1. Low, Baseline, and High Scenarios

| Scenario | Assumptions | How to Use |
|---|---|---|
| Low | Slow rollout, higher cost, lower risk-reduction effectiveness | Stress-tests resilience under adverse outcomes |
| Baseline | Based on plans, quotes, and current data | Reference scenario for budgeting |
| High | Smooth rollout, strong effectiveness, costs on target | Considers upside, never treated as guaranteed |

### 15.2. Sensitivity Analysis

Vary one major assumption at a time to see if the decision flips. Examples:

- Incident probability rises or falls;
- Loss per incident changes;
- Operating costs increase;
- Control effectiveness underperforms expectations;
- Deployment timeline stretches;
- Covered asset percentage falls below plan.

If a small shift in one assumption flips an option from beneficial to non-beneficial, the decision depends heavily on that assumption. Gather better data or set deployment gates and review points.

### 15.3. Rare, High-Consequence Risks

For rare events, historical data may be insufficient to estimate probabilities. Do not reject an option merely because monetized expected benefit appears low. Weigh severe impacts, obligations, appetite, tolerance capacity, extreme scenarios, and irreversibility of consequences.

## 16. Budget Allocation and Treatment Portfolio Prioritization

When multiple risks compete for budget, the enterprise must evaluate at the portfolio level rather than project by project in isolation.

Prioritization criteria may include:

- Current risk relative to appetite and limits;
- Criticality of assets, services, and data;
- Legal, contractual, and statutory deadlines;
- Expected risk reduction;
- Lifecycle cost and required resources;
- Time to achieve effectiveness;
- Dependencies across measures;
- Concentration levels or shared risks;
- Operating capacity and maintainability;
- Uncertainty levels and estimate confidence.

Some controls are foundational for multiple risks. For instance, identity management, data classification, or centralized logging reduce risk across many systems. When assessing portfolio benefits, avoid double-counting the same control's benefit across multiple scenarios.

If budget cannot cover every risk, owners must present residual risks, interim measures, authorized acceptors, and review deadlines. Lack of budget must not automatically serve as grounds to accept risk.

## 17. Roles and Responsibilities

| Role | Responsibility in Cost and Effectiveness Evaluation |
|---|---|
| Risk owner | Defines treatment objective, assesses residual risk, and owns monitoring |
| Control owner | Proposes design, operating costs, metrics, and effectiveness evidence |
| CISO / InfoSec specialist | Evaluates technical options, risk reduction, and emerging risks |
| Risk management | Ensures methodological consistency, links appetite, and aggregates portfolio |
| Finance | Verifies cost assumptions, cash flows, discount rates, and benefit math |
| Procurement / legal | Evaluates quotes, terms, liabilities, insurance, and termination clauses |
| Business owner | Assesses operational impact, user experience, and feasibility |
| Approving authority | Decides option, budget, conditions, and residual risk acceptance per authority |
| Internal audit | Independently reviews methodology, records, and evidence within scope |

Option proposers should not self-approve budgets or accept risks exceeding authority. Major decisions require independent review of costs, assumptions, and effectiveness.

## 18. Treatment Decision Record

Records must enable others to understand why the option was selected and how the organization will verify outcomes. Contents may include:

- Risk ID, scenario, and owner;
- Current risk level, appetite, tolerance, and limits;
- Treatment objective and target risk level;
- Options considered and reasons for rejection/selection;
- Initial, operating, transition, and exit costs;
- TCO, assumptions, quotes, and data sources;
- Financial and non-financial benefits;
- Calculation methodology, estimation ranges, and sensitivity analysis;
- Risks emerging from the measure;
- Expected residual risk and acceptance conditions;
- Reviewer, approver, and decision date;
- Implementation plan, resources, deadlines, and dependencies;
- Acceptance criteria, metrics, and post-deployment review schedule.

### 18.1. Option Comparison Template

~~~text
Risk ID:
Scenario:
Risk owner:
Current risk level:
Related appetite / limit:
Treatment objective:

Option A:
  Description and scope:
  Initial cost:
  Operating cost per period:
  Transition/exit cost:
  TCO and horizon:
  Likelihood reduction:
  Impact reduction:
  Expected residual risk:
  Emerging risks:
  Conditions and dependencies:

Option B:
  [Similar fields]

Assumptions and data sources:
Low/baseline/high scenarios:
Financial benefits:
Non-financial benefits:
Mandatory obligations:
Recommended option and rationale:
Reviewer:
Approver:
Implementation plan:
Effectiveness verification metrics:
Reassessment date:
~~~

## 19. Common Mistakes

- **Counting only purchase price:** omitting integration, training, operation, maintenance, and exit costs. Calculate lifecycle TCO.
- **Comparing mismatched timeframes:** one option modeled over 1 year, another over 5 years. Normalize horizons and assumptions.
- **Treating expected benefit as guaranteed cash savings:** ALE is a probability-and-loss estimate, not guaranteed savings.
- **Quantifying benefits without basis:** fabricating false precision in ROI or BCR. Record data sources, ranges, and sensitivity.
- **Measuring only deployment:** treating tool purchase or project closure as successful treatment. Verify coverage and operating effectiveness.
- **Ignoring residual risk:** assuming measures eliminate risk entirely. Reassess and compare against appetite.
- **Ignoring treatment-induced risks:** new solutions introduce dependencies, concentration points, or outages. Assess impacts prior to approval.
- **Double-counting benefits:** counting the same loss across multiple items or scenarios. Define boundaries and sources.
- **Using ROI to skip obligations:** rejecting low-ROI options despite mandatory compliance requirements. Verify obligations before economic optimization.
- **Not tracking actual costs:** budgets overrun without warning. Track variances and supplemental approval mechanisms.
- **Neglecting operating capacity:** buying solutions without staff to maintain them. Factor in staffing, training, and support.

## 20. Pre-Approval Verification Questions for Treatment

Before approving an option, risk owners and decision-makers can check:

1. Are the scenario, treatment objective, and current risk level clear?
2. Were avoid, mitigate, share/transfer, and accept options appropriately weighed?
3. Are initial, operating, transition, opportunity, and exit costs included?
4. Do options share identical scope, timeframe, and assumptions for comparison?
5. Are likelihood reduction, impact reduction, and residual risk well-founded?
6. Do financial benefits avoid double counting and state uncertainty?
7. Were non-financial benefits, obligations, and mandatory conditions examined?
8. Does treatment introduce new risks or new dependencies?
9. Are sufficient staffing, operating capacity, and sustaining resources available?
10. Does the approver hold proper authority, and is the record complete?
11. Are acceptance criteria, effectiveness metrics, and evidence sources defined?
12. Are owners, deadlines, escalation thresholds, and review schedules in place?

If major assumptions remain unverified, specify approval conditions or a plan to gather missing information. An option should not be considered to have achieved its objective until operating evidence is obtained.

## Conclusion

Evaluating treatment cost and effectiveness enables enterprises to select well-founded risk treatment options aligned with appetite, obligations, and execution capacity. Analysis must calculate lifecycle costs, measure likelihood and impact reductions, assess residual risk, weigh both financial and non-financial benefits, and identify new risks introduced by measures. When assumptions, authority, evidence, and metrics are clearly documented, organizations can allocate resources sensibly and verify whether treatment genuinely improves their risk posture.
