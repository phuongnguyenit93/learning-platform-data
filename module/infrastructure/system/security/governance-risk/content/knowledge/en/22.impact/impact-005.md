# Financial Impact

In the **Impact** chapter, *financial impact* is the level of economic loss or value erosion an organization may suffer when an information security risk materializes. Impact can appear as response costs, recovery expenses, lost revenue, reduced margin, compensation obligations, legal costs, or long-term effects on customers and business operations.

In the **SECURITY_GOVERNANCE_RISK** module, financial impact assessment helps organizations compare risks, prioritize critical assets and services, select treatment options, determine resource needs, and monitor residual risk. Estimates must rely on scenarios, data, and explainable assumptions; results must be linked to risk owners, risk appetite, and evidence supporting governance decisions and audits.

## 1. What Is Financial Impact?

Financial impact is the economic consequence that can be converted into monetary terms or described as a monetary loss range within a defined risk scenario. Assessments may examine realized loss, potential loss, or expected loss over a defined period.

For example, an attack disrupting a sales platform may cause:

- Investigation, containment, and incident handling costs.
- Costs of restoring systems, data, and operations.
- Lost contribution margin because transactions cannot execute.
- Overtime, specialist engagement, or alternative service expenses.
- Refunds, compensation, or service credits to customers.
- Legal counsel, independent investigation, and customer support costs.
- Long-term remediation costs, control upgrades, or vendor replacement.
- Future business losses if customers churn or partners scale back collaboration.

Financial impact must be tied to a specific event and scope. A statement like "the incident could cause major damage" is insufficient to support decisions. Assessors must specify loss types, estimation methods, timeframes, input data, and levels of uncertainty.

## 2. Distinguishing Financial Impact from Related Concepts

| Concept | Meaning | Example |
|---|---|---|
| Financial impact | Loss or erosion of economic value caused by a scenario | Response costs and lost contribution margin when a service stops operating |
| Lost revenue | Revenue that could have been generated but was not earned | Customers cannot complete orders during an outage |
| Lost contribution margin | Contribution toward fixed costs and profit lost after deducting avoided variable costs | Orders do not occur, so the organization loses contribution margin rather than necessarily losing full gross sales value |
| Incremental cost | Direct additional expenses caused by the incident or response measures | Hiring external investigators, overtime, or renting standby infrastructure |
| Non-financial impact | Consequences that cannot or cannot yet be reliably converted into money | Loss of trust, human safety impacts, or reputational erosion |
| Likelihood | Degree of probability that the scenario occurs within a period | Annual probability or frequency of incident occurrence |
| Risk level | Risk assessment outcome combining likelihood, impact, and control context under organizational methodology | Data loss risk rated High due to large impact and notable likelihood |

Lost revenue is not synonymous with total financial impact. If the business avoids certain variable costs when an order does not occur, lost profit margin usually reflects economic impact more accurately. Similarly, costs already within routine budgets should not automatically be counted in full as incident losses; determine the incremental expenses or genuine value lost.

## 3. Financial Loss Categories

A single scenario can generate multiple types of loss simultaneously. Categorization prevents omissions and reduces double-counting.

| Loss Category | Content | Information Security Examples |
|---|---|---|
| Immediate response | Costs of verification, investigation, containment, and incident coordination | Hiring digital forensics specialists, after-hours incident support |
| Recovery and replacement | Costs of restoring data, rebuilding systems, or replacing equipment | Restoring from backups, rebuilding servers, rotating cryptographic keys |
| Business interruption | Lost contribution margin because services or processes cannot operate | Transactions cannot execute while the payment system is down |
| Customer and partner obligations | Refunds, compensation, service credits, or committed support expenses | Transaction fee refunds, support for affected customers |
| Legal and compliance | Counsel fees, investigation costs, claim handling, and financial obligations if established | Legal fees, inquiry response costs, or fines imposed by competent authorities |
| Long-term remediation | Costs of improving controls, architecture, processes, and capabilities | Deploying MFA, network segmentation, changing vendors, or expanding monitoring |
| Customer and market | Future decline in sales or profit from customer churn or reduced trust | Customers switching to another provider after a data exposure incident |
| Internal resources | Additional labor expenses or resources diverted from other work | Overtime, temporary staffing, delaying other projects |
| Long-term financial effects | Cost of capital, insurance terms, fundraising ability, or affected business opportunities | Insurance premiums rising at renewal or partners requiring added security terms |

