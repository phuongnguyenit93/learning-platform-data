# Confidentiality impact: assessing the consequences of losing data confidentiality

## 1. What is confidentiality impact?

In the **Security Impact** chapter, **confidentiality impact** is the severity of consequences that may arise if information is **disclosed to, observed, accessed, or used by an unauthorized person or system**. Affected parties may include the individuals to whom the data relates, the organization managing the data, customers, partners, or even indirectly affected third parties.

For example, publicly releasing an approved product guide typically does not create a significant **confidentiality** impact. Conversely, exposing delivery addresses together with phone numbers can affect the privacy and safety of recipients; exposing an active token can enable an unauthorized party to access other systems or data.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, assessing confidentiality impact helps determine the appropriate classification level, prioritize protection for important data, limit collection and sharing, apply masking, establish retention and deletion policies, and control logs, copies, backups, and test data throughout the entire lifecycle.

> **Key focus:** The assessment question is not “Is the data encrypted yet?” but **“If this content reaches an unauthorized party, what will the impact be, on whom, and why?”** Encryption and access control are risk-reduction controls; the impact level must be assessed against a defined disclosure scenario.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish confidentiality from integrity, availability, incident likelihood, and overall risk.
2. Construct data exposure scenarios with specific boundaries, recipients, and consequences.
3. Evaluate factors that increase or decrease confidentiality impact, especially identifiability, scale, combination, context, and exploitability.
4. Translate assessment results into classification labels, minimization rules, and controls at processing points.
5. Produce an assessment record with rationale, accountable owners, and verification evidence.

## 2. Confidentiality in the CIA triad and how it differs from risk

In the **CIA** model, the three information security properties have distinct meanings:

| Property | What is affected? | Example |
| --- | --- | --- |
| **Confidentiality** | Information is viewed by or disclosed to an unauthorized party. | A CSV file containing a customer list is mistakenly sent externally. |
| **Integrity** | Information is altered, falsified, or loses trustworthiness. | A delivery address is modified without authorization, causing misdelivery. |
| **Availability** | Authorized users or systems cannot access data when needed. | The order lookup service goes down. |

A single incident can affect multiple properties simultaneously. For instance, an exposed token is first a confidentiality issue, but an unauthorized recipient could use the token to modify data, impacting integrity. When scoring confidentiality impact, **clearly separate the consequences of disclosure from downstream consequences reasonably arising from that disclosure**, avoiding arbitrarily mixing all forms of harm.

### Impact is not likelihood

- **Impact:** The consequences **if** the disclosure scenario occurs.
- **Likelihood:** How probable the scenario is to occur under the conditions being examined.
- **Risk:** How the organization combines consequences, likelihood, and other factors according to its chosen risk management methodology.
- **Control effectiveness:** The degree to which existing measures reduce the probability, exposure scope, or consequences of an incident.

For example, a production secret store may have **very high confidentiality impact** even though strict access controls keep likelihood low. You should not downgrade a label merely because encryption is currently in place; if a misconfiguration or key exposure happens later, the potential consequences must still be understood.

A qualitative way to express this in the lesson:

~~~text
Scenario:   5,000 delivery records containing names, phone numbers, and addresses
            become readable by someone outside the organization.

Impact:     High (assumed under an internal scale), due to privacy impact
            on many people and potential for linkage/exploitation.
Likelihood: Must be assessed separately based on permissions, configuration, egress points, and threats.
Risk:       Determined using the organization's methodology; not inferred solely
            from impact, and not automatically equal to the classification label.
~~~

## 3. Defining the disclosure scenario before scoring impact

An assessment like “customer table: high” lacks information about **what was exposed**. The situation needs to be described with sufficient specificity:

1. **Which asset?** A table, column, file, backup, log, message, dashboard, or derived dataset?
2. **Which content?** Individual fields, combinations, identifiers, secrets, historical data, or aggregated figures?
3. **What extent?** One record, a subset, the entire dataset, or a specific time window?
4. **Who is the recipient?** An internal employee without a need-to-know, an out-of-scope partner, a casual visitor, or the general public?
5. **Which exposure point and channel?** An API, public link, export file, device, log, backup, test environment, or misconfiguration?
6. **What is the linkability?** Are there other sources enabling identification, re-identification, or exploitation of the data?
7. **Who suffers the consequences?** Individuals, customers, partners, the organization, or dependent systems?

**Assumptions must be explicitly recorded.** An email field read by an assigned support agent differs from millions of emails downloaded from the internet. The assessment must consider the recipient and exposure scale while remaining consistent with the organization's classification policy.

### Example of two scenarios with the same field type

| Scenario | Consequences to assess | Key difference |
| --- | --- | --- |
| An assigned support agent views the email of a single order to answer a valid request. | Not a confidentiality incident **if** permissions and purpose are satisfied. | Legitimate access rights, very narrow scope. |
| A download link for a CSV file containing emails, phone numbers, and addresses of all customers is made public. | Can cause privacy harm, information misuse, incident response costs, and reputational impact. | Unrestricted recipients, multiple linkable fields, large scale. |

The fact that data is “not a password” does not by itself prove low impact. Re-identifiability and usage context can make ordinary pieces of information sensitive when combined.

## 4. Consequence categories to consider

Confidentiality impact is not limited to direct financial loss. A disclosure scenario can affect multiple parties and multiple types of interests.

| Affected party/group | Potential impact types | Assessment question |
| --- | --- | --- |
| **Individuals** | Loss of privacy; targeted phishing, harassment, discrimination, personal safety risks, or reputational harm. | Who can be identified, and what habits, locations, relationships, or private details can be inferred? |
| **Customers/partners** | Exposure of commercial terms, transaction data, business plans, or information entrusted in confidence. | What confidentiality obligations or restricted sharing expectations apply? |
| **Organization** | Loss of competitive advantage, remediation disruption, investigation/notification costs, reputational damage, and strained business relationships. | Does the asset have strategic value? Does disclosure reveal plans or technical secrets? |
| **Related systems** | An exposed secret is used for unauthorized access, leading to potential exposure of additional assets. | What permissions does the token have, how long is it valid, and can scope be escalated? |
| **Obligations and accountability** | Risk of failing to meet contractual, legal, or governance obligations; need for remediation, review, or notification under applicable conditions. | Are there specific security and incident handling requirements for this type of data? |

Not every incident causes all consequences in the table. You must identify a **reasoned causal mechanism**, rather than arbitrarily assigning severe harm to a dataset just to raise its classification level.

### Direct and indirect consequences

An exposed address can create a direct privacy risk; if the address is accompanied by delivery history and private notes, inferring daily routines can increase the consequences. An exposed token can enable broader data reads; granted permissions and validity periods must be documented during assessment.

For indirect consequence chains, describe the **necessary conditions**: “If the token has read access to all of dataset X and has not been revoked, the holder of the token can access X.” Do not assume every exposed secret automatically leads to full system administrator takeover.

## 5. Factors determining impact severity

### 5.1. Data type and sensitivity

Public information approved for distribution has different characteristics from identity records, health data, or trade secrets. However, **do not classify based solely on column names**. A person's name on a public event attendance list differs from the same name linked to personal notes, activity history, or a home address.

### 5.2. Identifiability and linkability

Pseudonymized or hashed fields can still be linked to individuals when mapping tables, auxiliary datasets, or suitable inference methods exist. An aggregated report over very small groups can also expose information about individuals. Impact assessment must evaluate **re-identifiability in the context of data access**.

### 5.3. Scale and concentration

Exposing a single record versus years of full data can differ in impact scope. Yet **scale is not the only factor**: a single record containing highly sensitive information or a high-privilege secret can still have severe impact.

### 5.4. Freshness, validity window, and usability

