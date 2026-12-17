# Key risk indicator

An organization may have extensive policies, procedures, and information security measures yet still struggle to know whether risk is rising or falling. Reporting raw incident counts typically shows only what has already happened; the number of deployed controls does not prove controls are operating effectively. Governance stakeholders need signals that can be tracked over time to understand exposure, detect adverse trends, and decide when action is needed.

**A Key Risk Indicator (KRI)** is an indicator selected to track meaningful changes in risk exposure or in conditions that may cause a risk to occur or increase its impact. KRIs help an organization spot trends early, compare results against risk appetite and risk tolerance, and provide a basis for escalation, resource allocation, or adjusting risk treatment.

A KRI can be a count, ratio, duration, severity level, trend, or qualitative assessment. A useful KRI must link to a well-understood risk, have a clear definition and reliable data source, have interpretive thresholds, an accountable owner, and corresponding actions. Collecting numbers without knowing which risk they reflect or who must act does not form an effective KRI system.

In information security risk governance, KRIs help track conditions such as overly broad access, unremediated vulnerabilities, unassessed critical vendors, overdue control exceptions, unverified recovery capability, or residual risk exceeding appetite. KRIs must be read alongside context, data quality, and qualitative information; a single isolated number should never replace risk assessment.

## Learning Objectives

After this lesson, learners can:

- Explain the concept, purpose, and characteristics of a KRI.
- Distinguish KRIs from KPIs, KCIs, and other operational metrics.
- Link KRIs to risks, root causes, controls, risk appetite, and tolerance.
- Design definitions, formulas, data sources, frequency, and owners for KRIs.
- Establish alert thresholds and appropriate escalation rules.
- Evaluate data quality, trends, and limitations of indicators.
- Design KRI reports for governance tiers and risk owners.
- Translate KRI signals into verifiable decisions and treatment actions.

## 1. What Is a KRI?

A KRI is an indicator selected because it provides meaningful information about the exposure level or trend of an important risk. A KRI may measure a condition leading to a risk event, a sign of increasing likelihood, potential impact severity, or the state of factors that make a risk harder to control.

For example, if an organization identifies the risk of privileged account abuse, KRIs may include the percentage of privileged accounts not reviewed on time, the number of ownerless privileged accounts, the percentage of accounts using long-lived credentials, or the number of unresolved anomalous access detections. These metrics do not directly prove abuse has occurred, but they highlight conditions that can elevate risk.

### 1.1. Purpose of KRIs

- **Early warning:** detect adverse conditions before high-impact events occur.
- **Trend tracking:** recognize whether exposure is rising, falling, or stable.
- **Comparison against appetite:** determine whether risk exceeds what the organization accepts.
- **Prioritization support:** focus resources on risks and controls needing attention.
- **Escalation:** determine when risk owners or leadership must intervene.
- **Treatment evaluation:** monitor whether remediation actions reduce risk conditions.
- **Accountability:** provide consistent data for leadership, the board, audit, and competent authorities.

### 1.2. Characteristics of a Good KRI

A useful KRI typically has these characteristics:

1. **Tied to a specific risk:** readers understand which risk the indicator reflects.
2. **Meaningful:** changes in the indicator can influence assessments or decisions.
3. **Clearly defined:** name, scope, formula, unit, and calculation method are unambiguous.
4. **Verifiable data:** data source, timestamp, and collection method are defined.
5. **Consistent:** comparable across periods or units when scope is equivalent.
6. **Interpretive thresholds:** clear levels indicating when to monitor, warn, or escalate.
7. **Assigned ownership:** data owners and risk owners are clearly identified.
8. **Actionable:** when thresholds are breached, the organization knows what to do and by when.
9. **Kept current:** indicators are reviewed when risks, systems, or measurement methods change.

Not every piece of data deserves to become a KRI. An indicator should only be treated as key when it helps understand or manage a significant risk, rather than simply being easy to pull from a tool.

### 1.3. KRIs Are Not Certain Predictions

KRIs provide signals about risk conditions and trends; they do not guarantee that an incident will occur. For example, a rising percentage of overdue critical vulnerabilities may indicate increased exposure, but does not reveal the exact timing or probability that a system will be exploited.

KRIs may also under-represent risk if data sources are incomplete, measurement scope is misaligned, or external factors intervene. Therefore, KRIs must be combined with expert judgment, incident data, control testing, and environmental changes.

## 2. Distinguishing KRI, KPI, and KCI

KRIs are often placed alongside KPIs (Key Performance Indicators) and KCIs (Key Control Indicators). These three types of metrics are related but answer different questions.

| Metric Type | Primary Question | Example in Information Security |
|---|---|---|
| KRI - Key Risk Indicator | How is risk or exposure changing? | Number of overdue critical vulnerabilities on critical systems |
| KPI - Key Performance Indicator | How well are operational activities or targets performing? | Percentage of support requests resolved within SLA |
| KCI - Key Control Indicator | How well is a control designed or operating? | Percentage of privileged accounts reviewed per cycle |

The same metric can play different roles depending on objective and usage. For example, the on-time review rate of privileged accounts can be a KCI when measuring control execution. If demonstrated to be a strong indicator of unauthorized access risk exposure, it may also serve as a KRI. The organization must state the intended purpose explicitly and avoid labeling metrics solely by name.

### 2.1. Relationship Among the Three Metric Types

Suppose an organization wants to reduce data exposure risk caused by privileged account abuse:

- **KRI:** number of privileged accounts with unclear ownership or unconfirmed business need.
- **KCI:** percentage of privileged accounts reviewed and provisioned according to procedure.
- **KPI:** average time to process approved access revocation requests.

The KRI shows the exposure condition, the KCI reflects control operation, and the KPI reflects work processing performance. Reading them together helps determine whether the process is executed, effective, and reducing risk.

