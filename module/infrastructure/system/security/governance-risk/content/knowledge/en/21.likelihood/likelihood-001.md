# Likelihood in Risk

In information security risk management, one scenario may cause severe consequences but have little opportunity to occur; another scenario may occur frequently, yet cause only minor disruption each time. To prioritize treatment, an organization needs to assess both the severity of consequences and the likelihood that the event will occur. **Likelihood** describes how likely a risk event is to occur within a defined context and time horizon.

Likelihood helps answer the question: **Given current conditions and within the time horizon under review, how likely is the event in the scenario to occur?** The answer must be based on the scenario description, exposure, historical data, threats, vulnerabilities, control effectiveness, and assumptions. A label such as “high” or “low” is only meaningful when the organization has clearly defined the criteria and how they are applied.

This lesson explains how to understand likelihood, distinguish it from frequency and impact, build a qualitative scale, estimate based on evidence, handle uncertainty, and record the results in the information security risk assessment register.

## 1. What Is Likelihood?

**Likelihood** is the degree to which an event or scenario is likely to occur under defined conditions and within a defined time period. In risk management practice, likelihood can be expressed using qualitative descriptors such as “rare,” “possible,” or “almost certain”; as a probability; or as an expected frequency when the method and data are appropriate.

A likelihood assessment must be tied to three elements:

1. **Specific event/scenario:** What is considered to have occurred? For example, an employee account is compromised and used to access the customer data repository.
2. **Time horizon:** Is the assessment over 30 days, one quarter, one year, or the project lifecycle? Failing to state the time period makes scores difficult to compare.
3. **Context and conditions:** Which system, what level of exposure, which controls, what type of threat actor, and which assumptions are being applied?

For example, “high likelihood of phishing attack” is too broad a description. “Over the next 12 months, the likelihood that a support team employee account is compromised via a phishing email and used to access the support system” is a more specific scenario. This scenario identifies the account group, the attack path, the outcome to be assessed, and the time horizon.

Likelihood is not a guarantee that the event will definitely occur or definitely not occur. It is an estimate based on the information available at the time of assessment. When the context, data, or controls change, likelihood may need to be re-evaluated.

## 2. Distinguishing Likelihood, Frequency, Probability, and Impact

These terms are related, but they are not completely synonymous.

| Concept | Meaning | Example / Question |
|---|---|---|
| Likelihood | How likely a scenario is to occur within a defined context and time horizon | How likely is the event to occur over the next 12 months? |
| Probability | A quantitative representation of how likely an event is to occur, usually in a range from 0 to 1 or 0% to 100% | What is the estimated probability of the event occurring at least once during the year? |
| Frequency | The number of times an event occurs per unit of time or per number of exposure opportunities | Over the past year, how many incidents of the same type occurred? |
| Impact | The severity of consequences affecting objectives if the event occurs | If the account is compromised, how severe are the consequences? |
| Risk level | The priority level determined from likelihood, impact, and approved evaluation rules | At what priority level should the scenario be treated? |

Frequency is data that can support likelihood estimation, but the number of past occurrences does not automatically equal future probability. It is necessary to know the observation scope, time period, number of exposure opportunities, system changes, and incident recording practices. An organization with many reported phishing incidents may also have a better detection program; an increase in recorded incidents does not necessarily mean actual risk has increased at the same rate.

Probability and frequency must also be used with the right units. “There were 4 incidents in a year” is an observed frequency; “the probability of at least one incident in a year is 60%” is a probability estimate. You cannot convert directly from the first figure to the second without an appropriate model and assumptions.

Impact answers a different question from likelihood. A rare event can still have a very high impact. A frequent event can have a minor impact. Likelihood should not be raised or lowered merely because the consequences are judged severe; the two dimensions must be scored separately and then combined according to the risk matrix.

## 3. Why Must the Assessment Time Horizon Be Defined?

Likelihood depends on the observation period. An event with a 10% probability in one year can have a higher cumulative probability when considered over multiple years, provided that assumptions about occurrence opportunities and context stability hold.

For example, a scenario assessed as having a 5% probability over the next 12 months does not mean that probability is also 5% over 5 years. Similarly, a 30-day probability cannot be compared directly with a one-year probability without normalizing the time horizon.

