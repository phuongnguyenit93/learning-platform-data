# Label vocabulary – Data Label Vocabulary

**Label vocabulary** is a set of **terms, identifiers, definitions, and label usage rules** standardized across an organization. Labels are used to describe a characteristic of data, such as sensitivity level, information group, processing purpose, sharing conditions, or review status. A well-designed vocabulary enables development, security, operations, data governance teams, and partners to exchange information using clearly defined concepts, rather than each team inventing its own names.

For example, the application team labels an email field as CONFIDENTIAL, the document management tool calls it SENSITIVE, and the data export dashboard writes PRIVATE. Without a shared vocabulary and mapping rules, the organization can hardly tell whether these are three different levels or three names for the same level. The consequence can be inconsistent access rights, masking, and sharing policies.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, Label vocabulary supports policy design from **inventory, data classification, defining purpose and sharing scope** to enforcing measures for **collection limitation, masking, retention, deletion, protecting logs, copies, and test data**. Labels do not replace these decisions: they are the standard language to describe and communicate decisions to enforcement systems.

## 1. Why is a unified label vocabulary needed?

A system may store data in databases, object storage, ticketing systems, caches, data warehouses, export files, logs, and backup repositories. Different systems may use different terms and data types to mark labels. Without standard definitions, an asset considered "confidential" at the source may turn into "internal" when exported to CSV simply because the receiving tool does not recognize the source code.

A label vocabulary solves the following problems:

1. **Reduces ambiguity:** clarifies what a label actually means and in which cases it applies.
2. **Ensures consistency:** the same canonical value is understood identically across APIs, catalogs, data stores, and policies.
3. **Supports automation:** systems can validate label codes, reject unknown codes, and link labels to access rule sets.
4. **Supports accountability:** each label has an owner, policy version, assignment reason, and change history.
5. **Reduces risks from copies:** appropriate labels are propagated to export files, derived tables, logs, or new assets.
6. **Supports gap analysis:** identifies unlabeled assets, stale labels, conflicting labels, or objects not yet reviewed.

**A label is metadata, not the protection measure itself.** Writing `label=RESTRICTED` in YAML does not automatically encrypt data, close export permissions, or delete expired files. The value of the vocabulary emerges when the organization defines how to verify and enforce the decisions attached to the label.

## 2. Separating label axes: do not mix every meaning into one field

Many systems use a single field named `label` to denote completely different concepts. A record may simultaneously contain contact data, be at the CONFIDENTIAL level, and be processed for delivery. These are **not three levels of a single classification scale**.

| Label axis | Question answered | Reference values | Role |
| --- | --- | --- | --- |
| **Sensitivity / confidentiality** | What is the impact if data is disclosed or misused? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Select protection level and read/share restrictions. |
| **Data category** | Which content group does the data belong to? | CONTACT_DATA, IDENTITY_DATA, FINANCIAL_DATA, AUTH_SECRET, FREE_TEXT | Support inventory, detection, and type-based handling rules. |
| **Processing purpose** | For what objective is the data used? | ORDER_FULFILLMENT, SUPPORT_RESPONSE, SECURITY_INVESTIGATION | Limit usage and demonstrate necessity. |
| **Handling restriction** | Are there additional handling constraints? | NO_EXTERNAL_SHARE, EXPORT_REVIEW_REQUIRED | Define specific conditions, not replacing sensitivity level. |
| **Review state** | How far has the label been assessed/approved? | PENDING_REVIEW, APPROVED, EXPIRED | Process status, not sensitivity tier. |
| **Origin / evidence** | Where did the label come from and how certain is it? | AUTO_DETECTED, OWNER_ASSIGNED, REVIEWER_APPROVED | Distinguish automated signals from confirmed decisions. |

An example of metadata for an email field can be represented as:

~~~json
{
  "field": "contactEmail",
  "sensitivity": "CONFIDENTIAL",
  "categories": ["CONTACT_DATA", "PERSONAL_DATA"],
  "allowedPurposeRefs": ["SUPPORT_RESPONSE"],
  "reviewStatus": "APPROVED",
  "origin": "DATA_OWNER_REVIEWED"
}
~~~

