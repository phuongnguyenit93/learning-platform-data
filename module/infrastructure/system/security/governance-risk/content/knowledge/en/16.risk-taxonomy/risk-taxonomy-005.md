# Cybersecurity risk

Cybersecurity risk can emerge when an account is compromised, data is exposed, software is exploited, a service is disrupted, or a vendor introduces a vulnerability into the supply chain. Such events can affect business objectives, legal obligations, customer interests, and the organization's operating capability. When each department describes risks differently, leadership struggles to compare priorities, recognize risks sharing a root cause, or make sound investment decisions.

A **cybersecurity risk taxonomy** is a structured classification system for describing and grouping cybersecurity risks across consistent information dimensions. The taxonomy establishes a common language among business units, technology, information security, risk management, and audit. It helps the organization identify risk categories, compare scenarios, aggregate trends, and pinpoint areas of concentrated exposure.

In the **SECURITY_GOVERNANCE_RISK** module, a taxonomy supports asset identification, scenario development, likelihood and impact assessment, owner assignment, treatment selection, and residual risk tracking. A taxonomy is valuable only when tied to governance objectives and decisions; a long list of terms that does not aid analysis or action will not improve risk management.

## 1. What is cybersecurity risk?

**Cybersecurity risk** is risk arising from using, operating, connecting, or depending on digital systems, networks, software, data, and related technologies, where a potential event could impact organizational objectives. Effects may relate to confidentiality, integrity, and availability of information, as well as operations, finance, legal, privacy, human safety, customers, and reputation.

Cybersecurity risk is not solely “the danger of being hacked”. Incidents can stem from external actors, insiders, human errors, misconfigurations, vendors, hardware failures, or natural disasters. A seemingly minor technical change can also create major risk if it affects critical services or sensitive data.

Several concepts should be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Threat | Actor or event capable of causing harm | Attacker, malware, human error, power outage |
| Vulnerability | Condition that can be exploited or increases incident likelihood | Unpatched software, overly broad privileges, approval process missing verification |
| Risk event | What could happen and affect objectives | Admin account takeover, unauthorized data export, service outage |
| Impact | Consequence if the event occurs | Data loss, payment disruption, breach of notification obligations |
| Risk | Effect of uncertainty on objectives, considered in context and with controls | Likelihood of account takeover combined with potential resulting damage |
| Control | Measure that modifies likelihood or impact | MFA, least privilege, backups, monitoring, and response |

An isolated threat or vulnerability is not yet a complete risk description. It must be connected to assets, potential events, and consequences to objectives.

## 2. What is a risk taxonomy used for?

A taxonomy creates a shared structure for organizations to record and analyze risks consistently. It supports many governance activities:

- **Systematic identification:** prompts assessors to examine diverse risk sources rather than focusing exclusively on cyberattacks or technical vulnerabilities.
- **Common language:** teams describe similar risk types using unified terminology and definitions.
- **Comparison and prioritization:** aggregates scenarios sharing similar traits to identify groups needing investment or priority handling.
- **Concentration risk identification:** detects multiple systems sharing reliance on one vendor, one identity service, or one control set.
- **Accountability assignment:** connects risk categories with appropriate asset owners, risk owners, and control functions.
- **Leadership reporting:** summarizes trends by asset type, threat source, event, impact, or control domain.
- **Audit support:** helps define scope, select samples, and evaluate coverage of the risk management program.
- **Change tracking:** flags risk categories increasing as technology, business models, threat landscapes, or supply chains evolve.

A taxonomy does not assess likelihood, impact, or risk levels by itself. It provides structure for storing and analyzing data; assessment still requires criteria, evidence, expert judgment, and decisions by authorized personnel.

## 3. Principles of taxonomy design

A taxonomy must be clear enough for consistent use yet flexible enough to reflect changing environments. When designing or selecting a taxonomy, organizations should apply these principles:

1. **Tied to governance goals:** every category must help answer a practical question, such as where risk concentrates, who owns it, or what control is needed.
2. **Clear definitions:** category names must come with descriptions, inclusion scopes, exclusions, and examples.
3. **Multi-dimensional classification:** do not force a complex scenario into one label when it simultaneously involves assets, threat sources, events, and impacts.
4. **Avoid unnecessary overlap:** categories within a dimension need boundaries clear enough for two assessors to classify similarly.
5. **Appropriate granularity:** high-level categories support reporting; lower-level categories support analysis and action. Avoid excessive labels that make selection hard for users.
6. **Stable yet extensible:** taxonomy changes require version governance and a way to map historical data into the new structure.
7. **Separate classification from severity:** risk type and severity rating are two distinct attributes. A risk category is never inherently high or low.
8. **Traceable:** each classification must link to scenarios, assets, evidence, owners, and decisions.
9. **Context-appropriate:** the taxonomy must reflect the organization's industry, operating model, scale, obligations, and risk appetite.

Taxonomies often use hierarchical structures, yet one should not assume every risk fits strictly under a single branch. Use one primary category for aggregation and multiple secondary tags across different dimensions.

## 4. Multi-dimensional classification structure

A pragmatic taxonomy can organize risks across multiple dimensions. These dimensions describe distinct facets of the same scenario and should not be flattened into a single list.

| Classification dimension | Question | Example labels |
|---|---|---|
| Objective or impact | What could be affected? | Confidentiality, integrity, availability, financial, legal, privacy, reputation |
| Asset or activity | Which asset, process, or service bears the risk? | Customer data, identities, applications, networks, payments, OT/IoT |
| Threat source | Where or from whom does the event originate? | Cybercriminals, insiders, vendors, unintentional error, environmental |
| Event or method | What could happen? | Account takeover, vulnerability exploitation, data encryption, leakage, denial of service |
| Weakness or condition | What allows the event to occur or spread? | Unpatched, weak auth, broad permissions, poor segmentation, missing backups |
| Exposure surface or channel | Through what path could the event occur? | Email, VPN, API, web app, endpoints, cloud, supply chain |
| Control domain | Which protective capability is involved? | IAM, data protection, app security, monitoring, response, recovery |
| Scope and accountability | Who owns or is affected by it? | Business unit, technology team, vendor, geographic region |

For example, the scenario “vendor support account compromised and customer data exported without authorization” can be simultaneously classified as third-party risk, identity and access risk, account takeover event, remote-access exposure, and impact on confidentiality and privacy. Having multiple tags does not mean these are separate independent risks; they represent multiple views of the same scenario.

## 5. Common cybersecurity risk categories

Organizations can construct top-level groupings based on the risk domains below. This catalog is a starting point and must be adapted to context.

### 5.1. Governance and strategy risk

This category relates to direction, accountability, resources, and information security oversight mechanisms.

Examples:

- Security strategy fails to keep pace with business model changes.
- Risk owners or asset owners are not clearly defined.
- Risk appetite has not been translated into decision criteria and thresholds.
- Security exceptions lack expiration dates or escalation.
- Budget is insufficient to sustain deployed controls.
- Inadequate risk reporting causes leadership to misjudge exposure levels.

This category typically requires participation from leadership, risk management, information security, and internal audit.

### 5.2. Identity and access control risk

This category arises when identities are not properly verified, privileges exceed needs, or access activity goes uncontrolled.

Examples:

- Exposed passwords or account takeovers.
- Shared accounts eroding individual accountability.
- Overly broad or unreviewed privileged permissions.
- Accounts not revoked when staff depart or vendor contracts end.
- Ownerless service accounts or insecurely stored secrets.
- Account recovery workflows abused to bypass authentication.

Relevant controls include identity management, MFA, least privilege, segregation of duties, privileged access management, access reviews, and login monitoring.

### 5.3. Data and privacy risk

This category relates to collecting, storing, processing, sharing, transmitting, and disposing of data.

Examples:

- Unauthorized access to or export of sensitive data.
- Data corruption or loss of integrity.
- Inadequate encryption or key management.
- Data retained longer than needed or improperly disposed of.
- Data sent to wrong recipients or shared via unapproved channels.
- Personal data processed beyond intended purposes or lacking proper controls.

This category must examine data classification, ownership, data flows, access rights, encryption, retention, backups, and legal obligations.

### 5.4. Infrastructure, network, and device risk

This category encompasses servers, networks, endpoints, data centers, and supporting infrastructure components.

Examples:

- Unsupported devices or operating systems.
- Critical vulnerabilities left unpatched past deadlines.
- Misconfigurations exposing management interfaces or data.
- Inadequate network segmentation enabling lateral spread.
- Endpoints infected with malware or stolen.
- Power loss, hardware failure, or connectivity outages disrupting services.

