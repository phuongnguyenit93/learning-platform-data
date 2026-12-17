# Risk in Information Security

In information security, an organization constantly has to make decisions without knowing for certain what will happen: whether data will be exposed, whether a service will go down, or whether a system change will introduce a vulnerability. **Risk** describes the possibility that such uncertainty affects the organization's objectives. Understanding risk properly helps teams prioritize resources, select appropriate protective measures, and explain why an information security decision needs to be made.

This lesson focuses on the meaning of risk in information security, the components that make up a risk situation, and how to express a risk clearly enough to assess, assign accountability, and monitor.

## 1. What Is Risk?

Following the risk management approach commonly used in ISO 31000, risk is the **effect of uncertainty on objectives**. An effect may be positive or negative depending on the context. In information security governance, we are typically concerned with the possibility that an event impairs the protection of information, systems, or business operations.

An information security risk usually describes a situation that could occur, together with its likelihood of occurring and the consequences if it occurs. For example:

- A compromised administrator account could allow an attacker to alter system configurations.
- An untested backup might fail to restore when a system suffers an outage.
- An employee accidentally sending a customer data spreadsheet to the wrong recipient could expose personal information and trigger regulatory handling obligations.

Risk is not an event that is certain to happen. It represents what **could** happen within a given timeframe and in a specific context. When the event has already occurred, the organization is dealing with an actual incident or issue; when the event has not occurred yet but has the potential to affect objectives, the organization is managing risk.

Risk is always tied to objectives. The same event can carry very different levels of significance for different organizations or systems. A one-hour outage might only cause minor inconvenience for an internal information portal, yet cause severe damage to a payment system or healthcare service. Therefore, risk cannot be assessed solely by the name of a threat or vulnerability; one must understand the affected assets, operations, and objectives.

## 2. Components of an Information Security Risk

A risk situation can be analyzed through the following components:

| Component | Meaning | Questions to Ask |
|---|---|---|
| Assets and objectives | Information, systems, services, or operations to be protected; the objectives that the assets support | What is of value and what does the organization need to maintain? |
| Threat source | Actor or circumstance capable of causing an adverse event | Who or what could cause the event? |
| Risk event | What could happen and affect assets or objectives | Specifically, what could occur? |
| Weaknesses or contributing conditions | Technical vulnerabilities, misconfigurations, weak processes, lack of monitoring, or other conditions that make the event more likely | Why could the event occur? |
| Likelihood | How likely the event is to occur within a defined timeframe and context | What evidence indicates this likelihood? |
| Impact | Consequences for information, services, people, and business objectives | If it occurs, what impact will the organization suffer? |
| Controls | Preventive, detective, responsive, or recovery measures currently in place | What is reducing the likelihood or impact? |
| Risk owner | Person accountable for monitoring the risk and making treatment decisions within their assigned scope | Who is accountable for ensuring the risk is managed? |

Not every risk record needs to present every component at the same level of detail. However, if the asset, the potential event, or the consequence is missing, the description is usually too generic to support decision-making.

The following structure can be used to write a risk statement:

> Due to [cause or condition], [threat source] may [risk event], leading to [consequence] for [asset or objective].

Example:

> Due to overly broad access permissions configured on a cloud storage bucket, unauthorized individuals may access copies of customer data, leading to personal data exposure, incident handling costs, and loss of customer trust.

This structure helps the reader recognize the cause, event, and consequence. It also helps the responsible team identify suitable controls: narrowing access permissions addresses the configuration condition; access monitoring supports detection; and response procedures help limit consequences when an event occurs.

## 3. Distinguishing Risk, Threat, Vulnerability, Event, and Impact

These concepts are closely related but cannot be used interchangeably.

| Concept | Interpretation | Example in a Data Storage System |
|---|---|---|
| Asset | Something of value requiring protection | Database containing customer information |
| Threat | Actor or circumstance capable of causing harm | Attacker seeking unauthorized access |
| Vulnerability/weakness | Condition that can be exploited or increases the likelihood of an event | Data repository permissions granted publicly |
| Risk event | Situation that could occur | Someone outside the organization downloads the data |
| Impact | Consequence if the event occurs | Data exposure, notification obligations arising, loss of trust |
| Risk | Likelihood and severity of consequences of the situation on objectives | Likelihood of unauthorized access to customer data and corresponding consequences |