The values above are illustrative only. Labels must be defined according to actual policy, and the `allowedPurposeRefs` field needs to be linked to **verifiable enforcement permissions**, not merely a display list.

### Three confusions to avoid

- **CONTACT_DATA is not a security level:** data category describes the content; sensitivity level must also consider the subject, disclosure scope, and context.
- **PENDING_REVIEW is not the lowest level:** it indicates there is not yet enough basis for approval, so sharing activities must be handled cautiously.
- **RESTRICTED is not a processing purpose:** even data protected at a high level can still be misused for the wrong purpose if the system does not check processing permissions.

## 3. Four-tier sensitivity label vocabulary – a standardized example

An organization may have three, four, or more levels. The following vocabulary only illustrates how to name codes and write descriptions; it is **not a mandatory specification**.

| Canonical ID | Display name | Short definition | Example | Notes |
| --- | --- | --- | --- | --- |
| **PUBLIC** | Public | Approved for public release for specific content and version. | Published FAQ, approved public documentation. | Still requires integrity protection and edit permissions. |
| **INTERNAL** | Internal | Not intended for the general public; only for internal use with a valid need. | Operational guides, routine process information. | Does not mean every employee has access. |
| **CONFIDENTIAL** | Confidential | Unauthorized disclosure or misuse could cause significant impact. | Support records containing personal data, unpublished business information. | Restricted by role and purpose; protect copies as well. |
| **RESTRICTED** | Strictly Restricted | Disclosure or abuse could cause particularly severe consequences. | Production secret keys, certain highly sensitive identity records. | Very narrow permissions and sharing paths, special controls. |

Each definition needs **boundary criteria**: when an object moves from INTERNAL to CONFIDENTIAL, when RESTRICTED is required, and who has authority to decide unclear cases. Both appropriate examples and **inappropriate** examples should be provided to avoid over-labeling or under-labeling.

Some policies also evaluate **integrity** and **availability** separately. For example, a PUBLIC document may still require high integrity; a billing system requires high accuracy even though part of the information is displayed to customers. Confidentiality, integrity, and availability should not be forced into a single scale if doing so obscures control meaning.

## 4. Data category vocabulary: naming by content characteristics

Data category describes **what the data is**, helping inventory owners, detectors, and purpose decision-makers choose the right rules. One field may belong to multiple categories.

| Reference Canonical ID | Scope | Example fields or documents | What to check |
| --- | --- | --- | --- |
| **CONTACT_DATA** | Channels used for contacting | Email, phone number, postal address | Contact purpose, recipients, channel changes. |
| **IDENTITY_DATA** | Attributes identifying or linking identity | Name, accountId, contextual identifier numbers | Identifiability and linkability with other systems. |
| **AUTH_SECRET** | Secrets used for authentication/authorization | Password, access token, API key | Avoid logging, restrict export; incident response if exposed. |
| **FINANCIAL_DATA** | Transaction or financial information | Payment value, account, vouchers | Data type, obligations, and level of detail. |
| **TRANSACTION_DATA** | Business data of a transaction | Order ID, status, processing history | May be linked to an individual even without containing a name. |
| **LOCATION_DATA** | Location information | Coordinates, address, or movement area | Precision, history, and inference capability. |
| **FREE_TEXT** | Text entered by users or staff | Ticket descriptions, notes, conversations | May unexpectedly contain multiple data groups. |
| **DOCUMENT_ATTACHMENT** | Attached documents | PDF, images, archives, spreadsheets | Need to inspect content, permissions, embedded components. |
| **AUDIT_EVENT** | Events for traceability | Actor ref, action, outcome, timestamp | Integrity, read permissions, retention. |
| **OPERATIONS_TELEMETRY** | Operational and performance data | Duration, error code, trace metadata | Avoid copying unnecessary payloads, tokens, or identifiers. |

Categories should not be interpreted as an exhaustive list of every legal case. Technical category names and legal concepts may not align completely. If special categories are needed under applicable regulations, definitions must be reviewed by responsible personnel and mapped to the corresponding framework.

### Multi-label is normal

