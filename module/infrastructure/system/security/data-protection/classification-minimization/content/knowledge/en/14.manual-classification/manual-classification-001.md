# Manual label

## Learning objectives

After this lesson, learners can:

- Explain **manual label** in data classification and understand why human assessment and label confirmation by an authorized person remain necessary even when systems already have automated sensitive-data detection tools.
- Distinguish **security classification label**, **data category**, **review status**, **processing purpose**, **access permissions**, and **fields used for model training**, avoiding confusing them as the same concept.
- Define labeling criteria at the **field, record, table, document, file, dataset, flow, and copy** levels, accounting for combinability, sensitivity, impact, recipients, and environment.
- Execute the manual labeling workflow: intake request, inventory, content verification, label proposal, justification, approval, evidence storage, control enforcement, and review upon change.
- Design metadata for manual labels, including `asset_id`, `classification`, `label_source`, `owner`, `policy_version`, `review_status`, timestamps, scope, and change history.
- Analyze cases where automated tools misdetect data, data has multiple sensitivity levels, teams disagree, and label downgrade/removal is requested.
- Connect manual labels to **data minimization, masking, sharing restrictions, retention, data deletion, and protection of logs, backups, exports, and test data** across the entire lifecycle.

## 1. What is a manual label?

A **manual label** in this lesson is a **data classification label actively selected, confirmed, or adjusted by a human based on published policy and evidence about the actual data**. This activity is also called *manual data classification* or *human-reviewed labeling* when referring to the classification process.

For example, a Data Owner is assigned to classify the `orders.shipping_details` table. Together with engineering, they review the schema, delivery purpose, data usage, and sharing flows, then apply the `RESTRICTED` label to the recipient information set under internal policy. The decision may record the rationale: "contains contact information and addresses that can identify recipients; shared within the approved delivery scope."

What matters is not only **which label** is chosen, but also **who chooses it, which object it applies to, what policy it is based on, how far it has been verified, and when it must be reassessed**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, manual labels help an organization turn business knowledge into accountable classification decisions. This step connects **data inventory, data map, and purpose statement** with **masking, minimal collection, permissions, retention, data deletion, and copy protection**.

> **Principle:** A manual label is not an arbitrary sticker. It is a **governance decision with scope, criteria, accountable owner, and evidence**, which must be translated into actual controls.

### 1.1. Do not confuse with machine learning labeling

The term *manual labeling* sometimes refers to humans labeling machine learning training data, such as `positive`/`negative` or `cat`/`dog`. In this lesson, a **manual label is a data classification and handling label for information protection**.

A dataset used for model training may simultaneously carry:

- **Business/ML label:** `fraud_example = true` to build a training set.
- **Data category label:** `personal_data`, `transaction_data`, or `behavioral_data`.
- **Security classification label:** `CONFIDENTIAL` or `RESTRICTED` under internal policy.
- **Review status:** `PENDING_REVIEW`, `VERIFIED`, or `NEEDS_REASSESSMENT`.

These four labels/attributes answer different questions and should not overwrite a single field named `label` without clearly defining its meaning.

### 1.2. A manual label does not enforce policy by itself

Applying `RESTRICTED` to a document **does not automatically** encrypt the document, deny export commands, restrict read permissions, delete copies, or stop an application from logging payloads. To achieve effective protection, rules must bind labels to permission and lifecycle systems, accompanied by verification that the system actually enforces them.

Conversely, a system that does not display a badge in the UI can still enforce permissions and store classification metadata properly. **The label, label visibility, and policy enforcement are three separate parts.**

## 2. When should manual labeling be used?

Manual labeling is especially valuable when **content and context cannot be reliably inferred solely from schema or character patterns**.

| Situation | Why human assessment is needed? | Example |
|---|---|---|
| Unstructured documents | Content does not follow a fixed schema | Contract PDFs, support notes, emails |
| Tables with generic field names | Field names do not convey enough meaning | `notes`, `payload`, `metadata`, `value` |
| Combined datasets | Two individually low-sensitivity sets may enable identification when joined | Access history + location + ID |
| Business-context-dependent data | Impact depends on function and recipients | Order dispatch table, anti-fraud system |
| Inferred data | Values can influence decisions about a specific person | Behavioral score linked to an account |
| Third parties or new exports | Purpose, permissions, and sharing conditions change | CSV file sent to a shipping carrier |
| Conflicting detection tools | Regex/DLP have false positives and false negatives | Numeric string could be a phone number or a product code |
| Label downgrade/removal | Need to confirm that risk has genuinely decreased | Dataset after aggregation/anonymization |
| Exception cases | Need to handle differently from default rules | Investigation logs retained under a separate policy |

Manual labeling **does not mean visually inspecting every sensitive record**. Many decisions can rely on schemas, business descriptions, API contracts, mappings, policies, and authorized data samples rather than opening real customer records.

### 2.1. When should it not be entirely manual?

If an organization has thousands of tables, millions of files, and many continuously changing event pipelines, requiring a person to label every record is hard to sustain, error-prone, and time-consuming. It is better to combine:

- Discovery tools and label suggestions.
- Default rules by asset type or data source.
- Risk-based approval and verification workflows.
- Inspection triggers when schema, destination, or purpose changes.
- Reviews of exceptions, conflicting labels, or high-risk assets.

