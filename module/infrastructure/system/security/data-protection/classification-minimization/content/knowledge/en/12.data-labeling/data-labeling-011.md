# Label visibility

## Learning objectives

After this lesson, learners can:

- Explain **label visibility** in data classification, including **who sees labels, where labels appear, in what form, and whether they travel with data**.
- Distinguish **label visibility** from **data read access**, **label accuracy**, **metadata persistence**, and **policy enforcement**.
- Design appropriate label display locations across business UIs, data catalogs, files/documents, dashboards, APIs, object storage, data pipelines, and exports.
- Decide how much label information to reveal to each role, avoiding labels or metadata unintentionally exposing personal data, project names, or internal security structures.
- Define rules for inheriting, propagating, checking, and changing labels when data is copied, extracted, aggregated, masked, or shared with third parties.
- Verify that labels reach necessary **decision points** and that collection limitation, access control, masking, retention, deletion, and copy protection are enforced independently of whether a label is visible on screen.

## 1. What is label visibility?

In data classification governance, a **label** is a tag or marker describing data category, sensitivity level, or policy handling requirements. For example, an organization might use `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED`. This is merely an **illustrative internal labeling scheme**, not a mandatory tier set for every company or legal requirement.

**Label visibility** describes how labels are **presented, retrieved, or communicated to people and system components that need to know** so they recognize and handle data properly. Labels may appear as text at the top of a document, UI icons, catalog columns, object metadata, API properties, or parameters in analytics pipelines.

For example, a support agent opens an order containing a recipient's phone number. The system can:

- Display a `CONFIDENTIAL` indicator next to contact details so staff know the data requires restriction.
- Mask the phone number by role, revealing it only for permitted business needs.
- Expose labels and policy codes in the catalog for administrators to inspect data flows.
- Propagate classification metadata to export jobs so jobs enforce export limits.

However, **seeing the text `CONFIDENTIAL` does not prove the system blocked improper access**, and **hiding labels from the UI does not mean data is unclassified**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, label visibility sits at the intersection of classification policies, data inventory, data maps, and human/system decision points: viewing, editing, exporting, sharing, retaining, deleting, or placing data into logs, backups, and test environments.

> **Principle:** Labels should appear **in the right place, to the right people, with enough info to act**, yet labels and accompanying metadata must themselves be controlled.

### 1.1. One label has multiple representations

The same data may have:

| Form | Illustrative example | Audience |
|---|---|---|
| **Human-readable display label** | Text "Internal – Restricted Sharing" on screen | Business users |
| **Machine-readable code** | `classification: CONFIDENTIAL` | Services, data catalogs, automation |
| **Policy reference code** | `classification_policy: data-policy-v1` | Governance, Security, Compliance |
| **Field-level attribute** | `recipient_phone → RESTRICTED` | APIs, databases, data engineering |
| **Dataset-level label** | `orders-export.csv → RESTRICTED` | File export tools, object storage |
| **Printed/reader markers** | "Confidential" header/footer | Document recipients within appropriate scope |

Define **which form is the trusted metadata source and which is merely a reminder**. A watermark helps user awareness, yet never replaces ACLs, encryption, or metadata markers at processing points.

### 1.2. Whom does label visibility serve?

A sound design distinguishes at least three groups:

1. **Data consumers** need understandable guidance: within what scope may data be viewed, downloaded, printed, sent, or copied?
2. **Data governance roles** need richer metadata: owner, label scope, assessment timestamp, classification origin, verification state, and storage locations.
3. **Control enforcement systems** need machine-readable labels, stable IDs, trusted sources, and rules mapping to permitted actions.

An end user does not necessarily need internal policy names or topology; automated systems cannot rely solely on a UI caption.

## 2. Distinguishing easily confused concepts

| Concept | Question | Example |
|---|---|---|
| **Label assignment** | Which label is assigned to data, and under which rules? | Order phone numbers evaluated per policy |
| **Label visibility** | Who or which system sees/reads labels, and where? | Label appears beside fields in Support UI and catalog |
| **Data visibility** | Who can view the data itself? | Staff view masked digits; authorized roles view full digits |
| **Label propagation** | Does the label follow data across copies, transforms, exports? | Label attached to CSV metadata after export |
| **Label persistence** | Does the label survive closing/opening, downloads, format conversions? | Downloaded files retain metadata or appropriate markers |
| **Policy enforcement** | Does the system enforce actions based on labels and other conditions? | Block exports for unauthorized roles |
| **Classification accuracy** | Does the label match actual content and context? | Does combining datasets raise risk levels? |
| **Label governance** | Who can create, inspect details, edit, downgrade, remove, or approve labels? | Data owner approves reclassification via workflow |

