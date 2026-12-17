# Quantitative risk assessment

In information security risk governance, an organization needs to know how much loss a risk could cause, at what likelihood or frequency it might occur, and whether a treatment measure is worth the investment. Qualitative assessment helps rank and communicate risks using levels such as low, medium, and high. Quantitative assessment supplements this with numerical estimates, typically expressed in monetary terms, probabilities, occurrence counts, or interruption durations.

Quantitative risk assessment (*quantitative risk assessment*) uses data, models, and assumptions to estimate the likelihood of occurrence and the magnitude of loss. The results can support comparing control options, budgeting, determining reserve levels, presenting risks to leadership, and monitoring residual risk. Quantitative figures are only useful when the reader understands the data sources, uncertainty intervals, and limitations of the model.

This lesson presents the concepts of probability, frequency, and loss magnitude; how to estimate single loss and annualized expected loss; scenario analysis, loss distribution, and simulation methods; the data collection process; calculation examples; and how to interpret results to support information security risk governance decisions.

## 1. What is quantitative assessment?

Quantitative assessment is the process of estimating risk using numerical values. A simple model can combine:

- **Likelihood or frequency:** With what probability an event may occur within a time period, or on average how many times per year it occurs.
- **Loss magnitude:** If the event occurs, how much damage the organization may suffer.
- **Timeframe and scope:** To which event, service, asset, or the entire organization, and over what time period, the estimate applies.

A basic representation is expected loss:

\[
\text{Expected Loss} = \text{Probability of Occurrence} \times \text{Loss upon Occurrence}
\]

If the probability is calculated for one year and the loss is measured in monetary terms, the result is the expected loss in one year. This is the long-term average value of the model, not the exact amount guaranteed to be lost in the coming year. In an actual year, no event may occur at all; in another year, a very large event or multiple events may occur.

In information security risk governance, loss is not only the cost of replacing equipment or restoring servers. It may include response, investigation, recovery, operational interruption, lost revenue, customer support, legal obligations, contractual requirements, and reputational impact. Loss components must be clearly defined to avoid omissions or double counting.

## 2. When should quantitative methods be used?

Quantitative methods are especially useful when an organization needs to:

- Compare multiple treatment options by cost and expected loss reduction.
- Estimate budgets for controls, insurance, reserves, and response capacity.
- Assess the financial impact of service interruption or data incidents.
- Examine risk concentration across multiple services, vendors, or assets.
- Present risk levels to leadership in a way comparable with financial objectives and risk appetite.
- Track the effectiveness of controls over time.

Not every risk has sufficient data to produce a reliable number. For new, rare risks with very large consequences or dependencies on many hard-to-observe factors, an organization can combine quantitative estimation with qualitative assessment, scenario analysis, and expert judgment. A range of values with explanations is often more useful than a single number that creates a false sense of precision.

Quantitative assessment also does not replace governance decisions. A risk with low expected loss may still be unacceptable if it involves mandatory obligations, human safety, particularly sensitive data, or approved risk limits.

## 3. Basic concepts and metrics

### 3.1. Probability and frequency

**Probability of occurrence** is the likelihood that an event occurs within a defined time period. For example, the probability that a service experiences a severe incident in the next 12 months is estimated at 10%.

**Frequency of occurrence** is the number of times an event occurs per unit of time, typically times per year. For example, a type of incident is estimated to occur on average 0.2 times per year. A frequency of 0.2 times/year does not mean the event occurs exactly 0.2 times in each year; it is a long-term average rate.

The two representations are related but not identical. If a model assumes events occur independently according to a Poisson process with an average rate \(\lambda\), the probability of at least one event in time interval \(t\) is:

\[
P(N \geq 1) = 1 - e^{-\lambda t}
\]

For example, a frequency of 0.2 times/year corresponds to a probability of at least one event in one year of about \(1-e^{-0.2}\), or approximately 18.1%, under the model assumptions above. If events are seasonal, interdependent, or occur in campaigns, the Poisson assumption may not be appropriate.