### 2.2. Distinguishing KRIs from Incident Counts

Counts of past incidents are typically lagging indicators reflecting historical outcomes. A KRI may include lagging indicators, but can also track conditions leading to risk before damage occurs.

Examples:

- Number of data exposure incidents in the quarter signals events that already happened.
- Percentage of data repositories with sharing permissions exceeding policy signals current exposure.
- Percentage of anomalous access alerts not triaged on time may reflect detection and response gaps.

Lagging indicators remain valuable for confirming impact and trends, but relying on them alone means the organization may only recognize problems after damage is done.

## 3. Types of KRIs

There are multiple ways to classify KRIs. Classification helps design a balanced catalog and avoid over-reliance on a single data category.

### 3.1. Leading and Lagging Indicators

**Leading indicators** track conditions that may signal rising risk before an event happens. Examples:

- Number of ownerless privileged accounts.
- Percentage of critical vulnerabilities not remediated on time.
- Percentage of critical vendors with incomplete due diligence.
- Number of expired security exceptions still open.
- Percentage of critical assets lacking adequate monitoring.

**Lagging indicators** track events or consequences that have already occurred. Examples:

- Number of confirmed data loss incidents.
- Total downtime of critical services.
- Number of customers impacted by incidents.
- Incident response and recovery costs incurred.

Leading indicators support early warning but often rely on assumptions about their link to risk. Lagging indicators are grounded in actual events but arrive late. A KRI catalog should combine both.

### 3.2. Quantitative and Qualitative Indicators

- **Quantitative:** counts, rates, durations, values, frequencies, or severity levels.
- **Qualitative:** tiered ratings, statuses, or criteria-based assessments.

A qualitative example is vendor dependency rated low, medium, or high against defined criteria. When using qualitative scales, define each level and require evidence to reduce variance across assessors.

### 3.3. Indicators of Likelihood, Impact, and Control

KRIs can focus on:

- **Likelihood:** conditions increasing the chance an event occurs.
- **Exposure:** number of assets, users, or data records potentially affected.
- **Potential impact:** scope of services, customers, or obligations that could be affected.
- **Control effectiveness:** signs that key controls are not operating as expected.
- **Resilience:** conditions making it difficult to sustain or restore operations.
- **Third-party risk:** vendor dependency levels and control gaps.

### 3.4. KRIs Across Governance Tiers

| Tier | Purpose | Example |
|---|---|---|
| Asset/system | Track specific component risk | Number of critical servers with overdue vulnerabilities |
| Process | Track operational process risk | Percentage of overdue access revocation requests |
| Business unit | Compare trends within a department | Number of open security exceptions in a unit |
| Enterprise | Track organization-wide key risks | Number of information security risks exceeding appetite |
| Vendor/supply chain | Track external dependencies | Percentage of critical vendors with overdue assessments |

Enterprise-level KRIs often need aggregation from lower-level data, but metrics with different scopes or definitions should not be summed directly.

## 4. Linking KRIs to Risk Governance

KRIs should start from risks, not from available numbers. A sound workflow identifies the risks to manage, understands their causes and scenarios, and selects indicators capable of reflecting changes in those conditions.

### 4.1. Starting from the Risk Statement

A clear risk statement typically describes:

- Cause or condition.
- Potential risk event.
- Consequence to objectives.

Example:

> Because employee and vendor access permissions are not reviewed promptly, unneeded accounts may retain access to sensitive data, leading to unauthorized disclosure or modification.

From this statement, conditions to track can be identified: unreviewed permissions, ownerless accounts, unrevoked expired permissions, anomalous access, and the scope of sensitive data accessible to those accounts.

### 4.2. Linking to Causes and Controls

For each risk, identify:

1. Causes or conditions creating the risk.
2. Risk events and consequences.
3. Preventive, detective, or mitigating controls.
4. Data indicating whether conditions or controls are changing.
5. Metrics capable of reflecting those changes.

Example:

| Element | Content |
|---|---|
| Risk | Unauthorized data access due to residual entitlements |
| Cause | Staff change roles without old permissions being revoked |
| Control | Role-change procedure and periodic access reviews |
| KRI | Percentage of accounts with sensitive entitlements not confirmed on time |
| Related KCI | Percentage of access review campaigns completed on schedule |
| Action when KRI rises | Identify residual entitlement groups, prioritize revocation, and inspect HR-IAM workflow |

### 4.3. Linking to Risk Appetite and Tolerance

Risk appetite expresses the level and type of risk an organization is willing to accept to achieve its objectives. Risk tolerance specifies acceptable variance or deviation within a given scope.

KRIs help monitor whether risk remains within limits or is approaching/breaching limits. However, a KRI threshold does not automatically equal risk appetite. The organization must explain the relationship between the indicator, exposure level, and actual risk.

For example, an organization may accept zero ownerless administrative accounts. In that case, the threshold for this metric may be 0. For overdue vulnerability rates, thresholds may vary by severity, exploitability, and system criticality.

### 4.4. KRIs Do Not Replace Risk Assessment

A KRI may show that overdue vulnerabilities are rising, yet it does not by itself answer which vulnerability to fix first, which assets are impacted, or whether residual risk exceeds appetite. KRIs must be interpreted alongside context, risk scenarios, compensating controls, and expert judgment.

## 5. KRI Design Process

Designing a KRI involves selecting meaningful indicators, defining measurement logic, validating data, and defining actions. It can follow these steps.

### 5.1. Step 1 - Select Key Risks

Prioritize risks with one or more characteristics:

- High impact on objectives, data, or services.
- Exceeding risk appetite or trending upward.
- Significant reliance on vendors or technology.
- Gaps in existing controls.
- Requires regular leadership oversight.
- Subject to specific reporting obligations or oversight requirements.