**A dataset can be accurately classified yet poorly displayed.** For instance, the catalog says `RESTRICTED`, yet the file export screen shows no warning at all. Conversely, a UI showing a "sensitive" icon can still have an API returning full data to unauthorized callers.

**Do not equate label visibility with privacy notices.** An internal label primarily guides personnel tasked with handling data; transparency duties to data subjects and lawful processing conditions must be assessed separately.

## 3. Questions deciding label visibility scope

Before designing, answer:

1. **Which object does the label belong to?** Field, record, file, table, dataset, flow, or workspace?
2. **Who needs to see it?** Data owners, analysts, support staff, SREs, admins, external recipients, or end users?
3. **What should they do upon seeing it?** Avoid exporting, request approval, view masked only, choose storage, review retention, or check access?
4. **How much detail suffices?** Tier name, handling guidance, policy code, data categories, owner, or decision history?
5. **Could the label leak unintended info?** Secret project names, health data, investigation sources, owners, or sensitive infrastructure?
6. **What happens when a label is missing, absent, or unreadable?** Could users/systems accidentally permit an action?
7. **Does the label travel with data on copy or format conversion?** If not, where are fallback indicators and controls?
8. **Who approves changes?** Especially downgrades impacting permissions and sharing capability.

The essence is **utility paired with disclosure minimization**: give the right actors enough information to act safely without exposing full risk analyses or metadata details to every viewer.

## 4. Matrix of who sees label information

A role-based authorization model can separate **label tier** from **rationale, evidence sources, and metadata details**.

| Illustrative role | Usually needed visibility | Should not expose by default |
|---|---|---|
| **Business operations staff** | Readable label, matching usage/sharing guidance | Detailed sensitive rationale or unnecessary internal security layout |
| **Data Owner / Steward** | Label, unit, owner, classification basis, verification state | Raw record content when only metadata inventory is needed |
| **Security / Governance** | Label, policy, change history, flows, control evidence per permissions | Default permission to read all personal data contents |
| **Developer / SRE** | Label code, contracts, storage locations, logging and access rules | Production sensitive values for debugging |
| **Analyst** | Dataset label and export/aggregation reminders | Identity mapping tables or internal labels irrelevant to tasks |
| **Approved third party** | Only labels or handling rules needed per agreement | Entire internal taxonomy, sensitive system names, personal owners |
| **External end users** | UI info and behavior fitting rights/obligations | Unnecessary policy codes and internal classification details |

**Seeing a label does not grant permission to view the data.** For instance, metadata administrators can view `asset_id`, `classification`, and `owner` without reading the customer table. Designs should separate `read_label`, `read_data`, `change_label`, and `export_data` permissions where supported.

### 4.1. Minimal disclosure even for metadata

Suppose a label includes an explanation: "RESTRICTED – VIP customer fraud investigation." If displayed to people without a need to know, metadata itself discloses a sensitive business event. Display a neutral message like "Restricted data – contact authorized owner" while keeping detailed rationale in access-controlled governance records.

Another example: exposing `classification=RESTRICTED` on public APIs can let observers infer which resources are especially critical. Therefore, **label retrieval must be designed with the same access-control rigor as other internal metadata**.

### 4.2. When lacking permissions or labels are unverified

Users lacking data access should receive policy-appropriate responses, such as generic permission denials rather than full label and data details. Avoid messages that help enumerate unauthorized assets.

If a label is `UNKNOWN` or `PENDING_REVIEW`, systems should not default to treating data as `PUBLIC`. Define fallback policies: block high-risk actions, apply conservative protections, or route to owners, weighing criticality and operations.

## 5. Where in interfaces should labels appear?

### 5.1. Data catalogs and governance tools

Catalogs are usually the right place to view labels across levels: assets, fields, datasets, and flows. A catalog page can include:

- Asset name and `asset_id`.
- Current label and policy version.
- Owner, `verified` or `needs_review` status.
- Related data groups, such as personal data or financial data.
- Processing purposes and approved recipients.
- Links to retention, deletion paths, and copy locations.

Catalogs should display **just enough metadata**, never copying real names, addresses, or raw data into description pages.

### 5.2. Business applications and forms

In order-processing UIs, labels can appear beside field groups or near risky actions: `View Full`, `Download CSV`, `Share`, `Print`. Messaging should indicate **actions**: "Recipient details – do not share outside approved delivery workflow."

Color alone is insufficient: users may have color-vision deficiencies, screens may have low contrast, or pages may print in grayscale. Use **text or icons with explanations**, consistent across apps and accessible.

### 5.3. File viewing, download, and sharing screens

For documents or exports, consider:

- Top-of-page banners when viewing documents in-app.
- Label names in file properties and pre-download notices.
- Headers/footers or watermarks where contextually helpful.
- Machine-readable metadata or sidecar records where file formats support them.
- Blocking, restricting, or requiring sharing approvals.

**Watermarks are not standalone protection**: screenshots, copy/paste, or format conversions strip them. Depending on format, external tools may also wipe label metadata.

### 5.4. Dashboards and query results

An aggregate dashboard can carry a different label from raw datasets. If a dashboard displays properly aggregated data, users may only need "Internal Report" with export guidance. If the dashboard supports drill-down to personal profiles, verify permissions and show detailed-data labels/markers at drill-down time.

Never treat a dashboard's label as proof that **all underlying queries fetch aggregated data only**. Query APIs, exports, and caches can still hold identifiable data.

## 6. Labels at field, record, table, and dataset levels

A difficult challenge is label **granularity**.

| Classification unit | Example | Visibility issue |
|---|---|---|
| **Field/column** | `recipient_phone: RESTRICTED` | Support UI may need per-field labels/masking |
| **Record/row** | Profile with special handling flag | Should not leak individual record labels to unauthorized viewers |
| **Table/dataset** | `shipping_details: RESTRICTED` | Catalog should show overall label and contributing fields |
| **Document/file** | `shipping_export.csv: RESTRICTED` | On download or transfer, labels need an accompanying mechanism |
| **Container/bucket/index** | Store holding copies at mixed levels | Container access and notices must cover potentially sensitive contents |
| **Data flow** | `Shipping API → Carrier: RESTRICTED` | Consumers need transfer and recipient limits; do not view source labels alone |

For example, table `orders` contains `order_id`, `status`, `recipient_name`, `recipient_phone`, and `delivery_address`. The table-level label might be `RESTRICTED` due to delivery info. Yet a screen displaying only weekly order counts **does not necessarily need the same label as all source data**, provided the aggregate was independently assessed.

### 6.1. Conservative inheritance rule

When a file or dataset holds multiple fields with different labels, a common rule in illustrative policies is **the container label must protect the most sensitive data inside**, unless verified isolation and controls exist.

However, the "take highest tier" rule **cannot replace contextual assessment**. Combined sets can create new risks even when individual fields carried low labels; aggregated or transformed data may need reclassification based on identifiability and impact.

If an export is unassessed, never assign `PUBLIC` merely because the file came from a query named `report`.

### 6.2. Is a visible label a snapshot or a live reference?

A file downloaded yesterday may say `CONFIDENTIAL`. Today policy updated or data was reclassified. Marks inside old files do not update automatically, while the catalog shows the new label. Therefore distinguish:

- **Label at copy creation time:** aids historical inspection of the file.
- **Current label in governance systems:** drives access decisions and new processing flows.
- **Applicable policy/version:** helps auditors see which change caused the difference.

If automated processing relies on labels, use **verified trusted label sources** and versioning policies rather than trusting a self-written string inside an externally supplied file.

## 7. Label visibility in APIs, metadata, and automated systems

Automated systems need labels to route handling, yet **should never treat a client-declared field as a trusted decision**.

### 7.1. Illustrative internal API example

```json
{
  "asset_id": "orders.shipping_details",
  "classification": "RESTRICTED",
  "policy_version": "data-classification-v1",
  "label_state": "verified",
  "purpose_ids": ["P-SHIPMENT-FULFILLMENT"]
}
```

