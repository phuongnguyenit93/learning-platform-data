# Quantitative input data

## Introduction: quantitative results are only reliable when inputs are substantiated

An enterprise wants to estimate annual financial loss caused by ransomware against its customer relationship management system. The analysis team may find incident counts in information security logs, downtime in the service management system, specialist fees from finance, customer record counts in the data warehouse, and recovery drill results. However, these sources use different units, timeframes, and recording practices. A single incident might appear across multiple systems; remediation costs might not yet be booked; undetected incidents might be absent from historical data. Feeding raw available figures straight into a formula produces results that look precise yet may misrepresent actual risk.

**Quantitative input data** is the collection of observed data, operational figures, assumptions, expert estimates, and contextual information used to model the likelihood and loss magnitude of a risk scenario. Inputs may be counts, rates, durations, costs, probability distributions, value ranges, or model parameters.

In the **SECURITY_GOVERNANCE_RISK** module, quantitative input data helps turn risk assessments into comparable and explainable estimates. Data supports decisions on priority assets, control investment levels, response options, risk appetite, and residual risk. Result quality depends on defining the right scenario, choosing suitable sources, understanding data limitations, and documenting assumptions.

Quantification does not mean everything must have an exact single number. When data is incomplete, a substantiated estimation range that clearly states uncertainty is usually more useful than a single number creating a false sense of certainty.

## 1. What is input data in quantitative risk analysis?

Quantitative risk analysis uses data and models to estimate event frequency, loss magnitude, or outcome distributions within a defined timeframe. Inputs are the information needed to build and verify those estimates.

Depending on the method, a model may need:

- Number of events or attack attempts occurring within a time period.
- Exposure level of assets, services, users, or data.
- Probability that an event leads to loss.
- Actual incident frequency or expected number of events per year.
- Loss magnitude when an event occurs.
- Remediation, disruption, investigation, legal, and customer support costs.
- Effectiveness of preventive, detective, and corrective controls.
- Detection, response, and recovery times.
- Contextual factors such as operational scale, technology changes, vendors, and threats.
- Assumptions, value ranges, and expert judgment for areas lacking data.

Not every model needs every type of input. Analysts should start from the decision question and scenario structure, then determine what data to collect. Collecting massive amounts of data does not guarantee a good model if the data is irrelevant or untraceable.

### Distinguishing input data, parameters, and results

| Concept | Meaning | Example |
| --- | --- | --- |
| Source data | Information recorded or collected from systems, records, or experts | 12 incidents in 5 years; 6 hours of downtime; 300 million VND response cost. |
| Input parameter | Value or distribution fed into the model after processing data | Expected loss frequency 0.2 events/year; mean loss 500 million VND. |
| Assumption | Temporary condition used when data is missing or to define scope | Assuming 24/7 system operation and one incident impacting one service cluster. |
| Model output | Value or distribution calculated from inputs and method | Annualized expected loss, P90 percentile, or threshold exceedance probability. |
| Supporting evidence | Documentation backing data, assumptions, and processing | Incident logs, invoices, BIA reports, drill results, and expert minutes. |

A number entered into a spreadsheet does not automatically become trustworthy data. One must know where it came from, how it was measured, which scope it applies to, and who validated it.

## 2. Starting from the question and risk scenario

Before collecting data, define the question the analysis must support. Examples:

- In what range might annual loss from payment system disruption fall?
- If customer data is exposed, what might direct costs and secondary consequences be?
- To what extent could a strong authentication measure reduce incident frequency or expected loss?
- Should we invest in additional recovery capacity to reduce downtime?
- Does residual risk exceed approved organizational appetite or thresholds?

### 2.1. Describing a sufficiently specific scenario

A quantitative scenario should state:

1. Affected asset, service, or process.
2. Threat or triggering condition.
3. Event that could occur.
4. Consequences that could arise.
5. Scope and assessment timeframe.
6. Existing controls considered in the model.

Example:

> Because administrator accounts on the CRM platform could be compromised, an attacker could encrypt data and disrupt service. The organization must investigate, restore data, support customers, and process transaction backlogs. The analysis estimates the number of loss-causing events in one year and the cost per event.

This scenario identifies the data to find: event counts, exposed account counts, incident history, downtime duration, recovery costs, customer scale, and control effectiveness. Writing only "ransomware risk" leaves the scope too broad to select appropriate data.

### 2.2. Defining the unit of analysis and timeframe

The unit of analysis may be a system, service, process, dataset, business unit, or the entire enterprise. The timeframe may be one year, one quarter, or a project lifecycle.

