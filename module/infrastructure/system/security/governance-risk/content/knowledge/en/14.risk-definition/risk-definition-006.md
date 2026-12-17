# Risk Exposure

In information security risk governance, the question “what is risk?” helps an organization identify an uncertain event that could affect objectives. **Risk exposure** goes a step further: to what degree is the organization exposed to that risk, in what context, and over what timeframe? This concept helps compare situations, determine what requires priority, and evaluate whether controls reduce risk.

Risk exposure can be understood as **the level of risk the organization is currently bearing or may bear from a specific risk scenario**. This level depends on the scenario's likelihood of occurrence, consequences if it occurs, controls currently operating, conditions making assets susceptible, and related uncertainties. Exposure is the result of a grounded estimation activity; it is not a directly measurable property, nor is it an inherently exact number.

## 1. Risk Exposure Is Tied to a Specific Scenario

Meaningful exposure cannot be assessed by simply writing “the system is at risk of attack” or “data is important”. A useful assessment must describe causes, events, and consequences. The following structure can be used:

> Due to **[threat or cause]** exploiting **[weakness or exposure condition]**, **[risk event]** may occur against **[asset or process]**, leading to **[impact on objectives]** within **[assessment timeframe]**.

Example: “Due to a cloud storage bucket being configured with public read permissions, unauthorized individuals may access customer records, exposing personal data and disrupting customer request handling over the next 12 months.” This scenario identifies which asset is affected, what event could occur, and what consequences need assessment.

One asset may be associated with multiple scenarios. An application server may face risks of data leakage, service disruption, or compromise to pivot against other systems. Each scenario has its own causes, likelihood, and consequences, so exposure should be assessed per scenario before considering the overall picture.

## 2. Factors Determining Exposure Level

### Likelihood

Likelihood describes how likely a scenario is to occur within a defined timeframe. Depending on available data, organizations may express it as probability, frequency, or a qualitative scale such as rare, unlikely, possible, likely, and almost certain.

When estimating likelihood, consider factors such as:

- Prevalence and capability of threat actors; their motives and opportunities.
- Ease of exploiting weaknesses, asset reachability, and network exposure level.
- Incident history, alerts, test results, and relevant threat intelligence data.
- Actual effectiveness of preventive, detective, and responsive controls.
- Upcoming changes, such as exposing services to the Internet, launching new features, or changing vendors.

Likelihood should not be inferred solely from a single vulnerability's severity rating. Even a technically high-scoring vulnerability must be placed in context: whether the asset is reachable, whether a viable exploit path exists, and whether current controls block the scenario.

### Impact

Impact describes the consequences to the organization if the scenario occurs. In information security, impact is typically evaluated across multiple dimensions:

| Impact Dimension | Assessment Questions |
|---|---|
| Confidentiality | Which data could be viewed, copied, or disclosed without authorization? |
| Integrity | Which data, configurations, or transactions could be altered inaccurately? |
| Availability | Which services or processes could stop operating, and for how long? |
| Legal and compliance | Which contractual duties, regulations, or notification requirements could the organization breach? |
| Financial and operational | What losses, recovery costs, incident handling expenses, or disruptions could arise? |
| Customer and reputation | How could trust, customer relationships, or service delivery capability be affected? |

Impact levels should be assessed by consequences to organizational objectives, not only by record counts or technical system tier. An incident affecting little data yet halting an essential process can still carry very high impact.

### Controls and Exposure Conditions

Existing controls can reduce likelihood, reduce impact, or shorten how long the organization bears consequences. For example, multi-factor authentication can reduce the likelihood of account takeover; tested backups can reduce ransomware impact; encryption can limit consequences when data is stolen if keys are properly protected.

When assessing, examine both control design and operation. A policy requiring multi-factor authentication does not prove every account has enabled it. Automatically created backups do not prove data can be restored within required timeframes. Credit exposure reduction only when adequate evidence exists regarding coverage, configuration, operation, and effectiveness.

Exposure conditions should also be documented clearly: whether the service is accessible from the Internet, whether data is shared with third parties, whether privileged accounts are used routinely, and whether the system relies on a single vendor. These factors alter the likelihood or consequences of the scenario.