This category must connect outputs from asset, configuration, vulnerability, patch, monitoring, redundancy, and recovery management.

### 5.5. Application and software development risk

Risks can emerge across application design, development, testing, deployment, and maintenance.

Examples:

- Authentication or authorization flaws allowing users to access out-of-scope data.
- API vulnerabilities exposing or altering data.
- Vulnerable libraries or third-party dependencies.
- Secrets or keys embedded in source code.
- Release pipelines lacking security checks or approvals.
- Inadequate separation between development and production environments.

Controls may include SDLC security requirements, code reviews, testing, dependency management, secrets management, and change controls.

### 5.6. Cloud and digital service risk

This category relates to configurations, permissions, data, and dependencies in cloud infrastructure, SaaS, platforms, and digital services.

Examples:

- Storage buckets or databases configured for public access.
- Overly broad or unmonitored cloud administrative permissions.
- Exposed service access keys and tokens.
- Misunderstanding the shared responsibility split between customer and provider.
- Shared services or availability zones suffering outages affecting multiple systems.
- Inability to export data or switch providers when required.

Classification must distinguish organizational responsibilities, vendor responsibilities, and shared control boundaries.

### 5.7. Third-party and supply chain risk

This category arises from vendors, partners, software, outsourced services, or components integrated into products.

Examples:

- A vendor is compromised and serves as an intrusion path into organizational systems.
- A vendor fails to report incidents on time or supply required evidence.
- Software components have unverified provenance or integrity.
- A critical service relies on a single vendor.
- Third-party support access is neither bounded nor revoked.
- Vendor ceases operations, leaving the organization unable to sustain services.

This category requires due diligence, contracts, audit rights, continuous monitoring, alternatives, and exit plans.

### 5.8. People and social engineering risk

This category involves human behavior, awareness, errors, privilege abuse, and manipulation.

Examples:

- Employees tricked into divulging credentials via spoofed emails or calls.
- Users opening malicious attachments or links.
- Employees sending data to wrong recipients or using unapproved services.
- Insiders intentionally copying or leaking data.
- Lack of role-based training increasing mistakes during sensitive tasks.
- Workflow pressure pushing staff to bypass controls.

Do not blame every incident on “human error”. Examine process design, user interfaces, workload, training, permissions, and conditions enabling the behavior.

### 5.9. Monitoring, detection, and response risk

This category reflects the possibility that the organization fails to detect or respond promptly to anomalous events.

Examples:

- Critical systems not sending logs to central monitoring.
- Alerts left unacknowledged or ignored.
- Time-to-detect and containment exceeding targets.
- Evidence deleted or not preserved.
- Response procedures lacking clear roles and decision authority.
- Post-incident lessons failing to translate into improvements.

This category must evaluate log coverage, alert quality, on-call capacity, escalation workflows, exercises, and investigation capability.

### 5.10. Business continuity and recovery risk

This category focuses on maintaining and recovering services during disruptions.

Examples:

- Backups encrypted or deleted alongside primary environments.
- Unable to restore data within RPO targets.
- Services unable to recover within RTO targets.
- Redundancy plans sharing single points of failure with primary systems.
- Lacking personnel or access credentials to execute recovery.
- Critical vendors failing recovery commitments.

This category must connect with BIA, RTO/RPO, BCP, DRP, restore testing, and dependency management.

### 5.11. Operational technology and connected device risk

OT, IoT, and industrial devices may carry safety, availability, and lifecycle requirements distinct from corporate IT.

Examples:

- Legacy equipment unable to be patched or lacking modern authentication.
- IT–OT network connections permitting incidents to reach physical processes.
- Unmonitored vendor remote access.
- Configuration changes capable of impacting safety or halting production lines.
- Sensors or controllers reporting inaccurate data affecting operational decisions.

When classifying this category, account for human safety, environment, continuity, and constraints on applying standard IT security controls.

## 6. Classification by threat source

Alongside risk domains, organizations can classify threat sources to understand the initiating actor or condition. A single scenario may involve multiple related sources.