Not every item can be determined accurately right after an incident. Some obligations are only clarified after investigation, legal review, or customer negotiation. When reliable figures are unavailable, record an estimation range or qualitative description rather than inventing a falsely precise figure.

## 4. Defining Assessment Scope and Timeframe

Before calculating, clearly define the scenario, assets, services, and timeframe under review.

Questions to answer:

- What event occurred: data exposure, ransomware, account takeover, transaction discrepancy, or service disruption?
- Which assets, systems, data, units, and customers are affected?
- Is the scope a department, a service, or the entire organization?
- How long does the incident last, and what are detection, containment, and recovery times?
- To what extent can alternative operations be sustained?
- Do losses arise immediately, during recovery, or persist after service restoration?
- Are there dependencies on vendors, banks, cloud platforms, or partners?

The assessment timeframe can be divided into phases:

| Phase | Reference Timeframe | Typical Impact Types |
|---|---|---|
| Initial response | From detection until the incident is contained | Investigation, containment, emergency support, overtime |
| Recovery | From containment until the service reaches required operating level | Restoration, replacement, manual operations, testing |
| Post-incident stabilization | Subsequent weeks or months | Customer support, complaint handling, clearing backlogs |
| Long-term impact | Subsequent business periods | Customer churn, higher insurance costs, lost business opportunities |

The timeframe must match the scenario and assessment purpose. Do not restrict analysis to system downtime if customer, contractual, or remediation costs continue accruing afterward.

## 5. Methods for Estimating Financial Impact

Multiple methods can be combined depending on available data and risk complexity.

### 5.1. Bottom-Up Method

List individual cost or loss items, determine quantities and unit prices, then sum them. This method fits when operational data, rate cards, invoices, contracts, or specialist estimates exist.

Examples:
- Responder specialist hours multiplied by hourly rate.
- Number of servers needing restoration multiplied by per-server recovery cost.
- Number of customers requiring support multiplied by average support cost.
- Hours of service outage multiplied by lost contribution margin per hour.

The advantage is easy traceability of every assumption. The limitation is potentially overlooking indirect impacts or unidentified loss items.

### 5.2. Top-Down Method

Use aggregate figures such as revenue, profit, operating expenses, contract values, or historical losses to estimate impact. This method is useful when granular data is lacking, though allocation logic and assumptions must be explained.

For example, if a service generates 20% of the business's contribution margin, this share can inform an initial disruption impact estimate. Verify whether the share accurately reflects timing, seasonality, and the ability to shift transactions to alternate channels.

### 5.3. Scenario Analysis

Construct several scenarios of varying severity, such as:

- Low scenario: limited scope, early detection, rapid recovery.
- Baseline scenario: several systems or customers affected, requiring notable recovery and support.
- High scenario: widespread incident, prolonged disruption, sensitive data affected, and significant legal or contractual obligations.

Each scenario must describe conditions, duration, scope, loss items, and assumptions. Do not merely multiply a figure by an arbitrary factor to generate the high scenario.

### 5.4. Historical Data Analysis

Use past incident records, complaints, recovery expenses, outage logs, and audit findings. Adjust when current scale, technology, pricing, or context differs from when the data originated.

### 5.5. Sensitivity Analysis

Vary key assumptions to observe how results shift. For example, calculate impact for outage durations of 2, 4, or 8 hours; lost transaction rates of 10%, 30%, or 60%; or higher recovery costs from hiring external specialists.

### 5.6. Probabilistic Simulation

With sufficiently robust data and suitable loss distributions, organizations may use simulation to estimate loss distributions. This method requires domain expertise, transparent assumptions, and data quality checks. Simulation outputs are not trustworthy merely because they are presented as charts or multiple decimal places.

## 6. Estimating Lost Revenue and Profit

This area is frequently miscalculated. Expected revenue not collected is not automatically an economic loss equal to that full revenue value. Avoided variable costs, transactions deferred to another time, and post-incident sales recovery must be considered.

A simple estimation approach:

```text
Lost contribution margin
= Truly lost revenue
  x Contribution margin ratio
```

Here, truly lost revenue must be determined after deducting transactions deferred and completed later, if supported by evidence.