Units and timeframes must be standardized across sources. For example, incident counts over 36 months cannot be directly compared with one quarter's events without normalization. Monthly costs must be converted to the same period; monetary figures must state currency, price year, and inflation handling.

## 3. Main categories of input data

### 3.1. Event and frequency data

Event data helps estimate how often a scenario can lead to loss. Sources may include:

- Confirmed information security incidents.
- Near misses or alerts handled before causing loss.
- Attack attempts, anomalous logins, or recorded exploitation attempts.
- Outages, service errors, failed changes, or recovery requests.
- Reports from vendors, partners, or the industry.
- Penetration test results, drills, and control checks.

When using counts, define what one record represents: an alert, an attempt, an event, an incident, or an incident campaign. A multi-day attack may generate thousands of alerts yet constitute only one loss event. Counting alerts as incidents inflates frequency.

Useful data fields:

| Field | Purpose |
| --- | --- |
| Event/Incident ID | Unique identification and removal of duplicate records |
| Start, detection, and end timestamps | Determining period, dwell time, and handling duration |
| Asset/service | Determining scope and exposure level |
| Event type and cause | Consistent scenario grouping |
| Severity level | Comparing events by common criteria |
| Verification status | Distinguishing alerts, suspicions, and confirmed incidents |
| Consequence/loss | Linking with loss magnitude data |
| Controls that operated | Evaluating the role of controls |

Do not treat recorded incident counts as a perfect measure of actual frequency. Undetected, unreported, or misclassified events make data incomplete.

### 3.2. Exposure level data

Exposure describes operational scale or opportunities where risk can strike. Event frequency often needs to be evaluated against an appropriate denominator, such as:

- Number of accounts, privileged accounts, or users with access.
- Number of servers, devices, applications, or internet-facing endpoints.
- Number of transactions, login sessions, API requests, or data processing runs.
- Number of customers, records, or sensitive entries.
- Number of production changes or deployments.
- Number of critical vendors and third-party connections.
- Operating hours or service availability days.

For example, 10 anomalous login incidents across 1 million sessions differ from 10 incidents across 10 thousand sessions. The absolute count is identical, but exposure rates differ. The denominator must share the same scope, timeframe, and definition as the numerator.

### 3.3. Data on likelihood of an event leading to loss

Not every attempt or anomaly results in loss. A model may need to estimate the probability that an attempt succeeds, a vulnerability is exploited, or an event bypasses controls.

Inputs may include:

- Proportion of attack attempts resulting in confirmed compromise.
- Proportion of vulnerabilities exploited in environments with similar exposure.
- Control test and penetration test results.
- Proportion of anomalous transactions blocked prior to completion.
- Proportion of alerts detected before consequences expand.
- Complexity, required privileges, and preconditions for exploitation.
- Threat actor capability and existing control effectiveness.

These rates are often context-sensitive. Rates from another industry or technology should not be applied directly without checking similarity. When sample sizes are small, use probability ranges or sensitivity analysis rather than asserting an exact rate.

### 3.4. Loss magnitude data

Loss magnitude describes the scale of consequences when a loss event occurs. It can be divided into direct losses and secondary losses to avoid omissions or double counting.

**Direct losses** may include:

- Investigation, response, and specialist fees.
- System, data, hardware, or service recovery costs.
- Overtime, temporary staffing, and manual processing costs.
- Revenue lost during outage periods.
- Technology replacement or infrastructure capacity expansion costs.
- Customer support and transaction backlog processing costs.

**Secondary losses** may include:

- Legal, consulting, independent investigation, and complaint handling costs.
- Substantiated indemnity obligations or contractual costs.
- Notification and support costs for affected individuals.
- Customer churn, reduced future revenue, or delayed business opportunities.
- Impacts on partners, supply chains, and capital-raising capacity.
- Legal, regulatory, or reputational consequences.

Not every consequence can be reliably converted into money. Non-financial dimensions can be kept separate, or estimation ranges with explanations can be used. Do not add both a "lost revenue" item and a "customer churn" item if both reflect the exact same impact.

### 3.5. Control effectiveness data

Controls affect event likelihood, loss-causing probability, or consequence severity. Data may include:

- Proportion of accounts protected by MFA.
- Proportion of critical vulnerabilities remediated on time.
- Proportion of changes approved and tested.
- Proportion of alerts handled within SLA.
- Mean time to detect and contain incidents.
- Proportion of backups tested and successfully restored.
- Test results for network segmentation, access rights, and configurations.
- Number of exceptions and their duration.

