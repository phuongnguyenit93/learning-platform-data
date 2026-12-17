# Impact on Confidentiality

Impact on confidentiality is the degree of consequence when information is accessed, disclosed, used, copied, or lost from control by unauthorized parties. Impact does not depend solely on the number of exposed records. The type of data, level of sensitivity, personal identifiability, usage context, recipient scope, exposure duration, and consequences for stakeholders can all change the level of severity.

In information security risk governance, impact assessment helps an organization understand what could happen if a risk scenario materializes. For confidentiality, the organization needs to identify what information could be exposed, who could be affected, what the direct and indirect consequences are, which obligations are triggered, and what level of damage could occur. The results are used together with likelihood to assess risk, compare against risk appetite and risk tolerance, select treatment options, assign owners, and monitor residual risk.

## 1. What Do Confidentiality and Impact Mean?

Confidentiality is the property ensuring that information is accessed by or disclosed only to authorized individuals, organizations, processes, or systems. An event affecting confidentiality occurs when information reaches unauthorized hands, is misused, or is disclosed beyond the permitted scope.

Impact is the consequence to objectives, people, the organization, or stakeholders when an event occurs. In risk assessment, impact describes the severity of consequences; likelihood describes the probability or frequency of the event occurring. The two factors must be assessed separately before being combined to determine the risk level.

For example, a file containing customer data is accidentally sent to someone outside the organization. The event is unauthorized disclosure. Consequences may include customers being targeted by phishing, the organization having to investigate and notify under applicable obligations, remediation costs, and loss of trust. The number of files or records is one factor, but the level of sensitivity and potential for harm fully explain the consequences.

### 1.1. Forms of Confidentiality Loss

- **Unauthorized access:** an unauthorized person views data or accesses a system.
- **Unauthorized disclosure:** information is sent, published, or shared with unauthorized recipients.
- **Copying or extraction:** data is downloaded, photographed, exported as reports, or copied outside the control boundary.
- **Misuse:** a person with legitimate access uses the information for an unauthorized purpose.
- **Loss of information-bearing media:** devices, paper documents, or storage media are lost and may be accessed.
- **Exposure due to misconfiguration:** repositories, APIs, sharing systems, or backups are configured so that external parties can access them.
- **Information inference:** seemingly non-sensitive data, when combined with other sources, can reveal protected information.

Not every access is a breach. It is necessary to determine whether the accessing party is authorized, whether the purpose is legitimate, what data was viewed, and what scope was approved.

### 1.2. Distinguishing Confidentiality from Integrity and Availability

| Property | Key Question | Example Event | Common Types of Impact |
|---|---|---|---|
| Confidentiality | Who can view or receive the information? | Customer records are sent externally by mistake | Privacy violation, fraud, loss of trade secrets, notification obligations |
| Integrity | Is the information accurate and free from unauthorized modification? | Transaction data is altered | Wrong decisions, financial loss, disputes, inaccurate reporting |
| Availability | Is the information or service available when needed? | Database is encrypted, making it inaccessible | Disruption, service slowdown, lost revenue, uncompleted processes |

An incident can affect multiple properties simultaneously. For example, ransomware can expose data (confidentiality), modify or encrypt data (integrity), and render services inoperable (availability). Each dimension must be assessed so that consequences are not missed or the same damage double-counted.

## 2. Why Must Impact on Confidentiality Be Assessed Separately?

Disclosed information can create consequences quite different from disrupted or modified information. Once data has been copied externally, the organization may not be able to recover every copy. Consequences can continue to emerge after the vulnerability has been remediated, such as data being used for phishing, extortion, competition, or harm to individuals.

Assessing confidentiality impact separately helps the organization:

- Identify the data and groups of people that may be affected.
- Distinguish public, internal, confidential, and highly sensitive data.
- Estimate consequences for individuals, customers, employees, partners, and the organization.
- Identify legal, regulatory, contractual, and commitment obligations that may be triggered.
- Prioritize controls such as access control, encryption, data minimization, monitoring, and data loss prevention.
- Identify the risk owner, approval level, and residual risk level.
- Prepare response, investigation, notification, and trust recovery plans.