For example, during a 4-hour outage, a business estimates 3.2 billion VND in transactions could not execute. If 25% of transactions are completed by customers once service is restored, truly lost revenue is 2.4 billion VND. With a 35% contribution margin ratio, estimated lost contribution margin is:

```text
2.4 billion VND x 35% = 840 million VND
```

Do not add both 3.2 billion VND in disrupted revenue and 840 million VND in lost contribution margin as two independent items. Contribution margin is the method used in this example to translate truly lost revenue into economic impact.

Also examine:
- Can transactions shift to another channel?
- Will customers retry after service restoration?
- Do seasonality or peak periods amplify impact?
- Which variable costs are avoided when transactions do not occur?
- Does the incident incur extra costs to fulfill backlogged transactions?

## 7. Direct Losses, Indirect Losses, and Opportunity Costs

**Direct losses** are usually easier to identify because clear invoices or expenditures exist, such as investigation, restoration, and hardware replacement fees.

**Indirect losses** arise through operational or business relationship impacts, such as customer churn, reduced partner collaboration, higher cost of capital, or reduced productivity.

**Opportunity costs** represent the value of other activities or opportunities foregone because resources are diverted to handle the incident. For example, engineering teams must postpone a system upgrade project to recover an attacked platform.

When quantifying indirect losses and opportunity costs, exercise caution regarding causality. Post-incident revenue decline is not necessarily caused entirely by the incident; market conditions, seasonality, or pricing changes may also contribute. Use baselines, comparable cohorts, and clear assumptions to estimate the portion attributable to the event.

## 8. Calculating Gross Loss, Recoveries, and Net Loss

Separate total loss before recoveries from potential offsetting reimbursements. This helps decision-makers see the full scale of impact and avoid relying on uncertain insurance payouts or reimbursements.

A simple governance formula:

```text
Gross loss
= Response costs
+ Recovery costs
+ Lost contribution margin
+ Customer and partner obligations
+ Legal costs and related losses

Estimated net loss
= Gross loss
  - Confirmed or reliably grounded recoveries
```

Recoveries may include vendor indemnities, insurance payouts, or asset recoveries. However, check policy terms, deductibles, coverage limits, notification conditions, and exclusions. Do not record full expected insurance payouts as certain offsets before verification.

Reporting should show separately:
- Gross loss already incurred.
- Additional gross loss expected to occur.
- Recoveries already received.
- Recoveries claimed or not yet confirmed.
- Net loss across confidence levels.

## 9. Distinguishing Inherent, Current, and Residual Impact

In risk assessments, clarify the conditions under which impact is estimated.

- **Inherent impact:** financial consequences of the scenario before accounting for controls that reduce impact or limit scope.
- **Current impact:** consequences estimated accounting for measures currently operating at the time of assessment.
- **Residual impact:** consequences still plausible after accounting for implemented or verified treatment measures.

Not every control directly reduces loss amounts. MFA reduces the likelihood of account takeover; backups and recovery drills can reduce outage duration; network segmentation can limit blast radius. When estimating residual impact, identify which controls reduce consequence scale or duration, and what evidence proves effectiveness.

If a measure is merely planned and not yet implemented or tested, do not treat impact as already reduced as though the control were operating. A projected post-treatment scenario may be recorded, but must remain separate from current state.

## 10. Financial Impact and Risk Treatment Decisions

Financial estimates help compare treatment options, yet they are not the sole basis for decisions. A risk with low expected monetary loss may still be unacceptable if it involves human safety, mandatory obligations, or highly sensitive data.

Treatment options typically include:

| Option | How It Affects Financials | Points to Consider |
|---|---|---|
| Risk avoidance | Stops or changes the risk-generating activity | Cost of halting activity, substitution, or lost opportunities |
| Risk mitigation | Invests in controls to reduce likelihood, scale, or duration of loss | Implementation and operating cost versus reducible loss |
| Risk transfer or sharing | Allocates part of loss via contracts, insurance, or vendors | Payout conditions, limits, exclusions, and liability remaining with the organization |
| Risk acceptance | Continues operations and bears residual risk within authority | Financial tolerance, appetite, timeframe, and contingency plans |

Control costs can be compared against expected loss reduction, yet avoid concluding that any measure costing more than expected loss is unnecessary. Legal obligations, customer expectations, materiality, and catastrophic loss potential may still require implementation.

