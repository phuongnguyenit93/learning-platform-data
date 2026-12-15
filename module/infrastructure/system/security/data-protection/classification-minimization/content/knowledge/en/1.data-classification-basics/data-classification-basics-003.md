# Data Classification vs. Data Inventory

## Learning Objectives

After completing this lesson, learners can:

- Distinguish **data inventory** and **data classification** by business question, outputs, scope, and operational execution.
- Explain why a system needs **both a data catalog and sensitivity labels** before designing masking, collection limits, sharing permissions, retention, and deletion.
- Build a minimal inventory, apply labels under an illustrative policy, and derive protection measures for source data, logs, backups, and test data.
- Recognize cases where a table-level label is insufficient to protect individual fields, exports, or combined datasets.

## 1. Two Different Questions in the Same Data Protection Problem

Consider a Spring Boot application for sales. The application receives customer information, stores orders in a database, sends part of the data to shipping carriers, writes logs, and performs periodic backups. The engineering team wants to limit data collection, control sharing, and delete records past their retention period.

First, the team must know **what data exists, where it resides, who is responsible for it, and which systems it flows through**. That is the *data inventory* problem. Next, the team must know **which data is sensitive, to what degree, and what protection measures must be applied**. That is the *data classification* problem.

> **Data inventory answers: "What data are we holding?" Data classification answers: "At what level must that data be protected, and why?"**

The two activities are closely connected but do not replace each other. A catalog entry stating that `customers.phone` resides in PostgreSQL does not tell you who is allowed to view phone numbers. Conversely, a rule stating "customer phone numbers are restricted data" does not reveal that phone numbers are being copied into CSV files, application logs, or test environments.

### What Is Data Inventory?

Data inventory is the activity of **discovering, recording, and maintaining information about the data assets** an organization processes. An asset may be a database, table, column, file, object in object storage, event stream, analytics dataset, backup, or log collection. A good inventory typically records:

- **Identification:** asset name, system, environment, location, and format.
- **Content:** data categories, key fields, data sources, and granularity.
- **Accountability:** data owner, data steward, or operational custodian.
- **Purpose:** reason for collection, processing, and use; related business workflows.
- **Data flows:** destinations, export targets, third parties, synchronization systems, and copies.
- **Lifecycle:** creation time, retention period, backup storage locations, and deletion mechanism.
- **Governance context:** classification labels, access restrictions, and policy links if already established.

Data inventory can be implemented via spreadsheets at small scale or a data catalog combined with automated discovery at large scale. What matters is **coverage and currency**, not the tool name.

### What Is Data Classification?

Data classification is the activity of **evaluating data against criteria and assigning labels** to express sensitivity level, impact of exposure or misuse, and corresponding control requirements. Organizational policies typically specify label tiers, decision criteria, exception approvers, and baseline safeguards.

For instance, an organization might choose four illustrative tiers: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. This is **not a universal mandatory label set**; another organization may use different names, tier counts, and criteria. Personally identifiable information, authentication secrets, financial data, and public information are *data categories* or attributes to consider, whereas `RESTRICTED` is a *policy sensitivity tier*. Never equate "personal data" with a fixed label without evaluating context and applicable policy.

Classification labels must connect to **operational decisions**: who can access data, which fields must be masked, what approvals exports require, whether data may enter logs or test data, and how copies must be protected. Applying labels without handling rules delivers little practical value.

## 2. Direct Comparison

| Criterion | Data Inventory | Data Classification |
|---|---|---|
| Core question | What data, where is it, where from, where to, who owns it? | How sensitive is it, what is the impact of exposure/tampering/loss, how to handle it? |
| Purpose | Build a map of data assets and flows | Make risk- and purpose-based protection and sharing decisions |
| Primary outputs | Asset catalog, metadata, lineage, owners, retention, copies | Labels, classification rationale, control policies, approved exceptions |
| Unit of review | System, dataset, table, column, file, API, event, log, backup | Dataset or individual fields/records; also exports and combined sets when needed |
| Execution method | Discovery, owner interviews, schema scans, flow and location mapping | Sensitivity rules, impact assessment, data identification, owner review |
| Success indicator | Can locate data and accountable owners, and trace where copies reside | Context-accurate labels and consistently enforced controls |
| Risk when missing | "Orphaned" data, missed copies/logs, incomplete deletion | Overbroad access or sharing, insufficient masking, disproportionate protection |
| Relationship | Supplies the targets and context to classify | Feeds labels and handling requirements back into the inventory catalog |