If record count alone is used as a proxy for impact, the organization may underestimate a small but highly sensitive dataset, or overestimate a large dataset that has already been legitimately made public. Context and potential for harm must be considered alongside scale.

## 3. Factors Determining the Level of Impact

No single factor determines the impact level. Multiple dimensions must be considered, and the rationale for each judgment must be documented.

### 3.1. Type and Sensitivity of Information

The more sensitive the information or the greater its potential to cause harm if exposed, the higher the potential impact generally is. For example:

| Information Type | Examples | Possible Confidentiality Consequences |
|---|---|---|
| Public | Published product information, press releases | Usually low if released within proper scope; may still have impact if released at the wrong time or with wrong content |
| Internal | Internal procedures, work schedules, routine operational documents | Operational disadvantage, facilitation of targeted attacks, or disclosure of information not intended for the public |
| Confidential | Contracts, unpublished financial reports, customer data, business plans | Financial, competitive, reputational, or contractual damage, or data protection obligations |
| Highly Sensitive | Authentication credentials, health data, biometrics, sensitive financial data, or strategic secrets | Fraud, identity theft, severe personal harm, system intrusion, or strategic damage |

Classification tier names and sensitive data categories must follow organizational policy and applicable regulations. It should not be assumed that all personal data carries the same impact level; data types, combinability, and processing context can vary significantly.

### 3.2. Volume and Scope of Affected Subjects

Scale can be measured by the number of individuals, accounts, records, transactions, organizations, or systems involved. However, volume is only part of the assessment. A single record containing administrative credentials can cause greater impact than thousands of low-sensitivity internal records.

Consider:

- How many individuals or organizations are affected?
- Does the data belong to one person, a small group, or a large customer base?
- How many records or data fields are exposed?
- How many systems, units, or countries are involved?
- Has the scope been verified, or is it only an initial estimate?
- Is the data likely to be further shared or copied?

### 3.3. Identifiability and Data Linkability

Information can cause greater impact if it is easily linked to a specific individual or organization. A dataset without direct names can still be identifiable when combined with phone numbers, locations, timestamps, customer IDs, or other public data sources.

When assessing, consider whether the data contains direct identifiers, indirect identifiers, pseudonymized data, or properly anonymized data. Pseudonymization is not synonymous with anonymization: if re-identification is still possible using a key or other data, the identification risk remains.

### 3.4. Context and Purpose of Use

Information may have low sensitivity in one context but be highly sensitive in another. A public employee directory on a website differs from an employee list containing shift schedules, work locations, and personal contact details. Published pricing information differs from an unpublished pricing strategy or customer-specific terms.

Ask what purpose the information was collected for, who is permitted to receive it, how recipients may use it, and whether disclosure alters the rights or position of stakeholders.

### 3.5. Exposure Duration and Post-Disclosure Controllability

How long data remains accessible affects the scope of consequences. A public sharing link active for a few minutes differs from a data repository left open for months. However, a short duration does not automatically make impact low if the data has already been downloaded or disseminated.

The assessment should examine:

- The duration during which the data could be accessed without authorization.
- Whether there is evidence that the data was viewed, downloaded, or copied.
- Whether links can be revoked, accounts locked, or copies deleted within the control boundary.
- Whether the data could have been saved on external devices or systems.
- Whether the information could continue to be used after the incident is handled.

### 3.6. Potential for Harm to Individuals

Consequences for individuals may include:

- Phishing, account takeover, or financial fraud.
- Identity theft or impersonation.
- Harassment, threats, discrimination, or reputational harm.
- Disclosure of health information, private life, or vulnerable circumstances.
- Loss of opportunities, impact on employment, or loss of entitlements.
- Personal safety risks if location, schedule, or contact information is exposed.

Impact should not be assessed solely by organizational cost. Impact on individuals can be severe even when the organization has not recorded direct financial loss.

### 3.7. Legal, Regulatory, and Contractual Obligations