## 11. Connection to Likelihood and Expected Loss

Financial impact describes consequence scale. To evaluate risk over a period, organizations can combine impact with likelihood.

A simple expected loss estimate:

```text
Expected loss in period
= Likelihood of occurrence in period
  x Financial loss if scenario occurs
```

For example, if annual scenario probability is estimated at 10% and scenario financial loss is 2 billion VND, expected loss under the simple model is 200 million VND/year.

This figure does not mean the organization will certainly lose 200 million VND in a year. In practice, zero loss or a much larger single loss may occur. For multiple occurrences, varying severities, or correlated scenarios, use more suitable models and avoid summing probabilities inconsistently.

Common quantitative concepts:
- **Single Loss Expectancy (SLE):** estimated loss for a single occurrence of the scenario.
- **Annual Rate of Occurrence (ARO):** estimated average number of occurrences per year.
- **Annualized Loss Expectancy (ALE):** expected annual loss, commonly computed as SLE times ARO in simple models.

These models aid comparison and planning, yet output quality depends on data, scenario definitions, and assumptions. Do not present outputs as exact forecasts when frequency and loss severity carry high uncertainty.

## 12. Building a Financial Impact Rating Scale

Organizations can use qualitative or quantitative scales to classify impact. Monetary thresholds must be calibrated to organizational size, revenue, financial capacity, industry, and risk appetite.

Example five-level scale without fixed monetary amounts:

| Level | Reference Financial Description | Indicators |
|---|---|---|
| 1 — Negligible | Minor cost absorbed within routine operating budgets | No material effect on plans or cash flow |
| 2 — Low | Limited incremental cost manageable within unit limits | May require minor budget adjustment or contingency use |
| 3 — Moderate | Loss affects a unit's budget or financial results | Requires unit leadership review and resource reallocation |
| 4 — High | Loss materially affects profit, cash flow, customers, or multiple units | Requires governance escalation, budget and business plan review |
| 5 — Critical | May threaten critical objectives, solvency, major obligations, or organizational continuity | Requires crisis governance activation and top-level decision per authority |

To operationalize the scale, organizations must also specify:
- Monetary thresholds or ratios relative to revenue, profit, capital, or budget.
- Timeframes used to aggregate losses.
- Handling of one-time losses versus recurring losses.
- Assessment rules when multiple impact dimensions differ.
- Escalation rules when mandatory obligations or severe non-financial impacts exist.

Do not apply a single absolute monetary threshold across all organizations. A 1 billion VND loss may be small for a large enterprise yet severe for a small organization. Ratios relative to financial capacity and impact on objectives usually add needed context.

## 13. Calculation Example: Malware Incident Disrupting Sales Service

An online retail business detects malware disrupting its platform for 4 hours. The response team determines the application and several related servers must be isolated, restored, and verified. The business has baseline data on hourly revenue, contribution margin ratio, and response costs.

Illustrative estimates:

| Line Item | Calculation or Basis | Estimated Loss |
|---|---|---:|
| Investigation and response | External specialists and supplemental resources | 450 million VND |
| System recovery | Server restoration, data verification, and reconfiguration | 300 million VND |
| Temporary staffing and operations | Overtime and manual processing | 120 million VND |
| Customer support | Notifications, call center, and inquiry handling | 80 million VND |
| Legal counsel | Obligation assessment and case support | 100 million VND |
| Lost contribution margin | 2.4 billion VND truly lost revenue x 35% | 840 million VND |
| Service credits or rebates | Estimated from commitments and customer records | 150 million VND |
| Margin erosion from customer churn | Separately estimated across affected customer cohort | 250 million VND |
| **Estimated total gross loss** |  | **2.29 billion VND** |

In this example, total gross loss is 2.29 billion VND. The business may hold cyber insurance, yet should only recognize recoveries after reviewing policy terms, deductibles, limits, and insurer confirmation. If an estimated 400 million VND recovery is unconfirmed, report it separately as pending rather than deducting it automatically from gross loss.

Also check for double-counting risk. For example, margin lost from customer churn must be separated from transactions lost during the 4 hours; if the same customer or revenue was already counted in the outage item, do not add it again. Customer support costs must likewise be separated from rebates or service credits.

