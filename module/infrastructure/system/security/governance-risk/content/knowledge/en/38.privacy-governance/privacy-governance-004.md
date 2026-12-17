# Privacy principles: foundational principles for protecting privacy

Privacy governance enables an organization to process personal information responsibly, transparently, and in alignment with defined purposes. Privacy principles serve as the foundation for designing processes, selecting controls, assigning responsibilities, and demonstrating that the organization has considered impacts on individuals throughout the data lifecycle.

In information security risk governance, privacy is closely connected to data security, yet the two concepts are not identical. Security focuses on preventing unauthorized access, use, disclosure, alteration, or destruction. Privacy also examines whether the organization should collect the data at all, why it is collected, within what scope it is used, with whom it is shared, how long it is kept, and how individuals can exercise their rights. A well-encrypted data repository can still violate privacy if the organization collects excessive information or uses data for unintended purposes.

The principles in this lesson form a common governance framework for organizations to apply. Specific legal obligations may vary by country, sector, data category, and organizational role. When applying them, always cross-check current regulations, contracts, and relevant internal policies.

## 1. Understanding privacy and personal data

**Privacy** relates to an individual's ability to control or be protected against the collection, use, sharing, and retention of information about themselves. Privacy is not merely about secrecy; how an organization combines data, draws inferences about a person, or uses information in a decision can also create significant impact.

**Personal data** is information associated with or capable of identifying an individual, directly or indirectly, depending on definitions in applicable rules. Full names, email addresses, phone numbers, customer IDs, location data, device IDs, or transaction details can become personal data when linked to a person. Data with names removed can still re-identify an individual if linkage keys remain or if it can be combined with other sources.

Certain data can pose higher risk because it reveals private aspects or can lead to discrimination, financial harm, or personal safety threats. Examples may include health information, biometrics, financial data, children's data, precise location data, or information about private life. Classification and protection obligations for these groups must follow specific rules and context.

Organizations should view privacy from the perspective of the person whose data it is. Ask whether an individual can understand what is being collected, why it is necessary, who will use it, how it could affect them, and how they can request assistance or exercise their rights.

## 2. Core privacy principles

Many privacy governance frameworks express principles under different names, yet commonly share the same themes: lawful and fair processing, transparency, purpose limitation, data minimization, accuracy, storage limitation, security, and accountability. Some frameworks also emphasize individual participation, sharing limits, and privacy by design.

### 2.1. Lawful, fair, and transparent processing

An organization must establish a permitted basis for processing data under applicable rules and act consistently with what it communicated or committed to individuals. Processing must be fair: not hiding true purposes, not creating unreasonable surprises, and not exploiting lack of awareness or a vulnerable position of the data subject.

Transparency means providing accessible, understandable, and timely information. A privacy notice should minimally explain:

- Which organization is responsible and how to contact it.
- Which categories of data are collected or generated.
- The purpose of each processing activity.
- The basis or condition permitting processing under applicable rules.
- Data recipients or categories of recipients.
- Retention periods or criteria for determining retention.
- Individual rights, how to submit requests, and how to complain.
- Data transfers outside the organization or abroad, if any and when notice is required.

Information must reflect reality. If an app collects location to offer a "nearest branch" feature, the notice should not merely say data is used to "improve service" when the organization also uses it for advertising or behavioral profiling. Generic wording makes it hard for individuals to understand what actually occurs.

Consent may serve as a processing basis in certain cases, but it is not always the sole or appropriate basis. When relying on consent, the organization must satisfy conditions under applicable rules, retain evidence, and provide ways to withdraw consent if required. Do not bundle consent across unrelated purposes or treat continued use of a service as consent to every processing activity.

### 2.2. Purpose limitation

Data should only be collected for specific, explicit, and legitimate purposes defined beforehand. Subsequent use must align with the original purpose or satisfy permitted conditions under applicable rules.

For example, an address collected for delivery does not automatically permit the organization to infer home residence, build behavioral profiles, or share with advertising partners. To use data for a new purpose, the organization must evaluate compatibility, processing basis, notice obligations, and impacts on individuals prior to deployment.

To enforce this principle, each system or processing activity should maintain a clear list of purposes. Access rights, APIs, reports, and data export workflows must tie to approved purposes. New usage requests must undergo review before data is reused.