There is no need to create a KRI for every risk in the risk register. An oversized catalog dilutes focus and increases collection, verification, and reporting costs.

### 5.2. Step 2 - Identify Conditions to Monitor

Ask what signals would indicate rising risk or weakening controls. Consider:

- Causes.
- Exposure level.
- Affected assets or data.
- Control status.
- Near-miss events.
- Rate of change.
- Detection and recovery capability.

### 5.3. Step 3 - Propose Candidate Indicators

Brainstorm multiple indicators before selecting. For example, for vendor risk:

- Number of critical vendors without due diligence.
- Percentage of overdue vendor assessments.
- Number of unremediated critical vendor findings.
- Percentage of vendors failing to meet incident notification deadlines.
- Number of critical services lacking a tested exit plan.

Then evaluate which indicators have the strongest risk link, available data, and ability to trigger action.

### 5.4. Step 4 - Define the KRI

Each KRI needs a consistent definition. At minimum, document:

- KRI name and ID.
- Associated risk.
- Measurement objective.
- Description and interpretation.
- Formula, unit, and scope.
- Numerator, denominator, and exclusion rules if a ratio.
- Data source and data provider.
- Measurement frequency and cutoff time.
- Alert thresholds.
- KRI owner and risk owner.
- Report recipients.
- Actions and deadlines upon threshold breach.
- Limitations, assumptions, and confidence level.

### 5.5. Step 5 - Test Measurability

Before official reporting, check:

- Does the data exist and is it accessible?
- Does the source cover the right scope?
- Can the definition be calculated repeatably?
- Are there duplicate or missing records?
- Is data updated in a timely manner?
- Can figures be traced back to the source?
- Is the cost of collection and maintenance reasonable?

If data is not yet reliable enough, run a pilot marked as provisional and state limitations explicitly. Do not publish a number as complete data if source coverage is unverified.

### 5.6. Step 6 - Establish Thresholds and Actions

Thresholds should reflect risk appetite, history, control objectives, exposure level, and response capacity. Each level must have concrete actions, an accountable owner, and a deadline.

### 5.7. Step 7 - Pilot and Calibrate

Pilot the KRI over multiple periods to check:

- Does the metric fluctuate reasonably?
- Does it trigger too many or too few alerts?
- Do thresholds distinguish risk levels?
- Is latency causing alerts to arrive too late?
- Can the indicator be manipulated or gamed?
- Do post-alert actions reduce risk?

After the pilot, approve the definition, thresholds, and reporting schedule. Maintain versioning to support comparisons when measurement changes.

## 6. Building Formulas and Units of Measure

Formulas must accurately reflect the measured object and allow others to reproduce results. A number without a clear numerator, denominator, or scope often misleads.

### 6.1. Counts

Example:

> Number of confirmed ownerless privileged accounts as of the period cutoff date.

Count-based metrics are easy to understand, but require a denominator or scope size when comparing. Ten ownerless accounts in a 100-account environment mean something very different from ten accounts in a 10,000-account environment.

### 6.2. Ratios and Percentages

Example:

[
\text{Overdue permission rate} =
\frac{\text{Number of overdue unreviewed permissions}}
{\text{Total number of permissions due for review}}
\times 100\%
\]

Ratios normalize for scale, but require exact definitions of numerator and denominator. If the denominator shifts because systems are added or removed from scope, record it to prevent misinterpreting trends.

### 6.3. Duration

Examples:

- Median time from critical vulnerability discovery to remediation.
- Time from employee termination to data access revocation.
- Time to detect an incident from the first observable signal.

For duration metrics, define the start event, end event, unit, handling of incomplete records, and whether mean or median is used. Median is less skewed by rare, unusually long cases; mean remains useful when measuring total cumulative delay.

### 6.4. Scores or Rating Scales

Qualitative KRIs may use tiers such as low, medium, high, or numeric scores. Each tier requires clear criteria, evidence, and an assigned assessor. Otherwise, scores may reflect subjective opinion rather than actual risk.

### 6.5. Composite Indicators

Some KRIs combine multiple factors, such as weighted system exposure:

[
\text{Exposure score} =
\sum_{i=1}^{n}
\left(\text{Asset weight}_i
\times \text{Exposure level}_i\right)
\]

Composite metrics must explain how weights are chosen and normalized. Do not create false precision with complex formulas when input data consists largely of estimates.

## 7. Setting KRI Thresholds

Thresholds help interpret KRIs and determine when to monitor, warn, or escalate. Good thresholds match the organization's risk level and capacity to act.

### 7.1. Common Threshold Levels

Three levels can be used:

- **Green:** within approved monitoring limits.
- **Amber:** approaching a limit or showing an adverse trend; requires investigation and preventive action.
- **Red:** limit breached or condition requiring immediate escalation.

Some organizations add statuses for missing data, invalid data, or not applicable. Never assign Green when data is missing, as that creates a false sense of security.

### 7.2. Threshold Example

Suppose an organization tracks the rate of overdue critical vulnerabilities on critical systems. Illustrative thresholds might be:

| Status | Illustrative Condition | Action |
|---|---|---|
| Green | Below 2% | Monitor per schedule |
| Amber | From 2% to below 5% | System owner analyzes root cause and creates remediation plan |
| Red | 5% or higher | Escalate to risk owner and information security leadership |

These numbers merely illustrate threshold design, not standard benchmarks for every organization. For certain vulnerability types or assets, even a single overdue instance may require immediate escalation.

### 7.3. Basis for Setting Thresholds

Thresholds can be derived from:

- Risk appetite and risk tolerance.
- Legal, regulatory, and contractual obligations.
- Incident history and exposure levels.
- Control objectives and remediation deadlines.
- Asset and data classification.
- Remediation capacity and resources.
- Trend analysis and normal variance.
- Expert input and approval by competent authority.

Do not rely solely on historical averages to set thresholds. If an organization has tolerated high risk for a long time, using history as the benchmark can normalize an unacceptable state.

### 7.4. Absolute Thresholds and Trend Thresholds

Absolute thresholds compare the current value against a limit, such as the number of expired exceptions. Trend thresholds evaluate the rate or direction of change, such as overdue permissions rising for three consecutive periods.

A metric still below an absolute threshold but rising rapidly may warrant early warning. Conversely, a high value that is declining still requires monitoring and should not be ignored until it returns to an acceptable level.

### 7.5. Thresholds by Criticality

Different thresholds may apply across asset or data tiers:

- Critical systems.
- Sensitive data.
- Privileged accounts.
- Critical vendors.
- Production environments.

When aggregating, display scope and weighting clearly. Do not let a large volume of low-criticality assets hide a severe case on a critical asset.

### 7.6. Actions on Threshold Breach

Every threshold must be linked to response rules:

1. Verify data and scope.
2. Identify related risks and the extent of escalation.
3. Notify the KRI owner and risk owner.
4. Analyze root causes and mitigating measures.
5. Escalate according to tier and deadline.
6. Document decisions, actions, and accountable owners.
7. Monitor until the KRI returns within limits or the risk is addressed under proper authority.

Breaching a threshold does not always mean halting operations. Decisions depend on risk type, obligations, and authority; however, signals must never be ignored simply because no incident has happened yet.

## 8. Data Sources and KRI Quality

A KRI is only as reliable as its input data. Asset inventory inaccuracies, missing logs, or extraction changes can distort a metric even when the formula is correct.

### 8.1. Common Data Sources

- Asset and configuration management systems (CMDB/asset inventory).
- IAM/IGA and directory services.
- Vulnerability and patch management tools.
- SIEM, EDR, NDR, and monitoring platforms.
- Ticketing and incident management systems.
- Change and deployment management tools.
- Risk register and exception records.
- Vendor management systems.
- Backup, recovery, and business continuity testing platforms.
- Cloud posture and configuration tools.
- Audit and control assessment records.

### 8.2. Data Quality Dimensions

| Dimension | Question |
|---|---|
| Completeness | Are all required records and in-scope items present? |
| Accuracy | Do values reflect the true actual state? |
| Timeliness | Is data updated fast enough for warning purposes? |
| Consistency | Do periods and systems apply the same definition? |
| Uniqueness | Are duplicate records inflating counts? |
| Traceability | Can figures be traced to the source and calculation method? |
| Integrity | Is data protected against unauthorized modification? |

### 8.3. Data Lineage

Data lineage describes the path of data from source to indicator and report. For each KRI, document:

- Source system.
- Data fields used.
- Filters and exclusion rules.
- Processing or aggregation steps.
- Calculation formula.
- Cutoff and refresh schedule.
- Dashboards or reports consuming the result.
- Data validator.

When sources or formulas change, maintain versions and evaluate whether cross-period results remain comparable.

### 8.4. Missing or Erroneous Data

If a source fails to update, data is missing, or results are anomalous:

- Flag the data status as invalid or unavailable.
- Record the timestamp of the last reliable data.
- Assign an owner to resolve the data issue.
- Assess whether the gap increases oversight risk.
- Do not insert estimated figures without documenting the methodology.
- When estimation is necessary, disclose scope, assumptions, and confidence level.

Missing data on a key risk can itself be a governance signal needing action, especially when the organization cannot prove assets or access permissions are covered.

### 8.5. Controlling Changes to Measurement

When changing formulas, sources, or scope:

1. Document the reason for the change.
2. Assess impact on the time series.
3. Run parallel calculations if needed.
4. Approve the updated definition.
5. Record the effective date and version.
6. Annotate reports so readers do not misinterpret trends.

## 9. KRI Catalog in Information Security Governance

The KRI catalog should reflect the organization's key risks, not merely topics that are easy to measure. Below are examples for reference and tailoring to context.

### 9.1. Identity and Access

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Ownerless privileged accounts | Number of privileged accounts lacking a confirmed owner | Unclear accountability and uncontrolled privileges |
| Unreviewed sensitive permissions | Percentage of due permissions lacking a decision | Residual or excessive privileges |
| Active leaver accounts | Number of accounts belonging to terminated staff still retaining access | Delayed access revocation |
| Overdue temporary permissions | Number of temporary permissions unrevoked past expiration | Exceptions turning into permanent access |
| Unattributed service accounts | Number of non-human identities lacking an owner or description | Difficulty controlling workload privileges |

### 9.2. Vulnerabilities and Configuration

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Overdue critical vulnerabilities | Number or rate of vulnerabilities past remediation deadline | Exposure to exploitation |
| Unscanned critical assets | Percentage of critical assets lacking a valid scan result | Vulnerability management blind spots |
| Open critical cloud misconfigurations | Number of open critical posture findings | Misconfigurations exposing data or services |
| Ownerless assets | Number of critical assets lacking an owner | Unclear risk remediation accountability |
| Unsupported components | Number of workloads running end-of-life components | Vulnerability exposure and missing patches |

### 9.3. Data and Privacy

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Sensitive repositories with broad sharing | Number or rate of repositories exceeding policy | Unintended data disclosure |
| Unclassified data | Percentage of important datasets lacking classification | Inability to determine protection requirements |
| Overdue data retention exceptions | Number of unresolved retention exceptions | Data retained longer than necessary |
| Ownerless data copies | Number of sensitive copies lacking an owner | Difficulty managing access and deletion |