The `contactEmail` field may carry both CONTACT_DATA and IDENTITY_DATA because it is used for both contact and login. A `FREE_TEXT` ticket may contain CONTACT_DATA, FINANCIAL_DATA, or AUTH_SECRET entered by the user. Therefore, **category can be a multi-valued set**; sensitivity level is still evaluated based on actual content and combined risks.

When content is unknown, use a pending-inspection state. Do not set category to NONE simply because a detector found no pattern: a negative result may be due to scanned files, language, parser errors, or missing detection rules.

## 5. Naming rules: canonical ID, display name, and alias

A stable vocabulary needs to separate **machine-readable codes** from **user-facing display names**.

| Component | Example | Principle |
| --- | --- | --- |
| **Canonical ID** | CONFIDENTIAL | Stable, unique within namespace, independent of display language. |
| **Vietnamese display name** | Mật | Can be localized and clearly explained. |
| **English display name** | Confidential | Serves multilingual teams and tools. |
| **Description** | Unauthorized disclosure has significant impact | Definition with applicability conditions and examples. |
| **Namespace** | sensitivity | Do not confuse CONFIDENTIAL with category or status. |
| **Legacy alias** | PRIVATE | Used only to support migration after verifying legacy meaning. |
| **Version / status** | v1 / ACTIVE | Indicates which vocabulary is currently in force. |
| **Owner** | data-governance | Role maintaining definitions, reviews, and deprecation. |

Recommendations:

1. Use short, stable, unambiguous IDs; for example, uppercase characters and underscores by convention.
2. Do not embed specific legal meanings into names when not yet established; descriptions must follow policy.
3. **Do not reuse old IDs for new meanings.** If a change alters applicability conditions, a new version or new code and a migration plan are required.
4. Avoid using translated display names directly as comparison values in code.
5. Aliases must have **explicit mapping and transition deadlines**; if PRIVATE previously carried two meanings, do not automatically map all of them to CONFIDENTIAL.
6. Include descriptions of valid use cases, non-use cases, and links to handling policy.

### Example error when not standardized

An API returns:

~~~json
{
  "classification": "Mật"
}
~~~

An application receiving data from another country only understands PRIVATE or CONFIDENTIAL. When it does not recognize the string "Mật", it may bypass sharing rules. API contracts should use **schema-validated canonical codes**, for example:

~~~json
{
  "classification": "CONFIDENTIAL",
  "vocabularyVersion": "DATA_LABELS_V1"
}
~~~

The UI may display "Mật", "Confidential", or another localized name, but authorization decisions must not depend on localized strings.

## 6. Metadata model for a standardized label

A vocabulary entry needs enough information for users to understand the label and for systems to use it. Example logical YAML structure:

~~~yaml
vocabulary:
  id: DATA_LABELS
  version: "1.0"
  ownerRole: data_governance
  namespaces:
    sensitivity:
      cardinality: ONE
      values:
        - id: PUBLIC
          displayNameVi: "Công khai"
          definition: "Nội dung đã được duyệt để công bố"
          handlingPolicyRef: PUBLIC_HANDLING
        - id: INTERNAL
          displayNameVi: "Nội bộ"
          definition: "Giới hạn trong phạm vi công việc nội bộ"
          handlingPolicyRef: INTERNAL_HANDLING
        - id: CONFIDENTIAL
          displayNameVi: "Mật"
          definition: "Tiết lộ có thể gây tác động đáng kể"
          handlingPolicyRef: CONFIDENTIAL_HANDLING
        - id: RESTRICTED
          displayNameVi: "Hạn chế nghiêm ngặt"
          definition: "Tiết lộ có thể gây hậu quả rất nghiêm trọng"
          handlingPolicyRef: RESTRICTED_HANDLING
    categories:
      cardinality: MANY
      values:
        - CONTACT_DATA
        - IDENTITY_DATA
        - AUTH_SECRET
        - FINANCIAL_DATA
        - FREE_TEXT
    reviewState:
      cardinality: ONE
      values:
        - PENDING_REVIEW
        - APPROVED
        - EXPIRED
  compatibility:
    unknownSensitivity: DENY_HIGH_RISK_SHARING
    aliasesRequireExplicitMapping: true
    downgradeRequiresReview: true