A threat does not automatically imply high risk. An attacker may exist, but if the asset cannot be accessed externally, permissions are tightly controlled, and activity is well monitored, the likelihood that a specific scenario succeeds may be lower. Conversely, a seemingly minor configuration error can create significant risk if it opens a path to a high-value asset.

Similarly, a vulnerability is not a complete risk. A list of vulnerabilities shows what weaknesses a system has; a risk assessment must add the exploitation context, affected assets, likelihood, and consequences. A vulnerability with a high technical score on a test system containing no important data may require different prioritization than a less severe weakness on an operational payment system.

## 4. Risk in Relation to Information Security Objectives and Properties

Information security typically considers three foundational properties:

- **Confidentiality:** information is viewed or used only by authorized parties. Risks may lead to exposure of customer data, trade secrets, or authentication credentials.
- **Integrity:** information and configurations are not altered without authorization or corrupted. Risks may lead to erroneous transactions, tampered data, or unreliable reporting outputs.
- **Availability:** information and services can be accessed when needed. Risks may lead to service disruption, inability to process orders, or inability to access required records.

A single situation can affect multiple properties at the same time. For example, malware encrypting a file server can cause a loss of availability; if the attacker also steals data before encrypting it, confidentiality is affected as well. Therefore, when assessing impact, each relevant property should be examined rather than assigning a generic label such as “security risk”.

Beyond the three properties above, an organization may need to assess authenticity, traceability, accountability, privacy, human safety, and legal obligations. The selection of criteria depends on the organization's sector and requirements.

Impact should also be expressed in business terms. “Server affected” does not convey the level of significance. “Unable to process transactions during peak hours, delaying deliveries and breaching service-level commitments” helps decision-makers understand the concrete consequences.

## 5. Likelihood and Impact

Risk assessment typically examines two main factors:

- **Likelihood:** how likely a scenario is to occur within a defined timeframe and set of conditions.
- **Impact:** the severity of consequences to objectives if the scenario occurs.

A simple model commonly used for screening and ranking is:

**Risk level ≈ Likelihood × Impact**

This is a model to aid thinking, not an exact formula valid for every organization. Scales may be qualitative, semi-quantitative, or quantitative; the way scores are combined must be defined consistently. Multiplying two subjective scores should not be treated as an exact probability or monetary loss figure.

### Assessing Likelihood

When evaluating likelihood, determine:

1. The assessment timeframe, such as over the next 12 months.
2. Conditions required for the event to occur, including accessibility, exposure level, and steps required to exploit.
3. Available evidence, such as incident history, test results, alerts, threat intelligence, and control effectiveness.
4. Changes that could increase or decrease likelihood, such as deploying new systems, changing vendors, or modifying access rights.

“Likely to occur” must be explained with context. A system with a publicly exposed admin interface, weak passwords, and no multi-factor authentication may have a higher likelihood of compromise than a system restricting access via a management network and enforcing strong authentication.

### Assessing Impact

Impact can be examined across multiple dimensions:

- Financial: lost revenue, recovery costs, compensation, or legal handling.
- Operational: downtime duration, number of halted processes, and ability to deliver services.
- Legal and compliance: notification obligations, investigations, evidence preservation, or violation handling.
- Customer and reputation: loss of trust, complaints, customer churn, or impact on partner relationships.
- People and safety: hazards to employees, customers, or the public in relevant systems.

Specific thresholds and descriptions should be used for each impact level. For example, a “high” level may be defined by outage duration exceeding an agreed threshold, the number of affected records, or triggered legal obligations. Clear definitions help teams assess more consistently.

### Ways of Expressing Risk Levels

- **Qualitative:** using levels such as low, medium, high, very high. This approach is easy to communicate when data is limited, but criteria must be described for each level.
- **Semi-quantitative:** assigning numerical scores to likelihood and impact and combining them via a matrix. This helps prioritize, though scores still depend on assumptions and scales.
- **Quantitative:** estimating probability, frequency, or loss using data and models. This can support financial decisions, but requires suitable data, assumptions, and analytical capability.

False precision should be avoided. If data is insufficient to estimate probability or loss reliably, explicitly document assumptions, confidence levels, and unknowns. An assessment transparent about uncertainty is more valuable than an apparently precise number without foundation.

## 6. Risk Before Controls, Current Risk, and Residual Risk