When selecting the assessment time horizon, consider:

- The organization’s risk management cycle, such as annual planning or budget cycles.
- The lifespan of the project, contract, service, or asset.
- The rate of change in threats and technology.
- The operational frequency or how often the system is used.
- The time required to implement treatment measures.
- The time horizon decision-makers need to compare risks.

The same timeframe should be used for scenarios compared within the same assessment cycle, unless there is a clear reason to use a different period. If one scenario is assessed annually and another over a contract lifecycle, the record must state this clearly so readers do not compare the likelihood levels directly.

## 4. Factors Influencing Likelihood

Likelihood does not depend solely on whether a threat exists. It requires examining the capability of the threat actor or condition to create the event, the exposure of the asset, and the controls currently in operation.

| Factor | Question to Consider | Example in Information Security |
|---|---|---|
| Threat | Is there an actor or condition capable of generating the event? | Phishing campaigns targeting employees; ransomware active in the industry |
| Actor capability and motive | Does the actor have the resources, skills, motivation, and opportunity to act? | An attack group possessing exploits for a public vulnerability |
| Exposure | Through which paths can the asset be reached or affected? | Internet-facing admin portal; partner API; remote access accounts |
| Vulnerability | What conditions make the event easier to occur or easier to exploit? | Unpatched software, weak passwords, overly broad permissions |
| Opportunity frequency | How many transactions, login sessions, changes, or interactions create opportunities for the event? | Thousands of logins per day; frequent software deployments |
| Preventive controls | Do controls block or reduce the opportunity for the event to occur? | MFA, email filtering, patching, network segmentation, change approval |
| Detective controls | Does the organization detect indicators or events in a timely manner? | EDR, SIEM, anomalous login alerts, log reviews |
| Environmental changes | Have systems, processes, vendors, or threats changed? | Cloud migration, adding APIs, changing identity providers |
| History and trends | Has the event occurred before in the organization or similar environments? | Recurring incidents, near misses, industry advisories |
| Dependencies and common causes | Are multiple systems exposed to the same condition or failing component? | Multiple services sharing the same IdP or network provider |

Not every factor acts in the same way. Active threats and vulnerabilities can increase likelihood. Preventive controls can reduce likelihood. Detective controls primarily affect detection capability and how long an event persists; in some scenarios, early detection can also reduce the likelihood of an event escalating into a more severe outcome. The exact event being scored must be clearly defined to avoid conflating initiation probability with detectability or consequence severity.

## 5. Five-Level Qualitative Likelihood Scale

A qualitative scale helps teams use a consistent language when data is insufficient for precise probability estimation. The table below is an example for a specific scenario over a 12-month period. The percentage thresholds are illustrative only; the organization must calibrate them to its own context and methodology.

| Score | Level Label | Qualitative Description | Illustrative 12-Month Probability Interpretation |
|---:|---|---|---|
| 1 | Very Rare | Can only occur under exceptional conditions; no significant indicators and multiple effective barriers exist | Below 5% |
| 2 | Rare | Could occur but is uncommon; requires a combination of specific conditions or errors | 5% to below 20% |
| 3 | Possible | Realistic chance of occurring; precedent or similar conditions exist in relevant environments | 20% to below 50% |
| 4 | Likely | Many favorable conditions exist; the event could occur during normal operations if nothing changes | 50% to below 80% |
| 5 | Almost Certain | The event is expected to occur or indicators show it will occur within the assessment period | 80% to 100% |

Levels should be defined according to the scenario type. For a rare event with good data, probability can be estimated relatively clearly. For a novel threat or unprecedented dependency, the assessment team may have to rely more heavily on expert judgment and mark confidence as low.

If the organization does not use percentages, it must still describe the levels using observable indicators, such as precedent, number of opportunities, control status, exposure level, and trends. Probability ranges should not be introduced merely to create an appearance of quantification when data does not support them.

### 5.1. Example Descriptions Without Percentages

