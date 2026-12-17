# Avoiding Subjective Scoring

Likelihood assessment is the estimation of how likely a risk scenario is to occur within a defined timeframe and scope. In information security risk management, this outcome is often expressed on a qualitative scale such as very low, low, medium, high, and very high, or via probability/frequency when suitable data exists.

Subjective scoring happens when assessors pick ratings based primarily on intuition, recent impressions, senior leaders’ opinions, or an unsupported number. Two people can look at the same system and assign different levels because they interpret the scenario, timeframe, exposure, or control effectiveness differently. Inconsistent results distort priority order, make cross-risk comparison hard for leadership, and weaken accountability.

Avoiding subjective scoring does not mean eliminating expert judgment altogether. Many emerging or rare risks lack enough data to compute probabilities. What is needed is structuring judgment around defined criteria, using appropriate evidence, stating assumptions and confidence, calibrating differences among assessors, and documenting the rationale for scores.

In the **SECURITY_GOVERNANCE_RISK** module, evidence-based likelihood assessment helps enterprises identify noteworthy scenarios, compare against risk appetite, select treatment measures, and track residual risk. Likelihood must be assessed within the context of assets, threats, vulnerabilities, controls, and impact; a likelihood score alone does not determine overall risk severity.

## 1. What Is Subjective Scoring?

An assessment becomes subjective when the likelihood rating cannot be explained using consistent criteria and evidence. Common signs include:

- an assessor picks “high” because a similar incident just appeared in the news;
- a weakness is deemed likely to be exploited solely because it carries a high technical score;
- the assessment team uses terms like “rare” or “frequent” without agreeing on their meaning;
- probability is written as 70% without a data source, model, or calculation method;
- a senior leader states an assessment first, causing others to adjust toward it;
- the team considers only known incidents while ignoring undetected or unreported events;
- scores remain unchanged across cycles even though exposure, threats, or controls changed;
- controls listed in documentation are treated as operating without checking evidence;
- assessors confuse high impact severity with high likelihood;
- a score is chosen to fit a pre-existing decision or budget.

Subjective scoring is not merely an individual failing. It often stems from ill-defined methods, fragmented data, unclear roles, time pressure, or discussion practices that discourage challenge.

## 2. Defining Exactly What Needs Assessment

Before choosing a likelihood rating, the scenario must be clearly described. If assessors do not share the same understanding of an event, they cannot produce comparable scores.

A risk scenario should clarify:

1. **Asset or objective:** Which system, data, service, or process is affected?
2. **Conditions or root causes:** Which vulnerabilities, configurations, dependencies, or behaviors create the opportunity?
3. **Event:** What could happen?
4. **Threat actor or source:** Who or what could cause the event?
5. **Consequences:** What adverse outcome does the event lead to?
6. **Scope and timeframe:** For which environment and over what duration is the assessment conducted?

For example, “risk of cyberattack is high” is too broad. A more specific statement is: “Over the next 12 months, an external attacker could compromise a privileged account of the customer management system using stolen credentials, leading to unauthorized access or modification of customer data.”

A specific scenario clarifies which evidence to collect: Internet reachability, authentication mechanisms, phishing activity targeting staff, monitoring status, account privileges, and ability to detect anomalous behavior.

### 2.1. Distinguishing Threat Event, Exploitation, and Consequence

Within a scenario, there can be multiple steps:

~~~text
Exploitable condition
        |
        v
Threat actor reaches target
        |
        v
Exploitation or error occurs
        |
        v
Do preventive/detective controls succeed?
        |
        v
Consequences to assets and objectives
~~~

Do not automatically treat the existence of a vulnerability as proof that the entire scenario has high likelihood. Examine whether the threat actor can reach it, has matching motive and capability, whether exploitation conditions hold, and whether controls interrupt the event chain.

Depending on enterprise methodology, likelihood can be assessed for the entire scenario or broken down into intermediate steps. If analyzing multiple steps, establish clear aggregation rules and avoid multiplying probabilities arbitrarily.

## 3. Defining Timeframe and Measurement Units

Likelihood is meaningless without knowing the reference time period. An event may be unlikely over one month yet carry significant cumulative likelihood over three years. Every assessment must state a timeframe, such as 30 days, one quarter, 12 months, or a project lifecycle.

The timeframe should match:

