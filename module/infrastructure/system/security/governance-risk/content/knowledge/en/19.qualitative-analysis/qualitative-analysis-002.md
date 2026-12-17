# Likelihood scale: assessing the probability of risk occurrence

In information security risk management, a risk scenario needs to be examined across at least two aspects: the likelihood of occurrence and the impact if it occurs. **Likelihood** is the degree to which an event in a scenario is probable to occur within a defined timeframe and scope. A likelihood scale helps teams describe that probability using shared levels so that risks can be compared, communicated, and prioritized.

A scale is only useful when everyone interprets the levels the same way. If one person understands “possible” as an event that could happen in several years while another understands it as likely next month, the same score will carry different meanings. Therefore, when building or using a scale, the organization needs to align on the assessment period, event definition, evidentiary basis, and how controls are accounted for.

## 1. What is likelihood?

Likelihood describes how probable it is for a risk scenario to occur under the conditions being examined. It can be expressed as a probability, frequency, or qualitative level. In a qualitative scale, the assessor chooses a level such as rare, unlikely, possible, likely, or almost certain based on documented information and assumptions.

Likelihood must be tied to a **specific event**. For example, “experiencing a cyberattack” is too broad to assess. “Within the next 12 months, an administrator account for the order-processing system is compromised and used for unauthorized access” defines the event, target, and assessment period. With this specific description, the team can examine how the account is protected, accessibility, attack indicators, incident history, and control effectiveness.

Likelihood does not express how severe the consequences are. An event may be very easy to occur yet cause minor impact; another event may be rare yet cause massive consequences. Impact must be assessed separately and then combined according to the organization's risk management methodology.

## 2. Defining the event and assessment period before scoring

Before selecting a likelihood level, assessors need to clarify three elements:

- **Which event is considered to have occurred?** State an observable action or state, such as an account being accessed without authorization, data being misdirected externally, or a service failing to meet availability requirements.
- **Which scope is under review?** Identify the relevant systems, processes, user groups, data, vendors, or locations.
- **How long is the assessment period?** For example, the next 12 months, one deployment cycle, or the duration of a contract.

The assessment period directly affects likelihood. An event may have a much higher likelihood of occurring over 3 years than within 30 days. Therefore, two likelihood scores should not be compared if they use different assessment periods without conversion or explanation.

For risks tied to recurring activities, the event unit must be defined. For instance, “each time a data table is sent to a partner there is a risk of sending to the wrong recipient” is a per-transaction phrasing; “at least one misdirected transmission within 12 months” is an annual-period phrasing. These two formulations can lead to different estimates. Choose the phrasing aligned with governance objectives and use it consistently.

## 3. Five-level qualitative likelihood scale

A 5-level scale is typically simple enough for use across multiple teams while still distinguishing degrees of likelihood. The table below is an **illustrative template** for an event occurring at least once within the next 12 months. Organizations need to adjust descriptions and thresholds according to their risk types, data, and operational context.

| Score | Likelihood level | Illustrative 12-month probability | Interpretation |
|---:|---|---:|---|
| 1 | Rare | Under 5% | Occurs only under exceptional conditions; no direct indicators and multiple conditions must coincide. |
| 2 | Unlikely | 5% to under 20% | Could occur but not expected under normal conditions; some favorable conditions exist, yet significant barriers remain. |
| 3 | Possible | 20% to 50% | A plausible pathway exists; similar situations have occurred or necessary conditions are present. |
| 4 | Likely | Over 50% to 80% | Conditions for occurrence are quite favorable; recurring indicators, significant threat activity, or insufficient control effectiveness. |
| 5 | Almost certain | Over 80% | Event is ongoing, recurring frequently, or has a very high probability of occurring at least once during the assessment period. |

The percentage ranges above are reference benchmarks to help raters understand the relative meaning of each level. They are not mandatory standard thresholds for all organizations. If the organization lacks sufficiently reliable data to estimate probabilities, use the qualitative interpretation and evidence; do not fabricate false precision percentages just to fill in the table.

### Practical understanding of the levels