When recording probability or frequency, always state the time period, scope, and event definition. "A 20% probability" lacks information if it is unknown whether that is 20% in one month, one year, or across the entire system lifecycle.

### 3.2. Loss magnitude for a single event

Loss magnitude (*loss magnitude*) is the value of damage associated with a single event. It can be an estimated value, a value range, or a probability distribution.

Direct losses may include technical investigation, hiring incident response specialists, data recovery, equipment replacement, and system repair. Indirect losses may include lost revenue, reduced productivity, customer support costs, delivery delays, contractual penalties, or legal costs. A single event can generate multiple loss items across multiple units.

It is advisable to distinguish:

- **Primary loss:** Arises directly from the event, such as investigation, recovery, and incident response operational costs.
- **Secondary loss:** Arises from the reactions of customers, partners, regulators, or other parties, such as lost contracts, compensation claims, or complaint handling costs.
- **Tangible loss:** Can be converted relatively directly into money, such as response personnel costs or lost revenue.
- **Hard-to-quantify loss:** Impact on trust, reputation, business opportunities, or long-term consequences. This may require estimation ranges, proxy metrics, or separate qualitative descriptions.

The book value of an asset should not be assumed to be the upper limit of loss. A database may have low accounting book value, yet an incident involving that data can cause far greater legal, customer support, and disruption costs.

### 3.3. Asset value and exposure factor

In a simple loss model, the following can be used:

- \(AV\) (*Asset Value*): The asset value or baseline value used in the estimation.
- \(EF\) (*Exposure Factor*): The proportion of value lost or affected when the event occurs.
- \(SLE\) (*Single Loss Expectancy*): The estimated loss for a single occurrence.

\[
SLE = AV \times EF
\]

For example, if the baseline value is determined to be 4 billion VND and the exposure factor is 30%, the estimated loss for a single event is 1.2 billion VND. The baseline value and factor must have a sound basis; for data incidents, AV may be a composite estimation baseline rather than necessarily the purchase price or accounting value of the server.

### 3.4. Annualized frequency and ALE

**ARO** (*Annualized Rate of Occurrence*) is the average number of occurrences in one year according to the model. **ALE** (*Annualized Loss Expectancy*) is the annualized expected loss:

\[
ALE = SLE \times ARO
\]

For example, if SLE is 1.2 billion VND and ARO is 0.25 times/year, then ALE equals 300 million VND/year. This is the average expectation under the assumptions, not a guaranteed forecast that the organization will spend exactly 300 million VND in the year.

If the organization has multiple non-overlapping loss scenarios, expected loss can be calculated for each scenario and then summed. It must be checked whether an event is counted across multiple scenarios; otherwise, the total will be overstated.

### 3.5. Expected loss and loss distribution

Expected value is a probability-weighted average. It does not reveal the full degree of variability. Two risks with the same expected loss can have very different characteristics:

- Risk A may cause a loss of around 100 million VND almost every year.
- Risk B may occur rarely, but when it does, it can cause losses of tens of billions of VND.

Therefore, in addition to expected value, it is necessary to examine the loss distribution, loss levels at percentiles, the probability of exceeding a threshold, and the likelihood of severe scenarios.

## 4. Data sources and how estimates are formed

Quantitative estimates should be based on multiple data sources, evaluated for reliability and relevance:

| Data source | Can provide | Points to consider |
|---|---|---|
| Internal incident logs | Counts, event types, downtime duration, affected systems | Minor incidents may go unreported; logging practices may change |
| Loss and accounting records | Response, recovery, compensation costs, lost revenue | May omit opportunity costs or hard-to-price losses |
| Operational data | Service downtime, errors, load, latency, recovery time | Needs linking technical metrics to business impact |
| Testing and audit results | Vulnerabilities, control weaknesses, remediation rates | Findings do not automatically equate to incident probability |
| Vendor and insurer information | Loss history, terms, indemnity limits | Scope and contractual conditions may differ |
| Industry and external data | Attack trends, public incidents, market statistics | May differ from the organization's scale, defense capability, and context |
| Expert judgment | Estimates when data is scarce or events are rare | Must record assessors, assumptions, and confidence levels |