More recent data can be more useful for certain forms of abuse, though older information can still cause harm. For secrets, check **whether they are still valid**; for location or behavioral data, consider the level of granularity and whether current information can be inferred.

### 5.5. Recipient context

Sharing within a group with a legitimate function differs from publishing on the internet or sending to an unauthorized third party. The assessment must define **trust boundaries** and the ability to control copying and redistribution after disclosure.

### 5.6. Confidentiality obligations and business impact

Contracts, organizational policies, and legal requirements can trigger specific obligations when a dataset is disclosed. Consult qualified authorities rather than assuming all personal data carries the same penalty or requires the same response procedure.

## 6. Assigning confidentiality impact on an illustrative scale

An organization can use a qualitative scale for assessment. The table below is an **illustrative four-level model**, not a legal standard or universal classification system.

| Illustrative impact level | Interpretation of consequences if disclosed | Discussion examples |
| --- | --- | --- |
| **Low** | Negligible confidentiality impact or small, easily contained scope with no clear basis for significant harm. | Information approved for public release; a non-sensitive operational record that cannot be linked under the scenario. |
| **Moderate** | Tangible but limited impact; requires remediation and may partially disrupt operations or expose internal information. | Routine internal procedure mistakenly sent externally; unpublished project documentation containing no high-impact secrets. |
| **High** | Significant consequences for individuals, customers, business operations, or confidentiality obligations; potential for misuse or substantial remediation cost. | Identifiable dataset with contact/address details at significant scale; sensitive commercial terms disclosed. |
| **Critical** | Severe or widespread consequences, difficult to reverse; may open access to highly sensitive assets or affect many parties. | Active high-privilege secret or extremely sensitive dataset with large scale and high exploitability. |

**Do not assign levels from examples alone.** A standalone “email” in an isolated case differs from a table combining emails with purchase history and addresses. The organization must define **thresholds, approvers, and reference examples** tailored to its operational scope.

### How to score consistently

1. Record the specific disclosure scenario, affected parties, and assumptions.
2. Evaluate each consequence category with rationale and evidence.
3. Determine the overall impact level using the organization's methodology (for example, taking the highest well-founded consequence level rather than averaging arbitrarily).
4. Record the rationale, confidence level, and missing information.
5. Have the owner and relevant specialists review high-impact assets.
6. Reassess when scope, purpose, joined data, recipients, or secrets change.

When a data classification scheme uses labels such as Public/Internal/Confidential/Restricted, do not **automatically equate** those labels with Low/Moderate/High/Critical. Impact is **one input**; rules mapping impact to labels must be established and approved separately.

## 7. How confidentiality impact leads to classification and controls

~~~mermaid
flowchart TD
    A["Inventory assets and data flows"] --> B["Describe disclosure scenario"]
    B --> C["Assess impact on individuals, organization, partners"]
    C --> D["Determine impact level and rationale"]
    D --> E["Apply policy to propose classification label"]
    E --> F["Define purpose, fields, records, and recipients"]
    F --> G["Select risk-based controls at each processing point"]
    G --> H["Verify permissions, payloads, logs, copies, retention"]
    H --> I{"Data or context changed?"}
    I -- "Yes" --> B
    I -- "No" --> J["Review and manage evidence"]
    J --> I
~~~

Impact assessment **is not the final goal**. It helps answer whether data needs tighter protection boundaries, after which the owner and security/engineering teams translate the results into implementation requirements.