| Source category | Description | Examples |
|---|---|---|
| Intentional external actor | Individuals or groups deliberately causing harm or seeking gain | Cybercriminals, ransomware groups, competitors, state-sponsored actors |
| Intentional insider | Authorized individuals abusing or exceeding privileges | Employee copying data, administrator making unauthorized config changes |
| Unintentional insider | Mistakes or non-malicious actions | Sending wrong file, misconfiguring settings, exposing credentials |
| Vendor or partner | Events originating from third parties or their dependencies | Vendor compromised, support staff misusing access |
| Technology or process failure | Hardware faults, misconfigurations, software bugs, or design flaws | Database error, disruptive update, deployment missing checks |
| Environmental and physical | Natural or physical conditions causing impact | Fire, flooding, power loss, lost device, unauthorized server room entry |

Classifying threat source does not equate to assigning legal culpability. When causes are unverified, record “undetermined” or “under investigation” rather than speculating on actors. The taxonomy must permit updating sources as new evidence emerges.

## 7. Classification by event and attack method

Events describe what may occur within a scenario. Common event categories include:

- **Identity or account compromise:** credential theft, session hijacking, privilege abuse, or authentication bypass.
- **Unauthorized access:** viewing, modifying, deleting, or exporting data beyond authorized scope.
- **Vulnerability exploitation:** leveraging software bugs, misconfigurations, or vulnerable dependencies.
- **Malware and sabotage:** deploying malware, encrypting data, wiping data, or degrading systems.
- **Denial of service:** exhausting resources or preventing services from fulfilling legitimate requests.
- **Data leakage or exfiltration:** data leaving controlled boundaries via attack, error, or improper sharing.
- **Unauthorized modification:** altering configurations, transactions, records, or data, breaking integrity.
- **Service disruption:** unavailability of systems, networks, vendors, or resources.
- **Supply chain abuse:** leveraging third-party software, updates, accounts, or services as an entry vector.
- **Physical intrusion:** accessing hardware, media, or restricted spaces to impact systems and data.

Do not treat the technical name of an attack method as the entire risk. For example, “phishing” is a deception technique; the risk must specify which accounts or data could be affected, what event follows user deception, and the resulting impact on objectives.

## 8. Classification by affected asset and objective

Asset-based classification locates where risk resides; objective/impact-based classification explains why the scenario matters. These two dimensions complement each other.

### By asset type

- **Data:** personal, financial, customer, HR, intellectual property, operational data.
- **Identities and credentials:** user accounts, admin accounts, keys, certificates, tokens.
- **Applications and software:** business apps, APIs, platforms, libraries, control software.
- **Infrastructure and network:** servers, network gear, cloud zones, telecom links, data centers.
- **Endpoints:** computers, mobile devices, engineering workstations, IoT devices.
- **Services and processes:** payments, sales, customer care, manufacturing, support.
- **Vendors and dependencies:** identity services, storage, data processing, payment, and support providers.

### By objective or impact

- **Confidentiality:** information disclosed to unauthorized parties.
- **Integrity:** data or configurations altered inaccurately, without authorization, or unverifiably.
- **Availability:** data or services unusable when needed.
- **Authentication and accountability:** inability to verify who performed an action or prove its legitimacy.
- **Privacy:** personal data processed, used, or disclosed inappropriately.
- **Compliance and legal:** organization fails to meet regulatory or contractual obligations.
- **Financial and operational:** lost revenue, increased costs, or operational disruption.
- **Reputation and trust:** customers, partners, or the public lose confidence.
- **Human safety and environment:** cyber event harms physical operations, health, or environment.

A single scenario can impact multiple objectives concurrently. For example, unauthorized payroll modification affects integrity, finance, privacy, and reputation.

## 9. Classification by weakness and control domain

The weakness dimension reveals conditions increasing likelihood or severity. The control domain dimension pinpoints capabilities requiring review or improvement.

| Weakness / condition category | Examples | Related control domains |
|---|---|---|
| Identity and privileges | Weak passwords, shared accounts, broad privileged rights | IAM, MFA, PAM, access reviews, segregation of duties |
| Configuration and assets | Default settings, uninventoried assets, exposed services | Asset management, secure configuration, change management |
| Software and vulnerabilities | Outdated components, code flaws, exploitable libraries | SSDLC, patching, testing, dependency management |
| Data and keys | Unclassified data, missing encryption, unmanaged keys | Data governance, encryption, key management, retention |
| Network and connectivity | Weak segmentation, uncontrolled remote access | Network protection, context-aware Zero Trust, connection monitoring |
| People and process | Missing training, unclear approvals, error-prone manual tasks | Awareness, procedures, segregation of duties, peer review |
| Monitoring and response | Missing logs, unmonitored alerts | Logging, SIEM, detection, incident response |
| Recovery and dependencies | Untested backups, single points of failure | Backup, DR, BCP, vendor management |

