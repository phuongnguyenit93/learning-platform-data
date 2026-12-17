# Risk taxonomy

In information security risk management, organizations often record many risks using inconsistent phrasing. One team may call a data exposure incident a security risk, another classifies it as an operational risk, while the legal department may treat it as a privacy or compliance risk. Without a unified classification scheme, it is difficult for an organization to aggregate exposure, compare across business units, identify trends, and assign remediation accountability.

A risk taxonomy is a structured risk classification system shared across the organization. The taxonomy provides categories and criteria to describe risks consistently, while allowing a risk to be viewed across multiple dimensions such as source, event, asset, affected objective, and impact type. A good taxonomy helps record creators select the right category, enables managers to understand the scope of responsibility, and allows leadership to aggregate information for decision-making.

This lesson presents the purpose, design principles, common risk categories in information security, how to distinguish classification dimensions, the tagging process, and how to maintain a taxonomy. A taxonomy must fit the organization's context, objectives, and risk appetite; the catalog in this lesson is a reference structure to adapt, not a mandatory list identical for every enterprise.

## 1. What is a risk taxonomy?

A risk taxonomy is a hierarchical or structured classification system describing the types of risks an organization wants to identify, assess, monitor, and report. Each category has a name, definition, inclusion scope, exclusion scope, and labeling rules. Broad categories can be subdivided into smaller subcategories so users can classify in detail while still aggregating at a high level.

For example, the “Technology and systems risk” category may include subcategories such as:

- Infrastructure and platform incidents.
- Software and configuration defects.
- Change and release management.
- Capacity, volume, and performance.
- Backup, recovery, and technical resilience.

When multiple records are classified under the same taxonomy, the organization can answer questions such as: which risk category is growing; which unit bears significant third-party risk; which services concentrate availability-impacting risks; which controls are being used to reduce a risk category; and which categories need review in the next review cycle.

A taxonomy is a tool for organizing knowledge and risk data. It does not determine severity on its own, does not replace likelihood and impact assessment, and does not decide the treatment option by itself. Two risks belonging to the same category can have completely different ratings, owners, root causes, and treatment measures.

## 2. Why does an organization need a unified taxonomy?

**Create a common language.** Different units may use different terminology to describe the same situation. Definitions and classification rules help curb arbitrary interpretation, especially when multiple teams update the risk register together.

**Aggregate and compare.** Leadership can view exposure by category, unit, service, or reporting period. Metrics are meaningful only when records are classified on a consistent basis.

**Clarify accountability.** Certain risk categories often align with specific specialist functions or objective owners. A taxonomy helps identify coordination points, though assigning an accountable owner for each individual risk must still be recorded separately.

**Support resource prioritization.** When risks related to identity management, vendors, or service recovery concentrate across multiple units, the organization can consider shared control programs, investments, or process changes.

**Identify trends and risk concentration.** A taxonomy enables tracking categories where incident volume, impact levels, or residual risk are rising. It also helps detect a common root cause affecting multiple services.

**Improve reporting and auditability.** Definitions, category codes, and change history provide traceability for how risks are classified, aggregated, and reported. Reviewers can verify which rule was used to classify a record.

## 3. Principles of taxonomy design

A useful taxonomy should adhere to the following principles:

1. **Aligned with objectives and context:** Risk categories must reflect the organization's objectives, assets, processes, obligations, and operating model. A digital service provider may need clear categories for data, platform, identity, vendor, and continuity risks.
2. **Clear definitions:** Each category must explain what belongs in it, what does not belong in it, and typical examples. Category names should be concise without being ambiguous.
3. **Consistent structure:** The same classification level should follow the same logic. Do not place categories by source on one branch, by impact on another branch, and treat them all as peer options.
4. **Minimize overlap:** Categories at the same level should have boundaries clear enough for users to pick a primary category. If a risk spans multiple categories, use secondary tags or additional classification dimensions instead of creating duplicate records.
5. **Detailed enough yet easy to use:** Overly broad categories lose information; overly narrow categories make selection difficult for record creators and fragment data. Create subcategories only when there is a specific governance, reporting, or accountability need.
6. **Stable and extensible:** A taxonomy should not change after every minor incident. However, it must have an update process when the business model, technology, obligations, or risk landscape changes.
7. **Traceable:** Each category needs a stable code, name, definition, parent category (if any), taxonomy steward, and effective date. When renaming or merging categories, preserve history so past reports are not misinterpreted.
8. **Tied to decisions:** Each category should have a clear purpose such as report aggregation, point-of-contact assignment, metric tracking, or trend analysis. Do not create categories just to make the list longer.