## 3. Estimating Exposure Using Qualitative Methods

When probability and loss data are not sufficiently reliable, organizations can use qualitative scoring scales. A common approach scores likelihood and impact on a 1 to 5 scale, then multiplies the two scores:

\[
\text{Risk score} = \text{Likelihood} \times \text{Impact}
\]

Example likelihood scale:

| Score | Level | Illustrative Interpretation |
|---:|---|---|
| 1 | Rare | Could occur only under exceptional conditions; no notable signs observed. |
| 2 | Unlikely | Could occur, but requires multiple favorable conditions. |
| 3 | Possible | Has a plausible pathway or similar signs have occurred. |
| 4 | Likely | Conditions for occurrence are quite favorable or have appeared repeatedly. |
| 5 | Almost certain | Ongoing, recurring frequently, or very likely within the assessment period. |

Example impact scale:

| Score | Level | Illustrative Interpretation |
|---:|---|---|
| 1 | Negligible | Minor effect, handled through routine operations. |
| 2 | Low | Disruption or loss confined to a small group. |
| 3 | Medium | Noticeable impact on a process or customer group; requires coordinated handling. |
| 4 | High | Significant impact on services, obligations, or multiple units. |
| 5 | Very high | Threatens essential objectives, causing major loss or severe legal consequences. |

If likelihood is scored 3 and impact is scored 5, the risk score is 15. The organization can map scores to low, medium, high, and critical levels according to an approved matrix. Illustrative example: 1–4 is low, 5–9 is medium, 10–16 is high, and 17–25 is critical. These thresholds are not universal standards; methodology, level descriptions, and classification thresholds must be agreed in risk governance policy.

Multiplying scores helps sort and communicate consistently, yet has limitations. Two scenarios can both score 10 even if one has likelihood 2 and impact 5 while the other has likelihood 5 and impact 2. Treatment for those two situations may differ. Therefore, retain component scores, scenario descriptions, and scoring rationale. Organizations can also set special prioritization rules, such as requiring executive review for any scenario with impact level 5 even if the total score does not exceed the high threshold.

## 4. Estimating Exposure Using Quantitative Methods

When sufficiently good data exists, organizations can estimate exposure using probability and loss values. For a scenario within an assessment period:

\[
\text{Expected loss} = P(\text{event in period}) \times \text{Financial impact if it occurs}
\]

Suppose an organization estimates the probability of an incident occurring within one year at 20%, and the financial loss if it occurs at 2 billion VND. The expected annual loss is:

\[
0.20 \times 2,000,000,000 = 400,000,000\text{ VND}
\]

The figure of 400 million VND is the expected value under the chosen assumptions. It does not mean the organization will certainly lose 400 million VND, nor is it the maximum loss. In reality, loss could be zero if the event does not occur, or reach 2 billion VND or higher if the event occurs with greater-than-expected consequences.

In annualized loss analysis, the following formula can be used:

\[
\text{ALE} = \text{ARO} \times \text{SLE}
\]

Where:

- **ALE (Annualized Loss Expectancy)** is the expected annual loss.
- **ARO (Annualized Rate of Occurrence)** is the estimated number of occurrences per year.
- **SLE (Single Loss Expectancy)** is the estimated loss for a single occurrence.

For example, if an incident is expected to occur on average 0.2 times per year with a loss of 2 billion VND per occurrence, ALE is 400 million VND per year. Ensure ARO estimates fit the data and observation period; historical incident counts should not be reused mechanically when the environment has changed.

Quantitative analysis is useful when comparing control costs against avoided losses, budgeting, or explaining financial impact. However, information security data is often sparse, rare incidents can cause extreme consequences, and impacts like reputation or customer trust are difficult to monetize. When extreme losses are possible, examine worst-case scenarios, estimation ranges, and uncertainty rather than relying solely on averages.

## 5. Distinguishing Inherent, Current, and Residual Exposure

Exposure levels must be tied to control states so readers understand what the numbers represent.

