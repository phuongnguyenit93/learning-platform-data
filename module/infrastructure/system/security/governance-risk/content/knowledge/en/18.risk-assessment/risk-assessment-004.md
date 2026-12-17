# Determining Likelihood

## Likelihood in information security risk assessment

**Likelihood** is the degree to which an event or risk scenario may occur within a defined timeframe and scope. When assessing information security risk, likelihood helps the organization answer: how likely is the described scenario to occur, based on what conditions and evidence?

In the `SECURITY_GOVERNANCE_RISK` module, determining likelihood must tie to assets, threats, vulnerabilities, operational context, existing controls, and the assessment horizon. An organization cannot produce a meaningful estimate by asking broadly, "Is the likelihood of being attacked high?" A specific scenario must be defined—for instance, a cloud administrator account being compromised due to exposed credentials—from which exposure, threat actor capability and activity, vulnerability exploitability, and control effectiveness are examined.

Likelihood is one component of risk assessment, typically examined alongside impact. These two components must be evaluated separately before being combined according to the organization's methodology. A scenario may be unlikely to occur yet cause immense consequences; another may occur frequently yet cause only minor impact each time. Separating them helps leadership understand the basis for the risk level and choose appropriate measures.

## 1. What is likelihood and what does it measure?

Likelihood expresses how probable the event stated in a risk scenario is to occur. The exact interpretation depends on the assessment methodology chosen by the organization. Some organizations estimate the probability of an event occurring within one year; others estimate event frequency, the likelihood an actor successfully exploits a weakness, or the likelihood a hazardous condition leads to disruption.

To ensure consistent results, the organization must clearly specify what is being estimated. Examples:

- Likelihood that a phishing email is sent to in-scope employees within 12 months.
- Likelihood that a user clicks a link and enters credentials in a hypothetical campaign.
- Likelihood that a privileged account is used without authorization during a given period.
- Likelihood that a critical vendor suffers a disruption long enough to affect the organization's service within one year.
- Frequency with which an in-scope server develops a misconfiguration accessible from the Internet.

These questions do not measure the same event. A phishing email being delivered does not mean an account is compromised; an account being compromised does not mean data is definitely stolen. A risk scenario must define the event boundary and consequences to avoid assessing likelihood too broadly or mixing multiple events into a single number.

### Defining the event before estimating

A risk scenario should describe at minimum:

- **Affected asset or objective:** data, service, system, process, or identity.
- **Actor or risk source:** external party, insider, human error, technical fault, vendor, or environmental event.
- **Condition or vulnerability:** configuration, access permissions, process, dependency, or insufficient protection.
- **Event to estimate:** what can happen and the boundary of the event.
- **Time horizon:** the timeframe used for estimation, e.g., one quarter or 12 months.
- **Scope:** systems, units, user count, deployment regions, or transaction set involved.

For example, "risk of cyberattack" is not specific enough. One can write more clearly: "Within the next 12 months, a cloud platform administrator account may be compromised via exposed credentials, leading to unauthorized access to production resources." A reviewer can then evaluate account count, access surface, authentication methods, exposure, and evidence of relevant attack campaigns.

## 2. Distinguishing likelihood, probability, and frequency

Likelihood is the concept evaluating how probable occurrence is. In quantitative methods, likelihood may be expressed as probability or frequency/rate. These expressions are related but not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| **Likelihood** | Judgment of how probable an event is according to the assessment methodology | Likelihood of account compromise is rated high |
| **Probability** | Chance an event occurs within a defined scope and timeframe, typically expressed from 0 to 1 or as a percentage | Probability of at least one outage in 12 months is estimated at 0.2 |
| **Frequency** | Number of times an event occurs per unit of time or across a number of opportunities | Average of 3 incidents per year across a similar system group |
| **Rate** | Expected number of events per unit of time or exposure | Error count per 10,000 transactions |

Probability must be tied to a time horizon. Saying "20% probability" lacks meaning without knowing whether it applies to one month, one year, or the entire asset lifecycle. Frequency must clearly state the denominator and unit. "Three times per year" may not be comparable between a system with 10 users and a platform processing millions of transactions.