### 9.4. Incidents and Detection Capability

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Critical incident detection time | Median time from first signal to confirmation | Slow detection capability |
| Overdue critical alerts | Number of alerts breaching triage SLA | Response gaps |
| Recurring root-cause incidents | Number of incidents with a previously logged root cause recurring | Ineffective improvement actions |
| Critical assets missing logs | Percentage of assets not sending mandatory logs | Reduced investigation and monitoring visibility |
| Overdue post-incident actions | Number of overdue improvement actions by severity | Known risks remaining unaddressed |

### 9.5. Vendors and Supply Chain

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Overdue critical vendor assessments | Percentage of due vendors with incomplete assessments | Lack of visibility into external controls |
| Open critical vendor findings | Number of findings without remediation or adequate mitigation | Residual third-party risk |
| Undeclared subcontractors | Number of critical services with unverified subcontractors | Supply chain blind spots |
| Critical services lacking exit plans | Number of services lacking an evaluated exit plan | Vendor dependency and lock-in |

### 9.6. Continuity and Recovery

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Critical services untested for recovery | Percentage of due services lacking test results | Unverified recovery capability |
| Recovery tests missing targets | Number of services failing RTO/RPO | Recovery capability below business need |
| Unverified backups | Percentage of important backups without restore testing | Uncertainty over data recoverability |
| Unmitigated single points of failure | Number of single points of failure in critical services | Risk of prolonged outage |

### 9.7. Policies and Exceptions

| KRI | Reference Measurement | Risk Reflected |
|---|---|---|
| Overdue control exceptions | Number of expired exceptions neither closed nor re-approved | Prolonged policy deviation |
| Residual risks above appetite | Number of above-threshold risks lacking valid treatment decisions | Unacceptable risk level |
| Overdue critical audit actions | Number of critical findings not remediated on time | Known control gaps |
| Unreviewed key policies | Percentage of due policies not yet reviewed | Rules potentially becoming outdated |

Do not apply every KRI above to every organization. Select a lean catalog focused on important risks supported by sufficiently reliable data.

## 10. Detailed Example of Designing a KRI

### 10.1. Risk Context

An organization stores customer data across multiple systems. Employees may change roles or transfer units; vendors hold support access to certain systems. The organization identifies the risk that residual access permissions could lead to unauthorized access or data exfiltration.

### 10.2. Risk Statement

Because access permissions are not reviewed and revoked promptly when job needs change, identities that no longer require access may continue accessing customer data, leading to unauthorized disclosure, modification, or misuse.

### 10.3. Selecting the KRI

KRI Name: **Percentage of sensitive access permissions not confirmed on time**.

| Attribute | Definition |
|---|---|
| ID | KRI-IAM-01 |
| Related risk | Unauthorized access to customer data via residual permissions |
| Objective | Track the extent of sensitive permissions lacking timely owner confirmation |
| Numerator | Number of sensitive permissions due for review without a valid decision |
| Denominator | Total sensitive permissions due in the period |
| Formula | Numerator / denominator x 100% |
| Unit | Percentage |
| Source | IAM/IGA, data catalog, and access review records |
| Frequency | Monthly |
| KRI owner | IAM governance team |
| Risk owner | Data access risk owner |
| Recipients | Data Owner, CISO, or governance tier per matrix |
| Action | Identify overdue permissions, escalate, and prioritize review/revocation |

### 10.4. Illustrative Thresholds

| Level | Value | Interpretation |
|---|---:|---|
| Green | Below 2% | Within internal monitoring limits |
| Amber | 2% to below 5% | Requires root-cause analysis and remediation plan |
| Red | 5% or higher | Escalate and assess exposure level |

The organization may establish a separate rule that any overdue administrative permission or access to a particularly sensitive dataset must be escalated immediately, even if the overall rate remains Green. Aggregate thresholds must never mask severe exceptions.

### 10.5. Interpreting Results

Suppose 1,000 sensitive permissions are due this period, of which 40 lack a review decision:

[
\frac{40}{1000}\times 100\% = 4\%
\]

The result falls in the Amber zone under the illustrative thresholds. The responsible owner must examine:

- Which units or systems hold the unreviewed permissions?
- Are data owners and reviewers assigned?
- Is the input data complete and current?
- Which permissions can be revoked immediately per procedure?
- Are there privileged or data-export permissions among the unreviewed group?
- Why was the campaign delayed, and what process changes are needed?

Do not conclude that risk increased by exactly 4% or that the probability of a data breach is 4%. The indicator shows the percentage of due permissions lacking a decision, not incident probability.

### 10.6. Action and Verification

The IAM team works with Data Owners to complete reviews and revoke or adjust unnecessary permissions. The data governance team checks effective permissions after changes. The KRI owner monitors the rate in the next period and verifies whether the causes of review delays have been resolved.

## 11. Aggregating KRIs Without Masking Risk

Leadership often needs an enterprise view, but aggregating multiple KRIs can strip away context or produce a score that misrepresents actual risk.

### 11.1. Aggregating by Risk and Unit

Aggregation can be organized by:

- Risk domain: IAM, data, infrastructure, vendors, business continuity.
- Business unit or product.
- Asset criticality.
- Data classification.
- Vendor or service.
- Risk owner.

Each aggregation must preserve drill-down traceability to detailed figures and source scope.

### 11.2. Do Not Sum Metrics of Different Nature

Do not combine rates, counts, durations, and ratings into a single total without a sound normalization method. For instance, 3% overdue access permissions cannot simply be added to 5 days of outage or 4 overdue vendor assessments.

If a composite score is required, publish the normalization method, weights, missing-data handling, and limitations. Readers must understand what the composite score means and what severe cases it might conceal.

### 11.3. Never Let Averages Hide Outliers