**Not every row in an inventory needs a distinct label**, but assets containing data types with different risk profiles often require finer classification than the system level. Likewise, classifying a table does not automatically tell you where that table is being replicated: that belongs to inventory and lineage.

## 3. End-to-End Example: Order Data

Suppose a system has the following four data assets. The periods below are **internal policy examples only** and must not be interpreted as legal retention periods applicable to all businesses.

### 3.1. Inventory Before Classification

| Asset ID and Location | Representative Data | Purpose and Custodian | Outbound Flows / Copies | Assumed Retention |
|---|---|---|---|---|
| `crm.customer_profile` — PostgreSQL production | `customer_id`, full name, phone | Account management; owner: Customer Operations | CRM API, backups, approved exports | Per account lifecycle policy |
| `orders.order_event` — event stream | `order_id`, `customer_id`, delivery status | Order updates; owner: Order Platform | Order processing workers, analytics warehouse | 90 days in stream |
| `shipping.export_daily` — object storage | Recipient name, shipping address, phone | Order handoff; owner: Logistics | Shipping carrier and export archive | 30 days for export files |
| `app.access_log` — observability system | Timestamp, endpoint, request ID, customer ID if present | Troubleshooting; owner: SRE | Log collector, log store, backups | 14 days hot logs |

This is a **map of data existence and movement**. It helps answer "if a customer requests deletion of eligible data, which locations must be checked?" However, the table above does not yet establish which fields must be masked or which partners may view complete details.

### 3.2. Applying Sensitivity Labels to the Same Assets

A sample policy might classify them as follows:

| Scope | Data Category / Reason | Illustrative Label | Required Actions |
|---|---|---|---|
| `crm.customer_profile.customer_id` | Pseudonymous ID linking profiles; still traceable to an individual | `CONFIDENTIAL` | Restrict read access; do not publish alongside identity lookup tables |
| `crm.customer_profile.phone` | Direct contact information for an individual | `RESTRICTED` | Read only by required roles; mask on display or in logs |
| `orders.order_event.status` | Individual order status; linkable to `customer_id` | `CONFIDENTIAL` when tied to customer | Share only for order-processing purposes |
| `shipping.export_daily` | Combines name, address, and phone for delivery | `RESTRICTED` | Approve recipient, minimize fields, encrypt in transit, delete exports on time |
| `app.access_log` | Access metadata potentially linkable to users | `CONFIDENTIAL`, or higher if direct data is present | Restrict payload logging; separate access permissions and retention |

A field like `status` alone may have low sensitivity, yet when exported with `customer_id` or an address the context shifts. Therefore, classification decisions must consider **linkage, aggregation, and inference potential**. An export containing multiple fields should adopt protection commensurate with the most sensitive component, unless clear separation grounds and controls exist.

### 3.3. Illustrative Metadata in a Catalog

The record below shows how inventory and classification information can coexist in a single catalog even though they represent two distinct governance activities:

```yaml
asset_id: crm.customer_profile
location: postgresql://crm-prod/customer_profile
owner: customer-operations
purpose: Customer account management
environments: [production]
downstream_copies:
  - crm-backup
  - approved-customer-export
retention_rule: account-lifecycle-policy
fields:
  - name: customer_id
    data_category: pseudonymous_identifier
    classification: CONFIDENTIAL
  - name: phone
    data_category: direct_contact_identifier
    classification: RESTRICTED
classification_policy_version: data-protection-v1
review_owner: data-governance
```

`location`, `owner`, `purpose`, `downstream_copies`, and `retention_rule` represent inventory/lifecycle information. `classification`, `data_category`, and the policy version explain the classification decision. These strings are hypothetical metadata only; they do not automatically configure PostgreSQL, ACLs, or deletion mechanisms.

## 4. From Inventory to Classification and Back

A practical workflow should follow an iterative loop:

