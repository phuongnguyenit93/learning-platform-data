# Frequency and magnitude: measuring event frequency and loss scale

Quantitative risk analysis translates risk scenarios into estimates that can be expressed numerically. Two key components are **frequency** and **magnitude**. Frequency indicates how many times a risk event may occur within a time period or across a given number of opportunities. Magnitude indicates how large the loss could be each time the event occurs.

Combining these two components helps an organization estimate expected loss, compare scenarios, evaluate control effectiveness, and explain budget requirements. In information security risk governance, this approach supports decisions on data protection, service continuity, vendor management, and resource allocation. Results remain estimates based on data and assumptions; numbers do not eliminate the uncertainty of future events.

## 1. What are frequency and magnitude?

### Frequency – rate of occurrence

Frequency describes how many times an event is expected to occur within a defined time period or number of opportunities. It can be expressed as:

- Number of events in one year, such as an average of 2 service disruptions per year.
- Number of events per unit of activity, such as 3 misdirected transmissions per 100,000 transactions.
- Probability of at least one event in a period, such as the probability of occurring at least once in 12 months; this is a related quantity often reported alongside frequency, not frequency itself.

These three expressions are related but not identical. "2 events per year" is an average rate; "probability of at least one event in a year" is a probability, not a frequency. When calculating, clearly state whether expected count, rate per opportunity, or probability is being used.

### Magnitude – scale of loss

Magnitude describes the level of loss when an event occurs. Depending on the scenario, loss may include response, investigation, recovery, operational disruption, asset replacement, contractual obligations, legal costs, customer notification, and lost revenue.

Magnitude is typically expressed in monetary terms, downtime duration, number of affected records, or an appropriate quantitative metric. For financial analysis, an organization can convert estimable consequences into money, but must document assumptions and avoid double-counting the same loss item.

Frequency and magnitude answer two different questions. An event may occur frequently yet cause small losses; another event may be very rare yet cause severe damage. Looking at only one component creates an unbalanced picture of risk.

## 2. Precisely defining the event before counting

Every calculation depends on the event definition. If a team counts different things under the same name, frequency loses its meaning.

For example, an "email incident" could include emails delayed by a few minutes, emails sent to the wrong recipient, an email service outage, or an account takeover. These events have different causes, severity levels, and consequences. Each event should be defined in a way that can be consistently identified and recorded.

An event description should state:

- The action or state counted as a single occurrence.
- The related assets, processes, services, or user groups.
- The start and end conditions of the event.
- The threshold distinguishing a recordable event from alerts or background activity.
- Rules for handling prolonged, repeated, or multi-alert related events.

For example: "An outage is counted when the authentication service fails to process valid user login requests continuously for 15 minutes or more and impacts the production environment." With this definition, multiple alerts during the same outage can be counted as a single event, rather than counting each alert as multiple occurrences.

Event counting must remain consistent across periods. If the organization changes recording thresholds or incident grouping rules, those changes must be documented before comparing historical figures.

## 3. Measuring frequency with data

### Observed frequency

A simple way is to count events within a known time period:

\[
\text{Frequency} = \frac{\text{Number of observed events}}{\text{Observation period}}
\]

Suppose an organization records 6 authentication service disruptions over 3 years. The average observed frequency is:

\[
\frac{6}{3} = 2\text{ events/year}
\]

The figure of 2 events/year is a historical average over the observation period. It does not guarantee that next year will have exactly 2 occurrences. One year may have zero events, while another may have several.

### Rate per opportunity

For repetitive activities, events should be examined relative to the number of opportunities for occurrence. For example, if there are 12 misdirected transmissions out of 400,000 data transmissions, the observed rate is:

\[
\frac{12}{400,000} = 0.00003 = 0.003\%
\]

Rate per opportunity helps compare periods with different operational volumes. If transmission volume doubles next year, the number of events may rise even if the rate remains unchanged. Therefore, both the numerator and denominator should be retained in reporting.

### Annualized Rate of Occurrence (ARO)

In some risk analysis methods, **ARO** is the estimated number of occurrences in one year. ARO is an annualized frequency, not a probability. If data shows an average of 1.5 events per year, ARO can be estimated as 1.5.

With opportunity-based data, the annual count can be estimated by combining the event rate per opportunity with expected annual opportunities. For example, if the misdirected transmission rate is 0.003% and 500,000 transmissions are expected in the year, the expected number of events is:

\[
0.00003 \times 500,000 = 15\text{ events/year}
\]

This calculation assumes the future rate resembles the observed rate and the projected volume is reasonable. If processes, tools, users, or controls change, the assumptions must be adjusted.

## 4. Frequency is not synonymous with probability

Frequency and probability are often used interchangeably, leading to misinterpretation. Frequency is the average count per unit of time or rate per opportunity; probability describes the likelihood that an event occurs within a period.

In a simple Poisson model, if events occur independently at a stable average rate \(\lambda\) times per year, the probability of at least one event in a year is:

\[
P(N \geq 1) = 1 - e^{-\lambda}
\]

If \(\lambda = 2\) events/year, the probability of at least one event in the year is:

\[
1 - e^{-2} \approx 86.5\%
\]

This does not mean frequency equals 86.5%. Frequency remains 2 events/year; 86.5% is the probability of at least one event under the assumptions of the Poisson model.

The Poisson model can be useful when events occur relatively independently and the average rate is constant over the period. If events cluster in waves, depend on attack campaigns, vary seasonally, or share a common cause, this assumption may not fit. In such cases, another model or scenario analysis with clear explanations is needed.

## 5. Estimating magnitude for each event

Magnitude must reflect the measurable consequences of a single occurrence. Before calculating, define the loss perspective: gross organizational loss, net loss after recovery, or direct cost to one department. Do not mix perspectives in the same calculation.

Loss categories commonly examined include:

| Loss category | Examples in information security |
|---|---|
| Response and investigation | Incident response personnel, forensic specialists, consulting, and evidence collection. |
| Recovery and replacement | Data restoration, system reinstallation, hardware replacement, reconfiguration, and testing. |
| Operational disruption | Lost revenue, reduced productivity, delayed orders, or manual workaround costs. |
| Legal and compliance | Legal counsel, mandatory notifications, complaint handling, or dispute resolution costs. |
| Customers and partners | Customer support, credential reissuance, transaction handling, and meeting service commitments. |
| Fraud or asset loss | Unauthorized transactions, erroneous transfers, lost devices, or information asset loss. |
| Long-term impact | Customer churn, customer replacement acquisition costs, or reduced future revenue. |

Not every loss category applies to every scenario. For example, a brief outage may generate overtime costs and lost revenue, but not necessarily personal data breach notification costs. Include only items with a logical connection to the scenario.

### Direct and indirect losses

Direct losses arise close to the time of the event, such as hiring response specialists or replacing equipment. Indirect losses may emerge later, such as reduced revenue, customer churn, or prolonged remediation costs.

Indirect losses are often harder to estimate. Clearly document the method, timeframe, and assumptions. For example, revenue lost during an outage does not equate to all revenue that would have been generated; part of the transactions may be recovered once service resumes.

### Gross loss and net loss

Gross loss is the total loss before accounting for recoveries or reimbursements. Net loss is the remaining portion after confirmed and realizable recoveries, such as insurance payouts or contractual indemnities.

Do not deduct an insurance payout or indemnity solely because a contract includes that clause. Examine coverage scope, deductibles, limits, exclusions, settlement timelines, and practical recoverability. Gross loss and expected or confirmed recoveries should be reported separately so decision-makers understand third-party dependencies.

## 6. Estimating Single Loss Expectancy (SLE)

**SLE (Single Loss Expectancy)** is the estimated loss for a single occurrence of an event. In a simple model, SLE can be the average loss per occurrence or a representative value chosen by the organization.

For example, a single outage of a transaction processing system may generate the following items:

| Loss item | Estimate |
|---|---:|
| Response and investigation | 25 million VND |
| Overtime and manual operations | 15 million VND |
| Delayed or lost transactions | 90 million VND |
| Customer support and remediation | 30 million VND |
| **Total gross loss** | **160 million VND** |

If 20 million VND is estimated to be recoverable via contractual indemnity, expected net loss is 140 million VND. When using figures, state clearly that these are estimates, their basis, and recovery conditions. In the next example, assume the organization uses a gross SLE of 160 million VND to calculate pre-recovery loss.

SLE can be estimated from invoices and costs of past incidents, downtime reports, transaction data, staffing costs, contractual penalties, expert surveys, or business impact models. When data is scarce, record a low–base–high range rather than presenting a single seemingly exact figure.