~~~

This is a **descriptive template** for designing a policy registry or data catalog; it is not a configuration automatically understood and applied by every product. Each organization must define how to map it to policy engines, schema validators, storage metadata, and audits. Also avoid treating the ONE/MANY notation in the example YAML as an independent technical standard.

## 7. Assigning labels to assets, fields, and copies

Labels can be attached at the repository, bucket, database, table, column, document, file, event, or record level. The labeling level must correspond to the **actual access path** and the ability to enforce controls at that level.

| Labeled unit | Example | Usage and limitations |
| --- | --- | --- |
| **Repository/bucket** | support-attachments | Serves as a baseline for the whole area; a file may require a higher level. |
| **Table/dataset** | support_tickets | Helps manage access at the collection level; does not replace field-level labels if multiple levels exist. |
| **Field/column** | contactEmail | Can be restricted/masked individually if infrastructure supports field-level enforcement. |
| **Document/file** | scan-identity-doc | Classified by content and version, including embedded files. |
| **Event/payload** | OrderStatusChanged | Publish only fields needed by consumers; check for tokens/PII. |
| **Derived/export** | support-summary.csv | Must be evaluated by resulting content, not automatically inheriting a lower level. |
| **Log/trace** | audit event or error log | May contain identifiers or secrets; protect according to actual content. |

### Conservative inheritance rules

Suppose the `ticket` table has `issueType` at INTERNAL, `contactEmail` at CONFIDENTIAL, and `identityDocument` file at RESTRICTED.

- **Full-table copy:** requires a protection level sufficient for the most sensitive field readable by the account.
- **API returning only `issueType`:** output can be evaluated separately, but linkability via `ticketId` and external sources must be considered.
- **Cache containing the entire record:** must not be treated as INTERNAL just because it is a short-lived cache.
- **Redacted document:** remaining content, identifiability, and storage of the original/mapping table must be assessed before considering a downgrade.
- **Multi-source combined dataset:** may carry higher risk than each individual source, so the final label requires review.

If an organization defines a sensitivity order PUBLIC → INTERNAL → CONFIDENTIAL → RESTRICTED, collection-level protection rules can start from **the highest level of accessible content**. This is not a complete algorithm for classifying every transformation; aggregation or combination still requires contextual assessment.

### When labels conflict

For example, a file is marked CONFIDENTIAL by the data owner, but a pipeline detects a potentially still-valid token. Do not automatically pick the lower level to keep the pipeline running. Conservative protections should be kept, a review-required state attached, authorized personnel notified, and an incident process considered if a real secret is found.

## 8. Label vocabulary and policy enforcement

Labels must be connected to decisions on **who is allowed to do what**, but labels alone should not decide all usage permissions. A CONFIDENTIAL document may be read by support staff to resolve a ticket, yet must not be used for advertising or sent to an out-of-scope AI tool.

| Label or attribute | Meaning for policy | Example |
| --- | --- | --- |
| sensitivity=PUBLIC | Approved content can be published, while protecting edit rights and integrity | Officially published FAQ |
| sensitivity=CONFIDENTIAL | Restrict read, search, and export by role, scope, purpose | Ticket with email, private content |
| sensitivity=RESTRICTED | Special controls, narrow recipients, and access monitoring | Secret keys or sensitive identity documents |
| category=AUTH_SECRET | Do not put secrets in logs, URLs, tickets, or test files | Production access token |
| category=CONTACT_DATA | Verify contact purpose and recipient list | Email/phone for notifications |
| purpose=DELIVERY_CONTACT | Only fields required for delivery are accessible | Recipient phone number for an order currently out for delivery |
| reviewState=PENDING_REVIEW | Do not expand access/sharing because no conclusion exists yet | Attachment not yet fully inspected |

**Logical check order:** authenticate user or service → resolve approved policy → check label, purpose, resource, action, recipient, and scope → return appropriate fields → log safe audit event.