Data disclosure may trigger requirements for assessment, recordkeeping, and notification to competent authorities, affected individuals, customers, or partners. Obligations and deadlines depend on the type of data, the organization's role, jurisdiction, contracts, and specific circumstances.

It should not be assumed that all incidents require the same notifications or have the same deadlines. Legal, privacy, and compliance teams must determine applicable obligations based on verified incident facts. Even when notification obligations have not yet been determined, potential impact still needs to be assessed.

## 4. Consequence Categories of a Confidentiality Breach

An information disclosure scenario can produce multiple consequences simultaneously. Categorization helps assessors look beyond financial damage alone.

| Impact Category | Content | Examples |
|---|---|---|
| Individuals and privacy | Harm to rights, interests, safety, or privacy of individuals | Identifying data is used for impersonation or fraud |
| Financial | Costs of investigation, remediation, support, compensation, disputes, or lost revenue | The organization must hire external investigators and provide customer support services |
| Legal and compliance | Breach of obligations, regulatory investigation, sanctions, or litigation | Failure to meet protection or notification obligations under applicable regulations |
| Contractual and partner | Breach of confidentiality commitments, data processing clauses, or service agreements | Customers demand audits, compensation, or contract termination |
| Reputation and trust | Customers, employees, investors, or partners lose trust | Customers churn after information is exposed |
| Competitive and strategic | Loss of trade secrets, negotiating leverage, or unpublished plans | Competitors learn product strategy or planned pricing in advance |
| Operational | Need to suspend processes, rotate credentials, or restrict services to contain consequences | Halting an integration to stop continued data exfiltration |
| Safety and security | Information is used for targeting, intrusion, or causing physical danger | System diagrams and administrative credentials are exposed, aiding subsequent attacks |

### 4.1. Direct and Indirect Impacts

Direct impacts appear close to the time of the event, such as investigation costs, account locking, access revocation, or support for affected individuals. Indirect impacts can persist longer, such as customer churn, reduced competitiveness, higher insurance premiums, litigation costs, or required changes to operating models.

Some consequences only emerge after a long period. For example, exposed credentials may be stored and used months later; trade secrets may be exploited after a competitor prepares a product; personal data may be used in prolonged phishing campaigns.

### 4.2. Immediate, Cumulative, and Cascading Impacts

- **Immediate:** occurs as soon as information is accessed or published.
- **Cumulative:** increases over time or with repeated use of the exposed information.
- **Cascading:** one disclosure leads to another event, for example an exposed network diagram helping an attacker identify target systems.

When building scenarios, causal relationships among consequences should be described to evaluate overall impact without double-counting the same loss across multiple categories.

## 5. Methodology for Assessing Impact on Confidentiality

Assessments should be structured, evidence-based, and clear enough for others to understand or reproduce the conclusions.

### 5.1. Assessment Process

```mermaid
flowchart TD
    A[Identify assets and information] --> B[Describe disclosure or unauthorized access scenario]
    B --> C[Identify affected subjects and scope]
    C --> D[Assess sensitivity and identifiability]
    D --> E[Analyze consequences by category]
    E --> F[Consider obligations and context]
    F --> G[Estimate impact level and record rationale]
    G --> H[Verify impact-reducing controls]
    H --> I[Determine residual impact and report]
```

Implementation steps:

1. **Identify assets:** data, systems, services, processes, or information requiring protection.
2. **Describe the event:** who can access or receive the information, how, and under what conditions.
3. **Define scope:** data types, number of records, individuals, organizations, systems, and locations potentially affected.
4. **Assess sensitivity:** review data classification, identifiability, purpose, context, and combinability.
5. **Analyze consequences:** evaluate impacts on individuals, finances, legal, contracts, reputation, competitiveness, and operations.
6. **Consider duration and controllability:** exposure duration, likelihood of copying/dissemination, and ability to restrict further use.
7. **Estimate impact level:** use a qualitative or quantitative scale approved by the organization.
8. **Review impact-reducing measures:** encryption, tokenization, data minimization, segmentation, and monitoring may reduce consequences under specific conditions.
9. **Record conclusions:** state the impact level, assumptions, confidence level, missing data, and confirming reviewers.