This is a **hypothetical metadata response** for a service authorized to query the catalog. It holds no real phone numbers or addresses, and is **not a default public API**. In practice check service identity, metadata access rights, label modification rights, and source integrity.

### 7.2. Architecture separating metadata and payloads

```mermaid
flowchart LR
    O[Data Owner / Steward] -->|Approve label| C[(Classification Registry)]
    C -->|Verified metadata| P[Policy Decision]
    U[User / Service] -->|Request data| A[API]
    A -->|Role, purpose, asset info| P
    P -->|Decision and conditions| A
    A -->|Read per permissions| D[(Data Store)]
    A -->|Permitted / masked data| U
    A -->|Minimal audit metadata| L[(Security Log)]
```

The diagram illustrates a **conditional** design: real implementations vary by architecture. What matters is deciding access from **trusted label + identity + role + data object + purpose + policy**, never labels alone.

A client adding `classification: PUBLIC` to a request **cannot** downgrade source data or unlock exports. Relabeling must live in authorized, audited workflows.

### 7.3. Ways to carry labels across systems

| Mechanism | Support capability | Risks/limitations |
|---|---|---|
| **Catalog/registry** | Centralized governance source, lookup via `asset_id` | Needs mapping updates when assets or copies arise |
| **Column/table metadata** | Attaches labels to schemas or columns in DBMS | Does not follow all queries, exports, or external systems |
| **Object tags/metadata** | Attaches labels to storage objects | Tag retention on copy/download depends on tools and config |
| **Event envelope/header** | Consumers can read metadata with messages | Producer headers can be spoofed without auth; DLQ/replay may drop metadata |
| **File metadata/sidecar** | Supports documents/exports | Format conversion, email, or downloads can strip metadata |
| **UI banner/watermark** | Users directly see warnings | Easily lost on copy, screenshot, or API usage |
| **Access policy reference** | Systems decide access by policy code | Displayed labels alone do not enforce policies |

No single mechanism suffices for every format and platform. Identify **mandatory decision points requiring labels**, checks when metadata is missing, and post-conversion reconciliation.

## 8. Label visibility on export, sharing, and third-party transfers

Export is where labels most easily **lose visibility and binding to data**. For example, a table is marked `RESTRICTED` in the warehouse, yet after CSV export, someone opening the file in an ordinary tool sees no metadata.

### 8.1. Controlled export workflow

Before allowing exports:

1. Identify dataset, fields, and records to export; verify active labels.
2. Check export purpose, identity, role, conditions, and recipients.
3. Evaluate whether **fields, record counts, granularity, or aggregates** can be reduced.
4. Apply masking or pseudonymization if approved and still fit for purpose.
5. Set rules on storage location, retention, download/sharing permissions, and export reference IDs.
6. Choose how labels travel: metadata, banners, sidecars, or managed in the receiving store.
7. Save minimal evidence of decision, flow, and outcome without logging raw payloads.
8. Monitor lifecycles of exports, downloads, archives, and external copies per workflow.

A visible label in an export dialog reminds users, yet **server-side checks are mandatory** before returning files. UIs are no security barrier if export APIs can be called directly.

### 8.2. Recipients with differing taxonomies

Delivery partners may not use the `RESTRICTED` label. Revealing the full internal classification scheme is unnecessary. Agree on **equivalent handling requirements**: use strictly for delivery, access restrictions, transit/storage security, duration, and deletion per defined obligations.

| Sender | How info is provided | What the recipient needs to know |
|---|---|---|
| Internal warehouse | `RESTRICTED` + policy reference | Job exports only approved fields |
| Export service | Labels/metadata and download conditions | Which recipients have access; file expiration |
| External partner | Agreed handling instructions/sharing terms | Purpose, scope, authorized personnel, matching obligations |
| Internal data catalog | Maps source → export → recipient | Owner, approved sharing, and verification status |

A label preserved inside a file **does not replace** contracts, authorization, handling conditions, or legal obligations. Conversely, if technical compatibility prevents labels from traveling, compensating controls and evidence are required.

### 8.3. Labels themselves can be sensitive information

Avoid filenames like `fraud-investigation-VIP-customer-RESTRICTED.csv` if that name risks exposing information in emails, shared folders, or access logs. Use neutral asset codes and keep classification details in controlled registries.