### 2.3. Data minimization

Collect and process only data that is adequate, relevant, and necessary for the specified purpose. Organizations should review each data field rather than assuming data might be useful in the future.

For example, to send an electronic invoice, a system may require identifying details and an appropriate contact address. Birth dates, continuous location data, or phone contacts are typically unnecessary for this purpose. Collecting more increases protection costs, breach exposure, request fulfillment time, and incident obligations.

Minimization must apply to collected data, inferred data, copies, logs, and test data. A system might not ask users for a birth date yet still record it from another source; this principle must cover data generated internally or received from third parties.

### 2.4. Accuracy and currency

Personal data must be accurate and kept up to date when necessary for the processing purpose. Inaccurate information can cause an organization to send misdirected notices, deny services, misjudge an individual, or make unfair decisions.

Organizations should maintain workflows enabling individuals to check and request corrections, verify authoritative sources, and synchronize updates to receiving systems. When data is no longer accurate or needed, correct, supplement, restrict use, or delete it per applicable rules and policies.

Not all data requires continuous updates. Accuracy levels and verification frequency should fit the purpose. Delivery addresses need accuracy at delivery time; historical reporting data may require preserving transaction-time state while clearly recording timestamps and sources.

### 2.5. Storage limitation

Do not keep personal data longer than necessary for defined purposes unless a valid basis permits longer retention under applicable rules. Organizations need retention periods or criteria per data category, rather than letting data persist indefinitely because no one asked to delete it.

A retention policy should define:

- Purposes and retention periods for each data group.
- Events triggering retention countdowns, such as contract end or account closure.
- Mandatory retention mandates, disputes, or investigations that alter retention periods.
- Deletion, destruction, anonymization, or de-identification methods upon expiration.
- Handling of copies, backups, archives, and vendor-held data.
- Evidence confirming handling of expired data.

Data deletion must be designed realistically. If data in backups is only purged via overwrite cycles, define maximum persistence times, restrict access, and prevent expired data from being restored into active systems without policy handling.

### 2.6. Integrity and confidentiality

Personal data must be protected from unauthorized access, use, alteration, loss, or disclosure, as well as from inappropriate processing. Controls must be commensurate with sensitivity, scale, purpose, threats, and potential consequences.

Controls typically include least-privilege access, appropriate authentication, encryption, key management, logging, monitoring, environment segregation, backup, recovery testing, vulnerability management, and incident response. Security also requires ensuring staff view only job-necessary data, do not arbitrarily load production data into test environments, and do not transmit data via unapproved channels.

Encryption does not replace all privacy controls. If too many staff can decrypt or use data for unrelated purposes, privacy remains at risk. Therefore, security controls must accompany purpose limitation, minimization, and usage monitoring.

### 2.7. Accountability

An organization must be able to demonstrate how it complies with privacy principles. Accountability requires policies, roles, procedures, controls, and inspectable evidence.

Examples of evidence:

- Inventory of personal data processing activities and data flow diagrams.
- Privacy notices, versions, and proof of delivery.
- Records defining purposes and processing bases.
- Privacy impact assessments or risk assessments where needed.
- Change approvals, access controls, and access review results.
- Retention schedules, deletion logs, and vendor confirmations.
- Training records, individual requests, and incident responses.
- Review minutes, exceptions, risk acceptance decisions, and remediation plans.

Accountability is not merely having documents. The organization must prove controls operate, exceptions are managed, and authorized persons monitor results.

## 3. Individual rights and participation

Privacy principles aim to protect people, so individuals need ways to access information and submit requests regarding their data. Depending on applicable rules, rights may include being informed, access, rectification, deletion, restriction of processing, objection, obtaining a copy or data portability, and withdrawing consent when consent is the processing basis.

Organizations must determine which rights apply in each case and build request-handling workflows. A practical workflow typically includes:

1. Receive requests through a published channel and log receipt date.
2. Verify identity at an appropriate level, avoiding collecting unnecessary extra data solely for verification.
3. Identify relevant systems, purposes, processors, and data.
4. Assess scope of rights, exceptions, or retention duties under applicable rules.
5. Coordinate with business, technology, and vendor teams to execute.
6. Respond to the individual within applicable timelines and formats.
7. Retain evidence of decisions, actions, and provided information.