With frequency data, an organization can use a probability model to estimate the likelihood of at least one event within a timeframe. For example, assuming events occur independently according to a Poisson process with constant rate \(\lambda\), the probability of at least one event during time \(t\) is:

\[
P(N(t)\geq 1)=1-e^{-\lambda t}
\]

This model is appropriate only when assumptions about the rate and occurrence process have merit. Information security incidents are often not independent; they may cluster in campaigns, vary seasonally, or spike after a new vulnerability. Therefore, formulas should not be applied merely to produce numbers that appear precise.

## 3. How does likelihood differ from impact?

Likelihood describes how probable an event is to occur; impact describes the consequences if the event occurs. A scenario requires both perspectives to evaluate the risk level.

| Scenario | Illustrative Likelihood | Illustrative Impact | Implication |
|---|---|---|---|
| Phishing emails sent to employees | May be high due to broad contact surface | Low if stopped at blocked emails | High frequency does not automatically mean high overall risk |
| Administrative account compromised | May be low to medium depending on controls and exposure | Very high if holding access to many production resources | Rare events still require priority when consequences are large |
| Non-critical workstation fails | May be medium | Low if replacement devices exist and no sensitive data is stored | Can be handled through routine operational procedures |
| Critical payment provider suffers outage | Depends on history, architecture, and resilience | High or very high depending on outage duration | Must assess dependencies and continuity plans |

Likelihood should not be inflated simply because impact is large. If consequences are severe, that can increase treatment priority even when likelihood is low, yet the two evaluations still need independent bases. Deliberately pushing likelihood upward to reflect concern distorts information and makes selecting suitable controls difficult.

## 4. Factors influencing likelihood

Likelihood emerges from multiple factors involving actors, opportunity, vulnerabilities, environment, and controls. There is no single universal factor list for every scenario; reviewers must choose factors having a causal relationship with the event under assessment.

### 4.1. Actors and threat sources

For scenarios involving intentional actors, examine:

- Activity level of relevant groups or actor types.
- Technical capability, resources, and specialization required.
- Motivation or achievable gain.
- Extent of targeting toward the industry, organization, or asset type.
- Reachability of the target and opportunity to exploit.
- Observed campaigns, techniques, and trends.

Likelihood should not be inferred merely because a well-known threat group is active. One must examine whether that group possesses motivation, capability, and an access path matching the organization.

### 4.2. Exposure and opportunity to occur

The more accessible an asset is or the more connection points it has, the higher the opportunity for certain scenarios may become. Factors include:

- Is the service exposed publicly on the Internet or accessible only via the internal network?
- How many accounts, endpoints, APIs, or vendors hold access rights?
- Is data shared across many systems and external parties?
- Is the asset used frequently and by many people?
- Is the system deployed across multiple regions or environments?
- Are there remote access points, shared accounts, or public administrative interfaces?

Large scope can increase the number of occurrence opportunities, yet one should avoid comparing absolute counts without checking the denominator. A system with many users but strong controls may have a different likelihood from a small system with broad access rights and lacking monitoring.

### 4.3. Vulnerabilities and exploitability

Vulnerabilities can be technical flaws, misconfigurations, processes missing verification steps, broad privilege assignments, lack of training, or uncontrolled dependencies. Reviewers must examine:

- Does the weakness exist in in-scope assets?
- Is there a feasible exploitation path from the actor's position?
- Are exploitation prerequisites easy to meet, or do they require special privileges or knowledge?
- Have exploit code or techniques been observed in the wild?
- Has the weakness been remediated or mitigated?
- Are there multiple control layers making exploitation harder?

The presence of a vulnerability in a vulnerability database does not automatically prove the organization's system is exploitable. Version, configuration, reachability, exploitation conditions, and remediation status must be verified.

### 4.4. Existing controls

Controls can reduce likelihood by preventing the event from occurring or reducing the chance of actor success. Examples:

- Phishing-resistant MFA, identity management, and least privilege reduce the likelihood of account takeover.
- Network segmentation and access control reduce lateral movement paths between systems.
- Patch management and secure configuration reduce opportunities to exploit weaknesses.
- Dual checks and independent confirmation reduce the likelihood of fraud or process errors.
- Monitoring and alerting can shorten detection time; their effect on initial event likelihood must be distinguished from the likelihood of the event persisting or escalating.

An existing control should not be assumed effective. Design, scope, operating effectiveness, exceptions, and evidence must be reviewed. A policy mandating MFA does not prove MFA is enabled for every in-scope account.

### 4.5. Changes and environmental conditions

Likelihood can change over time due to:

- Deploying new applications, APIs, cloud regions, or integrations.
- Changes in personnel, access rights, or vendors.
- New vulnerabilities, new exploit tools, or new attack campaigns.
- Changes in user behavior, transaction volume, or processes.
- Control loss due to configuration drift, certificate expiration, or automation failure.
- Weather, power, telecom, or supply chain events.
- Controls being disrupted, overloaded, or no longer operated.

Likelihood assessments require an effective date and reference horizon. An old rating may no longer fit after context shifts.

## 5. Distinguishing inherent likelihood and residual likelihood

**Inherent likelihood** is the estimated probability of a scenario occurring before accounting for the effectiveness of relevant controls. **Residual likelihood** is the estimate after considering existing controls and how much they genuinely reduce occurrence likelihood.

Example for administrative accounts:

- Before controls, accounts can log in from the Internet using passwords; there is no MFA, and admin permissions are broad. These conditions increase takeover opportunity.
- After controls, accounts access only through managed identities, phishing-resistant MFA, time-bound privileges, and monitored admin sessions. If evidence shows measures are fully deployed and operating stably, residual likelihood may be lower.

Reducing likelihood must rest on evidence. If MFA applies to only a portion of accounts or unmonitored exceptions exist, residual likelihood should not be rated as though the entire scope is protected.

Controls can act on likelihood, impact, or both. For example, network segmentation may reduce the likelihood of an event spreading; backups and recovery typically reduce the impact of data loss or outage, even if they do not prevent the initial event. During assessment, explicitly state which part of the scenario the control affects.

| Perspective | Question | Example |
|---|---|---|
| Inherent likelihood | Before counting control effectiveness, how likely is the event under current conditions? | Admin accounts accessible from the Internet with passwords only |
| Control effectiveness | Are controls designed and operated well enough to alter occurrence likelihood? | MFA, access source restrictions, permission management, and monitoring |
| Residual likelihood | After accounting for actual controls, what level of event likelihood remains? | Only a subgroup of accounts has exceptions; that scope must be assessed separately |

Residual likelihood should not be calculated by arbitrarily subtracting points from inherent likelihood if the organization's methodology does not define that calculation. Qualitative scales typically require re-evaluating against evidence and criteria rather than mechanical arithmetic conversion.

## 6. Qualitative methods

Qualitative assessment uses descriptive levels such as very low, low, medium, high, and very high. This method is suitable when historical data is limited, events are hard to quantify, or the organization needs consistent categorization to prioritize treatment.

An illustrative likelihood scale:

| Level | Illustrative Description within 12-Month Horizon | Indicators to Consider |
|---|---|---|
| **1 – Very Low** | Event is unlikely to occur under defined conditions; no matching indicators and multiple preventive conditions are effective | Limited exposure surface, verified controls, no known feasible exploitation path |
| **2 – Low** | Could occur but uncommon; requires multiple rare conditions or opportunities | Some weaknesses exist but narrow scope; supporting controls operate |
| **3 – Medium** | Realistic opportunity exists; event could occur under certain conditions | Assets have significant exposure, indicators or deviations exist, controls lack complete coverage |
| **4 – High** | Likely to occur under current conditions; relatively clear opportunities and exploitation paths exist | Active actors, accessible weaknesses, numerous exceptions, or unstable control operations |
| **5 – Very High** | Event is expected to occur or has occurred repeatedly within similar scope and timeframe | Ongoing attacks, common exploitation conditions, critical control failure, or recurring events |

