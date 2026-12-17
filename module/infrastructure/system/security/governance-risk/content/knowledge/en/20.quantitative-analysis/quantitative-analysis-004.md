# Annual loss expectancy

Annual loss expectancy (ALE) is an estimate of the average financial loss a risk scenario can cause in one year. ALE helps an organization translate an information security scenario into a monetary figure that can be compared, tracked, and used to discuss control prioritization. The method typically combines three components: the loss of a single occurrence, the annual frequency of occurrence, and the relationship between them.

In the **SECURITY_GOVERNANCE_RISK** module, ALE supports evaluating the financial impact of risk, comparing treatment options, and explaining resource allocation decisions. ALE is an estimation model based on data and assumptions; the result is not an exact prediction of the amount guaranteed to be lost next year. Users must clearly document the scenario, scope, data sources, timeframe, assumptions, and limitations so leadership understands what the number reflects.

## 1. What questions does ALE help answer?

An organization may face many risk scenarios: ransomware disrupting services, administrator account takeover, customer data exposure, vendor outage, or device loss. Each scenario has a different likelihood of occurrence and financial consequence.

ALE helps answer questions such as:

- How much loss can a scenario cause per occurrence?
- How many times might that scenario occur in one year?
- What is the expected loss in one year?
- After implementing a control, by how much might expected loss decrease?
- Is the operating cost of the control commensurate with the estimated loss reduction?
- Which scenario should be prioritized for analysis or escalated to governance level?

ALE is especially useful when comparing scenarios with different characteristics. An infrequent incident that causes severe loss can have an ALE comparable to a frequent incident with minor impact. However, looking solely at ALE can obscure an event with catastrophic consequences or mandatory obligations. Therefore, ALE must be viewed alongside severe impact levels, risk appetite, legal obligations, and the organization's loss-absorption capacity.

## 2. Basic formula

The quantitative model typically uses three metrics:

- **SLE (Single Loss Expectancy):** estimated loss for a single occurrence of the scenario.
- **ARO (Annualized Rate of Occurrence):** occurrence frequency annualized to one year.
- **ALE (Annual Loss Expectancy):** expected loss in one year.

Formula:

\[
\text{ALE} = \text{SLE} \times \text{ARO}
\]

In the traditional SLE model, single-occurrence loss is estimated by:

\[
\text{SLE} = \text{AV} \times \text{EF}
\]

Where:

- **AV (Asset Value):** economic value of the affected asset or operation.
- **EF (Exposure Factor):** proportion of the asset or value under consideration lost in a single occurrence.

Combining the two formulas:

\[
\text{ALE} = \text{AV} \times \text{EF} \times \text{ARO}
\]

Units must be consistent. If AV and SLE are calculated in Vietnamese Dong, ALE also has units of Vietnamese Dong per year. ARO has units of occurrences per year.

The formula is a simplified model. For some scenarios, directly estimating the cost items of an incident is more appropriate than assigning a single asset value and multiplying by EF. Whichever approach is chosen, double-counting the same loss item must be avoided.

## 3. Determining Asset Value (AV)

AV is the economic value associated with the asset or operation affected in the scenario. AV should not be assumed to equal purchase price, book value, or hardware replacement cost. A system may have low hardware value yet support a major revenue-generating process or store data with severe consequences if exposed.

Depending on the scenario, AV may reflect:

- Asset replacement or recreation cost.
- Cost to restore data, applications, or configurations.
- Value of disrupted operations.
- Revenue or contribution margin that could be lost.
- Staffing, investigation, response, and recovery costs.
- Customer support, notification, or remediation costs.
- Substantiated indemnity obligations, penalties, or legal costs.
- Impact on dependent processes and assets.

It is not necessary to add all of the above items into AV. Per-occurrence loss can be estimated directly from cost items. If AV is used, define which value AV represents and which loss items are already reflected in EF. If AV already includes disruption costs, do not add those same costs again in SLE.

