# Limitations of quantification

Risk quantification helps organizations express likelihood and consequences numerically to compare options, allocate resources, and justify decisions. However, a number does not automatically make an assessment accurate. Data may be missing, rare events are hard to observe, indirect impacts are hard to convert into money, models may omit dependencies, and assumptions may cease to hold when environments change. Presenting an estimate as a certain fact can create a false sense of security or misdirect priorities.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, defining risk appetite, assessing impact, selecting response measures, to monitoring residual risk. Understanding the limitations of quantification enables responsible use of results: knowing what data and assumptions a number rests on, what cannot yet be measured, how uncertain it is, and when to combine with qualitative assessment, expert scenarios, or governance judgment.

## Learning objectives

After this lesson, learners can:

- Explain why quantitative results always have limitations and are not certain forecasts.
- Distinguish calculation precision from reliability of data, assumptions, and models.
- Identify limitations caused by missing data, rare events, reporting bias, and environmental change.
- Analyze challenges in converting non-financial or cascading impacts into monetary terms.
- Recognize risks arising from assumptions of independence, correlation, aggregation, and modeling.
- Use value ranges, sensitivity analysis, scenarios, and qualitative assessment to express uncertainty.
- Present quantitative results alongside assumptions, limitations, confidence levels, and implications for decisions.

## 1. Risk quantification and what it can tell us

**Quantitative risk analysis** uses figures, probabilities, frequencies, loss magnitudes, or outcome distributions to estimate risk. In information security, an organization can estimate incident counts in a timeframe, average cost per incident, annualized expected loss, downtime duration, or financial impact of a scenario.

For example, an organization estimates that a service outage incident could cause 400 million VND in direct loss and occur at an average frequency of 0.5 times per year. Multiplication yields an annualized expected loss of 200 million VND. This figure can help compare control options, but does not mean the organization will definitely lose 200 million VND each year. In reality, years may pass with no incidents, or a single incident may cause far larger losses.

Quantification is useful when:

- Sufficiently relevant data exists to estimate frequency, likelihood, or consequences.
- Options need comparison across the same scope and assumptions.
- The organization needs to understand plausible loss ranges or allocate resources.
- Results can support budgeting, reserve levels, insurance, or treatment prioritization decisions.
- Assumptions and limitations can be disclosed and scrutinized.

Quantification is often less reliable when data is too sparse, events change rapidly, scope is unclear, non-financial consequences dominate, or models cannot capture key dependencies. Even then, results can provide a perspective, provided uncertainty is clearly shown and other methods are added.

## 2. Accurate arithmetic does not equal reliable results

A spreadsheet can multiply, divide, and sum numbers accurately to many decimal places. Yet if inputs are mere guesses, scopes are inconsistent, or assumptions are wrong, the result remains unreliable. Distinguish at least four aspects:

| Aspect | Question | Example limitation |
|---|---|---|
| Calculation accuracy | Are formulas and arithmetic executed correctly? | Wrong formulas, inconsistent currency units, or double-counted loss items |
| Data quality | Is data complete, properly scoped, reliable, and representative? | Only logged incidents are recorded, omitting minor events or indirect losses |
| Model appropriateness | Does the model accurately describe the risk mechanism? | Assuming incidents are independent when they share a single vendor dependency |
| Uncertainty level | How much can results shift when assumptions or context change? | Frequency and loss costs can only be estimated within a wide range |

A result with many decimal places does not necessarily possess high accuracy. If data only supports estimating loss between 100 and 300 million VND, presenting 197,438,215 VND creates false precision. Presentation should reflect data quality, such as using value ranges, rounding levels, or scenarios.

## 3. Limitations from incomplete or unrepresentative data

### Lack of historical data

Many organizations lack a long enough or detailed enough incident history to estimate probability and loss. Logs may be retained briefly; minor incidents go unreported; response costs are booked across different departments; or incident classification changes over time.

If an organization has never recorded a ransomware incident, one cannot conclude the probability is zero. The event may simply not have occurred yet, gone undetected, been misclassified, or gone unreported. Zero observed incidents in a sample does not mean zero risk.