~~~mermaid
flowchart TD
    A["Data read / export request"] --> B["Authenticate subject and purpose context"]
    B --> C["Fetch canonical label + version from catalog"]
    C --> D["Check code, review state, and policy"]
    D --> E{"Approved and authorized?"}
    E -->|No| X["Deny / route to review"]
    E -->|Yes| F["Restrict fields, records, and recipients"]
    F --> G["Mask / transform if required"]
    G --> H["Return data and log safe audit metadata"]
    H --> I["Track copies, retention, and deletion"]
~~~

The label-based handling matrix must be governed as an independent, versioned policy; changing the vocabulary must not automatically relax permissions. If a connector does not understand a label or receives an unknown code, the safe behavior is **not to auto-downgrade and not to expand sharing** until an approved mapping exists.

## 9. Linking labels with data inventory and processing purposes

A catalog record can describe multiple label axes while keeping clear **source data, scope, and accountable owners**.

~~~yaml
asset:
  assetId: support-tickets
  sourceSystem: support-service
  dataOwner: support_operations
  technicalOwner: support_platform
  environment: production
  vocabularyRef: DATA_LABELS@1.0
  sensitivity: CONFIDENTIAL
  reviewState: APPROVED
  purposeRefs:
    - SUPPORT_RESPONSE
  categories:
    - FREE_TEXT
    - CONTACT_DATA
  fields:
    issueType:
      sensitivity: INTERNAL
      categories: [TRANSACTION_DATA]
    contactEmail:
      sensitivity: CONFIDENTIAL
      categories: [CONTACT_DATA, IDENTITY_DATA]
    customerMessage:
      sensitivity: CONFIDENTIAL
      categories: [FREE_TEXT]
  retentionPolicyRef: SUPPORT_TICKET_RETENTION
  sharingPolicyRef: SUPPORT_DATA_SHARING
  reviewTriggers:
    - new_data_field
    - new_purpose
    - new_recipient
    - data_combination
    - access_boundary_change
~~~

In the example, table-level and field-level labels align once all fields have been assessed. If a new field contains RESTRICTED data while the API still uses table-wide read permissions, configuration must be updated before opening access. The catalog should reference **classification decisions and inspection results**, rather than only holding label strings.

### Can a label replace processing purpose?

No. A CONFIDENTIAL dataset may be used for SUPPORT_RESPONSE and may be inappropriate for MARKETING. Having permission to read sensitive data for support does not imply permission to reuse it for every purpose. The vocabulary must allow expressing a **separate purpose axis** and linking it to processing conclusions/applicability conditions.

### Does a label determine retention?

No. Labels can increase storage protection requirements, but **data retention duration** depends on purpose, obligations, and specific policies. There may be public data that does not need to be kept long, and confidential records that must be retained under obligations for an approved period. Retention must be attached via `policyRef`, not inferred from a sensitivity enum.

## 10. Standardizing labels across APIs, events, and file exports

Data transfer points must standardize codes and version handling.

### Example labeled event schema

~~~json
{
  "eventType": "SupportTicketCreated",
  "eventId": "evt-742",
  "vocabularyRef": "DATA_LABELS@1.0",
  "metadata": {
    "sensitivity": "CONFIDENTIAL",
    "categories": ["FREE_TEXT"],
    "purposeRef": "SUPPORT_RESPONSE"
  },
  "payload": {
    "ticketRef": "T-91",
    "issueType": "DELIVERY_DELAY"
  }
}
~~~

Events are designed to transmit **only the minimal necessary fields**; labels must be determined by the content consumers actually receive, not just the event name. If a service adds customer email or message content to the payload, schema and consumer permissions must be re-evaluated.

### Example label code validation

~~~text
function validateLabelMetadata(metadata, registry):
    vocabulary = registry.resolve(metadata.vocabularyRef)
    if vocabulary is null or not vocabulary.active:
        reject("Unknown vocabulary version")

    if not vocabulary.sensitivity.contains(metadata.sensitivity):
        reject("Unknown sensitivity label")

    for category in metadata.categories:
        if not vocabulary.categories.contains(category):
            reject("Unknown data category")

    if metadata.reviewState != "APPROVED":
        denyHighRiskSharing()

    return validatedCanonicalMetadata(metadata)
~~~

