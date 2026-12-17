# Identifying Risk Sources

## Lesson Objectives

After this lesson, learners can:

- Explain what a risk source is and its role in information security risk identification.
- Distinguish risk source from threat, vulnerability, risk event, consequence, and control.
- Identify internal, external, and third-party dependency-related risk sources.
- Use asset, process, objective, and scenario perspectives to identify well-grounded risk sources.
- Record risk sources as verifiable information linked to affected events and objectives.

## 1. What is a risk source?

**A risk source is an element which alone or in combination with other elements has the potential to give rise to risk.** A risk source can be a person, organization, process, system, technology, data, environmental condition, or a dependency relationship. A source can be tangible, such as servers and storage devices, or intangible, such as knowledge, reputation, access rights, and dependence on a vendor.

In information security risk governance, identifying risk sources helps answer the question: **Which internal or external elements can create uncertainty affecting the objectives of protecting information and maintaining operations?** Objectives may relate to confidentiality, integrity, availability, compliance, resilience, customer trust, or service delivery.

Examples of risk sources:

- An administrative account with broad access rights that is shared among users.
- A change approval process that does not require independent review.
- A cloud platform that serves as a single point of dependence for a critical service.
- A vendor that processes customer data while the organization lacks an appropriate monitoring mechanism.
- An equipment location exposed to flooding or prolonged power outages.
- A legacy system no longer supported with security updates by its vendor.

The examples above are elements that can enable various scenarios. They do not automatically indicate whether the risk is high or low. The risk level also depends on the event that may occur, the affected assets and objectives, likelihood, consequences, and the effectiveness of controls.

## 2. Distinguishing risk sources from related concepts

During identification, related concepts are often written on the same line and easily confused. Separate them by their role in a scenario:

| Concept | Meaning | Example in an HR system |
|---|---|---|
| Risk source | Element that has the potential to give rise to risk, alone or in combination with other elements. | Administrative account with broad permissions; authentication service provider. |
| Threat source | Actor or source capable of initiating a threat action or event. | A phisher attempting to steal credentials; ransomware. |
| Threat | Threat or event capable of causing an adverse impact. | An attacker uses stolen credentials to access the HR portal. |
| Vulnerability | Weakness that can be exploited or can worsen consequences. | Account lacks multi-factor authentication; anomalous login alerts are not monitored. |
| Risk event | Something that can occur and change the state of an objective. | The administrative account is compromised and data is accessed without authorization. |
| Consequence | Impact of the event on assets, services, or objectives. | Exposure of personal data, disruption to HR operations, and remediation costs. |
| Control | Measure that maintains or modifies risk. | Multi-factor authentication, access reviews, log monitoring, and incident response processes. |

**Risk source is broader than threat source.** An attacker is a threat source capable of initiating an action. However, risk can also originate from operational errors, technology changes, vendor dependencies, natural disasters, or lack of recovery capability. These sources are not necessarily an intentional attacking actor.

**A weakness can be a risk source in one analysis, while also being a condition that enables another source to trigger an event.** For example, a storage misconfiguration may be recorded as a risk source or condition. When analyzing a specific scenario, that configuration is a vulnerability that can be exploited by an external actor. Recording practices must remain consistent with the organization's methodology and clarify the element's role in the scenario.

An asset inventory should not be treated as a list of risk sources. Servers, data, and applications are assets that need protection; they can simultaneously become origins of risk when errors, weak configurations, failures, or inappropriate dependencies exist. Describe the element or condition that creates uncertainty rather than merely copying asset names.

## 3. Categories of risk sources in information security

Categorization helps assessors avoid omissions. One source may belong to multiple categories at the same time; the purpose of categorization is to support discovery and assignment, not to establish rigid boundaries.

### Human sources

People can create risk through intentional actions, mistakes, lack of skills, overload, or misunderstanding of responsibilities. Examples include employees sharing passwords, administrators granting overly broad permissions, departed staff whose accounts have not been revoked, or authorized insiders intentionally stealing data.