### Data from other organizations is hard to apply directly

Industry or third-party data can supplement information, but organizations differ in scale, sector, architecture, maturity, data scope, and loss accounting practices. An industry incident rate is not automatically the probability for a specific organization.

When using external data, check:

- Surveyed audience and sampling method.
- Observation timeframe, geography, and industry sector.
- Incident definition and frequency calculation method.
- Scope of losses included in the data.
- Similarity to the organization's assets, technology, and processes.
- Sources, methodology, and disclosed limitations of the data.

### Underreporting and selection bias

High-loss incidents are reported more readily than minor ones; reputation-sensitive incidents may not be shared; organizations with strong monitoring detect more events than those with weak monitoring. Consequently, observed incident counts are shaped by detection capability and reporting culture, not just actual risk levels.

For example, after deploying better monitoring, recorded alerts and events increase. That does not necessarily mean risk increased; the organization may simply be seeing more of what was previously missed.

### Heterogeneous data

Departments may use different classifications and units of measurement. One group measures downtime from when customers lose access; another measures from when IT confirms the incident. One department includes internal labor costs, while another counts only external contractor fees. Without normalizing definitions, comparisons can be flawed.

### Outdated data and technology shifts

Attack patterns, system configurations, vendor dependencies, and data values change over time. Data from before an organization migrated to the cloud or deployed strong authentication may no longer represent the current environment. Conversely, a recent change can rapidly elevate risk despite very few historical incidents.

### How to handle data limitations

- Document sources, timestamps, scope, definitions, and collection methods.
- Separate observed data, estimated data, and expert assumptions.
- Standardize classification and loss calculation before comparing.
- Note explicitly that undetected or unreported events may be missing.
- Cross-check with multiple independent sources where possible.
- Present value ranges and confidence levels instead of a single point estimate.
- Plan data improvements and re-examine the model when environments change.

## 4. Limitations when estimating frequency and probability

### Rare events are hard to estimate

Events such as deliberate sabotage, widespread outages, encryption key loss, or simultaneous multi-vendor failures can be very rare yet cause severe consequences. Short data histories are usually insufficient to estimate probabilities of rare events. If an event has not occurred in ten years of observation, one cannot deduce with certainty that it will not occur in the next ten years.

### Historical frequency does not guarantee future frequency

Past frequency can shift when attackers adapt tactics, the organization deploys new controls, systems expand, or vendors alter services. A frequency estimate must state its timeframe and applicable conditions.

### Difficulty determining the denominator

To calculate a rate, one must know the total number of opportunities or exposed subjects. For instance, account incident counts must be placed in the context of account count, login attempts, privileged sessions, or user count. If the denominator shifts unrecorded, trends can mislead.

### Subjective probability

When data is scarce, experts may estimate probabilities from experience. This is useful information, though subject to cognitive biases, optimism or pessimism, recent events, and organizational pressure. Record who provided the estimate, rationale, scope, value range, and disagreements among experts.

### Do not confuse probability with certainty

A probability like 10% is the output of a model or judgment under specific conditions. It does not mean the assessor knows precisely that the event will occur at that rate. When estimation basis is weak, frame it as a high-uncertainty estimate.

## 5. Limitations when quantifying impact and loss

### Difficulty converting all consequences to money

Some impacts can be estimated relatively directly, such as lost revenue, incident response consultant fees, hardware replacement, or data recovery. However, many consequences are difficult to convert reliably into money:

- Loss of customer and partner trust.
- Impacts on privacy, reputation, or individual rights.
- Loss of trade secrets or future competitive advantage.
- Disruption of essential services or impacts on human safety.
- Long-term damage to brand and talent attraction.
- Legal, social, or reputational fallout hard to determine immediately post-incident.

Inability to price accurately does not mean those impacts are unimportant. Qualitative scales, separate metrics, unacceptable thresholds, or supplemental scenario descriptions can sit alongside monetary estimates.

### Direct and indirect losses

