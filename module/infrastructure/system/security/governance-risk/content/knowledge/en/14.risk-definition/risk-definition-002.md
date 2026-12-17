# Risk Source and Risk Event

In information security risk governance, naming a risk usually starts with two questions: **What could give rise to a risk?** and **What could happen?** The first question helps identify the *risk source*; the second helps determine the *risk event*. These two concepts are closely related but not synonymous. Conflating them leads organizations to log overly generic risks, making it difficult to pinpoint causes, consequences, and appropriate treatments.

This lesson explains how to distinguish a risk source from a risk event, how to connect them into an analyzable scenario, and how to record evidence to support governance decisions.

## 1. What Is a Risk Source?

A **risk source** is an element or combination of elements that has the potential to give rise to risk. A risk source may reside inside or outside the organization; it can be people, processes, technology, vendors, the physical environment, or legal and market conditions.

A risk source does not necessarily cause immediate harm on its own. It creates the condition or potential for an event to occur. For instance, an administrator account using a weak password is a condition that increases the likelihood of unauthorized access. That account does not automatically mean the system has been breached; an intrusion event occurs only if specific actions and developments lead to loss of control over the account.

Risk sources can be categorized from several perspectives:

| Perspective | Risk Source Category | Examples |
|---|---|---|
| Origin | Internal / external | Internal staff; external attackers; service providers |
| Nature | People / process / technology / physical / environmental | Operational errors; weak approval workflows; faulty hardware; power outage; flooding |
| Intent | Intentional / unintentional / no active agent | Targeted attack; sending a file to the wrong recipient; component failure due to wear |
| Dependency level | Direct / indirect | Data storage server; shared identity service; network transit provider |
| Controllability | Controllable / difficult or impossible to control directly | Internal configurations; widespread provider outage; natural disasters |

These categories support systematic reviews. They are not mutually exclusive buckets: a single risk source can belong to multiple categories. For example, a cloud platform provider is an external source, belongs to the technology category, and is also a critical organizational dependency.

When identifying a risk source, describe it specifically enough for readers to understand where the source lies and why it can create risk. “People” is too broad; “support staff authorized to reset passwords without independent identity verification of the requester” is more useful because it describes a verifiable condition.

## 2. What Is a Risk Event?

A **risk event** is an occurrence or change in circumstances that can produce one or more consequences for objectives. In information security risk governance, an event is typically described as a concrete occurrence such as an account being compromised, data being sent externally by mistake, a service becoming unavailable, or a backup failing to restore when needed.

An event should indicate what could happen, to which object or process, and under what circumstances. “Loss of information security” is not a sufficiently clear event description. “An attacker uses stolen credentials to gain unauthorized access to the customer data repository” specifies the action, the affected target, and the scope to examine.

One event can lead to multiple consequences. For example, an administrator account compromise can lead to data exposure, configuration tampering, service disruption, or loss of control over other accounts. Conversely, the same type of consequence such as service disruption can stem from different events: hardware failure, denial-of-service attack, misconfiguration, or loss of provider connectivity.

When describing an event, use neutral and verifiable phrasing. Do not embed severity conclusions into the event name before analyzing consequences. “Severe leak of all data” both assumes the scope and merges the event with impact assessment. “A file containing customer data is shared with unauthorized recipients” is a description that can be analyzed further.

## 3. Distinguishing Risk Source, Event, Cause, and Consequence

In risk registers, closely related concepts are often used interchangeably. Separating them avoids missing links in the scenario.

| Concept | Question to Answer | Example in an Account Compromise Situation |
|---|---|---|
| Risk source | What element has the potential to give rise to risk? | External threat actor capable of sending phishing emails |
| Threat | What actor or condition could cause an unwanted impact? | Attacker runs a phishing campaign to harvest credentials |
| Vulnerability | What condition can be exploited or makes an incident easier to occur? | Users lack training to recognize fake login pages; accounts lack multi-factor authentication |
| Risk event | What could happen? | An employee account is compromised and used to access the system |
| Consequence | What outcome does the event lead to? | Data is viewed, copied, or altered without authorization |
| Impact | How does the consequence affect objectives? | Breach of security commitments, response costs incurred, and loss of customer trust |