- the rate of change in threats and exposure;
- the enterprise’s operational and reporting cycles;
- the expected timeframe for deploying controls;
- the horizon of the decision being supported;
- the recency of data and threat intelligence.

Do not compare two likelihood scores if one rests on a 3-month horizon and the other on 3 years without adjustment or explanation.

### 3.1. Distinguishing Probability and Frequency

| Concept | Meaning | Example |
|---|---|---|
| Probability | How likely an event is to occur within a specific time period or single attempt | Probability a transaction is mishandled in one period |
| Frequency | Number of times an event occurs per unit of time or exposure opportunities | Suspicious logins per month |
| Rate | Number of events relative to a denominator or exposure level | Incidents per 10,000 account-months |

Raw incident counts are insufficient to compare two systems of different sizes. A system with 20,000 users may record more alerts than one with 500 users even if its per-user rate is lower. Whenever possible, normalize by accounts, transactions, devices, access sessions, operating days, or an appropriate exposure unit.

### 3.2. Do Not Mix Timeframes

If historical data covers 6 months but the assessment targets 12 months, state the extrapolation method and assumptions. Do not simply double incident counts if exposure, threats, or controls could change. If no basis exists for extrapolation, use the data as a reference signal and clearly state its limitations.

## 4. Building a Likelihood Scale with Anchor Criteria

A scale must describe conditions for placement at each level. A five-level example:

| Level | Name | Reference Anchor Description |
|---|---|---|
| 1 | Very Low | Scenario unlikely within assessment timeframe; required conditions rarely exist, exposure is limited, and controls have evidence of effective operation |
| 2 | Low | Scenario could occur but requires multiple conditions; some indicators or opportunities exist, yet suitable controls markedly reduce likelihood |
| 3 | Moderate | Scenario has a plausible path; exposure or vulnerabilities exist and effectiveness of some controls is uncertain |
| 4 | High | Scenario has favorable conditions; substantial exposure, signs of threat activity, or missing/weak key controls |
| 5 | Very High | Scenario is ongoing, recurring, occurred repeatedly in comparable contexts, or has highly favorable exploitation conditions within timeframe |

These are sample descriptions, not a standard scale for every enterprise. Organizations must calibrate to industry, data, asset types, threats, and timeframes. If data quality permits, probability or frequency ranges can be added per level. Do not invent percentages merely to make a scale appear precise.

### 4.1. Each Level Needs Observable Criteria

So two assessors apply the same interpretation, specify the types of evidence supporting each level. Examples:

- system exposure;
- threat actor reachability;
- indicators of activity or targeted campaigns;
- prevalence and exploitability of vulnerabilities;
- prerequisite conditions for the event to occur;
- verified effectiveness of controls;
- event counts or rates in historical data;
- ability to detect and block the event chain.

Not every criterion carries equal weight. For an Internet-facing service, exposure may weigh heavily; for internal fraud, access rights and separation of duties may matter more. Specify primary criteria for each scenario type.

### 4.2. Avoid Circular Descriptions

Do not define “high” as “highly likely to occur” or “low” as “unlikely.” Descriptions must point to concrete conditions such as exposure, indicators, frequency, threat capability, and control status. If descriptions cannot distinguish adjacent levels, the scale is not clear enough.

## 5. Gathering Evidence Instead of Impressions

Every likelihood rating needs a basis. Multiple sources can be combined:

| Evidence Source | Information Supporting Assessment |
|---|---|
| Logs and monitoring data | Event frequency, anomalous behavior, blocked attempts, and intrusion indicators |
| Incident records | Past events, root causes, scope, and recurrence conditions |
| Threat intelligence | Threat actors, campaigns, techniques, and actively pursued targets |
| Vulnerability scans and testing | Weaknesses, exploitability, exposure, and attack paths |
| Configurations and architecture | Access channels, network segmentation, permissions, dependencies, and single points of failure |
| Control testing | Effectiveness of authentication, filtering, monitoring, backups, and response |
| Industry / vendor data | Incident trends, prevalence, or information from comparable environments |
| Interviews and workshops | Operational context, changes, assumptions, and specialist experience |
| Audits / independent reviews | Deviations, recurring weaknesses, and evidence of control effectiveness |

### 5.1. Evaluating Evidence Quality

Not every source carries equal reliability. When using evidence, check:

- **Relevance:** Does the data reflect the exact scenario and asset under assessment?
- **Recency:** Is the data recent enough for the timeframe and context?
- **Completeness:** Are systems, units, event types, or timeframes omitted?
- **Accuracy:** Does the data source contain errors, duplicates, or inconsistent definitions?
- **Independence:** Is the information corroborated by another source?
- **Traceability:** Can origin, timestamp, and collection method be identified?

An industry incident report may show an active threat, yet does not directly prove probability on the enterprise’s specific system. Combine it with exposure, configuration, controls, and actual conditions.

### 5.2. Handling Missing Data and Underreporting

No recorded incidents does not mean an event cannot occur. Systems may not yet detect it, employees may not report it, or data may cover only part of the assets. When historical data is lacking, explicitly note limits and use proxy signals such as exposure, tests, threat intelligence, and specialist judgment.

Do not automatically rate likelihood low because no incidents occurred. Nor rate it high solely because data is absent. Distinguish the assessed likelihood level from the assessment’s confidence level.

## 6. Assessing Factors Influencing Likelihood

A structured assessment should examine scenario-relevant factors rather than relying on one isolated indicator.

### 6.1. Threats and Actor Capability

Threat actors can be cybercriminals, targeted groups, insiders, vendors, partners, or environmental factors. Examine motive, capability, resources, techniques, and targeting level. However, information on actor capability is insufficient without suitable access paths and exploitation conditions.

### 6.2. Exposure and Reachability

Public systems, remote accounts, admin interfaces, third-party connections, and unmanaged devices can increase occurrence opportunities. Identify actual access paths, network segmentation, authentication mechanisms, and permission scopes.

### 6.3. Vulnerabilities and Exploitation Conditions

A vulnerability may carry high technical severity, yet scenario likelihood depends on running versions, configurations, exploitability, required privileges, and environmental conditions. Check test results and applicability of exploit techniques in real-world context.

### 6.4. Preventive Controls

Preventive controls can reduce event likelihood or disrupt the exploitation chain. Examples include strong authentication, least privilege, access filtering, patching, network segmentation, and change control.

Do not lower likelihood solely because a control appears in policy. Verify the control is deployed across the right scope and operating effectively during the relevant period.

### 6.5. Detective and Response Controls

Some methodologies treat detection and response as reducing the likelihood that a scenario leads to consequences; others use them solely to assess impact or loss severity. Enterprises must establish consistent handling rules to avoid counting a control twice.

For instance, monitoring can detect and block an intrusion session before data is extracted. If likelihood is defined as the likelihood of the entire scenario “unauthorized data access” occurring, detection/blocking effectiveness may be directly relevant. If likelihood describes only “intrusion attempt,” monitoring does not reduce the probability that the attempt occurs. Thus, scenario definition must precede control assessment.

### 6.6. Changes Over Time

Likelihood can shift when systems open to the Internet, vendors change, attack campaigns emerge, new vulnerabilities are disclosed, staffing shifts, or controls degrade. Scores must be reviewed when key conditions change, not solely on fixed schedules.

## 7. A Repeatable Scoring Process

A practical process can include eight steps:

~~~mermaid
flowchart TD
    A[Define objective and timeframe] --> B[Describe specific scenario]
    B --> C[Select criteria and likelihood scale]
    C --> D[Gather relevant evidence]
    D --> E[Assess exposure, threats, and controls]
    E --> F[Score independently and record rationale]
    F --> G[Calibrate differences and determine confidence]
    G --> H[Approve, archive record, and set review schedule]
    H --> I[Update when context changes]
    I --> B
~~~

### Step 1. Define Objective and Timeframe

Clarify the decision needing support and the assessment period. Identify assets, services, business units, and technical scope.

### Step 2. Describe the Scenario

Write the scenario by cause/condition, event, and consequence. If the phrasing can be read multiple ways, clarify it before scoring.

### Step 3. Select Criteria and Scale

Use the organization’s approved scale. Choose key criteria for the scenario and establish rules when evidence falls between two levels.

### Step 4. Gather Evidence

Collect data from appropriate sources, noting dates, scope, and limits. Cross-check sources when contradictions arise.

### Step 5. Assess Occurrence Conditions

Examine threats, exposure, exploitation conditions, vulnerabilities, and control effectiveness. Separate direct evidence from assumptions.