This is schema-validation pseudocode, **not a complete authorization system**. A client must not self-mark APPROVED or alter sensitivity to gain extra access: the server must fetch governed labels from a trusted source and check actor, purpose, resource scope, and recipient before granting access.

### Metadata on files and object storage

Labels may be stored in a data catalog, object metadata, platform-native tagging mechanisms, or managed sidecars. Checks must cover:

- Whether copy or export tools **preserve labels**.
- When transferring from object storage to ZIP/CSV/email, whether labels **are lost or change meaning**.
- Whether tags can be **spoofed or modified without authorization**.
- Whether the **enforcement** mechanism reads labels from a trusted source and handles the right version.
- Whether label metadata exposes **document titles, subjects, or internal information** if disclosed.

If the target system does not support label metadata, a **controlled mapping or appropriate default protection** is needed—do not simply drop the label and treat the file as public.

## 11. Managing synonyms, label drift, and versioning

Terms such as PRIVATE, SENSITIVE, PROTECTED, SECRET, or INTERNAL_ONLY may appear in legacy tools. Equivalence cannot be assumed based solely on names.

| Situation | Risk | Handling approach |
| --- | --- | --- |
| System A uses PRIVATE, B uses CONFIDENTIAL | Meaning and protection levels may differ | Read source definitions, build an approved mapping table. |
| Vocabulary changes Vietnamese display name | Code relying on display names breaks | Keep canonical ID stable, change display name only. |
| Adding a new sensitivity level | Legacy consumers do not recognize the code | Version schema, default to no privilege expansion, upgrade plan. |
| An old label is deprecated | Assets still store deprecated label | Attach warnings, migration deadline, and clear transition rules. |
| Scanner auto-assigns label before review | Machine label mistaken for final decision | Separate origin, confidence, and review state. |
| Labels do not follow copies/exports | Files escape control boundaries | Test propagation, apply mapping, or isolate exports. |
| A team creates ad-hoc labels | Taxonomy bloats, hard to automate | Proposal process for new labels, duplicate-meaning check, and owner. |

**Label drift** occurs when actual labeling practice gradually diverges from definitions or policies. For example, a team marks every report INTERNAL for easy sharing, while the reports contain emails and customer data. Drift can be detected by comparing the catalog against content scan results, access policies, and approval decisions.

### Vocabulary change process

1. Record the request to rename, add, merge, split, or retire a label.
2. Identify assets, APIs, events, DLP rules, dashboards, documents, and exports using the related code.
3. Assess impact on permissions, purposes, copies, and obligations; document business/security rationale.
4. Approve the new version along with mapping policy and transition timeline.
5. Update schemas, validators, policy engines, and detection tools; test compatibility before rollout.
6. Monitor legacy or unrecognized codes; do not remove protections before migration completes.
7. Maintain change history and rollback procedures in case of errors.

Do not silently rewrite the definition of CONFIDENTIAL to fit a temporary goal. That makes past decisions hard to explain or no longer safe.

## 12. Labeling across data lifecycle stages

| Stage | How does label vocabulary help? | What must be done beyond labeling |
| --- | --- | --- |
| **Collection** | Identify CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET and expected level | Verify purpose; drop unneeded fields; protect input ingestion. |
| **Storage** | Select appropriate protection level and access zones | Access control, encryption where appropriate, change monitoring. |
| **API, events, and sharing** | Transmit consistent label codes across parties | Restrict fields, records, purpose, and recipients; verify permissions. |
| **Masking and display** | Know which fields to mask or hide from view | Apply transformations at the right place and protect original data. |
| **Logging and tracing** | Identify categories that must not enter event logs | Do not log tokens or excess payloads; use allowed schemas. |
| **Cache, queue, temp files** | Propagate labels and identify sensitive copies | TTL, cleanup, read permissions, retry/DLQ, and snapshot handling. |
| **Data warehouse and analytics** | Record labels of derived datasets and linkability | Minimal aggregation, restrict exports, assess small groups. |
| **Dev/test** | Do not auto-downgrade labels when copying from production | Prefer synthetic data; manage exceptions and deletion deadlines. |
| **Retention and deletion** | Link assets to lifecycle policies | Apply by purpose/obligations; locate source and copies for action. |
| **Backup/restore** | Know what protection level restored data needs | Control restore, read access, expiration schedules, and reapply valid requirements. |