```mermaid
flowchart TD
    A[Discover systems and data] --> B[Inventory locations, owners, purposes, flows, and copies]
    B --> C[Identify data categories and assess impact]
    C --> D[Assign labels per policy and confirm with owner]
    D --> E[Enforce access, masking, sharing, and lifecycle controls]
    E --> F[Monitor, verify, and review changes]
    F --> B
```

**Step 1 — Discovery:** Gather database schemas, bucket lists, API payloads, events, log stores, backups, manual export directories, and test environments. Combine automated scanning with owner confirmation; discovery tools rarely see every ad-hoc CSV or out-of-band copy.

**Step 2 — Complete the inventory:** Record asset ID, environment, owner, usage purpose, source, destinations, retention period, and deletion policy. If an owner or destination is unclear, mark it *unverified* for follow-up rather than filling in assumptions.

**Step 3 — Determine category and context:** Examine whether each field group represents identifying data, financial data, authentication secrets, business secrets, or legitimately public data. Assess who can link data to individuals and the impact if data is exposed, altered, or unavailable.

**Step 4 — Classify:** Apply policy rules, confirm with the data owner, and record rationale and review date. When tools auto-suggest labels, establish processes to handle false positives/false negatives and exceptions.

**Step 5 — Attach controls:** Bind labels to role- and purpose-based permissions, UI and export masking, encryption, sharing controls, access observability, retention, and deletion. Labels must travel with data during synchronization, export, or test-data creation.

**Step 6 — Maintain:** Update when new columns, new usage purposes, new partner integrations, storage changes, or dataset combinations occur. Periodically reconcile actual state against the inventory to catch newly created unclassified copies.

Inventory should never be treated as a one-time task at system launch. If an application adds a `date_of_birth` field or starts shipping payloads to a new observability tool, the catalog, labels, and related safeguards all need review.

## 5. What Controls Do Classification Labels Lead To?

The table below illustrates an organization's *baseline defaults*. Actual controls must follow organizational policy, processing purpose, and applicable legal regulations.

| Example Label | Characteristics | Suggested Controls |
|---|---|---|
| `PUBLIC` | Approved for public release | Publication approval workflow, integrity checks; public does not mean unrestricted use outside licenses or terms |
| `INTERNAL` | Internal operations only; low exposure impact | Internal user authentication, work-scope sharing, restrict placement in public spaces |
| `CONFIDENTIAL` | Exposure or tampering may significantly affect customers or the business | Need-based access, encryption, access logging, masking when full display is unnecessary |
| `RESTRICTED` | High-impact data or strict control requirements | Very narrow recipient group, export/sharing approval, minimize leakage in logs and tests, verify copies and deletion deadlines |

A label alone does not make the entire access decision: users must have **a valid business reason, appropriate permissions, and an allowed usage purpose**. For instance, a delivery driver may need the address of an assigned order, yet still must not download the entire customer table. Encryption at rest and in transit is typically baseline across many data types, whereas access restrictions, masking, and export controls must reflect context.

## 6. Connecting to Data Minimization Across the Lifecycle

**Data minimization** requires collecting, processing, sharing, and retaining only the data necessary for a defined purpose. Inventory reveals *what exists*; classification indicates *what level of protection is needed*; minimization determines *what should actually exist and for how long*.

Applied to the delivery example:

1. **Collection:** If only a delivery phone number is required, avoid additionally collecting date of birth or ID scans. Record the purpose of each field in the inventory.
2. **Processing and display:** Query only needed fields. On support screens, display a masked phone number when business operations do not require the full digits.
3. **Sharing:** Shipping carriers receive recipient name, address, and contact details for assigned orders—not full purchase history. Update recipients and data scope in the inventory.
4. **Logging:** Log request IDs, status/error codes, and technical diagnostics sufficient for investigation; omit phone numbers, access tokens, full addresses, or raw payloads unless governed by a controlled need.
5. **Testing:** Use synthetic data or de-identified data suitable for test goals. Copying production to test expands inventory scope and can violate policy even if the test environment is "internal only."
6. **Backups and exports:** Record storage locations, access rights, labels, and expiration mechanisms; deleting data in production does not prove data has been handled in backups, caches, log stores, or exports.
7. **Retention and deletion:** Tie retention periods to purpose, retention obligations, and actual systems. Upon expiration, execute deletion or policy-compliant handling for primary data and copies; explicitly document valid exceptions for immutable backups or mandatory retention holds.

