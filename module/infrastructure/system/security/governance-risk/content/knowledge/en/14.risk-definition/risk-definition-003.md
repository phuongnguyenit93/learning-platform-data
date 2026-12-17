# Threat, Vulnerability, and Risk

## Lesson Objectives

After this lesson, learners will be able to:

- Explain threat, vulnerability, and risk in information security.
- Distinguish the three concepts and describe their relationship using a concrete scenario.
- Write a risk statement that includes assets, threats, vulnerabilities, and impacts.
- Explain why the presence of a threat or vulnerability alone is insufficient to determine a risk level.

## 1. Three Foundational Concepts

In information security risk governance, threat, vulnerability, and risk frequently appear together yet represent three distinct ideas. Distinguishing them properly helps an organization determine what could happen, what conditions make it possible, and what consequences could affect objectives.

### Threat

**A threat is a source or event with the potential to cause adverse impact on an organization's assets, systems, operations, or objectives.** Threats can originate from people, processes, technology, or the natural environment.

Common forms of threats include:

- **Intentional:** an attacker sending phishing emails to steal credentials, an employee deliberately leaking data, or a competitor attempting to disrupt services.
- **Unintentional:** an employee sending a file with customer data to the wrong recipient, an administrator misconfiguring access permissions, or a user losing a device.
- **Environmental and technical incidents:** fire, flooding, power outage, hardware failure, or network link disruption.

It is necessary to distinguish a **threat actor** from a **threat event**. An actor is the entity or source capable of generating an event, such as a phisher or a heavy rainstorm. An event is what could occur, such as an account compromise or a flooded server room. In risk assessment, describing the event is generally more useful than merely naming a generic actor.

For example, “hackers” only describes a threat source, whereas “an attacker uses stolen credentials to gain unauthorized access to the HR portal” is a concrete event that can be analyzed.

### Vulnerability

**A vulnerability is a weakness in an asset, technology, people, process, or control that a threat can exploit or that makes the impact more severe.** Weaknesses can appear across multiple layers:

- **Technology:** unpatched software, publicly exposed storage configurations, weak passwords, or missing proper authentication mechanisms.
- **People:** lack of phishing awareness, sharing credentials, or failing to follow data handling procedures.
- **Process:** no change approval step, access permissions never reviewed, or backups never tested.
- **Control and governance:** no assigned owner, lack of log monitoring, or no incident response procedure.

A vulnerability does not have to be a software bug. For example, sensitive data stored in a system with proper access permissions where employees can bulk-download records without monitoring is also a control vulnerability.

### Risk

**Risk is the effect of uncertainty on objectives.** In information security, risk is commonly interpreted as the likelihood that a threat scenario occurs and causes consequences for confidentiality, integrity, availability, or business objectives.

A risk must connect to what the organization wants to protect or maintain. For example:

- Customer data exposure can affect confidentiality, legal obligations, and customer trust.
- Unauthorized alteration of order data can affect integrity and the accuracy of delivery operations.
- Payment service downtime can affect availability, revenue, and user experience.

Risk is not simply a vulnerability, an attack, or an incident that already happened. Risk describes the uncertainty surrounding a scenario and the potential impact of that scenario on objectives.

## 2. How Do Threat, Vulnerability, and Risk Relate?

A common way to visualize the relationship is: an organization has assets and objectives to protect; a threat may generate an event; a vulnerability enables the event to occur or worsens its consequences; the event can cause impact and form a risk.

```mermaid
flowchart TD
    A[ Assets and objectives to protect ] --> B[ Threat scenario ]
    C[ Threat: threat source or event ] --> B
    D[ Vulnerability: exploited weakness ] --> B
    B --> E[ Potential incident ]
    E --> F[ Consequences for objectives ]
    F --> G[ Risk: risk level to assess and treat ]
```

The diagram illustrates a common analytical approach, not a rigid formula for every case. Harmful events can stem from operational errors, natural disasters, or third-party dependencies; a weakness may lie in a process or resilience capability rather than a directly exploitable technical bug.

Three corresponding questions can be kept in mind:

| Concept | Question to Answer | Example |
|---|---|---|
| Threat | What or who could cause an adverse event? | A phisher sends spoofed emails to steal passwords. |
| Vulnerability | What weakness makes the event easier to occur or causes greater damage? | Employees have not been trained to recognize phishing emails and accounts lack multi-factor authentication. |
| Risk | How could that scenario affect objectives, with what likelihood and consequences? | Compromised accounts could expose HR records, causing confidentiality and compliance damage. |

## 3. Example: Compromised HR Portal Account

An organization uses an HR portal to manage employee records, salary details, and personal documents. The organization's objective is that only authorized personnel access the data and the service remains available for HR operations.

| Component | Analysis in the Example |
|---|---|
| Asset | Employee records and the HR portal. |
| Objective | Maintain data confidentiality and preserve authorized access. |
| Threat | Attacker sends emails impersonating the support team to trick employees into providing credentials. |
| Vulnerability | Some employees do not recognize phishing emails; accounts lack multi-factor authentication; anomalous login alerts are not monitored. |
| Event | Attacker uses harvested credentials to access an employee account. |
| Impact | Personal records may be viewed or downloaded without authorization; the organization must investigate, notify, and remediate consequences. |
| Risk | There is a likelihood that HR data is exposed due to account compromise, affecting confidentiality, compliance, and employee trust. |

In this example:

- “Phishing email” is the threat method or threat event.
- “Lack of multi-factor authentication” and “limited ability to spot phishing emails” are vulnerabilities.
- “HR data could be accessed without authorization, impacting confidentiality and compliance” is the risk content.