Direct losses can include investigation, recovery, replacement, consulting, and refunds. Indirect losses can include future lost revenue, customer churn, delayed product launches, opportunity costs, and management time. Indirect losses are often harder to tie causally and bound over time.

Counting both lost revenue and lost profit without distinguishing them causes double counting. Counting revenue while ignoring variable costs no longer incurred can also distort estimates. Define line items and calculation methods clearly.

### Distinguishing cost, loss, and asset value

Asset replacement value does not necessarily equal loss when the asset is lost. Buying a new server differs from the loss caused by service downtime. Data value is not only re-entry cost; data may be irreplaceable or hold competitive value. Avoid substituting one metric for another without explanation.

### Prolonged and cumulative impacts

An incident can cause immediate loss and multi-month lingering impacts. Investigation, litigation, remediation, supplemental monitoring, and customer churn costs can materialize at different times. Estimates must specify timeframe, scope, and handling of future costs.

### Difference between gross loss and net loss

Gross loss is total damage before accounting for appropriate offsets. Net loss may consider insurance, indemnities, or recoveries, though actual receipt of offsets depends on contract terms, policy limits, exclusions, and counterparty solvency. Do not deduct full insurance value from estimates without verifying payout conditions and timelines.

## 6. Limitations of expected loss metrics

A simple quantification approach often uses:

- **SLE (Single Loss Expectancy):** estimated loss for a single event occurrence.
- **ARO (Annualized Rate of Occurrence):** estimated occurrence frequency per year.
- **ALE (Annualized Loss Expectancy):** annualized expected loss, typically computed as SLE multiplied by ARO.

For example, if SLE is estimated at 300 million VND and ARO at 0.4 times per year, ALE is 120 million VND per year. This is an expected value under chosen assumptions, not money guaranteed to be lost each year.

### Expected value masks loss distributions

Two scenarios with identical ALE can have very different loss structures:

| Scenario | Average frequency | Loss per occurrence | Illustrative ALE |
|---|---:|---:|---:|
| A: Minor, recurring incidents | 4 times/year | 30 million VND | 120 million VND/year |
| B: Severe, rare incident | 0.1 times/year | 1.2 billion VND | 120 million VND/year |

Although their ALE values match, scenario B can cause a liquidity crisis, prolonged disruption, or larger legal fallout. Comparing only expected values can overlook single-event severity and reserve requirements.

### Stable frequency assumption

Simple ALE generally assumes frequency and average loss remain sufficiently stable over the analysis horizon. That may fail when technology, transaction volumes, exposure levels, or threats shift. State the analysis period and validity conditions clearly.

### Representative single-loss assumption

Average SLE can obscure differences between small incidents and very large ones. If the loss distribution is strongly skewed, the mean may poorly describe either typical experience or extreme scenarios. When data permits, examine distributions, quantiles, low/base/high scenarios, and maximum plausible loss.

### Do not treat ALE as a fixed budget

ALE supports comparison, not automatic optimal budgeting. Decisions also depend on risk appetite, cash flow, loss-absorption capacity, mandatory obligations, control effectiveness, and deployment costs. A risk with low ALE may still be unacceptable if consequences breach obligations or severely harm people.

## 7. Limitations of models and assumptions

Quantitative models simplify reality to make calculation possible. Every model selects input variables, relationships, scope, and assumptions; omitted elements can substantially affect outcomes.

### Models do not cover every risk mechanism

A model may focus on data loss incidents while omitting abuse of legitimate privileges, insider fraud, process errors, or subcontractor risks. If the input scenario catalog is incomplete, even accurate arithmetic cannot capture full exposure.

### Independence assumptions can fail

Many calculations assume events are independent. In practice, one incident can raise the likelihood of others. For example, compromising a central identity account can simultaneously affect email, admin systems, source repositories, and cloud platforms. Treating each system as an independent risk can understate total risk.

### Correlation shifts by situation

Two events may have little correlation during normal operations yet become strongly dependent in a crisis. One vendor may simultaneously supply infrastructure, backups, and monitoring; when that vendor suffers a widespread outage, multiple defense layers degrade together. Models must examine common dependencies and extreme situations.