**Human accountability for decisions does not mean every operation must be performed by hand.** The degree of automation should depend on scope, risk, and evidence quality.

## 3. Distinguishing commonly confused information fields

| Component | Question to answer | Example |
|---|---|---|
| **Data category** | What kind of information is it? | `personal_data`, `location_data`, `business_secret` |
| **Classification level** | What level of protection is needed? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| **Manual label source** | Who/which source made the decision? | `manual_owner_review` |
| **Label status** | How far has the label been approved/verified? | `PROPOSED`, `APPROVED`, `STALE` |
| **Purpose statement** | Why is the data processed? | Delivering an open order |
| **Legal/processing review** | What processing conditions and obligations apply? | Reference to the required assessment record |
| **Access policy** | Who can perform which actions? | Only staff assigned to the order can view the address |
| **Retention rule** | Until when is it kept, based on which event? | Approved order lifecycle policy |
| **Masking rule** | Where does data need to be masked? | Support UI partially masks phone numbers |
| **Deletion path** | Where is it handled when the purpose ends or a valid request arrives? | Database, cache, exports, partners, backups |

**A label level does not by itself determine the legal basis, retention period, or data subject rights.** These are related decisions that must be governed separately under applicable law and policy.

### 3.1. Sample taxonomy

Suppose an organization has an internal tier system:

| Example label | Illustrative meaning | Handling rules that may be set |
|---|---|---|
| `PUBLIC` | Approved for publication within a defined scope | Confirm no restricted data/metadata is exposed prior to publication |
| `INTERNAL` | For internal work only; lower expected impact | Staff access on an as-needed basis; not shared externally by default |
| `CONFIDENTIAL` | Disclosure/improper modification causes significant impact | Restrict permissions, encrypt, and control exports appropriately |
| `RESTRICTED` | Severe impact or heightened protection obligations | Tight permissions, sharing approval, monitoring, and special controls per policy |

These are **not mandatory levels of any specific law**. An organization must define its own names, definitions, upgrade/downgrade criteria, and controls. Do not automatically apply rules such as "every phone number must be RESTRICTED" or "every log is INTERNAL" across all systems.

### 3.2. Labels must describe an auditable decision

A quality manual label should make it possible to answer:

- Why does the data belong to this level?
- How many fields/objects/assets are in scope?
- Is there risk from **disclosure, improper modification, or loss of availability**?
- Who confirmed it; what evidence exists?
- Does the label remain appropriate after creating an export or combining with other data?
- If teams disagree, who resolves it and where is the workflow?

Writing a single line "Sensitive because the reviewer felt so" is insufficient for later teams to understand and apply consistently.

## 4. Labeling scope: what unit is classified?

### 4.1. Object levels

| Level | Example | Points to note |
|---|---|---|
| **Field/column** | `recipient_phone` in the orders table | Perhaps only a few fields are more sensitive than the rest |
| **Record/row** | Record with special context | Row-level labels need rationale and mechanisms to avoid leaking private status |
| **Table/dataset** | `orders.shipping_details` | Protect the dataset based on sensitive fields and combinability |
| **File/document** | PDF receipt, support note, CSV file | Content can vary; copies easily lose metadata |
| **Object/container** | Bucket containing exports, log index | Multiple objects at different levels; must separate or protect sufficiently |
| **Message/event** | `ShippingRequested`, `PaymentFailed` | Events have payloads, headers, retries, and DLQs |
| **Data flow** | Order API → Shipping Service → Carrier | Must examine trust boundaries, recipients, field sets, and purpose |
| **Backup/snapshot** | Transaction data snapshot | Content may remain sensitive even after the source is updated/deleted |
| **Derived/aggregate** | Report of total orders by region | Must be reassessed; do not automatically inherit or downgrade |

**The applicability level of a label must be explicitly stated.** If `RESTRICTED` is attached to `recipient_phone` but everyone interprets it as applying to the whole table, inconsistent export or permission decisions may arise. Conversely, a dataset-level label is not enough to grant access to every sensitive field in the dataset.

### 4.2. When data is combined

One table containing `timestamp` and another containing `location_area` may not directly identify a person. However, if combined with `device_id` or an account mapping table, the behavioral sequence can be linked to an individual. **Post-join dataset classification must evaluate the combined set**, not merely copy the label of the "lowest" field.

For aggregated data, reducing granularity can reduce risk, but does not automatically achieve anonymization. Very small groups, rare data, or high dimensionality can allow individual inference; reviewers must verify the context before proposing a label downgrade.

### 4.3. One asset with multiple labels across different axes

A document may simultaneously have:

- `data_category: personal_data`.
- `classification: RESTRICTED`.
- `purpose_id: P-CUSTOMER-SUPPORT`.
- `retention_rule: support-case-lifecycle`.
- `label_state: VERIFIED`.

This is not "applying multiple conflicting classification levels." The values belong to **different semantic fields**. If a system supports multiple labels on the same axis, it must define precedence, interpretation rules, and conflict resolution.

## 5. Criteria for selecting a manual label

One should not simply ask "Does the data contain PII?" and automatically pick a level. It is necessary to combine **information type, context, impact, obligations, and propagation potential**.

### 5.1. Confidentiality assessment

