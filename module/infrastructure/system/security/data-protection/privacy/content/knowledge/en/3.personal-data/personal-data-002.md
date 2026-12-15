# Direct Identifiers

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **direct identifiers** are and why identification depends on the processing context.
2. Distinguish direct identifiers from indirect identifiers, pseudonymized data, and properly anonymized data.
3. Identify fields capable of identifying an individual in forms, databases, APIs, logs, reports, and partner systems.
4. Apply principles of purpose limitation, collection minimization, transparency, sharing governance, retention, deletion, and exercising data subject rights.
5. Propose **Privacy by Design** and technical protection measures for data with direct identification capability.

> **Key message:** Direct identifiers are information that enables recognizing or determining a specific person without, or with very little, auxiliary information in the context of use. Because they can link behaviors, profiles, and transactions to a human being, this type of data must be processed strictly for its intended purpose, within the necessary scope and duration, and with appropriate safeguards.

## 2. What Are Direct Identifiers?

### 2.1. Practical concept

A **direct identifier** is data that can directly identify, point to, or relate to a specific individual in a defined context. Such information may be an identifier issued by a government agency or organization, contact details tied to an individual, or a characteristic that enables recognizing that person.

For example, in a customer management system, a national ID number can point to a specific person. In a login system, a verified email address linked to a single account can allow authorized staff to identify the account owner through the profile. In a small membership roster, a full name accompanied by context may also suffice to recognize a person.

The concept of **“direct” must be evaluated in context**. One should not apply a rigid list across all organizations, countries, or datasets:

- A full name may suffice to identify someone in a class roster of 20 learners, but fail to reliably distinguish two people with the same name in a city.
- A customer code may be meaningless to outsiders, yet directly pull up a personal profile for staff with lookup system access.
- An email address may be a personal address, a shared family address, or a generic company mailbox. One must check which individual it actually links to and how identification can occur.
- A clear facial photo may suffice to recognize someone under specific circumstances; a photo taken from behind or at low resolution may be insufficient on its own.

**Do not equate “direct identifier” with “globally unique identifier in all situations”.** The ability to recognize a person may rely on information, lookup permissions, and data available to the processor.

### 2.2. How do direct identifiers fall within privacy protection?

Direct identifiers are typically a form of **personal data**, because they can tie processing activities to an identified or identifiable individual. However, not all personal data are direct identifiers: search history, location, access behavior, or combinations of attributes may only identify a person when combined with other data.

In privacy protection, the issue is not just keeping names or ID numbers secret. Organizations must consider **why that data exists, what it is used for, who can view it, whether it is sent to other systems, how long it is kept, and how the data subject can exercise their related rights**. These decisions must be built into product design and workflows from the outset.

## 3. Identifying Categories of Direct Identifiers

| Category | Examples | What to Watch Out For |
| --- | --- | --- |
| **Authority-issued identifiers** | National ID number, passport, driver's license number | Usually carry high profile-linking value; do not collect scans or full numbers merely for convenience |
| **Contact information tied to a person** | Personal email, personal phone number | May serve for profile lookup, contact, or login; identifiability depends on actual usage and linkage |
| **Name-based identification** | Full name, full name with organization/title | Names are not always unique; combining with context often increases identifiability |
| **Customer/user identifiers** | Member code, patient ID, employee ID, lookup-capable `user_id` | Can directly identify in systems with a mapping table even if outsiders do not understand the code |
| **Visual/audio identifying traits** | Clear portrait photo, recognizable voice | Depends on quality, context, and matching capability; biometric data used for recognition may need special protection |
| **Transaction data explicitly tied to recipient/owner** | Appointment booking code mapping directly to full name, invoice with name and contact number | An order ID is not always self-identifying, but authorized lookup staff can determine the profile owner |

**Several cases require careful evaluation before labeling “direct”:** home address, license plate, IP address, cookies, device ID, GPS location, date of birth, occupation, age–gender–region combinations. They can be personal data and may identify directly or indirectly depending on context; one should neither assume all of them are always direct identifiers nor assume they are harmless.

### 3.1. Examples by identifiability

