# Building a Risk Taxonomy

A risk taxonomy is a structured risk classification system shared across an organization to identify, record, aggregate, analyze, and report risks consistently. In information security risk governance, a taxonomy helps organizational units describe risks using a common language, recognize recurring exposure areas, assign appropriate owners, and link risks to assets, services, controls, appetite, and treatment decisions.

This practice exercise guides the construction of a risk taxonomy usable in the **SECURITY_GOVERNANCE_RISK** module. Learners progress from governance objectives and scope, design classification tiers, write definitions and tagging rules, test against realistic scenarios, and integrate the taxonomy into the Risk Register and reporting workflows. A useful taxonomy must be stable enough for comparison over time while remaining flexible enough to reflect emerging technologies, business models, and threats.

## 1. Practice Objectives

After completing this exercise, learners can:

1. Explain the purpose of a risk taxonomy and distinguish it from a risk register, risk assessment, control framework, and threat catalog.
2. Define the scope, users, and governance decisions the taxonomy must support.
3. Design a hierarchical structure with domains, subdomains, and stable identifiers.
4. Write definitions, inclusion criteria, exclusion criteria, and examples for each category.
5. Distinguish a risk category from causes, events, consequences, assets, and controls.
6. Map a risk scenario to the taxonomy using consistent rules.
7. Handle cross-domain risks without creating duplicate records or distorting statistics.
8. Test the taxonomy using diverse scenarios and measure coverage.
9. Create a data structure to use the taxonomy within the Risk Register.
10. Establish change governance, ownership, and a review cycle for the taxonomy.

The final deliverable is a **Risk Taxonomy Pack** comprising a classification tree, definition dictionary, tagging rules, mapping examples, Risk Register data schema, and a governance plan.

## 2. Exercise Context

Assume an enterprise provides a digital payment platform for individual and business customers. The service runs on the cloud, integrates with banks and payment partners, and uses mobile applications, APIs, an identity system, transaction databases, and technical support suppliers.

The organization faces several issues:
- Units use different risk category names for the same issue.
- Some risks are classified by technology, while others are classified by cause or consequence.
- Executive reporting is difficult to aggregate because categories are incompatible.
- Supplier, access, data, and business continuity risks are recorded with overlaps.
- Quarterly trend comparisons are impossible because the taxonomy changes without control.
- Risk ownership is unclear when risks span multiple units.

Executive leadership requires a shared taxonomy for the Risk Register, risk assessments, reporting, treatment plans, and control testing. The taxonomy must apply to information security risks and risks directly related to protecting information, services, data, and organizational obligations.

### 2.1. Assumed Scope

In scope:
- Governance, strategy, policy, and accountability.
- Asset, data, and information management.
- Identity, access, and privilege.
- Technology, cloud, network, applications, and configuration.
- Threats, vulnerabilities, detection, and response.
- Suppliers, data processors, and supply chain.
- Privacy, legal, contractual, and compliance.
- Business continuity, recovery, and resilience.
- Relevant people, awareness, processes, and physical factors.

Out of scope for this taxonomy:
- Investment risks or market volatility unrelated to information security.
- Credit risks and product pricing, except parts arising directly from fraud or system incidents.
- Routine occupational safety risks, unless they affect facility or information service protection.
- General strategic risks unconnected to security, data, technology, or business continuity scope.

If a risk has both in-scope and out-of-scope aspects, record only the part within this taxonomy's scope and link to another specialized classification system as needed. Do not expand the taxonomy to cover every enterprise risk type.

## 3. What Is a Risk Taxonomy?

A **risk taxonomy** is a controlled classification structure describing risk categories and relationships between them. The taxonomy provides categories and definitions so multiple people can assign the same scenario to the same category under agreed rules.

The taxonomy answers:
- Which domain does the risk belong to?
- Which narrower group accurately describes its nature?
- What does that group include and exclude?
- Who manages the definition and classification data?
- When a risk spans multiple domains, by what rule is the primary group selected?

The taxonomy does not by itself evaluate likelihood, impact, or risk rating. It solely provides structure so assessment and reporting activities are comparable.

## 4. Distinguishing Taxonomy from Other Governance Components

| Component | Purpose | Example |
|---|---|---|
| Risk taxonomy | Standardizes risk categories | Identity and Access Management |
| Risk register | Records specific risks and governance status | Privileged accounts without MFA may be compromised |
| Risk assessment | Analyzes likelihood, impact, and risk rating | Likelihood = High, Impact = Severe |
| Threat catalog | Lists threat actors, sources, and methods | Credential theft, phishing |
| Vulnerability catalog | Lists exploitable weaknesses | Publicly exposed storage configuration |
| Control framework | Classifies control objectives and measures | Access control, logging, backup |
| Asset register | Records assets and owners | Payment API, customer database |
| Incident register | Records events that have occurred | Administrative account compromised |
| Issue / finding register | Records deficiencies or findings requiring remediation | Missing access review process |

A finding may lead to one or more risk records. An incident may serve as evidence that a risk scenario materialized. A control may mitigate multiple risks. Components must be linked by ID rather than merged into a single list.

## 5. Taxonomy Design Principles

Apply the following principles throughout the exercise:

- **Fit for purpose:** every category must support a clear analytical or decision-making need.
- **Consistent classification basis:** sibling branches at the same level should follow a similar logic.
- **Avoid unnecessary overlap:** definitions must help users select the primary category.
- **Sufficient coverage:** significant in-scope scenarios have an appropriate home.
- **Adequately simple:** avoid creating too many tiers or overly granular groups without clear need.
- **Stable:** identifiers do not change merely because display names are edited.
- **Extensible:** a process exists to add new groups without breaking historical data.
- **Operationally defined:** each group has a description, inclusion/exclusion criteria, and examples.
- **Technology-neutral:** do not tie the taxonomy to a specific vendor or product.
- **Mappable:** links to assets, threats, controls, obligations, business services, and owners.
- **Governed:** changes are proposed, reviewed, approved, and versioned.
- **Testable:** the taxonomy must be tested with real data and scenarios.