- Can the data identify an individual directly or indirectly?
- Are there authentication secrets, system configurations, financial information, private data, or trade secrets?
- What could an unauthorized party infer when combining it with other sources?
- What is the impact on users, partners, or the organization if read outside the authorized scope?

### 5.2. Integrity assessment

- If values are altered, what is the impact on payments, deliveries, authorization, or business decisions?
- Is the dataset an audit or incident-response record that must be protected against unauthorized modification/deletion?
- Could silent alteration lead to fraud, misreconciliation, or wrong decisions about an individual?

A security audit log may require very high protection for **integrity**, even if it contains no names or phone numbers. Do not treat classification solely as a confidentiality tier.

### 5.3. Availability assessment

- How long can the data be unavailable before impacting critical processes?
- Are there redundancy systems, backups, and recovery plans?
- Are there contractual/policy obligations to retain or ensure availability?

Availability needs may create backup requirements, but **do not legitimize unlimited copying**. The number of copies, storage locations, permissions, and duration must be controlled according to purpose.

### 5.4. Processing context assessment

| Question | Example | Impact on decision |
|---|---|---|
| **Purpose** | Delivering an in-progress order or advertising? | Same phone field, but recipient restrictions differ |
| **Data users** | Support staff, shipping carrier, analyst? | Must examine the needs of each role |
| **Granularity** | Delivery region or exact address? | Higher precision can increase risk |
| **Linkability** | Does customer ID have a mapping table to an individual? | Pseudonymous values can still be personal data |
| **Scale** | One order or a bulk export? | Impact scope and investigation cost differ |
| **Storage location** | Production DB or CSV downloaded to staging? | Copies have different permissions and retention |
| **Lifespan** | Short-lived session data or multi-year storage? | Increases lingering copies and exposure surface |
| **Detection source** | Regex, DLP, owner, audit? | Must distinguish evidence from suggestion |

**A label is an input to control design**, not the sole automated measure of all risks. A low classification level does not replace access permissions and purpose limitation.

## 6. End-to-end manual labeling process

### Step 1 — Create request and define scope

Identify `asset_id`, owner, data source, and classification unit. Clearly describe whether this is a table, field, document, export, or flow. If the asset is not yet in the inventory, create or update the record per the organization's governance process.

Example: "Assess the `orders.shipping_details` table and `ShippingRequested` payload for delivery purposes, including copies in queues and shipping partners."

Do not start by downloading a full production dump to a personal machine to search for data to classify.

### Step 2 — Gather sufficiently reliable information

Use business diagrams, schemas, API contracts, data category lists, purpose descriptions, policies, data maps, automated discovery sources, and input from the owner. Prioritize metadata before accessing raw data.

If content sampling is needed, perform it only within **approved environments and permissions**, select only the necessary volume, and avoid storing sample copies in tickets or public documents.

### Step 3 — Assess data and impact

List data categories that may actually be present, identifiability, consequences of exposure/modification/loss, recipient scope, duration, and combination context. Distinguish suggestive field names from **actual content**; a `notes` field may contain private information that the schema does not indicate upfront.

Record unanswered questions in the `NEEDS_REVIEW` state; do not fabricate data to reach a conclusion.

### Step 4 — Map against taxonomy and propose a label

Choose a level according to **policy criteria**, not gut feeling. Each proposal should be bound to the asset scope and a brief rationale. If multiple levels are plausible, note the conditions under which the decision would differ.

Example: a shipping dataset needs protection for personal information and sharing scope. The `RESTRICTED` label is an **illustrative** decision when internal policy mandates a high tier for contact/address sets; it is not a mandatory conclusion for every organization.

### Step 5 — Review and approve by accountability

The organization assigns a Data Owner or authorized approver for labels, involving Engineering, Security, Governance, and Privacy/Legal when needed. High-risk assets or downgrades may require **independent review** before taking effect.

If the proposer is also the approver in a small team, there must be an explicit decision on compensating controls; do not mark `VERIFIED` merely upon entering it into the catalog.

### Step 6 — Record metadata, version, and evidence

Store `label`, `scope`, `policy_version`, `label_source=manual`, `reviewer`, `decision_ref`, `verified_at`, `state`, and review triggers. Do not store raw sensitive content in justification fields.

### Step 7 — Link the label to enforcement systems

Update wherever the label must be carried: catalog, database metadata, policy engine, export service, data pipeline, UI, or object storage; verify the teams responsible for applying corresponding **permissions, masking, sharing, logging, retention, and deletion**.

**This is a critical step:** A correct manual decision that never reaches consumers may not change how data is actually used.

### Step 8 — Verify and maintain

Verify that the label is accurate where permitted, is not lost through export/transformation, and cannot be altered by unauthorized users. Attach review triggers when adding fields, changing purpose, adding partners, adding joined tables, creating copies, changing retention, or detecting anomalous content.

```mermaid
flowchart TD
    R[Classification request] --> S[Identify asset and scope]
    S --> E[Collect metadata and evidence]
    E --> A[Assess data categories and impact]
    A --> P[Propose manual label]
    P --> D{Review passed?}
    D -->|No| E
    D -->|Yes| V[Approve and save version]
    V --> C[Map to controls and copies]
    C --> T[Test permissions, export, lifecycle]
    T --> M[Monitor changes and drift]
    M -->|Reassessment trigger| S
```