| Concept | Meaning | Question to Answer |
|---|---|---|
| Inherent exposure | Estimated exposure before accounting for applied controls. | Without relevant controls, at what level could the scenario cause risk? |
| Current or residual exposure | Remaining exposure after considering existing controls and their actual effectiveness. | Given what is operating today, what risk level does the organization still face? |
| Target residual exposure | Remaining exposure the organization expects to achieve after completing selected treatment measures. | After executing the plan, at what level is risk expected to remain? |

Inherent exposure shows the baseline magnitude of the scenario's risk. Current exposure reflects the present situation and is typically a key basis for deciding whether immediate treatment is needed. Target residual exposure is an expected objective and must not be recorded as achieved before measures are deployed and verified.

One should not assume every control reduces both likelihood and impact simultaneously. An early detection measure can shorten incident dwell time and limit impact, yet does not stop an event from starting. An access control measure can reduce the likelihood of unauthorized access, yet does not alter the inherent sensitivity of the data. When updating scores, specify which component the control affects and what evidence supports the reduction.

## 6. Example: Assessing Exposure of a Cloud Customer Data Repository

An enterprise stores customer records in a cloud storage bucket. A misconfiguration could allow reading data from the Internet. The scenario is described as follows:

> Due to misconfigured public access permissions, external parties may read customer records in the storage bucket, leading to personal data exposure, incident response costs, and harm to customer trust over the next 12 months.

The assessment team determines the data has high sensitivity and consequences could affect legal obligations as well as customer care operations. The team uses a 1–5 scale and documents the following assumptions:

| Component | Rating | Illustrative Rationale |
|---|---|---|
| Current likelihood | 3 – Possible | Storage bucket is reachable from the Internet if misconfigured; no organization-level guardrail blocks public access yet. |
| Impact | 5 – Very high | Sensitive personal data could be accessed; notification, investigation, and remediation could be costly. |
| Current risk score | 15 – High | 3 × 5; under illustrative thresholds, requires a treatment plan and monitoring. |

The enterprise proposes measures: enforcing an organization-level policy blocking public access, continuous configuration checks, alerts when access permissions change, limiting stored data, and testing response procedures. After deployment, the team must verify coverage scope and operational results. If evidence shows likelihood drops from 3 to 1 while impact remains 5, target exposure is 1 × 5 = 5.

The target score drops from 15 to 5 primarily because likelihood is reduced. Impact remains high because if another sensitive data repository is exposed, consequences could still be severe. Therefore, the enterprise must check its acceptance thresholds and may still require further mitigation, monitoring, or risk acceptance approval at the appropriate level. Only after measures are operating and verified should the organization update current residual exposure to reflect actual results.

The example also shows that data encryption does not automatically solve every public access case. If an application or user holds decryption rights, an attacker might still read contents after gaining access. Controls must be chosen to match the exact path of the risk scenario.

## 7. Using Exposure to Make Decisions Against Risk Appetite

**Risk appetite** is the level and type of risk an organization is willing to accept in pursuit of objectives. **Risk tolerance** specifies acceptance limits within a particular scope or metric. **Risk exposure** is the estimated exposure for a scenario at a point in time. These three concepts are related yet do not substitute for one another: appetite and tolerance establish decision criteria; exposure provides the information to compare against those criteria.

For example, an organization may accept a brief outage on an internal system yet not accept the risk of customer data disclosure exceeding approved thresholds. Thus, two scenarios with the same risk score may still require different decisions due to impact types, legal duties, or strategic priorities.

When current exposure exceeds appetite or tolerance, the risk owner must propose a response option and implementation deadline. Common options include:

- **Avoid:** stop or modify the risk-generating activity, such as discontinuing an unnecessary integration.
- **Reduce/mitigate:** add or improve controls to lower likelihood, impact, or both.
- **Share or transfer:** allocate part of the consequences through suitable contracts, services, or insurance. The organization's governance and oversight accountability remains.
- **Accept:** retain exposure after assessment and approval by an authorized party according to policy.

An acceptance decision must record the scenario, residual exposure level, rationale, approver, validity period, re-evaluation triggers, and monitoring measures. Acceptance should not become an indefinite state; exposure can change as systems, threats, vendors, or business objectives evolve.

