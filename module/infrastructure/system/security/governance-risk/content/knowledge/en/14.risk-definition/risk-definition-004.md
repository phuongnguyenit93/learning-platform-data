# Risk Cause and Consequence

In information security risk governance, naming a risk merely with phrases like “cyberattack”, “data loss”, or “system outage” is rarely enough to support decisions. Managers need to understand what could lead to that event, what event could occur, and how its outcome would affect the organization's objectives. The three components **cause**, **risk event**, and **consequence** form a chain that helps describe risks clearly, assess them consistently, and choose appropriate treatments.

This lesson situates the cause-and-consequence chain within the broader picture of information security risk governance: from assets and objectives to protect, through likelihood and impact assessment, to selecting response measures and monitoring residual risk.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish cause, risk event, and consequence within a risk scenario.
- Identify root causes, contributing causes, and conditions that increase event likelihood.
- Describe direct, indirect, and cascading consequences for assets, operations, and business objectives.
- Write a risk statement with clear causal relationships.
- Relate causes and consequences to risk assessment, risk ownership, and control selection.

## 1. Placing Cause and Consequence into the Risk Model

Risk is the effect of uncertainty on objectives. In information security, uncertainty may relate to whether an actor conducts an attack, whether a defect surfaces, whether a vendor experiences a service outage, or whether a weakness is exploited. Risk matters because it can prevent the organization from meeting security, operational, financial, compliance, or customer service objectives.

A negative risk scenario can be described by the chain:

**Cause → Risk event → Consequence → Effect on objectives**

- **Cause:** condition, action, omission, or combination of factors that creates or increases the likelihood of an event occurring.
- **Risk event:** something that could occur in the future and alter the state of an asset, process, or service. The event is uncertain at the time of assessment.
- **Consequence:** outcome arising if the event occurs. A single event can produce multiple consequences simultaneously or sequentially.
- **Effect on objectives:** extent to which consequences cause the organization to deviate from set objectives, such as exceeding budgets, breaching service commitments, or failing data protection requirements.

For example, a server running an unpatched service with management access open to the Internet represents contributing conditions creating risk. The potential event is an attacker exploiting the vulnerability to take control of the server. Consequences may include unauthorized data access, service suspension for remediation, and investigation costs. “Unpatched server” is a cause or weakness; “server compromised” is the event; “data exposure and service disruption” are the consequences.

This chain is a way to organize thinking about a scenario. Depending on the governance methodology or standard applied, terms may be defined with different nuances; what matters is that the risk record clearly captures the relationship between the conditions leading to an event and the event's outcomes.

## 2. Identifying Risk Causes

A cause is rarely a single technical defect. It can originate from people, processes, technology, third parties, the environment, or how the organization governs operations. In practice, an event often requires multiple conditions to coexist.

### 2.1. Root Cause, Contributing Cause, and Trigger

- **Root cause:** underlying condition or systemic issue allowing the event to recur. Addressing only external symptoms while ignoring the root cause allows the risk to return in another form.
- **Contributing cause:** factor that makes the event easier to occur, occur faster, or harder to detect. A contributing cause may not be sufficient to cause an event on its own.
- **Trigger:** action or condition near the time of the event that turns the causal chain into a concrete occurrence.

Example: an employee clicking a phishing link may trigger credential exposure. Contributing causes may include an authentication system lacking phishing resistance, overly broad account privileges, and users lacking guidance to spot anomalies. The root cause may lie in an identity management program lacking strong authentication requirements and periodic access reviews. Saying only “careless employee” overlooks conditions the organization can change.

### 2.2. Common Cause Categories

| Category | Example Causes | Guiding Questions |
|---|---|---|
| People | Account sharing, operational mistakes, skill gaps, privilege abuse | Do performers have sufficient capability, guidance, and privilege limits? |
| Process | Unreviewed changes, untested backups, provisioning workflows missing approval | Which process is missing, not followed, or lacks evidence? |
| Technology | Unpatched software, misconfiguration, missing network segmentation, insecurely stored secrets | Which technical component creates a weakness or increases exposure? |
| Third party | Vendor lacking controls, single-provider dependency, overly broad integration rights | Who does the organization depend on, and how is that dependency controlled? |
| Governance | Unclear asset ownership, overlapping responsibilities, insufficient budget or oversight | Who holds decision authority and who is accountable for monitoring? |
| Environment | Power outage, flooding, fire, transit failure, or facility issue | What external conditions could disrupt operations? |