This workflow is an **illustrative model**, not a requirement to have exactly eight steps in every organization. What matters is having a decision, an accountable owner, and traceability.

## 7. Who proposes, who approves, and who implements?

Assignments can follow a simple matrix:

| Activity | Accountable lead for outcome | Participants |
|---|---|---|
| Confirm data purpose and need | Business/Data Owner | Product, Privacy/Legal when needed |
| Identify actual fields and copies | Technical Custodian/Engineering | Data Governance, SRE |
| Propose data categories and label | Data Steward or assigned classifier | Owner, Security |
| Approve manual label | Authority per classification policy | Data Owner, Security/Privacy depending on risk |
| Enforce permissions, masking, and export restrictions | Engineering/Security as assigned | System owner, SRE |
| Configure logging, backup, retention, deletion | Technical/SRE Owner per policy | Business Owner, Governance |
| Verify label completeness/accuracy | Data Governance/Security or independent reviewer | Technical Owner |
| Handle disputes and downgrades | Designated decision authority | Relevant teams |

**Do not equate internal governance roles with legal capacities** such as controller/processor. Legal responsibilities must be determined for each activity and party relationship, not solely from job titles.

### 7.1. Separate proposer and approver when needed

For sensitive data, an administrator who wants to expand export permissions should not **also be the sole person deciding to downgrade the label** to achieve that goal. Independent review or the four-eyes principle helps control conflicts of interest.

However, not every internal label requires the same number of approval layers. Review depth should be proportional to risk, asset boundaries, and organizational policy.

### 7.2. Label modification permission is sensitive

Permissions should be separated if the platform supports it:

- `propose_label`: propose changes.
- `approve_label`: approve changes.
- `read_label_metadata`: view labeling status and information.
- `read_underlying_data`: view real data content.
- `export_data`: export data within scope.
- `override_policy`: execute controlled exceptions.

An employee with permission to read data **is not automatically allowed to edit labels**. Someone permitted to view metadata does not necessarily have permission to read every customer record.

## 8. Standard metadata for manual labels

A minimal record should contain **label, object, actor, and rationale**. For multi-asset systems, add versioning and links to preserve it after copying.

### 8.1. YAML example

```yaml
classification_record_id: CLASS-ORDERS-SHIPPING-001
asset_id: orders.shipping_details
asset_type: database_table
environment: production
scope: dataset

data_categories:
  - personal_data
  - contact_information
  - delivery_address

classification:
  label: RESTRICTED
  label_source: manual_owner_review
  policy_reference: classification-policy-v1
  decision_ref: REVIEW-2026-11-001
  state: APPROVED
  effective_at: "2026-11-30"
  reviewed_at: "2026-11-30"

business_owner: logistics-operations
technical_owner: order-platform
proposed_by_role: data-steward
approved_by_role: authorized-data-owner
rationale_summary: >-
  Dataset supports delivery and contains contact information and addresses
  linked to recipients; requires restricted access and purpose-bound sharing.

purpose_ids:
  - P-SHIPMENT-FULFILLMENT
related_assets:
  - shipping.dispatch_event
  - shipping.partner_request
  - orders.shipping_backup

control_references:
  access: fulfillment-access-policy
  masking: recipient-contact-masking-policy
  export: shipping-export-policy
  logging: shipping-log-minimization
  retention: shipping-retention-policy
  deletion: shipping-deletion-workflow

review_triggers:
  - new_sensitive_field
  - new_data_recipient
  - purpose_change
  - schema_or_join_change
  - retention_change
  - new_copy_or_export
```

The IDs and labels above are **purely hypothetical**; the YAML is a **descriptive record**, not a configuration that self-grants permissions or establishes legal conclusions. The `APPROVED` value in the example is meaningful only if an **actual approval workflow and evidence** exist.

### 8.2. Labeling rationale must be brief yet verifiable

**Good rationale:** "Dataset contains contact information and addresses of order recipients; identifiable; usage scope is delivery; recipients include approved partners."

**Poor rationale:** "Important data"; "Has PII"; "I think a high label should be used"; "Scanner said so."

The rationale should use **descriptions of categories and context**, without placing real phone numbers, real names, access keys, medical content, or trade secrets in comments. Metadata itself also requires appropriate access control and retention.

### 8.3. Decision states

| Illustrative state | Meaning | Required action |
|---|---|---|
| `UNLABELED` | No decision yet | Do not default to `PUBLIC`; open review |
| `PROPOSED` | Label proposal exists | Await assessment by authorized person |
| `NEEDS_REVIEW` | Missing evidence or hard-to-classify content | Verify within permitted scope |
| `APPROVED` | Decision approved | Map to policy and verify enforcement |
| `VERIFIED` | Checked within recorded scope, version, and environment | Monitor drift and changes |
| `STALE` | Label is likely no longer appropriate | Reassess before high-risk operations |
| `CONFLICT` | Sources suggest different labels | Do not downgrade by default; resolve dispute |
| `RETIRED` | Asset/version no longer active | Handle lifecycle and retain necessary history |

`APPROVED` and `VERIFIED` are not synonymous. A label may be approved in the catalog while the export system has not yet integrated the policy. Technical status must be represented honestly.

## 9. How to apply manual labels across different surfaces

### 9.1. Data catalogs and databases