### Step 6. Score Independently

For critical risks or multi-team involvement, ask specialists to score independently before meeting. Each person records both rating and rationale, not just a number.

### Step 7. Calibrate and Determine Confidence

Compare results, discuss reasons for differences, and check criteria. Record final rating, dissenting views, and assessment confidence.

### Step 8. Approve and Archive Record

The risk owner confirms the assessment; authorized leaders decide action or risk acceptance per policy. Store evidence, review dates, and update triggers.

## 8. Reducing Bias in Expert Judgment

Expert judgment may be necessary, yet several common biases distort likelihood.

| Bias | Manifestation | Mitigation |
|---|---|---|
| Availability bias | Newly heard or recent incidents are weighted too heavily | Use multi-period data, industry info, and stable criteria |
| Recency bias | Focusing only on latest events, ignoring long-term trends | Review multiple timeframes and clearly note recent changes |
| Anchoring | Assessors latch onto the first score or leadership’s score | Score independently before releasing group ratings |
| Confirmation bias | Seeking only evidence supporting a preconceived conclusion | Require citing counter-evidence and alternative assumptions |
| Optimism bias | Believing controls always work or teams will detect in time | Check operational evidence, tests, and near-miss incidents |
| Authority bias | Senior leaders’ opinions are accepted unchallenged | Use independent facilitation; record opinions and rationale |
| Groupthink | Members hesitate to dissent to preserve consensus | Collect private ratings and allow dissenting opinions |
| Base-rate neglect | Focusing on prominent events while ignoring baseline prevalence | Use rate data over exposure levels and comparable contexts |

### 8.1. Score Independently Before Discussion

For important scenarios, each assessor should read the same description and evidence set, then pick a rating before hearing others’ views. The facilitator aggregates score distributions and rationales rather than simply averaging.

If scores diverge widely, the team must diagnose the cause: did people interpret the scenario differently, use different timeframes, judge controls differently, or hold unshared evidence? Only after clarifying should the group agree on a final rating or record disagreement.

### 8.2. Do Not Substitute Consensus for Evidence

Consensus aligns understanding, yet does not prove a result is accurate. If all members rely on missing data or flawed assumptions, the group can still agree on an unreliable score. Include challengers, source checks, and independent review for critical risks.

## 9. Calibrating Across Assessment Teams

Calibration helps multiple people or units apply the scale consistently. Enterprises can choose reference scenarios, supply identical evidence sets, and ask teams to assess independently.

A calibration process can include:

1. Select scenarios representing various likelihood levels.
2. Prepare identical datasets, descriptions, and criteria.
3. Ask teams to score independently and explain their rationale.
4. Compare scores, identify discrepancies, and pinpoint causes.
5. Clarify under-specified definitions or differently interpreted criteria.
6. Update guidance, anchor examples, and training materials as needed.
7. Repeat with new scenarios to verify improvement.

Do not force teams to produce identical scores in every situation. Differences may be valid if assets, timeframes, or evidence differ. The goal is distinguishing justified differences from inconsistent criteria interpretation.

### 9.1. Tracking Consistency

Organizations can track:

- percentage of matching ratings across teams on the same scenario;
- count of cases differing by two or more levels;
- frequency of calibration needed due to differing criteria interpretations;
- percentage of records with complete rationale and evidence;
- degree of change after training or scale updates.

Consistency metrics should not be used alone to judge quality. A team can be consistent while committing the same systemic error. Examine the soundness of rationale and real-world outcomes.

## 10. Handling Scores and Risk Matrices

Many organizations combine likelihood with impact to determine risk levels. Distinguish likelihood scores from overall risk levels.

| Likelihood | Impact | Meaning |
|---|---|---|
| Low | Low | Scenario is unlikely and consequences are limited |
| High | Low | Scenario may occur frequently, yet each occurrence has limited consequences |
| Low | Very High | Scenario is rare, yet consequences could be severe |
| High | Very High | Scenario is likely and consequences are large; usually warrants high priority |

Do not merge likelihood and impact at the outset. Separate scoring highlights rare scenarios with very large consequences, preventing low likelihood from obscuring severe impact.

When using color matrices or product scores, follow approved methodology. Qualitative levels are generally ordinal and do not necessarily have equal intervals. Multiplying 1–5 scores can serve as an internal triage rule, yet does not yield mathematically meaningful probability or risk value without proper basis.