These categories broaden analytical scope. One should not assume causes always lie in technology or end users. A misconfiguration may stem from an uncontrolled change process; delayed patching may stem from missing system ownership or lack of an agreed maintenance window.

### 2.3. Distinguishing Cause, Threat Source, and Vulnerability

These three concepts are related but not synonymous:

- **Threat source:** person, group, event, or condition capable of generating a threat, such as cybercriminals, insiders, or natural disasters.
- **Vulnerability:** flaw that can be exploited or increases susceptibility, such as unpatched software, weak passwords, or overly broad permissions.
- **Cause:** how factors like threat sources, vulnerabilities, exposure levels, and control gaps combine to create conditions for an event.

For example, an attacker is a threat source; a publicly accessible data repository is a vulnerability; failing to review access permissions and lacking public-configuration alerts are contributing causes. The event is an unauthorized person accessing and copying data.

Making this distinction prevents placing a generic label like “hacker” in the cause field. Organizations typically cannot eliminate every threat source, but they can reduce vulnerabilities, exposure, and conditions enabling an event.

## 3. Identifying Risk Consequences

Consequences describe what happens after an event and what is affected. An information security event can generate multiple consequences across many domains. Assessing only one type of loss therefore misses important impacts.

### 3.1. Consequence Categories

| Consequence Category | Potential Manifestations |
|---|---|
| Confidentiality | Information viewed, copied, or disclosed to unauthorized parties |
| Integrity | Data, configurations, or transactions altered, deleted, or corrupted |
| Availability | Systems or data unusable when needed |
| Operational | Processes stalled, staff forced into manual workarounds, work backlogs |
| Financial | Lost revenue, recovery, investigation, consulting, compensation, or fine costs |
| Legal and compliance | Breaches of data protection duties, contracts, regulations, or reporting requirements |
| Customers and partners | Service disruption, loss of trust, complaints, or contract termination |
| Reputation and strategy | Reputational decline, loss of competitive advantage, or delayed business plans |

The three properties—confidentiality, integrity, and availability—are a helpful starting point when analyzing information security consequences. However, they do not replace examining business objectives. For example, a data exposure incident may cause no system downtime yet still create notification duties, remediation costs, and damage to customer trust.

### 3.2. Direct, Indirect, and Cascading Consequences

- **Direct:** arising immediately from the event, such as encrypted data files or a compromised admin account.
- **Indirect:** emerging because the organization must react to direct consequences, such as suspending a service to investigate, notifying customers, or hiring recovery specialists.
- **Cascading:** one consequence triggering further consequences across dependent systems or relationships, such as a payment service outage preventing order completion, leading to customer support backlogs and breached partner commitments.

When listing consequences, consider both short-term and long-term horizons. A service may be restored in hours, yet copied data can continue posing risks for months.

### 3.3. Consequence and Impact Severity

In many methodologies, “consequence” and “impact” are used nearly synonymously or interchangeably. For consistent analysis in this lesson, **consequence** can describe the outcome of an event, while **impact** evaluates how severe that outcome is against specific objectives.

Example:

- Consequence: customer records accessed without authorization.
- Effects: the organization must investigate, notify under obligations, support customers, and potentially face sanctions.
- Impact severity: evaluated based on record count, data sensitivity, applicable obligations, costs, and degree of operational disruption.

Impact severity depends on context. The same type of exposed data can yield different ratings depending on volume, sensitivity, exposure duration, and legal obligations.

## 4. Writing a Risk Statement with Clear Causal Relationships

A good risk statement helps readers understand why an event could occur and what outcomes the organization could suffer. The following structure can be used:

**Due to [cause/condition], [risk event] may occur, leading to [consequence] and affecting [objective/asset].**

Insufficiently clear example:

> Risk of cyberattack and data loss.

This statement does not indicate which weakness creates the condition, what specific event could occur, what data is affected, or which objective could be hindered.

Clearer example:

> Due to API keys being written into continuous integration pipeline logs with broad read permissions on those logs, unauthorized individuals may obtain active keys to access customer records; this event could expose personal data, incur investigation and notification costs, and affect the organization's data protection obligations.

This statement separates:

1. **Cause:** API keys appear in logs and log read permissions are overly broad.
2. **Event:** unauthorized person obtains keys and uses them to access records.
3. **Consequence:** personal data exposed, handling effort and costs incurred.
4. **Affected objective:** protecting data and fulfilling compliance obligations.

Not every record requires a single long sentence. Components can be stored in separate fields of a risk register. Regardless of format, causal relationships must be clear enough for another reviewer to understand and verify.

## 5. Analyzing a Risk Scenario

Suppose an e-commerce enterprise operates an API gateway serving customer applications. API keys are logged in deployment logs; many employees and service accounts can read the logs; keys are not rotated regularly.

| Component | Analysis in Situation |
|---|---|
| Assets and objectives | Customer records, API service; objectives of protecting data and maintaining service |
| Threat source | External party capable of unauthorized access to the log storage environment |
| Cause | Secrets written to logs; overly broad read access; lack of key review and rotation |
| Risk event | Unauthorized person obtains a valid key and uses it to access the API |
| Direct consequence | Customer records may be queried or copied without authorization |
| Subsequent consequences | Organization must revoke keys, investigate, assess impact scope, and potentially pause parts of integrations |
| Affected objectives | Data confidentiality, service continuity, contractual obligations, and compliance |

From this analysis, the governance team can ask concrete questions:

- Can secrets be prevented from appearing in logs by configuring masking and using a secret management vault?
- Can the usability of exposed keys be reduced by restricting permissions, lifetimes, and key scope?
- Can anomalous access be detected via audit logs and alerts?
- If a key is leaked, can the organization revoke, reissue, and restore service within an acceptable timeframe?

These questions show that controls can act at multiple points in the chain. Controls preventing secrets from entering logs address the cause; controls on permissions and key lifetimes reduce the likelihood of event success; monitoring supports early detection; and response and key revocation procedures limit consequences.

## 6. Methods for Finding Causes and Consequences

Analysis should be grounded in evidence and asset context. A practical workflow can include the following steps:

1. **Identify objectives and assets:** clarify which data, service, process, or obligation the organization is protecting; identify asset owners and dependencies.
2. **Describe potential events:** write the event with concrete verbs and objects, e.g., “administrator account compromised” rather than “security risk”.
3. **Trace backward for causes:** find technical, human, process, and governance conditions enabling the event. Distinguish root causes from contributing factors.
4. **Trace forward for consequences:** assume the event occurs and examine which data, services, customers, obligations, and operations are affected.
5. **Verify evidence:** cross-check configurations, data flow diagrams, logs, incident reports, test results, contracts, vendor assessments, and discussions with process owners.
6. **Assess likelihood and impact:** examine frequency or occurrence conditions of causes, effectiveness of existing controls, exposure scope, and consequence severity.
7. **Record assumptions and gaps:** state missing data, assessment confidence, and who is responsible for verification.

Several techniques can assist:

- **5 Whys:** trace from symptoms back to underlying conditions. Stop once verifiable and actionable causes are found; do not force every incident into a linear chain.
- **Fishbone (Ishikawa) diagram:** group causes by people, process, technology, third parties, and environment to avoid overlooking perspectives.
- **Data flow analysis and threat modeling:** determine where data travels, who has access, where trust boundaries lie, and how attack paths could form.
- **Bow-tie:** place the central event in the middle, list threats/causes on the left and consequences on the right, then attach preventive and mitigative controls to each side.
- **Business Impact Analysis (BIA):** identify critical processes, tolerable outage durations, and operational, financial, or contractual consequences.

It is unnecessary to apply every technique to every risk. Choose methods suited to complexity, asset criticality, and available evidence.

## 7. From Cause and Consequence to Treatment Measures

Once the risk chain is understood, the organization can choose measures targeting specific points:

| Position in Chain | Treatment Direction | Examples |
|---|---|---|
| Cause | Eliminate or reduce conditions creating risk | Patch vulnerabilities, narrow privileges, standardize change workflows, role-based training |
| Pre-event | Prevent the event or reduce likelihood of success | Strong authentication, network segmentation, access control, configuration testing |
| Post-event | Detect rapidly and contain scope | Monitoring, alerting, rate limiting, isolating affected components |
| Consequence | Reduce damage and restore objectives | Tested backups, business continuity plans, incident response, notification procedures |

A single control can act on multiple components. For instance, least-privilege access both reduces an attacker's ability to move laterally and limits the scope of accessible data. Conversely, a detective-only control may not eliminate the cause, yet shortens incident dwell time and reduces consequences.

In the governance process:

- **Asset owners** provide information on value, sensitivity, protection requirements, and asset dependencies.
- **Risk owners** are accountable for tracking the scenario, assessing risk level, and proposing or approving treatment options within authority.
- **Control owners** operate measures, retain evidence, and report when controls fail to perform as expected.
- **Authorized governance leadership** decides on cases exceeding risk appetite or requiring policy exceptions.

After implementing controls, the organization must re-evaluate likelihood and remaining consequences. **Residual risk** is the risk remaining after accounting for current measures. Accepting residual risk must align with risk appetite and acceptance thresholds, have an accountable owner, and have documented justification.

## 8. Common Analytical Mistakes

- **Calling a consequence the cause:** “data loss” is an outcome; identify the conditions and event leading to data loss.
- **Stopping at a generic label:** “human error”, “hacker”, or “weak system” fails to specify verifiable and actionable conditions.
- **Skipping the middle event:** linking a cause straight to damage leaves readers unsure what could actually happen.
- **Listing only one consequence:** a single event can simultaneously affect confidentiality, operations, finances, customers, and compliance.
- **Confusing cause with vulnerability:** a vulnerability is part of the context; causes typically include how the vulnerability came to exist, became exposed, and remained uncontrolled.
- **Blaming individuals:** focusing solely on operator behavior can mask flaws in process design, permissions, or tooling.
- **Assessing without evidence:** assumptions about causes or consequences must be clearly documented and verified, especially when risk levels are high.
- **Assuming controls completely eliminate risk:** controls can reduce likelihood or impact, yet remaining risk usually persists and requires monitoring.

## 9. Self-Check

### Question 1

An organization does not enable multi-factor authentication on administrator accounts. An attacker uses a stolen password to log in and download internal data. Classify the cause, event, and at least two consequences.

**Hint:** lack of multi-factor authentication and exposed passwords are conditions/causes; unauthorized login and data download are the event or steps within the event; data disclosure, investigation costs, and notification obligations are potential consequences.

### Question 2

Why is “careless employee” usually an incomplete cause description?

**Hint:** inspect process design, system usability, instructions, access rights, confirmation mechanisms, and ability to detect anomalous actions. Individual behavior may be one factor, but is not necessarily the root cause.

### Question 3

A cloud service provider suffers a six-hour outage. State one possible cause, the risk event, and three consequences for an enterprise using the service.

**Hint:** cause may be infrastructure failure or configuration change at the provider; event is service unavailability; consequences may include disrupted transactions, impacted revenue, and failing to meet service commitments. Verify incident data and contract terms before concluding.

### Practical Exercise

Select a critical asset or service in an organization, such as an HR system, payment gateway, or customer data repository. Write a scenario using the following template:

| Field | Content to Record |
|---|---|
| Assets and objectives | Which asset needs protection and which objective must be achieved? |
| Cause | What are the root conditions and contributing factors? |
| Risk event | What could happen? |
| Consequences | What are the direct, indirect, and cascading outcomes? |
| Evidence | What data supports or refutes the assessment? |
| Existing controls | Do controls act on the cause, event, or consequence? |
| Residual risk | After controls, what could still happen and who monitors it? |

Discuss the scenario with the asset owner and risk owner. If both parties cannot agree on causes or consequences, record the unclear points and evidence to collect. Do not turn assumptions into facts simply to finish a form.

## Key Takeaways

Cause explains why a risk event could occur; consequence explains what could happen after the event and which objectives are affected. When both sides are analyzed, an organization can choose controls at the right points, assess likelihood and impact with sound justification, assign clear responsibilities, and monitor residual risk transparently.