When reviewing this category, examine roles, permissions, competence, workload, backup coverage, and oversight mechanisms. Avoid attributing every issue to "user error" when the actual root cause lies in an unusable interface, unclear process, or lack of controls.

### Process and governance sources

Unclear processes, overlapping responsibilities, approvals lacking independence, uncontrolled changes, or absence of periodic reviews can all generate risk. For instance, without an access revocation process, the account of a transferred employee may retain old permissions.

Risk sources in this category are often difficult to detect through technical configuration checks alone. Assessors must examine how work is requested, approved, executed, monitored, and evidenced.

### Technology, system, and data sources

This category includes outdated software, architectures lacking redundancy, insecure configurations, unmanaged devices, unclassified data, uncontrolled integrations, or incomplete logging. For example, an unsupported legacy application may no longer receive patches for newly discovered vulnerabilities.

When recording a source, specify the version, system scope, configuration, or relevant characteristics if evidence is available. Avoid writing generic entries such as "legacy technology" before identifying which component is involved and how it creates impact.

### Third-party and supply chain sources

Organizations frequently depend on cloud service providers, data centers, payment processors, software development contractors, authentication services, or partners with data access. An incident at one party can cascade into the organization's operations.

For example, disruption at a single authentication service provider can prevent employees from signing in to multiple critical applications. A contractor holding production access without an access review mechanism can increase the risk of unauthorized access.

When assessing third-party sources, examine the services provided, data shared, access rights, processing locations, subcontractors, service-level commitments, incident notification capability, fallback options, and vendor transition feasibility.

### Physical and natural environment sources

Power outages, fire, flooding, unsuitable temperatures, hardware failures, theft, or physical connectivity disruptions can affect systems and data. A data center with backup power that places network equipment in a flood-prone area may still have a weakness in service continuity.

Evaluating this category requires examining location, facility conditions, power supply, cooling, connectivity, physical access controls, redundancy, and recovery time.

### External environment and context change sources

Regulatory changes, customer requirements, market conditions, new attack methods, geopolitical shifts, or changes in the technology ecosystem can alter the organization's exposure. For example, a new regulation may change data retention or processing requirements; a critical vulnerability in a shared library may simultaneously affect multiple applications.

This category must be reviewed periodically because risk sources can emerge or shift even when the organization makes no proactive changes to internal systems.

## 4. Process for identifying risk sources

The following steps can be applied to turn source discovery into a scoped and verifiable activity.

### Step 1: Define objectives, scope, and context

Clarify the operations, services, business units, systems, data, and timeframe under assessment. Identify the objectives to be maintained, such as protecting customer data, processing transactions accurately, or maintaining service continuity.

If the scope is too broad, the assessment team tends to produce generic lists. If the scope is too narrow, critical dependencies such as vendors, integrations, key personnel, or recovery processes may be missed.

### Step 2: Map assets, processes, and dependencies

Identify the data, applications, infrastructure, people, processes, and supporting services required to achieve the objectives. Document who owns, operates, and uses each element, where data flows, and which components depend on others.

For example, to deliver an online payment service, an organization may depend on the sales application, order database, identity service, payment gateway, Internet connectivity, and infrastructure provider. Each dependency can be a point where risk originates.

### Step 3: Identify internal and external sources

Review each source category in Section 3. Ask specific questions:

- Which individuals or roles hold critical access? Are competence and oversight mechanisms appropriate?
- Which processes can be bypassed, executed incorrectly, or lack backup personnel?
- Which systems, data stores, or configurations may be outdated, lack redundancy, or be difficult to recover?
- Which vendors process data or deliver essential services? Are there single points of dependence?
- Which physical, environmental conditions, and external changes can affect operations?

Do not look only for sources already experiencing issues. A source that has not yet caused an incident should still be recorded if it has the potential to give rise to risk in the defined context.

### Step 4: Describe how a source can lead to an event

For each source, describe at least one plausible pathway: what condition the source creates or combines with, what event may arise, and which asset or objective is affected. This helps distinguish a meaningful risk source from an unrelated observation.

Example:

> Source: the organization depends on a single identity service provider. If the provider experiences an outage, users may be unable to sign in to business systems, disrupting order processing.

In this example, the vendor and single dependence are the source; the identity service outage is the event; halted order processing is the consequence to operational objectives.

### Step 5: Collect evidence and validate

Cross-check descriptions against system diagrams, asset inventories, contracts, configurations, test results, logs, incident reports, audit records, process owner interviews, and vendor documentation. Distinguish verified facts from assumptions or observations requiring verification.

Where evidence is not yet available, a potential source may still be recorded, provided the level of uncertainty, verifier, and verification due date are clearly stated. Do not turn assumptions into confirmed facts.

### Step 6: Record, assign, and update

Enter the source into the catalog or register using the organization's template. Assign an owner or verification point of contact, record the assessment date, and link it to related assets, processes, events, and risks. Update the record when systems, vendors, personnel, processes, or context change.

## 5. Supporting methods for identifying risk sources

No single method fits every scope. Multiple techniques can be combined to increase discovery coverage:

| Method | How to use | Example output |
|---|---|---|
| Asset analysis | Start from data, systems, devices, and access rights to find conditions that can affect objectives. | Unsupported server; sensitive data broadly shared. |
| Process analysis | Trace steps for requesting, approving, executing, verifying, and closing work. | No access revocation step when employees leave. |
| Interviews and workshops | Ask asset owners, operations, security, legal, HR, and vendors about conditions that could cause disruption or loss of control. | One individual holds critical operational knowledge without a backup. |
| Scenario analysis | Posit hypothetical situations and trace backward to the sources capable of creating them. | A vendor outage leaves the service unable to authenticate users. |
| Incident and near-miss review | Identify causes, contributing conditions, and recurring signals in past incidents. | Permission misconfiguration previously exposed internal files publicly. |
| Technical assessment and audit | Use outputs from configuration reviews, vulnerability scans, testing, audits, and monitoring. | Unpatched devices or logs not retained for the required period. |
| Third-party analysis | Review contracts, services, access rights, subcontractors, and substitutability. | A critical service depends on a single vendor. |

Threat intelligence and vulnerability advisories can help identify new sources or conditions. However, not every advisory should be copied into the risk register. Determine whether the organization uses the affected component, whether exposure to the scenario exists, and which objectives could be affected.

## 6. Consolidated example: cloud service dependency

An enterprise hosts its order management application on a cloud platform. The service is supplied by a single provider. The operations team holds administrative access, but the organization has not rehearsed failing over to an alternative environment and has not fully tested independent backups.

| Element | Identified content |
|---|---|
| Objectives | Maintain the ability to receive and process orders; protect customer and order data. |
| Assets/processes | Order management application, database, backups, and transaction processing workflow. |
| Risk sources | Dependence on a single cloud provider; limited capability to switch to an alternative environment; administrative privileges concentrated in a small operations team. |
| Plausible events | Provider outage; administrative account compromise; configuration error rendering the application or data inaccessible. |
| Weaknesses/contributing conditions | Failover not rehearsed; independent backups not tested; insufficient backup personnel with operational capability. |
| Consequences | Orders cannot be received or processed; data may not be recovered in time; financial costs and customer impact. |

The example shows that one source can relate to multiple events. Provider dependence can lead to service disruption; concentrated administrative privileges can amplify impact if an account is compromised; limited recovery capability can prolong consequences. Therefore, document each source clearly and link it to appropriate scenarios rather than merging everything into a single "cloud risk" item.

## 7. Recording risk sources in a register

The template below is a reference structure. Organizations may adapt it to their current governance methodology and tools.

| Field | Information to record |
|---|---|
| Source ID | Unique identifier for reference. |
| Source name and description | Specific description of the element with potential to give rise to risk. |
| Source category | Human, process, technology, data, third-party, environmental, or external. |
| Related scope | Affected business units, systems, assets, processes, or services. |
| Owner / point of contact | Person or department responsible for managing the source or verifying information. |
| Related events | One or more events that may arise from the source. |
| Existing conditions and controls | Weaknesses, contributing factors, and measures currently applied. |
| Evidence and assumptions | Documents, configurations, logs, interview outputs, or unverified items. |
| Assessment / update date | Most recent date the information was confirmed. |