There is no single taxonomy tree suited to every organization. The structure must reflect objectives, complexity, industry, and reporting requirements. The domains in this lesson serve as a reference model for practice, not a mandatory list for every enterprise.

## 6. Choosing the Primary Classification Axis Before Building the Tree

A common mistake is placing different types of concepts side-by-side at the same tier, such as "Cloud", "Phishing", "Data Loss", "Supplier", and "Non-compliance". These items represent respectively a technology, an attack method, a consequence, a third party, and an obligation status.

Before building the taxonomy, decide on the **primary classification axis**. For this exercise, the primary axis is the **risk domain by accountable governance capability or discipline**.

Other dimensions are recorded as attributes or tags:
- Threat source: internal, external, supplier, natural.
- Cause: people, process, technology, third party, environment.
- Event: unauthorized access, unauthorized change, disruption, data disclosure.
- Consequence: confidentiality loss, integrity loss, availability loss, privacy breach, financial loss.
- Asset: data, application, infrastructure, identity, service.
- Control type: preventive, detective, responsive, recovery.

Thus, the primary taxonomy classifies by governance domain, while other dimensions support multidimensional analysis. A risk can be filtered by "Cloud", "Phishing", or "Data Loss" using appropriate tags without creating duplicate records or overlapping taxonomy branches.

## 7. Hierarchical Structure and Coding Rules

A practical structure typically has three tiers:

- **Level 1 — Risk domain:** broad risk area, usable for governance reporting.
- **Level 2 — Risk category:** more specific risk group, supporting assignment and analysis.
- **Level 3 — Risk subcategory:** narrow group guiding classification, created only when genuinely needed.

Example:

| Code | Level | Name |
|---|---|---|
| GOV | Domain | Governance and Strategy |
| GOV-01 | Category | Policy and Governance |
| GOV-01-01 | Subcategory | Policy lifecycle and approval |
| IAM | Domain | Identity and Access |
| IAM-02 | Category | Privileged Access |
| IAM-02-01 | Subcategory | Excessive privileged permissions |

Coding rules:
1. Use short, unique codes without attributes that change over time.
2. Never reuse retired codes.
3. Names may change, but IDs must remain stable.
4. Every item has a parent ID, owner, status, and effective date.
5. Do not embed risk scores, years, or person names in codes.
6. Establish rules for handling merged, split, or deprecated items.

Do not force every domain to have the same number of categories or subcategories. Deeper levels should appear only when they help users distinguish risks and make better decisions.

## 8. Proposed Risk Taxonomy Tree for the Practice Exercise

The tree below is a starter taxonomy for the digital payment enterprise. It can be adjusted after testing, but any change requires justification and an approver.

| Domain ID | Domain | Primary Scope |
|---|---|---|
| GOV | Governance and Strategy | Governance, strategy, policy, appetite, and accountability |
| AST | Asset and Information Management | Assets, classification, ownership, and information lifecycle |
| IAM | Identity and Access Management | Identity, authentication, authorization, and privilege |
| DAT | Data Protection and Privacy | Data protection, privacy, and data lifecycle |
| TEC | Technology and Infrastructure | Infrastructure, cloud, platforms, configuration, and technology capacity |
| APP | Application and Software Security | Applications, APIs, source code, SDLC, and software components |
| NET | Network and Connectivity | Networks, connectivity, segmentation, and communication services |
| THR | Threat and Security Operations | Threats, vulnerabilities, detection, investigation, and response |
| TPR | Third-party and Supply Chain | Suppliers, subprocessors, and supply chain |
| REG | Legal, Regulatory and Contractual | Legal, regulatory, and contractual obligations and compliance |
| BCR | Business Continuity and Resilience | Business continuity, recovery, and resilience |
| PPL | People and Organizational Practices | Personnel, awareness, behavior, and processes |
| PHY | Physical and Environmental Security | Physical facilities, equipment, and environment |
| CHG | Change, Project and Configuration Governance | Projects, changes, configuration, and deployment |

A taxonomy may contain 10–15 domains if the organization needs reporting at this level. If there are too many small domains, consider merging them. If a domain contains distinct groups with separate owners, it can be split into a new domain after an impact assessment.

### 8.1. GOV — Governance and Strategy

| Category ID | Category | Scope |
|---|---|---|
| GOV-01 | Policy and Governance | Missing, outdated, or unenforced policies |
| GOV-02 | Risk Appetite and Oversight | Inappropriate risk appetite, limits, and oversight |
| GOV-03 | Roles and Accountability | Unclear roles, decision-making authority, and accountability |
| GOV-04 | Risk Process and Reporting | Inconsistent risk processes, data, and reporting |
| GOV-05 | Security Strategy and Resources | Strategy, budget, or capacity failing to meet objectives |

### 8.2. AST — Asset and Information Management

| Category ID | Category | Scope |
|---|---|---|
| AST-01 | Asset Inventory and Ownership | Missing asset inventory, ownership, or classification |
| AST-02 | Asset Lifecycle | Unmanaged asset creation, modification, transfer, or disposal |
| AST-03 | Information Classification | Incorrect or missing information classification and labeling |
| AST-04 | Asset Dependency and Criticality | Failure to accurately identify criticality and dependencies |

### 8.3. IAM — Identity and Access Management

| Category ID | Category | Scope |
|---|---|---|
| IAM-01 | Identity Lifecycle | Untimely creation, modification, and revocation of identities |
| IAM-02 | Authentication | Weak MFA, passwords, federation, or authentication |
| IAM-03 | Authorization and Least Privilege | Overly broad or inappropriate access rights |
| IAM-04 | Privileged Access | Uncontrolled administrative permissions and emergency accounts |
| IAM-05 | Service and Workload Identity | Insecure machine identities, service accounts, and secrets |

### 8.4. DAT — Data Protection and Privacy