These are examples of how to write descriptions, not mandatory thresholds. Organizations must tailor definitions to risk types, scale, data, and risk appetite. If using a 1–5 scale, provide guidance on distinguishing adjacent levels and minimum evidence requirements.

### Writing criteria by horizon and scope

Describing something as "could happen" is often too broad. Timeframes and qualitative indicators can be added. For example:

- Very low: no events across relevant observation periods, no feasible exploitation path, and verified controls.
- Medium: conditions for occurrence exist, similar industry events have occurred, or some unresolved exceptions remain.
- High: assets are directly exposed, relevant exploitation activity exists, and critical controls lack full coverage.

History of "never having occurred" alone should not be used to assign a very low rating. Recording zero incidents may stem from missing monitoring, a short observation window, or undetected events.

## 7. Quantitative methods

Quantitative assessment estimates likelihood using probability, frequency, or statistical models. This method can be useful when the organization has sufficient data quality, stable event definitions, and an appropriate observation scope.

For example, the organization may analyze:

- Incident count per number of transactions or devices.
- Rate of accounts locked due to anomalous login activity.
- Success rate of an attack type across observed attempts.
- Frequency of vendor outages over multiple years.
- Probability of at least one event occurring during a budget or assessment period.

### Required data

To form a grounded estimate, determine:

- Are event definitions and recording criteria consistent?
- How long and how many subjects does the data cover?
- Is the denominator accounts, devices, transactions, operating days, or attack opportunities?
- Were there major changes in technology, processes, or controls during the observation period?
- Are events completely recorded, or is there a risk of missed detection?
- Are observations independent, or clustered around campaigns/shared events?
- Is historical data comparable to the current environment?

For instance, 6 incidents in 3 years corresponds to an average of 2 incidents per year within the recorded data scope. This figure does not automatically mean the probability of an incident next year is 200% or that exactly 2 incidents will occur. One must check whether the event can repeat multiple times, whether exposure is stable, and whether data is complete.

### When data is scarce or incomplete

Severe events may be rare and lack sufficient historical data. In such cases, the organization can combine:

- Internal and industry incident data.
- Threat intelligence relevant to actors and assets.
- Test results, red team exercises, penetration tests, or drills.
- Judgments of experts and operators.
- Exposure data, asset counts, and weaknesses.
- Scenario modeling, condition analysis, and assumptions.

Expert estimates can still be valuable, but participants, roles, rationale, assumptions, estimation ranges, and confidence levels must be recorded. Expert opinion should not be presented as empirical statistical data.

## 8. Choosing a method suited to data and objectives

Not every risk requires complex quantitative modeling. The method must be proportional to data quality, criticality, and the decision being supported.

| Method | When Suitable | Points for Caution |
|---|---|---|
| Qualitative scale | Need to screen and prioritize many risks; quantitative data is limited | Level definitions must be clear; vulnerable to subjectivity |
| Structured expert judgment | Rare, novel events or lacking historical data | Requires multiple perspectives, documented assumptions, and avoiding anchoring on one opinion |
| Historical frequency analysis | Relatively complete incident data with consistently defined events | History may not represent future conditions |
| Probability analysis | Can model event and horizon with reasonable assumptions | Results depend heavily on assumptions and input data |
| Simulation or scenario analysis | Multiple interacting factors; need to examine range of outcomes | Simulation should not be treated as a certain forecast |
| Trend / leading indicator analysis | Want to detect conditions increasing likelihood | Indicators may correlate without being direct causes |

Organizations can use hybrid approaches. For example, use qualitative scales to categorize the inventory, then use quantitative data for select material risks with good data. Results must be normalized so they can be compared and explained.

## 9. Using evidence to estimate likelihood

Likelihood must rely on evidence fitting the scenario. A single source rarely suffices to explain the whole assessment.