A taxonomy can have multiple tiers. For instance, tier 1 is “Technology risk”, tier 2 is “Change management”, and tier 3 is “Untested configuration changes”. Organizations should limit the number of tiers to match their scale and users' classification capability.

## 4. Common risk categories in information security

The catalog below is a reference structure for information security risk governance. Organizations can rename, merge, or split categories to fit their operations. Categories are not always mutually exclusive because a single risk may have multiple causes or impacts.

### 4.1. Governance, strategy, and operating model risk

This category relates to direction, policy, risk appetite, delegation of authority, and leadership oversight capability. Examples:

- Information security strategy fails to keep pace with business objectives or technology changes.
- Responsibilities across business units, IT, information security, and vendors are unclear.
- Risk appetite has not been translated into limits and action thresholds.
- Risk acceptance decisions are made without proper authority or lack evidence.
- The risk management program does not cover critical services or assets.

This category typically involves the board of directors, executive management, unit heads, the risk management team, and the information security function.

### 4.2. Information asset and data risk

This category focuses on identifying, owning, classifying, using, storing, sharing, retaining, and disposing of information. Examples:

- Lack of visibility into where sensitive data is stored or which systems it is copied to.
- Misclassification of data leading to inappropriate protection measures.
- Data being altered, lost, or disclosed without authorization.
- Data retained longer than needed or disposed of insecurely.
- Inconsistent data across systems, affecting the integrity of decisions.

When classifying into this category, specify the data type and lifecycle stage involved. Not every data error is a security incident; a data quality discrepancy may belong in this category if it creates risk to objectives or obligations.

### 4.3. Identity, authentication, and access control risk

This category relates to user identification, identity verification, provisioning, privilege usage, and access revocation. Examples:

- Privileged accounts are misused or compromised.
- Multi-factor authentication is not enforced for high-risk accounts.
- Access permissions exceed job duties or are not periodically reviewed.
- Accounts of departed employees remain active.
- Machine identities, API keys, or service credentials are exposed.

This category is commonly tracked using metrics such as the number of unreviewed privileged accounts, overdue access rights, access revocation time, and the percentage of critical systems enforcing appropriate authentication mechanisms.

### 4.4. Cybersecurity and external threat risk

This category focuses on external actions or events that can affect systems, data, and services. Examples:

- Phishing via email or messaging to steal credentials.
- Malware, ransomware, or vulnerability exploitation.
- Denial-of-service attacks disrupting online services.
- Intrusion through public interfaces, perimeter devices, or misconfigurations.
- Targeted attack campaigns aimed at staff or vendors.

Do not lump every information security risk into “cybersecurity”. An incident where an employee accidentally sends data to the wrong recipient may belong under people or data; if the event involves a cyberattack element, an external threat tag can be added as well.

### 4.5. Technology, system, and configuration risk

This category covers weaknesses or failures in hardware, software, infrastructure, platforms, architecture, and technical configurations. Examples:

- Exploitable software defects or libraries.
- Operating systems or network devices not patched on time.
- Insecure storage, network, or cloud service configurations.
- Processing capacity or volume unable to meet load.
- System changes causing compatibility errors or service disruption.

Distinguish technology risk from operational risk: a technical defect is a technical cause or event; an unapproved change process may be a process management cause. A record can capture one primary category and secondary tags to express the relationship.

### 4.6. Operational and process risk

This category arises from the design, execution, handoff, or monitoring of day-to-day processes. Examples:

- Provisioning, backup, or incident handling processes are not executed consistently.
- Tasks rely on manual steps prone to omission or data-entry errors.
- Inadequate segregation of duties.
- Change processes lack impact assessment and rollback steps.
- Monitoring activities fail to detect deviations promptly.

The operational category often intersects with technology, people, and third parties. Identify the primary cause per record and use secondary tags for the remaining aspects.

### 4.7. People and security culture risk

This category relates to competence, behavior, awareness, readiness, and integrity of personnel. Examples:

- Staff lack skills to recognize phishing or handle sensitive data.
- Operational mistakes cause information alteration or disclosure.
- Intentional abuse of access privileges.
- Shortage of qualified personnel for critical roles.
- Weak incident reporting culture causing warning signs to be hidden or addressed late.

When assessing this category, distinguish honest mistakes, capability gaps, error-prone processes, and intentional misconduct. Appropriate treatments may vary from improving process design and training to increasing monitoring or taking disciplinary action.

### 4.8. Third-party and supply chain risk

This category relates to vendors, partners, outsourcers, cloud platforms, and links across the supply chain. Examples:

- A vendor fails to meet contractual data protection requirements.
- A service depends on a single vendor or single infrastructure region.
- A vendor is compromised and becomes an entry path into the organization's systems.
- Lack of audit rights or evidence regarding vendor controls.
- Contract termination does not ensure account revocation and data destruction.

Third-party assessment must consider service criticality, data types processed, access rights, technical dependencies, substitutability, and exit options.

### 4.9. Privacy and personal data protection risk

This category focuses on how the organization collects, uses, shares, retains, and processes personal data. Examples:

- Collecting data beyond the defined purpose.
- Sharing data with inappropriate recipients or without a necessary basis.
- Failing to fulfill data subject requests.
- Unauthorized access to or disclosure of personal data.
- Inability to identify storage locations, retention periods, or data transfer flows.

Privacy risk can arise even without a cyberattack, such as poorly designed data collection processes. A personal data exposure incident may simultaneously carry data, cybersecurity, third-party, and compliance tags depending on the cause, event, and impact.

### 4.10. Legal, regulatory, and contractual risk

This category relates to the possibility of failing to meet statutory, regulatory, mandatory standard, or contractual obligations. Examples:

- Failing to meet incident notification or handling requirements within applicable deadlines.
- Non-compliance with customer security clauses or audit requirements.
- Failing to retain evidence required by contract or regulators.
- Regulatory changes occur while internal processes remain outdated.
- A vendor or business unit fails to meet committed obligations.

Do not treat every audit finding as a legal risk. A finding is evidence of a deficiency; analyze the obligation, cause, and consequence to assign the right risk category.

### 4.11. Availability, continuity, and resilience risk

This category relates to the ability to maintain or recover services during disruptions. Examples:

- Data center, cloud region, or connectivity outages.
- Incomplete backups or backups that cannot be restored.
- Untested business continuity and disaster recovery plans.
- Dependency on key personnel or a single point of failure.
- Actual recovery time exceeding committed targets.

This category should link to service criticality, recovery time objectives (RTO), recovery point objectives (RPO), and exercise results. Having backups does not mean the organization has proven its ability to recover.

### 4.12. Physical and environmental risk

This category covers site, equipment, and physical environment conditions that can affect assets or operations. Examples:

- Unauthorized persons entering server rooms or storage facilities.
- Lost, stolen, or vandalized equipment.
- Fire, flooding, temperature, or power issues affecting infrastructure.
- Paper records or storage media left unattended insecurely.
- Inadequate visitor access control or management of portable devices.

This category may be coordinated across information security, facilities management, occupational safety, and operations teams.

### 4.13. Project, change, and transformation risk

This category arises when delivering projects, changing architecture, migrating data, upgrading systems, or onboarding new services into operations. Examples:

- Information security requirements are not built into design from the start.
- Migrated data is incomplete, corrupted, or exposed during migration.
- Security testing is incomplete prior to release.
- Rollback plan is unfeasible.
- A project depends on a vendor or key personnel without a fallback option.

Project risks must be tracked throughout the lifecycle and then handed over to operational management when the service goes live. Project risks must not vanish from the register simply because the project closed.

### 4.14. Reputation and trust risk

This category reflects the potential loss of trust from customers, partners, employees, investors, or the public due to how the organization protects information and responds to incidents. Examples:

- A data incident causes loss of customer trust.
- Public statements regarding security posture do not reflect actual state.
- Inconsistent or delayed incident communications damage credibility.
- Partners terminate relationships because the organization fails to meet security requirements.

Reputation is often an impact or consequence of risks whose root causes sit in other categories. Therefore, consider carefully whether to use “reputation” as a primary category or strictly as an impact dimension in the organization's model.

## 5. Distinguishing classification dimensions

A common design mistake is putting concepts of different natures into the same dropdown list. For example, “vendor”, “ransomware”, “data loss”, and “financial loss” may respectively represent a source, an event, and an impact. They should not be treated as peer categories if the taxonomy has only one classification field.

To avoid confusion, organizations should define separate classification dimensions:

| Classification dimension | Question to answer | Examples |
|---|---|---|
| Primary risk category | Which governance domain does the risk belong to? | Technology, people, third party, privacy |
| Source or cause | What condition can create the risk? | Unpatched vulnerability, human error, vendor dependency |
| Threat | Which actor or factor can cause harm? | Attacker, malware, natural disaster, disgruntled employee |
| Risk event | What could happen? | Account takeover, data deletion, service outage |
| Affected asset or process | What could sustain impact? | Customer database, payment system, provisioning process |
| Impact type | Which aspect does the consequence affect? | Confidentiality, integrity, availability, financial, legal, reputation |
| Unit or scope | Where does the risk apply? | Business unit, data center, outsourced service |