| Category ID | Category | Scope |
|---|---|---|
| DAT-01 | Data Access and Disclosure | Unauthorized data access or disclosure |
| DAT-02 | Data Integrity and Processing | Data alteration, improper processing, or loss of integrity |
| DAT-03 | Encryption and Key Management | Inadequate encryption, key management, and decryption permissions |
| DAT-04 | Data Retention and Disposal | Improper data retention, return, or disposal |
| DAT-05 | Privacy and Data Subject Rights | Improper personal data processing or failure to fulfill data subject rights |
| DAT-06 | Data Sharing and Transfer | Uncontrolled data sharing, transmission, or transfer |

### 8.5. TEC — Technology and Infrastructure

| Category ID | Category | Scope |
|---|---|---|
| TEC-01 | Cloud Platform Governance | Accounts, landing zones, shared responsibility, and cloud configuration |
| TEC-02 | Compute and Storage | Servers, virtual machines, container hosts, and storage |
| TEC-03 | Platform and Middleware | Runtimes, database platforms, message brokers, and platform services |
| TEC-04 | Configuration and Hardening | Baselines, drift, hardening, and misconfiguration |
| TEC-05 | Capacity and Technology Lifecycle | Quotas, capacity, support, EOL/EOS, and technical debt |

### 8.6. APP — Application and Software Security

| Category ID | Category | Scope |
|---|---|---|
| APP-01 | Secure Development Lifecycle | Secure requirements, design, testing, and release |
| APP-02 | Application Vulnerability | Vulnerabilities in application logic or components |
| APP-03 | API and Interface Security | Authentication, authorization, rate limiting, and API protection |
| APP-04 | Software Supply Chain | Dependencies, packages, images, artifacts, and build pipelines |
| APP-05 | Application Change and Release | Uncontrolled application releases, rollbacks, and configuration |

### 8.7. NET — Network and Connectivity

| Category ID | Category | Scope |
|---|---|---|
| NET-01 | Network Architecture and Segmentation | Inadequate trust boundaries and network segmentation |
| NET-02 | Network Access and Exposure | Ports, firewalls, public endpoints, and remote access |
| NET-03 | Connectivity and DNS | VPN, peering, DNS, routing, and partner connectivity |
| NET-04 | Network Availability and Protection | DDoS, overload, network failures, and redundancy |

### 8.8. THR — Threat and Security Operations

| Category ID | Category | Scope |
|---|---|---|
| THR-01 | Social Engineering and Fraud | Phishing, impersonation, and information-related fraud |
| THR-02 | Malware and Exploitation | Malware, vulnerability exploitation, and intrusion |
| THR-03 | Vulnerability Discovery and Remediation | Vulnerability discovery, prioritization, and remediation |
| THR-04 | Security Monitoring and Detection | Ineffective logging, telemetry, alerting, and monitoring |
| THR-05 | Incident Response and Forensics | Triage, containment, investigation, and evidence preservation |
| THR-06 | Threat Intelligence and Exposure | Untimely identification of threats and exposures |

### 8.9. TPR — Third-party and Supply Chain

| Category ID | Category | Scope |
|---|---|---|
| TPR-01 | Vendor Due Diligence | Due diligence prior to selection or renewal |
| TPR-02 | Contract and Assurance | Terms, certifications, audit rights, and security commitments |
| TPR-03 | Subprocessor and Fourth-party | Subcontractors and deep supply chain dependencies |
| TPR-04 | Third-party Access | Third-party access rights and support activities |
| TPR-05 | Supplier Resilience and Exit | Resilience, replaceability, data transition, and contract termination |

### 8.10. REG — Legal, Regulatory and Contractual

| Category ID | Category | Scope |
|---|---|---|
| REG-01 | Regulatory Obligations | Regulatory obligations not identified or met |
| REG-02 | Contractual Obligations | Customer and partner commitments not fulfilled |
| REG-03 | Audit and Compliance Evidence | Incomplete or unreliable compliance evidence |
| REG-04 | Regulatory Change Management | Changes in obligations not updated in controls |

### 8.11. BCR — Business Continuity and Resilience

| Category ID | Category | Scope |
|---|---|---|
| BCR-01 | Business Impact and Critical Services | Inaccurate identification of critical services and impacts |
| BCR-02 | Recovery and Backup | Backup, restore, RTO, and RPO failing to meet targets |
| BCR-03 | Availability and Resilience | Insufficient redundancy design or recovery capacity |
| BCR-04 | Crisis and Continuity Response | Ineffective activation, coordination, and communication |
| BCR-05 | Concentration and Single Points of Failure | Uncontrolled concentration dependencies and SPOFs |

### 8.12. PPL — People and Organizational Practices

| Category ID | Category | Scope |
|---|---|---|
| PPL-01 | Security Awareness and Competence | Lack of necessary awareness or skills |
| PPL-02 | Human Error and Workload | Errors from job design, pressure, or overload |
| PPL-03 | Insider and Misconduct | Privilege abuse or intentional misconduct |
| PPL-04 | Personnel Lifecycle | Insecure hiring, role changes, and offboarding |
| PPL-05 | Segregation and Key-person Dependency | Inadequate segregation of duties or single-person dependency |

### 8.13. PHY — Physical and Environmental Security

| Category ID | Category | Scope |
|---|---|---|
| PHY-01 | Facility Access | Access controls for areas and equipment rooms |
| PHY-02 | Equipment Protection | Loss, damage, or tampering of equipment |
| PHY-03 | Environmental Events | Power, water, temperature, fire, and natural disasters |
| PHY-04 | Media and Physical Records | Retention, transport, and disposal of physical media |

### 8.14. CHG — Change, Project and Configuration Governance

| Category ID | Category | Scope |
|---|---|---|
| CHG-01 | Change Authorization | Changes not assessed or approved |
| CHG-02 | Deployment and Release | Deployments causing failures or introducing insecure configurations into production |
| CHG-03 | Project and Transformation Risk | Security risks not addressed within projects |
| CHG-04 | Configuration Drift and Exception | Configuration drift or exceptions not tracked |