| Evidence Source | Information Supported | Verification Questions |
|---|---|---|
| Incident register | Count, type, timing, and trend of incidents | Does it include near misses and incidents without damage? |
| SIEM/SOC and logs | Suspicious activity, alerts, access attempts, and anomalous behavior | Is log scope complete, time-synchronized, and monitored? |
| Vulnerability management | Vulnerabilities, severity, dwell time, and patch status | Are the version and configuration genuinely affected? |
| Threat intelligence | Relevant actors, techniques, campaigns, and targets | Is intelligence fresh, reliable, and tailored to the industry/assets? |
| Asset inventory/CMDB | Count, asset types, environments, owners, and dependencies | Is the inventory complete and verified? |
| IAM and access reviews | Accounts, permissions, MFA, exceptions, and third-party access | Does it cover local, service, and emergency accounts? |
| Control testing | Design and operating effectiveness of controls | Are samples, period, method, and evidence representative? |
| Change records | Architecture, configuration, permission, and vendor changes | Are there out-of-process changes or drift? |
| Industry/peer data | Similar events in the industry or peer organizations | Are scale, architecture, and exposure comparable? |
| Expert assessment | Understanding of conditions, behaviors, and plausibility | Are opinions backed by rationale and cross-checked against other data? |

### Assessing data quality

Before using data, reviewers must check:

- **Completeness:** are units, systems, event types, or timeframes omitted?
- **Accuracy:** are events properly classified and duplicate records removed?
- **Consistency:** have definitions and recording practices changed across periods?
- **Timeliness:** is the data recent enough to reflect current context?
- **Representativeness:** does the sample resemble the assets and environment being assessed?
- **Traceability:** are the source, extraction timestamp, and accountable party recorded?

If a new monitoring tool was recently deployed, detected incidents may rise due to better observability rather than an actual increase in likelihood. Conversely, missing logs or incomplete monitoring can cause an organization to underestimate likelihood.

## 10. Building a consistent likelihood scale

Likelihood scales must be designed so different assessors can apply them relatively consistently. A good scale has:

- Enough levels to differentiate, avoiding excessive tiers that are hard to use.
- Plain-language definitions with examples.
- A unified reference horizon or conversion guidance across horizons.
- Clear target scope and denominator.
- Evidence criteria for each level.
- Assessment guidance when data is missing or conflicting.
- Aggregation rules when multiple scenarios or units are involved.
- Review and calibration mechanisms when results are inconsistent.

For example, a 5-level qualitative scale may be used for preliminary screening. For risks with good data, the organization may add probability ranges. When using probability ranges, ensure there are no overlaps and no gaps between levels.

| Level | Illustrative Probability Range in 12 Months | Interpretation |
|---|---:|---|
| Very Low | Under 5% | Rare within the period, under defined conditions and scope |
| Low | 5% to under 20% | Could occur, though not expected frequently |
| Medium | 20% to under 50% | Significant chance of occurring within the period |
| High | 50% to under 80% | Likely to occur within the period |
| Very High | 80% and above | Highly likely to occur within the period |

These thresholds are examples only to illustrate structure. Organizations should not adopt them directly without calibrating to their own data, risk appetite, scenario types, and decision criticality. For recurring events, clearly specify whether the metric is probability of "at least once" or expected frequency; the two interpretations must not be mixed in the same scale.

### Assessment horizon and comparability

A 10% likelihood over one month is not equivalent to 10% over one year. If assessments use different horizons, normalize or state them clearly so readers do not compare them directly. Conversion cannot always be done by simple multiplication; conversion depends on assumptions of independence, constant rate, and repeatability.

If a risk has a project-bound horizon, such as a 6-month rollout, assess over the project lifecycle or rollout period rather than forcing it into an annual cycle. When aggregating portfolios, retain the original horizon information.

## 11. Confidence and uncertainty in estimates

Likelihood is an estimate based on information at the time of assessment, not a guaranteed fact about the future. Two assessments both rated "medium" may differ in confidence: one backed by multi-year data and complete scope; the other relying on a few interviews and incomplete data.