| Impact driver | Controls to consider | How it reduces confidentiality loss scope |
| --- | --- | --- |
| Data can identify individuals. | Limit fields/records; role-based access; masking on display. | Fewer readers and less data returned. |
| Large centralized data volume. | Segmented permissions, export limits, fewer copies, or early aggregation. | A single error is less likely to expose the entire dataset. |
| Joining multiple sources increases sensitivity. | Re-evaluate output classification, restrict joins, and lock down mapping tables. | Reduces re-identifiability or inference potential. |
| Data flows through partners. | Minimum data contracts, proper recipient authentication, purpose and onward-sharing controls. | Limits which fields and parties can hold the data. |
| Active secrets or tokens. | Secret manager, least privilege, access control, revocation/rotation when needed. | Reduces the chance secrets can be used to access other assets. |
| Copies in logs, traces, backups, and tests. | Filter log payloads, protect backups, use synthetic test data, manage retention and restores. | Reduces the number of locations holding exposable data. |
| Data retained after purpose ends. | Retention schedules and appropriate deletion/anonymization, handling caches/indexes/exports. | Narrows the time window during which data exists and can be exposed. |

**Note:** A high label does not automatically require every control in the table; select controls based on the data, flow, threat model, and obligations. Conversely, a low label does not allow omitting write authorization or integrity and availability protections.

## 8. How data minimization reduces impact

The relationship between minimization and confidentiality impact has two sides:

- **Reducing data before collection:** Fields that are never collected cannot be exposed from that system.
- **Reducing scope at processing points:** APIs, messages, reports, and exports contain only necessary fields/records, so an incident at that point usually affects less data.

For example, a task analyzing on-time delivery rates only needs **province, timestamp, and status**. If the system copies full names, phone numbers, and street addresses into the analytics warehouse, the impact of warehouse exposure is greater because the data can identify many people. Field filtering and early aggregation do not replace all protections, but they reduce the sensitive data exposed at the destination.

### Six limits to design

| Limit | Question | Typical action |
| --- | --- | --- |
| **Fields** | Are name, phone, address, or secrets really needed? | Strip non-essential fields before transfer. |
| **Records** | Is the entire customer base needed? | Filter to the exact orders, accounts, groups, or time range. |
| **Granularity** | Can status, bucket, or aggregate values be used? | Send only order counts per province if the need is statistical. |
| **Recipients** | Who actually needs read access? | Grant permissions only to services and staff with a defined duty. |
| **Copies** | Are payload logs, CSV exports, caches, or test dumps needed? | Limit and govern copies according to purpose. |
| **Duration** | Until when does the data need to exist? | Handle according to approved retention; do not retain indefinitely. |

**Do not equate masking with minimization:** showing only part of a phone number reduces exposure on the UI, but the database or API may still hold the full number. Each processing point must be evaluated to know what data actually exists there.

## 9. End-to-end scenario: assessing impact for a delivery system

A commerce system has the following assets:

| Asset | Contents | Disclosure scenario to evaluate |
| --- | --- | --- |
| **A – Published product catalog** | Public code, name, description, and price. | File is read by an external party. |
| **B – Internal coordination guide** | Order handling procedures containing no secrets or private data. | Document is mistakenly shared with a partner. |
| **C – Delivery table** | Name, phone, address, order ID, delivery history. | File containing many records is downloaded by an unauthorized account. |
| **D – Shipping integration token** | Service secret used to call a partner API. | Active token is written into logs with overly broad read access. |
| **E – Summary report** | Successful orders by province and date. | Dashboard is made publicly accessible. |

### 9.1. Analyzing each asset

**A – Public catalog.** If the content is genuinely approved for public release, external reading is not a loss of confidentiality. However, edit permissions for prices or descriptions must still be protected because they relate to **integrity**.

**B – Internal guide.** Exposure may cause operational or reputational impact. Severity depends on actual details: routine procedure notes differ from sensitive deployment diagrams. Inspect the content rather than classifying solely because the file lives in an internal folder.

**C – Delivery table.** Combining identifiers, contact details, and delivery history can cause privacy harm and misuse. The assessment must examine **record count, unauthorized recipient, linkability, and history contents**. If only a single order is legitimately viewed by the courier assigned to that order, it is not the same disclosure scenario.

**D – Token.** Risk depends on permissions and active validity. A token permitting one low-impact action differs from a token with access to all records. Describe the permission scope, revocability, and assets reachable by whoever obtains the token. If exposed, revocation/rotation and activity investigation may be required.