For example, the purchase price of a server is 200 million VND, but the server supports the order processing system. One day of downtime can cause lost revenue, manual processing costs, and service level agreement breaches. The server purchase price does not fully reflect the loss in a service outage scenario.

## 4. Estimating Exposure Factor (EF)

EF is the proportion of the value under consideration that could be lost in a single occurrence. EF is typically expressed as a ratio or percentage from 0 to 1 (or 0% to 100%) in the simple model.

\[
\text{EF} = \frac{\text{SLE}}{\text{AV}}
\]

Example:

- AV of the asset and operation is determined to be 1 billion VND.
- An incident is expected to cause loss equivalent to 25% of this value.
- EF = 0.25.
- SLE = 1 billion × 0.25 = 250 million VND.

EF depends on the scenario. The same asset may have different EF values when a device is lost, data is encrypted, information is exposed, or service is disrupted. Do not assign one generic EF to all threats.

When estimating EF, consider:

- Scope of affected assets or data.
- Severity and duration of disruption.
- Recoverability or replaceability.
- Portion of data that could be lost, disclosed, or altered.
- Ability to contain spread to other systems.
- Recovery measures and remediation costs.
- Post-incident obligations and incurred costs.

If data is insufficient to estimate EF well, low, base, and high ranges can be used; clearly record the rationale and verifier. Avoid presenting a figure accurate to the single unit when data only supports a rough estimate.

## 5. Estimating Single Loss Expectancy (SLE)

SLE is the estimated loss for a single occurrence of the scenario. There are two common ways to estimate it:

**Method 1: AV × EF**

Used when the organization can determine the asset or operational value and estimate the loss proportion.

**Method 2: Summing loss items by scenario**

Used when loss is better described by specific cost components, for example:

| Single-event loss item | Estimate |
|---|---:|
| Incident investigation and response | 40 million VND |
| Data and system recovery | 70 million VND |
| Staff overtime and manual processing | 25 million VND |
| Customer support and service remediation | 35 million VND |
| Substantiated indemnity or contractual costs | 30 million VND |
| **Total SLE** | **200 million VND** |

The items are examples only. The organization must identify direct costs, indirect costs, and potential incurred items; avoid adding one loss across multiple lines. Hard-to-quantify impacts such as loss of trust or long-term brand damage can be described separately if no reliable monetary basis exists.

SLE is not necessarily the entire asset value. If an incident affects only a portion of data or a few hours of service, the loss may be smaller than the full asset value. Conversely, indirect losses can far exceed the replacement cost of physical assets.

## 6. Estimating Annualized Rate of Occurrence (ARO)

ARO is the occurrence frequency annualized to one year. It is the average number of occurrences in one year according to the selected model or data, not necessarily the probability of having or not having an incident in the year.

A simple estimation method from historical data:

\[
\text{ARO} = \frac{\text{Number of occurrences in observation period}}{\text{Number of observation years}}
\]

Example:

- Over 5 years, the organization recorded 2 incidents of the same type.
- Estimated ARO = 2 ÷ 5 = 0.4 times per year.
- This can be interpreted as an average of 0.4 incidents per year, equivalent to roughly one incident every 2.5 years if frequency is stable.

ARO can be greater than 1. For example, ARO = 3 means an average of 3 occurrences per year, not a 300% probability.

When estimating ARO, consider:

- Number of incidents in historical data and data completeness.
- Observation timeframe and number of exposed assets or systems.
- Changes in scale, technology, configuration, and protective measures.
- Organizational activity levels, such as transaction counts or user counts.
- Industry information, external data, and expert evaluation.
- Differences between detected incidents, reported incidents, and actual incidents.

Do not use historical incident counts mechanically if the organization has changed significantly. Five years ago there may have been fewer users, a different architecture, or weaker controls than today. Conversely, few internal recorded incidents do not prove ARO is low if detection and reporting capabilities are limited.

## 7. Distinguishing ARO from annual occurrence probability

ARO represents the annualized average frequency. It differs from the probability of at least one event in a year.

If using a Poisson model assuming constant rate and independent occurrences over time, the probability of at least one event in a year can be estimated as:

\[
P(N \geq 1) = 1 - e^{-\text{ARO}}
\]

For example, ARO = 0.2 gives a probability of at least one event in the year under the Poisson assumption of approximately 18.1%, not exactly 20%. This conversion is appropriate only when the model assumption is reasonable; do not use it if data does not support that assumption.

In basic ALE practice, ARO can be used directly to calculate expected loss. Do not call ARO a "probability" when it can exceed 1 or represent multiple occurrences within one year.

## 8. Example of calculating ALE from scratch

An online service company wants to estimate annual loss from a scenario where its order processing system is disrupted by ransomware.

The assessment team determines:

- AV of the related operations and assets: 1.2 billion VND.
- Estimated EF for one incident: 20% (0.20).
- Estimated ARO: 0.4 times per year.

Calculate SLE:

\[
\text{SLE} = 1,200,000,000 \times 0.20
= 240,000,000 \text{ VND}
\]

Calculate ALE:

\[
\text{ALE} = 240,000,000 \times 0.4
= 96,000,000 \text{ VND/year}
\]

The ALE result is 96 million VND per year. The appropriate interpretation is: under current assumptions, the expected average loss from this scenario is estimated at about 96 million VND per year.

It must not be interpreted as meaning the company will definitely lose 96 million VND next year. Actual loss could be 0 in a given year, or much higher if a severe incident occurs. ALE is a long-term expected value under the model, not a maximum loss limit.

## 9. Breaking down SLE into cost items

If AV and EF are hard to determine, the assessment team can estimate SLE from the scenario's cost items. Example of an incident disrupting the system for one day:

| Component | Estimation basis | Loss |
|---|---|---:|
| Server and data recovery | Labor, recovery services, equipment | 65 million VND |
| Operational disruption | Lost contribution margin during downtime | 80 million VND |
| Manual processing | Staff processing orders outside the system | 20 million VND |
| Response and investigation | Specialists, analysis, and technical support | 35 million VND |
| Customer support | Handling complaints and processing requests | 15 million VND |
| **Total** |  | **215 million VND** |

If ARO is estimated at 0.3 times per year:

\[
\text{ALE} = 215,000,000 \times 0.3
= 64,500,000 \text{ VND/year}
\]

When breaking down costs, clearly distinguish which items are incremental costs caused by the incident, which are lost revenue, and which are merely internal shifts. Do not add all lost revenue if part of the orders can be fulfilled after service restoration. Lost contribution margin can be used instead of gross revenue to avoid overstating impact.

## 10. Data and information sources for estimation

ALE quality depends heavily on input data. Combine internal data, external data, and expert judgment.

| Component | Usable data sources |
|---|---|
| AV | Asset inventory, financial records, replacement costs, business impact analysis |
| EF | Incident records, recovery costs, data scope, downtime duration, expert assessment |
| ARO | Incident history, tickets, SOC reports, industry data, vendor data |
| Control costs | Budgets, quotes, staffing, operating, maintenance, and training costs |
| Control effectiveness | Test results, logs, monitoring reports, sampling checks, and post-deployment incident data |

When using internal data, check the definition of "incident," how repeated incidents are logged, observation timeframe, and completeness. If a multi-day event is logged as multiple tickets, determine whether it counts as one incident or multiple occurrences under the model definition.

External data must be examined for industry, organizational scale, technology, geography, timeframe, and incident definition. Do not take rates from another industry or country and apply them directly to the organization without adjustment.

Expert judgment is useful when data is scarce, but record participants, roles, assumptions, rationales, and uncertainty levels. Estimation workshops can be held to agree on value ranges instead of forcing everyone to pick a single number.

## 11. Estimating when historical data is lacking

New organizations, new systems, or new attack types may lack sufficient data to calculate a reliable ARO. In such cases, do not fabricate figures or treat "never occurred" as ARO equal to 0.

The following steps can be taken:

1. Precisely define the event and exposure scope.
2. Gather data from similar systems, the industry, or vendors.
3. Ask multiple independent experts for plausible occurrence frequency ranges.
4. Examine exposure levels, vulnerabilities, threat capability, and control effectiveness.
5. Construct low, base, and high scenarios.
6. Document assumptions, sources, confidence levels, and update timelines.
7. Monitor actual data after the system enters operation.

For example, if no internal ransomware data exists, the team might estimate ARO within a range, such as 0.1 to 0.5 times per year, based on reference data and exposure assessment. This range is an illustrative assumption only; the organization must determine specific scope and rationale before use.

If uncertainty is too large, present qualitative results alongside the ALE range and state clearly that decisions should not rely on a single point estimate.

## 12. Calculating ALE for multiple scenarios

An organization typically has multiple risk scenarios. ALE can be calculated separately for each scenario and aggregated to support an overview of expected loss.

Example:

| Scenario | SLE | ARO | ALE |
|---|---:|---:|---:|
| Sales system disruption | 240 million | 0.4 | 96 million/year |
| Loss of device containing data | 80 million | 0.3 | 24 million/year |
| Vendor account takeover | 500 million | 0.1 | 50 million/year |
| **Illustrative total** |  |  | **170 million/year** |

Currency unit in the table is Vietnamese Dong; ARO is occurrences per year.

Expected values can be summed if each scenario is clearly defined and losses are not double-counted. If one root incident can produce multiple consequences, determine whether it is a single composite scenario or separate scenarios with overlapping losses. Do not double-count response, disruption, or compensation costs.

Total ALE does not indicate the overall loss distribution, maximum loss level, or likelihood of multiple events occurring simultaneously. If scenarios are correlated, the organization needs additional analysis of combined scenarios and concentration risk.

## 13. Sensitivity analysis and estimation ranges

An ALE result changes when AV, EF, or ARO changes. Because inputs are often uncertain, examine how sensitive the result is to each assumption.

Suppose SLE is 240 million VND:

| ARO | ALE |
|---:|---:|
| 0.1 times/year | 24 million VND/year |
| 0.2 times/year | 48 million VND/year |
| 0.4 times/year | 96 million VND/year |
| 0.6 times/year | 144 million VND/year |
| 1 time/year | 240 million VND/year |

The table shows that ALE increases linearly with ARO when SLE is held constant. Similarly, if ARO is held constant, ALE increases linearly with SLE.

Three scenarios can be constructed:

- **Low:** favorable yet substantiated loss and frequency assumptions.
- **Base:** assumptions considered most plausible based on available data.
- **High:** adverse yet plausible assumptions that need to be considered.

Do not pick a low scenario to make an investment look good, or pick a high scenario without explaining its rationale. Clearly state which factors change the result and which decisions are most sensitive to those assumptions.

## 14. Using ALE to compare control options

ALE can support comparing expected loss before and after controls. Re-evaluate SLE or ARO after determining which part of the scenario the control can reduce.

Example before control implementation:

- SLE = 240 million VND.
- ARO = 0.4 times per year.
- Pre-control ALE = 240 million × 0.4 = 96 million VND/year.

After implementing network segmentation, independent backups, and monitoring:

- Estimated SLE decreases to 180 million VND due to reduced scope and recovery time.
- Estimated ARO decreases to 0.2 times per year.
- Post-control ALE = 180 million × 0.2 = 36 million VND/year.

Expected loss reduction:

\[
\Delta \text{ALE} = 96 - 36 = 60 \text{ million VND/year}
\]

This is the expected loss reduction benefit according to the model. Verify that the control actually affects EF/SLE or ARO as assumed, and do not count benefits before deployment, testing, and evidence exist.

## 15. Comparing benefits with control costs

To support investment decisions, ALE reduction can be compared with annualized control costs.

Annualized costs should include:

- Procurement or deployment costs amortized over useful life.
- Licensing, subscription, or service fees.
- Staffing for operations, monitoring, and support.
- Maintenance, updates, testing, and training.
- Integration, vendor management, and incidental costs.
- Operational impact or opportunity cost during deployment.

A reference metric:

\[
\text{Estimated Annual Net Benefit}
= \Delta \text{ALE} - \text{Annualized Control Cost}
\]

In the previous example, if the control has an annual cost of 42 million VND:

\[
60 - 42 = 18 \text{ million VND/year}
\]

Under the example's assumptions, expected loss reduction exceeds annual cost by about 18 million VND. This is neither a guaranteed saving nor a complete financial analysis. Investment horizon, lifecycle, cash flow, uncertainty, transition costs, and non-financial benefits must also be examined.

Do not reject a control solely because its cost exceeds the ALE reduction. A control may be necessary to satisfy legal, contractual, risk appetite, human safety, or licensing obligations. ALE is an input to decision-making, not a replacement for governance authority.

## 16. Distinguishing gross ALE from net loss

Some organizations have insurance, contractual indemnities, or loss-sharing mechanisms. Distinguish:

- **Gross loss:** total loss before accounting for recoveries or transfers.
- **Net loss:** the portion the organization expects to bear after accounting for substantiated recoveries, subject to applicable conditions and limits.

Insurance does not necessarily reduce incident probability or total damage. It may reduce the portion the organization must pay out of pocket if the event is covered and policy conditions are met. Insurance premiums, deductibles, coverage limits, exclusions, and claim processing times must be accounted for separately.

Similarly, a vendor contract containing an indemnity clause does not guarantee the organization will recover full losses. Recoverability depends on terms, liability caps, the counterparty's financial solvency, and evidence.

When reporting ALE, clearly state whether gross or net loss is presented along with assumptions regarding insurance or recoveries. Do not deduct uncertain recoveries as if cash had already been received.

## 17. Limitations of ALE

ALE is a useful model but has limitations that must be understood before use:

- **Incomplete data:** underreported incidents or changing logging practices distort ARO.
- **Hard-to-quantify losses:** reputation, trust, impact on individuals, and business opportunities are difficult to convert to money.
- **Changing frequency:** technology, attack behavior, scale, and controls change over time.
- **Non-uniform losses:** incidents of the same type can have vastly different consequences.
- **Extreme events:** some rare events can cause losses far beyond the average.
- **Cross-scenario correlation:** a single common incident can trigger multiple consequences simultaneously.
- **Model assumptions:** a point figure can create a sense of greater precision than the actual data supports.
- **Non-linear impacts:** losses can spike sharply past a threshold, such as prolonged downtime causing customer churn or breaching critical clauses.

ALE does not replace qualitative assessment, severe scenario analysis, BIA, recovery testing, or compliance risk analysis. For risks with catastrophic consequences and weak frequency data, separately present severe scenarios and the limits of average estimates.

## 18. When should deeper quantitative methods be used?

If the organization has sufficiently good data and needs to understand the loss distribution, deeper quantitative methods can be added, such as multi-tier scenario analysis, Monte Carlo simulation, or probability-distribution loss analysis.

These methods can help answer:

- What range of loss is likely to occur within a year?
- What is the probability of exceeding a specific loss threshold?
- Which scenarios contribute most to the tail of the distribution?
- What is the impact of correlated events or multiple simultaneous incidents?

However, complex models are not automatically more accurate. If input data is weak, simulation may simply generate many numbers from uncertain assumptions. Clearly document distributions, parameters, data sources, validation methods, and model ownership.

For many organizations, scenario-based ALE combined with low/base/high analysis is sufficient for initial prioritization. Increase complexity only when the decision at hand genuinely depends on the additional information.

## 19. Integrating ALE into the risk management process

ALE must be embedded in the overall risk management process, not treated as an isolated spreadsheet without an owner.

A reference workflow:

1. Define objective, assets, and assessment scope.
2. Write specific risk scenarios.
3. Estimate AV or directly break down loss items.
4. Estimate EF and calculate SLE.
5. Estimate ARO from data, reference sources, or experts.
6. Calculate ALE and document assumptions.
7. Conduct sensitivity analysis and adverse scenarios.
8. Identify existing controls and post-control ALE if substantiated.
9. Compare ALE reduction with control costs and other obligations.
10. Present to the Risk Owner and authorized level for option decision.
11. Monitor incidents, controls, and changes to update the model.