Record separately:

- **Likelihood level:** estimated result per the chosen scale.
- **Confidence level:** degree of trust in data quality, assumptions, and methodology.
- **Uncertainty:** unknowns that could alter the result.
- **Assumptions:** conditions taken as true to perform the estimate.

For example, an organization rates the likelihood of a vendor incident as medium but with low confidence because incident data is absent, assurance reports are outdated, and the vendor has not disclosed subcontractor details. The result should not be interpreted as a certain estimate. The organization may require supplemental evidence, apply precautionary measures, or increase monitoring.

### Avoiding assessment biases

Common biases include:

- **Availability bias:** overrating events that occurred recently or received heavy media coverage.
- **Recency bias:** relying solely on recent data and ignoring long-term trends.
- **Anchoring:** clinging to the first number or rating level put forward.
- **Confirmation bias:** seeking only evidence that supports an initial judgment.
- **Overconfidence:** believing personal experience suffices to predict a complex event.
- **Base-rate neglect:** ignoring baseline frequencies or peer-group data.
- **False precision:** using multi-decimal numbers even though data lacks precision.

Biases can be reduced by setting criteria before discussion, involving multiple roles, requiring counter-evidence, recording dissenting opinions, and examining alternative scenarios.

## 12. Combining data and expert judgment

In many situations, historical data is insufficient to derive likelihood automatically. Expert judgment can supplement understanding of architecture, actors, exploitation conditions, and new changes. However, eliciting expert opinion must be structured.

One approach:

1. Provide the same scenario description, horizon, and scope to experts.
2. Ask each person to provide an independent rating or estimate range before group discussion.
3. Require stating evidence, assumptions, and factors increasing/decreasing likelihood.
4. Compare judgments and identify reasons for differences.
5. Cross-check against internal data, threat intelligence, and control results.
6. Record consensus level, minority views, and confidence level.
7. Identify conditions or new data that could change the conclusion.

Expert numbers should not be averaged mechanically if they are assessing different scenarios or assumptions. First clarify differences in scope, definitions, and horizons.

## 13. End-to-end likelihood determination process

A practical process can be deployed through these steps:

1. **Define the risk scenario:** describe assets, actors, conditions, events, and consequences.
2. **Lock horizon and scope:** specify the assessment period, asset count, environments, and units.
3. **Define measurement approach:** choose qualitative likelihood, probability, or frequency; clearly state the event measured.
4. **Gather data:** collect incident information, logs, vulnerabilities, threat intelligence, controls, and changes.
5. **Assess quality:** verify completeness, accuracy, currency, representativeness, and data limitations.
6. **Analyze conditions:** examine actors, opportunities, weaknesses, exposure, and controls.
7. **Estimate inherent likelihood:** determine the level before counting control effectiveness per methodology.
8. **Assess controls:** inspect design, scope, operation, exceptions, and evidence.
9. **Estimate residual likelihood:** re-evaluate likelihood after actual controls.
10. **Calibrate against scale:** apply consistent definitions and criteria.
11. **Record confidence and uncertainty:** state assumptions, gaps, and dissenting views.
12. **Review and approve:** have the proper owner review and record decisions per authority.
13. **Monitor triggers:** update when incidents, changes, or new evidence emerge.

```mermaid
flowchart TD
    A[Describe risk scenario] --> B[Lock horizon and scope]
    B --> C[Select likelihood metric]
    C --> D[Collect data and evidence]
    D --> E[Check quality and limitations]
    E --> F[Analyze actors, opportunity, weaknesses]
    F --> G[Estimate inherent likelihood]
    G --> H[Assess control design and operation]
    H --> I[Estimate residual likelihood]
    I --> J[Apply scale and record confidence]
    J --> K[Owner review and approval]
    K --> L[Monitor triggers and update]
```

## 14. Practical example: likelihood of a credential exposure scenario