### 5.2. Building Clear Scenarios

Scenarios should show the link between cause, event, and consequence. For example:

"Because sharing permissions on a cloud storage repository were configured publicly, external parties can download customer records containing identifying information and transaction history, leading to phishing risks, privacy harm, response costs, and notification obligations under applicable regulations."

This scenario helps assessors identify the data, access path, potential recipients, consequences, and controls to examine. A phrase like "data leak" is too generic because it does not indicate what data, what scope, or what impact.

### 5.3. Distinguishing Potential Impact and Observed Impact

In pre-incident risk assessments, the organization estimates consequences that could arise if a scenario materializes. Once an incident has occurred, the response team needs to distinguish:

- **Potential impact:** consequences that could arise under the scenario, even without evidence that they have occurred.
- **Observed impact:** consequences verified by evidence, such as the number of records accessed or actual costs incurred.
- **Remaining potential impact:** consequences that have not yet appeared but remain possible because data was copied or disseminated.

Impact should not be concluded to be zero merely because no evidence of data misuse has been found. Not detecting exploitation activity differs from evidence proving the data was never accessed or copied.

## 6. Qualitative Scale

An organization may use a four- or five-level scale. What matters is that each level has sufficiently specific descriptions so that units classify consistently. The table below is a reference example and must be calibrated to organizational data classification, scale, obligations, and context.

| Level | Confidentiality Impact Description | Illustrative Example |
|---|---|---|
| 1 – Negligible | Low-sensitivity information, very narrow scope, low potential for harm, and rapid containment possible | A routine internal document is mistakenly sent to one verified recipient who does not share it further |
| 2 – Low | Exposure of internal information or a small amount of low-sensitivity data; limited impact manageable within the unit | An internal meeting schedule list is exposed without sensitive information or security details |
| 3 – Moderate | Confidential data or a small group of personal data is affected; requires investigation, support, and may trigger handling obligations | Several customer records are accessed without authorization, requiring fraud risk assessment and notification per applicable requirements |
| 4 – High | Sensitive data or large scope is disclosed; significant impact on individuals, operations, contracts, reputation, or compliance | A large customer dataset with identifying and transaction information is copied externally |
| 5 – Very High / Critical | Highly sensitive information or disclosure causing severe, widespread, irreversible consequences, or affecting critical objectives | Administrative credentials, large-scale sensitive data, or strategic secrets are disseminated with potential for prolonged harm |

### 6.1. Criteria for Differentiating Levels

Assessors should compare across several dimensions:

- **Sensitivity:** public, internal, confidential, or highly sensitive data.
- **Scale:** number of individuals, records, accounts, or units affected.
- **Harm potential:** degree to which it can lead to fraud, personal harm, competitive loss, or further intrusion.
- **Recoverability:** whether credentials can be revoked or rotated, or further use prevented.
- **Obligations:** which legal, regulatory, contractual, or notification obligations are triggered.
- **Duration:** whether consequences are short-term or prolonged, and whether data can be reused later.

If dimensions yield different levels, an organization-approved aggregation rule must be applied. For data carrying severe consequences for individuals or mandatory obligations, one very high impact dimension may determine the overall level even when the record count is small.

## 7. Quantifying Impact

Quantification helps compare options and estimate required resources, though not every confidentiality consequence can be converted into money. The organization should distinguish costs that can be estimated relatively directly from non-financial or hard-to-quantify impacts.

### 7.1. Estimable Cost Categories

- Forensic investigation, legal counsel, and specialist support.
- Containment, credential rotation, patching, and system reconfiguration.
- Notification, support, monitoring, or protective services for affected individuals when appropriate.
- Costs of handling inquiries, complaints, disputes, or compensation.
- Fines or financial obligations if determined according to regulations and specific circumstances.
- Lost revenue, customer churn, or partner relationship recovery costs.
- Costs of modifying processes, controls, and systems to prevent recurrence.

