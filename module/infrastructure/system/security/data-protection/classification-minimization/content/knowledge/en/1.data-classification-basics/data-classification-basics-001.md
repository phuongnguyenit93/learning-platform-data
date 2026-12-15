# What Is Data Classification?

**Data classification** is the process of determining how sensitive and critical data is, and then assigning a **classification level** to decide how that data is collected, accessed, used, stored, shared, logged, copied, and deleted. The classification level is typically determined from the potential impact if the data is disclosed, misused, modified without authorization, or becomes unavailable when needed.

For example, a publicly published guide may be shared widely; an email address attached to a customer support request needs viewer restrictions; and an access key for a production system must be protected very strictly. All three are data, yet the consequences of exposure are not the same.

Within **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, classification is the starting point for designing protection policies and **data minimization**: knowing what you have, how sensitive it is, what purpose it serves, and who genuinely needs to use it. A classification label is only valuable when it leads to appropriate handling controls across the entire data lifecycle.

## 1. Why Is Data Classification Needed?

If all data is treated the same way, an organization easily falls into two traps: under-protecting sensitive data or applying heavy controls to information that could otherwise be public. Classification enables risk-based decisions rather than guesswork.

Key objectives include:

- **Proportionate protection:** restrict access, apply encryption, monitor, and control sharing according to sensitivity.
- **Reduced blast radius during incidents:** identify which data requires priority isolation, investigation, and response if a system is compromised.
- **Compliance support:** identify data subject to legal, contractual, or internal policy obligations; specific requirements depend on organizational context.
- **Reduced unnecessary collection and retention:** retain only data appropriate for a defined purpose and retention period.
- **Cross-team alignment:** developers, operations, security, customer support, and data owners share a common language when assessing risk.

Classification often focuses heavily on **confidentiality**, though criticality assessments may also consider **integrity** and **availability**. For instance, deployment configuration data may contain no personal data yet still require protection because unauthorized modification could disrupt the service.

## 2. How Does Classification Differ from Related Activities?

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Data discovery** | Where does data exist? | Finding customer tables, object storage, CSV exports, and logs. |
| **Data inventory** | What datasets do we own, who is responsible, and where does data go? | Cataloging tables, APIs, backup stores, owners, and sharing flows. |
| **Data classification** | What is the sensitivity/impact level of the data? | Determining that the support request table belongs to the Confidential level. |
| **Data labeling** | How is the classification level recorded and communicated? | Attaching the CONFIDENTIAL label to the dataset's metadata. |
| **Data handling** | How must the data be protected according to its label? | Allowing only authorized support staff to access it and masking email on other interfaces. |
| **Data minimization** | Which data is actually necessary for the defined purpose? | Not requesting date of birth when only an email is needed to reply to a support request. |

These activities link together in a chain. Without inventorying copies of a database, classifying the source table alone does not protect data residing in those copies. Similarly, applying labels without changing access permissions or logging behavior does not yet establish real security controls.

## 3. What Data Needs to Be Classified?

The scope extends beyond database tables. Anywhere data is stored, transmitted, or generated must be considered:

- **Structured data:** relational tables, transaction records, email columns, customer identifiers.
- **Unstructured data:** documents, images, chat content, file attachments, audio recordings.
- **Operational data:** application logs, traces, error messages, dumps, system observability data.
- **Data in exchange:** API requests/responses, export files, emails, queues, data sent to partners.
- **Derived data:** analytical reports, aggregated data, backups, test-environment copies, training datasets.
- **Technical secrets:** API keys, tokens, cryptographic keys, passwords, or authentication credentials.

A dataset may contain multiple fields with different sensitivity levels. For example, a support ticket table contains a routine ticket ID, a customer email, and an attached identity document. You can classify down to the **field level** for finer handling, but if read permission is granted on the entire table or all fields are exported into one file, **the export must be protected according to the most sensitive data it contains**.

The classification level also depends on **context**. An order ID may have low sensitivity on its own, yet it can help identify the buyer when joined with an accounts table. Combining large volumes of low-sensitivity data can sometimes create higher risk than individual records alone.