## 7. Combining frequency and magnitude to calculate expected loss

A common estimate is **ALE (Annualized Loss Expectancy)**. The simple formula is:

\[
\text{ALE} = \text{ARO} \times \text{SLE}
\]

Where:

- **ARO (Annualized Rate of Occurrence):** estimated number of occurrences in one year.
- **SLE (Single Loss Expectancy):** estimated loss for a single occurrence.
- **ALE (Annualized Loss Expectancy):** expected loss in one year under the selected assumptions.

Suppose an authentication service has an ARO of 2 outage events per year and an average SLE of 160 million VND per event. Then:

\[
\text{ALE} = 2 \times 160,000,000 = 320,000,000\text{ VND/year}
\]

An ALE of 320 million VND/year is the expected loss under the model. It does not mean the organization will definitely lose exactly 320 million VND next year. The organization may experience zero events, one event, or multiple events; the magnitude of each event may also vary.

If the organization wishes to use net loss, it must consistently use net SLE and clarify recovery assumptions. Do not multiply ARO by gross SLE and then subtract an unrelated or unverified recovery amount in a later step without explanation.

## 8. Frequency and magnitude are typically distributions

In reality, frequency and loss magnitude are rarely fixed. One year may have more events than average; one incident may cause minor damage, while another incident of the same type causes far greater loss.

### Frequency distribution

Instead of using only a single average number, an organization can examine possibilities for annual event counts:

| Events per year | Illustrative likelihood |
|---:|---|
| 0 | 25% |
| 1 | 35% |
| 2 | 25% |
| 3 | 10% |
| 4 or more | 5% |

This table is a hypothetical example. It shows that annual event counts can fluctuate and there is a small probability of multiple occurrences. When building a real distribution, use relevant historical data or a model with explained assumptions.

### Magnitude distribution

Magnitude can also be described across multiple loss levels. For example, for a single service outage:

| Loss level | Illustrative interpretation |
|---:|---|
| 40 million VND | Brief outage, rapid recovery, and few transactions affected. |
| 160 million VND | Typical outage requiring manual operations and customer support. |
| 600 million VND | Prolonged outage affecting multiple units and triggering contractual obligations. |
| 2 billion VND | Severe, extended incident causing major transaction loss and high recovery costs. |

These are scenario levels illustrating loss dispersion. Relying only on the average can overlook rare but very costly situations. For risks with heavy loss tails, separately analyze severe scenarios and the organization's capacity to absorb that loss level.

### When to use the mean?

The mean is suitable for estimating expected loss when data and assumptions are reasonably appropriate. However, the mean does not fully describe variability, extreme values, or the probability of exceeding a loss threshold. Two scenarios with the same ALE can still differ greatly in maximum plausible loss.

## 9. Collecting and preparing data

Quantitative analysis is only as good as the care taken in defining and verifying data. Data sources may include:

- Internal incident records, service management systems, and operational logs.
- Response costs, vendor invoices, staffing costs, and recovery reports.
- Transaction data, service downtime, and counts of affected customers.
- Testing, audit, monitoring results, and near-miss reports.
- Industry data, loss reports, or information from insurers and professional service providers.
- Estimates from business, technical, financial, and legal experts.

Before using data, check:

1. **Completeness:** Are minor events recorded, or only severe incidents?
2. **Consistency:** Did event definitions change across years?
3. **Relevance:** Does the data belong to the same technology, scale, and operating conditions?
4. **Currency:** Have architecture, threats, and controls changed significantly since the data was collected?
5. **Traceability:** Can figures be traced back to records, invoices, reports, or the person providing the estimate?
6. **Avoiding double counting:** Does a single incident appear across multiple systems or reports?

### Internal data and external data

Internal data reflects the organization's specific environment, but may be sparse because the organization has not experienced many incidents or has not recorded them fully. External data helps supplement information on rare events, but must be adjusted for scale, industry, architecture, region, and control level.

Do not take industry figures and apply them directly as if they were the organization's frequency. Document the source, period, event definition, and rationale for applicability. If reasonable adjustment is not possible, use external data as a reference range or scenario input rather than treating it as an exact measurement.

### Handling sparse or incomplete data