In particular, **label rationale** can expose private data categories; show concise handling guidance to those needing to know without giving unnecessary internal details.

## 9. Labels in logs, backups, test data, and copies

These places rarely have UI badges like business apps, yet **still require classification and protection**.

### 9.1. Logs and traces

A log entry may carry `request_id`, user ID, IP, path, or payloads. Source table labels do not ensure logs receive matching labels. Therefore:

- Design log schemas **without excess data**, avoiding raw requests and secrets.
- Apply protection tiers to **streams/indexes** per potentially present data; protect audit log integrity where needed.
- Display labels or protection markers in query consoles for authorized viewers.
- Control exports, redaction, retention, and permissions on stored logs.
- When logs unexpectedly capture sensitive data, **fix the generating source** and inspect historical copies.

`INFO`/`ERROR` are **technical event severity levels**, not data classification labels.

### 9.2. Caches, queues, and data pipelines

If an event holds contact info yet classification headers are dropped when routed to a DLQ, consumers may mishandle it. Inspect mappings and policies at every hop. When labels are missing, never default to public handling.

Metadata like `classification`, `purpose_id`, or `source_asset_id` in headers helps control flows, yet still needs **authenticity protection**, avoiding trusting unverified claims.

### 9.3. Backups and snapshots

Backups may copy both data and partial metadata, or drop labels depending on tool/format. Even without a "badge" in the backup console, restored datasets require content- and permission-based protection.

Restore runbooks should verify labels and policies before reopening access, while addressing the risk of **restoring expired or validly deleted source data**. Never treat backup label retention as automatic proof of deletion enforcement.

### 9.4. Staging and test data

A production database copy in staging may keep schema labels while widening access rights. Visible labels **do not eliminate copy risks**. Prefer synthetic data and use transformed/production copies only under approved exceptions checking identifiability, permissions, and expiration.

Similarly, a fixture stripping names while retaining hashed emails or persistent account IDs can still link to individuals. Never auto-downgrade based merely on masked display.

## 10. Rules for missing, inconsistent, or expired labels

Labels can be lost or corrupted in many steps: copy/paste, CSV exports, ETL, API serialization, PDF conversion, compression, aggregation, database cloning, and restores.

### 10.1. Statuses to clearly separate

| Illustrative status | Meaning | Appropriate action |
|---|---|---|
| `UNLABELED` | Not yet labeled | Route to assessment; never treat as public |
| `DISCOVERED` | Tool detected potential sensitivity | Flag for verification; apply conservative protection on high-risk flows |
| `OWNER_REVIEWED` | Owner reviewed metadata | May still lack real configuration verification |
| `VERIFIED` | Label verified within described scope | Use per policy; monitor re-evaluation triggers |
| `STALE` | Label may no longer match data/version | Restrict high-risk operations and require update |
| `CONFLICT` | Two sources or policies yield incompatible labels | Do not default to lower label; route to governance owner |

These statuses illustrate metadata workflows, not mandatory standards. Carrying `VERIFIED` must pair with **date, version, scope, and evidence** showing what verification covered.

### 10.2. Transformation chains need checkpoints

```mermaid
flowchart LR
    A[(Labeled data source)] --> T[ETL / Transform]
    T --> V{Label still valid?}
    V -->|Yes| O[(Target dataset + metadata)]
    V -->|Missing or conflicting| R[Restrict operations and re-evaluate]
    R --> C[Owner / Steward verifies]
    C --> O
    O --> E{Export permitted?}
    E -->|Valid rights, purpose| X[Controlled export]
    E -->|No| B[Deny / require approval]
```

Identify transformations **that can genuinely change sensitivity**, such as reducing granularity, aggregating, de-identifying, joining multiple tables, or moving data to new recipients. Never assume labels always stay identical or always drop post-transformation.

### 10.3. Downgrading and removing labels need accountability

Automated tasks should not switch `RESTRICTED` to `PUBLIC` merely because an input field disappeared from a payload. Combined datasets can still disclose info or enable inference.

To downgrade/remove labels, record:

- Which data and version were reviewed.
- What content or purpose change prompted the proposal.
- Assessment results for identifiability, combination, and consequences.
- Authorized approver and effective date.
- Copies/targets needing updates, access adjustments, and verification evidence.

A UI letting users edit badges without server-side controls invites gaps in accountability and sharing governance.