These figures are illustrative only. In real records, the business must replace assumptions with accounting, sales, operational, and contract data confirmed by relevant owners. Fines, damages, or legal liabilities should only be estimated when supported by valid basis and input from authorized functions.

## 14. Low, Baseline, and High Scenario Analysis

When data is incomplete, present an impact range instead of a single figure. Three scenarios help decision-makers understand result sensitivity.

| Scenario | Assumed Conditions | Interpretation |
|---|---|---|
| Low | Early detection, limited scope, sound backups, working workarounds | Small response and recovery costs; few transactions lost |
| Baseline | Several systems affected, recovery takes hours or days, support and contract handling costs | Reflects plausible situation based on current data |
| High | Widespread incident, sensitive data affected, prolonged recovery, vendor or partner disruption too | Potential for major losses, obligations, and prolonged customer impact |

Each scenario must specify:
- Scope of systems, data, and customers.
- Detection, containment, and recovery durations.
- Level of transactions or operations affected.
- Response, recovery, and related obligation costs.
- Assumptions on ability to fail over to workarounds.
- Items not yet quantifiable and reasons why.

The high scenario should not be constructed by summing all worst-case conditions that cannot occur simultaneously. Ensure assumptions can coexist within a plausible scenario.

## 15. Data and Evidence Supporting Estimation

Assessment quality depends on data sources. Use verifiable figures and state source, timestamp, and scope.

| Data Source | Usable Data | Purpose |
|---|---|---|
| Accounting and finance systems | Expenses, invoices, payroll, revenue, contribution margin | Identify outlays and financial effects |
| Sales systems | Order counts, transaction values, conversion rates, seasonality | Estimate lost or deferred transactions |
| Service monitoring | Outage duration, usage levels, impact scope | Determine duration and scale of impact |
| Incident records | Timelines, actions, resources, and scope | Link losses to the event |
| Contracts and SLAs | Service credits, damages, notification obligations, liability clauses | Assess customer or vendor obligations |
| Legal records | Counsel opinions, claims, inquiries, and applicable obligations | Assess legal costs and obligations |
| Insurance records | Coverage scope, deductibles, limits, and claim status | Assess grounded recoveries |
| BIA and continuity plans | RTO, RPO, minimum operating levels, and dependencies | Estimate disruption and recovery impact |

Each estimate item should document:
- Item name and description.
- Formula or methodology.
- Input figures and sources.
- Timeframe.
- Assumptions and limitations.
- Provider, verifier, and update date.
- Confidence level or uncertainty range.

Avoid presenting an aggregate figure without a breakdown table. When data is insufficient, document estimation ranges, confidence levels, and plans to gather additional data.

## 16. Controlling Bias and Avoiding Double-Counting

Financial assessments can be skewed if items overlap or assumptions are overly optimistic or pessimistic.

Errors to check:

- **Adding lost revenue and lost profit together:** both figures may reflect the same transactions; choose one consistent measure.
- **Double-counting expenses:** the same invoice counted under both response costs and recovery costs.
- **Including routine costs:** placing full existing payroll or infrastructure costs into losses without isolating incremental portions.
- **Ignoring recovered transactions:** treating all transactions during downtime as total losses even when a portion executes later.
- **Unsupported churn estimates:** using churn rates disconnected from data or the affected customer cohort.
- **Deducting insurance prematurely:** treating unconfirmed payouts as guaranteed.
- **Adding full hypothetical fines:** failing to distinguish substantiated liabilities, plausible items, and ungrounded ones.
- **Ignoring timing:** overlooking losses spanning multiple periods or recovery costs escalating over time.
- **Ignoring correlation:** adding losses dependent on the same cause or unable to occur simultaneously.
- **False precision:** stating figures down to the single currency unit when data only supports wide estimation ranges.

An independent review by finance, business owners, or risk management helps catch these issues before submitting for decision.

## 17. Linking Financial Impact to Risk Appetite and Thresholds

Organizations must translate financial impact levels into decision-support criteria. This typically involves:

1. Defining tolerable loss levels aligned with objectives and financial capacity.
2. Approving appetite and limits at appropriate governance levels.
3. Building a financial impact scale with thresholds scaled to the organization.
4. Setting warning thresholds when potential or actual losses approach limits.
5. Defining reporting paths and risk acceptance authorities.
6. Reviewing thresholds when size, revenue, services, or obligations change.