For rare events, a few incident-free years do not prove frequency is zero. Scenario analysis, expert interviews, industry data, or probabilistic models can be used to construct estimation ranges. Clearly state confidence levels and avoid presenting a single number as a certain result.

## 10. Integrated example: authentication service disruption

An enterprise depends on a centralized authentication service for employees to access the order processing system. When the service goes down, staff cannot log in and part of operations must switch to manual processing.

### Step 1: Define the event

An event is counted when the authentication service in the production environment fails to process valid logins continuously for 15 minutes or more and affects business users. Multiple alerts during the same outage are grouped into one event.

### Step 2: Estimate frequency

Operational records show 8 qualifying events over 4 years. The historical average frequency is:

\[
\text{ARO} = \frac{8}{4} = 2\text{ events/year}
\]

The team confirms that the system and recording scope were relatively stable during that period. However, next year is expected to bring additional users and a new deployment region. The team needs to examine whether this change increases event opportunities or introduces new failure points.

### Step 3: Estimate magnitude

The team analyzes a typical outage and estimates:

| Loss item | Value |
|---|---:|
| Investigation and service recovery | 25 million VND |
| Overtime, support, and manual operations | 15 million VND |
| Delayed or lost transactions | 90 million VND |
| Customer support and backlog processing | 30 million VND |
| **Gross SLE** | **160 million VND** |

### Step 4: Calculate expected loss

\[
\text{ALE} = 2 \times 160,000,000 = 320,000,000\text{ VND/year}
\]

The team records a gross ALE of 320 million VND/year under current assumptions. This serves as a baseline for discussion, not an exact forecast of money guaranteed to be lost during the year.

### Step 5: Evaluate control options

The enterprise evaluates deploying a standby authentication region, service health monitoring, and failover drills. Suppose after testing, the team estimates ARO could drop from 2 to 0.7 events/year, while average SLE drops from 160 to 100 million VND due to shorter downtime and better recovery procedures. Target ALE under these assumptions is:

\[
0.7 \times 100,000,000 = 70,000,000\text{ VND/year}
\]

The expected loss reduction is 250 million VND/year. When comparing against control costs, consider implementation, operation, and testing costs alongside other benefits such as maintaining essential services, meeting customer commitments, and reducing risk of exceeding tolerance thresholds. Update current ARO and SLE only after controls are deployed and operational evidence exists.

## 11. Uncertainty and scenario analysis

Frequency and magnitude estimates typically carry error margins. A model may yield an ALE of 320 million VND/year, but outcomes can shift if event counts, downtime, or recovery costs exceed assumptions.

A simple way to express uncertainty is to build three scenarios:

| Scenario | ARO | SLE | ALE |
|---|---:|---:|---:|
| Low | 1 event/year | 80 million VND | 80 million VND/year |
| Base | 2 events/year | 160 million VND | 320 million VND/year |
| High | 3 events/year | 600 million VND | 1.8 billion VND/year |

The values above are illustrative assumptions. Low, base, and high scenarios must have clear rationales, such as historical data, load levels, recovery times, and operational consequences. Do not build the high scenario by arbitrarily multiplying every factor; describe the conditions under which frequency and magnitude increase together.

### Sensitivity analysis

Sensitivity analysis examines how results change when an assumption changes. With ALE = ARO × SLE, ARO or SLE can be varied one at a time to identify the most influential factor.

For example, if ARO increases from 2 to 3 while SLE stays at 160 million VND, ALE rises from 320 to 480 million VND/year. If SLE rises from 160 to 300 million VND while ARO stays at 2, ALE rises to 600 million VND/year. The result indicates the team may need greater investment in controls that reduce frequency, shorten downtime, or limit consequences.

### Tail risk and extreme losses

Average loss can mask a rare event that causes massive damage. For example, several short outages may incur small costs, whereas a multi-day incident halts all operations and causes far greater loss. Therefore, separately evaluate plausible extreme scenarios, resilience, and the level the organization can absorb.

When sufficient data exists, an organization can use simulation to combine frequency and magnitude distributions, producing a distribution of annual total loss. Monte Carlo simulation is a common method: a computer samples event counts and per-event losses from assumed distributions, repeating many times to estimate annual loss levels. Results depend heavily on input distribution quality, variable dependencies, and model assumptions; a large number of iterations does not make unreliable input data accurate.