The same cost item must not be counted across multiple categories. For example, external investigator fees should be recorded only once in the aggregate model, even if they support both technical investigation and legal counsel.

### 7.2. Scenario-Based Estimation

Low, baseline, and high scenarios can be constructed. Each scenario clearly states assumptions about the number of affected individuals, data types, dissemination scope, investigation duration, support level, and business consequences.

| Scenario | Assumptions | Cost Categories to Consider |
|---|---|---|
| Low | A small group of low-sensitivity records sent in error; recipient is verified and cooperates with deletion | Limited investigation, revoking sharing permissions, deletion verification, and internal support |
| Baseline | A customer dataset accessed without authorization; scope requires investigation and potential notification | Forensics, legal counsel, notification, customer support, control enhancement, and inquiry handling |
| High | Large-scale sensitive data copied and disseminated; potential for fraud or extortion | Extended investigation, individual support, disputes, disruption, customer churn, legal proceedings, and architectural changes |

Figures must be based on historical data, vendor quotes, contracts, actual scale, and explainable assumptions. Arbitrary monetary values should not be assigned to reputation or personal harm to create an illusion of precision.

### 7.3. Non-Financial Impacts

Certain consequences should be described separately rather than forced into monetary conversions:

- Loss of privacy or control over personal information.
- Safety risks to individuals or vulnerable groups.
- Loss of professional secrets or trade secrets.
- Erosion of trust among customers, employees, or partners.
- Effects on competitiveness or relationships with regulators.

The organization can use a qualitative scale alongside cost estimates so leadership sees the complete picture of consequences.

## 8. How Can Controls Reduce Impact?

Some controls reduce the likelihood of an event; other controls reduce the scope or consequences if the event occurs. When assessing impact, clearly state which controls can limit consequences and the conditions required for them to be effective.

| Control | How It Reduces Confidentiality Impact | Conditions to Verify |
|---|---|---|
| Data minimization | Reduces the amount of data that can be exposed | Only necessary data fields are stored and shared; copies and secondary data are checked |
| Classification and labeling | Identifies data needing high protection and applies appropriate handling | Labels are accurate and maintained when data moves or is combined |
| Least privilege | Reduces the number of people or accounts able to access data | Permissions are reviewed, revoked, and restricted by job duty |
| Encryption at rest and in transit | Reduces readability of data when storage media or transmission streams are accessed without authorization | Keys are protected separately, not exposed alongside data, and encryption mechanisms are properly configured |
| Tokenization / masking | Reduces identifiability or usability of real data in environments not needing full data | Token mappings or original data are protected; methods fit the purpose |
| Segmentation and export limits | Limits the scope of data that can be accessed or extracted | Boundaries function properly and permission changes are monitored |
| DLP and monitoring | Detects or prevents unusual sharing, downloads, and data transfers | Rules are appropriate, alerts are acted upon, and there are no major blind spots |
| Credential revocation and rotation | Limits continued use of compromised accounts or secrets | Revoked across all related systems; active tokens, keys, and sessions checked |
| Response and containment | Reduces exposure duration and stops continued data access | Detection capability, on-call staff, and authority to act quickly enough exist |

Encryption does not automatically eliminate the impact of every incident. If decryption keys are exposed, data was read before encryption, or data is displayed to an unauthorized user through a legitimate application, confidentiality can still be compromised. Similarly, revoking a sharing link does not guarantee that already-downloaded copies disappear.

### 8.1. Inherent Impact and Residual Impact

In some methodologies, an organization records impact before considering controls and residual impact after accounting for controls capable of limiting consequences. The methodology must be clearly defined to avoid confusion with inherent risk and residual risk.

- **Pre-control potential impact (inherent impact):** consequences that could occur if the disclosure scenario materializes without accounting for the effectiveness of impact-reducing measures.
- **Post-control impact (residual impact):** consequences that could still occur when impact-reducing measures are implemented and operating effectively.