| Data Value | Contextual Assessment | Appropriate Handling |
| --- | --- | --- |
| An individual's national ID number | Typically a direct identifier with high linkability | Collect only with valid need and basis; restrict storing full copies and access permissions |
| `nguyen.a@example.test` tied to a verified account | Can be a direct identifier within the account system | Control usage as a lookup key; avoid exposure in error messages, logs, and URLs |
| “Nguyễn Văn A” in a database of millions of customers | May not suffice to identify a unique person | Still protect as personal data; avoid guessing identity from name alone |
| `customer_8492` with an internal mapping table to the account owner | Directly identifiable to persons/systems authorized to look it up | Protect the mapping table, enforce permissions, and limit propagation of the ID across systems |
| “Age 31, in District X” | Usually does not directly identify a person on its own | Assess combinability with other data; reduce detail if only statistical reporting is needed |
| Random ID with no mapping table and not reasonably traceable | Can sharply reduce identifiability | Assess re-identification, linkage via event history, and auxiliary data before treating as anonymous |

### 3.2. Do direct identifiers equal sensitive data?

**No.** “Direct identifier” describes **the ability to determine who the data belongs to**; “sensitive” describes **the nature of the data and the degree of harm upon improper processing**. These two properties may overlap but are not identical.

For instance, a personal email often identifies a person yet is not always classified as sensitive data across all legal systems. Conversely, health status or religious beliefs can be especially sensitive even when stored under a profile code without displaying a name. Official ID numbers and biometric data used for identification may face strict specific requirements depending on applicable law.

When assessing a data field, examine two questions separately: **(1) can it identify a person? (2) if disclosed, misused, or combined with other information, how severe is the impact on them?**

## 4. Distinguishing from Indirect Identifiers, Pseudonymization, and Anonymization

### 4.1. Direct identifiers and indirect identifiers

**Indirect identification** occurs when information is insufficient to single out a person on its own, yet can determine that person by combining with other sources or attributes. Example: a series of visits, frequent nighttime movement history, and work hours can gradually reveal a specific person even without storing their full name.

| Criterion | Direct Identifiers | Indirect Identifiers |
| --- | --- | --- |
| How identification works | Data or a simple lookup in the relevant context points to an individual | Requires linkage, inference, or combining with other data sources |
| Typical examples | ID document number; email tied to a verified account | Combination of behavior, residential area, schedule, device, and time |
| Risk | Easy to tie actions/profiles to a person, easy to look up and join data | Can re-identify from data that appears non-identifying |
| Priority controls | Reduce identifier fields, reduce authorized users, separate mapping tables | Reduce granularity, limit data joinability, evaluate re-identification |

**An identifier can change classification when context changes.** For example, a device ID initially looks like a technical string; if the system holds a table `device_id → user_id → phone number`, that code can easily identify the account owner for anyone with lookup access.

### 4.2. Pseudonymization

Pseudonymization replaces directly identifying information with a code or alternate label, while keeping the auxiliary information needed to re-link separate with appropriate safeguards.

For example, a research team receives data with `participant_id = "P-2048"` and only an authorized unit accesses the mapping table from `P-2048` to identity. This design reduces the number of people seeing direct identifiers, yet the data can still be linked back to a person. Therefore, **pseudonymization generally does not remove data from personal data protection scope**.

A `user_id` or UUID replacing an email is also **not automatically** safe pseudonymization if every system knows how to look up the UUID to an identity, or if the UUID is used consistently across multiple contexts making behavioral linkage effortless.

### 4.3. Anonymization

Anonymization aims to render individuals no longer identifiable by means reasonably likely to be used in the relevant context. Evaluation must account for auxiliary data, linkability, and re-identification, not merely deleting the `name` column.

**Example:** A report “2,420 registrations this month” without identifiers or record-level data may suit statistical purposes with lower risk. However, a table of “registrations per minute per tiny location” can expose individuals when each cell holds only one person. Aggregated data still requires granularity assessment.

### 4.4. What problems do encryption, hashing, and masking solve?

| Measure | What Does It Do? | Do Not Misunderstand |
| --- | --- | --- |
| **Encryption** | Prevents parties without the key from reading data in transit/at rest | Data does not lose its personal nature if it can still be decrypted, used, or linked |
| **Hashing** | Converts a value into a digest for matching or password storage using appropriate techniques | Deterministic hashing of emails/phone numbers can be guessed or matched against common lists; not inherently anonymous |
| **Masking** | Reduces exposed information on screens, reports, printed slips | Original data still exists behind the scenes; other privileged users or logs may still see the full value |
| **Tokenization** | Replaces identifiers with tokens and manages the mapping table separately | If the token can be looked up to a person, identifiability persists and requires control |
| **Deleting unnecessary data** | Eliminates the source of identification and processing-purpose risks | Must account for backups, logs, analytics warehouses, and recipient systems |

## 5. Why Do Direct Identifiers Require Special Attention?