~~~mermaid
flowchart TD
    A[Define objective and scenario] --> B[Estimate AV and EF]
    B --> C[Calculate SLE = AV x EF]
    C --> D[Estimate ARO]
    D --> E[Calculate ALE = SLE x ARO]
    E --> F[Analyze assumptions and sensitivity]
    F --> G[Evaluate control options]
    G --> H[Estimate post-control ALE]
    H --> I[Compare ALE reduction with costs and obligations]
    I --> J[Treatment decision per authority]
    J --> K[Monitor data and update]
    K --> A
~~~

Each step requires an accountable owner, data sources, and outputs. If ARO or EF are only preliminary estimates, the record must state this clearly so approvers do not misunderstand reliability.

## 20. ALE worksheet template

The following table can be used to calculate a scenario. Numbers in the example only illustrate the calculation.

| Field | Example value | Notes |
|---|---|---|
| Scenario | Ransomware disrupts order system | Description of event and scope |
| AV | 1,200,000,000 VND | Economic value defined for the scenario |
| EF | 20% | Proportion of loss per occurrence |
| SLE | 240,000,000 VND | AV × EF |
| ARO | 0.4 times/year | Average frequency |
| ALE | 96,000,000 VND/year | SLE × ARO |
| Confidence level | Medium | Based on data and assumptions |
| Risk owner | Service owner | Role responsible for monitoring |
| Assessment date | Record creation date | Must be updated periodically |

Illustrative spreadsheet formulas:

~~~text
SLE = AV * EF
ALE = SLE * ARO
ALE_after = SLE_after * ARO_after
ALE_reduction = ALE_before - ALE_after
Net_annual_benefit = ALE_reduction - Annualized_Control_Cost
~~~

Also store data sources, timeframe, providers, assumptions, estimation method, model version, and approver. A spreadsheet containing only formulas and results without rationale will be difficult to review or reproduce.

## 21. Practical example: Estimating ALE for a data leak incident

An enterprise processes customer records in a CRM system. The scenario is an employee account takeover resulting in unauthorized access or export of data.

The assessment team estimates a single incident could cause:

| Loss item | Estimate |
|---|---:|
| Investigation, response, and remediation | 120 million VND |
| System recovery and data review | 80 million VND |
| Customer support and complaint handling | 60 million VND |
| Substantiated legal and consulting costs | 90 million VND |
| Estimated operational loss and customer churn | 150 million VND |
| **SLE** | **500 million VND** |

The assessment team uses internal data and relevant references to estimate ARO = 0.15 times per year.

\[
\text{ALE} = 500,000,000 \times 0.15
= 75,000,000 \text{ VND/year}
\]

The result is recorded as 75 million VND/year under current assumptions. Because customer churn data remains uncertain, the team also develops low and high scenarios rather than treating 500 million as a certain figure.

After deploying MFA, restricting data export permissions, alerting on large data downloads, and reviewing accounts, the team estimates ARO could decrease. However, account coverage, exceptions, logs, and operating effectiveness must be verified before updating post-control ALE.

## 22. Practical example: Comparing two system protection options

A business system has a current estimated ALE of 120 million VND/year. The organization considers two options:

| Option | Estimated post-control ALE | ALE reduction | Annual cost | ALE reduction minus cost |
|---|---:|---:|---:|---:|
| A: Enhanced monitoring and response | 70 million | 50 million | 30 million | 20 million |
| B: Network segmentation and independent backups | 45 million | 75 million | 55 million | 20 million |

According to the illustrative figures, both options have a similar expected net difference. Option B reduces ALE more, but its cost is also higher. The decision also depends on implementation timeline, operational capability, coverage level, residual risk, vendor dependencies, and mandatory obligations.

If Option A fails to meet the organization's risk threshold, a similar financial difference is not enough to conclude the two options are equivalent. Severe consequences, recoverability, and governance requirements must also be compared.