A deployed control does not mean it operates effectively. Distinguish control design, coverage level, and operating effectiveness. For example, MFA may be enabled for 95% of accounts while the remaining 5% are critical administrator accounts. Overall coverage percentages fail to capture the full risk.

### 3.6. Time and recovery data

For disruption risks, time is a critical input:

- Time from event occurrence to detection.
- Investigation and scoping time.
- Containment, eradication, and recovery time.
- Time until backlogs are fully cleared.
- Service RTO and RPO.
- Drill and recovery test results.
- Outage duration of vendors or dependent components.

Average times can mask unusually prolonged cases. Examine distributions, medians, high percentiles, and counts exceeding thresholds, especially for critical services.

### 3.7. Business and operational context data

To convert consequences, a model may need:

- Hourly/daily revenue or transaction value.
- Transaction volume and proportion of transactions recoverable later.
- Hourly staffing costs and supplemental operating costs.
- Customer count, criticality, and service tiers.
- SLAs, indemnity clauses, and turnaround commitments.
- Operating calendars, peak seasons, and financial close dates.
- Interdependencies among services and units.

For example, an outage during peak hours may cause greater impact than the same duration during off-peak hours. Daily average revenue figures may not reflect this characteristic accurately.

### 3.8. External data

When internal data is limited, references may include:

- Industry incident reports and threat trends.
- Aggregated loss data from associations, research organizations, or specialist bodies.
- Information on vulnerabilities, attack tactics, and techniques.
- Public reports on recovery or outage costs.
- Insurance and claims data if usage rights exist.
- Vendor assurance reports and service levels.

External data must be checked for source, collection period, definitions, scope, sample size, and comparability. A report covering large enterprises in another market may not represent a smaller organization or an industry with different processes.

### 3.9. Expert judgment and assumptions

When observational data is lacking, experts can estimate:

- Expected number of events in one year.
- Proportion of attempts leading to loss.
- Cost range for handling a single incident.
- Recovery duration under specific conditions.
- Potential of controls to reduce frequency or consequences.

Expert judgment requires recording participants, relevant expertise, specific questions, aggregation method, assumptions, and confidence levels. Ranges of low–most likely–high or quantiles can be elicited to avoid forcing experts to provide a falsely precise single value.

## 4. Frequency and loss magnitude parameters

Many quantitative methods split risk into two primary components:

- **Loss frequency:** expected number of loss-causing events within a time period.
- **Loss magnitude:** scale of loss when an event occurs.

In a simple model, annualized expected loss can be estimated as:

\[
\text{AEL} = \text{LEF} \times \text{LM}_{\text{mean}}
\]

Where:

- AEL (Annualized Expected Loss) is annualized expected loss.
- LEF (Loss Event Frequency) is expected loss-causing events per year.
- \(\text{LM}_{\text{mean}}\) is mean loss per event.

Illustrative example: if the model estimates an average of 0.2 loss events per year and mean loss is 500 million VND/event, then:

\[
0.2 \times 500 = 100 \text{ million VND/year}
\]

The figure of 100 million VND is a long-term expected value under the model assumptions. It does not mean the organization will definitely lose 100 million VND each year. Some years have no events; some years have one or multiple events, and losses can be much larger.

### 4.1. Do not confuse event count with probability

Expected frequency has units of "events/year" and can exceed 1. The probability of at least one event in a year lies between 0 and 1. These two quantities are not the same.

If a model assumes event counts follow a Poisson distribution with parameter \(\lambda\) events/year, the probability of at least one event in a year is:

\[
P(N \geq 1) = 1 - e^{-\lambda}
\]

With \(\lambda = 0.2\), the probability of at least one event in a year is roughly 18.1%, under the Poisson assumption. This is a modeling example, not a conclusion for a specific organization. The Poisson assumption must be checked; events can cluster in waves, vary seasonally, or shift with exposure levels.

### 4.2. Modeling distributions instead of single values

Frequency and loss magnitude are typically not fixed. A model can represent:

- Frequency using a distribution suited to event counts in the period.
- Loss magnitude using a distribution or value range for cost per event.
- Dependent factors such as recovery time, data volume, and exposure level.

For example, loss magnitude may have most incidents costing tens of millions of VND while a few incidents cause billions of VND in losses. Using a single mean value may fail to express tail risk. When decisions concern the likelihood of exceeding a threshold, examine percentiles, plausible severe scenarios, and sensitivity analysis.

## 5. Internal data sources and how to leverage them