### 10.1. Do Not Let Likelihood Scores Replace Risk Appetite

A low-likelihood scenario involving mandatory obligations or severe impact may still need strict controls. Conversely, high likelihood of an event with negligible consequences may be managed through suitable operational measures. Consider risk appetite, limits, obligations, and tolerance alongside likelihood and impact.

## 11. Example: Scoring Likelihood for a Phishing Account Takeover Scenario

An enterprise operates a customer service admin portal. Support staff have access to customer data; some work remotely. The team must assess the scenario of a support account being compromised via credential phishing over the next 12 months.

### 11.1. Scenario Description and Evidence

The scenario is described as: “Over the next 12 months, an attacker could trick a support employee into revealing credentials or approving a fake login, then use the account to access customer data.”

The team collects:

- account counts and privilege levels;
- percentage of accounts with multi-factor authentication;
- authentication types and phishing resistance;
- phishing simulation and training results;
- anomalous login logs;
- intelligence on campaigns targeting the industry;
- account-lockout and alert-response procedures;
- exceptions and shared accounts.

### 11.2. Applying Criteria

| Criterion | Assumed Evidence | Judgment |
|---|---|---|
| Exposure | Staff access from Internet and handle external requests | Viable access path exists |
| Threat | Phishing campaigns targeting the industry | Threat activity is present |
| Authentication | Most accounts use MFA; some unresolved exceptions remain | Control reduces likelihood but gaps persist |
| User behavior | Simulation results show a group remains susceptible | Awareness and verification processes need improvement |
| Detection | Anomalous login alerts exist, though not covering all sources | Detection capability is uneven |

Using the defined scale, the team may propose moderate or high likelihood depending on specific criteria and evidence strength. The final rating must state rationale, the 12-month horizon, and confidence; it cannot be derived from a single phishing simulation metric.

### 11.3. Calibration and Actions

Two assessors initially picked different ratings. The first focused on MFA covering most accounts; the second focused on exceptions and ongoing phishing activity. The team clarified MFA type, privileged account scope, phishing resistance, and exception handling. After reviewing evidence, the group aligned on a rating and recorded the rationale.

Actions include removing unnecessary exceptions, deploying stronger authentication, increasing login monitoring, reviewing permissions, and improving sensitive-request verification procedures. Once controls are implemented and tested, the team re-assesses residual likelihood. Re-assessment must rest on new control evidence, not merely promises to deploy.

## 12. Example: Assessing Likelihood of a Vulnerability on a Public System

A public application server has a disclosed vulnerability. Technical severity is high, yet the team must assess the likelihood of successful exploitation within a 30-day horizon.

Questions to examine:

- is the running version affected;
- does configuration enable the vulnerable component;
- does public exploit code or evidence of active exploitation exist;
- is the server directly reachable from the Internet;
- are authentication or special conditions required before exploitation;
- which mitigations, filtering, segmentation, or monitoring are active;
- is there test evidence or alert data on the server itself.

A high technical score is an important input, yet does not automatically dictate likelihood. If the server does not run an affected version, the specific scenario may not apply. If the server is exposed, exploit code exists, and attack signs appear, likelihood can be significantly higher. Every conclusion must cite source and verification time.

## 13. Recording Confidence and Uncertainty

Likelihood level and confidence level are two distinct dimensions:

| Likelihood | Confidence | Interpretation |
|---|---|---|
| High | High | Abundant relevant evidence shows the scenario is likely within the horizon |
| High | Low | Concerning signals exist, though data is missing; act cautiously and gather info |
| Low | High | Evidence shows limited occurrence conditions and verified controls |
| Low | Low | Insufficient information to conclude; should not be interpreted as safe |

Confidence can be based on completeness, recency, accuracy, and independence of evidence. Clearly record what remains unknown and the plan to gather more. When potential consequences are very large, low confidence can justify heightened monitoring or temporary measures.

### 13.1. Avoid Creating False Probabilities

If the methodology supports only qualitative scales, do not turn “high” into 80% or “moderate” into 50% without a calibrated model and data. If an enterprise assigns probability ranges to each level, state the source, timeframe, calibration method, and scope limits.

A judgment of “high likelihood” does not mean 80% probability. It carries meaning only per the internal methodology’s definition.