| Score | Description Using Observable Indicators |
|---:|---|
| 1 | No relevant precedent within the observation scope; occurrence path is difficult to establish; key controls have been tested effectively |
| 2 | Occurrence path is conceivable but requires multiple conditions to coincide; limited precedent and controls operate reliably most of the time |
| 3 | Feasible occurrence path exists; precedent exists in the organization or similar environments; some controls have exceptions or lack full testing |
| 4 | Frequent indicators or precedent exist; assets have significant exposure; controls have gaps or inconsistent operation |
| 5 | Event is actively occurring, direct indicators already exist, or conditions make occurrence within the assessment period nearly certain |

Qualitative descriptions must align with the organization’s data. “Never occurred before” does not automatically equal level 1 if the system was recently deployed, lacks monitoring, or has not had sufficient observation time. Absence of evidence is not evidence of low risk.

## 6. Approaches to Estimating Likelihood

There are three common approaches. An organization can combine them depending on data availability and scenario complexity.

### 6.1. Based on Historical Data

Use incident records, near misses, alerts, test results, operational data, and the number of exposure opportunities. This approach fits when data spans a sufficient duration, is consistent, and represents the current context.

When using historical data, check:

- Are the system scope, process, and event type the same as the scenario being assessed?
- Is the observation period long enough to cover seasonal variations or operational cycles?
- Has incident recording been consistent across periods?
- Are there undetected or unreported incidents?
- Have systems, exposure, threats, and controls changed significantly?
- Was the data skewed by an anomalous incident or a focused attack campaign?

For example, if an internal service suffered 8 outages due to misconfiguration over 12 months, this data shows recurring precedent. However, if the organization just deployed a new change-verification process, the effectiveness of the new control must be evaluated before using old metrics to forecast the next period.

### 6.2. Based on Quantitative Models or Analysis

When appropriate data is available, statistics, simulation, reliability analysis, or probability models can be used to estimate likelihood. A model must transparently state its input data, assumptions, scope of applicability, and limitations.

For repeated opportunities with an independent and equal occurrence probability (p), the probability of occurring at least once over (n) opportunities can be calculated as:

\[
P(\text{at least once}) = 1 - (1-p)^n
\]

This formula is only appropriate when assuming opportunities are independent and the probability per opportunity remains constant. In real-world information security, attempts can depend on one another: one successful attack can alter system state; a campaign can generate multiple correlated attempts; controls may be adjusted after an incident. Therefore, do not apply the formula if the assumptions do not hold.

Do not produce probabilities precise to many decimal places when data only supports an estimate range. Model outputs should be validated against expert judgment and real-world data.

### 6.3. Based on Expert Judgment

When data is scarce or scenarios are emerging, judgment can be gathered from specialists in information security, operations, architecture, vendor management, process owners, and other knowledgeable groups.

To reduce bias:

- Provide the same scenario description, scope, and time horizon to all participants.
- Require each participant to state their basis, assumptions, and confidence level.
- Collect independent assessments before group discussion to limit influence from senior authority.
- Clarify differences in context or information used by each participant.
- Record minority opinions if supported by substantive reasoning.
- Select a facilitator with no direct stake in raising or lowering the score.

Expert judgment is not absolute data. Record the contributor, role, assessment date, information used, and level of uncertainty.

## 7. Nine-Step Likelihood Assessment Process

### Step 1: Describe the Risk Scenario

State the risk source, event, assets, relevant vulnerabilities or conditions, and objectives that could be affected. The scenario must be specific enough that specialists interpret the same event.

### Step 2: Define the Time Horizon and Scope

Choose the assessment period, such as the next 12 months, and specify the systems, business units, user groups, locations, vendors, and operating conditions in scope.

### Step 3: Identify Occurrence Paths

Describe how the risk source could lead to the event. Identify threats, actor capabilities, vulnerabilities, exposure, opportunities, and necessary conditions. For complex scenarios, break them into branches or event chains.

### Step 4: Collect Data and Evidence

Review incident history, near misses, test results, alerts, exposure counts, configuration data, control status, and threat intelligence. Verify data quality and representativeness.

### Step 5: Assess Existing Controls

Identify relevant preventive, detective, and response controls. Assess design, implementation level, coverage scope, and operating effectiveness. Do not assume a control is effective merely because it is documented in policy or design.

### Step 6: Estimate Likelihood

Use data, models, or expert judgment. Map results against the approved likelihood scale. If multiple sources are used, explain how they are combined and which source takes precedence when results diverge.