### Models may miss behavioral adaptation

Attackers and users adjust behavior when controls change. A new measure may reduce one event type while shifting activity toward another vulnerability. Models based on historical behavior may not predict this adaptation.

### Model error

Model error arises when structure, relationships, or assumptions poorly describe the phenomenon. For instance, applying a normal distribution to heavy-tailed losses can underestimate the probability of huge losses. Adding more variables or running complex simulations does not automatically fix a flawed model structure.

### Model and spreadsheet risk

Formula errors, unit mismatches, cell references, data versions, edit permissions, and spreadsheet copying can corrupt results. Custom-built models require an owner, methodology documentation, independent verification, version control, and change management.

## 8. Uncertainty: what cannot be eliminated by a number

Quantification must distinguish sources of uncertainty to select proper handling.

### Aleatory uncertainty

Aleatory uncertainty stems from inherent event variability. For instance, daily malicious request counts vary even when systems and controls stay unchanged. This uncertainty is typically described via distributions or variation ranges.

### Epistemic uncertainty

Epistemic uncertainty stems from incomplete data, knowledge, or models. For example, an organization may not know exactly where a vendor stores backup copies or may lack long-term recovery time data. This uncertainty can be reduced by gathering more evidence, improving monitoring, or testing.

### Scope and definition uncertainty

Parties may disagree on what "incident," "outage," "loss," or "critical service" means. If scope and definitions are inconsistent, quantitative outputs cannot be reliably compared.

### Future uncertainty

Changes in technology, law, markets, attack behavior, and vendor relationships create uncertainty that past data cannot fully resolve. Consider future scenarios and re-evaluation triggers.

### Expressing uncertainty

- Use low–base–high ranges when rationales can be explained.
- Record confidence levels or data quality using consistent criteria.
- Clearly state key assumptions and high-impact variables.
- Separate observed data from expert estimates.
- Highlight unknowns and verification plans.
- Avoid using a single point score when output ranges are wide or heavily assumption-dependent.

## 9. Sensitivity analysis and scenarios

Sensitivity analysis examines how outputs change when one or more inputs vary. It does not eliminate uncertainty, but highlights which assumptions matter most and where data needs improvement.

### One-way sensitivity analysis

Hold other variables constant and vary one input, such as incident frequency, downtime duration, or hourly cost. If outputs shift dramatically, that variable requires careful verification.

For example, outage loss depends on affected hourly revenue or profit and outage hours. If estimated recovery time shifts from 2 hours to 12 hours, loss outputs can rise sharply. The organization needs recovery testing to strengthen its basis rather than picking a convenient duration.

### Low, base, and high scenarios

Scenarios help depict different conditions:

| Scenario | Illustrative conditions | Usage |
|---|---|---|
| Low | Narrow impact scope, early detection, rapid recovery | Examine favorable yet plausible cases |
| Base | Conditions typically expected based on available evidence | Support primary planning and option comparison |
| High | Broad propagation, slow detection, or simultaneous dependency failures | Test absorption capacity and redundancy needs |

The high scenario should not be an unsubstantiated fantasy; state the conditions that could trigger it. Likewise, the low scenario must not assume every control always works perfectly.

### Monte Carlo simulation

When reasonably sound input distributions exist, Monte Carlo simulation samples repeatedly to estimate an output distribution rather than just a mean. This helps inspect threshold exceedance probabilities or outcome ranges, though it relies heavily on distribution choice, parameters, and variable relationships. Running many iterations does not make flawed assumptions right.

### Plausible extreme scenario analysis

Organizations should examine rare yet high-impact situations, such as losing a cloud region, a critical vendor outage, privileged account takeover, or unrecoverable backups. The aim is to test absorption capacity and response plans, not necessarily to assign an exact probability when data is absent.

## 10. Limitations when aggregating multiple risks

Leadership often wants to know the organization's or portfolio's total risk level. Summing figures can create an illusion of easy comparison, yet aggregation can obscure relationships and special impacts.