## 12. Assumptions and relationships to verify

The simple ALE calculation relies on specific assumptions. Before using the results, examine:

- **Stability:** Does historical frequency still represent the future period?
- **Independence:** Does one event increase the likelihood of subsequent events? For example, an attack campaign may generate multiple linked incidents.
- **Relationship between frequency and magnitude:** Years with many events might simultaneously have higher loss per event due to a shared cause.
- **Recording scope:** Does data omit minor incidents or double-count the same incident?
- **Control changes:** Have new controls operated long enough to use post-deployment data?
- **Cross-system correlation:** A vendor incident may affect multiple services simultaneously, making total loss exceed the sum of independent estimates.

If frequency and magnitude are dependent, multiplying an average ARO by an average SLE may misrepresent expected loss. In such cases, group by event type or construct conditional scenarios, such as separate frequencies for minor incidents and severe incidents.

## 13. Recording results in the risk register

A quantitative record must allow others to reproduce or review the calculation. The following fields can be recorded:

| Field | Content to record |
|---|---|
| Scenario ID and description | Specific event, assets, processes, and consequences. |
| Event definition | Condition counted as one occurrence; grouping rules and recording thresholds. |
| Data period and scope | Observation timeframe, systems, opportunity count, and operational units. |
| Frequency / ARO | Event count, calculation method, and annualized rate. |
| Magnitude / SLE | Loss items, representative value, gross or net loss. |
| ALE | Formula, result, currency unit, and timeframe. |
| Sources and evidence | Incident records, invoices, transaction data, reports, or expert judgment. |
| Assumptions and confidence | Model assumptions, estimation ranges, data limitations, and confidence level. |
| Controls and status | Inherent, current, or target; evidence of control effectiveness. |
| Assessor and update date | Accountable person and calculation timestamp. |

If using spreadsheets, separate input data, assumptions, formulas, and results so reviewers can inspect them. Record data version, extraction date, and verifier to ensure traceability.

## 14. Common mistakes

**Counting alerts instead of events.** Multiple alerts may belong to the same incident. Define start/end conditions and grouping rules before calculating frequency.

**Using event counts without a denominator.** When operational scale changes, raw counts do not show risk per opportunity. Record transaction counts, account counts, operating days, or an appropriate denominator.

**Confusing frequency with probability.** An ARO of 2 events/year is not a 200% probability. If the probability of at least one event is needed, use an appropriate method and state assumptions.

**Calculating only direct costs.** Omitting disruption, customer support, or contractual obligations can understate magnitude. Examine impacts according to scenario scope.

**Double-counting losses.** A lost revenue item may already be included in disruption costs or transaction damage estimates. Define boundaries for each item.

**Treating SLE as fixed.** Loss per event can vary by duration, customer count, data type, or scope of affected systems. Use ranges or distributions when appropriate.

**Using non-comparable data.** Industry or vendor figures may not match the organization's scale, architecture, and controls. Explain adjustments and limitations.

**Reporting only average ALE.** ALE does not fully show the likelihood of extreme losses. Supplement with high scenarios, sensitivity analysis, and loss-absorption capacity.

**Counting control benefits from unverified targets.** Expected reductions in ARO or SLE are merely targets until measures are deployed, tested, and operational.

## 15. Checklist before using quantitative results

- [ ] Events are clearly defined and counting methods are consistent.
- [ ] Observation and forecast periods are explicitly recorded.
- [ ] Frequency has appropriate units, denominators, and calculation methods.
- [ ] Magnitude includes relevant loss items without double counting.
- [ ] Gross loss, recovery, and net loss are distinguished.
- [ ] Data sources are traceable and match the scope.
- [ ] ARO, SLE, and ALE are calculated in the correct units.
- [ ] Assumptions regarding stability, independence, and correlation have been reviewed.
- [ ] Uncertainty, high scenarios, and extreme losses are considered when needed.
- [ ] Current and target states are distinguished; undeployed controls are not counted as current results.
- [ ] Assessor, update date, and evidence are preserved.

Frequency and magnitude form the foundation for quantifying risk by combining how often an event may occur with the loss of each occurrence. When event definitions are clear, data is traceable, assumptions are transparent, and uncertainty is appropriately expressed, estimates such as ARO, SLE, and ALE better support information security risk governance decisions.