A direct identifier can become a **join point** across multiple datasets. For instance, a phone number is used as a lookup field across purchase profiles, support history, ad campaigns, and delivery records. Even if each system stores data in different places, sharing the phone number enables linking all behaviors to one person.

Common risks include:

1. **Identity theft or impersonation:** ID document numbers, contact details, and linked data can be exploited in phishing or account takeover scenarios.
2. **Harassment and unwanted contact:** Leaked emails, phone numbers, or addresses can lead to spam, nuisance calls, or other intrusive behavior.
3. **Out-of-purpose profile linking:** The same identifier appearing across different services can produce a detailed profile of personal life.
4. **Disclosure of sensitive relationships or information:** Tying names or phone numbers to medical, financial, or personal situations can cause harm far beyond leaking a single contact field.
5. **Unauthorized lookup or inference:** Search APIs by email or phone number may inadvertently reveal whether someone has an account, used a service, or belongs to a specific user group.
6. **Difficulty deleting thoroughly:** Identifiers are often copied into logs, exports, support systems, analytics tools, and partners, complicating retention management and deletion requests.

Not every scenario carries the same level of risk. One must consider **data type, scale, accuracy, linkability, purpose, accessing parties, and impact on the identified person**.

## 6. Identifying Direct Identifiers in a Real System

### 6.1. Do not look only at the `users` table

Direct identifiers can exist in many locations outside the profile database:

| Location | Common Examples | Questions to Check |
| --- | --- | --- |
| Registration forms | Name, email, phone number | Which fields are mandatory? Is verifying all of them truly needed? |
| Customer and order tables | `user_id`, recipient address, contact number | Which tables can look up from ID to person? Are access permissions appropriate? |
| APIs and URLs | `/users/{email}`, `phone` parameters, profile payloads | Could they inadvertently leak via access history, proxy logs, or shared links? |
| Logs and error tracking tools | Headers, query strings, request bodies, error details | Are emails, access tokens, or document scans being logged? |
| Analytics warehouses and reports | Email or phone number as data join keys | Can an isolated ID or aggregated figures be used instead? |
| Customer support systems | Contact history, attachments, ID photos | Do staff need to view full data, and for how long? |
| Backups and exports | Customer CSVs, snapshot copies | Are there appropriate access controls, expiration, and deletion processes? |
| Processing partners | Delivery carriers, payments, email/SMS | Have data fields and purposes been strictly limited? |

### 6.2. Data flow mapping

Suppose a delivery application needs name, contact number, and address to deliver an order. A minimal data flow can be represented as follows:

```mermaid
flowchart LR
    A[Customer enters information] --> B[Ordering application]
    B --> C[Orders database]
    C --> D[Shipping carrier]
    C --> E[Customer support]
    C --> F[Aggregated reports]
    C -. Retention period expires .-> G[Delete or dispose per policy]
```

For each arrow, document **which data fields are transferred, the purpose, who receives them, the appropriate processing basis, retention duration, protection methods, and who is accountable**. For example, a delivery success rate report generally does not need each person's name and phone number; aggregated outputs can fulfill the analytical requirement.

### 6.3. Identifier field inventory template

| Attribute to Record | Example for `recipient_phone` |
| --- | --- |
| Type and identifiability level | Recipient contact number; directly identifiable/contactable in the order context |
| Purpose | Enable driver to contact recipient during delivery |
| Collection point | Delivery address form |
| Processing basis | Evaluated according to transaction and applicable regulations |
| Receiving systems/parties | Order service and shipping carrier handling the order |
| Authorized viewers | Order handlers with business need; role-based access |
| Retention period | Per policy tied to order completion and related obligations |
| Deletion/correction | Process to reconcile copies and recipients where applicable |
| Accountable owner | Business owner and data operations unit |

The template above illustrates governance questions. Specific retention durations, processing bases, and responsibilities must be determined for the relevant product and jurisdiction; do not extrapolate a default retention period for all phone numbers.

## 7. Privacy by Design: Reducing Identification from the Start

### 7.1. Define purpose before selecting data fields

Do not start with the question “what additional data can we collect?”. Start with **“what job does the feature need to accomplish and what is the minimum data sufficient to do it?”**.

| Actual Need | Potentially Excessive Collection | Lower-Data Alternative |
| --- | --- | --- |
| Send registration confirmation notice | Require email, phone number, and home address | Choose one contact channel suited to the service |
| Display participant name in a group | Require legal full name and ID documents | Allow a display name if legal identity verification is unneeded |
| Count users using a feature | Emit email and phone number into analytics events | Use aggregated events or isolated IDs with restricted linkage |
| Reconcile delivery orders | Send full customer profile to the carrier | Send only recipient details and the order to be delivered |
| Prevent abusive account creation | Collect multiple ID documents upon registration | Evaluate less intrusive controls before demanding ID documents |