### Overlapping risks

One incident may appear in multiple risk entries, such as service disruption risk, data loss risk, and vendor risk. If each entry counts the entire same loss item, the total will be double-counted. Define shared events, distinct consequences, and allocation rules.

### Dependent and correlated risks

Expected values cannot always be summed as if events were independent. A common cause can trigger multiple consequences simultaneously. When data cannot model correlation, state limitations clearly and use concentration scenarios or dependency analysis.

### Averages obscure extreme risk

Total expected loss may look low while a single scenario could exceed the organization's absorption capacity. Examine large loss tiers, percentiles, liquidity limits, recovery times, and appetite thresholds as well.

### Inability to sum all impact types directly

Financial loss, downtime duration, number of affected individuals, and reputational decline have different units. Do not add them into an arbitrary score without an approved conversion methodology. Dimensions can be presented side by side so decision-makers see the full impact.

### Ranking is not an absolute priority order

A risk with a higher quantitative score does not automatically take priority over another. Mandatory obligations, human impact, appetite-breaching risks, or severe disruption potential may demand higher priority even with lower expected values.

## 11. Limitations when comparing control costs and benefits

Quantitative analysis is often used to compare control implementation cost against expected loss reduction. This approach is useful but carries limitations.

### Control effectiveness is hard to measure accurately

A solution may reduce probability, reduce impact, boost detection, or shorten recovery. These effects are hard to convert into a single risk-reduction percentage without data or testing. Do not assume a tool reduces risk by 80% based solely on vendor claims.

### Costs extend beyond purchase price

Control costs can include procurement, deployment, integration, training, operations, monitoring, upgrades, transition disruption, and opportunity costs. Comparing only license fees against ALE yields an incomplete conclusion.

### Benefits can lie outside expected loss

Controls can support compliance, increase customer trust, improve auditability, shorten handling times, and aid multiple processes. Part of the benefit cannot be priced accurately in money yet remains meaningful.

### Risk persists even after controls are deployed

Controls rarely eliminate risk entirely. Residual risk must be estimated and checked against approved appetite or thresholds. Before-and-after comparisons must use the same scope, definitions, and assumptions to avoid false conclusions.

### Mandatory compliance is not purely an ROI exercise

Certain legal, contractual, or policy requirements must be satisfied. Organizations cannot automatically reject a control solely because estimated financial benefit is lower than cost. Decisions must consider obligations and authority, not payback math alone.

## 12. Combining quantitative and qualitative approaches

Quantitative and qualitative methods answer different questions and complement each other.

| Method | Strengths | Limitations |
|---|---|---|
| Quantitative | Supports numerical comparison, loss estimation, and variability analysis | Depends on data, models, and assumptions; hard to quantify non-financial impacts |
| Qualitative | Usable when data is scarce; expresses impact, context, and expert judgment | Subject to bias; rating scales easily interpreted differently |
| Scenario-based | Clarifies conditions, event chains, and consequences | Depends on scenario construction quality; does not automatically yield exact probabilities |
| Hybrid assessment | Combines numbers with context, assumptions, and judgment | Needs consistent rules to avoid cherry-picking methods favoring desired conclusions |

### When to prioritize qualitative assessment?

- Data is too sparse or unreliable to compute probabilities.
- Events are novel, rare, or unobserved within the monitoring window.
- Main impacts involve people, privacy, reputation, or hard-to-price obligations.
- Models cannot capture dependencies and propagation conditions.
- Rapid decisions are needed during incidents or amid incomplete data.

### When does quantification add high value?

- Historical data and consistent definitions exist.
- Options can be compared over the same scope.
- Inputs and assumptions can be verified or tested.
- Variable sensitivity of outputs can be analyzed.
- Decision-makers need cost, loss, or resource estimates.

### Do not force every risk into a single number

If an impact cannot be reliably priced, present it separately rather than inventing an arbitrary figure. A report can display estimated financial loss, downtime duration, affected individuals, and related obligations in separate columns. This presentation preserves critical information without masking differences across impact types.