## 11. Designing metadata for label visibility

Label visibility can be governed by separating metadata for **labels**, **applicability scope**, and **role-based display rules**.

### 11.1. Illustrative YAML

```yaml
asset_id: orders.shipping_details
asset_type: dataset
classification:
  label: RESTRICTED
  policy_version: data-classification-v1
  scope: dataset
  source: owner_review
  state: VERIFIED
  verified_at: "2026-11-30"
business_owner: logistics-operations
technical_owner: order-platform
purpose_ids:
  - P-SHIPMENT-FULFILLMENT

visibility:
  business_users:
    show_level: true
    show_handling_guidance: true
    show_internal_rationale: false
  governance:
    show_level: true
    show_policy_reference: true
    show_review_history: true
  external_recipients:
    show_internal_level: false
    show_approved_handling_rules: true

propagation:
  on_export: require_label_mapping
  on_transform: review_sensitive_combination
  on_missing_label: block_high_risk_export

access_policy_reference: orders-field-access-policy
retention_reference: shipping-retention-policy
deletion_reference: shipping-data-lifecycle
verification_state: design_example
```

This is **illustrative metadata**, not a policy automatically enforced by systems. `visibility` and `propagation` fields only take effect when wired to code, catalog tools, and real controls. `RESTRICTED` is a sample policy label, not implying a universal legal rule.

### 11.2. Avoid creating sensitive copies in metadata

The registry can record `data_category: contact_information`, `field: recipient_phone` **without storing real phone numbers**. `rationale` should explain decisions adequately without pasting user data into descriptions.

If metadata mentions customer names, personal conditions, or internal investigations, the registry itself becomes sensitive and requires separate authorization and retention. **The goal of label visibility is explaining handling, not exposing more data.**

## 12. Verifying label visibility with practical cases

Test suites must answer **whether labels reach the right people/points, show accurate content, and avoid leaking information**.

| Check | Scenario | Expected outcome |
|---|---|---|
| **Role-appropriate UI display** | Support staff view contact field | Appropriate handling warning shown; data masked by role |
| **Metadata permission** | Unauthorized user queries asset label out of scope | Receives neither sensitive metadata details nor asset existence |
| **Catalog and UI consistency** | Table label just had a change approved | UI and related flows use right version/policy, avoiding stale cache |
| **Field-to-file export** | Export table with `RESTRICTED` field to CSV | Checks permissions, fields, destination, and preserves/records label |
| **API bypass** | Call export endpoint directly, skipping UI dialog | Server still enforces policy; UI banner is never sole guard |
| **ETL transform** | Join table with personal data and purchase history | Target dataset re-evaluated, never auto-receiving a lower label |
| **Missing metadata** | Label header dropped in event/DLQ | Does not allow out-of-process sharing; alerts/fallback trigger |
| **Third-party transfer** | File sent to partner with different taxonomy | Approved handling mapping applied; internal taxonomy not blindly sent |
| **Logs/backups** | Query copy or restore snapshot | Protection fits content and permissions, even without visible badges |
| **Accessibility** | UI uses color alone for labels | Text or non-color cues convey level and handling guidance |
| **Label change audit** | Unauthorized user attempts downgrade | Denied and minimal audit metadata recorded |
| **Privacy metadata** | Tooltip holds sensitive classification rationale | Only authorized viewers see details; others see neutral guidance |

Test across **versions, environments, roles, and operation paths**. Passing web UI tests does not prove APIs, mobile apps, BI tools, and exports enforce properly.

### 12.1. Post-change review triggers

Trigger reviews when any of these occur:

- Adding personal/sensitive data fields.
- Changing taxonomy or labeling rules.
- Creating new dashboards/exports, APIs, event consumers, or stores.
- Combining datasets or shifting from raw to aggregated data.
- Changing label read/edit rights, storage locations, or third parties.
- Adding logging, backup, restore, or moving production data to test.
- Adjusting processing purpose, retention, or deletion paths.

Without automated label propagation tools, **explicitly document manual checks** at high-risk points. Never assume labels follow data solely because the source system supports labeling.

## 13. End-to-end example: delivery details and CSV exports