Reviewers attach labels in the catalog with a stable `asset_id`, clear scope, and policy version. If the platform supports field-level metadata, fields with distinct characteristics should be recorded rather than applying only one blanket level to the database.

Schemas must be checked when columns are added. A free-text `notes` column or a `device_id` linkable to a user can alter risk in ways the field name does not immediately reveal.

### 9.2. PDFs, documents, and spreadsheets

Manual labels can be applied via:

- Document metadata.
- Attributes stored by the document management system.
- Readable banners/headers/footers or watermarks.
- Sidecar records linking `file_id` to policy.
- Download/sharing permissions on the repository.

**Watermarks do not block copying, screenshots, or format conversion**, and metadata can be stripped upon file download. Protection must rely on permission policies and copy governance.

### 9.3. Applications and APIs

A UI may display labels such as "Recipient Information – Restricted Sharing," but callers must still be authenticated and authorized by job function. Never treat a client-supplied `classification: PUBLIC` field as a trusted label.

Decision systems must retrieve labels from managed metadata or trusted sources, while also evaluating **identity, role, data object, purpose, and sharing conditions**.

### 9.4. Logs and events

An `INFO` log may contain personal data, whereas an `ERROR` log sometimes only contains an error code. **Log severity is not a classification label.** If logs contain raw payloads or tokens, the log emitter must be fixed; do not use a high label to justify recording unnecessary secrets.

With message brokers, labels can be carried in envelopes or managed via a schema registry. However, queues/DLQs, retries, and consumers may strip headers; label propagation and fallbacks when metadata is missing must be tested.

## 10. Manual labels and automated sensitive-data detection systems

DLP, regex, schema discovery, or automated classifiers can suggest labels for `email`, `phone`, or `address` fields, but they produce both **false positives** and **false negatives**.

### 10.1. Situations prone to inaccuracy

| Automated signal | Hasty conclusion | What humans must verify |
|---|---|---|
| 10-digit string | "Definitely a personal phone number" | Could be an internal code, synthetic data, or a real phone number |
| Field named `session_id` | "Just technical metadata" | Does it link to an account or per-user behavior? |
| Email hash | "Anonymized, safe to publish" | Can it be matched and re-linked? |
| File without the word "confidential" | "Not sensitive" | Does content have secrets, personal data, or business info? |
| Table without names | "No personal data" | Are there indirect identifiers, join tables, and behavioral history? |
| Aggregate report | "Definitely PUBLIC" | Are there very small groups or inference risks? |
| `DEBUG` log | "All DEBUG logs are RESTRICTED" | Label depends on content, permissions, and impact, not just level |

### 10.2. How human-in-the-loop works

```mermaid
flowchart LR
    D[Discovery / DLP] --> P[Propose label and evidence]
    P --> R{Reviewer}
    R -->|Accept| A[Approve label]
    R -->|Adjust| C[Record rationale and criteria]
    R -->|Insufficient info| N[NEEDS_REVIEW]
    C --> A
    A --> M[(Classification Registry)]
    M --> E[Policy / Access / Export]
    N --> V[Gather additional metadata]
    V --> R
```

A machine-suggested label does not authorize processing data outside scope. When disputes arise, **the accountable approver must be clearly identified**. Sensitive cases should not be automatically downgraded based on a classifier's confidence score.

### 10.3. Improving quality with minimal evaluation data

When evaluating discovery accuracy, finding counts, data groups, error types, and transformed sample metadata can be used. Avoid collecting full sensitive records into a new label-testing dataset. If examples are needed, use **synthetic fixtures** or appropriately processed and controlled samples.

## 11. Labels following data across copying, transformation, and sharing

A manual decision may be right at the source yet lost when a user downloads a CSV, sends an email, replicates a table, writes to cache, or transfers to a partner.

### 11.1. Illustrative flow

```mermaid
flowchart LR
    O[(Labeled Order DB)] --> A[Shipping API]
    A --> Q[(Queue / DLQ)]
    Q --> S[Shipping Service]
    S --> P[Carrier Partner]
    O --> X[Export Job]
    X --> F[(CSV / Object Storage)]
    O --> B[(Backup)]
    O --> T[Policy-compliant Staging/Test]
    A --> L[(Log / Trace)]
    O --> G[Aggregation]
    G --> R[(Aggregate Report)]
```

Each branch raises questions:

- Are the label, data category, and purpose of the **actual payload** recognized?
- Is the source label inherited, mapped, or in need of reassessment after transformation?
- Does the recipient use a different taxonomy or receive only handling rules?
- If the label does not travel with the file or message, is there a registry mapping and policy at the destination?
- Does the copy have its own **permissions, retention, and deletion workflow**?
- If the report is aggregated, is individual inference still possible?

### 11.2. Inheritance and reclassification

A common principle is to protect a container at the level suitable for the most sensitive content it can hold; however, **"take the highest label" must not be treated as a sufficient algorithm for all data**. Combined datasets sometimes create new risk higher than any individual source, whereas datasets with genuinely reduced granularity may require reassessment.

**Downgrading** a label after masking or pseudonymization must be based on linkability and where the original data still exists. Encrypting or partially masking values does not automatically make data cease to be personal data.

### 11.3. When labels are missing or wrong

Fallback rules can be established:

1. Never default `UNLABELED = PUBLIC`.
2. Route the asset into a review queue with an owner and deadline.
3. For high-risk operations such as public export or external sharing, block or require policy-based approval.
4. Keep evidence of where metadata was lost: ETL, API serialization, object copy, file download, or restore.
5. Update mappings and tests to prevent recurrence.

Choosing a fallback must consider operational viability and risk level; do not design a mechanism that halts the entire service without an appropriate decision.

## 12. From labels to lifecycle protection measures

Manual labels are valuable when implementers know **which handling decisions must change**.

| Activity | How does the label help? | What additional controls are needed? |
|---|---|---|
| **Collection** | Identify high-risk fields | Purpose statement, necessity assessment, minimal forms/APIs |
| **Usage** | Guide protection level per field/set | Authorization by role/object/purpose |
| **Display** | Identify fields requiring default masking | Masking at API/UI and full-view permissions |
| **Sharing** | Alert/trigger export checks | Field limits, recipients, approvals, and processing conditions |
| **Logging** | Help locate sources that must not log raw payloads | Log allowlists, source redaction, error-path testing |
| **Analytics** | Identify raw data needing restricted access | Projection, aggregation, granularity reduction, avoid out-of-purpose profiling |
| **Retention** | Flag assets needing lifecycle rules and review priority | Retention per purpose/obligation, verified expiration jobs |
| **Data deletion** | Locate where related data resides | Inventory, lineage, deletion workflow, exception handling |
| **Backup** | Determine protection level for snapshots | Encryption, restore permissions, expiration schedule, re-applying deletions |
| **Test/staging** | Warn when copying production data | Synthetic data, verified transformation, exceptions and expiration |

**A label does not automatically determine the number of retention days.** Data may need to be kept according to applicable purposes and obligations; if no longer needed, its lifespan should be reduced. Wanting to reduce risk does not mean indiscriminately deleting data needed for recovery or valid obligations.

### 12.1. Masking is not a reason to automatically downgrade a label

If the UI displays `090****567`, the database, events, logs, or export files may still hold the full number. When labeling a **source asset**, original content must be evaluated; when labeling a **derived copy**, one must assess whether re-linking remains possible.

### 12.2. Do not extend lifecycle just to retain evidence

A manual labeling record should store rationale and decisions as metadata, without copying full real customer data to prove the label. The approval record itself requires separate permissions and retention.

### 12.3. Deleting at the source does not mean deleting every copy

Data may remain in caches, indexes, queues, exports, backups, or third parties. A classification decision can help locate places requiring handling, but deletion must use a **deletion workflow** and an appropriate basis for each location; immutable backups may require lifecycle mechanisms and post-restore handling rather than immediate single-record deletion.

## 13. Managing downgrades, label removal, and disputes

### 13.1. Why downgrading requires caution

Downgrading from `RESTRICTED` to `INTERNAL` can cause systems to open read access, allow exports, or alter storage behavior. Thus, **reclassification** can be a significant security change rather than merely editing a metadata cell.

Proposed downgrade reasons such as "high storage cost," "team wants easier access," or "data is hashed" are insufficient without verifying content and impact.

### 13.2. Sample decision workflow

1. Record asset, current label, proposed label, rationale, and requester.
2. Verify current data, transformations performed, identifiability, and copies.
3. Assess new context: purpose, recipients, combination risks, applicable obligations.
4. Obtain review/approval from the authorized party based on change magnitude.
5. Check impact on permissions, masking, exports, retention, and third parties.
6. Preserve history: old label, new label, scope, policy version, approver, and effective date.
7. Update destinations and test policies after the change.
8. Monitor older copies that still carry different labels or permissions from the new decision.

**Old labels should not be overwritten directly at the cost of losing history.** When accountability or version restoration is needed, the organization must know which label applied at that point in time.

### 13.3. Handling disagreements between teams

For example, a Data Scientist argues a dataset is `INTERNAL` because names were replaced with IDs; Security proposes `RESTRICTED` because the IDs can join to the accounts table. The resolution is to inspect **mapping tables, join permissions, ID stability, granularity, and means reasonably likely to be used for re-identification**, rather than deciding by the speaker's seniority.

While assessment is incomplete, an approved temporary protection level is required; do not default to a low label for convenient access.

## 14. Verifying manual label quality

Manual labels can be wrong even when chosen by an experienced person, especially when assets change without review. Quality should be monitored systematically.

### 14.1. Types of errors to detect

| Error | Sign | Measure |
|---|---|---|
| **Unlabeled** | New asset has no owner/label | Discovery, inventory, and review queue |
| **Under-labeled** | Dataset contains sensitive data not reflected by label | Reassess based on content, joins, and destinations |
| **Over-labeled without rationale** | Everything is "RESTRICTED" without criteria | Review taxonomy and record consistent rationale |
| **Wrong scope** | Field label mistakenly applied to another file | Specify applicability unit and mapping |
| **Stale label** | Schema/consumers changed after review date | Reassessment triggers, version reconciliation |
| **Label lost on export** | CSV or new object lacks mapping | Test propagation and fallback |
| **Dishonest status** | `VERIFIED` despite never checking production | Separate approved/verified and record evidence scope |
| **Permissions mismatch label** | Badge exists yet endpoint is overly permissive | Test authorization and server-side export controls |