**Level 1 – Rare:** the scenario requires an unusual combination of conditions, the access path is difficult to form, and no signals suggest the event is approaching. For example, an isolated, air-gapped system with physical access controls and tested backup procedures may have low likelihood of unauthorized Internet access. However, if the system has manual data exchange paths, risk from those paths still needs to be examined.

**Level 2 – Unlikely:** the scenario could occur but requires several simultaneous conditions or faces substantial barriers. For example, an administrator account protected by multi-factor authentication, login monitoring, and access approval processes; compromise remains possible, yet there are currently no direct attack indicators and controls are operating well.

**Level 3 – Possible:** the scenario has a plausible occurrence path and necessary conditions are already present. For example, staff regularly receive external files, mail filters may miss some malicious attachments, and alerts have been issued about phishing campaigns targeting the industry. The team needs to review exposure levels, control effectiveness, and attack indicators before finalizing the score.

**Level 4 – Likely:** the event is supported by multiple indicators or favorable conditions. For example, an Internet-exposed administration service running a component with a widely exploited vulnerability, while patches have not been deployed and alerts have logged multiple related scanning attempts.

**Level 5 – Almost certain:** the event has already appeared, is ongoing, or has a very high probability of occurring within the assessment period. For example, a service account shows signs of repeated unauthorized use and the anomalous access permissions remain active. When signs of an ongoing incident exist, the organization must trigger the appropriate response process; scoring does not replace incident response.

## 4. Evidence to consider when estimating likelihood

A score should not be chosen based solely on intuition or a single technical metric. Assessors need to examine multiple factors related to the scenario's occurrence pathway.

### Threats and observed activity

Consider whether a threat actor has the motivation, capability, and opportunity to act. Indicators may include industry-targeted attack campaigns, vendor advisories, scanning activity, anomalous login attempts, phishing emails, or incidents at organizations with similar environments.

Not every alert carries equal weight. An active attack campaign targeting a common technology may increase the likelihood of a related scenario, but it must be verified whether the organization's system uses that technology, is exposed, and meets exploitation conditions.

### Vulnerabilities and exposure levels

Consider the ability of an actor to reach the asset and exploit existing conditions. Common factors include Internet-exposed services, overly broad access permissions, misconfigurations, unpatched components, lack of network segmentation, shared accounts, weak verification processes, or data shared through uncontrolled channels.

A severe vulnerability does not automatically equate to high likelihood. It is necessary to determine whether the vulnerability is relevant to the scenario, reachable, and has a practical exploitation path.

### Incident history and activity frequency

The organization's own incident history can provide important evidence. Look at the number of occurrences, observation period, completeness of logging, and changes in the environment. An absence of recorded incidents does not necessarily prove the event never happened; monitoring may have missed it or reporting processes may be incomplete.

When using data from other organizations or industry data, check similarity in scale, technology, operating model, and exposure level. External data is a reference basis and does not automatically represent probability at the organization.

### Effectiveness of existing controls

Controls can reduce the likelihood of a scenario occurring. For example, multi-factor authentication, least privilege, patch management, email filtering, network segmentation, change control, and login monitoring can reduce one or more pathways leading to the event.

Only recognize likelihood reduction when there is evidence of scope and operating effectiveness. A published policy, purchased tool, or designed configuration is not enough to prove a control is working. Review test results, coverage rates, operational logs, exceptions, and recent findings.

### Changes during the assessment period

Likelihood can change when the organization deploys new systems, exposes services to the Internet, switches vendors, grows user counts, migrates data to the cloud, or alters processes. Planned changes within the assessment period must also be considered, since a score based solely on current state can quickly become outdated.

## 5. Distinguishing probability, frequency, and qualitative levels

These three expressions are related but not identical:

| Representation | Meaning | Example |
|---|---|---|
| Probability | Chance that an event occurs at least once within a specified period | Estimated 20% probability of occurring at least once in 12 months. |
| Frequency / rate | Expected number of times an event occurs per unit of time or per opportunity | Average of 3 anomalous logins per month. |
| Qualitative level | Composite label based on descriptions, facts, and expert judgment | Level 3 – Possible. |