**Masking is not equivalent to deletion or anonymization.** Replacing `0901234567` with `090****567` in a UI reduces casual exposure, yet the original number remains in databases, copies, or backend systems. Hashing an identifier likewise does not automatically guarantee data cannot be linked back to a person. Therefore, reduced collection, access limits, lifecycle management, and copy controls must be combined.

## 7. Common Implementation Pitfalls

| Flawed Practice | Consequence | Improvement |
|---|---|---|
| Listing only production tables and calling it a complete inventory | Misses events, reports, logs, exports, and backups | Expand inventory to every place data is copied or transmitted |
| Labeling only at the database level | Highly sensitive fields sit inside tables with routine data | Label at column or object level with sufficient granularity; enforce rules across entire exports |
| Classifying purely by column name | `id`, `note`, `payload` may hold sensitive data and get missed | Combine metadata, safe sampling, business context, and owner confirmation |
| Labeling data `PUBLIC` because it is encrypted or lacks full names | Data may still be linkable/re-identifiable or unapproved for release | Assess linkage potential, purpose, and separate publication approval |
| Labeling without attaching handling policies | Users can still export data broadly | Map labels to permissions, masking, access monitoring, and sharing controls |
| Setting one blanket retention for all copies | Export files and log stores keep data longer than needed | Bind each asset to its retention period, owner, and expiration handling |
| Not updating when the system changes | Stale inventory, labels fail to reflect new data flows | Integrate inventory/classification reviews into schema changes, integrations, releases, and periodic audits |

Regex or DLP tools can detect patterns such as phone numbers, payment cards, or secret keys, but scan results are **signals**, not the complete classification decision. For example, a multi-digit string might be an order ID, while an unstructured `free_text` field can still contain personal data. Verification workflows and handling for uncertain cases are essential.

## 8. Practice Exercise: Inventorying and Classifying a New Feature

**Scenario:** A team is developing an email-receipt feature. The new API receives `order_id` and `email`, generates a receipt PDF, sends the file via an email service, logs delivery status, and stores the file for 7 days to support resends. The external email service is a contracted data recipient.

**Tasks:**

1. Identify at least five assets/processing locations to include in the inventory: API request, orders database, PDF file, email delivery service, delivery logs, and any related copies.
2. For each asset, specify owner, purpose, data fields, recipients, retention period, and deletion method; mark "unverified" where details are not yet confirmed.
3. Assign illustrative labels for `email`, `order_id`, PDF contents, and delivery status; explain why a PDF combining name, address, and order value can be more sensitive than each field alone.
4. Propose how to minimize data in logs and partner payloads; specify who may download the PDF, how to handle copies, and what must happen after 7 days.

**A Reference Approach:**

| Asset | Inventory Details to Record | Proposed Classification and Controls |
|---|---|---|
| Email in request and send queue | Source, API, queue, recipient, TTL | Contact info: consider `RESTRICTED`; do not log raw requests, restrict queue readers |
| Receipt PDF in object storage | Bucket, object key, owner, link-authorized roles, 7 days, backup/cache | Consider `RESTRICTED` due to combined data; time-limited access URLs, per-order view permission, delete upon expiration |
| External email system | Provider name, transmitted fields, purpose, sharing contract/rules | Transmit only required send content, govern access and recipient retention per agreement |
| Delivery status log | Log collector, request ID, status code, retention, copies | Log internal `order_id` only when needed; omit email and PDF content; protect trace links |

Labels in the table are hypothetical for practice; official labels must follow organizational policy and assessment outcomes. If the email service retains copies of attachments, the inventory must capture that flow and assign follow-up handling accountability.

### Self-Check Criteria

A design meets baseline expectations when a reviewer can answer: **every location** where data appears; **who is responsible and for what purpose** at each location; **what sensitivity level and rationale** each field or dataset carries; **what access, masking, sharing, retention, and deletion controls** are applied; and when schemas or integrations change, **who updates the inventory and labels**.

Data inventory delivers visibility and traceability. Data classification turns that understanding into justified protection decisions. Combining both with data minimization ensures the system keeps only necessary information, shares strictly for intended purposes, and governs data from collection through deletion.