### 14.2. Practical tests

- Select an asset and reconcile its label against the current schema and data map.
- Add a synthetic sensitive field in staging: does the workflow require a review?
- Send an export: are labels and permissions protected at the destination?
- Test whether an unauthorized user can alter labels via API.
- Trace an event through queue, retry, and DLQ: is metadata lost?
- Test an aggregate dashboard: can users drill down to source data without permission?
- Check error logs: do they record raw data from assets labeled restricted?
- Test backup restore: are required permission/lifecycle rules re-applied?
- Audit approval records: are actor, date, policy, scope, and rationale verifiable?

### 14.3. Tracking metrics

Useful metrics include:

- Percentage of in-scope assets with a label and owner.
- Percentage of labels reviewed within the risk-based cycle.
- Percentage of labeled assets missing links to data map or policy.
- Count of unresolved `STALE`, `CONFLICT`, and `NEEDS_REVIEW` labels.
- Count of exports/pipelines dropping label metadata.
- Percentage of permission, masking, or logging tests meeting related controls.
- Percentage of downgrade requests with approval records and post-change verification.

**High coverage does not mean accurate labels.** Quality verification sampling, error-type analysis, and system coverage checks are necessary. Do not drive "100% completed" by slapping the same label on every asset without inspecting content.

## 15. End-to-end example: manual classification of delivery data

An e-commerce application has the following system components:

- `orders.shipping_details`: tracking code, recipient, phone, address, status.
- `shipping.dispatch_event`: delivery event placed on a queue.
- `shipping.export_csv`: file exported to a shipping carrier partner.
- `ops.shipping_metrics`: report of order counts by week and region.
- `logs.shipping_error`: error handling log with request reference.
- `backup.orders_snapshot`: copy for recovery.

### 15.1. Illustrative decision table

| Asset | Content and context | Classification proposal for review | Application notes |
|---|---|---|---|
| `orders.shipping_details` | Recipient identity, contact, address | `RESTRICTED` per sample taxonomy | Field-level protection, order-scoped permissions, and purpose |
| `shipping.dispatch_event` | May carry minimal delivery field set | Reconcile payload; generally no lower than appropriate for contained data | Check event schema and DLQ |
| `shipping.export_csv` | Copy containing multiple orders sent to recipient | Assess entire file and export permissions; level may be high | Attach file–label–recipient–retention mapping |
| `ops.shipping_metrics` | Aggregated order counts by week and region | Reassess; may differ from raw source if risk is sufficiently reduced | Check small groups, inference potential |
| `logs.shipping_error` | Error code and request reference, occasionally exception message | Depends on actual content and linkability | Do not log raw request; fix emitter if excess data appears |
| `backup.orders_snapshot` | May contain full source data | Protect according to snapshot content and backup policy | Restore permissions, retention, post-restore handling of deleted data |

This is a **proposed analysis for the lesson**, not the final label of a live system. Approval must rely on actual policy, purpose, and evidence.

### 15.2. A disputed decision

The analytics team wants to downgrade `ops.shipping_metrics` to `PUBLIC` to publish a dashboard. Before approving, the Data Owner must check:

- Does the report contain only order counts or also `customer_id`, addresses, or very granular region codes?
- Is there any group with only one order that leaks information?
- Can the report be joined with other public information to infer an individual?
- Do drill-down or export permissions lead back to source data?
- Does publication fit the purpose and applicable obligations?

If data is insufficient to conclude, maintain `NEEDS_REVIEW` and apply temporary access restrictions per policy; do not publish merely because the dashboard shows aggregate numbers.

### 15.3. Labeling is not enough to reduce data

Even if `shipping.export_csv` is labeled `RESTRICTED`, the file might still contain date of birth or marketing preferences unnecessary for delivery. Data minimization requires **removing surplus fields from the export contract**, not just changing the label.

Similarly, a classified log should not retain plaintext phone numbers and addresses if investigation goals can be met with a request reference, error code, and timestamp.

## 16. Hands-on exercise: assigning manual labels to a new dataset

**Scenario:** The product team is deploying a feature to send PDF receipts after customers complete an order. Data flows through the Order DB, Receipt Service, object storage, email provider, logs, retry queue, backups, and staging. Some PDFs contain buyer names, emails, and transaction details; other documents are synthetic receipt templates used for QA.

### 16.1. Tasks

1. List **at least six assets** requiring classification, distinguishing real receipt files, templates, logs, archives, and test copies.
2. Identify **data category**, identifiability, and impact for each asset; do not rely solely on the filename `receipt.pdf`.
3. Write a brief **purpose statement** for generating, sending, and allowing re-downloads of receipts.
4. Propose labels using the illustrative `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED` taxonomy and **record rationales**. Distinguish proposed from approved labels.
5. Identify who holds permissions to **propose, approve, edit, view metadata, and read content**, and why those permissions should not automatically overlap.
6. Propose a metadata record for an exported PDF, including `file_id`, source asset, label, policy version, owner, recipient, retention, and review state.
7. Describe how the label follows the PDF across object storage, email provider, exports, and backups, as well as the fallback if label metadata is lost.
8. Present three changes that can trigger re-review: adding a field, adding a partner, using for different analytics, changing retention, or bringing production data into staging.
9. Name **five verification pieces of evidence** for download permissions, label mapping, masking/logging, retention, and test data.
10. Explain why marking `RESTRICTED` does not replace reducing fields in the PDF or policy-based deletion/expiration requirements.