**E – Summary report.** May be less sensitive than C if it does not identify individuals. Still, evaluate small groups, breakdown dimensions, and combinability with other information before lowering the label or sharing broadly.

### 9.2. Sample impact assessment record

~~~yaml
# Illustrative record for discussion, not a standard or automated policy.
assessment_id: example-shipping-confidentiality-01
asset_id: order.shipping_contacts
owner: order_operations
scenario:
  event: unauthorized_export
  exposed_fields:
    - recipient_name
    - delivery_phone
    - delivery_address
    - order_reference
    - delivery_history
  extent: multiple_customer_records
  unauthorized_recipient: external_party
  exposure_channel: exported_csv_link
  assumptions:
    - data_is_linkable_to_individuals
    - external_party_can_copy_the_file
impacts:
  individuals: privacy_and_possible_targeted_misuse
  organization: incident_response_and_trust_impact
  partners: assess_contractual_duties_if_applicable
impact_rating:
  scale: illustrative_four_level
  value: high
  rationale: identifiable_contact_location_and_history_at_scale
classification:
  proposed_label: confidential
  policy_ref: approved_internal_classification_policy
  status: requires_owner_and_security_review
minimization_actions:
  - export_only_authorized_fields
  - scope_rows_to_approved_business_purpose
  - aggregate_before_analytics_sharing
controls_to_verify:
  - object_level_authorization
  - export_access_controls
  - no_contact_fields_in_logs
  - backup_and_test_data_protection
  - retention_of_exports
review_triggers:
  - new_recipient
  - new_data_field
  - larger_exposure_scope
  - new_joinable_data_source
~~~

**Explanation:** The High rating and Confidential label here are **illustrative proposals based on assumptions**. For real use, compare against an approved assessment scale and classification policy. YAML is a decision record, not something that automatically blocks CSV exports.

## 10. Impact assessment must follow the entire data path

Evaluating only the primary database misses points where confidentiality impact can arise upon exposure:

~~~mermaid
flowchart LR
    F["Form / API"] --> P["Order Service"]
    P --> D[("Order DB")]
    D --> Q["Queue / event"]
    Q --> X["Shipping Partner"]
    D --> A["Analytics Warehouse"]
    P -. "Log/trace" .-> L[("Observability")]
    D -. "Snapshot" .-> B[("Backup")]
    D -. "Extract" .-> T[("Test / staging")]
    A --> R["Reports / exports"]
~~~

At each point or transfer path, ask:

1. Which **fields, records, and granularity levels** are present?
2. Are **persistent or temporary copies** created?
3. Which people or systems can access them, and for what purpose?
4. If that point is exposed, is the impact scope larger than at the evaluated source?
5. Is the data combined, aggregated, pseudonymized, or enriched from other sources?
6. Are there **retention/deletion periods** and procedures for handling backup restores?
7. Is there **evidence** covering permissions, payload contents, logs, and copies?

In particular, paths through **logging, dead-letter queues, caches, CSV exports, backups, and test environments** can retain sensitive contents even when the main UI hides them. The data map must reflect points that actually exist rather than claiming all components hold the same type of copy.

## 11. Using confidentiality impact to prioritize controls and response

### 11.1. Prioritizing before an incident

For assets with severe disclosure consequences, prioritize points that can easily expose large amounts of data:

- APIs with bulk export privileges or missing object-level authorization.
- Service accounts granted broader permissions than needed.
- Log stores recording request bodies, tokens, or identifying data.
- Production data cloned verbatim into test/staging environments.
- Export files with public links or no deletion schedule.
- Backups or analytics warehouses with broader read access than the source.

Do not infer that “high impact” means an incident is certain to happen. Final prioritization must also factor in likelihood, control effectiveness, and residual risk per the organization's methodology.

### 11.2. When a disclosure incident is detected