One scenario can span multiple control domains. Never assign ownership based solely on technical category names; verify who owns the asset, who owns the risk, and who operates each control.

## 10. From taxonomy to assessable risk statements

A taxonomy must support writing concrete risk statements. A useful pattern is:

> Because of **[threat source or condition]**, **[risk event]** may occur to **[asset/process]**, leading to **[impact on objectives]**.

Example:

> Because vendor administrative accounts are not time-bound and lack strong authentication, accounts may be compromised to access the customer management system, leading to unauthorized viewing or export of personal data and impacting data protection obligations.

From this statement, taxonomy tags can be applied:

| Dimension | Example classification |
|---|---|
| Primary risk category | Third-party and supply chain |
| Related categories | Identity and access control; data and privacy |
| Assets | Support accounts; customer management system; personal data |
| Threat source | Vendor or external actor compromising accounts |
| Event | Account takeover; unauthorized data access and export |
| Weaknesses | Missing MFA; broad privileges; no time bounds |
| Exposure surface | Third-party remote access |
| Impact | Loss of confidentiality; privacy impact; legal and reputational obligations |
| Control domains | IAM/PAM; vendor management; access monitoring; data protection |

Taxonomy deepens analysis without replacing assessment. Assessors still must determine likelihood, impact, existing controls, risk ratings, and treatment decisions grounded in evidence.

## 11. How does a taxonomy differ from a risk register and threat catalogue?

These tools work together while serving distinct purposes.

| Component | Content | Question answered |
|---|---|---|
| Risk taxonomy | Structure of categories and classification labels | What type of risk is it, and which dimensions describe it? |
| Risk register | Records of specific risks, owners, ratings, decisions, and actions | Which risks exist, how severe are they, and who handles them? |
| Threat catalogue / intelligence | Lists of actors, threats, trends, and attack capability intelligence | Who or what could cause harm, and what trends exist? |
| Vulnerability inventory | Lists of discovered technical or configuration weaknesses | Which assets have weaknesses needing verification or remediation? |
| Incident classification | Categorization of occurred incidents for coordination and reporting | What kind of ongoing incident is this, and which runbook applies? |

A vulnerability may sit in a vulnerability management system, link to an asset, carry taxonomy tags, and inform one or more risk scenarios. An actual incident can be classified via the taxonomy to update the risk register and analyze trends.

## 12. Multi-dimensional scenario classification: ransomware example

Suppose an organization operates an order management system and customer database. An administrative account is compromised, malware spreads to servers, and data is encrypted. Order processing halts, and online backups face risk of compromise.

The scenario can be classified as follows:

| Dimension | Classification |
|---|---|
| Primary category | Infrastructure and operations risk |
| Related categories | Identity and access; data; business continuity and recovery |
| Assets | Application servers; order database; backups; admin accounts |
| Threat source | Intentional external actor |
| Event | Account takeover; malware deployment; data encryption; service disruption |
| Weaknesses | Under-protected privileged accounts; insufficient segmentation; backups connected to production |
| Exposure surface | Remote access or admin endpoints |
| Impact | Loss of availability; potential loss of integrity; financial loss and customer impact |
| Control domains | IAM/PAM; endpoint protection; network segmentation; backup; monitoring; IR and DR |

Attaching multiple tags demonstrates that addressing malware alone may be insufficient. Because causes involve privileged accounts and backups, the treatment plan must strengthen both identity management and recovery resilience. Aggregating across multiple ransomware scenarios reveals recurring weaknesses and guides program-level investments.

## 13. Process for building and applying a taxonomy

A taxonomy should be designed around governance goals and how the organization actually logs risks. Implementation steps include:

### Step 1: Define purpose and audience

Clarify what the taxonomy will support: risk register, executive reporting, trend analysis, audit planning, vendor management, or investment prioritization. Identify user groups such as risk owners, infosec specialists, system managers, and auditors.

### Step 2: Define scope

Decide whether scope covers the enterprise, a unit, a service, or an asset group. Establish boundaries across cybersecurity, information security, privacy, technology risk, operational risk, and third-party risk. Domains may overlap; specify tagging and ownership rules when multiple teams intersect.