If financial impact exceeds approved limits, accountable owners must escalate and propose options. Do not unilaterally adjust scales or downgrade impact ratings to make a risk appear acceptable.

Financial impact must also be viewed alongside non-financial impacts. An incident may cause small monetary loss yet breach mandatory obligations or severely affect individual data and rights. In such cases, the overall rating must reflect the most severe impact dimension per organizational methodology.

## 18. Roles in Financial Impact Assessment

| Role | Responsibility |
|---|---|
| Risk owner | Accountable for risk record, overall assessment, and treatment proposals |
| Asset or service owner | Confirms scope, criticality, downtime, and business impact |
| Finance | Provides data, validates calculation methods, assumptions, and loss items |
| Information security | Provides technical scenarios, compromise scope, and response options |
| Legal and compliance | Assesses obligations, contracts, claims, and potential liabilities |
| Customer relationship management | Provides affected customer data, refunds, and churn trends |
| Control owner | Evaluates how controls reduce likelihood or consequence scale |
| Approving authority | Decides on resources, options, and risk acceptance within authority |

The person preparing estimates is not necessarily authorized to accept risk. Organizations must specify who supplies figures, who verifies them, and who approves results used for decisions.

## 19. Metrics for Monitoring Financial Impact

Metrics can help organizations track losses and governance quality:

| Metric | Reference Measurement | Meaning |
|---|---|---|
| Gross incident loss | Total confirmed losses before recoveries | Tracks damage scale |
| Net loss | Gross loss minus confirmed recoveries | Tracks impact after offsets |
| Average response cost | Response cost / in-scope incident count | Compares resource demand by incident type |
| Lost contribution margin | Total contribution margin lost to disruptions | Measures business impact |
| Loss ratio to revenue or profit | Loss / selected financial benchmark | Contextualizes loss scale within organization |
| Estimate-to-actual variance | Actual loss vs. initial estimate | Evaluates model and assumption quality |
| Recovery time | Actual time vs. recovery target | Links disruption to cost |
| Insurance recoveries | Amounts received and amounts pending | Tracks recovery level and lag |
| Loss-reduction actions | Percentage of corrective actions closed on time | Evaluates post-incident improvement |

Each metric needs a definition, data source, measurement period, owner, and handling rules for unconfirmed cases. Look beyond total loss alone; analyze root causes, asset types, recovery times, and recurrence trends.

## 20. Common Mistakes

- **Equating revenue with loss:** ignoring variable costs and deferred transactions.
- **Counting direct costs only:** overlooking disruption, customers, contracts, and long-term consequences.
- **Using a single figure without assumptions:** unable to explain or verify calculations.
- **Failing to define timeframe:** missing prolonged impacts after systems recover.
- **Double-counting items:** summing both lost revenue and lost profit for the same transactions.
- **Deducting uncertain insurance:** understating true gross loss.
- **Overly precise estimates:** masking underlying data uncertainty.
- **Ignoring non-financial impacts:** underestimating risks with legal consequences or customer rights impacts.
- **Failing to distinguish actual and potential losses:** misleading leadership reporting.
- **Failing to update post-incident:** retaining outdated assumptions after real data emerges.
- **Missing finance and owner confirmation:** using unverified figures for decisions.

## 21. Financial Impact Assessment Self-Check

When preparing or reviewing an impact assessment, check:

1. Are the scenario, assets, services, and affected scope clearly defined?
2. Have response, outage, recovery, and long-term consequence timeframes been considered?
3. Are direct costs, indirect costs, lost revenue, and lost contribution margin distinguished?
4. Do line items have verifiable formulas, data, sources, and assumptions?
5. Has double-counting among lost revenue, lost profit, rebates, and support costs been avoided?
6. Are gross loss, recoveries, and net loss reported separately?
7. Do low, baseline, and high scenarios have plausible and consistent assumptions?
8. Are uncertainty levels and missing data clearly stated?
9. Is financial impact reviewed alongside legal, customer, operational, and safety impacts?
10. Have the risk owner, finance, and authorized leaders confirmed the results used for decisions?

Financial impact assessment helps organizations understand the economic consequences of a risk scenario and allocate resources proportional to impact severity. When losses are broken down by line item, timeframe, assumptions, and evidence, organizations can compare treatment options, benchmark against risk appetite, and track residual risk more accurately.