When using historical data, check:

- Have events been defined consistently across years?
- Have there been changes in architecture, scale, user count, or dependency levels?
- Were any events missed due to a lack of reporting mechanisms?
- Is the data representative of the service or risk group being assessed?
- Are loss items recorded twice across multiple departments?
- Are there anomalous factors that make historical data unsuitable for extrapolation?

If data is scarce, a low–base–high range can be used. For example, a panel of experts estimates downtime hours in a scenario from 4 to 12 hours, with a base value of 7 hours. Clearly state why the levels were chosen and what factors could change the estimate.

## 5. Common quantitative methods

### 5.1. Scenario-based estimation

Scenario analysis describes a specific situation, then estimates its frequency and loss magnitude. Each scenario must state:

1. Triggering conditions or root causes.
2. The event that could occur.
3. Affected assets, services, and units.
4. Direct and indirect loss items.
5. Frequency or probability within a defined time period.
6. Assumptions, existing controls, and confidence level.

A scenario could be an administrator account takeover, customer data exposure, ransomware disrupting operations, a cloud provider outage, or unrecoverable backups. Scenario analysis is particularly useful when incident data is limited but the organization understands the loss-causing mechanism.

### 5.2. Frequency and loss magnitude models

A model can separate two questions:

- How many times does the loss event occur within a time period?
- What level of loss does each event cause?

Frequency can be estimated from incident history, threat exposure counts, testing results, or expert judgment. Loss magnitude can be estimated from cost items, downtime duration, data volume, number of affected customers, and related obligations.

The FAIR (*Factor Analysis of Information Risk*) model is an approach to analyzing information risk through factors of loss event frequency and loss magnitude. At a high level, this approach helps separate threat event frequency, the likelihood that an event leads to loss, and primary and secondary loss components. When applying a specific model, an organization must use that model's definitions and methodology consistently, avoiding mixing formulas from multiple methods without verifying assumptions.

### 5.3. Loss distribution analysis

Instead of assigning a single value to each event, loss magnitude can be described using a distribution. For example:

- Low loss may occur frequently when incidents are detected early.
- Moderate loss may occur when investigation, recovery, and customer support are required.
- Very large loss may occur when sensitive data is widely exposed or a critical service is down for a prolonged period.

A distribution captures both common cases and the heavy tail with severe consequences. Avoid assuming that losses always follow a normal distribution; information security loss data is typically skewed, with many small values and a few very large values.

### 5.4. Monte Carlo simulation

Monte Carlo simulation uses repeated sampling from input distributions to generate an output distribution. For example, an organization can model:

- Incident frequency per year.
- Downtime hours if an incident occurs.
- Response costs by incident scale.
- Number of affected customers.
- Support, legal, or compensation costs.

In each simulation iteration, the model draws one value from each input distribution, calculates total loss, and repeats this many times. The results can indicate the mean loss, median, 90th percentile, or probability of exceeding a budget threshold.

Monte Carlo does not by itself make a model accurate. Results depend on the quality of input distributions, assumptions about relationships between variables, how rare events are handled, and the number of iterations. If variables are correlated but the model treats them as independent, the results may underestimate concentration risk or cascading risk.

### 5.5. Sensitivity analysis and break-even point

Sensitivity analysis examines how results change when one or more assumptions are varied. For example, expected loss may be sensitive to incident frequency, downtime duration, hourly cost, or the proportion of data affected.

Break-even analysis helps determine the conditions under which a control measure is financially beneficial. If control costs are fixed, the organization can calculate the minimum expected loss reduction required to offset the cost. However, mandatory obligations, contractual requirements, or unacceptable impacts must still be evaluated independently of financial calculations.