## 4. A Reference Classification Tier Model

No single label naming scheme applies to every organization. The four-tier model below is an example for learning and policy design; actual tier names, criteria, and controls must be approved by the organization.

| Level | Meaning | Examples | Typical Handling Guidance |
| --- | --- | --- | --- |
| **PUBLIC** | Information approved for public release; disclosing the approved version has low impact. | Published help pages, public announcements. | May be shared through official publishing channels; still control integrity and release workflow. |
| **INTERNAL** | Intended solely for internal work; disclosure may cause inconvenience or operational impact. | Routine operational guides, unpublished team org charts. | Authenticate users; restrict sharing within work scope. |
| **CONFIDENTIAL** | Disclosure or misuse may significantly impact customers, employees, or the business. | Support records containing personal data, unpublished contract details. | Role- and need-based access control, appropriate encryption, export/sharing controls, data masking on display. |
| **RESTRICTED** | Disclosure or abuse may cause exceptionally severe consequences. | Production secret keys, credentials, contextually sensitive identity documents. | Very restricted access, dedicated secrets management where appropriate, access monitoring, restrictions on copies and transfer channels. |

### What Should Level Selection Be Based On?

When classifying data, the accountable data owner should evaluate all of the following together:

1. **Consequences of exposure:** who could suffer harm, how severe is the impact, and how recoverable is it?
2. **Consequences of modification or loss:** to what extent could errors corrupt transactions, decisions, or operations?
3. **Personal identifiability:** does the information directly identify a person, or can it re-identify them when combined with other data?
4. **Applicable obligations:** are there legal, contractual, customer commitment, or internal policy constraints?
5. **Purpose and scope of use:** who needs the data, why is it needed, and is it transmitted to third parties or outside the current environment?
6. **Aggregation context:** individual records, aggregated data, and data joined across multiple sources may carry different risks.

For example, "personal data" is a **data attribute/category** to identify, not automatically synonymous with a single fixed classification level in every case. The specific level must be based on content, risk, and applicable policy. Conversely, an API key contains no personal data yet can still be RESTRICTED because an attacker could use it to access the system.

If the appropriate level has not yet been determined, conservatively apply protective controls temporarily and escalate to the **data owner** for a decision. Downgrading a classification level requires review and approval; it never happens automatically merely because data has been copied, encrypted, or partially masked.

## 5. Classification Example in a Real System

Suppose an application has features to publish FAQs and receive customer support requests.

| Data Asset | Illustrative Classification | Reason |
| --- | --- | --- |
| Reviewed and published FAQ article | PUBLIC | Approved for public release in its published version. |
| Draft internal support procedure | INTERNAL | Intended only for staff prior to publication. |
| Ticket containing customer-submitted email and message | CONFIDENTIAL | May contain personal information or private content. |
| Customer identity document photo attached to ticket | RESTRICTED | Higher risk due to contextually sensitive identification information. |
| Production access key for the ticket storage service | RESTRICTED | Key exposure may lead to unauthorized access or manipulation. |
| Log that accidentally contains a raw access token | RESTRICTED | Protection level is determined by actual content, not the name "log". |
| Monthly ticket count report without identifiers | INTERNAL; may be considered for PUBLIC | Must verify inference risk and publication approval before downgrading. |

Two important notes:

- **Encryption does not lower the classification level** of the underlying data. It is a safeguard applied to protect the data at its chosen level.
- **Masking (partial hiding) does not automatically turn underlying data into public data.** For example, a UI displays an email as "n***@example.com", while the source table still stores the full email. Only an independently evaluated, risk-reduced, and approved transformed version may carry a lower label.

## 6. Classification Workflow from Inventory to Policy Enforcement

~~~mermaid
flowchart TD
    A["Data discovery and inventory"] --> B["Identify owner and purpose"]
    B --> C["Assess content, impact, and obligations"]
    C --> D["Assign classification level and metadata"]
    D --> E["Apply level-based controls"]
    E --> F["Track copies and derived data"]
    F --> G["Review, retention, and deletion"]
    G -->|Change in purpose, content, recipients, or risk| C