Internal sources are often valuable because they reflect the organization's own systems, processes, and exposure. However, data resides across multiple systems created for different purposes.

| Source | Extractable data | Notes |
| --- | --- | --- |
| Incident management / SOC | Events, timestamps, attack types, assets, severity | Distinguish alerts from confirmed incidents; deduplicate records |
| ITSM / service desk | Downtime, support requests, operational errors, and recovery | Ticket IDs may merge multiple events or one event may span multiple tickets |
| SIEM / EDR / NDR | Detections, endpoints, accounts, and anomalous behaviors | Data depends on sensor coverage, detection rules, and retention |
| CMDB / asset inventory | System counts, devices, owners, and criticality | Check completeness and unmanaged assets |
| IAM / PAM | Accounts, permissions, privileged access, and review results | Separate user, service, and shared accounts |
| Vulnerability management | Weaknesses, severity, age, and remediation time | Technical scores do not automatically equal exploit probability or loss level |
| Change management | Change counts, failed changes, rollbacks, and post-deploy incidents | Standardize definition of failed change |
| Finance / accounting | Investigation, recovery, outsourcing, indemnity costs, and revenue | May omit opportunity costs or unallocated costs |
| BIA / BCP / DR | Criticality, RTO, RPO, dependencies, and recovery durations | Check update dates and actual test results |
| CRM / ERP / business | Customer counts, transactions, revenue, and processes | Verify usage permissions and personal data scope |
| Vendor management | SLAs, downtime, incidents, and assurance reports | Distinguish contractual commitments from actual performance |

### 5.1. Linking sources with reference IDs

One incident may have an ID in the SOC system, a ticket ID in ITSM, a change ID in deployment tools, and a cost code in accounting. A join key or mapping table is needed to identify records belonging to the same event.

Example:

| Incident ID | ITSM Ticket | Change ID | Asset | Loss record |
| --- | --- | --- | --- | --- |
| INC-1042 | INC-SD-7781 | CHG-2209 | CRM-PROD-01 | LOSS-2026-018 |

The IDs above are illustrative only. In practice, inspect one-to-many relationships: one incident may generate multiple tickets or multiple changes, and one change may link to multiple incidents.

### 5.2. Reconciliation and deduplication

Before calculating, define rules:

- When are two records considered the same event?
- Is an event spanning multiple days counted once or multiple times?
- Is an incident affecting multiple systems recorded per event or per asset?
- Are alerts blocked before causing loss counted in loss-event frequency data?
- How are shared costs of an incident allocated to avoid adding them multiple times?

Rules should be documented in a data dictionary. If counting rules change, save versions and evaluate impact on historical trends.

## 6. Normalizing data before feeding into the model

Raw data usually cannot go straight into a model. Definitions, units, scopes, and timeframes must be normalized.

### 6.1. Normalizing units and timeframes

- Convert costs to the same currency and price year.
- Specify whether amounts are pre-tax or post-tax, direct cost or total cost.
- Standardize durations into hours, days, or minutes and specify time zones.
- Use consistent observation periods, such as annual or quarterly.
- Specify the denominator when calculating rates: per account, transaction, device, or operating hour.

For example, incident rates per device should use the average device count during the period or a clearly defined rule. Using end-of-period device counts across multi-year data can distort rates if scale changed significantly.

### 6.2. Normalizing definitions

Units may use the same terms with different meanings. "Severe incident," "outage," "affected customer," or "remediation cost" must be defined consistently.

A data dictionary should record:

- Field name and definition.
- Data type, unit, and format.
- Source system and data owner.
- Calculation, filtering, aggregation, and exclusion rules.
- Scope, timeframe, and update frequency.
- Valid values, missing data handling, and outliers.
- Version and change history.

### 6.3. Handling missing data

Missing data does not equate to a zero value. If an organization has no loss record, it might mean no loss occurred, or it might mean no detection, no reporting, or no cost accounting.

Handling approaches may include:

- Retaining missing status and noting the count of missing records.
- Gathering supplemental data from other sources.
- Estimating with ranges or expert judgment.
- Using appropriate statistical methods when missingness assumptions are defensible.
- Performing sensitivity analysis to observe how results change.

Do not automatically replace all missing values with 0 or the mean. Handling must fit the variable type and be documented.

### 6.4. Handling outliers

A very large loss item may be an exceptional event, or it may be the most important part of the risk distribution. Do not discard an outlier simply because it raises the mean.

Before handling, verify:

- Does the record have unit errors, duplication, or data entry mistakes?
- Does the cost item belong to the scenario under analysis?
- Is this a rare yet real event, or bad data?
- Have technology or business model changes made old data non-comparable?
- Should the model analyze large losses separately?

If excluding a data point, document the reason and present results with and without that point when it significantly affects conclusions.

### 6.5. Normalizing for scale changes

Incident counts can rise because the organization added systems, accounts, or transactions, not necessarily because the risk rate increased. Examine both absolute counts and rates per exposure unit.

For example, incidents rise from 5 to 8 while access sessions double. The incident rate per million sessions may actually fall even as the absolute count rises. Reports should present both so decision-makers interpret trends accurately.

## 7. Data quality and confidence levels

Data quality must be assessed before entering the model and continuously monitored throughout the analysis lifecycle.

| Criterion | Check question | Example issue |
| --- | --- | --- |
| Accurate | Does the value accurately reflect the event or cost? | Response cost omitted one consulting contract. |
| Complete | Are any assets, timeframes, or incident types missing? | Logs cover only servers, lacking endpoints. |
| Consistent | Are definitions and units identical across sources? | One unit tracks time in minutes, another in hours. |
| Timely | Is data updated fast enough for decisions? | Incident records remain open for months before closing. |
| Traceable | Are the source, creator, and transformations known? | A spreadsheet lacks links to source systems. |
| Comparable | Are scope and methods stable over time? | Incident classification workflow changed across years. |
| Representative | Does data reflect the assessed asset group and conditions? | Using test-environment data to estimate production systems. |

### 7.1. Rating input confidence

An organization can classify confidence levels using simple rules:

- **High:** verified internal data, full scope, stable definitions, and traceable.
- **Medium:** relevant data but partially incomplete, requiring adjustment, or sample-limited.
- **Low:** primarily based on assumptions, uncalibrated external data, or expert judgment with high uncertainty.

Confidence level is not a statistical probability unless a calibration method is established. State classification criteria and avoid assigning a "high" label merely because the source is an automated system.

### 7.2. Quality and action matrix

| Status | Action |
| --- | --- |
| High-confidence, directly relevant inputs | Usable after checking scope and units |
| Medium-confidence inputs | Add verification, document assumptions, and check sensitivity |
| Low-confidence inputs | Use wide ranges, scenarios, or expert judgment; clearly state limits |
| Critical data missing | Do not fabricate numbers; identify supplemental sources or report insufficient quantitative basis |

If critical data has low confidence, results should be presented as a range or scenario analysis. Avoid reporting a single value with many decimal places.

## 8. Estimating when historical data is incomplete

Many organizations lack enough incidents or loss data to reliably estimate distributions. This is especially common for severe yet rare events.

### 8.1. Combining multiple sources

Combine:

- Organizational internal data.
- Industry data or public reports.
- Testing, drill, and technical assessment results.
- Operational data and exposure levels.
- Expert judgment across different units.

When combining, check similarity in scale, industry, technology, timeframe, event definitions, and control environment. External data should not be treated as representative of the organization without adjustment.

### 8.2. Range-based estimation

Instead of asking experts for a single value, ask:

- What is a plausible low level under favorable conditions?
- What is a typical level under current conditions?
- What is a plausible high level if multiple adverse factors coincide?
- What assumptions shift this range?
- What evidence could be collected to narrow the range?

For example, incident handling costs can be estimated as:

| Component | Low | Base | High |
| --- | ---: | ---: | ---: |
| Investigation and response | 80 million | 150 million | 300 million |
| System recovery | 50 million | 120 million | 250 million |
| Customer support and backlog handling | 20 million | 80 million | 200 million |
| Legal/consulting costs | 10 million | 50 million | 150 million |
| Illustrative total | 160 million | 400 million | 900 million |

These values illustrate estimation structure only. When summing, verify whether items overlap and whether secondary costs are included inside the model scope or reported separately.

### 8.3. Structured expert elicitation

An elicitation process may include:

1. Select experts with direct knowledge of the scenario, systems, costs, or controls.
2. Provide scenario descriptions and parameter definitions.
3. Elicit independently before discussion to avoid one opinion dominating.
4. Collect low, base, high ranges or quantiles.
5. Require explanations of evidence and assumptions.
6. Compare discrepancies and clarify why estimates differ.
7. Aggregate per defined methodology and retain audit trail.
8. Update when new data arrives.

Delphi techniques or iterative elicitation rounds can be used when consensus is needed. However, convergence does not mean every expert must give the exact same number; substantiated disagreements should be recorded.