## 9. Writing Definitions for Each Group

Group names alone are insufficient to guide classification. Every domain and category needs an operational definition.

A good definition contains:
- **Purpose:** what type of risk this group classifies.
- **Includes:** conditions or scenarios belonging to the group.
- **Excludes:** similar situations belonging to another group.
- **Examples:** one or more typical risk scenarios.
- **Owner:** person responsible for maintaining the definition.
- **Links:** related taxonomies or control frameworks if needed.

Example definition:

| Attribute | IAM-04 — Privileged Access |
|---|---|
| Purpose | Classifies risks related to permissions capable of altering configurations, data, or other users' permissions |
| Includes | Shared administrative accounts; privileged access without MFA; unreviewed permissions; unmonitored break-glass access |
| Excludes | Routine login failures by non-privileged users; public exposure risks caused by network configuration |
| Example | Cloud administrative account is compromised and used to modify policies |
| Owner | IAM / Security Control Owner |
| Links | Access Control Policy, PAM Standard, Risk Register |

Definitions must avoid circular wording, such as "IAM risks are all risks related to IAM." Describe scope and boundaries specifically.

## 10. Distinguishing Domain, Category, and Subcategory

Use three questions to choose the tier:

- **Domain:** which broad governance discipline does the risk belong to?
- **Category:** which capability group or activity has exposure?
- **Subcategory:** what specific distinction is needed for ownership, controls, or analysis?

Not every category needs subcategories. If a smaller group creates no difference in owner, reporting, action, or trend, do not split it yet.

Example:

| Level | Code | Content |
|---|---|---|
| Domain | IAM | Identity and Access Management |
| Category | IAM-04 | Privileged Access |
| Subcategory | IAM-04-01 | Privileged account lifecycle |
| Subcategory | IAM-04-02 | Privileged session monitoring |
| Subcategory | IAM-04-03 | Emergency access and break-glass |

Do not create deep branches merely to make the tree look detailed. A taxonomy with too many leaf nodes causes users to misclassify, degrades data quality, and increases governance overhead.

## 11. Distinguishing Risk Domain from Cause, Event, and Consequence

A risk scenario can typically be described using the structure:

**Due to [cause/condition], [risk event] may occur to [asset/service], leading to [consequence].**

Example:

"Due to cloud administrative accounts lacking MFA and having overly broad permissions, an attacker could compromise an account and alter storage configuration, leading to customer data exposure and service disruption."

In this example:
- Primary domain: IAM.
- Primary category: IAM-04 Privileged Access or IAM-02 Authentication, depending on which cause is identified as central.
- Cause: MFA not enforced; overly broad permissions.
- Event: account compromised and configuration altered.
- Assets: administrative account, cloud storage, customer data.
- Consequence: data disclosure, customer impact, obligations, and reputation.
- Secondary tags: Cloud, Data Disclosure, External Threat.
- Related controls: MFA, PAM, least privilege, alerting, storage policy.

Do not classify risks solely by consequence. If every situation resulting in "data loss" is placed under Data Protection, the organization will lose visibility into root weaknesses in IAM, applications, suppliers, or operations.

## 12. Rules for Selecting Primary Domain and Secondary Tags

A scenario may relate to multiple domains. To prevent double-counting in statistics, select one **primary domain/category** and allow multiple tags or secondary mappings.

Recommended rules:
1. Select the domain reflecting the primary control source or accountable governance capability for the scenario.
2. If the root cause is identified, prioritize the governance domain capable of controlling that cause.
3. If the cause is not yet clear, select the domain closest to the event and mark the status as assumed.
4. Attach secondary domains when the risk has significant impact or dependency in another domain.
5. Do not create a new risk record merely to represent each domain.
6. When multiple independent risk scenarios exist, create separate records and link them via a common cause or parent risk.
7. Record the rationale for choosing the primary category so reviewers can verify it.

For example, accidentally sending customer data via email may involve PPL, DAT, and APP. If the primary cause is the user selecting the wrong recipient in the data-sending process, the primary category could be DAT-06 or PPL-02 depending on taxonomy design and analysis results. Secondary tags could be Human Error, External Email, and Customer Data. What matters is applying a consistent rule across the organization and recording the rationale clearly.

## 13. Creating a Taxonomy Dictionary

Create one record for each node. Recommended fields:

| Field | Meaning |
|---|---|
| taxonomy_id | Unique, stable identifier |
| parent_id | Parent node identifier |
| level | Domain, Category, or Subcategory |
| name | Display name |
| definition | Operational definition |
| inclusion_criteria | Inclusion criteria |
| exclusion_criteria | Exclusion criteria |
| examples | Illustrative scenarios |
| accountable_owner | Person accountable for the definition |
| data_steward | Person managing classification quality |
| status | Draft, Active, Deprecated |
| effective_from | Effective start date |
| effective_to | Effective end date if any |
| version | Version |
| related_controls | Control links |
| related_obligations | Related obligations |

Every node must have a valid parent, except root-level domains. There must be no cycles, duplicate IDs, or active nodes without definitions.

## 14. Taxonomy Data Template

An example of a category node can be recorded as follows:

~~~yaml
taxonomy_node:
  taxonomy_id: IAM-04
  parent_id: IAM
  level: category
  name: Privileged Access
  definition: >
    Risks arising from improper provisioning, use, monitoring,
    or revocation of privileged permissions.
  inclusion_criteria:
    - Shared privileged accounts
    - Excessive administrative permissions
    - Missing privileged session monitoring
    - Weak emergency access governance
  exclusion_criteria:
    - Ordinary user authentication failures without privileged impact
    - Network exposure caused solely by firewall configuration
  examples:
    - Administrator account is compromised and used to modify cloud policies
  accountable_owner: IAM Control Owner
  data_steward: GRC Taxonomy Steward
  status: Active
  version: 1