For example, an export file containing `contactEmail` and ticket content must be protected according to its actual content. If the file is placed in a temp folder or sent to a testing tool, its label does not change automatically. If only a ticket count report is needed, it is usually better to **exclude emails and raw content from the export**, rather than merely attaching a high protection label to excessive data.

## 13. Vocabulary governance roles and responsibilities

A sustainable label vocabulary requires maintainers, approval workflows, and support channels for consuming systems.

| Role | Responsibility |
| --- | --- |
| **Data governance / policy owner** | Maintain IDs, definitions, versions, aliases, and change process. |
| **Data owner** | Approve labels of assets and fields according to content/purpose within their scope. |
| **Data steward** | Maintain metadata, review states, mappings, and label quality in the catalog. |
| **Security/privacy reviewer** | Assess sensitivity levels, control requirements, and obligations appropriate to context. |
| **Technical owner** | Integrate validators, APIs, storage tags, masking, access policies, logs, and lifecycle. |
| **Consumer owner** | Ensure copies, reports, exports, and integrations interpret label codes and purposes properly. |
| **Auditor/control reviewer** | Inspect rationale, status, and enforcement evidence against policy. |

For small organizations, one person may hold multiple roles; it is still necessary to distinguish **who proposes, who has approval authority, and who implements**.

### Information to record in a labeling decision

- Asset/field/document or applicable record scope.
- Canonical ID and vocabulary/policy version.
- Purpose, data categories, sensitivity level, sharing restrictions.
- Rationale based on content and impact, not solely on filename.
- Label origin: machine-detected, owner-proposed, reviewer-confirmed.
- Effective date/scope, approver, and review-needed status.
- Change triggers: added fields, purpose, consumer, location, copies, or combined data.

Labeling records must also be protected and minimized. Do not attach tokens or real customer records to a classification ticket when only a data type description and reference ID are needed.

## 14. Testing and monitoring vocabulary quality

| Test case | Expected outcome |
| --- | --- |
| Submit a label not in the vocabulary | Validator rejects or marks for review; does not default to PUBLIC. |
| Change display name from "Mật" to "Confidential" | API/policy still uses canonical ID and behaves consistently. |
| Use unmapped legacy alias PRIVATE | Does not auto-convert to a lower level; logs error for handling. |
| Add column containing AUTH_SECRET to INTERNAL table | Triggers reclassification and does not open broad read access. |
| Export file from a labeled bucket | Label or equivalent policy is preserved/enforced at destination. |
| Aggregated dataset containing only counts | Not auto-published; check inference risk before approving new level. |
| Sensitivity label APPROVED but purpose invalid | Deny out-of-purpose access; do not treat label as sufficient. |
| Event contains new label version unknown to old consumer | Does not ignore label; system applies safe compatibility strategy. |
| Production data copied to test | Does not auto-downgrade; protect or prefer replacing with synthetic data. |
| Retention period ends | Execute deletion/retention with basis, not guessed from label. |
| Scanner detects token in logs | Block generating source, assess incident, and locate copy storage. |
| Label only suggested by AI/detector | Distinguished from labels with reviewer and approval evidence. |

Useful governance metrics: percentage of assets with valid labels and owners, count of PENDING_REVIEW labels, count of unknown/deprecated codes, number of sensitive fields whose labels are not propagated to exports, percentage of assets whose labels drift from content, migration completion time, and count of enforcement policies not yet recognizing the new version.

Do not create a log containing raw sensitive data just to compute classification quality statistics. Metrics can rely on asset IDs, finding types, labels, and statuses without payloads.

## 15. Practical scenario: synchronizing label vocabularies across three systems

An organization has systems with separate label sets:

~~~text
customer-profile:
  contactEmail      -> "PRIVATE"
  mobilePhone       -> "PRIVATE"
  preferredChannel  -> "INTERNAL"

support-service:
  customerMessage   -> "SENSITIVE"
  ticketId          -> "INTERNAL"
  accessToken (log) -> unlabeled