### 5.6. Decision trees and option analysis

Decision trees depict choices, possible events, and corresponding outcomes. This method is useful when an organization needs to compare treatment options, such as continuing to operate a legacy system, upgrading, migrating to a new service, or outsourcing.

Each branch must record probability, cost, and outcome. The expected value of an option is calculated as the sum of outcome values multiplied by their respective probabilities. Transition costs, implementation timelines, risks introduced during transition, and long-term maintenance costs must all be included.

## 6. Process for conducting a quantitative assessment

A practical process may include the following steps:

1. **Define objective and scope:** State the decision to be supported, the service or asset being assessed, the analysis horizon, currency unit, and loss scope.
2. **Describe risk scenarios:** Clearly write the cause, event, consequences, and conditions under which the event could occur.
3. **Identify metrics to estimate:** Choose probability or frequency, loss magnitude, downtime duration, event counts, or other indicators.
4. **Collect and verify data:** Combine internal data, external data, and expert judgment; check completeness, consistency, and representativeness.
5. **Select method and model:** Use simple formulas, scenario analysis, loss distributions, simulation, or decision trees depending on complexity and data.
6. **Document assumptions and uncertainty intervals:** Explicitly state assumptions, low–base–high ranges, confidence levels, and unknown factors.
7. **Calculate and verify:** Compute results, verify units, timeframes, summation, double-counting risks, and sensitivity to assumptions.
8. **Compare against criteria and risk appetite:** Evaluate exposure levels, approved thresholds, and authority limits.
9. **Compare treatment options:** Estimate loss reduction, implementation costs, operational costs, and residual risk.
10. **Present, approve, and monitor:** Record the assessor, risk owner, approver, decision, review date, and tracking metrics.

Results must be tied to a specific decision. For example, "ALE of 300 million VND/year" is only input information; the decision may be to invest in controls, accept the risk within authority, request further assessment, or escalate.

## 7. Calculation example: Data exposure risk on an online service

An enterprise operates an online service storing customer data on a cloud platform. The risk governance team needs to estimate annualized loss from an unauthorized data access scenario to compare a measure for improving access rights management.

To illustrate, the team uses a simple model:

- Baseline value used in calculation: 4 billion VND.
- Exposure factor: 30%.
- Estimated loss event frequency: 0.25 times/year.

**Step 1: Calculate single loss expectancy.**

\[
SLE = AV \times EF = 4,000,000,000 \times 30\% = 1,200,000,000
\]

SLE is 1.2 billion VND per event under the selected assumptions.

**Step 2: Calculate annualized loss expectancy.**

\[
ALE = SLE \times ARO = 1,200,000,000 \times 0.25 = 300,000,000
\]

The estimated ALE is 300 million VND/year. A frequency of 0.25 times/year is a model average, not a guarantee that an event will occur exactly once every four years.

**Step 3: Estimate after control implementation.**

The enterprise evaluates access rights controls, periodic reviews, and anomalous access alerting. The team estimates post-control values:

- Baseline value remains 4 billion VND.
- Exposure factor decreases to 22.5%.
- Loss event frequency decreases to 0.10 times/year.

\[
SLE_{\text{after}} = 4,000,000,000 \times 22.5\% = 900,000,000
\]

\[
ALE_{\text{after}} = 900,000,000 \times 0.10 = 90,000,000
\]

Expected loss decreases from 300 million to 90 million VND/year, a reduction of 210 million VND/year according to the model.

**Step 4: Compare with control cost.**

Assume the annual cost to operate and maintain the measure is 120 million VND. The expected loss reduction exceeds the annual cost by 90 million VND. Considering the simple financial model alone, the option has a positive net expected benefit.