An e-commerce system has a `shipping_details` dataset containing `shipment_id`, `recipient_name`, `recipient_phone`, `delivery_address`, and `shipment_status`. Support needs to view orders, logistics needs to send minimal info to delivery partners, and BI needs regional order statistics.

### 13.1. Classification and display by job role

| Audience | Actually needed data | Label/guidance displayed |
|---|---|---|
| Support staff | Order status, masked contacts; full view under conditions | Badge "Restricted contact information" and instructions to request access |
| Logistics staff | Delivery info for assigned orders | Internal label with notice to share only with approved partners |
| Delivery partner | Fields required to deliver active orders | Handling rules per agreement; internal label name unnecessary |
| BI analyst | Total orders by week/appropriate region | Label of assessed aggregate dataset, not raw label by default |
| Data steward | Metadata, owner, purpose, version, and status | Label with classification evidence; no default raw-data read access |
| SRE | Reference IDs, technical logs, job statuses | Log protection requirements; no right to read all addresses just for ops |

### 13.2. Export flow and common label-loss points

```mermaid
flowchart LR
    D[(Shipping Dataset)] --> C[Catalog & Policy]
    D --> A[Shipping API]
    A --> U[Support UI]
    A --> X[Export Service]
    C -->|Trusted label| X
    X -->|Controlled CSV| S[(Object Storage)]
    S --> P[Delivery partner]
    S --> B[(Backup)]
    X --> L[(Audit metadata)]
    D --> G[Aggregation Job]
    G --> R[(Aggregate Report)]
```

Questions to answer:

- Does the label on `shipping_details` reach the export service via a trusted ID?
- Does the service check permitted fields and orders, or merely add a watermark?
- Does CSV downloaded via standard tools retain metadata? If not, where is the file–label–retention mapping stored?
- Do object stores, download links, export logs, and backups enforce corresponding rights?
- When partners receive files, who owns sharing terms, retention, and deletion handling?
- Was the aggregate report re-evaluated for identifiability?

### 13.3. A concrete design flaw

**Flaw:** the export screen displays `RESTRICTED`, yet the backend API still allows anyone with dashboard view rights to call `/export/all-orders` and download full names, phones, and addresses. Opening the CSV externally strips the label mark.

**Problem:** There is **UI label awareness** without proper server-side enforcement or copy label management.

**Suggested fix:** verify identity, role, purpose, and order scope server-side; export only needed fields; attach `export_id` to track metadata/storage; issue tightly scoped download links; apply lifecycle rules; check recipient permissions and purposes; add UI-bypass tests.

### 13.4. Evidence to collect

A strong verification record includes field mappings, data owner decision records, API contract tests, ACL checks, export metadata logs, retention reports, and policy versions. No need to put CSV files holding real customer data into tickets as proof.

## 14. Common mistakes

| Mistake | Why dangerous | Improvement |
|---|---|---|
| "Having a badge protects the data." | APIs/exports may still over-expose | Separate label display from authorization and policy enforcement |
| "Hiding labels from users means no classification needed." | Data still carries risk and lifecycle | Label in registry/assets; display by role |
| "Everyone must see the full sensitivity rationale." | Metadata leaks private or internal info | Provide minimal guidance; restrict detailed rationale by role |
| "A watermarked file carries its label everywhere." | Copy/paste, screenshots, format changes strip marks | Combine metadata, registry, export controls, and permissions |
| "Every tool understands the same taxonomy." | Labels go unmapped or dropped at partners | Manage handling-rule mappings per recipient |
| "Masked fields can be downgraded immediately." | Originals, link IDs, or copies still exist | Assess entire dataset and re-identifiability |
| "Client-sent label headers are trustworthy." | Clients can swap `RESTRICTED` to `PUBLIC` | Validate label origins; enforce change approvals server-side |
| "Missing label means PUBLIC." | Unclassified data gets shared broadly | Conservative fallback, review on missing/conflicting labels |
| "Database labels automatically follow CSVs/backups." | Conversion tools may strip metadata | Test propagation and design destination mappings |
| "Source label always equals aggregate label." | Aggregates or joins carry different risks | Reclassify post-transformation in context |
| "Red/green colors are enough." | Poor accessibility, easily misunderstood | Use consistent text, icons, and guidance |
| "Labels automatically set retention and deletion." | Retention also depends on purpose, obligations, copies | Pair labels with distinct policies and verified lifecycle execution |