One risk may have multiple values across different dimensions. For example: source is an unpatched vulnerability; threat is an external attacker; event is server compromise; asset is customer database; impact is data disclosure, service disruption, and legal obligations. The primary risk category might be “Technology and systems” or “Cybersecurity” depending on the organization's approved classification rules.

### 5.1. Risk category and impact type are not the same

A technology-category risk can still cause financial, legal, reputational, and operational impacts. Conversely, an availability impact can stem from a software defect, natural disaster, vendor failure, or human error.

Therefore, in reporting, separate “which category does the risk belong to?” from “what does the risk affect?”. If an organization uses impact as its primary grouping, document that model explicitly and avoid mixing it with a cause-based taxonomy.

### 5.2. Risk category and incident are not the same

An incident is an event that has occurred; a risk describes the possibility of a future event affecting objectives. An incident can provide evidence to update a risk assessment, but not every incident record needs to become a separate risk record. Organizations should link incident records to corresponding risks to preserve the relationship between loss data and governance.

### 5.3. Risk category and control are not the same

A control is a measure designed to modify the likelihood or impact of a risk. “MFA”, “encryption”, “backup”, or “awareness training” are controls, not risk categories. One control can help reduce multiple risks; one risk may require multiple controls.

## 6. Data structure and taxonomy codes

A taxonomy should be managed as a versioned data catalog. Each taxonomy entry can include:

| Field | Meaning |
|---|---|
| Category code | Unique and stable code, e.g., GOV, DATA, IAM, TECH, TPR |
| Category name | Display name in the language used by the organization |
| Parent category | Code of the parent category, if any |
| Definition | Brief description of what the category covers |
| Inclusions | Typical scenarios belonging to the category |
| Exclusions | Easily confused cases belonging to another category |
| Examples | One or more illustrative scenarios |
| Taxonomy steward | Role maintaining definitions and handling change requests |
| Status | Active, retired, or pending effective date |
| Version and effective date | When the change takes effect |

Category codes must remain stable even when display names are edited. Do not reuse a retired code for a different category, as doing so corrupts historical data. When merging or splitting categories, maintain a mapping table from old codes to new codes and record the effective date.

A risk record should have a primary taxonomy code and may carry secondary tags. For example:

| Classification field | Illustrative value |
|---|---|
| Primary category | TECH – Technology, systems, and configuration |
| Secondary category | IAM – Identity and access control |
| Source/cause | Unreviewed privileged access permissions |
| Event | Administrative account takeover |
| Asset | Order management platform |
| Impact | Data integrity, operational disruption, financial loss |
| Scope | Online sales service |

Organizations must clearly decide whether each record selects only one primary category or multiple categories. Allowing multiple primary categories can cause double counting when aggregating risk counts. A common approach is requiring one primary category for aggregation while allowing multiple secondary tags for multi-dimensional analysis.

## 7. Process for classifying a risk

The following process can be applied when logging a new risk or reviewing an existing record:

1. **Read the risk description:** Identify the cause, potential event, and consequence to objectives.
2. **Identify scope:** Record related services, assets, processes, units, locations, and third parties.
3. **Select classification dimensions:** Identify which field captures the primary category, which captures secondary tags, and which captures source, event, or impact.
4. **Select the primary category:** Base the choice on the taxonomy's definitions, inclusion scope, and precedence rules.
5. **Add secondary tags:** Capture related aspects to support querying and analysis without creating duplicate records.
6. **Check consistency:** Compare against classification guidelines and approved examples. If a case sits between two categories, document the rationale.
7. **Confirm with stakeholders:** Have the risk owner or governance point of contact confirm that the category reflects the context accurately.
8. **Maintain audit trail:** Record category code, classifier, classification date, taxonomy version, and change rationale if applicable.
9. **Review upon change:** Update when cause, event, asset, scope, or taxonomy structure changes.

Classification does not replace risk assessment. After categorizing, the organization still needs to assess likelihood, impact, existing controls, residual risk, and treatment decisions according to its methodology.

## 8. Worked example: Cloud data store access permissions

An enterprise stores customer data in a cloud storage bucket. During a review, the information security team discovers a user group has broader read permissions than required by their duties. If one user's account is compromised or a user accesses data improperly, data could be viewed or copied without authorization. Consequences could include complaints, disruption of data processing services, response costs, and legal obligations.

A risk statement can be written as:

“Because read permissions on the cloud data store are overly broad and not reviewed in a timely manner, individuals without a legitimate business need may access or copy customer data, leading to information disclosure, loss of trust, and regulatory handling obligations.”