## 9. Uncertainty, correlation, and distributions

A quantitative model often has multiple uncertain parameters. Distinguish:

- **Natural variability:** outcomes differ across events even under similar model conditions.
- **Epistemic uncertainty:** lack of knowledge or data regarding parameters, scope, or mechanisms.
- **Model uncertainty:** structural choices or assumptions that may not fully reflect reality.

For example, recovery costs varying across incidents is variability; not knowing the undetected incident rate is data uncertainty; assuming frequency follows Poisson is a modeling choice needing verification.

### 9.1. Choosing appropriate distributions

Distribution forms can be selected based on data type and assumptions:

| Data type | Distributions or representations to consider | Notes |
| --- | --- | --- |
| Event counts in a period | Poisson or Negative Binomial | Check independence, stability, and clustering |
| Success/failure probability | Bernoulli or Binomial | Define trials, denominator, and independence |
| Time to event | Survival analysis or appropriate duration distributions | Handle censored data and changing exposure |
| Positive loss costs | Lognormal, Gamma, Weibull, or other suitable distributions | Losses are typically right-skewed; check data and tails |
| Bounded values | Uniform or Triangular when data is sparser | These are assumptions, not always the best default |
| Expert judgment by quantiles | Low/base/high ranges or calibrated distributions | Record how opinions convert into parameters |

Do not choose a distribution merely because software offers it. Examine data shape, observation count, goodness of fit, assumptions, and intended use. With small samples, statistical tests may lack power to distinguish distributions; combine domain knowledge with sensitivity analysis.

### 9.2. Correlation and dependencies

Inputs may depend on one another. For example, a more severe event may prolong recovery time and increase customer support costs. A shared vendor may cause multiple systems to fail simultaneously. If a model assumes all variables are independent, results may underestimate aggregate risk.

Analysts need to identify:

- Which variables might rise or fall together?
- Are there shared dependencies on vendors, regions, identity systems, or infrastructure?
- Can one event cause multiple loss types simultaneously?
- Do cost items overlap or depend on each other?

Do not invent correlation coefficients without basis. When data is insufficient, use dependency scenarios, test multiple assumptions, or state model limitations.

### 9.3. Sensitivity analysis

Sensitivity analysis varies individual parameters or assumption groups to observe output changes. Examples:

- Event frequency doubles.
- Recovery time is 50% longer.
- Hourly outage cost is higher during peak hours.
- Detected incident rate is lower than assumed.
- New control covers only 80% of critical assets.

Results show which inputs matter most and where to invest in better data collection. If a small assumption shift causes huge output swings, highlight that clearly to decision-makers.

## 10. Practical example: building an input set for ransomware risk

An organization operates a CRM system and customer service portal. The objective is to estimate annualized loss caused by ransomware disrupting CRM and potentially affecting customer data.

### 10.1. Defining scenario and scope

Scenario: an attacker compromises a high-privilege account, encrypts data, or disrupts CRM. The organization must isolate systems, investigate, restore data, and clear backlogs.

Scope: production CRM, customer data, dependent service portal, support staff, and infrastructure vendor. Assessment period: one year.

### 10.2. Listing inputs

| Parameter | Required data | Expected source | Initial quality |
| --- | --- | --- | --- |
| Loss event count | Ransomware incidents or encryption events with similar consequences | SOC, ITSM, investigation records | Medium; small sample size |
| Exposure level | Privileged accounts, servers, devices, and access points | IAM, CMDB, EDR | High if inventories are current |
| Control bypass likelihood | Test results, block rates, privilege assessment results | Pentest, IAM, SOC | Medium |
| Downtime | Detection, containment, and recovery times | ITSM, DR tests, BIA | Medium |
| Recovery cost | Labor, external specialists, restoration, and replacement | Finance, contracts, ITSM | Medium |
| Operational loss | Transaction backlog, revenue, and manual processing costs | CRM, ERP, finance | Medium |
| Customer support cost | Request counts, handling time, and support expenses | CRM, contact center | Medium |
| Secondary consequences | Legal, notification, compensation, or customer churn | Legal, contracts, CRM | Low to medium |
| Control effectiveness | MFA, segmentation, EDR, backups, and recovery tests | IAM, configs, drill reports | Dependent on test evidence |

### 10.3. Normalization and verification

The analysis team reconciles Incident IDs between SOC and ITSM, removes duplicate records, and separates incidents that caused loss from events blocked before impact. Costs are normalized to the same currency and price year. Downtime is measured from when the service fails criteria until the defined service level is restored.