Controls change the likelihood or impact of a scenario. When communicating about control effectiveness, distinguish the following assessment states:

- **Inherent risk:** the level of risk before taking existing controls into account. This concept reveals the baseline exposure of the activity.
- **Current risk:** the level of risk when accounting for controls actually operating at the time of assessment.
- **Residual risk:** the portion of risk that remains after selected treatment measures have been applied.

Terminology usage can vary across methodologies. Therefore, internal procedures should clearly define when each state is evaluated and which controls are included.

For example, a customer management application carries significant inherent risk because it stores personal data and is accessible over the Internet. The organization deploys multi-factor authentication, role-based access control, encryption, and access monitoring. These controls can reduce current risk. However, valid accounts could still be abused or authorization errors could still occur; the risk remaining after controls is the residual risk that must be accepted, further treated, or monitored.

One should not assume that having a control means the risk has been eliminated. A control may be poorly designed, incompletely deployed, not operated consistently, or fail to cover the entire scenario. When assessing current risk, rely on evidence that the control actually operates, such as access review results, monitoring logs, recovery tests, and alert handling records.

## 7. Example Analysis of a Risk Situation

An enterprise stores customer records in a cloud data repository. The operations team creates a storage bucket to share files with partners, but configures access permissions too broadly. An external party can find and download the data.

| Item | Analysis |
|---|---|
| Asset | Customer records and identity data |
| Objective | Protect customer information, maintain trust, and meet legal obligations |
| Threat source | External party searching for or accessing public resources |
| Contributing conditions | Broad sharing permissions, missing configuration review step, and insufficient alerting |
| Risk event | Unauthorized person accesses and downloads customer data |
| Potential impact | Personal data exposure, investigation and notification costs, complaints, reputational damage |
| Controls to consider | Least-privilege access, policy blocking public sharing, configuration reviews, anomalous access alerts, and response procedures |

**Step 1 – Write the scenario:** Due to overly broad sharing configuration on the data repository, an unauthorized party may download customer records, leading to personal data exposure and impacting compliance obligations as well as customer trust.

**Step 2 – Determine likelihood:** The team evaluates whether the repository is accessible from the Internet, how long the configuration has existed, whether there are signs of anomalous access, who has permission to change settings, and whether automated detection exists. Conclusions must be based on available evidence.

**Step 3 – Determine impact:** The team examines the data types, record volume, sensitivity, potential misuse of the data, and handling obligations upon exposure. Impact can be high even without evidence that data was already downloaded, because potential consequences must still be evaluated.

**Step 4 – Assess existing controls:** The team inspects access permission policies, logs, alerts, sharing approval workflows, and configuration review results. Only controls with evidence of operation are counted.

**Step 5 – Determine remaining risk:** After tightening permissions, enabling alerts, and establishing periodic reviews, likelihood may decrease. The organization must still consider the risk of misassigned permissions or configuration drift in the future.

This example shows that simply naming a “data leak risk” is insufficient. A good description must specify which data, which event, which conditions make the event possible, and which objectives suffer the consequences. With that clarity, owners can select controls and identify evidence to monitor.

## 8. Risk Appetite, Acceptance Thresholds, and Management Decisions

An organization cannot eliminate every risk. Treatment must weigh objectives, obligations, resources, and the level of risk the organization is willing to accept.

- **Risk appetite:** the amount and type of risk an organization is willing to pursue or retain to achieve its objectives.
- **Risk tolerance:** more specific boundaries used to define the acceptable variation or risk level within an activity.
- **Risk acceptance:** an authorized decision that the organization will continue operating with the identified risk, under defined conditions and limits.

Risk appetite does not mean permission to ignore legal obligations or mandatory requirements. An organization may accept a minor level of downtime on a public informational website, but cannot arbitrarily accept unlawful data processing.

An acceptance decision requires justification: the risk scenario, assessment results, existing controls, rationale for the choice, approver, review deadline, and conditions triggering re-evaluation. When risk exceeds thresholds, the organization must consider further treatment, changing the activity, or escalating the decision to the appropriate authority.

## 9. Risk Owner and Related Responsibilities

The **risk owner** is the person assigned accountability for ensuring a risk is assessed, treated, monitored, and reported. The risk owner needs sufficient authority or escalation channels to propose resources and make decisions within their assigned scope.

This role may coordinate with multiple parties:

- Asset owners understand asset value, usage, and protection requirements.
- Control owners are responsible for designing or operating controls.
- Information security teams provide methodology, technical advice, monitoring, and assessment support.
- Legal, privacy, compliance, or business continuity teams clarify obligations and domain-specific impacts.
- Leadership with appropriate authority decides on accepting risks beyond delegated limits.

One person may hold multiple roles depending on organization size, but responsibilities must be clearly documented. Without an identified owner, risks easily sit in a register with nobody tracking them until an incident occurs.

## 10. Common Misconceptions

**“Having a vulnerability means high risk.”** A vulnerability is one contributing condition. Risk level also depends on exploitability, assets, controls, and consequences.

**“It has never happened before, so likelihood is zero.”** Having no recorded incident does not prove an event cannot occur. The organization may not have detected it, may not have retained logs, or may not yet have encountered the necessary conditions.

**“Having a security tool means risk is controlled.”** Tools deliver value only when properly configured, appropriately operated, and acted upon. Evidence of control effectiveness is required.

**“A risk score is an absolute objective number.”** Scores depend on scales, data, and assumptions. The assessment method and confidence level should be disclosed.

**“Low risks can be ignored forever.”** Changing context can increase likelihood or impact. Risks must be reviewed upon significant changes and on a defined schedule.

**“Residual risk is zero after treatment.”** Most controls only reduce likelihood or impact. The organization must record the remaining risk and decide how to manage it.

## 11. How to Document an Actionable Risk

A risk record should be clear enough for others to understand and act upon. The following fields can be used:

| Field | Content to Record |
|---|---|
| Risk ID and title | Unique identifier and short name reflecting the event and consequence |
| Asset/objective | Affected asset or activity and objective to be protected |
| Risk scenario | Cause, potential event, and consequence |
| Likelihood and impact | Assessment rating, scale, timeframe, and rationale |
| Existing controls | Controls currently operating and evidence of effectiveness |
| Current risk level | Assessment after accounting for existing controls |
| Owner | Person accountable for tracking and coordinating treatment |
| Treatment approach | Mitigate, avoid, transfer, or accept per procedure |
| Residual risk | Expected risk level after treatment and related decision |
| Monitoring | Metrics, review schedule, and triggers for re-assessment |

A good risk description can be tested with three questions:

1. Can the reader identify what might happen and which asset or objective is affected?
2. Can it explain why the event could occur and what the consequences would be?
3. Can it identify who is accountable for assessing, deciding, and monitoring?

If the answers remain vague, clarify the scenario before assigning scores or choosing treatments. Accurate documentation from the start avoids risk registers filled only with generic labels like “network risk”, “data risk”, or “people risk”.

## 12. Knowledge Check

**Question 1.** Which statement best describes an information security risk?

- A. A vulnerability discovered in software.
- B. A potential effect of uncertainty on information security or business objectives.
- C. An incident that has already caused damage.
- D. A tool used to block attacks.

Answer: **B**. Vulnerabilities, incidents, and controls relate to risk, but are not the complete definition of risk.

**Question 2.** Why must assets and objectives be identified before assessing risk?

Suggested answer: Because consequences only have meaning in the context of specific assets and objectives. The same event can cause vastly different impacts across different systems and organizations.

**Question 3.** A server has a critical vulnerability, yet holds no important data and is isolated from the network. Can we immediately conclude it is the highest risk the organization must address?

Suggested answer: No. Accessibility, exploitability, connectivity, controls, associated assets, and consequences must all be considered. A vulnerability's severity score is an input, not a substitute for risk assessment.

**Question 4.** Rewrite “there is a risk of data loss” into a scenario with a cause, event, and consequence.

Suggested answer: “Because backups are stored only in the same environment as the primary server with no offline copy, an encryption incident or environment destruction could cause the organization to lose both operational data and backups, prolonging service recovery time.”

**Question 5.** Why must an organization continue monitoring risk after deploying controls?

Suggested answer: Because controls can degrade in effectiveness, configurations can drift, and threats and assets can change. Residual risk must be monitored to detect when risk exceeds thresholds or initial assumptions no longer hold.

---

Understanding risk means understanding the link between uncertainty, assets, potential events, and organizational objectives. Only when a scenario is clearly described, grounded in evidence, and assigned to an accountable owner does an organization have a sound basis for choosing treatment options and tracking residual risk.