~~~

This is an illustrative structural template. Organizations may use YAML, data tables, or a GRC platform, but must maintain the same definitions, IDs, and governance rules.

## 15. Mapping Taxonomy to the Risk Register

The Risk Register records individual risk scenarios. The taxonomy is referenced via IDs to support searching, aggregation, and reporting.

Taxonomy fields in the Risk Register should include:
- Primary domain ID.
- Primary category ID.
- Subcategory ID if applicable.
- Secondary domain/category IDs.
- Tags by cause, event, consequence, and technology.
- Taxonomy version.
- Classification rationale.
- Reviewer or classification confirmer.

Example structure:

~~~yaml
risk:
  risk_id: RSK-2026-014
  title: Cloud administrator account compromise
  statement: >
    Due to administrative accounts lacking MFA and having overly broad permissions,
    an attacker may compromise an account and alter cloud configurations,
    leading to customer data disclosure.
  taxonomy:
    version: "1.0"
    primary_domain: IAM
    primary_category: IAM-04
    secondary_categories:
      - TEC-01
      - DAT-01
    tags:
      cause:
        - WeakAuthentication
        - ExcessivePrivilege
      event:
        - AccountCompromise
        - UnauthorizedConfigurationChange
      impact:
        - ConfidentialityLoss
        - CustomerImpact
      technology:
        - Cloud
        - ObjectStorage
    rationale: >
      Privileged access and authentication controls are the primary governance causes;
      cloud and data are recorded as related domains.
  owner: IAM Risk Owner
  status: Open
~~~

Do not use display names as primary foreign keys because names may be changed or translated. Use stable IDs and store the taxonomy version to interpret historical data.

## 16. 10-Step Taxonomy Development Process

~~~mermaid
flowchart TD
    A["Define objectives and scope"] --> B["Gather analytical needs"]
    B --> C["Select primary classification axis"]
    C --> D["Design domains and categories"]
    D --> E["Write definitions and boundaries"]
    E --> F["Map sample risk scenarios"]
    F --> G["Check coverage and overlap"]
    G --> H["Pilot with organizational units"]
    H --> I["Approve and release version"]
    I --> J["Operate, measure quality, and improve"]
~~~

### Step 1: Define Objectives and Scope

State which decisions the taxonomy will support: risk committee reporting, owner assignment, risk exposure aggregation, control evaluation, or audit requirements. Specify in-scope risk types and exclusions.

### Step 2: Gather Analytical Needs

Consult with GRC, Security, IT, business owners, privacy, compliance, procurement, and internal audit. Ask how they need to aggregate risks by area, how data needs to be compared, and which groups are accountable for action.

### Step 3: Select the Primary Classification Axis

Decide which governance discipline the domains reflect. Separate cause, event, consequence, asset, and technology dimensions into attributes or tags.

### Step 4: Design Domains and Categories

Create high-level domains, then split categories based on meaningful differences in scope, owner, or controls. Keep the number of tiers sufficient without excess.

### Step 5: Write Definitions and Boundaries

Each node needs a definition, inclusion, exclusion, example, owner, and status. Check neighboring nodes to prevent overlap.

### Step 6: Map Sample Risk Scenarios

Take representative scenarios from across domains and assign a primary category, secondary categories, and tags. Record classification rationale.

### Step 7: Check Coverage and Overlap

Identify scenarios without a suitable group, groups without examples, or scenarios that could be assigned to multiple sibling nodes without a clear rule.

### Step 8: Pilot with Organizational Units

Ask multiple people to independently classify a set of scenarios. Compare results and identify ambiguities.

### Step 9: Approve and Release

The GRC taxonomy owner consolidates feedback, domain owners review, and the authorized body approves. Release the version, effective date, and usage guidance.

### Step 10: Operate and Improve

Track tagging rates, "unclassified" requests, rarely used groups, disputes, and scope changes. Modify the taxonomy only through change control.

## 17. Sample Scenario Set for Taxonomy Testing

Use the following scenarios to test whether the taxonomy has adequate coverage and can be applied consistently.

| ID | Risk Scenario | Suggested Primary Category | Secondary / Tags |
|---|---|---|---|
| S-01 | Cloud administrative account compromised due to missing MFA | IAM-04 | TEC-01, DAT-01; Cloud, AccountCompromise |
| S-02 | Storage containing customer data exposed publicly due to wrong policy | TEC-01 or DAT-01 per root-cause rule | DAT-01; Misconfiguration, DataDisclosure |
| S-03 | Developer commits secrets to a public repository | APP-04 | IAM-05, THR-02; SecretExposure |
| S-04 | Employee sends customer file to wrong email address | DAT-06 | PPL-02; HumanError, DataDisclosure |
| S-05 | Support supplier accesses production without approval | TPR-04 | IAM-03, GOV-03; ThirdPartyAccess |
| S-06 | Payment service goes down due to single cloud region dependency | BCR-05 | TEC-01, BCR-03; Concentration, Availability |
| S-07 | Administrative logs not centralized so anomalous activity goes undetected | THR-04 | TEC-01; LoggingGap, DetectionFailure |
| S-08 | New regulation takes effect but control mapping is not updated | REG-04 | GOV-04; RegulatoryChange |
| S-09 | Employee leaves company but access rights remain active | IAM-01 | PPL-04; DelayedDeprovisioning |
| S-10 | Backups cannot be restored within required timeframe | BCR-02 | TEC-02; RecoveryFailure |
| S-11 | Provider's subprocessor suffers incident exposing data | TPR-03 | DAT-01, REG-01; SubprocessorIncident |
| S-12 | Emergency firewall change not recorded or reviewed | CHG-01 | NET-02, GOV-03; EmergencyChange |
| S-13 | Encryption keys deleted or unrecoverable | DAT-03 | BCR-02, TEC-03; KeyLoss |
| S-14 | Equipment room accessed without authorization | PHY-01 | AST-01; PhysicalAccess |
| S-15 | SOC analyst lacks skills to triage critical alerts | PPL-01 | THR-05; CompetenceGap |
| S-16 | Only one individual holds knowledge of critical recovery procedure | PPL-05 | BCR-04; KeyPersonDependency |