Writing only “phishing” in a risk register does not tell readers which asset is affected, which weaknesses are involved, or what the consequences are for the organization. Writing only “no MFA” reveals a weakness without showing which threat could exploit it or what the expected impact would be.

## 4. Why Threat, Vulnerability, and Risk Cannot Be Equated

**Having a threat does not mean risk is always high.** A public Internet-facing service may routinely experience scanning activity, yet if it is securely configured, patched promptly, well monitored, and resilient, the likelihood of a serious incident can be significantly reduced. The threat still exists; controls alter the likelihood or impact.

**Having a vulnerability does not mean an incident is guaranteed to occur.** A server running unpatched software is a weakness. Risk level also depends on server reachability, relevant threats, exploitability, processed data, and other control layers. However, having no recorded attack does not prove a weakness is safe.

**An incident having occurred does not mean the entire risk has disappeared.** After handling a compromised account, the organization still needs to examine the likelihood of recurrence, other accounts sharing the same weakness, and lingering impacts. Incidents provide evidence to update the risk assessment.

**A single control can act on multiple parts of a scenario.** Multi-factor authentication can reduce the likelihood of attackers using leaked passwords. Monitoring and alerting help detect anomalous access earlier. Tested backups help reduce impact when data is destroyed. Therefore, risk assessments should consider preventive, detective, and corrective controls together.

## 5. How to Write a Clear Risk Statement

A useful risk statement should tell readers what scenario could occur and why it matters. The following structure can be used:

> Because **[threat or threat event]** can exploit **[vulnerability or weak condition]** affecting **[asset/process]**, **[consequence]** may occur, impacting **[objective]**.

Example:

> Because an attacker can use stolen credentials while administrator accounts lack multi-factor authentication, the HR management system may be accessed without authorization, exposing personal data and impacting the organization's data protection obligations.

When writing, check four points:

1. **Threat or event:** describe what could occur concretely enough for analysis.
2. **Vulnerability or condition:** state weaknesses relevant to the scenario, based on evidence or clearly noted assumptions.
3. **Asset and objective:** identify the affected system, data, process, or service.
4. **Consequence:** describe potential impacts such as downtime, data loss, remediation costs, breached obligations, or reputational harm.

Avoid overly generic statements like “risk of being hacked” or “system has vulnerabilities”. Such sentences do not define the scenario or impact, making it difficult to assess, assign accountability, or choose treatments.

## 6. From Scenario to Risk Level

After describing the scenario, organizations typically estimate at least two factors:

- **Likelihood:** how often or how plausibly the scenario could occur within the context under consideration. Assessment can rely on incident history, exposure level, threat capability, prevalence of attack methods, and control effectiveness.
- **Impact:** if the scenario occurs, how severe the consequences are for objectives. Effects on confidentiality, integrity, availability, finances, legal obligations, operations, customers, and reputation must be examined.

Some organizations use qualitative matrices or scoring scales to support comparison. For example, likelihood and impact may be scored from 1 to 5; multiplying the two scores yields an indicator for prioritization. This is a governance convention, not an absolute measurement or universal formula. Criteria for each level must be clearly defined and applied consistently.

Distinguish between:

- **Inherent risk:** risk level before accounting for the effect of existing controls.
- **Residual risk:** risk level after accounting for actual controls in place.

For example, before deploying multi-factor authentication and login monitoring, an account compromise scenario may be rated high likelihood. After deployment, testing, and confirming effective operation, likelihood may drop. Residual risk must still be monitored because passwords can continue to leak, devices can be compromised, or account recovery procedures may have weaknesses.

Risk assessments must specify scope, timing, information sources, assumptions, and confidence levels. When context, threats, vulnerabilities, or control effectiveness change, assessment results must also be reviewed.

## 7. Applied Exercise

An enterprise stores data backups on a device regularly connected to the internal network. Primary servers could have data encrypted by malware. Recovery has not been drilled periodically, and the organization lacks offline or immutable backups.

**Tasks:**

1. Identify the assets and objectives to protect.
2. Name at least one threat or threat event.
3. Point out relevant vulnerabilities or weak conditions.
4. Write a risk statement using the structure in Section 5.
5. Propose one measure that reduces likelihood and one measure that reduces impact.

**Analysis suggestions:**

- Assets may include business data, servers, and backups; the objective is ensuring availability and recoverability.
- Threat is ransomware or a malware distribution actor.
- Vulnerabilities include always-connected backups that can be encrypted alongside primary systems, and an untested recovery procedure.
- The risk statement should specify that data may not be recoverable in time, disrupting operations and incurring remediation costs.
- Measures reducing likelihood may include patching, restricting privileges, network segmentation, and endpoint monitoring. Measures reducing impact may include offline or immutable backups, recovery testing, and business continuity plans.

## Key Takeaways

- **Threat** indicates what source or event could cause harm.
- **Vulnerability** indicates what weakness or condition makes the scenario easier to occur or worsens consequences.
- **Risk** indicates the uncertainty of the scenario and its potential impact on objectives.
- A meaningful risk assessment must describe the scenario, assets, likelihood, impact, and relevant controls.
- Controls can reduce likelihood, reduce impact, or both; residual risk must be monitored and accepted by an appropriately authorized person.

These concepts form the foundation for subsequent steps in risk governance: asset identification, defining context and risk appetite, assessing scenarios, selecting response options, assigning accountability, and retaining evidence to track decisions.