Do not convert between representations without clearly defining the event, unit of observation, and assumptions. For example, “there were 10 scans this month” does not mean there were 10 successful intrusions. Scanning is an observed activity; the risk event being assessed might be unauthorized access or data compromise.

For recurring events, past occurrence counts can help estimate future frequency if conditions are relatively stable. However, changes in user count, transaction volume, exposure, or controls can make historical rates obsolete. Record the denominator clearly—such as number of data transfers, accounts, operating days, or transactions—rather than just raw incident counts.

## 6. Likelihood scoring process

A consistent process helps assessors explain why a level was selected and enables others to review it.

1. **Standardize the scenario:** describe the cause, event, affected asset or process, and potential consequence.
2. **Lock in period and scope:** document the assessment period, systems, units, and operating conditions under review.
3. **Gather evidence:** examine incident history, alerts, test results, configurations, exposure levels, threat intelligence, and planned changes.
4. **Review controls:** identify which controls act on the event pathway and whether evidence shows they operate effectively.
5. **Compare against scale descriptions:** choose the level best matching agreed criteria, without scoring based on gut feeling about consequence severity.
6. **Document rationale and confidence:** state evidence, assumptions, dissenting views, and the certainty level of the estimate.
7. **Review and approve:** have process owners, relevant specialists, or authorized personnel verify important or disputed cases.

If evidence falls between two levels, assessors should compare each description and explain why the higher or lower level was chosen. A range such as “level 2–3, provisionally using level 3 out of caution” may be recorded if policy permits, while naming the decision-maker and plan to gather information to narrow the estimate range.

## 7. Examples of likelihood scoring

### Example A: administrator account at risk of compromise

An order management system allows administrators remote access. The assessment team defines the event as: “Within the next 12 months, an administrator account is compromised and used for unauthorized access to the system.”

The team gathers the following information:

- Administrator accounts can log in from the Internet.
- Multi-factor authentication is enabled for all administrator accounts.
- Login logs are centralized and anomalous login alerts exist.
- Some staff received phishing emails, though no administrator account compromise has been recorded.
- A recent check revealed one legacy administrator account without a confirmed owner.

The team may consider level 2 or 3. Multi-factor authentication and monitoring reduce certain compromise pathways; the unowned legacy account and phishing activity increase concern. If the legacy account still has access rights and is inadequately protected, level 3 may be more appropriate. If the team verifies the account has been disabled and controls provide full coverage, level 2 may be reasonable. The final score must be accompanied by verification evidence.

This example shows how a single technical detail can shift a likelihood score. Do not finalize scoring before verifying the status of the legacy account.

### Example B: vendor email service disruption

A customer support process relies on an external email service to send confirmations. The event to assess is: “Within the next 12 months, the vendor's email service goes down long enough to delay customer notifications.”

The team has data showing the vendor experienced two brief outages over the past 18 months. The contract includes a service level commitment, but the business does not yet have an automated fallback delivery channel. The team needs to determine whether the two previous outages involved the same service scope, duration, and root cause, and check changes in architecture and service terms.

If data confirms similar outages could recur and no backup channel exists, level 3 – Possible may be appropriate. If the vendor is experiencing widespread incidents or has announced changes increasing outage likelihood in the coming period, the team may consider a higher level. Contractual service level commitments do not automatically reduce event likelihood; they primarily define accountability and remedies when service levels are missed.

## 8. Distinguishing likelihood before and after controls

In risk management, it may be necessary to record likelihood across different states:

| State | Interpretation |
|---|---|
| Inherent likelihood | Likelihood of occurrence before accounting for controls designed to address the scenario. |
| Current likelihood | Likelihood of occurrence after considering existing controls and their actual effectiveness. |
| Target likelihood | Expected likelihood level after completing planned treatment measures. |

Inherent likelihood helps understand the baseline risk of a scenario. Current likelihood reflects the operating state and serves as the basis for deciding whether further treatment is required. Target likelihood is an objective, not an achieved result. Update current likelihood only after measures have been deployed and supported by verifiable evidence.