Not every control reduces impact. MFA primarily reduces the likelihood of unauthorized access; encryption with protected keys can reduce data readability if media is stolen. The mechanism of each control must be evaluated accurately.

## 9. Relationship Between Impact and Likelihood

Impact describes the consequences if an event occurs; likelihood describes the probability or frequency of the event occurring within a defined timeframe and context. A scenario with very high impact but low likelihood may still require priority if consequences exceed risk appetite or threaten critical objectives. Conversely, frequent events with minor consequences can be managed through operational controls and trend monitoring.

A risk matrix can combine the two dimensions to classify risk levels. Illustrative example:

| Likelihood \ Impact | Low | Moderate | High | Very High |
|---|---:|---:|---:|---:|
| Rare | Low | Low | Moderate | High |
| Unlikely | Low | Moderate | High | High |
| Possible | Moderate | Moderate | High | Very High |
| Likely | Moderate | High | Very High | Very High |

Matrices and colors are illustrative only. The organization must approve scales, combination rules, thresholds, and escalation rules. Ordinal numbers on a qualitative scale should not be multiplied as exact mathematical values if the scale lacks suitable quantitative properties.

## 10. Practical Example: Customer Data Exposure from a Cloud Storage Repository

An e-commerce company stores customer records and order history in a cloud data repository. A configuration change makes a storage bucket accessible from the Internet without authentication. The repository contains full names, contact addresses, purchase history, and certain account fields.

### 10.1. Scenario Description

Due to public access permissions, external parties can download customer data. If the data is copied, they can use the information to send targeted phishing messages, impersonate the service, or link it with other data sources to identify individuals.

### 10.2. Scoping and Consequence Identification

The assessment team needs to determine:

- Which data fields reside in the repository and their classification levels.
- How many records are stored in the exposed bucket.
- How long the misconfiguration persisted.
- Whether logs indicate that data was accessed or downloaded.
- Whether the data contains authentication credentials or highly sensitive data.
- Which individuals, customers, partners, and systems may be affected.
- Which notification or contractual obligations need evaluation by legal, privacy, and compliance.

### 10.3. Assessing the Impact Level

Assuming the data can identify customers and contains transaction history, the impact level may be rated High, even without evidence that the data has been used for fraud. The reason is that the data can cause harm to individuals, affect trust, and trigger handling obligations. If credentials or highly sensitive data are also found to be exposed at scale, the impact level may increase.

The conclusion must clearly state assumptions and confidence level. If logs are incomplete, the number of accessed records must not be assumed to be zero; the uncertainty range must be described and assessed under an appropriately conservative scenario.

### 10.4. Controls and Remediation

- Revoke public access and verify configurations across related storage buckets.
- Preserve logs and determine the scope and timeframe of exposure.
- Rotate keys or credentials if exposure is possible.
- Check copies, data exports, and synchronization pipelines.
- Coordinate with legal and privacy to determine notification obligations.
- Support affected customers according to the approved plan.
- Review configuration root causes, change management processes, and controls to prevent recurrence.

After controls are applied, the organization reassesses residual impact based on the actual scope of exposed data and the likelihood of continued use. Closing a vulnerability does not mean consequences have ended.

## 11. Impact Assessment Records and Evidence

A good impact record should let readers understand what data is affected, which consequences were considered, what rationale supports the rating, and what remains uncertain.

| Record Field | Required Content |
|---|---|
| Impact ID / Risk ID | Identifier linking to the risk register or incident record |
| Asset and owner | Data, system, service, and asset/data owner |
| Scenario | Cause, disclosure event, and expected consequences |
| Data type | Classification, data fields, and sensitivity level |
| Scope | Number of records, individuals, units, systems, and locations involved |
| Context | Processing purpose, recipients, duration, and how data could be used |
| Consequence categories | Individual, financial, legal, contractual, reputational, competitive, and operational |
| Impact level | Qualitative rating or quantitative estimate per approved methodology |
| Assumptions and uncertainty | Missing data, log limitations, unverified scope, and confidence level |
| Impact-reducing controls | Measures, owner, evidence, and effectiveness conditions |
| Residual impact | Consequences still possible after accounting for controls |
| Confirming reviewers | Risk owner, data owner, and participating specialist functions |
| Assessment date | Date of assessment and next review date |