### Step 7: Record Confidence and Uncertainty

Flag data quality, assumptions, unknowns, and estimate confidence. If the assessment range spans multiple levels, record a score range or provisional level per policy while identifying missing information needed.

### Step 8: Review and Align

The risk owner, information security team, and relevant specialists review the interpretation. Verify whether likelihood is consistent with the time horizon, scenario, data, and control effectiveness. Record major disagreements and how they were resolved.

### Step 9: Record Results and Set Review Triggers

Record the likelihood score, rationale, assessors, assessment date, and scale version. Define which events or changes trigger re-evaluation, such as new incidents, critical vulnerabilities, architecture changes, or vendor changes.

## 8. Inherent Likelihood vs. Residual Likelihood Assessment

Organizations can assess likelihood before and after considering controls. The method used and which controls are accounted for must be clearly stated.

- **Inherent likelihood:** The likelihood of a scenario occurring before considering the controls under evaluation, as defined by the organization’s methodology.
- **Residual likelihood:** The likelihood after considering existing controls and evidence of their effectiveness.

For example, a scenario where an employee account is compromised via phishing may have a relatively high inherent likelihood because employees regularly receive external emails. MFA, email filtering, training, anomalous login detection, and account-lockout procedures can reduce the likelihood of successful compromise or reduce the likelihood of escalation, depending on how the event is defined.

The exact event being scored must be defined precisely. If the event is “a user receives a phishing email,” email filtering can reduce the likelihood of the email reaching the inbox. If the event is “an account is compromised and used to access data,” MFA and access controls can have a stronger impact. If the event is “data is downloaded and exfiltrated,” monitoring and rapid response can limit the likelihood of the event progressing to that stage.

Likelihood should not be reduced solely because controls exist on paper. Evidence of deployment scope, coverage rate, test results, exceptions, and continuous operation is required. Detective controls may not prevent an event from initiating, but can help prevent it from expanding; therefore, scenario boundaries must be clear.

## 9. Practical Example: Likelihood of Account Compromise via Phishing

An enterprise has 600 employees using cloud-based email and a document management system. All employees receive external emails; the support team has access to certain customer records. The organization wants to assess the likelihood of the following scenario over the next 12 months:

> A support team employee is tricked into providing login credentials via a phishing email; an attacker uses that account to gain unauthorized access to the customer records repository.

### 9.1. Input Information

- Over the past 12 months, the email system recorded multiple phishing campaigns; 18 suspicious emails were reported by users.
- Two employees entered credentials into spoofed pages during simulations or investigations; neither case was confirmed to have resulted in unauthorized data access.
- MFA is enabled for most accounts, though some service accounts and exception accounts still require scope verification.
- Email filters block most known malicious messages; some novel messages can still bypass them.
- Anomalous login alerts are enabled, but on-call monitoring does not cover all hours.

These figures are illustrative example inputs only. Before use in practice, verify how reports are counted, simulation scope, covered accounts, and how closely past campaigns resemble the scenario under assessment.

### 9.2. Path and Control Assessment

| Factor | Assessment |
|---|---|
| Threat | Phishing campaigns targeting employees continue to appear |
| Exposure | Employees regularly receive external emails; the support team has access to customer data |
| Vulnerability | Users may mistake spoofed pages; several accounts/MFA exceptions need verification |
| Preventive controls | Email filtering, MFA, phishing awareness training |
| Detective controls | Email reporting, anomalous login alerts, and monitoring |
| Gaps | Monitoring does not cover all hours; data on exception accounts is incomplete |

### 9.3. Scoring Likelihood

Using the illustrative 5-level scale, the assessment team may rate this scenario at level **3 – Possible** over the next 12 months. Rationale: phishing campaigns have precedent, employees have real-world exposure, and users have shown signs of interacting with spoofed content; meanwhile, MFA and email filtering reduce the chance of successful compromise. This score should be confirmed after fully verifying MFA coverage, permission scope, and monitoring effectiveness.

Confidence may be recorded as medium because campaign and simulation data exist, but complete figures on emails delivered to users, actual interaction rates, and exception account scope are missing. If verification confirms all support accounts enforce phishing-resistant MFA and controls test effectively, residual likelihood may be lower. If many privileged accounts lack MFA or signs of anomalous access are found, likelihood should be reconsidered upward.