An organization operates a cloud-based CRM platform. Employees access via enterprise identity; several administrative accounts are used to modify configurations and manage customer data. The organization wants to assess the scenario: "Within the next 12 months, an in-scope administrative account may be compromised due to exposed or stolen credentials, leading to unauthorized access to production resources."

### Defining scope

Scope includes human administrative accounts in the production tenant, remote access accounts, and vendor accounts with administrative rights. Service accounts are assessed separately due to different authentication methods and usage patterns. The horizon is 12 months from the assessment date.

### Gathering evidence

The assessment team collects:

- List of administrative accounts from IAM and the cloud platform.
- MFA status, authentication methods, and exceptions.
- Anomalous login logs and SOC alerts from prior periods.
- Phishing simulation reports and credential exposure incidents.
- Access review results, vendor account lists, and inactive accounts.
- Threat intelligence regarding relevant credential-theft techniques.
- Verification evidence for conditional access and privileged session management.

The team discovers the IAM administrative account list omits several local application accounts. Consequently, the initial denominator is incomplete. The team must supplement application sources before concluding on the full scope.

### Estimating inherent likelihood

Before counting controls, the organization considers high-privilege accounts, remote access capability, prevalence of credential-theft techniques, and data scope. With multiple accounts holding administrative privileges and services reachable from the Internet, the opportunity for occurrence cannot be considered rare. The organization may rate inherent likelihood as high on its internal scale, backed by exposure surface and threat intelligence.

### Assessing controls and residual likelihood

The organization verifies MFA, conditional access, access source restrictions, privileged session management, alerting, and account revocation procedures. Results show most admin accounts use MFA, yet some local accounts are unintegrated and exceptions exist. The team must not assume all accounts are protected.

After assessing coverage and operating effectiveness, the team may rate residual likelihood as medium on the internal scale, with medium confidence due to incomplete local application data. This level is an illustrative outcome for the situation, not a default recommendation for all organizations.

### Actions and updates

The control owner is assigned to integrate local accounts into the inventory, enable appropriate authentication mechanisms, revoke unnecessary accounts, and recheck permissions. The risk owner reviews residual risk, timelines, and interim measures. Once accounts are integrated and rechecked, likelihood must be re-estimated based on new evidence.

The example shows that likelihood results depend on scope and data quality. Omitting local accounts can cause an organization to underestimate occurrence opportunities even with a well-designed scale.

## 15. Monitoring and updating likelihood

Likelihood should not remain frozen through the end of the year if risk conditions change. Organizations must define reassessment triggers, accountable parties, and information sources.

Triggers may include:

- New incidents, near misses, or suspicious activity.
- Emergence of exploitable vulnerabilities or new attack techniques.
- Changes to Internet-facing surface, APIs, accounts, permissions, or architecture.
- Deployment or removal of critical controls.
- Changes in vendors, subcontractors, or data locations.
- Test results demonstrating feasible exploitation paths.
- Significant increases in alert trends, authentication failures, or misconfigurations.
- New data altering assumptions or confidence levels.

When updating, retain the old level, new level, date, basis, assessor, and reason for change. If likelihood rises due to new threat intelligence without evidence of system exploitation, explain that this reflects a shift in judgment regarding threat conditions; do not describe it as an occurred incident.

## 16. Turning likelihood into governance decisions

Likelihood holds value only when it supports decisions. After determining likelihood and impact, the organization combines the two components per the approved matrix or methodology to determine the risk level. Results must be compared against appetite, tolerance, and applicable limits.

Decisions may include:

- Supplementing or improving preventive controls.
- Increasing monitoring, detection, and alerting.
- Reducing exposure surface or restricting access rights.
- Changing architecture, processes, or vendors.
- Escalating if risk exceeds thresholds or sits outside authority.
- Accepting residual risk by an authorized person, with conditions and an expiration date.
- Monitoring further when confidence is low and supplemental data is needed.

Likelihood alone should not dictate risk acceptance decisions. A low-likelihood yet very high-impact scenario may still need controls or contingency plans. Similarly, high likelihood does not automatically warrant heavy investment if impact is very low and appropriate operational handling exists.