A risk source can include threat actors, internal conditions, or external dependencies. Threats and vulnerabilities often help explain the path from source to event: a threat may exploit a vulnerability within a specific context. However, one should not assume every risk source is an attacker. Natural disasters, equipment failures, operational mistakes, and vendor outages can also give rise to risk.

Consequence is the outcome of the event; impact describes how that consequence affects the organization's objectives. The same technical event can produce different impacts depending on the data, service, timing, contractual obligations, and the organization's resilience. Therefore, risk cannot be assessed solely from the name of a source or event.

## 4. Connecting Risk Source and Event into a Scenario

A risk scenario can be expressed as a chain:

```text
Risk source
    ↓ acts within a context, potentially via a vulnerability
Risk event
    ↓ produces
Consequence
    ↓ affects
Organizational objectives
```

This chain does not imply every situation unfolds along a simple straight line. An event may require multiple combined sources; one source can lead to multiple events; and one event can produce multiple consequences. The purpose of the diagram is to help analysts trace causal relationships rather than merely listing disconnected keywords.

The following sentence template can be used to record a scenario:

> Due to **[risk source]**, under the condition of **[relevant context or vulnerability]**, **[risk event]** may occur, leading to **[consequence]** and affecting **[objective]**.

Example:

> Due to an external actor conducting a login phishing campaign, while some employee accounts lack multi-factor authentication, an account may be compromised and used to access the customer data repository. This event may expose data, trigger notification obligations, and affect security commitments to customers.

The scenario above separates four layers of information:

1. Source: an external actor capable of running a phishing campaign.
2. Context/vulnerability: accounts have not enabled multi-factor authentication.
3. Event: an account is compromised and used to access the data repository.
4. Consequences and affected objectives: data exposure, compliance obligations, and security commitments impacted.

Once the scenario is established, the organization has a basis to analyze likelihood, severity of consequences, risk level, and treatment options. Measures such as enabling multi-factor authentication, phishing email filtering, user training, restricting access permissions, and login monitoring act on different links in the chain. Selecting measures must be based on assessment and acceptable risk levels, not merely on whether a risk source exists.

## 5. Analysis Example in an Enterprise Environment

Suppose an enterprise uses a cloud service to store customer records. Operations staff have permissions to modify folder sharing configurations.

| Component | Description |
|---|---|
| Assets and objectives | Customer records; objectives of confidentiality, compliance, and maintaining trust |
| Risk source | Operations staff; configuration change process lacking independent review; external storage platform |
| Context/vulnerability | Broad sharing permissions; configuration changes not checked automatically; logs not alerted promptly |
| Risk event | Folder containing customer records is switched to a mode allowing unauthorized access |
| Potential consequences | External parties view or download records; data is disseminated; enterprise must investigate and handle an incident |
| Affected objectives | Data confidentiality, contractual obligations, compliance, and reputation |

In this example, “operations staff” does not automatically mean someone at fault; the risk source is recorded to understand the role and conditions that could lead to the event. The specific cause could be an accidental click, unclear instructions, overly broad privileges, or a misleading interface. Verification through change logs, configurations, approval workflows, and interviews with involved personnel is needed before drawing conclusions.

The enterprise can reduce likelihood by applying the principle of least privilege, requiring dual approval for sensitive changes, and running automated configuration checks. It can reduce time to detect through alerts when sharing permissions change, and limit consequences through encryption, data classification, and access revocation procedures. These measures must be tied to specific scenarios and objectives to evaluate effectiveness.

## 6. How to Identify and Record in a Risk Register

When working with a process, system, or asset, an analyst can follow these steps:

1. **Define objectives and scope.** Clarify the system, data, service, or activity under review; identify confidentiality, availability, integrity, compliance, and related commitment requirements.
2. **List risk sources.** Examine people, processes, technology, vendors, locations, environment, and dependencies. Use information from system diagrams, asset inventories, contracts, procedures, and incident records.
3. **Describe potential events.** Write the event as a concrete occurrence with an object and scope. Avoid overly broad labels such as “cyber risk”, “human error”, or “data loss”.
4. **Clarify the pathway.** Identify the context, vulnerabilities, threats, or conditions enabling the source to lead to the event. Document assumptions and gaps lacking evidence.
5. **Identify consequences and affected objectives.** Consider data, customers, operations, legal obligations, finances, and reputation. A single event may have multiple consequences.
6. **Check completeness.** Ask whether someone else can understand the source, event, and consequence without verbal explanation. Check whether causes are being confused with events or events with impacts.
7. **Record evidence and owner.** Save information sources, review date, verifier, related assets or processes, and the person accountable for monitoring the risk.

A minimal record can use the following structure:

| Field | Content to Record |
|---|---|
| Risk ID and title | Stable identifier; short, clear name |
| Scope/asset | Related system, data, process, or service |
| Risk source | Element or combination of elements capable of giving rise to risk |
| Risk event | Concrete occurrence that could happen |
| Context and vulnerabilities | Related conditions, vulnerabilities, or dependencies |
| Consequences and objectives | Outcomes that could arise and objectives affected |
| Evidence/assumptions | Logs, configurations, contracts, past incidents, interviews, or assumptions needing verification |
| Owner and review date | Person accountable for tracking; date of last update |

A risk register may also include fields for likelihood, impact severity, inherent risk level, controls, residual risk, and acceptance decisions. These fields should be populated during the corresponding analysis and evaluation steps. Recording the source and event clearly from the start gives subsequent steps a consistent foundation.

## 7. Common Mistakes

- **Naming the source as if it were the event:** “employee”, “vendor”, or “hacker” does not indicate what could happen. Describe the specific event the source could help bring about.
- **Naming a vulnerability as if it were a complete risk:** “lack of multi-factor authentication” is a weakness or control condition. The potential event and its consequences for objectives must be identified.
- **Merging the event with the consequence:** “reputational loss” is usually an impact or consequence; look for the preceding event, such as customer data being exposed publicly without authorization.
- **Focusing only on intentional attacks:** Operational errors, software bugs, power outages, natural disasters, and vendor dependencies can also create risk events.
- **Writing events too vaguely:** “system suffers an outage” is insufficient to determine scope, detection capability, or response measures. Specify which service, what type of disruption, and under what conditions.
- **Asserting causes without evidence:** Distinguish verified facts from assumptions. Do not blame individuals simply because their role appears in the source description.
- **Assuming one source produces only one event:** A single vendor can cause service disruption, data loss, or data exposure across different scenarios. Separate events if they have distinct consequences or treatments.

## 8. Self-Check Exercise

A company allows employees to access the HR system remotely. Some laptops have not received security patches. The company receives an alert about a remotely exploitable vulnerability. Identify the risk source, risk event, vulnerability, consequences, and objectives that could be affected.

**Suggested answer:**

- Risk sources may include external actors capable of exploiting the vulnerability and the unpatched laptops within scope.
- Vulnerability is the unpatched software on the laptops; actual versions and exposure levels need to be verified.
- The event could be a laptop being exploited remotely, then compromised or used as an access point into the HR system.
- Consequences may include unauthorized access, copying or modification of HR data, and disruption of HR processing operations.
- Affected objectives may include data confidentiality and integrity, system availability, data protection obligations, and employee trust.

One should not conclude an incident will definitely occur merely because of a vulnerability alert. Verify whether systems run the affected version, whether devices are reachable from external networks, what existing protections are active, and whether signs of exploitation have appeared. Such evidence supports assessing likelihood and choosing treatments.

## 9. Key Takeaways for Practice

A risk source answers **what element could give rise to risk**; a risk event answers **what could happen**. To turn these two pieces of information into a manageable record, link them with context or vulnerabilities, consequences, and affected objectives. The more concrete the description, the stronger the basis for verifying evidence, assigning an owner, assessing risk levels, and selecting response measures.