## 23. Evidence and estimation quality management

For ALE to be reviewable, retain:

- Scenario description and asset scope.
- Method for determining AV, EF, and SLE, or cost breakdown table.
- ARO estimation method and observation period.
- Internal data sources, external data, and expert judgment.
- Assumptions, limitations, and estimation ranges.
- Formulas, spreadsheet version, and aggregation method.
- Sensitivity analysis results.
- Pre- and post-treatment controls along with effectiveness evidence.
- Control costs and annualization method.
- Preparer, reviewer, risk owner, and decision.

Data quality should be reviewed periodically. When incident counts, activity levels, or technology change, ARO and SLE may no longer be valid. Record update dates and re-assessment triggers, such as major incidents, architectural changes, service expansion, or vendor changes.

Do not alter input figures without keeping history and rationale. If results shift significantly between periods, explain whether this is due to changing risk, improved controls, better data, or methodology adjustments.

## 24. Common mistakes

- Treating ALE as the exact amount guaranteed to be lost next year.
- Confusing ARO with a percentage probability and failing to recognize ARO can exceed 1.
- Using hardware book value as AV while ignoring operational impact.
- Assigning one generic EF to multiple different scenarios.
- Calculating ARO from incomplete incident data or inconsistent definitions.
- Treating zero recorded incidents as ARO equal to 0.
- Double-counting lost revenue, profit margin, recovery costs, or indemnities.
- Summing ALE across overlapping scenarios without excluding duplicate losses.
- Picking a point number without documenting assumptions and uncertainty.
- Counting control effectiveness based on undeployed plans.
- Comparing ALE reduction with cost while ignoring mandatory obligations and non-financial impacts.
- Deducting uncertain insurance payouts or indemnities.
- Using a low ALE result to ignore scenarios with extreme consequences.
- Failing to update the model when scale, technology, or threat landscape changes.

## 25. Self-review checklist when calculating ALE

| Question | What to verify |
|---|---|
| Is the risk scenario specific? | Event, assets, scope, and consequences are described |
| Does AV reflect relevant economic value? | Source and calculation method are clearly recorded |
| Is EF tied to the right scenario? | Loss proportion is substantiated and not applied mechanically across scenarios |
| Does SLE avoid double counting? | Loss items are categorized and reconciled |
| Does ARO have clear units and timeframe? | Incident count, observation years, and event definition |
| Is the data sufficiently reliable? | Sources, completeness, changes, and limitations |
| Does ALE use the right formula and units? | SLE × ARO, currency per year |
| Has sensitivity been examined? | Low, base, high scenarios and dominant drivers |
| Have controls been verified? | Design, deployment, operation, and exceptions |
| Are control costs fully accounted for? | Amortized capital, operations, maintenance, and staffing |
| Have obligations and risk appetite been reviewed? | ALE is not used in place of compliance decisions |
| Is evidence reproducible? | Worksheets, assumptions, sources, and reviewer |

## 26. Learning outcomes self-check

After completing the lesson, learners should be able to:

1. Explain ALE and its purpose in quantitative information security risk analysis.
2. Distinguish AV, EF, SLE, and ARO.
3. Calculate SLE from AV × EF or from scenario-based cost items.
4. Estimate ARO from historical data and correctly interpret units of times per year.
5. Calculate ALE as SLE × ARO and explain expected value meaning.
6. Distinguish ARO from the probability of at least one event in a year.
7. Handle missing data using estimation ranges, assumptions, and sensitivity analysis.
8. Calculate ALE across multiple scenarios without double-counting losses.
9. Compare ALE before and after controls while considering annual costs.
10. State limitations of ALE and combine results with appetite, obligations, and non-financial impacts.
11. Retain evidence, data sources, and assumptions so others can review results.

ALE helps bring information security losses into a discussable financial measure, though its usefulness depends on scenario description and the quality of AV, EF, and ARO. When an organization documents assumptions, verifies data, performs sensitivity analysis, and combines ALE with obligations and risk appetite, quantitative figures can support governance decisions transparently and accountably.