Do not promise that every deletion request will be carried out immediately. Some data may need to be retained under valid obligations or for dispute handling; the organization must assess grounds, limit scope, and clearly explain to the individual when needed.

## 4. Privacy by design and privacy by default

**Privacy by design** embeds privacy requirements into the design of systems, products, and processes from the start rather than waiting for complaints or incidents. **Privacy by default** configures default settings to process only the amount of data and access scope needed for the defined purpose.

For example, a new application can adopt these choices:

- Request location permission only when the user invokes a location-dependent feature.
- Do not enable public profile sharing by default.
- Do not collect contact lists if the core feature does not need them.
- Limit retention duration and access permissions for detailed logs.
- Use synthetic or de-identified data in development and testing environments.
- Let users view and manage privacy choices through an understandable interface.

Privacy by design must be built into development and change management processes. When proposing a new feature, product teams describe needed data; privacy and legal review purposes, processing bases, and notices; information security assesses controls; data owners approve scope; and operations monitors post-release.

## 5. Applying principles across the data lifecycle

Principles do not apply solely at collection. Organizations should check them at every stage of the data lifecycle.

| Stage | Privacy questions | Control examples |
|---|---|---|
| Design | Is personal data truly needed? What are the purpose and processing basis? | Privacy review before design approval; impact assessment when needed. |
| Collection | Is the individual clearly informed? Are fields necessary? | Minimal forms, contextual notices, processing basis checks. |
| Use | Is data used for the approved purpose and by authorized roles? | Role-based access, query limits, approval for new uses. |
| Sharing | Does the recipient need the data? Are basis and clauses appropriate? | Data processing agreements, recipient vetting, encryption, field limits. |
| Storage | Is data protected and kept for the right duration? | Encryption, access controls, retention schedules, copy reviews. |
| Deletion or anonymization | Has expired data been handled? Do copies still exist? | Deletion workflows, backup checks, completion evidence. |
| Request and incident handling | Can individuals exercise rights? Does the organization detect and handle incidents? | Data subject rights workflows, response plans, and required notifications. |

At each stage, identify accountable owners and evidence proving controls operate. If a system ingests data from multiple sources or sends it to multiple vendors, data flow diagrams help reveal overlooked copies and recipients.

## 6. Roles and responsibilities in privacy governance

Privacy is a shared responsibility, though that does not mean accountability belongs vaguely to everyone. Clear role assignments must reflect operations and the organization's legal structure.

| Role | Common responsibilities |
|---|---|
| Leadership or board of directors | Approve direction, risk appetite, and resources; review material privacy risks. |
| Business or product owners | Define purposes, data needs, customer impacts, and business decisions. |
| Data owners | Manage classification, quality, access permissions, retention, and sharing within scope. |
| Privacy function or privacy officer | Guide principles, review processing activities, support impact assessments, and track requests. |
| Legal and compliance | Interpret legal obligations, contracts, and regional or sector requirements. |
| Information security and technology | Design, deploy, and monitor security controls, access management, and incident response. |
| Human resources and training | Integrate privacy duties into hiring, training, and employee workflows. |
| Vendors or processors | Process data per instructions and contractual obligations, assist controls and incidents. |

In some models, the organization determines purposes and means of processing; in others, a service provider processes data under instructions. Specific legal labels and responsibilities depend on applicable rules and actual relationships. Contracts must clarify data scope, purposes, safeguards, subcontractors, individual request assistance, incident notification, retention, and deletion at service termination.

## 7. Practical example: loyalty program application

A retail enterprise wants to launch a loyalty program application. The initial proposal includes collecting full name, phone number, email, date of birth, purchase history, continuous location, and phone contacts to personalize offers.

The privacy governance team reviews against each principle:

| Principle | Questions and findings | Proposed adjustments |
|---|---|---|
| Lawful, fair, transparent | Do customers understand which data is used for points and which for marketing? | Separate purposes, provide clear notice, and identify appropriate processing bases per activity. |
| Purpose limitation | Are continuous location and contacts needed for point calculation? | Do not use these for the points program; evaluate location only for specific features needing it on a valid basis. |
| Minimization | Is full birth date needed to send birthday offers? | Consider storing only birth month or an attribute sufficient for offers, if aligned with purpose. |
| Accuracy | Phone numbers and emails change over time. | Let customers update details and verify changes appropriately. |
| Storage limitation | How long are purchase histories and inactive accounts kept? | Build retention schedules aligned with purposes, obligations, and relationship end criteria. |
| Security | Do store staff need to view full purchase histories? | Restrict permissions by duty, mask fields, and log access. |
| Accountability | How do we prove choices were reviewed? | Retain purpose records, impact assessments, approvals, notices, and access tests. |