## 17. Common mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Assessing likelihood before scenario is clear | Each person envisions a different event | Describe assets, actors, conditions, events, scope, and horizon |
| Failing to state horizon | Probabilities cannot be interpreted or compared | Clearly record assessment period and effective date |
| Using likelihood to reflect impact | Ratings are inflated and control selection becomes difficult | Assess likelihood and impact separately |
| Relying only on historical incident counts | Misses changes and undetected events | Combine data, threat intelligence, exposure, and controls |
| Treating zero incidents as zero likelihood | Underestimates risk due to lack of visibility | Check monitoring quality, observation window, and near misses |
| Using probability without denominator or horizon | Numbers mislead | State scope, horizon, and event definition |
| Mixing frequency with probability | Miscompares scenarios | Explicitly specify whether measuring counts or chance of at least one occurrence |
| Assuming all controls are effective | Residual likelihood appears lower than reality | Verify design, scope, operation, and exceptions |
| Using overly precise numbers with weak data | Creates false certainty | Use estimated ranges, qualitative levels, and confidence |
| Failing to update when context changes | Risk records become stale | Define triggers and update owners |
| Failing to record assumptions and dissenting views | Difficult to explain and reproduce results | Store rationale, assumptions, limitations, and assessors |

## 18. Likelihood determination record template

A likelihood record may include:

| Field | Content to Record |
|---|---|
| Risk ID | Risk scenario identifier |
| Risk statement | Assets, actors, conditions, event, and consequences |
| Scope | Systems, units, users, regions, and related items |
| Time horizon | Estimation timeframe and effective date |
| Likelihood definition | Exact event or outcome being estimated |
| Method | Qualitative, probability, frequency, model, or expert judgment |
| Evidence sources | Incidents, logs, threat intelligence, asset data, control tests, and other sources |
| Data quality | Completeness, accuracy, currency, representativeness, and limitations |
| Inherent likelihood | Pre-control level or estimated range |
| Relevant controls | Controls affecting occurrence likelihood |
| Control effectiveness | Assessment results for design, operation, and exceptions |
| Residual likelihood | Post-control level or estimated range |
| Confidence | Confidence level and rationale |
| Assumptions/uncertainty | Assumptions and unknowns |
| Reviewer/owner | Assessor and accountable reviewer |
| Review trigger | Events or timing requiring reassessment |
| Decision/reference | Related decisions and approval records |

Records should link to original evidence or controlled extracts. Credentials, tokens, or unnecessary sensitive data should not be stored merely to prove an estimate.

## Self-Check

Before finalizing likelihood, ask yourself:

- Have the scenario and the event being estimated been described clearly enough?
- Have scope and horizon been defined?
- Are we measuring likelihood, probability, or frequency?
- Do data and evidence fit the assets and environment?
- Have actors, opportunities, weaknesses, and exploitation conditions been examined?
- Have controls been verified for design, scope, and operation?
- Are inherent likelihood and residual likelihood distinguished?
- Is likelihood assessed independently of impact?
- Are data quality, assumptions, uncertainty, and confidence recorded?
- Are triggers and an owner defined to update when context changes?

If a question lacks an answer, clearly record the gap and verification steps. A useful estimate does not merely state high or low; it explains which event is examined, over what horizon, based on what evidence, and what remains unknown.

## Conclusion

Determining likelihood is the process of estimating how probable a risk scenario is to occur within a specific scope and timeframe. Results must rest on clear event descriptions, quality data, exposure levels, actors, weaknesses, environmental conditions, and actual control effectiveness. Organizations may use qualitative, quantitative, or combined methods, but must clearly state metrics, assumptions, limitations, and confidence levels.

Likelihood must be assessed separately from impact, while distinguishing inherent levels from residual levels after controls. When new evidence or changes emerge, owners must update estimates and translate results into decisions to treat, monitor, or accept risk under proper authority. This approach keeps risk records transparent, consistent, and defensible.