If the organization has only two similar historical incidents, observed frequency should not be treated as a certain estimate. Combine industry data, current exposure, and expert judgment to build a frequency range, then test sensitivity.

### 10.4. Illustrating expected loss calculation

Suppose after review, the analysis team uses illustrative parameters:

- Expected loss-event frequency: 0.2 events/year.
- Mean loss magnitude: 500 million VND/event.

Annualized expected loss:

\[
0.2 \times 500 = 100 \text{ million VND/year}
\]

This value is the expectation under the simple model. For decision-making, the team must also present the loss range, likelihood of zero-event years, likelihood of multiple events, severe consequences, and parameter confidence. Do not treat 100 million VND as a guaranteed annual budget requirement or a maximum loss cap.

### 10.5. Comparing control options

Suppose the organization considers investing in MFA for privileged accounts, network segmentation, and immutable backups. To evaluate benefits, estimate which parameters the controls impact:

- MFA and access management can reduce account takeover likelihood.
- Segmentation can limit lateral propagation scope.
- Immutable backups and recovery testing can reduce recovery time and cost.
- Centralized monitoring can shorten detection and containment time.

Do not assume controls reduce risk to zero. Test data, coverage scope, bypass potential, and common dependencies are needed to estimate residual risk.

## 11. Evaluating inputs for simulation and scenario analysis

When using Monte Carlo simulation or distributional models, each input needs:

- Variable name, definition, and unit.
- Variable type: count, rate, duration, cost, or state.
- Distribution or value range.
- Distribution parameters and estimation source.
- Timeframe and scope of application.
- Correlation or dependency assumptions.
- Confidence level and limitations.
- Update date, owner, and version.

Example parameter table:

| Variable | Definition | Unit | Representation |
| --- | --- | --- | --- |
| Frequency | Loss-causing events in the period | Events/year | Appropriate count distribution |
| ResponseCost | Investigation and response cost per event | VND/event | Cost distribution or range |
| Downtime | Service disruption duration | Hours/event | Time distribution |
| RevenueRate | Affected hourly operational value or revenue | VND/hour | Time-indexed data |
| RecoveryCost | Recovery and replacement cost | VND/event | Distribution or range |
| SecondaryLoss | Modeled secondary loss | VND/event | Separate scenario or distribution |

### 11.1. Verifying units and formulas

Units must align. If frequency is events/year and loss magnitude is VND/event, their product has units of VND/year. If using the probability of at least one event per year instead of expected event count, use a formula matching that probability model.

Before running the model, test with simple values to confirm formulas, scope, and units. For example, if downtime equals 0, the outage revenue-loss component should equal 0 per the corresponding formula; if frequency equals 0, expected loss from that scenario equals 0 in the model under consideration.

### 11.2. Sanity checks on inputs

Basic checks:

- Frequency is non-negative and uses the correct timeframe.
- Probabilities lie between 0 and 1.
- Costs and durations have explicit units.
- Distributions do not generate impossible values when variables are bounded.
- Component totals do not double count.
- Data scope aligns with scenario scope.
- Parameters have sources or estimation rationales.
- Outputs do not contradict observed data without explanation.

If the model produces results vastly different from historical data, check whether this stems from a new scenario, changed exposure, missing data, or model error.

## 12. Input data governance and evidence

Quantitative data may contain sensitive information such as incident costs, customer details, vulnerabilities, and configuration details. Organizations must govern data by classification and intended use.

### 12.1. What should an input record contain?

A data input register may include:

| Field | Content |
| --- | --- |
| Input ID | Unique reference identifier |
| Name and definition | Exact description of variable or dataset |
| Risk/scenario ID | Scenario using the input |
| Value/distribution | Parameter, range, or distribution used |
| Unit and period | VND, hours, events/year, ratio, and observation period |
| Source | System, report, contract, or expert |
| Processing method | Filtering, normalization, aggregation, conversion, and estimation |
| Scope | Assets, units, regions, and timeframe |
| Quality/confidence | Rating per defined criteria |
| Assumptions/limits | Conditions and points of uncertainty |
| Owner | Person accountable for validating data |
| Update date/version | Tracking currency and changes |
| Evidence | Links to sources and processing records |

### 12.2. Data protection and usage rights

- Collect only data necessary for the defined analytical purpose.
- Restrict access based on roles and job need.
- Mask or pseudonymize personal information when identification is unnecessary.
- Protect cost, incident, and vulnerability data according to classification level.
- Comply with terms and usage rights for external data.
- Retain and dispose of data per schedules and applicable obligations.
- Log access, changes, or data exports when appropriate.