A unit may show a low overdue permission rate overall while still having one administrative account with access to all data. Reports must surface critical exceptions separately, not just averages.

### 11.4. Trend Analysis

Read KRIs across multiple periods to identify:

- Upward or downward trends.
- Rate of change.
- Seasonality or operational cycles.
- Impact of scope changes.
- Impact of remediation actions.
- Variance across comparable groups.

When scope or formulas change, annotate reports to avoid invalid cross-period comparisons.

## 12. KRI Reporting

Reports must suit their audience. Operational owners need details to act; leadership needs trends, threshold breaches, impact, and required decisions.

### 12.1. Report Contents

A KRI report should contain:

- Reporting period and data cutoff date.
- KRI catalog and associated risks.
- Current and historical values.
- Thresholds and status.
- Trends and commentary.
- Data quality, completeness, and limitations.
- Drivers of variance.
- Ongoing actions.
- Owners and deadlines.
- Items requiring escalation or decision.

### 12.2. Illustrative KRI Table

| KRI | Prior Period | Current | Threshold | Status | Action |
|---|---:|---:|---|---|---|
| Unreviewed sensitive permissions | 1.5% | 4.0% | Red at 5% | Amber | Complete reviews and identify delayed units |
| Overdue critical vulnerabilities | 12 | 18 | Red at 15 | Red | Escalate to system owner |
| Overdue critical vendor assessments | 3% | 2% | Red at 8% | Green | Continue monitoring |
| Critical services untested for recovery | 10% | 10% | Red at 15% | Green | Schedule missing tests |

Figures in the table are hypothetical illustrations only. Status must be determined by the organization's approved thresholds, not the example values shown here.

### 12.3. Reporting by Tier

**Operational tier** needs:

- Lists of specific records and assets.
- Action owners.
- Deadlines and action statuses.
- Causes of data anomalies.

**Risk/unit management tier** needs:

- Trends by risk group.
- KRIs breaching thresholds.
- Impact and residual risk.
- Delayed actions and dependencies.

**Executive tier** needs:

- Key risks exceeding appetite.
- Trends affecting objectives.
- Required decisions or resources.
- Major exceptions and deadlines.
- Data confidence levels.

### 12.4. Visual Presentation

Dashboards may use:

- Threshold-based status indicators.
- Period-over-period trend charts.
- Lists of breached KRIs.
- Breakdowns by unit, asset, or data type.
- Action and aging tables.
- Annotations for formula or scope changes.

Colors do not replace interpretation. Reports must clearly indicate “missing data,” “not applicable,” and “pending verification” to avoid confusion with Green.

## 13. Turning KRI Signals into Action

A KRI's value lies in supporting decisions. When an indicator breaches a threshold or trends adversely, the organization needs a clear response workflow.

### 13.1. Response Process

1. **Verify data:** check source, scope, timestamp, and calculation errors.
2. **Identify the risk:** link the KRI to the risk register and scenario.
3. **Assess severity:** evaluate affected assets, data, impact, and related controls.
4. **Analyze root cause:** determine whether the shift stems from actual risk or data/scope changes.
5. **Select action:** reduce exposure, fix controls, add monitoring, or accept risk under authority.
6. **Escalate:** notify accountable parties per threshold and deadline rules.
7. **Track:** update progress, residual risk, and KRI values.
8. **Verify effectiveness:** confirm actions reduced the underlying risk conditions.

### 13.2. Distinguishing Real Shifts from Data Errors

A KRI increase may stem from:

- Genuine risk increase.
- Expanded measurement scope.
- Improved detection tools.
- Newly integrated data sources.
- Changed filtering rules or formulas.
- Duplicate records or data entry errors.

Verify the cause of a fluctuation before drawing conclusions. However, never use an unverified data-error hypothesis to delay response when signs of serious exposure exist; apply interim mitigations while verifying figures in parallel.

### 13.3. Action Register

When a KRI breaches a threshold, log the action:

| Field | Content |
|---|---|
| Action ID | Action identifier |
| KRI ID | Triggering indicator |
| Risk ID | Associated risk |
| Trigger | Value and threshold at trigger time |
| Cause | Known or hypothesized root cause |
| Action | Work to be performed |
| Owner | Accountable person |
| Due date | Deadline |
| Interim measure | Temporary mitigation |
| Evidence | Completion evidence |
| Verification | Verifier and verification method |
| Status | Action status |

### 13.4. When Can an Alert Be Closed?

Do not close an alert merely because the KRI drops below the threshold for one period. Check:

- Has the root cause been addressed?
- Did the value drop because of missing data or narrowed scope?
- Are new controls operating effectively?
- Is enhanced monitoring still needed?
- Is residual risk within appetite?
- Has competent authority confirmed the outcome?

For some KRIs, sustained stability across multiple periods is required before closing actions or lowering monitoring intensity.

## 14. KRI Governance and Accountability

KRIs must be governed as part of the risk management system, not as an isolated reporting spreadsheet.

### 14.1. Roles

| Role | Responsibility |
|---|---|
| Board/Risk Committee | Oversees key risks, risk appetite, and threshold breaches per authority |
| Executive management | Allocates resources, decides treatments, and tracks key issues |
| Chief Risk Officer/Risk function | Governs the KRI framework, methodology, aggregation, and escalation |
| CISO/Information Security | Defines security KRIs and provides technical risk interpretation |
| Risk owner | Accountable for the risk and treatment actions |
| KRI owner | Maintains indicator definition, thresholds, interpretation, and reporting |
| Data owner/source owner | Ensures source data is accurate, complete, and timely |
| Analytics/reporting team | Calculates, validates, and presents results |
| Internal audit | Independently assesses KRI process design and operation |