When verifying age, eligibility, or entitlement is needed, assess whether **the required verification result** can be received instead of storing full document scans. Reducing raw source data typically lowers both storage risk and long-term management burden.

### 7.2. Purpose limitation and avoiding unnecessary shared identifiers

A phone number provided for delivery contact is not automatically appropriate for advertising, building behavioral profiles, or sharing with another partner. Each new purpose must be evaluated for compatibility, processing basis, notice, and data subject choices/rights under applicable regulations.

For large systems, consider separating identifiers by business domain. For example, an analytics service might only need a dedicated `analytics_subject_id` rather than receiving a phone number or company-wide `customer_id`. Mapping tables must be protected, and separate IDs must be prevented from becoming cross-product join keys.

### 7.3. Transparency and empowering control

Privacy notices should explain in plain language the categories of identifiers collected, purposes, recipients/categories of recipients, retention periods or criteria, and how to exercise rights under applicable regulations. Notices should be provided at a time appropriate to collection or use, especially when new purposes arise.

Not every processing activity relies on consent. Organizations must determine the appropriate basis for actual operations and applicable law; **where consent is required**, mechanisms to collect, record, and manage consent must meet corresponding requirements. Do not use a single vague opt-in for all purposes.

## 8. Safeguards for Direct Identifiers

### 8.1. Restricting access and lookup capabilities

The **least privilege** principle requires granting access or processing rights for identifiers only to roles that genuinely need them. For example, support staff might need to verify part of a contact number to locate the right order, whereas an analyst tracking order completion rates does not need to download a full list of names and phone numbers.

Practical measures include:

- Role- and scope-based access control; verify permissions server-side for every API and record.
- Restrict bulk lookup by email, phone number, or ID document; control exports and broad queries.
- Mask identifiers on the UI when full display is unnecessary, while protecting underlying data at the storage layer.
- Maintain appropriate audit logging for traceability, avoiding unnecessary inclusion of the identifiers themselves or sensitive content in logs.
- Periodically review permissions of employees, service accounts, partners, and dormant accounts.

### 8.2. Encryption and data separation

Apply appropriate protections in transit and at rest, secure key management, controlled backups, and avoid real data in test environments when unnecessary. When using tokenization or pseudonymization, separate storage of the mapping table and permissions to decrypt/lookup.

In API and database design, **identifying information** can be separated from **operational or analytical data** to reduce the number of systems handling directly identifying information. However, if a code can still be linked back to an identity or consistently track a person, personal data protections still apply.

### 8.3. API example minimizing data sent to an analytics service

Suppose a transaction has internal data:

```json
{
  "order_id": "ORD-2048",
  "customer_id": "C-1357",
  "recipient_name": "Nguyen An",
  "recipient_phone": "+84000000000",
  "delivery_status": "completed",
  "completed_date": "2026-11-30"
}
```

To count total successful deliveries per day, there is no need to send full name, phone number, or customer ID to the analytics tool. A minimal event could be:

```json
{
  "event": "delivery_completed",
  "date": "2026-11-30",
  "count": 1
}
```

If only total counts are needed, aggregating server-side before sending may be even better. The example above illustrates **payload data minimization**, which is not sufficient to guarantee the entire flow contains no personal data: connection IPs, cookies, SDK identifiers, network metadata, and logs must still be checked.

### 8.4. Keep identifiers out of propagation-prone channels

**URLs, logs, and error messages** are easily overlooked leak vectors. For instance, a URL like `/reset?email=nguyen.a@example.test` can end up in browser history, server logs, monitoring tools, or shared links. Consider account reset mechanisms that do not expose contact details in URLs, minimize log contents, and avoid returning errors that allow probing which emails are registered.

Similarly, do not use official ID numbers as public path keys or default export filenames. **Hard-to-guess IDs do not replace access control checks**: every request must still authenticate and authorize access to the relevant record.

## 9. Managing Sharing, Retention, Deletion, and Data Subject Rights

### 9.1. Share with partners only when necessary

Before transferring identifiers to shipping carriers, payment providers, customer support tools, or analytics platforms, determine the purpose, strictly necessary fields, recipient role and responsibilities, access controls, reuse restrictions, retention periods, onward transfer conditions, and request/incident handling procedures.