### 16.2. Illustrative solution

**Purpose statement:** "Use the receipt email address and necessary transaction details to generate, send, and allow buyers to retrieve receipts for completed orders within the approved scope."

| Asset | Proposal for review | Rationale and controls |
|---|---|---|
| Real PDF receipt | `CONFIDENTIAL` or `RESTRICTED` per impact/policy | Contains transaction details linked to an individual; order-scoped download permissions and time limit |
| Synthetic PDF receipt | Assess separately; may be lower if genuinely unlinked to real people | QA needs fake data containing no production info |
| `receipt_email_event` | Classify by actual field set received | Avoid sending full customer objects or tokens |
| Email provider copy | Protect per sent data and recipient requirements | Define purpose, responsibilities, retention, and request handling path |
| Object storage | Protect per actual PDF, not just bucket name | ACLs, download links, and object lifecycle |
| Receipt sending log | Classify by request reference and actual content | Do not log raw PDFs, emails, or tokens unnecessarily |
| Backup | Protect per snapshot, separate policy | Restore permissions and post-recovery handling of expired data |

**Required explanation:** A fake PDF created from synthetic content may not require the same label as a real PDF, but one must verify that images, emails, and phone numbers do not belong to or link to real people. Downgrading based on renaming a file is wrong.

**Five sample pieces of evidence:** owner approval decision; file ID–label–policy mapping; negative test showing another order's user cannot download the PDF; log test showing no raw PDF/token in error paths; lifecycle report and verification that staging uses synthetic data.

### 16.3. Self-grading criteria

A good submission must explain the **classification unit**, **rationale for chosen level**, **accountable owner**, **approval state**, **data flows and copies**, while stating **enforcement measures and evidence**. Do not invent legal conditions or fixed retention day counts without an applicable policy.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Manual label means users pick colors as they like." | Inconsistent, hard to account for | Have taxonomy, criteria, scope, and approvers |
| "Having a label means access permissions are right." | API/export remains overly permissive | Separate labels and permissions; verify server-side |
| "PII always equals RESTRICTED." | Ignores context, impact level, and policy | Assess labels against approved criteria |
| "No name means no personal data." | Misses indirect IDs, joinability, behavioral history | Check linkability to individuals |
| "Masked or hashed means it can be auto-downgraded." | Original data and mapping tables may still exist | Reassess substantively with approval and copy checks |
| "Just accept whatever DLP suggests." | False positives/negatives, wrong labels | Risk- and evidence-based human review |
| "Manual labels don't need recorded rationale." | Successors won't know why the level was chosen | Store `decision_ref`, policy, and minimal rationale |
| "Only label the source table." | Logs, exports, queues, backups, or partners lose labels | Data map, propagation/mapping, and fallback |
| "Data viewers can downgrade labels themselves." | Permissions and destinations can expand uncontrollably | Separate propose/approve/edit permissions and audit |
| "Aggregate datasets are always PUBLIC." | Small groups can infer individuals | Check inference risk and publication context |
| "Once a label is right, it lasts forever." | Schema, purpose, recipients, and policy change | Review triggers, versioning, and `STALE` handling |
| "Label data to keep it longer." | Increases copies serving no purpose | Retention per obligation/purpose and minimization |
| "Deleting from the database removes all copies." | Exports, caches, backups, and vendors still store it | Deletion workflow and per-location verification |

## 18. Controlled manual labeling checklist

- [ ] Scope clearly defined: field, record, dataset, file, event, or data flow.
- [ ] `asset_id`, owner, and processing purpose documented.
- [ ] Current effective taxonomy and label criteria applied.
- [ ] Content, indirect identifiability, combined sets, and CIA impact examined.
- [ ] Personal data, business data, secrets, and context-sensitive information assessed.
- [ ] Unnecessary real data excluded from review records or tickets.
- [ ] Proposed label has clear rationale, source, and status; not marked `VERIFIED` before checking.
- [ ] Proposer, approver, and permission implementer clearly assigned.
- [ ] Version, timestamp, policy reference, and change history present.
- [ ] Separate workflow exists for label removal/downgrade or resolving conflicting proposals.
- [ ] APIs, exports, events, caches, logs, backups, staging, and third parties have proper mappings and protection levels.
- [ ] Labeling does not replace data minimization, masking, authorization, and processing-condition reviews.
- [ ] Retention rules, deletion paths, owners, and per-location verification results exist.
- [ ] Label loss on copy/transformation checked; fallback does not default to `PUBLIC`.
- [ ] Reassessment triggers exist for added fields, purposes, consumers, recipients, or policy changes.
- [ ] Enforcement evidence exists: permissions, log redaction, exports, lifecycle, and critical asset reviews.

**Takeaway:** A **manual label is a human-accountable classification decision**, not a decorative icon or an automatic conclusion about the lawfulness of data processing. A label has value when it **matches content and context, has sound justification, clear scope and history, propagates to the right processing points**, and drives real measures for **minimal collection, sharing limits, masking, retention, deletion, and protection of logs, backups, exports, and test data** throughout the lifecycle.