The record can be classified as follows:

| Dimension | Classification |
|---|---|
| Primary category | IAM – Identity, authentication, and access control |
| Secondary category | DATA – Information assets and data; TECH – Technology and configuration |
| Source/cause | Excessive permission grant; ineffective access review |
| Threat | Misusing insider or compromised account |
| Event | Unauthorized access to or copying of customer data |
| Asset | Cloud customer data store |
| Impact | Data confidentiality, privacy, compliance, reputation, and financial |
| Scope | Customer service and data platform |

The risk owner may be the head of the unit owning the service; the data owner sets classification and usage requirements; the platform team operates access controls; the information security team advises and verifies; legal assists in assessing obligations. These roles are recorded in separate accountability fields rather than inferred solely from the taxonomy code.

The example also shows that selecting one primary category depends on organizational rules. If the taxonomy prescribes classifying by primary technical cause, TECH could be chosen as primary. If the organization prioritizes access and identity governance, IAM may be selected. What matters is that the rule is published, consistently applied, and explainable.

## 9. Governing and maintaining the taxonomy

A taxonomy needs a steward. Depending on the organizational model, this responsibility may sit with enterprise risk management, information security, or a risk data governance committee. The steward maintains the catalog, handles change requests, resolves difficult classification cases, and ensures teams use the same version.

A taxonomy governance process should define:

- Who can propose adding, editing, merging, splitting, or retiring categories.
- Who assesses the impact of changes on reports, systems, metrics, and responsibilities.
- Who approves changes and effective dates.
- How users are notified, guided, and trained.
- How legacy records are mapped to the new structure while preserving history.
- Review cadence and out-of-cycle review triggers.

Review triggers may include new services, mergers or acquisitions, service delivery model changes, onboarding new platforms or vendors, regulatory changes, major incidents, and emerging risk types.

Organizations should monitor taxonomy quality using metrics such as percentage of unclassified records, percentage using the “Other” category, frequency of category reassignments after review, percentage lacking definitions or owners, inter-unit consistency, and change request turnaround time. If the “Other” category grows rapidly, the taxonomy may be missing a needed category or classification guidance may be unclear.

When the taxonomy changes, never silently alter historical data. Store versions, effective dates, and mapping rules. Time-series reports must indicate which version is in use and whether legacy data has been remapped.

## 10. Common mistakes

- **Using a single list mixing multiple dimensions:** Sources, events, assets, and impacts are placed side-by-side, leaving users unsure what to pick.
- **Creating too many categories:** Overly granular categories cause inconsistent classification and fragmented reporting.
- **Overly broad category definitions:** Overlapping categories lead to arbitrary assignment depending on the record creator.
- **No primary category rule:** One record is counted in multiple categories without controlling for double counting in reports.
- **Using controls instead of risk categories:** Naming a measure like encryption or backup does not describe a risk type.
- **Using incidents instead of risks:** Tracking only past incidents while ignoring scenarios that could affect future objectives.
- **Lacking a taxonomy steward:** New categories are added arbitrarily, definitions go stale, and units use different versions.
- **Changing codes without preserving history:** Past reports lose traceability or get misinterpreted.
- **Assuming the taxonomy determines risk severity:** Two records in the same category still require separate assessments of likelihood, impact, controls, and residual risk.

## 11. Self-check

When designing or using a taxonomy, ask yourself:

1. Do the categories accurately reflect the organization's objectives and context?
2. Does each category have a clear definition, inclusion scope, exclusion scope, and understandable examples?
3. Do categories at the same level follow the same classification logic?
4. Are sources, threats, events, assets, and impacts captured in separate dimensions?
5. Does each record have a primary category for aggregation and secondary tags for multi-dimensional analysis?
6. Is someone accountable for maintaining the taxonomy and approving changes?
7. Are category codes and versions stored to trace historical data?
8. Do quality metrics detect spikes in the “Other” category or inconsistent classification?

**Applied exercise:** An organization uses a vendor-hosted HR management service. The vendor notifies the organization of a vulnerability in the authentication component; the organization must update the system, review access permissions, and determine whether employee data was accessed without authorization. Write a risk statement using the cause – event – consequence structure. Then select a primary category, at least two secondary tags, and fill in the source, threat, event, asset, impact, and scope dimensions. Explain which rule led you to choose that primary category and what information still needs verification.

A taxonomy delivers value when record creators can use it consistently, managers can aggregate and compare across it, and leadership can use the resulting insights to allocate resources and monitor risks. Therefore, the taxonomy must be defined, governed, versioned, and reviewed alongside changes in organizational operations.