## 13. Quality control for quantitative models

Models must be governed as decision-support tools. Organizations should define who builds, who reviews, who approves, and when re-validation is required.

### Model documentation

Documentation should describe:

- Purpose, scope, and types of decisions supported.
- Definitions of events, losses, frequencies, and timeframes.
- Data sources, collection dates, and missing data handling.
- Assumptions, distributions, parameters, and inter-variable relationships.
- Formulas, calculation methods, and measurement units.
- Limitations, non-applicability conditions, and uncertainty levels.
- Verification results, reviewer, and model version.

### Input data verification

Check completeness, accuracy, consistency, representativeness, and traceability. Verify whether data suffers from double counting, missing events, definition shifts, or distortion from an abnormal period.

### Formula and implementation checks

Reconcile formulas against methodology documentation, verify units, references, boundary conditions, and edge cases. For spreadsheets, protect formula ranges, restrict edit permissions, maintain version control, and require independent review.

### Model validation and benchmarking

Compare outputs against observed data, expert scenarios, alternative models, or independent calculations where appropriate. Check whether outputs make business sense and behave properly when inputs update.

### Periodic and event-driven reviews

Review models when data, technology, threats, scope, or objectives change. Major incidents, persistent forecast deviations, or discovered formula errors should trigger out-of-cycle assessments.

## 14. Presenting quantitative results responsibly

Readers must understand what results tell them and what should not be inferred from the numbers.

A good report should state:

- Questions and decisions supported by the analysis.
- Scenarios, assets, scope, and timeframe.
- Data sources and data quality.
- Methods, formulas, and key assumptions.
- Central estimates, value ranges, or distributions when substantiated.
- Sensitivity analysis and high-impact variables.
- Non-financial impacts or unquantified factors.
- Limitations, uncertainties, and remaining information gaps.
- Option comparisons, residual risk, and recommended decision.
- Analysis owner, reviewer, and update date.

### Use language reflecting certainty level

Write "estimated within the range," "based on observed data," "assuming constant frequency," or "limited confidence level" where appropriate. Avoid writing "guaranteed to lose," "zero risk," or "solution completely eliminates risk" unless evidence supports it.

### Do not let numbers obscure governance decisions

Quantitative results are an input to decisions, not a substitute for the accountability of the risk owner or authorized decision-maker. Decision-makers must examine risk appetite, obligations, non-financial impacts, resources, and absorption capacity. If accepting risk, record the approver, rationale, duration, and review conditions.

## 15. Practical scenario: estimating loss from service disruption

An enterprise provides an online transaction service. The service depends on a cloud platform, database, identity service, and payment gateway. The risk governance team wants to compare the cost of deploying a redundancy option against potential losses when the service is disrupted.

### Defining scope and data

The team sets a one-year analysis horizon, scoped to the transaction service and components needed to process payments. Input data includes outage history, recovery times, average transaction counts, profit margins, response costs, and indemnities.

The team finds historical data contains only minor incidents and no full cloud-region loss scenarios. Recovery times in prior reports were measured from when IT confirmed the incident, not from when customers were affected. Thus, data is insufficient to accurately estimate widespread outage frequency and duration.

### Building an illustrative estimate

Suppose the team uses the following initial assumptions for comparison:

| Input | Illustrative estimate | Limitations |
|---|---:|---|
| Significant disruption frequency | 0.5 times/year | Sparse data and inconsistent incident definitions |
| Outage duration per occurrence | 4 hours | No full-region loss test conducted |
| Estimated loss per hour | 80 million VND | Does not fully include lost trust and long-term costs |
| Loss per occurrence | 320 million VND | Based on assumed duration and hourly cost |
| Annualized expected loss | 160 million VND | Expected value, not guaranteed annual loss |

The calculation 0.5 × 4 × 80 million VND = 160 million VND/year only illustrates how to construct the estimate. Do not use it directly as a budget figure if data, assumptions, and scope have not been verified.

### Sensitivity analysis

The team varies outage duration and hourly cost to observe output volatility:

| Scenario | Frequency/year | Outage hours/event | Loss/hour | Expected loss/year |
|---|---:|---:|---:|---:|
| Low | 0.2 | 2 | 50 million VND | 20 million VND |
| Base | 0.5 | 4 | 80 million VND | 160 million VND |
| High | 0.8 | 12 | 120 million VND | 1,152 million VND |

The high scenario is not a certain forecast. It shows that results are sensitive to recovery time and hourly cost. The team needs recovery testing, revenue data verification, and region-loss analysis to refine estimates.

### Reviewing unquantified impacts

The team records unmonetized impacts such as complaints, loss of trust, notification obligations, partner impacts, and risk of failing service commitments. These impacts are presented separately in the risk register and are not treated as zero.

### Comparing options and deciding

Options may include improving backups, deploying multi-region redundancy, regular recovery testing, reducing single-vendor dependency, or altering transaction workflows during service failure. The team compares investment and operating costs, recovery time reductions, technical dependencies, and residual risk.

The risk committee reviews results alongside risk appetite, service objectives, and loss-absorption capacity. If risk exceeds thresholds, decisions must escalate to the appropriate authority level. Records document assumptions, limitations, approver, and post-test re-evaluation conditions.

## 16. Common mistakes

**Treating numbers as certain facts.** Estimates depend on data, scope, and assumptions. State uncertainty clearly and avoid claims beyond evidence.

**Using past data as a forecast of the future.** Technology, threats, and processes change. Check whether data still represents the current environment.

**Treating zero incidents as zero probability.** Events may be rare, undetected, or unreported. Consider observation limits and plausible scenarios.

**Using industry data without checking similarity.** Differences in scale, architecture, and reporting can make external figures unsuitable. Document applicability conditions.

**Converting all consequences into money with arbitrary assumptions.** Impacts on privacy, people, reputation, or obligations may not be reliably priceable. Present them separately instead of forcing numbers.

**Looking only at ALE or the mean.** Expected values can mask rare yet severe events. Examine distributions, high scenarios, absorption capacity, and reserve needs.

**Assuming risks are independent.** A common cause can affect multiple systems. Check dependencies, correlations, and cascading effects.

**Creating false precision.** Many decimal places do not improve weak data. Round appropriately and present ranges.

**Using complex simulation to hide weak assumptions.** Large iteration counts do not fix wrong models or unrepresentative data. Check structure and inputs first.

**Skipping model validation.** Formulas, spreadsheets, and parameters can be wrong or outdated. Maintain version control, independent review, and re-verification when context shifts.

**Letting quantitative results automatically decide priorities.** Obligations, appetite, non-financial impacts, and absorption capacity must still be weighed by authorized decision-makers.

## 17. Self-check questions

1. Why does correct arithmetic not guarantee reliable quantitative results?
2. Distinguish lack of historical data from unrepresentative data. Give an example of each.
3. Why can you not conclude an event's probability is zero just because the organization has never recorded it?
4. Name three types of impacts hard to convert into money and how to present them in a report.
5. How can two scenarios with identical ALE but different loss structures lead to different decisions?
6. Why might an independence assumption underestimate risk for systems sharing one vendor dependency?
7. Distinguish aleatory uncertainty from epistemic uncertainty.
8. What does sensitivity analysis help uncover, and what problems can it not solve?
9. Why does Monte Carlo simulation not automatically increase model reliability?
10. What assumptions, limitations, and information must a quantitative report disclose for leadership to use it responsibly?

## Conclusion

Quantification helps organizations compare scenarios and options with numbers, yet results always depend on data, definitions, assumptions, models, and context. Rare events, missing data, non-financial impacts, inter-system dependencies, and environmental shifts can skew numbers or create false precision. Therefore, present value ranges, sensitivity analysis, scenarios, data quality, and model limitations; combine quantification with qualitative assessment and expert judgment; and maintain validation, version control, and approval accountability. Quantitative results are valuable when they help authorized individuals better understand what remains uncertain and make decisions aligned with organizational risk appetite.