| Metric | Before control | After control |
|---|---:|---:|
| AV | 4 billion VND | 4 billion VND |
| EF | 30% | 22.5% |
| SLE | 1.2 billion VND | 900 million VND |
| ARO | 0.25 times/year | 0.10 times/year |
| ALE | 300 million VND/year | 90 million VND/year |

The calculation above is illustrative only. Baseline value, exposure factor, frequency, and control costs must be verified against the real-world context. The assessment team must also examine whether a control simultaneously reduces both frequency and loss magnitude, avoiding counting the same impact twice.

Beyond financial benefit, the enterprise must consider data protection obligations, contractual requirements, customer impact, and risk appetite. If residual risk exceeds approved limits, the responsible owner must escalate according to process even when the cost-benefit calculation appears favorable.

## 8. Assessing inherent risk and residual risk

Quantitative assessment can be performed before and after accounting for controls:

- **Inherent risk (*inherent risk*):** Estimated risk level before accounting for the effectiveness of existing controls.
- **Current risk:** Estimated exposure level with controls currently deployed and supported by operational evidence.
- **Residual risk (*residual risk*):** The risk level that remains after applying selected treatment measures.
- **Expected post-treatment risk:** A future estimate based on the assumption that new measures will be deployed and operate as designed.

Expected post-treatment risk must not be treated as confirmed residual risk. After controls are deployed, design, coverage, and operating effectiveness must be tested, and data and estimates updated accordingly. If controls do not perform as expected, the residual risk level must be adjusted.

When comparing before and after controls, the same scenario definition, scope, currency unit, and time period must be used. If scope or assumptions change, the report must explain this so readers do not mistake a model change for control effectiveness.

## 9. Uncertainty, limitations, and interpretation

Quantitative estimates always contain uncertainty. Some common sources of uncertainty include:

- **Lack of data:** Events that are rare or have never occurred in the organization.
- **Underreporting:** Minor incidents, near misses, or internal errors not fully recorded.
- **Changing context:** Technology, vendors, user counts, and attack tactics change.
- **Model assumptions:** Relationships between variables, input distributions, and loss calculation methods may not accurately reflect reality.
- **Hard-to-price losses:** Reputation, trust, business opportunities, and legal consequences may be difficult to convert into monetary terms.
- **Correlation and dependencies:** One event may trigger multiple other events or affect multiple services simultaneously.

Estimation ranges and confidence levels should be presented. For example: "Loss for a single event is estimated in the range of 0.8–2.0 billion VND; base value 1.2 billion VND; medium confidence due to limited internal data." This presentation shows decision-makers both the scale and the quality of the information.

Several distribution metrics can be useful:

- **Mean:** The expectation of the loss distribution; when using historical data, it can be estimated by the arithmetic average of relevant observations.
- **Median (P50):** The level that 50% of simulation outcomes do not exceed.
- **P90 percentile:** The level that 90% of outcomes do not exceed according to the model.
- **Probability of exceedance:** The likelihood that loss exceeds a chosen budget level or limit.

P90 does not guarantee that losses will be below that value in 90% of all circumstances. It is only meaningful under the data, distributions, and assumptions of the model being used. For risks with heavy tails, extreme scenarios and the organization's capacity to absorb losses must also be examined.

Results should not be presented as if every value were accurate to the single currency unit. Round appropriately to match data quality, state units clearly, and avoid using many decimal places when input estimates are only preliminary.

## 10. Comparing treatment options and control effectiveness

When comparing options, consider at least:

- Reduction in event probability or frequency.
- Reduction in loss if the event occurs.
- Initial capital expenditure and recurring operational costs.
- Implementation timeline and risks during transition.
- Impact on performance, user experience, and business operations.
- Legal, contractual, and mandatory requirements.
- Residual risk level and acceptance authority.

A simple calculation of expected financial benefit:

\[
\text{Annual Net Benefit} =
\text{ALE Reduction} - \text{Annual Control Cost}
\]