Confidentiality impact assessment helps **triage urgency and investigation scope**, though it does not replace the incident response process. A general sequence:

1. **Identify and contain:** Which file/asset, channel, timeframe, and permissions may have been misused?
2. **Preserve appropriate evidence:** Collect necessary traces per procedure without creating additional unprotected sensitive copies.
3. **Assess data and scope:** Fields, record count, affected individuals, data age, and linkability.
4. **Assess recipients/exploitability:** Only a single internal account, an out-of-scope partner, or public on the internet? Are there secrets requiring revocation?
5. **Close exposure channels:** Fix sharing permissions, APIs, secret keys, exports, or configurations; do not conclude data copied by others has been deleted without evidence.
6. **Escalate and fulfill obligations:** Work with incident response, data owner, security, privacy/legal, and required parties per procedure.
7. **Document and improve:** Update data maps, classifications, controls, retention, testing, and operational lessons learned.

**Do not invent notification deadlines or penalty amounts from an assumed regulation.** Obligations and response timelines depend on jurisdiction, contractual terms, data type, and actual circumstances; they must be evaluated by qualified authorities.

## 12. Verifying exposure-reduction measures

| Assumption/control | Representative test | Expected evidence |
| --- | --- | --- |
| Only assigned staff read delivery details. | An out-of-scope account calls the API for an unrelated order. | Access denied; no sensitive data returned. |
| Data exports contain only approved fields. | Generate an export for a test use case and inspect schema/rows. | No extra fields or out-of-scope records. |
| Analytics reports do not send identifiers to the destination warehouse. | Inspect output datasets and intermediate data using synthetic inputs. | No unnecessary names, phone numbers, or addresses. |
| Logs do not contain secrets or contact details. | Send a test request containing distinct marker strings, then search logs/traces. | Prohibited values do not appear outside approved scope. |
| Backups and tests do not create weaker entry points. | Check permissions, seed sources, retention schedules, and restore configs. | No policy-violating copies; post-restore data handling procedure exists. |
| Expired data is processed. | Check retention job results and failure handling. | Expired records/copies processed or covered by tracked valid exceptions. |
| Reclassification when sensitivity increases. | Simulate adding sensitive fields or joinable sources. | Reassessment trigger fires and permissions are updated before expanding sharing. |

**Note:** A passing test shows the control works under specific test conditions; it does not prove potential impact has disappeared. The impact level may remain unchanged while actual likelihood or exposure scope drops due to the control.

## 13. Common mistakes when assessing confidentiality impact

| Mistake | Why it is wrong | How to fix it |
| --- | --- | --- |
| Assessing “already encrypted, so low impact.” | Encryption is a control; unauthorized decryption/access scenarios can still cause major harm. | Assess impact upon disclosure, then record encryption effectiveness separately. |
| Treating impact and likelihood as the same. | Rare occurrence does not mean mild consequences. | Score and document rationale separately; compute risk via organizational methodology. |
| Relying on file names or column names. | Actual content and data combinations determine what information is disclosed. | Inspect schemas, safe data samples, and context. |
| Counting records only. | A single token or highly sensitive profile can still cause high impact. | Consider sensitivity, secret privileges, and consequences to individuals. |
| Assuming hashed data is anonymized. | Can be guessed, linked, or re-identified. | Evaluate linkability in the recipient's access context. |
| Scoring every CIA loss as confidentiality. | Falsification and disruption require separate assessment, even if triggered by secret exposure. | Separate properties and explain the consequence chain. |
| Equating classification labels with the impact scale. | Labeling policy may factor in obligations, data types, and other criteria. | Define clear mapping rules with owners and approvals. |
| Ignoring logs, tests, backups, and exports. | A weakly protected copy can expose data just like the source. | Follow the data map to find all processing points and storage locations. |
| Assessing once and never updating. | New fields, joins, partners, or public exposure can alter impact. | Attach review triggers to product/schema/flow changes. |
| Assigning specific legal consequences without verification. | Requirements vary by context and can change. | Flag obligations for verification and escalate to responsible teams. |