For example, an organization may estimate inherent likelihood of account compromise at level 4 because accounts are Internet-accessible with weak passwords. After deploying multi-factor authentication, revoking unused accounts, and reviewing logs, current likelihood may drop to level 2 if controls provide full coverage and operate effectively. If the measures are only planned, level 2 is merely target likelihood.

Not every control reduces likelihood. A backup and recovery measure typically reduces the consequence of a data loss incident, while the likelihood of a data deletion incident may remain unchanged. When scoring likelihood, count only controls that actually affect the probability of the event occurring.

## 9. Estimate confidence and handling missing data

A likelihood score is an estimate under uncertainty. Two scenarios both scored at 3 may have different confidence levels: one backed by multi-year incident data; the other based on interviews and several assumptions. Therefore, confidence should be recorded separately from the likelihood score.

Three illustrative confidence levels can be used:

| Confidence level | Description |
|---|---|
| High | Suitable data, current evidence, clear scope, and verified controls. |
| Medium | Some relevant data or evidence exists, but assumptions or gaps remain to be verified. |
| Low | Scarce or outdated data, difficult-to-define scope, or reliance primarily on expert opinion. |

Lack of data does not equal low likelihood. Zero recorded incidents may result from missing monitoring, incomplete reporting, or an event not yet occurring within a short observation sample. In this case, record “insufficient data” and state a verification plan, rather than automatically choosing level 1.

If experts disagree, document each party's viewpoint, rationale, and assumptions. An authorized person may select a provisional level per policy, but must define a review timeline and data to collect. For scenarios with very severe consequences, low confidence may justify deeper analysis or applying the organization's approved precautionary principle.

## 10. Calibrating the scale across teams

A scale yields consistent results only when teams interpret it similarly. Organizations should calibrate the scale before broad rollout and review it periodically.

### Building observable descriptions

Avoid defining levels merely with words like “low”, “medium”, “high”. Each level should describe conditions, evidence, and the assessment period. If percentages are used, specify that they represent probability of occurring at least once within which period and whether they apply to all scenario types.

### Using benchmark situations for alignment

Select several familiar scenarios in the organization and ask teams to score them independently. Then compare rationales, clarifying why one team chose level 2 and another chose level 4. The goal is to uncover differences in how events, assessment periods, data, and controls are understood; not to force everyone to pick the same score by decree.

### Guiding assessors

Guidance should explain how to write scenarios, evidence sources, how to evaluate controls, and how to record confidence. New assessors should review calibrated examples and have opportunities to discuss with experienced colleagues before independently scoring major risks.

### Monitoring consistency

Across assessment cycles, review similar scenarios scored differently across units, or cases where the same scenario's score changes without new evidence. Such discrepancies may indicate unclear scales, inconsistent data, or genuine shifts in context.

## 11. From likelihood score to risk level

Likelihood is one component of risk assessment. After scoring likelihood, the organization assesses impact using separate criteria and combines both components using an approved methodology. A simple matrix may use likelihood scores 1 to 5 on one axis and impact scores 1 to 5 on the other.

For example, if likelihood = 3 and impact = 4, the total score under multiplication is:

\[
\text{Risk score} = 3 \times 4 = 12
\]

A score of 12 only has meaning within the matrix and classification thresholds agreed upon by the organization. Qualitative levels are ordinal scales; the interval between level 1 and 2 is not necessarily equal to the interval between level 4 and 5. Thus, multiplying scores is a sorting convention, not an exact probability or loss value calculation.

Do not let impact level back-influence likelihood scoring. An event that causes severe consequences does not thereby become more likely to occur. However, the organization may establish special review rules for scenarios with very high impact, even when likelihood is low or estimate confidence is limited.

## 12. Recording likelihood in the risk register

A good record enables others to understand how the score was selected and when it needs re-examination. The following fields can be used:

| Field | Content to record |
|---|---|
| Event description | Specific event being assessed, tied to an asset or process. |
| Assessment period | For example: 12 months from assessment date. |
| Likelihood score | Level 1–5 per the organization-approved scale. |
| Interpretation | Level name and rationale for selecting it. |
| Evidence | Incidents, alerts, test results, operational data, or reliable sources. |
| Relevant controls | Controls affecting occurrence probability and verified effectiveness status. |
| Likelihood state | Inherent, current, or target. |
| Confidence | High, medium, or low, with explanation. |
| Assessor and date | Accountable person and date of estimation. |
| Review triggers | Events, changes, or KRI thresholds that could alter the score. |

Example of a concise record:

| Field | Illustrative value |
|---|---|
| Event | Administrator account compromised and used for unauthorized access to the order system. |
| Assessment period | Next 12 months. |
| Current likelihood | 3 – Possible. |
| Rationale | Administrator accounts accessible from Internet; MFA enabled but one legacy account requires verification; phishing alerts targeting staff observed. |
| Confidence | Medium; need to confirm legacy account status and MFA coverage scope. |
| Review trigger | After verifying legacy account or upon related intrusion alerts. |

## 13. When does likelihood need to be re-scored?

Likelihood is not a fixed value. It must be reassessed periodically and whenever changes alter the probability of occurrence, such as:

- Emergence of new attack campaigns or evidence of active exploitation.
- System changes in exposure level, architecture, configuration, or authentication method.
- New accounts provisioned, access permissions changed, or legacy accounts decommissioned.
- Controls disabled, detection failing, or test results failing.
- Incidents or near-misses providing new evidence.
- Vendor service changes, recurring incidents, or changes to operating terms.
- New data altering assumptions or estimate confidence.

Key Risk Indicators (KRIs) can help detect changes. Examples include anomalous failed logins, percentage of privileged accounts protected by MFA, number of overdue critical vulnerabilities, or percentage of Internet-facing services with incomplete configuration reviews. KRIs need alert thresholds, assigned monitors, and actions when breached. A single indicator does not automatically dictate a likelihood score; it is a signal to re-examine the scenario and evidence.

## 14. Common mistakes when using a likelihood scale

**Omitting the assessment period.** Scores cannot be compared if one team assesses over 30 days and another over 12 months. Always record the period and scope directly in the record.

**Assessing threats instead of the risk event.** The volume of phishing emails or scan attempts does not equal the probability of account compromise. Define the ultimate event the organization intends to assess.

**Using severity to pick likelihood.** Major consequences belong to impact. Select likelihood based on occurrence pathway, conditions, evidence, and controls.

**Treating missing data as zero likelihood.** Lack of data is an estimate limitation. Record low confidence or insufficient data and define how to supplement evidence.

**Crediting unimplemented controls.** Future plans only support target likelihood. Current likelihood must reflect operating, verified controls.

**Using different scales across units.** If criteria are inconsistent, scores do not support comparison. Shared guidance and benchmark calibration are needed.

**Trusting an overly precise number.** Percentages are useful only when backed by appropriate data and assumptions. Do not assign detailed probabilities when the basis is only a preliminary judgment.

**Failing to update when context changes.** An old likelihood score may become invalid after changes in systems, vendors, threats, or controls.

## 15. Checklist before finalizing a likelihood assessment

- [ ] The assessed event is clearly described.
- [ ] Relevant assets, processes, and scope are identified.
- [ ] Assessment period and event unit are agreed upon.
- [ ] Assessors considered threats, vulnerabilities, exposure levels, and incident history.
- [ ] Credited controls have evidence of scope and effectiveness.
- [ ] Selected score aligns with approved scale descriptions.
- [ ] Rationale, evidence, assumptions, and confidence are documented.
- [ ] Disagreements or estimate ranges are explained and assigned for resolution.
- [ ] Inherent, current, or target state is accurately labeled.
- [ ] Re-assessment conditions and timing are defined.

A likelihood scale helps an organization translate judgments about occurrence probability into a common language for risk management. Its value depends on scenario quality, assessment period, evidence, and consistency across raters. When these elements are clearly documented, likelihood scores can support analysis, comparison, and decision-making in an information security risk management program.