### Step 3: Select classification dimensions

Choose essential dimensions such as primary risk category, asset, threat source, event, weakness, impact, control domain, and owner. Not all dimensions must launch on day one. Prioritize dimensions that drive decisions and yield reliable data.

### Step 4: Draft definitions and examples

Each category needs a code, name, definition, inclusion scope, exclusions, examples, and tagging guidance. Decide whether scenarios take multiple tags or require one primary category plus secondary tags.

### Step 5: Pilot with real risks

Apply the taxonomy to a representative sample of scenarios across units. Test whether assessors classify consistently, whether categories are too broad or narrow, and whether many cases lack a home. Refine definitions from pilot findings.

### Step 6: Integrate into workflows and tools

Embed taxonomy codes and tags into assessment templates, risk registers, incident workflows, vendor profiles, and reports. If using a GRC tool, configure controlled lists and fields to prevent teams from inventing conflicting names for the same risk type.

### Step 7: Train and guide users

Train users on selecting primary categories, adding secondary tags, handling unknowns, and providing evidence. Use real examples to reduce varying interpretations across units.

### Step 8: Monitor quality and improve

Periodically analyze frequently used tags, unused tags, classification discrepancies, and uncategorized risks. Update the taxonomy under change control, communicate changes, and maintain historical comparability.

## 14. Taxonomy governance and data quality

A taxonomy is a governance asset requiring an owner and maintenance process. Without governance, teams may create ad-hoc labels, alter definitions, or use identical terms with different meanings.

A governance model may include:

- **Taxonomy owner:** accountable for structure, definitions, versioning, and fit with governance goals.
- **Risk committee or governance group:** reviews major changes, new categories, and reporting impacts.
- **Risk data owner:** ensures complete, properly formatted, and evidenced entries.
- **Assessors:** apply guidance, document assumptions, and propose new tags when gaps appear.
- **Audit or independent assurance:** evaluates process compliance and classification quality when appropriate.

### Definitions, codes, and versioning

Each entry should have a stable code, display name, definition, parent category (if any), effective date, status, and approver. When modifying entries, log history, rationale, old-to-new code mappings, and rules for historical reporting.

Never change a code merely because display wording changed. If a category splits into two subcategories, define how legacy records reclassify and mark records lacking sufficient detail for exact mapping.

### Classification quality controls

Taxonomy quality can be tracked via:

- Percentage of records carrying a primary risk category and mandatory dimensions.
- Percentage of records with clear scenario definitions rather than vague labels alone.
- Volume of “other” or “undetermined” tags and underlying causes.
- Inter-rater consistency when multiple assessors classify identical scenarios.
- Percentage of risks lacking owners or asset links.
- Frequency of taxonomy changes and impact on historical reports.

Do not aim to eliminate “undetermined” tags entirely. During early investigations, threat sources or methods may be unknown. Honest documentation of uncertainty beats forcing users to pick a wrong tag.

## 15. Using the taxonomy to aggregate and report risks

A taxonomy aggregates risks across dimensions so leadership spots trends. For example, an organization can ask:

- Which risk category holds the most scenarios exceeding risk appetite?
- Which assets or services appear in the most severe scenarios?
- How many risks involve privileged accounts or vendors?
- Which impact category increased over the last quarter?
- Which control domains appear most often in audit findings?
- Which risks share dependency on one platform or vendor?
- Which risk category holds the most overdue remediation actions?

### Concentration and correlation analysis

Multiple risks may share a common root cause or dependency. For example, many applications share one identity service; if that service fails or is compromised, multiple assets suffer concurrently. Classifying by asset, dependency, event, and control domain exposes this concentration.

Do not mechanically sum scores of individual risks to compute aggregate risk. Scenarios may be interdependent, overlapping, or triggered by the same root cause. Analyze correlation, blast radius, and simultaneous occurrence likelihood before aggregating.

### Trackable metrics

| Metric | Meaning |
|---|---|
| Risk count by taxonomy category and severity | Shows risk distribution by type and priority |
| Percentage of risks exceeding threshold by category | Identifies domains needing escalation or investment |
| Percentage of risks with assigned owners by category | Measures clarity of accountability |
| Count of scenarios linked to the same asset or vendor | Exposes concentration points and dependencies |
| Incident trends by event category | Tracks shifting threats and control effectiveness |
| Percentage of overdue actions by control domain | Pinpoints weak remediation capacity |
| Percentage of records tagged “undetermined” or “other” | Evaluates suitability of taxonomy and guidance |