## 14. Exercise: assessing impact for appointment booking data

**Context.** An appointment booking application stores the following fields:

- Appointment ID, date/time, service facility/room.
- Booker's name, email, and phone number.
- Free-text notes entered by the user.
- Status, change history, and reminder details.

The system sends reminders via a partner, exports daily appointment count reports, logs errors, and performs periodic backups. An engineer proposes using a real data copy for testing and creating a temporary link for staff to download all data for debugging.

**Practical requirements:**

1. Construct **three distinct disclosure scenarios**: (a) one appointment viewed with wrong permissions; (b) the entire export file made public; (c) error logs containing free-text notes and contact info.
2. For each scenario, identify the asset, fields, scale, unauthorized recipient, linkability, and well-founded consequences.
3. Score impact using the **illustrative** Low/Moderate/High/Critical scale, explicitly noting assumptions and missing factors; do not infer solely from record count.
4. Propose classification labels under an **explicitly stated hypothetical policy**, then explain why labels and impact are not strictly identical.
5. Design controls across API, exports, logs, reminder partner, tests, backups, and retention to narrow the scope of exposable data.
6. State at least four verification tests and re-evaluation criteria if notes begin containing particularly sensitive information.

### Solution hints

An export file containing names, contacts, appointments, and free-text notes for many people typically has broader impact scope than an API request restricted to a single record. However, note contents can raise sensitivity **even for a single record**. If appointments relate to highly private activities, inferring information from facility name, timestamp, and booker must also be considered.

For the reminder flow, send only the information needed to deliver the notification to an approved recipient; do not pass free-text notes or full history by default. For daily count reports, aggregate before transfer and examine overly small groups. Logs should keep only necessary diagnostic metadata; tests should prefer synthetic or appropriately de-identified and assessed data. Exports must restrict recipients, field/record scope, and handling schedules; backups need separate permissions and retention cycles.

Feasible tests: use an unprivileged account to query appointments; attempt an export using a regular role; put a marker string into a fake note and search logs/traces; inspect partner outbound payloads; verify test seed sources and data after backup restore.

**Self-check question:** If a table has only five fields, yet one of them suffices to identify and severely affect a person if exposed, why can “only five fields” not justify a low impact rating?

## 15. Confidentiality impact assessment checklist

Before approving a classification or permitting a new data flow, ask yourself:

1. **Is the disclosure scenario clear?** Are the asset, fields, recipients, channel, and scope known?
2. **Who could be affected?** Have consequences to individuals, the organization, partners, and dependent systems been considered?
3. **Is there linkability or re-identifiability?** Do derived data or small groups require separate assessment?
4. **Was impact scored independently of likelihood?** Are assumptions, rationale, and confidence documented?
5. **Has the classification policy been applied properly?** Is there an accountable approver and a reclassification mechanism?
6. **Can data be reduced upfront?** Are there unnecessary fields, records, granularity levels, recipients, or copies?
7. **Do controls follow the data map?** Have APIs, queues, partners, logs, exports, backups, and tests been checked?
8. **Are retention and deletion well-founded?** Is there a review schedule, copy handling, and exception tracking?
9. **Is there evidence of effectiveness?** Have wrong-role access, excess payloads, prohibited log entries, and post-restore data been tested?
10. **Who reassesses when context changes?** Are there triggers for added fields, scale growth, new partners/join sources, or changed secret permissions?

**Confidentiality impact is an assessment of consequences when information reaches an unauthorized party, not a security label or probability measure.** When assessed against clear scenarios, organizations can select well-founded classification levels, cut unnecessary data, restrict recipients, protect every processing point, and record evidence for decisions. This turns classification and minimization policies into practical safeguards that reduce the scope and consequences that can arise when confidentiality is breached.