## 15. Practical exercise: designing label visibility for a reporting system

**Scenario:** An e-commerce platform holds ordering and delivery data. The data catalog labels the recipient info table `RESTRICTED`. A dashboard needs only weekly order aggregates; a support screen needs masked contact numbers; logistics exports CSVs to partners. Another BI tool, object storage, and backups do not automatically understand catalog labels.

### 15.1. Tasks

1. List **objects that must be labeled**: contact fields, tables, combined sets, aggregate reports, CSVs, object storage, and backups.
2. Build a matrix **role → visible label/guidance → data view rights → export/relabel rights**.
3. Design label display messages for Support UI and pre-CSV export, using text and concrete instructions—not color alone.
4. Define metadata passed to the export service and info **that should not be sent externally**, such as detailed internal classification rationales.
5. Describe how to handle CSV label loss post-download or object storage lacking expected metadata support.
6. Write fallback rules when the catalog fails to return a label or labels lack owner verification.
7. Analyze whether an aggregate-only dashboard can carry a different label from raw data; what evidence is needed?
8. Provide at least **six test cases** verifying UI, API, export, metadata, permissions, backups, and recipients.

### 15.2. Suggested solution

**Condensed matrix:**

| Role | Visible label | Data access | Special actions |
|---|---|---|---|
| Support | Guidance "Restricted contact info" | Masked by default; detailed with right permission and need | Cannot bulk export merely from viewing one order |
| Logistics | Internal label/handling tier for delivery data | Orders within assigned scope | Export only needed field set to valid partners |
| BI Analyst | Label of evaluated reporting dataset | Aggregates; no default raw recipient view | Drill-down requires separate permission |
| Data Steward | Label, owner, policy, verification status | Metadata; raw data under separate permissions | Propose label changes through review |
| External Partner | Agreed handling instructions | Only approved payloads | Does not receive internal taxonomy or excess rationales |

**Example UI message:** "Delivery information – Restricted sharing. View and transfer only to approved carriers when fulfilling orders within assigned scope." Permitted conditions must be enforced server-side; messages do not grant permissions.

**Key checks:** direct unauthorized export requests must be denied despite UI badges; exported CSVs must have governed metadata or mappings; objects and copies must enforce ACLs/retention; missing labels follow conservative fallback; internal rationales must not leak to recipients lacking need to know.

### 15.3. Self-grading criteria

Submissions pass when they separate **labels to display** from **data read permissions**, clearly detailing **recipients, locations, content, trusted sources, missing-label cases, and copies**, with test plans covering UI, APIs, and downstream systems. Never treat badges, watermarks, or a metadata field as proof of full compliance.

## 16. Label visibility implementation checklist

- [ ] Approved taxonomy and label definitions exist per policy.
- [ ] Labels defined at field/record/dataset/file/flow levels per governance needs.
- [ ] Clearly defined who sees tier names, handling guidance, and detailed rationale.
- [ ] Permissions `read_label`, `read_data`, `edit_label`, `export_data` separated where design supports.
- [ ] UI presents labels via clear text/icons, not colors alone.
- [ ] Badges, watermarks, and metadata are not confused with authorization mechanisms.
- [ ] APIs or policy engines read labels from trusted sources, never trusting client assertions.
- [ ] Missing, stale, or conflicting labels handled properly; never defaulting to `PUBLIC`.
- [ ] Exports, format conversions, and sharing check fields, purpose, recipients, and labels.
- [ ] Joins, aggregates, and copies re-evaluated for appropriate tiers.
- [ ] Data catalogs and data maps show where labels must propagate or map.
- [ ] Logs, queues, caches, backups, staging, and third parties enforce protection even without visible badges.
- [ ] Verified that labels/metadata themselves do not expose sensitive content or internal structures.
- [ ] Owners, verification states, policy versions, and label change histories exist.
- [ ] Tests cover UI, API bypass, exports, metadata, unauthorized access, restores, and retention/deletion.

**Key takeaway:** **Label visibility is the capability to deliver classification information to the right people and right processing points**, not merely placing an icon in the UI. Labels only create value when they are **accurate, trustworthy, displayed appropriately to permissions, maintained across copies, and connected to enforced measures** such as minimization, sharing limits, masking, access control, retention, and deletion across the entire lifecycle.