One person may hold multiple roles in a smaller organization, but responsibilities must be clear and self-validation of data, thresholds, and effectiveness without proper oversight must be avoided.

### 14.2. KRI Approval

The approval workflow should establish:

- Who proposes KRIs.
- Who confirms risk alignment.
- Who approves definitions and thresholds.
- Who supplies and validates data.
- Who receives reports.
- Who decides actions upon breach.
- Who is authorized to modify or retire a KRI.

### 14.3. Reviewing the KRI Catalog

Review the catalog periodically and whenever:

- Risks change or new risks emerge.
- Business models or technologies change.
- An indicator loses meaning or fails to trigger action.
- Data sources become unreliable.
- Thresholds are no longer appropriate.
- Risk appetite or tolerance changes.
- Incidents reveal that the catalog missed critical signals.

Retiring a KRI requires rationale and approval. Removing an indicator simply because it is inconvenient or frequently Red can blind the organization to a critical risk signal.

## 15. Limitations and Biases in Using KRIs

KRIs can create an illusion of control if the organization focuses on numbers while overlooking data quality and context.

### 15.1. Selecting Easy-to-Measure Indicators Over Meaningful Ones

Alert counts are easy to pull, yet may not reflect actual risk if many alerts are duplicates or low severity. Select indicators based on their link to risk, not reporting convenience.

### 15.2. Too Many KRIs

An oversized catalog makes it hard to focus, increases collection effort, and dilutes critical alerts. Prioritize indicators linked to major risks, clear owners, and concrete actions.

### 15.3. Unjustified Thresholds

Arbitrary thresholds can cause constant alert fatigue or fail to flag dangerous exposure. Document rationale, pilot thresholds, and calibrate against real data.

### 15.4. Mistaking Lagging Indicators for Early Warnings

Monthly incident counts reflect events that already occurred. Relying on them as the sole early warning leaves rising pre-incident exposure unnoticed.

### 15.5. Optimizing Numbers Instead of Reducing Risk

If teams are judged solely on finding counts or overdue rates, they may narrow reporting scope, reclassify items, or close records prematurely. Verify quality, scope, and real outcomes while avoiding incentives to hide problems.

### 15.6. Averages Masking Severe Cases

Overall rates may look low while one critical asset remains at high risk. Maintain dedicated thresholds for critical cases and surface exceptions explicitly.

### 15.7. Ignoring Latency

A KRI updated quarterly cannot warn effectively about access rights or configurations changing daily. Update frequency must match the speed of change and required response window.

### 15.8. Confusing Correlation with Causation

Two indicators rising together do not prove one caused the other. Analyze root causes and evidence before drawing conclusions.

### 15.9. Failing to Update When Scope Changes

When new systems are onboarded or assets are retired, denominators and interpretations shift. Failing to update scope makes trends inaccurate.

## 16. Practical Example: Vendor Risk KRI Set

An enterprise uses cloud providers, payment processors, and a customer support platform. Several vendors handle sensitive data and support critical services. The organization wants to monitor risks across due diligence, controls, incidents, and service exit readiness.

### 16.1. Risk Statement

Because the organization relies on external vendors and lacks sufficient visibility into their controls, changes, or recovery capabilities, incidents or control failures at a vendor could expose data, disrupt services, or prevent the organization from meeting obligations.

### 16.2. Proposed KRI Catalog

| KRI | Formula or Measurement | Signal |
|---|---|---|
| Overdue critical vendor assessments | Overdue vendors / total critical vendors due | Lack of current visibility into controls |
| Open critical findings | Number of findings lacking remediation evidence or accepted mitigation | External control gaps |
| Unverified subcontractors | Number of critical services with unassessed subcontractors | Supply chain blind spots |
| Incidents breaching notification SLA | Number of incidents missing contractual deadline | Coordination and obligation compliance |
| Services lacking exit plans | Number of critical services without a tested exit plan | Vendor lock-in and prolonged outage |

### 16.3. Interpreting Results

Suppose the rate of overdue critical vendor assessments drops while open critical findings rise. One cannot conclude overall risk has fallen based solely on the first metric. The organization must examine due diligence quality, finding severity, aging, compensating controls, and vendor remediation capacity.

If a payment service vendor has an open critical finding, that case may need immediate escalation even if overall rates are low. Reporting must preserve visibility at the individual critical vendor and service level.

### 16.4. Actions

- Require the vendor to provide updated evidence and a remediation plan.
- Evaluate interim risk-reduction measures.
- Restrict data scope or access permissions where necessary.
- Verify recovery capability and exit options.
- Update residual risk and make decisions under proper authority.
- Re-evaluate contracts or alternative vendors if risk cannot be managed.

## 17. Practical Example: KRI for Critical System Vulnerabilities

An organization operates servers and applications processing customer data. The vulnerability management team wants a KRI enabling leadership to see backlog levels that could increase exploitation risk.

### 17.1. Defining the KRI

Name: **Number of overdue critical vulnerabilities on critical assets**.

Definition:

- Scope: production assets classified as critical.
- Numerator: vulnerabilities classified as critical, past policy deadline, without verified remediation status.
- Unit: count.
- Source: vulnerability management tool, CMDB, and ticketing system.
- Frequency: weekly.
- Owner: Vulnerability Management Lead.
- Recipients: system owners, CISO, and Risk Owner.

### 17.2. Interpretation

If the count rises from 8 to 15, verify:

- Were new assets brought into scope?
- Did the scanner detect additional vulnerabilities or reclassify severity?
- Are vulnerabilities concentrated in one system or operations team?
- Were patches or compensating controls applied without updating tickets?
- Are affected assets externally exposed or handling sensitive data?
- Are any vulnerabilities known to be actively exploited?

### 17.3. Actions