Suggested categories may change once the organization agrees on definitions. The purpose of the table is to test classification logic, not to force every organization to use these exact codes.

## 18. Overlap Testing Using Classification Questions

When two categories both seem appropriate, ask:

1. Do they share the same definition under different names?
2. Is one category a cause or consequence of the other?
3. Do they differ in owner, control, or governance decision?
4. Can one primary category and secondary tags be used?
5. Can users distinguish the two groups solely from definitions and examples?
6. If a scenario is assigned to both groups, will reports double-count?
7. Is a subcategory needed, or is adding a tag sufficient?

For example, "Cloud configuration" and "Data exposure" may appear together in one event. If the primary taxonomy follows governance domains, cloud configuration may be primary when misconfiguration is the root cause; data disclosure is the consequence or secondary mapping. If an organization chooses Data Protection as primary for all data incidents, it must apply that rule consistently and retain the cause in a separate tag.

## 19. Coverage Testing

Coverage testing determines whether the taxonomy can classify important in-scope scenarios.

A table can be used:

| Check | Question | Result to Record |
|---|---|---|
| Scenario coverage | Does every scenario have a suitable primary category? | Assigned / Unassigned |
| Definition coverage | Does every category have a definition and examples? | Complete / Gap |
| Owner coverage | Does every domain/category have an owner? | Assigned / Unassigned |
| Control linkage | Can groups link to related controls? | Mapped / Not mapped |
| Business relevance | Can it link to assets or services? | Mapped / Not mapped |
| Reporting usability | Do groups produce useful reporting views? | Useful / Review |
| Duplicate risk | Are any groups nearly identical? | None / Candidate merge |

Do not chase 100% coverage by creating an overly broad "Other" category. If a scenario cannot be classified, record a gap and analyze whether the taxonomy lacks a group or users lack guidance. "Other" should only be a temporary status with an owner and a resolution deadline.

## 20. Evaluating Inter-Rater Consistency

The taxonomy needs to be applied similarly by different people.

Testing approach:
1. Select 15–30 risk scenarios representing multiple domains.
2. Ask at least two people to classify them independently.
3. Do not let classifiers see each other's results before completion.
4. Compare primary domains/categories and rationales.
5. Record disagreements.
6. Identify root causes: vague definitions, missing examples, unclear classification axis, or differing user knowledge.
7. Revise guidance or the taxonomy if needed.
8. Repeat with a new set of scenarios.

A simple agreement rate can be used:

\[
Agreement\ Rate = \frac{\text{Number of cases with the same primary classification}}{\text{Total number of classified cases}} \times 100\%
\]

For example, if two raters agree on the primary category for 24 out of 30 scenarios, the agreement rate is 80%. This is a supporting indicator, not the sole proof of quality. For large taxonomies or high-impact decisions, appropriate statistical agreement methods and weighted disagreement analysis may be used.

## 21. Translating Taxonomy into Risk Register Operating Rules

Once approved, the taxonomy must be integrated into forms and processes:

- Primary domain is mandatory for all in-scope risk records.
- Category must be a valid child node of the selected domain.
- Subcategory is mandatory only when applicable nodes exist and rules require it.
- Secondary tags use a controlled vocabulary, disallowing arbitrary free-text entry.
- Preparers record classification rationale when classification is non-obvious.
- Risk owners confirm the content and accountable domain.
- GRC stewards check taxonomy and data quality.
- The Risk Committee receives reports by domain and risk level.
- Taxonomy changes do not automatically rewrite historical data without a migration plan.

Validation rules should prevent:
- Non-existent IDs.
- Categories not belonging to the selected domain.
- Deprecated nodes being used for new risks.
- Missing taxonomy version.
- Blank primary category without justification.
- Free-text tags creating synonymous variants.

## 22. Assigning Taxonomy Governance Responsibilities

| Role | Responsibility |
|---|---|
| Board / Risk Committee | Approves direction and changes with major impact on governance reporting |
| Chief Risk Officer / Risk leadership | Sponsors taxonomy and ensures alignment with risk management methodology |
| GRC taxonomy owner | Accountable for structure, definitions, versioning, and change process |
| Domain owner | Reviews subject-matter content of the domain |
| Risk owner | Assigns and confirms classification for accountable risks |
| Data steward | Checks completeness, consistency, and data quality |
| Security / Technology specialists | Validates terminology and technical boundaries |
| Compliance / Privacy / Legal | Reviews obligation groups and related risks |
| Internal audit | Independently assesses adoption and traceability |

Risk record creators may propose categories, but modifying taxonomy definitions must go through owners and authorized approval. Do not allow individual units to create separate branches without shared governance.

## 23. Taxonomy Versioning and Change Management

The taxonomy must change in a controlled manner. A new group may be needed when new technologies or obligations emerge, but changes must not destroy historical comparability.

Triggers:
- Business model or service changes.
- New technology, architecture, or supplier.
- Emergence of a critical risk group not yet covered.
- A category accumulates too many records and needs splitting.
- Two categories overlap and need merging.
- Owner or accountability model changes.
- New obligations or governance standards require a different view.
- Data shows users frequently misclassify.

Change process:
1. Submit a proposal with rationale and example risk scenarios.
2. Analyze impacts on parent/child nodes, reports, workflows, and data.
3. Domain owners and taxonomy owner review.
4. Test on a data copy or test environment.
5. Define mapping for legacy data.
6. Approve and set an effective date.
7. Publish release notes and guidance.
8. Update systems and train users.
9. Verify data after migration.
10. Retain old versions for traceability.

When merging two categories, maintain a mapping from old IDs to the new ID. When splitting a category, define criteria for reallocating old records; if information is insufficient, flag for review rather than reassigning arbitrarily.