For example, a shipping carrier may need the recipient's name and contact number for the **order being fulfilled**, but does not need the buyer's full purchase history, date of birth, or ID number. Transport encryption protects data in transit; **limiting data scope and usage purpose** is what mitigates over-processing risk.

### 9.2. Time-bound retention and ownership

Do not store identifiers “just in case we need them later”. Policies must specify purpose, retention period or criteria, legal basis for mandatory retention where applicable, accountable owner, and action upon expiration.

Some identifier fields may need retention for a defined period to complete transactions, resolve disputes, or fulfill legal obligations. That does not mean every department may continue using them for new purposes or keep all copies indefinitely.

### 9.3. Deletion and reducing identifiability when no longer needed

Deletion can span multiple copies: primary databases, search indexes, logs, caches, analytics warehouses, export files, backups, and partner systems. Design expiration, deletion, or de-identification workflows aligned with purpose and applicable obligations.

For backups that cannot delete individual records immediately, define backup lifecycles and protections, restrict usage, and implement safeguards to prevent deleted data from inadvertently reappearing upon restore. **Removing a field from the UI does not mean the data has been deleted from the system.**

### 9.4. Fulfilling individual requests

Applicable regulations may grant individuals rights such as information, access, rectification, erasure, restriction of processing, or withdrawal of consent under certain conditions. Establish workflows to receive and verify request scope, locate data across relevant locations, determine valid exceptions, execute, and respond within timelines required by the applicable legal regime.

**Verifying the requester is a balancing act:** too little verification risks disclosing data to an impersonator; excessive verification forces the organization to collect unnecessary extra ID documents. Use authentication proportionate to the request type, data involved, and risk level.

## 10. Practice Scenario: Shared Identifier Across Multiple Services

A platform has three departments: ordering, customer support, and behavioral analytics. Initially, each department directly receives customer emails and phone numbers. The engineering team proposes using **phone number as a common key** across all systems for easy joins. They also plan to export all data to an analytics partner to measure repeat purchase rates.

**Issues to identify:**

1. A phone number can directly identify or contact an individual in many contexts, while also acting as a join key linking behavior across distinct systems.
2. Not every function needs a phone number: repeat purchase analysis can use a controlled internal ID or aggregated metrics.
3. Using the same key across multiple systems expands blast radius if one database, log, or partner is compromised.
4. A person may change phone numbers; old numbers may be recycled, and one number can be shared, making phone numbers unreliable immutable keys for all operations.
5. Sharing behavioral history with a partner must be independently evaluated for purpose, legal basis, data volume, access permissions, and retention period.

**Proposed design:**

| Department | Data Actually Needed | Risk-Reduction Decision |
| --- | --- | --- |
| Ordering | Recipient and contact details for the order to be delivered | Scope identifier to the specific order; restrict viewing by role |
| Customer support | Information sufficient to locate the profile and resolve the request | Authenticate requests, mask contact numbers, display only needed data |
| Repeat purchase analytics | Returning customer indicator or aggregated figures | Use an isolated analytics ID, limit individual-level data and retention |
| Analytics partner | Only essential fields for the reviewed purpose | Restrict direct identifiers; establish scope, protection, and deletion agreements |

For example, the internal users table can store a stable technical key `account_id` alongside a separate contacts table, while the analytics system receives a context-scoped ID generated under controls. This avoids passing phone numbers directly to every party. Nevertheless, an ID that can be linked back remains identifiable data, so lookup permissions and usage purposes must still be governed.

**Decision point:** Is identifying the person at each step genuinely required to achieve the purpose? If not, consider aggregation, separating identifiers, or omitting the field. If required, restrict authorized viewers, duration, and reuse capabilities.

## 11. When Is a Privacy Impact Assessment Needed?

Changes such as collecting additional ID document numbers, deploying facial recognition, using a shared identifier to link multiple sources, large-scale sharing, or processing data of vulnerable groups can heighten impacts on individuals. In such cases, consider conducting a **Privacy Impact Assessment (PIA)** or equivalent assessment under applicable policies and regulations.

During the assessment, ask:

- Why is a direct identifier needed? Can the goal be achieved with less identifying data?
- Are individuals aware and do they have reasonable expectations regarding how data is used, combined, and shared?
- Who can link the data to a person, including via mapping tables, logs, or partners?
- What harms could occur if identifiers are leaked or used to infer personal profiles?
- Can we reduce fields, lower precision, limit frequency, tighten permissions, shorten retention, and restrict recipients?
- Are responsibilities clear for handling individual requests, incident detection, and post-deployment review?