If multi-year comparison is needed, cash flows over time can be calculated and discounted to present value. Treatment of inflation, discount rate, one-time deployment costs, operating costs, and control lifespan must be consistent.

Financial outcome is not the sole criterion. A measure may need to be deployed due to mandatory obligations, contractual conditions, or risk exceeding appetite, even if expected financial benefit is difficult to prove. Conversely, a control with positive expected benefit on paper still requires verification of feasibility and real-world effectiveness.

## 11. Records, evidence, and reporting

A quantitative assessment record may store the following information:

- Risk ID, scenario name, objective, assets, services, and assessment scope.
- Risk owner, assessor, data providers, and approver.
- Event definition, time period, currency unit, and calculation basis.
- Data sources, collection timestamps, cleaning methods, and handling of missing data.
- Formula or model, tool version, and simulation configuration if applicable.
- Input values, low–base–high ranges, distributions, and assumptions.
- Key outputs, percentiles, exceedance probabilities, and sensitivity analysis.
- Inherent, current, expected post-treatment, and confirmed residual risk levels.
- Treatment options, costs, expected benefits, decision, and rationale.
- Evidence such as incident logs, invoices, recovery records, test results, contracts, and approval minutes.
- Assessment date, next review date, and re-assessment trigger events.

Reports for leadership should answer: which scenario is being assessed; what level of loss could occur; what data and assumptions the numbers rely on; what the level of uncertainty is; which option is recommended; and who holds decision authority. Numerical tables must include units, timeframes, and footnotes, avoiding isolated numbers divorced from context.

## 12. Common pitfalls

- **Confusing probability with frequency:** Probability is likelihood within a time period; frequency is average count per unit of time.
- **Not specifying a time period:** A figure of 10% is meaningless without knowing whether it applies to a month, a year, or the service lifecycle.
- **Using a single loss value:** Ignores variability and high-loss scenarios.
- **Underestimating indirect losses:** Calculating only technical costs while forgetting disruption, customer support, contracts, and legal costs.
- **Inappropriate data extrapolation:** Using outdated data or industry data without adjusting for organizational context.
- **Creating false precision:** Reporting overly detailed numbers even when inputs are rough guesses.
- **Ignoring correlation:** Treating interdependent systems or events as independent, understating cascading losses.
- **Double-counting losses:** Recording the same cost across multiple scenarios or multiple units.
- **Treating control benefits as guaranteed:** Using pre-deployment expected effectiveness as verified results.
- **Using ALE as the entire decision:** Looking only at the average while ignoring mandatory obligations, extreme loss levels, and risk appetite.

## 13. Self-check

Before presenting a quantitative assessment, ask yourself:

1. Have the objective, scope, time period, and currency unit been defined?
2. Is the risk scenario clearly described and distinguishable from past incidents?
3. Is probability or frequency being used? Are the definition and time period clear?
4. Have direct, indirect, primary, and secondary loss items been considered?
5. Is the data representative, complete, and checked for potential double counting?
6. Are assumptions, estimation ranges, and confidence levels documented?
7. Does the model account for dependencies, severe scenarios, and critical limits?
8. Has post-control risk been verified with operational evidence?
9. Are results compared against risk appetite, obligations, and approval authority?
10. Can decision-makers trace from results back to data, models, and accountable owners?

**Applied exercise:** An online payment system may be disrupted by a configuration error or a vendor outage. Construct two scenarios: a short disruption and a prolonged disruption. For each scenario, define the annual frequency or probability, loss items, low–base–high ranges, and data sources to collect. Calculate expected loss based on your assumptions, then propose one control measure and estimate the loss reduction. State clearly which assumption has the greatest impact on the result and what data needs verification before submitting for approval.

Quantitative assessment is valuable when it clarifies the scale and uncertainty of risk, helps compare options, and supports accountable decision-making. Every result must be tied to data, assumptions, scope, and an approver so that it can be audited, updated, and used in subsequent governance cycles.