## 8. Monitoring Changes in Exposure

Exposure must be reviewed periodically and whenever significant changes emerge. Signals that can trigger re-assessment include:

- New critical vulnerabilities, active exploitation, or credible alerts affecting the system.
- Assets exposed to the Internet, modified access rights, expanded data collection, or connections to new systems.
- Controls disabled, expired, misconfigured, or failing test results.
- Incidents, near-misses, or detection of anomalous behavior.
- Changes in vendors, contracts, legal requirements, business workflows, or service criticality.

Organizations can use **Key Risk Indicators (KRIs)** to track factors raising or lowering exposure. Examples: percentage of storage buckets with public access permissions, number of overdue critical vulnerabilities, percentage of privileged accounts with MFA enabled, mean time to patch vulnerabilities, or count of anomalous access alerts. A KRI is a signal supporting assessment; no single metric fully represents a scenario's exposure.

When an indicator breaches an alert threshold, owners must verify whether assumptions about likelihood, impact, or control effectiveness still hold. Updated results should be saved in the risk record so score changes, assessors, timestamps, and supporting evidence remain traceable.

## 9. What Should an Exposure Assessment Record Contain?

An entry in a risk register or assessment record should contain at minimum the following information:

| Field | Content to Record |
|---|---|
| Risk ID and title | Unique identifier and short scenario description. |
| Asset, process, and owner | Affected object, dependent units, and risk owner. |
| Cause, event, consequence | Sequence of developments that could lead to objective impact. |
| Assessment period and scope | Timeframe, systems, locations, or units examined. |
| Existing controls | Relevant controls, scope of application, and evidence of effectiveness. |
| Likelihood and impact | Ratings or estimation ranges, with rationale and assumptions. |
| Current exposure | Score, classification level, or expected loss value per chosen method. |
| Appetite and decision | Acceptance level, response option, approver, and deadline. |
| Target exposure and monitoring | Expected post-treatment level, KRIs, alert thresholds, and next review date. |

The record should show which data has been verified and which parts are expert estimates. If information is incomplete, state confidence levels, assumptions, and plans to collect further evidence. Recording this helps decision-makers understand the limits of the figures and know when re-assessment is needed.

## 10. Common Mistakes

**Scoring without describing a scenario.** Without stating the event and consequences, likelihood and impact ratings become subjective, hard to compare, and difficult to assign accountability for.

**Equating exposure with technical vulnerabilities.** A vulnerability is one condition that can contribute to a scenario. Exposure also depends on accessibility, actors, controls, assets, and consequences.

**Treating controls on paper as effective controls.** Evidence of configuration, coverage, operation, and testing is required before crediting risk reduction.

**Looking only at a single aggregate number.** Aggregate scores can obscure differences between likelihood and impact. Always preserve components, explanations, and special prioritization rules.

**Comparing scores from different methodologies.** A score of 12 in two matrices does not necessarily mean the same thing if scales, assessment periods, or classification thresholds differ.

**Failing to update after changes.** An outdated assessment may no longer reflect the current environment once assets, threats, vendors, or controls have changed.

## 11. Practical Workflow

When assessing a risk exposure, follow this sequence:

1. Define objectives, assets, scope, and assessment period.
2. Write the scenario following the cause – event – consequence chain.
3. Gather information on threats, weaknesses, exposure conditions, and existing controls.
4. Estimate likelihood and impact, stating rationale, assumptions, and confidence.
5. Apply the organization's agreed qualitative or quantitative method to determine exposure.
6. Compare exposure against appetite and tolerance; identify who needs to decide.
7. Select a response option, set an owner, deadline, and target exposure.
8. Monitor KRIs, verify controls, and re-assess on schedule or upon changes.

Before concluding an assessment, practitioners should self-check: is the scenario specific enough; are likelihood and impact justified; have controls been verified; are scores explainable; has an authorized person decided; and is the next review date set? These questions turn exposure into a basis for action and governance evidence rather than merely a number in a spreadsheet.