~~~

**Step 1 – Discovery and inventory.** Identify data sources, formats, storage locations, transmission flows, processing environments, and copies. Record primary systems as well as logs, backups, export files, development, and test environments.

**Step 2 – Identify owner and purpose.** Each asset should have a **data owner** responsible for deciding usage, classification level, and retention period. Document the business purpose clearly; if you cannot explain why a field needs to be collected, that is a signal to consider removing it.

**Step 3 – Risk assessment.** Review the schema and appropriate content samples, affected parties, linkage potential, and impact of exposure or tampering. For sensitive data, only authorized personnel should inspect actual samples; the review process itself must follow access controls.

**Step 4 – Assign level and record metadata.** Store labels in an inspectable location, such as a data catalog, asset configuration, storage metadata, or data governance system. Labels must be bound to concrete assets rather than existing only in a general policy document.

**Step 5 – Apply controls.** Use the label to configure access control, data masking, sharing channels, log protection, rules on real data in testing, backup policies, and deletion plans.

**Step 6 – Track derived data.** Copies, exports, and joined datasets must be re-evaluated based on actual content. Until evidence justifies a downgrade, inherit the highest protection level among the input data included.

**Step 7 – Review on change and end of lifecycle.** Re-evaluate when new data fields appear, new purposes arise, partner integrations change, access permissions shift, or re-identification paths are discovered. When the need and applicable retention period expire, proceed with policy-driven deletion, accounting for backups and dependent systems.

### Metadata Example for a Dataset

The following metadata illustrates describing a label alongside purpose and ownership. Values are illustrative only; level names and policy IDs must match the conventions of the actual system.

~~~yaml
assetId: customer_support_tickets
dataOwner: customer_support
classification: CONFIDENTIAL
containsPersonalData: true
purpose: "Resolve customer support requests"
fieldClassification:
  ticketId: INTERNAL
  contactEmail: CONFIDENTIAL
  customerMessage: CONFIDENTIAL
  identityAttachment: RESTRICTED
allowedRoles:
  - support_agent
retentionPolicy: SUPPORT_TICKET_RETENTION
reviewTriggers:
  - new_data_field
  - new_purpose
  - external_sharing
~~~

If the system stores all fields in one table and a role is granted permission to read entire rows, detailed field-level labeling **is not sufficient to protect** the RESTRICTED field. Field-level controls, separate storage, or access design adjustments are required so the policy is enforced properly.

## 7. From Classification Labels to Data Handling

| Stage | Classification-Driven Decision | Applied Example |
| --- | --- | --- |
| **Collection** | Are all requested fields actually needed? | Collect only contact email and request content; do not ask for date of birth if it does not serve the purpose. |
| **Storage** | Who has access, and does data require encryption and isolation? | Restrict ticket read permissions, protect encryption keys, and secure the storage environment. |
| **Display/query** | Do users need to view full or partial values? | Unassigned staff see only ticket ID and status, not email or message content. |
| **Transfer and sharing** | Do recipients have authorization and a valid purpose? | Control CSV exports, return minimal fields from APIs, and send only to authorized partners. |
| **Logging/monitoring** | What information is permitted in logs? | Log error codes and correlation IDs; strip tokens and avoid logging raw sensitive content. |
| **Testing/development** | Can synthetic or safely processed data be used? | Generate synthetic tickets instead of copying production tickets to test environments. |
| **Backup/recovery** | Do copies retain corresponding labels and access rights? | Restrict accounts reading backups; define lifecycle, restore, and copy deletion rules. |
| **Retention and deletion** | How long must data be kept, and where must it be deleted? | Link retention policy IDs to tables, exports, log stores, and applicable copies. |

Classification and **retention** are closely related yet distinct decisions. A label answers "at what level must this data be protected?", whereas a retention policy answers "for how long is there a valid reason to keep this data?". Low-sensitivity data is not automatically kept indefinitely; highly sensitive data may also need to be retained for a defined period due to an applicable obligation. Avoid setting one blanket period for all assets if their purposes and obligations differ.