## 24. Measuring Taxonomy Quality

The following metrics can be used:

| Metric | Measurement | Meaning |
|---|---|---|
| Classification coverage | Risk records with valid primary category / in-scope risk records | Coverage level |
| Unclassified rate | Unclassified risk records / total in-scope risk records | Classification gaps |
| Classification agreement | Scenarios classified identically / total test scenarios | Consistency level |
| Reclassification rate | Risk records whose category changed after review / reviewed records | Ambiguity or misclassification rate |
| Duplicate category candidates | Number of category pairs proposed for merging | Overlap indicator |
| Orphan node count | Number of nodes lacking a valid parent or owner | Structural quality |
| Definition completeness | Nodes with complete definition, inclusion, exclusion, and owner / total active nodes | Dictionary quality |
| Change lead time | Time from change proposal to decision | Governance efficiency |
| Deprecated node usage | Number of new risks using expired nodes | System control effectiveness |

Do not optimize coverage by forcing users to pick an arbitrary category. Track accuracy, consistency, and reclassification rates together.

## 25. Risk Reporting by Taxonomy

The taxonomy enables aggregating the Risk Register by domain, category, and tags. Reports can display:
- Number of risks by domain and severity.
- Total exposure or risk rating per approved methodology.
- Number of risks exceeding appetite.
- High risks lacking an owner or treatment plan.
- Overdue risk actions by domain.
- Trends in new, closed, and reopened risks.
- Distribution by business service, asset criticality, and vendor.
- Risks linked to the same cause or common dependency point.

When aggregating, avoid:
- Summing ordinal scores as if they were monetary values.
- Counting a risk multiple times because it has multiple secondary categories.
- Comparing two periods using different taxonomy versions without mapping.
- Interpreting an increase in high-risk counts as worsening security without considering identification quality.
- Using low risk counts to conclude controls are strong.

Reports should state the taxonomy version, scope, data period, counting rules, and limitations. Primary category is typically used for non-duplicative totals; secondary mappings support cross-cutting analysis.

## 26. Complete Example: Classifying an Administrative Account Compromise Risk

### 26.1. Scenario Description

An enterprise uses the cloud to operate a payment platform. An administrative account was granted an MFA exception for legacy compatibility reasons, holds permissions across multiple subscriptions, and lacks full session monitoring. An attacker compromises the credentials, alters storage policies, and accesses customer data.

### 26.2. Scenario Analysis

| Component | Content |
|---|---|
| Assets | Administrative account, cloud tenant, storage, customer data |
| Cause | Prolonged MFA exception, overly broad permissions, weak session monitoring |
| Event | Administrative account compromised and used to alter configuration |
| Consequence | Data disclosure, service disruption, investigation cost, and notification obligations |
| Primary domain | IAM |
| Primary category | IAM-04 Privileged Access |
| Secondary category | TEC-01 Cloud Platform Governance; DAT-01 Data Access and Disclosure |
| Tags | ExternalThreat, CredentialCompromise, WeakAuthentication, ExcessivePrivilege, Cloud, CustomerData |
| Control references | MFA, PAM, JIT, access review, session logging, storage policy |
| Proposed owner | IAM Risk Owner coordinating with Cloud Platform Owner and Data Owner |

### 26.3. Rationale for Selecting Primary Category

IAM-04 is chosen because privileged accounts and permission governance are central to the scenario. Cloud and Data are important related domains, but duplicate risk records are not created merely to count the same event. If subsequent investigation reveals that the primary cause was a cloud policy misdesigned independently of the administrative account, a separate risk scenario may be opened and linked via common cause where appropriate.

### 26.4. Governance Actions

- Review and eliminate unnecessary MFA exceptions.
- Restrict permissions by subscription and job duties.
- Enforce PAM or JIT for privileged access.
- Enable session monitoring and policy-change alerting.
- Review data access rights and storage configurations.
- Check the scope of accessed data.
- Record residual risk and approve per authority matrix.
- Update the taxonomy if testing reveals unclear category boundaries.

## 27. Practice Exercise: Building a Risk Taxonomy Pack

Complete the following sections. Use the digital payment enterprise context from Section 2 or select an equivalent organization approved by the instructor.

### Part A — Charter and Scope

Draft a one-page charter containing:
1. Taxonomy objectives.
2. Target users.
3. Decisions to be supported.
4. In-scope risk types.
5. Out-of-scope risk types.
6. Related governance systems.
7. Sponsor and taxonomy owner.
8. Design principles and success criteria.

### Part B — Classification Tree Design

1. Select the primary classification axis.
2. Propose 8–14 domains fitting the scope.
3. Create 3–6 categories for each critical domain.
4. Create subcategories only where there is a clear need for distinction.
5. Assign stable IDs and parent IDs.
6. Check consistency across sibling branches.
7. Record secondary tags for causes, events, consequences, assets, and technology.

### Part C — Definition Dictionary

Select at least 12 categories and write:
- Name and ID.
- Definition.
- Inclusion criteria.
- Exclusion criteria.
- At least two examples.
- Domain owner or category owner.
- Related control or obligation links.

### Part D — Mapping Risk Scenarios

Use a minimum of 20 scenarios, covering:
- IAM and privileged accounts.
- Data and privacy.
- Cloud and configuration.
- Applications and APIs.
- Networks and connectivity.
- Suppliers and subcontractors.
- Phishing and malware.
- Compliance and contracts.
- Backup, recovery, and business continuity.
- People and processes.
- Physical and environmental.
- Changes and projects.

For each scenario, record:
- Risk ID and risk statement.
- Cause, event, and consequence.
- Affected assets or services.
- Primary domain/category.
- Secondary categories and tags.
- Classification rationale.
- Proposed owner.

### Part E — Quality Testing