### 9.4. Separating Likelihood from Impact

The scenario above could have high impact if a compromised account enables access to many customer records. However, high impact is not a reason to automatically raise likelihood from level 3 to level 4. The two scores are determined separately and then combined according to the organization’s risk matrix.

## 10. Handling Uncertainty and Evidence Quality

In information security environments, data is often incomplete. Incidents may go unreported; logs may expire; vendors may not share full details; emerging threats lack history. Therefore, likelihood assessments must record uncertainty rather than hiding it behind a single number.

Confidence can be categorized as follows:

| Confidence Level | Description | How to Use |
|---|---|---|
| High | Data has sufficient scope, consistency, recency relative to assessment, and is verifiable | Can serve as primary basis; still document assumptions and limitations |
| Medium | Useful data exists, but lacks scope, duration, or representativeness | Clearly state gaps; consider supplemental verification |
| Low | Data is scarce, outdated, inconsistent, or relies mainly on judgment | Clearly note preliminary nature; avoid interpreting the score as a certain result |

Confidence is not part of likelihood and should not be added to or multiplied directly with the likelihood score unless specified by methodology. Two scenarios with the same likelihood but different confidence levels may require different monitoring approaches. A low-confidence scenario may require collecting additional data or applying conservative judgment per policy, while keeping the likelihood score separate.

When information is uncertain, you can:

- Record a range of likelihood levels, such as 2 to 3, if allowed by the methodology.
- Select a provisional level based on an approved conservative principle.
- State the assumptions driving the score and the conditions that could change it.
- Assign an owner to gather missing evidence and set an update deadline.
- Re-assess immediately upon new incidents, advisories, or major changes in exposure.

Lack of data should not automatically be treated as the lowest level. Nor should every unknown default to the highest level. Evaluate the nature of the gap, the consequences if assumptions are wrong, and the conservative principle agreed upon by the organization.

## 11. Evidence and Data Fields in the Risk Register

To ensure results are explainable and auditable, the likelihood record should capture at minimum the following fields:

| Field | Required Content |
|---|---|
| Scenario ID and name | Identifier and description of the specific event |
| Scope | Relevant systems, assets, business units, user groups, or vendors |
| Time horizon | Forecast period or timeframe used for the assessment |
| Likelihood score | Numeric level and label per the approved scale |
| Rationale | Historical data, opportunity counts, threat indicators, vulnerabilities, and controls |
| Controls considered | Relevant preventive/detective controls and evidence of effectiveness |
| Assumptions and uncertainty | Unknowns, assumptions, and factors that could alter the score |
| Confidence level | High, medium, or low per organizational criteria |
| Assessors | Risk owner, participating specialists, reviewer |
| Date and version | Assessment date, scale version, and update history |
| Review triggers | Events or changes that trigger re-assessment |

Evidence sources can include incident reports, ticketing systems, logs, vulnerability scan results, threat intelligence, penetration test reports, exercise results, control configurations, account inventories, vendor data, and specialist meeting minutes.

When using external data, verify its source, industry scope, geography, timeframe, and similarity to the organization. Industry statistics help provide context, but do not automatically represent the probability for a specific system.

## 12. Roles and Responsibilities

| Role | Responsibility in Likelihood Assessment |
|---|---|
| Risk owner | Define scenario, scope, time horizon, and hold accountability for assessments within scope |
| Information security team | Provide threat intelligence, vulnerabilities, exposure, controls, and incident trends |
| System / data owner | Confirm architecture, assets, access rights, changes, and operational data |
| Operations / SOC | Provide logs, alerts, incidents, and detection and response times |
| Risk governance | Maintain scales, methodology, guidance, and consistency across units |
| Vendor management | Provide information on dependencies, incidents, SLAs, controls, and vendor capabilities |
| Relevant specialists | Validate assumptions, models, and domain-specific scenarios |
| Approving authority by delegation | Review critical assessments, disagreements, and decisions requiring escalation |

Assessors should not self-certify the effectiveness of controls they operate without appropriate evidence or review. For critical scenarios, obtain an independent opinion from risk governance or relevant specialists.

## 13. Common Mistakes