Deletion must account for primary records, extracts, caches, logs, and backups according to a defined procedure. For immutable backups, policy may require expiration/rotation mechanisms and restore controls; do not claim data has been deleted everywhere when only a row in the primary database has been removed.

## 8. Scenario Exercise: Adding Fields to a Support Form

A development team proposes the following fields for a support form: **email**, **issue description**, **date of birth**, **national ID photo**, and **order ID**. The current purpose is responding to routine delivery issues.

Work through the steps in order:

1. **Verify purpose:** email enables contact; issue description and order ID help locate the transaction. Date of birth and national ID photo have no clear justification in a routine support flow, so do not collect them by default.
2. **Classify the remaining data:** email, issue description, and order ID when linked to an account may be CONFIDENTIAL under the illustrative policy; if identity verification is genuinely required in a separate flow, the ID photo may require RESTRICTED with separate access controls and retention.
3. **Design the handling flow:** the API accepts only required fields; support agents view only assigned tickets; logs omit full request bodies; test data uses synthetic values; file attachments are controlled separately.
4. **Record the decision:** data owner, purpose, label, authorized accessors, sharing conditions, retention policy ID, and review trigger/schedule.

Key takeaway: **classification helps select the protection level, while minimization reduces the amount of data needing protection from the start**. Both activities must be designed together.

## 9. Common Mistakes

| Mistake | Why It Creates Risk | How to Correct |
| --- | --- | --- |
| "Applying the label is enough." | Labels do not automatically block access or logging. | Bind each level to technical controls and verification accountability. |
| "Data in test environments is always less sensitive." | Copies of real data still contain original information. | Use synthetic/mock data, or evaluated and approved sensitivity-reduction processing. |
| "Once encrypted, the classification level can be lowered." | Upon decryption or key compromise, the data carries the same impact. | Keep the source label and treat encryption as a protective layer. |
| "Only databases need classification." | Data also resides in logs, export files, queues, caches, and backups. | Track data movement flows and copies. |
| "Hiding a few characters means it is anonymized." | Data can still be re-identified via other fields. | Distinguish **masking**, **pseudonymization**, and **anonymization**; assess re-identification potential. |
| "All personal data has one fixed level." | Sensitivity depends on content, context, impact, and obligations. | Use consistent evaluation criteria with clear ownership. |
| "Classification only needs to happen once." | Data schemas, purposes, and recipients change over time. | Define review triggers and maintain label change history. |

### Distinguishing Masking, Pseudonymization, and Anonymization

- **Masking:** hiding or replacing part of the content upon display or when providing a copy; the underlying source data may remain intact.
- **Pseudonymization:** replacing direct identifiers with codes or substitute values; if lookup tables exist or combination enables re-identification, the data still requires commensurate protection.
- **Anonymization:** processing data so individuals are no longer identifiable by means reasonably likely to be used in the assessment context. Confirming sufficient anonymization requires evaluating re-identification risk, not merely deleting a name column.

Do not automatically assign PUBLIC to every "masked" or "anonymized" version. Reclassification decisions must be based on remaining content, joinability with other sources, purpose, and owner approval.

## 10. Self-Check and Completion Criteria

You understand the fundamentals of data classification if you can answer the following questions for **a specific dataset**:

1. Where does the dataset reside, and what copies and sharing flows exist?
2. Who is the owner, and what is the approved purpose of use?
3. If the data is exposed, altered, or lost, who is impacted and what are the consequences?
4. What classification level is assigned, and which fields or attachments require a higher level?
5. How does the label change access permissions, masking, logging, exports, and testing?
6. Are there fields that do not need to be collected, copies that do not need to be kept, and retention limits to enforce?
7. What events require the organization to re-review the label or perform deletion?

The **expected outcome** of a classification effort is not merely a list of labels: it is a data catalog with clear owners, explainable classification criteria, traceable labels, and corresponding handling rules. This forms the foundation for implementing masking, collection limits, sharing restrictions, retention, and protection of logs, copies, and test data throughout the entire lifecycle.