Evidence may include data inventories, classification labels, data flow diagrams, access logs, DLP reports, permission configurations, contract records, investigation findings, legal assessments, and approval records. This evidence itself must be protected, as it may contain sensitive information or personal data.

## 12. Roles and Responsibilities

Impact assessment requires coordination among those who understand the data, those accountable for risk, and specialist functions.

| Role | Responsibility |
|---|---|
| Data / asset owner | Confirms purpose, data types, classification, value, and affected groups |
| Risk owner | Accountable for overall risk assessment, impact conclusions in the record, and treatment plan |
| Information Security | Analyzes unauthorized access scenarios, exposure paths, technical controls, and evidence |
| Privacy / Legal | Assesses impact on individuals, privacy, legal obligations, and notifications |
| Business / service owner | Identifies consequences for customers, services, revenue, and operations |
| Incident response team | Verifies scope, preserves evidence, performs containment, and updates incident details |
| GRC / Risk management | Provides methodology guidance, scales, consistency, and alignment with appetite/tolerance |
| Senior management | Decides on resources, risk levels, and escalations per authority |
| Internal Audit / Assurance | Independently evaluates processes and evidence within assigned scope |

The risk owner does not necessarily estimate every consequence alone. They must consult appropriate specialists and ensure conclusions are well-founded. When differing opinions exist regarding the impact level, the record should document disagreements, assumptions, and the authorized decision-maker.

## 13. Common Mistakes When Assessing Confidentiality Impact

- **Counting records only:** ignoring data type, identifiability, and consequences for individuals.
- **Equating impact with likelihood:** underestimating consequences merely because the event is considered unlikely.
- **Counting financial damage only:** ignoring privacy, personal safety, reputation, and obligations.
- **Assuming encrypted data is always safe:** failing to check key exposure, data displayed via applications, or unencrypted copies.
- **Assuming no evidence means no access:** mistaking monitoring limitations for proof of non-occurrence.
- **Ignoring combined data:** assessing individual fields in isolation while overlooking identifiability when data is joined.
- **Failing to distinguish pseudonymized and anonymized data:** underestimating re-identification capability.
- **Double-counting consequences:** counting the same investigation or remediation cost across multiple impact categories.
- **Omitting assumptions and confidence levels:** producing an impact level that appears certain despite incomplete data.
- **Assuming fixing the vulnerability erases consequences:** ignoring copied data and potential future use.
- **Not consulting legal and privacy:** drawing incorrect conclusions about obligations and notification deadlines.
- **Failing to update after investigation:** keeping the initial assessment unchanged even after scope or data types have changed.

## 14. Assessment Quality Self-Check

Before finalizing a confidentiality impact assessment, ask:

- Does the scenario clearly describe what information could be accessed or disclosed?
- Have data types, classification, and sensitivity levels been identified?
- Have volume, identifiability, and data combinability been considered?
- Have affected individuals, customers, partners, and systems been identified?
- Have direct, indirect, cumulative, and cascading consequences been analyzed?
- Have financial, legal, contractual, reputational, competitive, and personal safety impacts been examined?
- Has impact been separated from likelihood?
- Have exposure duration, data copies, and potential continued use been considered?
- Do the controls claimed to reduce impact actually reduce consequences in this scenario?
- Does the rating have clear rationale, assumptions, and confidence levels?
- Have the risk owner and specialist functions confirmed their respective parts?
- Are records and evidence properly protected and traceable?

Impact on confidentiality reflects the consequences when information loses secrecy, ranging from privacy harm to financial, legal, reputational, and strategic damage. A sound assessment progresses from specific data and context to plausible consequences, stating assumptions and controls capable of reducing impact. When results are linked to likelihood, risk appetite, risk tolerance, risk owners, and evidence, the organization has a defensible basis to prioritize protections and make accountable risk decisions.