Metrics must be read alongside data quality and scope. An increase in risks within a category may reflect worsening conditions, improved detection, or revised classification rules. Record methodology changes so trends are interpreted accurately.

## 16. Common mistakes when using a taxonomy

- **Treating the taxonomy as a threat list:** a taxonomy must span dimensions like assets, events, weaknesses, impacts, and control domains.
- **Conflating risk type with risk level:** “data risk” is a category; “high” is a rating. Store both attributes separately.
- **Forcing one tag per scenario:** risks commonly involve multiple assets, sources, events, and impacts. Support primary and secondary tags.
- **Overly broad categories:** a label like “technology risk” is unhelpful without definitions or sub-groupings.
- **Overly granular categories:** excessive labels hinder selection and fragment data.
- **Undefined terminology:** identical names may be interpreted differently across units.
- **Classifying by solution instead of risk:** “firewall risk” fails to show which assets, events, and consequences require management.
- **Guessing threat sources without evidence:** use “undetermined” status and update as new information arrives.
- **Changing the taxonomy without history tracking:** destroys period-over-period comparability and traceability.
- **Assuming taxonomy reports automatically measure risk severity:** likelihood, impact, controls, and residual risk still require analysis.

## 17. Comprehensive example: classifying risks for an e-commerce platform

Suppose an enterprise operates an online retail platform comprising a customer app, order management system, payment gateway, customer database, and cloud services. The organization wants a shared taxonomy so business, technology, and infosec units record risks consistently.

Scenarios can be classified as follows:

| Scenario | Primary category | Related tags | Primary impacts |
|---|---|---|---|
| Admin account compromised and customer data exported | Identity and access | Data; third-party if vendor account; unauthorized access | Confidentiality, privacy, legal, reputation |
| Order lookup API allows users to view other customers' orders | Application and software development | Authorization; data; API exploitation | Confidentiality, privacy, compliance |
| Cloud storage configuration exposes order data publicly | Cloud and digital services | Configuration; data; internet exposure | Confidentiality, legal, reputation |
| Payment provider suffers outage during peak hours | Third-party and supply chain | Availability; concentration dependency; business continuity | Operational, financial, customer |
| Malware encrypts order management servers | Infrastructure and operations | Identity; malware; recovery | Availability, integrity, financial |
| Employee emails customer dataset to wrong partner | People and social engineering | Data; process; information sharing | Confidentiality, privacy, contractual |

Using the taxonomy, the enterprise can aggregate and observe that multiple scenarios impact customer data, several share vendor dependencies, and many involve authorization flaws. Leadership can then consider cross-cutting initiatives such as data classification, identity management, API reviews, vendor oversight, and recovery drills.

Each scenario still requires an individual record with an owner, assessment, decision, and actions. Two risks sharing a tag do not necessarily share severity levels or a single treatment plan.

## 18. Phased taxonomy implementation approach

For organizations lacking a unified taxonomy, rollout can proceed in phases:

1. **Start with high-level categories:** define primary risk domains aligned with the business model and assets.
2. **Define core dimensions:** asset, threat source, event, weakness, impact, and control domain.
3. **Write classification guidance:** definitions, examples, exclusions, and primary/secondary tagging rules.
4. **Pilot with live records:** test using scenarios across units to verify clarity and consistency.
5. **Link to the risk register:** add taxonomy fields without losing owners, risk ratings, actions, or evidence.
6. **Train users:** teach classification, handling unknown fields, and proposing new categories.
7. **Report multi-dimensionally:** use the taxonomy to spot trends, concentrations, and control gaps.
8. **Govern changes:** assign a steward, enforce version control, and preserve historical mappings.
9. **Evaluate effectiveness:** check whether the taxonomy supports decisions, reduces confusion, and improves record quality.

A cybersecurity risk taxonomy establishes the common language and structure for risk governance. When scenarios are classified by asset, threat source, event, weakness, impact, and control domain, organizations gain visibility into relationships across risks, pinpoint concentrations, and allocate resources with justification. Combining the taxonomy with rigorous assessment, clear ownership, treatment decisions, and evidence allows leadership to oversee cybersecurity risks consistently and accountably.