Brief recording example:

| Field | Illustrative value |
|---|---|
| Source ID | SRC-CLD-01 |
| Name and description | Dependence on a single cloud provider to operate the order application. |
| Source category | Third-party and technology. |
| Related scope | Order application and transaction database. |
| Owner / point of contact | Service operations department. |
| Related events | Provider outage; administrative account compromise. |
| Conditions and controls | Failover not rehearsed; backups exist but independent recovery has not been tested. |
| Evidence and assumptions | Service contract, architecture diagram; recovery capability needs verification via drill. |
| Assessment / update date | Record actual date at time of assessment. |

One source can link to multiple risks, and one risk can arise from multiple combined sources. Maintaining these links helps the organization see how a change in a given source may affect related scenarios and decisions.

## 8. Common mistakes when identifying risk sources

- **Using generic names:** "hackers," "systems," "people," or "vendors" do not describe a specific element. Specify the relevant role, service, privilege, condition, or dependency.
- **Looking only for external sources:** the organization may overlook internal processes, access rights, staff capability, configurations, and internal changes.
- **Checking only technology:** many risks originate from unclear responsibilities, uncontrolled approvals, subcontractors, or unverified recovery capabilities.
- **Confusing assets with sources:** a server or database name does not explain what can generate risk. Describe the flaw, condition, dependency, or change associated with that asset.
- **Confusing sources with events and consequences:** "service outage" is an event; "revenue loss" is a consequence. Identify which source can lead to the event.
- **Recording assumptions as facts:** if evidence is lacking, mark the information as an assumption and assign someone to verify it.
- **Failing to update:** risk sources change when the organization deploys new systems, changes vendors, changes personnel, expands services, or faces new external conditions.

A risk source inventory should be specific enough to support analysis and assignment, yet flexible enough to update as context changes. There is no need to list every imaginable possibility; prioritize sources with a clear connection to the scope and objectives under assessment.

## 9. Practice exercise

A hospital uses an electronic medical record system operated by an external vendor. Medical staff access the system through personal accounts. Some departments use shared computers; access rights are granted upon request via email. The system is backed up daily, yet the hospital has not conducted a recovery drill over the past year. The vendor also uses another provider to send notifications and authentication codes.

**Tasks:**

1. Identify at least five risk sources across different categories.
2. For each source, state the related asset, process, or objective.
3. Indicate at least one event that may arise from each source.
4. Distinguish risk source, weakness, event, and consequence in one scenario.
5. State the evidence to collect in order to verify two sources that the assessment team considers critical.

**Analysis hints:**

- Third-party sources: the vendor operating the system and the provider responsible for sending authentication codes; disruption or supply chain incidents may arise.
- Human and process sources: shared computers, email-based access provisioning, and potential session sharing; verify how requesters are authenticated and how access is revoked.
- Recovery capability source: no recovery drill conducted; verify whether backups are usable and check actual recovery time.
- Related objectives include confidentiality of medical records, integrity of treatment information, and availability when needed for patient care.
- Evidence may include contracts and subcontractor lists, permission configurations, access logs, access provisioning procedures, backup test results, and drill records.

## Key Takeaways

- A risk source is an element that has the potential to give rise to risk, alone or in combination with other elements.
- Risk sources can stem from people, processes, technology, data, third parties, physical environments, and external context.
- Source identification must begin with objectives and scope, then examine assets, processes, dependencies, plausible events, and consequences.
- Distinguish sources, threats, vulnerabilities, events, consequences, and controls so scenarios are described clearly.
- Record sources together with owners, scope, evidence, assumptions, and update dates to support subsequent risk assessment and treatment steps.

Identifying risk sources provides input for scenario analysis, likelihood and impact estimation, response option selection, responsibility assignment, and residual risk monitoring in an information security risk governance program.