There is no universal rule that having an email or phone number requires every system to produce the same type of PIA/DPIA file. Specific obligations depend on processing activities, risk levels, and applicable laws or policies. This lesson focuses on identifying and mitigating impacts during design.

## 12. Common Misconceptions

**“Only national ID or passport numbers are direct identifiers.”** Incorrect. Emails, contact numbers, lookup-capable profile IDs, or clear facial images can also identify individuals in real-world contexts.

**“Names are not unique, so they don't need protection.”** Incorrect. Names relate to individuals; in many contexts, a name combined with other information suffices to identify a person. Non-uniqueness does not mean zero privacy risk.

**“Replacing email with a UUID means the data is anonymized.”** Incorrect. If the UUID has a mapping table or can be joined to an individual's behavioral sequence, the data remains identifiable.

**“Hashing a phone number makes it impossible to identify the person.”** Incorrect in many implementations. The value space can be brute-forced/matched, especially with deterministic hashing; moreover, the system may retain the link to the user.

**“We only need to protect data in the customers table.”** Incorrect. Identifiers can propagate into logs, URLs, analytics warehouses, export files, support tools, backups, and partners.

**“Because we use encryption, we can collect any identifier we want.”** Incorrect. Encryption mitigates certain security risks but does not substitute for purpose limitation, necessity, transparency, retention limits, and individual rights.

**“Direct identifiers must always be strictly secret.”** Not necessarily. Some data may be proactively made public by the individual or legitimately displayed. What matters is **context, purpose, scope, expectations, and appropriate safeguards**, rather than assuming every field carries the exact same restriction level.

## 13. Checklist for Product Builders and Operators

- [ ] Clearly identify every field capable of direct identification, including lookup-capable internal IDs and fields outside the users table.
- [ ] Document the specific purpose for each field; remove identifiers unnecessary for functionality.
- [ ] Evaluate legal basis, transparent notice, and individual rights under applicable regulations.
- [ ] Check identifiability and linkability as data flows through APIs, logs, reports, analytics tools, and partners.
- [ ] Enforce least privilege, server-side access checks, export controls, and appropriate monitoring.
- [ ] Protect data in transit, at rest, keys, and mapping tables; avoid real data in testing unless necessary.
- [ ] Share only necessary fields with recipients whose purposes and responsibilities have been reviewed.
- [ ] Establish retention periods and deletion/de-identification workflows, including control over copies and third-party data.
- [ ] Design intake and verification processes for data subject requests proportionate to risk.
- [ ] Consider a privacy impact assessment when expanding identifiability, combining datasets, or increasing impact on individuals.

## 14. Self-Check Questions

1. In an application, `user_id` is a UUID with a mapping table to name and email. Can transaction data tagged with `user_id` be declared anonymized? Why?
2. A reporting system only needs daily delivery counts. What extra risks are created by sending recipient names and phone numbers to the reporting service?
3. Name at least four places other than the `users` table that can store or expose direct identifiers.
4. A phone number is used as a shared key across ordering, support, and advertising. Which Privacy by Design principles help reduce cross-purpose profile linking?
5. When an individual requests data access or deletion, why must the organization verify the requester while also avoiding demanding unnecessary extra ID documents?

**Suggested answers:** (1) No; the mapping table still allows identifying the person, and the UUID can link behaviors. (2) Increases copied identifying data, expands who has access, and heightens risk of misuse. (3) Logs, URLs, analytics warehouses, export files, backups, support tools, partner systems. (4) Minimization, purpose limitation, context-scoped identifier separation, and sharing governance. (5) Impersonators must be prevented from obtaining data, yet excessive verification creates unnecessary new data collection.

## 15. Key Takeaways

- **Direct identifiers** are information capable of identifying a specific person in the processing context; directness does not necessarily mean globally unique.
- **Names, contact details, ID numbers, recognizable photos, and lookup-capable internal codes** can all act as direct identifiers depending on the system and usage.
- **Replacing names with codes, encrypting, hashing, or masking does not automatically render data anonymous.** Evaluate actual linkability and re-identification.
- **Privacy protection must span the entire data lifecycle:** define purpose, minimize collection, provide transparent notice, restrict permissions, share strictly on a need-to-know basis, retain for limited periods, delete appropriately, and support data subject rights.
- In product design, the most important question is: **“Do we genuinely need to know who this person is to fulfill the purpose at hand?”** If not, prioritize less identifying processing approaches.