Prioritize exploitable, high-impact assets; apply exposure-reduction measures when patching is delayed; verify patches or compensating controls; escalate breaches past deadlines; and update the KRI once data is confirmed.

Do not report only the total count. Break down by critical asset, severity, exploitability, age, and remediation status.

## 18. KRI Dictionary Template

Maintain a unified KRI dictionary to prevent identical names from having different formulas or interpretations.

```text
KRI_ID:
KRI_NAME:
RISK_ID:
RISK_STATEMENT:
PURPOSE:
INDICATOR_TYPE: LEADING / LAGGING / QUALITATIVE / QUANTITATIVE
DESCRIPTION:
UNIT:
SCOPE:
NUMERATOR:
DENOMINATOR:
FORMULA:
INCLUSION_RULES:
EXCLUSION_RULES:
DATA_SOURCE:
DATA_OWNER:
COLLECTION_METHOD:
CALCULATION_OWNER:
FREQUENCY:
REPORTING_PERIOD:
DATA_AS_OF:
THRESHOLD_GREEN:
THRESHOLD_AMBER:
THRESHOLD_RED:
THRESHOLD_RATIONALE:
KRI_OWNER:
RISK_OWNER:
REPORT_RECIPIENTS:
ESCALATION_RULE:
ACTION_ON_BREACH:
DATA_QUALITY_LIMITATIONS:
VERSION:
APPROVED_BY:
EFFECTIVE_DATE:
LAST_REVIEW_DATE:
NEXT_REVIEW_DATE:
```

Not every field applies to every metric, but fields covering linked risk, definition, source, thresholds, owners, and actions must be defined. The dictionary must include versioning and change history.

## 19. KRI Design and Operations Checklist

Before approving a KRI:

- Is the KRI linked to a specific risk in the risk register?
- Does the indicator reflect a meaningful condition or trend?
- Is the KRI clearly distinguished from KPIs and KCIs?
- Are the formula, unit, scope, and filtering rules clear?
- Are data sources complete and reliable?
- Can results be traced back to the source?
- Are thresholds justified and approved?
- Are the KRI owner, risk owner, and report recipients assigned?
- Are actions and deadlines defined for threshold breaches?

During operations:

- Is data updated on schedule?
- Are data quality and scope checked?
- Are fluctuations interpreted in context?
- Is missing data distinguished from Green status?
- Are critical exceptions surfaced separately?
- Are actions tracked and verified?
- Are formulas and thresholds version-controlled?
- Does the KRI still accurately reflect current risk?

During catalog reviews:

- Do emerging risks require new KRIs?
- Are any KRIs no longer adding value?
- Are there data blind spots or excessively lagging indicators?
- Do thresholds still match risk appetite and treatment capacity?
- Does any indicator incentivize misreporting or superficial optimization?
- Is additional qualitative analysis or supporting data needed?

## 20. Self-Check

### Question 1

The rate of overdue critical vulnerabilities increased from 2% to 4%. Can we conclude that the probability of being attacked has doubled?

**Hint:** No. The metric indicates an increase in overdue vulnerabilities, reflecting an exposure condition. Incident probability also depends on exploitability, exposure, asset value, compensating controls, and threat context.

### Question 2

The on-time completion rate of access review campaigns is 98%. Is this metric a KRI or a KCI?

**Hint:** Typically it is a KCI if the goal is to measure execution of the access review control. It can support a KRI if linked to residual access risk and supported by evidence that completion reflects exposure. State the intended purpose clearly.

### Question 3

A KRI has no data for the period. Should it be displayed as Green so reporting is uninterrupted?

**Hint:** No. Display a missing or invalid data status, note the timestamp of the last valid data, and assign an owner to resolve it. Missing data can itself impair risk oversight.

### Question 4

A KRI stays Red for three consecutive periods without an incident occurring. Can it be retired because its alerts failed to predict an incident?

**Hint:** Do not retire it solely because no incident occurred. KRIs track exposure conditions, not guaranteed event forecasts. Evaluate whether it remains linked to risk, whether thresholds are appropriate, and whether actions are needed.

### Question 5

The rate of overdue critical vendor assessments dropped, yet one critical vendor has an open critical finding. How should the report present this?

**Hint:** Report the overall trend and separately highlight the open critical finding for that vendor. Never allow an aggregate rate to obscure a high-impact exception.

### Practical Exercise

Select an information security risk such as unauthorized data access, system vulnerabilities, vendor incidents, or service disruption. Design a KRI suite for that risk:

| Element | Requirement |
|---|---|
| Risk statement | State cause, event, and consequence |
| Monitored conditions | Identify factors signaling rising risk |
| KRIs | Propose at least three metrics and classify as leading/lagging |
| Definition | Write formula, unit, scope, and calculation rules |
| Data | Identify source, owner, and quality checks |
| Thresholds | Propose Green/Amber/Red and explain rationale |
| Reporting | Define recipients, frequency, and trend presentation |
| Actions | Document action, owner, deadline, and verification upon breach |
| Limitations | State what the KRI cannot conclude and what data is missing |

Then create three periods of hypothetical data. Analyze the trend, identify which period requires escalation, and explain why. Verify whether a critical case is hidden by the aggregate rate.

## Key Takeaways

KRIs are indicators that track exposure levels and trends of key risks. A KRI must link to a risk statement, have a clear definition and formula, reliable data sources, approved thresholds, an owner, and breach actions. KRIs differ from KPIs and KCIs in measurement purpose, yet must be read together to understand risk, control effectiveness, and operational performance. Leading indicators detect adverse conditions early; lagging indicators reflect events that occurred. Missing data must never be treated as safe, thresholds must not mask severe exceptions, and every action must be tracked until risk reduction effectiveness is verified.