analytics-platform:
  tickets-export    -> "LOW"
  count-by-month    -> "PUBLIC"

planned shared vocabulary:
  sensitivity = PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
  categories  = CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET,
                FREE_TEXT, TRANSACTION_DATA
~~~

The operations team wants to merge all legacy labels into the standard vocabulary and allow data sharing across the three systems.

### Practical tasks

1. Identify legacy labels that **cannot be automatically mapped** without definitions and evidence.
2. Propose canonical IDs, categories, and review states for email, phone, ticket content, and token.
3. Design how to handle the dataset exported from `support-service` to `analytics` to minimize data.
4. Describe conditions under which the monthly ticket count report may be broadly shared.
5. State how to handle cases where a consumer does not understand a new label and when a token is detected in logs.
6. List the metadata and test cases needed before migration.

### Reference solution guide

**Step 1 – Evaluate aliases.** PRIVATE may correspond to CONFIDENTIAL in one system, yet mean something else in another. SENSITIVE does not indicate whether it is CONFIDENTIAL or RESTRICTED. LOW does not prove the export is low sensitivity. Legacy definitions confirmed by owners must be read; if missing, set PENDING_REVIEW and maintain appropriate restrictions.

**Step 2 – Classify source data.** Email and phone may carry CONTACT_DATA, plus IDENTITY_DATA if used for identification. `customerMessage` has FREE_TEXT and may contain several other categories upon inspection. Token is AUTH_SECRET and needs special protection. Specific sensitivity levels must be decided by owners/reviewers per policy and real content.

**Step 3 – Minimize data on export.** If analytics only needs monthly ticket counts, provide aggregated results containing month and count instead of email, phone, ticket content, or access tokens. The aggregate is re-evaluated for sensitivity, especially with very small groups and source-combination potential.

**Step 4 – Publish report.** PUBLIC is only appropriate after confirming the content is approved for release, does not disclose individuals or unauthorized operations, and has owner approval. The filename `count-by-month` is not enough to treat data as PUBLIC.

**Step 5 – Unknown labels and exposed secrets.** A consumer encountering a new code must apply non-escalating behavior and emit alerts requiring mapping/upgrade. Tokens in logs require stopping further writes, locating copies/indexes, restricting access, and evaluating secret revocation/rotation per incident procedures.

**Step 6 – Verification.** Record `vocabularyVersion`, `originalLabel`, `canonicalLabel`, `mappingDecisionRef`, `assetId`, `owner`, `reviewStatus`, `purposeRefs`, and `handlingPolicyRef`. Test unknown codes, ambiguous aliases, language changes, authorization and export, test copies, logs, retention, and migration rollback.

## 16. End-of-lesson checklist

- Can I explain how **Label vocabulary** differs from a **classification matrix** and **protection mechanisms**?
- Does the vocabulary separate **sensitivity, category, purpose, restriction, and review state** instead of merging them into one field?
- Does each label have a **canonical ID, definition, examples, owner, version, and usage rules**?
- Is there **multilingual display** capability without changing machine-used codes?
- Are there rules for **unknown labels, ambiguous aliases, invalid codes, and deprecated labels**?
- Is there a distinction between **scanner-suggested labels** and **labels approved by authorized personnel**?
- Does labeling at field, asset, file, and copy levels match **actual access paths**?
- When joining, extracting, masking, or aggregating, are **sensitivity levels and linkability risks re-evaluated**?
- Are processing purposes and retention controlled by **separate policies**, not just a single label?
- Do APIs, events, catalogs, storage, logs, exports, and tests **communicate version-accurate labels**?
- When the vocabulary changes, are there a **migration plan, compatibility tests, rollback, and drift monitoring**?
- Do measures such as masking, export blocking, read permissions, cleanup, and deletion have **enforcement evidence**, not just metadata?

**Expected learning outcome:** learners can design a consistent data label vocabulary, clearly distinguish sensitivity tiers from data categories and processing purposes, define canonical IDs and required metadata, govern mappings/versioning, integrate labels into data catalogs and data-exchange contracts, and verify controls across access permissions, masking, sharing, retention, deletion, and protecting logs, copies, and test data.