1. Identify scenarios with no suitable category.
2. Identify categories with no examples or no owner.
3. Identify category pairs with overlapping definitions.
4. Check for duplicate IDs, wrong parents, and orphan nodes.
5. Have two people independently classify at least 15 scenarios.
6. Calculate the agreement rate and analyze disagreements.
7. Propose taxonomy or tagging guidance revisions.
8. Repeat testing with a new set of scenarios.

### Part F — Rollout and Governance Plan

Propose:
- Data structure in the Risk Register.
- Validation rules.
- Taxonomy change approval process.
- Migration approach when merging or splitting categories.
- Roles of taxonomy owner, domain owner, and data steward.
- Quality monitoring metrics.
- User communication and training plan.
- Effective date and review schedule.

## 28. Submission Deliverables Template

The submission pack should include the following tables or files:

| Deliverable | Minimum Content |
|---|---|
| 1. Taxonomy charter | Objectives, scope, users, and decisions |
| 2. Taxonomy tree | Domain, category, subcategory, ID, and parent |
| 3. Taxonomy dictionary | Definition, include/exclude, examples, and owner |
| 4. Risk scenario mapping | At least 20 scenarios with primary and secondary mappings |
| 5. Tag dictionary | Cause, event, impact, asset, and technology tags |
| 6. Quality test report | Coverage, overlap, agreement, and gaps |
| 7. Risk Register schema | Taxonomy fields and validation rules |
| 8. Governance procedure | Ownership, approval, versioning, and change control |
| 9. Rollout plan | Training, migration, communication, and rollout milestones |

Every classification decision requires rationale. If a scenario cannot yet be classified, record a gap and assignee rather than picking an arbitrary group just to complete the form.

## 29. Product Evaluation Criteria

The following 100-point rubric can be used:

| Criterion | Points | Indicator of Achievement |
|---|---:|---|
| Objectives and scope | 10 | Clear users, scope, and exclusions |
| Hierarchical structure | 20 | Sensible domains/categories, stable IDs, minimal overlap |
| Definitions and boundaries | 15 | Includes include/exclude criteria, examples, and owners |
| Scenario mapping | 20 | Diverse scenarios, consistent primary/secondary mapping, rationale present |
| Quality and testing | 15 | Coverage, overlap, agreement, and gaps analyzed |
| Risk Register integration | 10 | Schema, validation, and data links present |
| Governance and rollout | 10 | Owners, versioning, change control, and rollout plan present |

A high-scoring submission does not necessarily have the most domains. Quality lies in whether users can classify accurately, aggregated data is meaningful, and the taxonomy can be maintained without undue burden.

## 30. Acceptance Checklist

Before presenting the Risk Taxonomy Pack, confirm:

1. The taxonomy has approved objectives and scope.
2. The primary classification axis is clearly explained.
3. Sibling domains use consistent classification logic.
4. IDs are unique, stable, and have valid parents.
5. Every active node has a definition, inclusion, exclusion, and owner.
6. Causes, events, consequences, assets, and controls are separated from taxonomy domains.
7. Primary and secondary classification rules are clearly documented.
8. A single risk is not double-counted merely because multiple domains are involved.
9. The test scenario set covers critical domains.
10. Unclassified cases are logged as gaps with owners.
11. Duplicate or overlapping categories have been resolved.
12. Independent classification results have been compared.
13. The Risk Register stores taxonomy IDs and versions.
14. Reports have aggregation rules and interpretation limits.
15. The taxonomy change process has approvals and an audit trail.
16. Users receive guidance and know where to look up the dictionary.

## 31. Common Mistakes

- **Mixing multiple classification axes:** placing technology, cause, event, and consequence side-by-side without rules.
- **Creating too many domains:** reports fragment and users struggle to choose.
- **Overlapping categories:** the same scenario has multiple sibling choices.
- **Definitions merely repeating the name:** fails to distinguish scope.
- **Missing exclusion criteria:** fails to show boundaries with nearest neighbors.
- **Classifying solely by consequence:** obscures root causes and underlying governance capabilities.
- **Creating duplicate records per domain:** distorts risk counts and exposure levels.
- **Using names instead of IDs:** renaming breaks historical links.
- **Not storing taxonomy version:** unable to explain prior period data.
- **Forcing "Other" selection:** conceals taxonomy gaps.
- **Not testing with users:** tree looks logical on paper but fails in practice.
- **Lacking owners:** definitions go stale and disputes go unresolved.
- **Changing without migration:** historical reports lose comparability.
- **Measuring quality by node count:** many nodes do not equal good coverage.
- **Not linking to decisions:** taxonomy sits as a document without actual use.

## 32. Self-Check Questions

1. Why does a taxonomy not replace a Risk Register?
2. Why select a primary classification axis before creating domains?
3. How do causes, events, and consequences differ?
4. When a risk involves IAM, Cloud, and Data, how do you avoid double-counting?
5. When should a new subcategory be created?
6. Why does each node need inclusion and exclusion criteria?
7. What should be done when no category fits a scenario?
8. How does taxonomy versioning affect historical reporting?
9. What does the agreement rate indicate and what does it fail to prove?
10. Who is authorized to change taxonomy definitions and what evidence must be retained?

## 33. Extension Exercise

Select one of three situations:
- The organization expands services into a new country and must process data across multiple regions.
- The organization migrates critical systems to the cloud and hires a managed service provider.
- The organization launches partner APIs and expands cross-organization access.

Determine whether the current taxonomy covers the new scenarios. If changes are needed, present:
1. Affected domains/categories.
2. Why the current taxonomy is insufficient.
3. Proposed new nodes or tags.
4. Nearest categories to review for overlap.
5. Affected historical risk records.
6. Mapping approach and effective date.
7. Reviewers and approvers.
8. How quality will be measured post-change.

Building a Risk Taxonomy Pack helps an organization establish a shared language for identifying and managing risks. When the classification axis is clearly chosen, definitions have clear boundaries, scenarios are mapped consistently, and changes are governed by version, the taxonomy becomes a reliable foundation for the Risk Register, trend analysis, accountability assignment, and governance decisions.