After review, the team redesigns the app: account details include only fields needed to run the program; purchase history is used within disclosed scope; marketing choices are managed separately; location is requested only when the user actively invokes the nearest-store locator; and contacts are not collected as they are unnecessary for the program.

The team also defines workflows for account updates or deletion requests, data retention periods, marketing opt-out processes where applicable, and platform vendor obligations. This example demonstrates how applying principles during design reduces data requiring protection, lowers risk, and clarifies customer choices.

## 8. Privacy impact and risk assessments

When processing activities may pose significant risk to individuals, the organization should conduct a privacy impact assessment (or data protection impact assessment, depending on applicable frameworks). Assessments must take place early enough to influence design and deployment decisions.

An assessment typically examines:

1. Description of processing activity, purpose, data, individuals, and data flows.
2. Necessity and proportionality of each data category relative to the purpose.
3. Processing basis, notices, and how individuals exercise rights.
4. Risks to individuals, such as identity exposure, fraud, tracking, discrimination, financial harm, or loss of information control.
5. Mitigations and accountable owners.
6. Residual risk, approval decisions, and pre-launch conditions.

Privacy impact assessments must coordinate with information security risk assessments. Both overlap on data leaks, unauthorized access, and data loss, but the privacy lens focuses on consequences to individuals. An incident might cause no system outage yet still inflict severe harm on data subjects.

## 9. Translating principles into controls and evidence

Principles gain governance value only when translated into concrete requirements with owners and verification methods. The table below suggests how to connect principles to controls and evidence.

| Principle | Operational controls | Inspectable evidence |
|---|---|---|
| Lawful and transparent | Review purpose, processing basis, and notices before collection or purpose changes. | Approval records, notice versions, publication logs, and individual choice records when needed. |
| Purpose limitation | Approve purposes by system; review new data usage requests. | Processing inventory, change tickets, approvals, and query logs. |
| Minimization | Review data fields, restrict APIs, and remove unneeded attributes. | Design docs, form review outputs, and data schemas. |
| Accuracy | Enable updates and handle data correction requests. | Change logs, processing times, and sync results. |
| Storage limitation | Automate retention periods; delete or anonymize expired data. | Retention schedules, deletion job reports, and vendor confirmations. |
| Security | Authorization, encryption, monitoring, and incident management. | Permission matrices, access review results, configs, and test records. |
| Accountability | Role assignment, training, periodic reviews, and exception management. | RACI, training logs, review minutes, and remediation plans. |

When selecting monitoring metrics, organizations can track percentage of processing activities with complete records, percentage of systems with retention schedules, overdue individual requests, accounts with data access exceeding duties, percentage of vendors completing reviews, or unremediated exceptions. Metrics require definitions, data sources, owners, alert thresholds, and breach actions.

## 10. Data sharing and vendor management

Sharing data increases the number of storage locations, people with access, and complexity of exercising rights or deleting data. Before sharing, an organization should determine:

- Does the recipient truly need the data for the specific purpose?
- Can less data, anonymized data, or reference IDs be sent instead of direct identifiers?
- Have roles and responsibilities of all parties been defined?
- Do contracts govern purposes, security, subcontractors, retention, deletion, audits, and request assistance?
- Is data transferred across borders or into environments with different legal requirements?
- Are mechanisms in place for monitoring, reassessment, and ending access upon contract termination?

Vendor agreements must reflect actual processing operations. A generic security clause cannot clarify who answers individual requests, who notifies on incidents, where data is stored, or when it must be deleted. Organizations must retain due diligence records, periodic review outcomes, and issue remediation evidence.

## 11. Handling personal data breaches

Personal data breaches may involve unauthorized access, disclosure, alteration, loss, or processing of data. When indicators appear, the organization must coordinate information security incident response with privacy workflows.

Governance steps typically include:

1. Receive alerts, log discovery time, and assign a coordinator.
2. Scope potentially affected systems, data, individuals, and recipients.
3. Stop ongoing unauthorized access or disclosure while preserving evidence.
4. Assess data categories, number of individuals, sensitivity, and potential consequences.
5. Determine notification duties to authorities, individuals, customers, or partners under applicable rules and contracts.
6. Deliver notifications per proper authority and deadlines if obligated.
7. Remediate root causes, support affected individuals, and monitor residual risk.
8. Retain records of decisions, evidence, notifications, and post-incident lessons.

Do not wait for every technical detail before starting impact assessments for individuals. Initial facts may be incomplete; update assessments as new evidence arrives and meet applicable deadlines. Notifications and their content must be decided by authorized personnel based on rules, policies, and specific context.

## 12. Common mistakes

**Equating privacy with security.** Encryption and authorization are vital, yet they do not resolve excessive collection or purpose misuse. Both the reason for and method of processing must be evaluated.

**Treating lengthy notices as transparency.** Wordy but hard-to-understand notices do not help individuals grasp processing activities. Use clear language, structure by purpose, and deliver information at the right moment.

**Collecting data because it might help later.** Data without a clear purpose increases costs and risks. Each data field needs a justification of necessity and an accountable owner.

**Treating consent as the solution for everything.** Consent does not fit every context and does not replace fairness, transparency, purpose limitation, or security. Determine the right processing basis under applicable rules.

**Lacking concrete retention periods.** Indefinite data persistence amplifies incident impact and complicates individual request fulfillment. Establish retention schedules, deletion workflows, and copy handling.

**Failing to monitor vendors.** Data may remain inside processor or subcontractor systems. Enforce clear clauses, due diligence, and confirmation evidence.

**Evaluating privacy only after product completion.** At that point, changes are costly or delay timelines. Embed reviews into ideation, design, procurement, and change management.

**Failing to retain evidence.** An organization may operate controls yet lack proof of who approved, when checks occurred, and what results showed. Retain appropriate records and protect those records themselves.

## 13. Checklist for applying privacy principles

### Before processing data

- [ ] Processing purpose is specifically defined and has an appropriate basis.
- [ ] Data categories and relevant individual groups are identified.
- [ ] Each data field has a justified necessity.
- [ ] Privacy notice reflects actual operations.
- [ ] Party roles and responsibilities are assigned.
- [ ] Need for a privacy impact assessment has been considered.

### During data processing

- [ ] Data is used solely for approved purposes or reviewed new purposes.
- [ ] Access permissions fit job duties and are periodically reviewed.
- [ ] Data is protected in storage, transmission, and processing environments.
- [ ] Mechanisms exist to update data and handle individual requests.
- [ ] Vendor sharing has valid basis, limits, and appropriate clauses.
- [ ] Exceptions and changes are approved, recorded, and tracked.

### When processing purpose ends

- [ ] Retention period has expired or termination trigger has occurred.
- [ ] Data is deleted, anonymized, or retained further under an identified valid basis.
- [ ] Copies, backups, and vendor-held data are handled per policy.
- [ ] Completion evidence exists and is confirmed by an accountable owner.
- [ ] Privacy records and metrics are updated.

### When a request or incident occurs

- [ ] Intake channel and coordination owner exist.
- [ ] Identity and request scope are appropriately verified.
- [ ] Obligations and deadlines under applicable rules are checked.
- [ ] Impacts on individuals are assessed and updated per evidence.
- [ ] Decisions, notifications, actions, and outcomes are logged.

## 14. Embedding privacy principles into governance programs

To make principles part of daily operations, integrate them into running mechanisms: risk management, change management, product development, procurement, data management, audits, and incident response. Each principle must become testable requirements with owners, tracking metrics, and evidence.

An implementation roadmap can start by inventorying processing activities and data flow diagrams; defining purposes, data groups, recipients, and retention periods; assessing gaps against principles; prioritizing high-impact activities for individuals; building controls and assigning duties; and then testing effectiveness and updating alongside changes.

Privacy is not a one-time review left untouched. New products, new purposes, new data, new vendors, or shifting threats can alter risk. Maintaining reviews, listening to individual requests, and keeping evidence helps organizations protect people, strengthen trust, and support information security risk governance decisions.