- **Omitting the time horizon:** Scores cannot be compared when assessment periods differ or are undefined.
- **Using history as a certain forecast:** Environments, exposure, actors, and controls may have changed.
- **Equating incident count with probability:** Recorded frequency is not probability without denominator, scope, and assumptions.
- **Scoring overly broad scenarios:** “Cyberattack” is not a specific enough scenario to estimate likelihood.
- **Confusing likelihood with impact:** Severe consequences do not automatically make an event more likely.
- **Ignoring actual controls:** Listing policies or tools without verifying scope and operating effectiveness.
- **Treating missing data as low risk:** Observing no incidents may stem from lack of monitoring or reporting.
- **Using unsuitable industry metrics:** Statistics from another sector or system may not represent the context under assessment.
- **Omitting uncertainty:** A single score can mask data gaps and critical assumptions.
- **Failing to re-assess after changes:** New vulnerabilities, architectural changes, attack campaigns, or incidents can rapidly shift likelihood.
- **Double-counting or missing opportunities:** Attempt counts, incident counts, and affected assets must be clearly defined to avoid distortion.
- **Lowering scores solely for paper controls:** Evidence must show the control actually affects the event being assessed.

## 14. Self-Check Exercise

A company has an Internet-facing system administration portal for technical staff remote access. The portal uses passwords and MFA, but an audit report shows MFA is not yet enabled for all service accounts. Over the past three months, the system recorded numerous failed login attempts from unusual IP addresses, though no unauthorized access has been confirmed. A critical vulnerability affecting the portal version currently in use was recently disclosed.

Assess the likelihood of the following scenario over the next 12 months:

> An external actor exploits a vulnerability in the administration portal or stolen credentials to compromise a technical account and gain unauthorized access to the administration environment.

Answer the following questions:

1. Which factors increase likelihood?
2. Which controls can reduce likelihood, and what evidence is needed to confirm them?
3. How can failed login data be used without over-interpreting it?
4. Select a likelihood level using the illustrative 5-level scale and state the confidence level.
5. Which changes would trigger a re-assessment?

**Suggested answers:**

- Factors increasing likelihood include the Internet-facing administration portal, the version affected by a critical vulnerability, some service accounts lacking MFA, and signs of login probing from unusual sources.
- Controls to review include patching, restricting access via VPN or an administrative network, MFA for all appropriate accounts, service account management, rate limiting, anomaly detection, and account-lockout procedures. Check configuration, coverage scope, scan and test results, logs, and exceptions.
- Failed logins indicate access attempts, but do not prove a breach has occurred. Analyze sources, time patterns, targeted accounts, attempt methods, authentication outcomes, and post-login indicators.
- A preliminary rating could be level 4 – Likely if the vulnerability is exploitable from the Internet, the system remains unpatched, and multiple accounts lack adequate protection. Confidence could be medium or low depending on log quality and ability to verify exploitability. If the portal is patched, network restrictions are effective, and MFA coverage is complete, the score should be reconsidered downward.
- Re-assess when patches are applied, active exploitation occurs, configurations change, new alerts appear, signs of successful access emerge, Internet exposure scope changes, or new test results arrive.

The suggested score is illustrative only. Assessors must verify exploitability, exposure scope, patching status, and controls before finalizing the level. The impact of compromise is scored separately based on consequences to the administration environment and related assets.

## 15. Connecting Likelihood to the Risk Assessment Lifecycle

Likelihood is one component of risk assessment. After describing the scenario and assessing impact, the organization combines the two dimensions using an approved matrix to determine priority. Results are compared against risk appetite and limits, followed by selecting treatment, acceptance, or escalation per authority.

```text
Identify assets, objectives, and scenario
                  ↓
       Select assessment time horizon
                  ↓
    Estimate likelihood from evidence
                  ↓
      Assess impact independently
                  ↓
 Combine likelihood × impact via matrix
                  ↓
 Compare with risk appetite and limits
                  ↓
 Treat → Monitor → Re-assess upon change
```

A solid likelihood assessment must state which event is examined, over what time period, based on what data and assumptions, which controls were accounted for, and what confidence level applies. When these elements are clearly documented, the organization can compare risks more consistently, prioritize suitable measures, and justify information security governance decisions.