## 14. Reviewing and Updating Likelihood

Likelihood scores must be updated when scenario conditions change. Triggers can include:

- emergence of new threats or campaigns;
- disclosure of new vulnerabilities or exploitation evidence;
- asset changes in exposure, version, or configuration;
- changes in access rights, vendors, or connections;
- degraded, expired, or failed-test controls;
- incidents, near misses, or attack indicators;
- changes in transaction volume, user counts, or exposure;
- new data altering initial assumptions;
- reaching the scheduled review cycle.

When updating, preserve history of old ratings, new ratings, rationale, evidence, updater, and effective date. Do not overwrite history because trend comparison requires knowing how the organization understood risk at prior points in time.

## 15. Roles and Responsibilities

| Role | Responsibility in Likelihood Assessment |
|---|---|
| Risk owner | Confirm scenario, context, rating, and necessary actions |
| Asset / system owner | Provide scope, configuration, exposure, and changes |
| CISO / infoSec specialist | Analyze threats, vulnerabilities, controls, and intelligence sources |
| Operations / monitoring team | Provide logs, alerts, incidents, and control evidence |
| Risk governance | Maintain scales, guidance, calibration, and consistency |
| Legal / compliance | Clarify obligations that could affect prioritization and treatment |
| Independent reviewer | Challenge assumptions, verify evidence, and review ratings |
| Authorized approver | Decide treatment or risk acceptance within delegated limits |

Technical specialists are not inherently authorized to accept risk. The CISO can recommend likelihood ratings and measures, while risk acceptance decisions belong to the authorized party per the governance matrix.

## 16. Common Mistakes

- **Omitting the timeframe:** Scores cannot be compared because each person assumes a different duration. Document a timeframe for every assessment.
- **Overly generic scenarios:** Assessors are scoring different events. Describe asset, conditions, event, and consequences.
- **Using vulnerability scores in place of likelihood:** Technical scores do not reflect the full occurrence path. Examine exposure, exploitation, and controls.
- **Treating zero incidents as low likelihood:** Data may be missing or events undetected. Check data quality and proxy signals.
- **Using ungrounded percentages:** Creates false precision. Use qualitative scales or models with suitable data.
- **Confusing likelihood with impact:** Large consequences cause assessors to automatically pick high likelihood. Score the two dimensions separately.
- **Double-counting controls:** The same control reduces both likelihood and impact without rules. Define scenarios and control-handling rules.
- **Letting leadership anchor scores:** The first opinion dominates outcomes. Score independently before discussion.
- **Failing to calibrate across units:** Same criteria yield different ratings. Use reference scenarios and calibration sessions.
- **Omitting confidence:** Readers treat results lacking data as certain conclusions. Separate confidence from likelihood.
- **Failing to update after changes:** Scores become stale. Establish triggers and review schedules.
- **Treating matrix scores as absolute measurements:** Ordinal ranks get misread as probabilities or losses. Explain ordinal scale limitations.

## 17. Verification Questions Before Finalizing Likelihood

Before accepting a likelihood rating, assessors and risk owners can check:

1. Does the scenario clearly describe the asset, conditions, event, and consequences?
2. Are the assessment timeframe and scope clearly stated?
3. Under which anchor criteria was the likelihood level selected?
4. Is evidence relevant, current, complete, and traceable?
5. Have exposure, reachability, and exploitation conditions been reviewed?
6. Have controls been verified for implementation and operation?
7. Are missing data, underreporting, and assumptions stated?
8. Is likelihood kept separate from impact and confidence?
9. Did assessors score independently and explain differences?
10. Were biases, counter-evidence, and base rates checked?
11. Could someone else reproduce the final rating from the same information?
12. Are there triggers, an owner, and a schedule to update when context changes?

If critical questions remain unanswered, state limitations and follow-up actions clearly. Do not finalize a score merely to complete a form.

## Conclusion

Avoiding subjective scoring requires organizations to define scenarios and timeframes clearly, build likelihood scales with anchor criteria, use suitable evidence, evaluate control effectiveness, and record confidence separately. Independent scoring, cross-team calibration, bias checks, and documented rationale make results consistent and accountable. When likelihood is evaluated alongside impact, risk appetite, limits, and authority, enterprises have a stronger basis for prioritizing response measures and tracking residual risk.