### 12.3. Model and data versioning

When data or assumptions change, quantitative results may change. Maintain versions of:

- Input datasets and extraction dates.
- Cleaning and normalization rules.
- Parameters and distributions used.
- Model version, formulas, and calculation code if applicable.
- Assumptions, reviewers, and approvers.
- Before/after results upon changes and rationales.

Retaining history helps evaluators reproduce results and explain why estimates differ between periods. Do not keep only the final output table while discarding source data and transformation methods.

## 13. Roles and responsibilities for input data

| Role | Responsibility |
| --- | --- |
| Risk owner | Confirms scenario, scope, and use of results for decisions |
| Risk analyst | Defines parameters, methods, data processing, and explains limitations |
| Source data owner | Confirms definitions, scope, quality, and usage rights |
| Operations / SOC / ITSM teams | Provide event, asset, duration, and control data |
| Finance | Confirms cost, revenue, and conversion methodologies |
| BIA / BCP and service owners | Provide criticality, disruption, and recovery data |
| Legal / compliance / privacy | Advises on obligations and data usage constraints |
| CISO / GRC function | Establishes methodology, standards, and quality oversight |
| Approver | Reviews assumptions, confidence, results, and residual risk |
| Audit / independent assurance | Evaluates traceability and data/model controls per scope |

Analysts should not unilaterally validate source data over which they lack authority. Data owners must verify meaning and scope; model specialists are responsible for explaining how data translates into parameters.

## 14. Common mistakes when selecting input data

- **Collecting data before defining the question.** Abundant data that does not serve the decision or align with the scenario.
- **Counting alerts as incidents.** Frequency is inflated by failing to distinguish attempts, alerts, events, and loss-causing incidents.
- **Ignoring exposure levels.** Absolute incident counts lack context regarding accounts, devices, transactions, or operating hours.
- **Treating missing data as zero risk.** Events may go undetected, unreported, or unrecorded.
- **Using external data without calibration.** Industry, scale, technology, and control differences make data unrepresentative.
- **Using averages to describe all losses.** Right-skewed distributions may harbor rare yet massive events.
- **Double-counting costs.** The same lost revenue or handling cost appears across multiple fields.
- **Mixing data and assumptions.** Readers cannot tell which values were observed versus estimated by experts.
- **Selecting distributions by software convenience.** The model fails to reflect actual data or assumptions.
- **Ignoring correlation.** Multiple systems may share dependencies on one vendor or common component.
- **Omitting units and timeframes.** Parameters become incomparable or formulas fail unit consistency.
- **Removing outliers without justification.** Large loss data may be the exact critical part of tail risk.
- **Using paper controls to lower parameters.** Evidence of actual coverage and operating effectiveness is required.
- **Lacking version control.** Reported results cannot be reproduced or explained.

## 15. Input dataset self-check

Before using data in a quantitative risk analysis, ask yourself:

1. Have the decision question and risk scenario been clearly defined?
2. Are the unit of analysis and timeframe consistent?
3. Does frequency data distinguish alerts, attempts, events, and loss-causing incidents?
4. Do exposure levels and denominators align with numerators?
5. Does loss magnitude data include required direct and secondary items?
6. Are any costs double-counted or omitted?
7. Does control effectiveness have evidence and coverage scope?
8. Is data normalized for units, currency, time, and definitions?
9. Are missing values, outliers, and reporting biases handled transparently?
10. Are external sources comparable and appropriately calibrated?
11. Does expert judgment include estimation ranges, rationales, and confidence levels?
12. Have distributions, correlations, and uncertainties been examined?
13. Does each parameter have an owner, source, version, and traceable evidence?
14. Have results been tested for sensitivity and reconciled against observed data?

If these cannot be answered clearly, document limitations and supplement data or methods before using results for critical decisions.

## Conclusion

Quantitative input data forms the foundation for estimating frequency and loss magnitude of a risk scenario. Common input categories include event data, exposure levels, loss-causation likelihood, loss magnitude, control effectiveness, recovery time, business context, external data, and expert judgment.

For trustworthy results, organizations must start from specific questions and scenarios, standardize definitions and units, handle duplicate records and missing data, assess quality, express uncertainty, and test assumptions. Every parameter requires a source, owner, timeframe, processing method, and evidence. When data is well governed and linked to assets, risk appetite, controls, and residual risk, quantitative analysis supports investment and response decisions transparently, accountably, and auditably.
