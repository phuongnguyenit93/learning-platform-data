# Confidential — confidential data level in a classification system

## 1. What is Confidential?

In a **sensitivity classification** policy, `Confidential` is a label for information whose unauthorized access, disclosure, modification, or sharing could cause **significant harm** to the organization, individuals, or partners. The data should only be used by people and systems that **genuinely need** it to perform an approved purpose.

For example: an unpublished detailed revenue report may be `Confidential` because it reveals business capacity, pricing strategy, or contractual terms. Order data containing a customer ID may be `Confidential` when readers can link that ID to an identity or transaction history. Depending on impact, certain fields in the same table—such as phone numbers, specific addresses, authentication credentials, or payment tokens—may need to be placed at a **higher** level, such as `Restricted`.

**Confidential is an internal policy label**, not a legal classification that automatically applies to all data. Data labeled `Confidential` may still fall under personal data protection regulations or contractual confidentiality obligations.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the Confidential level connects directly to:

- **Inventory:** knowing which tables, storage, logs, copies, or partners hold confidential information.
- **Purpose limitation:** defining permitted usage purposes, accountable owners, and required fields for each purpose.
- **Minimization:** restricting collection, querying, sharing, and retention of data beyond what is necessary.
- **Technical controls:** applying authorization, masking, encryption, monitoring, and data export management.
- **Lifecycle:** limiting retention and executing deletion or appropriate handling across copies, exports, and test environments.

After this lesson, learners can determine when a dataset is Confidential, compare it against adjacent levels, write usage policies, and translate the label into controls across databases, APIs, pipelines, and sharing boundaries.

## 2. Position of Confidential in the classification scale

An internal system might use four levels in ascending sensitivity:

| Level | Typical content | Impact if disclosed outside scope | Protection direction |
|---|---|---|---|
| **Public** | Published product catalogs, issued press releases | Usually low confidentiality impact; still needs accuracy protection | Pre-publication approval, integrity controls |
| **Internal** | General operational guides, non-sensitive internal schedules | Limited impact, though not intended for the public | Authentication, staff permissions, restrict public release |
| **Confidential** | Internal purchase prices, detailed business data, linkable customer info | Significant harm to business, privacy, reputation, or partner relations | Least privilege, purpose limitation, encryption, sharing controls, and audit |
| **Restricted** | Authentication secrets, very high-impact data upon leak, personal or financial info needing special protection per policy | Severe impact; access scope must be most tightly controlled | Privilege isolation, task/data-level controls, strict key management, special access approval |

This table is only a **reference model**. In organizations with three levels or different names, define Confidential through **impact and control criteria**; do not assume two organizations using the same label name enforce identical rules.

### 2.1. Boundary between Internal and Confidential

An unpublished internal document is **not necessarily** Confidential. Ask: if someone outside the organization obtained the document, what would the specific impact be?

- An engineering team roster and general meeting procedures may sit at `Internal`.
- An enterprise customer-specific discount schedule may be `Confidential` because it reveals pricing strategy or contract terms.
- Rounded revenue figures released broadly may qualify as `Public`; unpublished detailed reports by customer and region may remain `Confidential`.

Do not classify all non-public data as Confidential out of habit, as over-labeling dilutes focus, complicates enforcement, and makes it harder to prioritize protection where risk is genuinely high.

### 2.2. Boundary between Confidential and Restricted

The same dataset may contain fields at two different levels:

- `orders.order_total` and `orders.customer_id` may be Confidential when tied to transactions and linkable to identity.
- `orders.delivery_address` and `customers.phone` often need evaluation at a higher protection tier because they directly contact or locate individuals.
- `payment_token` requires evaluating how it can be used or reversed. If it can execute transactions, it must not be treated as "low sensitivity" merely because it is not the raw card number.
- Passwords, API keys, or encryption keys should not be treated like routine business data; they should follow dedicated secret protection policies and the highest appropriate tier.

There is no fixed formula that "PII is always Restricted" or "customer IDs are always Confidential." Labels depend on identifiability, misuse risk, consequences, and existing safeguards. An identifier can become highly sensitive when an easily accessible lookup tool or join table exists.

## 3. Criteria for deciding the Confidential label

Classification must rely on **meaning and usage context**. SQL types like `VARCHAR`, `INTEGER`, or `UUID` do not determine sensitivity.

### 3.1. Impact dimensions to examine

| Assessment dimension | Practical question | Example signs of Confidential |
|---|---|---|
| **Business impact** | Would leaking data cause competitive, negotiation, or financial disadvantage? | Cost prices, partner margins, unpublished plans |
| **Privacy and linkage** | Can it directly/indirectly identify or infer an individual's behavior? | Customer ID linked to purchase history |
| **Partner commitments** | Does a contract restrict recipients and purposes? | Non-public commercial terms |
| **Misuse risk** | Could someone exploit the data for manipulation, fraud, or inference? | Detailed transaction status with identifiers |
| **Contextual sensitivity** | Does combining with other sources raise risk? | Identifier + location + purchase timestamp |
| **Integrity** | Could unauthorized modification lead to critical wrong decisions? | Preferential pricing tables, applied limits |
| **Retention/sharing obligations** | Are usage or recipients restricted by policy/contract? | Data usable only to fulfill orders |

Assessing impact on **confidentiality, integrity, and availability** helps select controls, though the Confidential label primarily focuses on **how strictly content access must be restricted**. A `Public` dataset can still require very high availability; do not automatically elevate it to Confidential just because downtime is costly.

### 3.2. Practical decision rules

1. Identify the **dataset or field** and describe its business meaning.
2. List potentially affected parties: customers, partners, the organization.
3. Identify **who can read/join/exploit** it, not just the database owner.
4. Describe reasonable impact if the data is read improperly, shared wrongly, or altered.
5. Compare against criteria for `Internal`, `Confidential`, and `Restricted` in organizational policy.
6. Record the **rationale**, owner, and label verification date.
7. When uncertain or when higher impact is plausible, apply cautious controls and request specialist review before downgrading.

If the classification depends on data being masked, rounded, or aggregated, record the **transformation and usage constraints**. Do not just write "Confidential" and ignore re-identification risks from other tables.

## 4. Classification examples by table, column, and derived data

Suppose an e-commerce system has the following tables:

~~~text
customers(
    customer_id, full_name, email, phone, city
)
orders(
    order_id, customer_id, order_total, status, placed_at, delivery_address
)
commercial_terms(
    partner_id, product_id, negotiated_discount, contract_end
)
product_catalog(
    product_id, display_name, published_price
)
~~~

An **illustrative** matrix:

| Object | Information type | Suggested label | Decision basis |
|---|---|---|---|
| `product_catalog.display_name` | Published product name | Public | Approved publication content |
| `product_catalog.published_price` | Public list price | Public | Information published for buyers |
| `commercial_terms.negotiated_discount` | Partner-specific discount | Confidential | Reveals commercial terms |
| `commercial_terms.contract_end` | Unpublished contract terms | Confidential | Affects commercial relationships |
| `customers.customer_id` | Indirect identifier | Confidential, depending on linkability | Can join to profiles and transactions |
| `orders.order_total` with `customer_id` | Transaction value tied to person | Confidential or higher per risk | Reveals spending history |
| `orders.status` with `customer_id` | Linked order status | Confidential | Infers purchasing activity |
| `customers.city` in customer profile | Geographic region linkable to person | Confidential or per specific policy | Increases sensitivity when combined with other data |
| `customers.email`, `customers.phone` | Direct contact | Restricted in example policy | Enables identification and contact |
| `orders.delivery_address` | Specific delivery address | Restricted in example policy | Can pinpoint residence or delivery destination |
| Aggregated `monthly_revenue_by_region` report | Monthly/regional metrics | Internal or Confidential depending on content | May still be commercially sensitive or have small groups |

These are not mandatory labels. For instance, `order_total` in a published product price report is not equivalent to `order_total` tied to an individual customer's order.

### 4.1. Multi-level classification

| Level | Labeling purpose | Attention points for Confidential |
|---|---|---|
| **Database/schema** | Default protection policy for the container | May hold multiple tables and data tiers |
| **Dataset/table** | Owner, retention, permissions, partitioning | Tables containing Restricted columns must not be treated wholesale as merely Confidential |
| **Column/attribute** | Select fields to return or mask | Useful to separate `order_total` from `delivery_address` |
| **Row/record** | Tenant, order owner, contract, or case scope | Two roles viewing the same columns but different records |
| **Combination/JOIN result** | Assess information produced after joining | Joined data may be more sensitive than each source alone |
| **Report/export** | Determine protection tier of output copy | Must check small groups, linkage, and recipient permissions |

**Cautious enforcement rule:** if a container holds higher-tier data, the container's default policy must protect the most sensitive fields. A view or derived dataset containing only permitted fields can be created and re-evaluated **based on the actual output content**. Dropping email does not automatically downgrade a label if user IDs and detailed transactions remain.

### 4.2. Context-dependent labeling

A transaction table may be Confidential when viewed by a limited set of employees. When shared externally, that same dataset must be re-evaluated because:

- Recipients possess other data sources to link identities.
- The dataset contains very small groups, exposing personal attributes.
- Recipients might use the data for purposes other than the original one.
- Recipient storage locations or processing systems have different permissions and retention than the source.

Classification is an ongoing part of data governance, not a one-off task when creating a table.

## 5. Confidential label record in the data inventory

Each Confidential dataset should have a metadata record sufficient to **turn the label into action**. The sample below only illustrates structure, not a standard tool configuration:

~~~yaml
dataset_id: commerce.partner_terms
owner: commercial_operations
classification: confidential
description: Unpublished commercial terms with partners
source_location: loc-commerce-db
data_fields:
  - name: partner_id
    classification: confidential
    category: indirect_business_identifier
  - name: negotiated_discount
    classification: confidential
    category: commercial_terms
  - name: contract_end
    classification: confidential
    category: agreement_metadata
purposes:
  - contract_execution
  - approved_financial_reporting
approved_readers:
  - contract_service
  - commercial_analyst
controls:
  authentication: required
  access_model: least_privilege
  export_policy: approval_required
  encryption_in_transit: required
  encryption_at_rest: required
  audit: metadata_only
retention:
  policy_ref: policies/commercial-terms
  trigger: contract_and_obligation_review
  exceptions: documented_and_time_bounded
downstream:
  - dataset_id: analytics.partner_margin
    purpose: approved_financial_reporting
    classification_review: required
governance:
  review_owner: commercial_data_steward
  review_on:
    - purpose_change
    - new_recipient
    - schema_change
    - exposure_or_incident
~~~

Names like `policies/...` are sample references only. Metadata does not prove controls are enforced; actual verification is required across DBs, APIs, pipelines, and export stores.

The record should distinguish **declared status** from **verified status** (e.g., `declared`, `observed`, `confirmed`, `needs_review`). If it is unknown where data has been exported, do not mark the inventory complete merely because the primary table is labeled.

## 6. Access policy for Confidential

**Need to know** and **least privilege** should be expressed through concrete permissions rather than a vague pledge that "only internal people view it."

### 6.1. Factors in an authorization decision

Evaluate simultaneously:

- **Who:** employee, service account, role, tenant, or partner.
- **What action:** read single record, edit, aggregate, download, or bulk export.
- **Which data:** dataset, columns, rows, records, and sensitivity tier.
- **Why:** approved purpose ID or task.
- **For how long:** task duration, temporary access, or service lifetime.
- **Through where:** API, database, BI, export, file share, or vendor.
- **How audited:** log access and denial events without leaking secret values.

Examples:

| Role | Need | Recommended permission |
|---|---|---|
| `order_service` | Process active orders | Read/write specific orders and needed fields; no `SELECT *` on full customer profile |
| `finance_analyst` | Calculate periodic revenue | Read approved reports/regions, not addresses/phone numbers by default |
| `commercial_manager` | Manage assigned partner contracts | Read specific terms for partners within assigned scope |
| `support_agent` | Resolve an order's status | View order status, masked verification hints, strictly per operational permissions |
| `external_partner` | Receive data to fulfill contract | Approved datasets/fields, time-limited access, onward-transfer controls |
| `developer` | Feature testing | Prefer mock/synthetic data; no default access to production records |

Do not automatically grant `Confidential` access to everyone simply because they are employees. The label sets the protection level; **task policy and data owner** decide who may view it.

### 6.2. RBAC and ABAC

- **RBAC (Role-Based Access Control):** grants permissions by role; straightforward for baseline roles like `finance_analyst`.
- **ABAC (Attribute-Based Access Control):** adds attributes such as department, tenant, purpose, label, record status, business hours, and processing location when appropriate.

A practical policy typically combines them: a role is allowed to call an endpoint, but views **only orders of the assigned tenant and business scope**, for an approved purpose. Never allow clients to self-declare a `purpose_id` or `customer_id` as proof of authorization.

### 6.3. Task-based SQL projection example

Suppose a report only needs month, region, and total amount; a view can reduce columns:

~~~sql
CREATE VIEW finance_monthly_revenue AS
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;

-- This role must exist and source table read permissions must be configured separately.
GRANT SELECT ON finance_monthly_revenue TO finance_reader;
~~~

`authorized_orders_for_reporting` is a **pre-authorized data source/scope**, not a built-in PostgreSQL table. Creating a view and running `GRANT` **is insufficient** if `finance_reader` still has access to the source table, if the view unintentionally bypasses row-level policies, or if small-group reporting enables inference. Verify effective permissions, row-level security policies, view security properties, and the DBMS version in use.

An API query for a single customer must enforce ownership via the authenticated session identity:

~~~sql
SELECT order_id, order_total, status, placed_at
FROM orders
WHERE order_id = :order_id
  AND customer_id = :authenticated_customer_id;
~~~

`authenticated_customer_id` must come from the verified login context. In multi-tenant systems, add tenant checks on every access path and test cross-tenant privilege escalation cases.

## 7. Encryption, masking, and key management

Confidential data generally requires **protection in transit and at rest**, though choosing encryption layers depends on the threat model:

| Measure | Protects well against | Limitations to understand |
|---|---|---|
| **TLS** | Eavesdropping in transit when TLS is properly configured | Data may be plaintext at connection termination or in logs |
| **Disk encryption / TDE** | Unauthorized access to raw files/disks/snapshots bypassing authorized paths | Authorized SQL queries may still receive plaintext |
| **Application-level field encryption** | Certain risks when database/storage is read directly | Services with decryption rights can still misuse data; hard to query/search |
| **Masking or projection** | Exposing unneeded fields in APIs, UI, reports | If applied too late, data has already leaked via responses or logs |
| **KMS and key controls** | Reduces key compromise risk, helps restrict decryption permissions | Requires design for permissions, lifecycle, backup, and key rotation |
| **Task-based authorization** | Reading or exporting data outside approved purpose | Must be enforced on every access path, not just UI |

Do not call encrypted data "Public" simply because parties without the key cannot read it. **Content, risk, and usage scope** still determine the label.

For Confidential columns without a requirement to isolate database administrators from plaintext, TLS + platform encryption + tight authorization can be a suitable design. If the threat model includes compromised DB accounts, consider application-layer encryption and independent key management. Not every Confidential field mandates column-level encryption with a single fixed algorithm.

### 7.1. Application-level masking

Suppose a support agent only needs to verify the last digits of a transaction reference. The API should return **minimal output**, for example:

~~~json
{
  "orderId": "ORD-12345",
  "status": "SHIPPED",
  "transactionReferenceHint": "***8421"
}
~~~

Do not have the API return full Confidential/Restricted data and only mask it in the browser, as the plaintext payload has already traversed the network, logs, or monitoring systems. Re-evaluate the sensitivity of the masked output: the last four digits may still disclose info or enable correlation in some contexts.

### 7.2. Key management, secrets, and audit

- Do not place decryption keys or secrets in source code, sample data, log files, or inventory metadata.
- Only necessary services/personnel may use keys; separate DB administration rights from decryption rights when risk requires.
- Monitor access and rotate keys per policy; do not assume rotating a KEK has re-encrypted all DEKs.
- Audit what is needed for traceability: timestamp, actor, purpose, resource, outcome, and operation; avoid writing Confidential plaintext into audit logs.

## 8. Limiting collection and use of Confidential data by purpose

**Confidential does not mean data may be collected by default** so long as it is protected. Minimization starts before storage:

1. Define the specific purpose and related legal/policy basis.
2. For each field, justify why it is necessary.
3. Where possible, replace identifying data with condition outcomes, bucketing, or statistics.
4. Send data only to services/recipients that need it.
5. Limit historical time ranges and record counts used.
6. When the purpose ends, check retention needs and delete or restrict per applicable rules.

For example, an analytics team calculating **revenue by region** does not need records containing `customer_id` or `delivery_address` in the output. If an ETL step must use IDs to deduplicate transactions, restrict permissions and lifetime of the intermediate dataset, then output only appropriate aggregated data.

### 8.1. Purpose-based data contract sample

~~~yaml
contract_id: monthly-sales-report
purpose: approved_revenue_reporting
source_dataset: commerce.orders
recipient: finance_analytics
allowed_output_fields:
  - report_month
  - delivery_region
  - order_count
  - revenue_total
prohibited_output_fields:
  - customer_id
  - full_name
  - email
  - phone
  - delivery_address
  - payment_token
controls:
  minimum_group_risk_review: required
  access_role: finance_aggregate_reader
  bulk_export: approved_reports_only
  source_schema_change: require_review
  logging: metadata_only
retention:
  policy_ref: policies/reporting-retention
~~~

This is an **illustrative** schema, not a ready-to-use configuration. Dropping the listed fields does not guarantee "anonymity": overly small groups, specific locations, exact timestamps, or overlapping queries can still expose information.

### 8.2. Purpose change review

If Confidential data collected for order fulfillment is later proposed for marketing, risk scoring, or AI training, a **purpose change review** is required before opening the new flow:

- Compare old and new purposes, context, and data subject expectations.
- Determine processing conditions/basis and applicable responsibilities.
- Assess impact of joining datasets or building inference profiles.
- Reduce columns and records; evaluate aggregated or synthetic data.
- Define recipients, onward transfers, processing regions, retention, and deletion.
- Record the decision and conditions before deployment; verify enforcement.

A recipient having read access to Confidential data for one task **does not permit** them to use it for a different purpose.

## 9. Sharing Confidential data and protecting derived data

Any flow transferring Confidential data to another system must record **source, recipient, purpose, fields, location, controls, retention**, and verification responsibilities.

~~~mermaid
flowchart LR
    A["Confidential source<br/>data inventory"] --> B{"Check permission<br/>and purpose"}
    B -->|"Permitted"| C["Reduce fields / mask<br/>per data contract"]
    B -->|"Denied"| X["Do not export data<br/>log audit metadata"]
    C --> D["Internal service<br/>task-scoped"]
    C --> E["Approved external<br/>recipient"]
    C --> F["Warehouse/BI<br/>aggregated data"]
    D --> G["Manage retention<br/>and deletion at target"]
    E --> G
    F --> G
~~~

Example sharing matrix:

| Recipient | Purpose | Permitted data | Items to review |
|---|---|---|---|
| Internal finance | Revenue reporting | Aggregated metrics or authorized detailed transactions | Small groups, BI access, exports |
| Contract management | Negotiating with assigned partners | Terms of the corresponding partner | Ability to view other parties' contracts |
| Delivery provider | Shipping | Minimal delivery fields; may belong to Restricted | Accountability, processing region, onward transfer |
| Analytics vendor | Running approved reports | Sensitivity-reduced dataset per purpose | Contractual terms, recipient protections, deletion |
| Development team | Testing | Synthetic or aggregated data | No production copying by default |

A **recipient** may be an internal team, internal service, or independent organization. The same vendor may have multiple flows for distinct purposes; document each flow and its sharing conditions separately.

### 9.1. Questions to resolve when exporting data

- Do new fields added to the source schema automatically flow into APIs/exports?
- Can recipients access plaintext or bulk downloads, or only view approved reports?
- Does the output contain join keys allowing re-identification with other data?
- How are the transport channel and recipient authenticated, authorized, and audited?
- Which location, cloud account, or vendor does the data travel to?
- Can the recipient forward, copy, train models on, or use the data for other purposes?
- When the purpose ends, who sends the deletion request and who confirms completion?

Do not treat TLS as proof that data can be shared freely: TLS only protects the connection, not the validity of the purpose or recipient.

## 10. Confidential across the lifecycle: storage, logs, backups, test

A Confidential dataset can leave copies in many locations outside the primary database. Inventory and policy enforcement must cover those locations as well.

| Stage / location | Risk | Measures to consider |
|---|---|---|
| **Collection / API input** | Capturing more fields than the purpose requires | Schema restrictions and validation; reject excess payloads |
| **Operational database** | Overly broad query permissions, long record retention | RBAC/ABAC, row/column controls, encryption, and retention |
| **Cache / session** | Copies persisting after the task completes | Cache only needed values, enforce TTL and invalidation |
| **Message queue / DLQ** | Payloads with Confidential data stuck in error queues | Minimize payloads, control consumers, set TTL and DLQ policy |
| **Logs / APM / trace** | Recording request bodies, query parameters, or stack traces with secrets | Redact/omit at source, audit metadata, limit retention |
| **Warehouse / staging** | ETL pulling full tables and creating linkable data | Projection, separate purpose/retention, limit intermediate datasets |
| **CSV / exports** | Files leaving source protection policies | Approval, minimal fields, encryption, and target deletion deadline |
| **Backups / replicas** | Labeled copies with less oversight | Restore permissions, encryption, lifecycle, and post-restore checks |
| **Test / development** | Copying real data to environments accessed by many people | Synthetic/mock data; strict controls if real data is required |
| **Partners / SaaS** | Secondary purposes, subprocessors, or different retention from source | Appropriate data contracts/agreements, recipient controls, deletion |

**The Confidential label follows the data**, even when moved to test, logs, or backups. If part of it is transformed enough to lower sensitivity, assess the **output** and re-linkability rather than downgrading based on environment name.

### 10.1. Example of a common logging mistake

Do not log:

~~~text
ERROR partner_terms_update_failed
payload = { partner_id: 845, negotiated_discount: 23.5, contract_end: "2027-09-01" }
~~~

An operational event may only need:

~~~text
ERROR partner_terms_update_failed
resource_ref = opaque-correlation-id
operation = update_partner_terms
error_code = VALIDATION_CONFLICT
outcome = rejected
~~~

Correlation IDs can also be sensitive if they allow linking back to a readable record; log access scope must still be managed. Logging proper metadata supports troubleshooting without copying contract values.

## 11. Retention, deletion, and label downgrading

Confidential has no single "standard retention days" for all systems. Duration must be based on **purpose, applicable obligations, and approved policy**, explicitly recording the retention trigger event, exceptions, and storage locations.

Examples:

| Dataset | Purpose | End conditions to check | Points to delete/reconcile |
|---|---|---|---|
| Partner contracts and discounts | Contract execution/reconciliation | Contract end and related obligations | Contract system, export files, backups |
| Customer transactions | Order fulfillment / valid reporting | Completion of purpose and policy period | DB, replicas, warehouse, indexes, queues |
| Intermediate analytics profiles | Report aggregation | Job completion and end of technical need | Staging, caches, temp files, logs |
| Production QA data (if approved) | Specific testing task | End of testing cycle | QA database, dedicated backups, test files |

Workflow:

1. Identify datasets/records and active purposes.
2. Check inventory and data map to find primary, replicas, caches, ETL, backups, exports, and recipients.
3. Execute deletion, processing restriction, or continued retention per approved rules and exceptions.
4. Verify at each location via execution results and recipient status.
5. For backups not supporting immediate per-record deletion, control lifecycle, restore permissions, and **re-apply deletion rules after recovery**.
6. Update processing records, owner, date, and items pending verification.

Do not claim "fully deleted" solely from deleting from the primary table. Nor should Confidential be downgraded to Internal merely because data is old: old contracts may still hold sensitive pricing or active confidentiality obligations.

### 11.1. When can a label be downgraded?

Label downgrading (*declassification*) requires approval and evidence. Cases to consider:

- Information has been validly published and no longer discloses related unpublished data.
- Reports have been aggregated, rounded, and reviewed for small-group disclosure risk.
- Derived data has removed linkability at a level suitable for the risk model and recipients.
- Confidentiality obligations have ended and the owner confirms disclosure no longer causes significant impact.

Conversely, encrypting, renaming fields, converting CSV to Parquet, or generating new UUIDs **does not by itself reduce the Confidential level**.

## 12. Governing the Confidential label and continuous monitoring

### 12.1. Owners and roles

| Role | Responsibility |
|---|---|
| **Data owner** | Decides purpose, recipient groups, retention requirements, labels, and reviews exceptions |
| **Data steward** | Maintains data dictionary, labeling rules, evidence sources, and lineage |
| **Security / privacy** | Assesses risk, authorization controls, personal data obligations, incidents |
| **Platform / DB team** | Implements encryption, DB permissions, backups, logging, lifecycle |
| **Product / service owner** | Limits data in APIs, jobs, screens, and task-based policies |
| **Recipient / vendor owner** | Manages recipient permissions, processing scope, onward sharing, and deletion confirmation |

Labels must have an **owner and review date**, especially when schemas, business use cases, recipients, or storage systems change.

### 12.2. Key tests

| Test | Expected outcome |
|---|---|
| Standard Internal role accesses Confidential table | Denied when lacking task-based authorization |
| Sales rep views contract of out-of-scope partner | Denied due to record scope check |
| Endpoint returning Confidential data | Contains only approved fields, exact records, and tenant |
| New Confidential column added to schema | Does not automatically leak to reports/APIs using allowlists |
| Large export from user account | Restricted/requires approval per policy, with audit |
| BI job runs `SELECT *` on Confidential source | Denied or restricted to reading field-reduced views |
| Exception log containing contract data | Detected and blocked/masked before writing |
| QA copies or backups | Controlled permissions/retention; no out-of-scope real data |
| Deleting a dataset whose purpose ended | Deletion tracked across copies, indexes, exports, and restore paths |
| New purpose/recipient | Triggers review and updates labels/flows before sharing |

Do not build tests that blindly mirror every policy sentence. Select tests capable of catching **wrong permissions, wrong fields, wrong scope, and side-channel leaks**.

## 13. Common mistakes with Confidential

| Mistake | Consequence | How to fix |
|---|---|---|
| Labeling all internal docs Confidential | Loses ability to prioritize protection | Classify based on specific impact |
| Treating Confidential as the highest tier for all data | Misses critical-risk fields needing Restricted | Assess by field, purpose, and sensitivity |
| Labeling only at table level | A view or API still exposes Restricted fields | Use column, row, and projection labels |
| Treating customer IDs as anonymous | Can be reversed and joined to transaction history | Label as indirect identifiers; control join keys |
| Turning on TDE only while letting SQL accounts read all | Authorized accounts still read plaintext | Restrict permissions and consider key separation if needed |
| Masking data only on the UI | Responses/logs already contain plaintext | Limit fields before serialization |
| Auto-downgrading after hashing/encryption | Data can still be used or re-linked | Assess context and re-identification risk |
| Copying production to test for convenience | Duplicates sensitive data, expands viewers | Synthetic/mock data and exception controls |
| Using Confidential data for unapproved new use cases | Exceeds original purpose | Purpose change review and data contract |
| Ignoring subprocessors/onward recipients | Data spreads beyond control boundary | Onward transfer review and deletion accountability |
| Deleting source then closing ticket | Data remains in backups/warehouse/exports | Data map and location-by-location deletion verification |
| Treating metadata labels as enforcement | No real mechanism preventing leaks | Test DB, API, ETL, logging, and export permissions |

## 14. Hands-on scenario: classifying and protecting commercial data

An e-commerce platform has these sources:

~~~text
commercial_terms(
    partner_id, product_id, negotiated_discount, contract_start, contract_end
)
orders(
    order_id, customer_id, amount, status, placed_at, delivery_region
)
customers(
    customer_id, email, phone, full_name
)
analytics_exports(
    report_id, generated_at, report_type, file_location
)
~~~

Four proposals exist:

1. The finance team wants a monthly total revenue report by region and average discount rate.
2. Sales reps want a screen to view terms of **partners they are assigned to**.
3. The QA team proposes snapshotting the entire production DB to test reporting features.
4. An analytics vendor proposes receiving a CSV containing `customer_id`, `email`, `amount`, and `negotiated_discount` to "optimize business performance."

### Practice requirements

- Assign suggested labels per column, justify them, and identify fields to consider as Restricted.
- Define the minimal field set for each request, including records and time ranges.
- Propose an authorization mechanism for sales reps viewing assigned partners.
- Design a contract for the monthly report without email/phone, addressing small-group risk.
- Evaluate the request to clone production to QA and propose safer test data generation.
- Identify conditions, approvers, destinations, purposes, retention, and onward transfer controls before sharing externally.
- Explain how to verify schema changes do not expose new columns via exports.
- Describe where data must be checked when the purpose ends or upon a valid deletion request.

### Suggested answer guide

**Labels:** `negotiated_discount`, `contract_end`, and `partner_id` tied to unpublished terms can be Confidential. `amount`, `customer_id`, and `placed_at` when linked to individuals are typically Confidential or higher depending on context; `email`, `phone`, and `full_name` may belong to Restricted per the illustrative policy. `report_id` and `file_location` are not automatically public because paths could reveal confidential report storage locations.

**Reporting:** produce metrics by month, sufficiently broad regions, and approved aggregates. Do not bring `email`, `phone`, or specific addresses into BI if unneeded. Evaluate whether partner-specific `negotiated_discount` could be inferred via small groups.

**Partner permissions:** only assigned reps view corresponding contract rows; enforce identity, assignment, and scope directly at the API/DB. Read access to `commercial_terms` does not automatically include bulk table export.

**Testing:** prefer synthetic/mock data covering discounts, contracts, and orders; if production data is strictly required, require separate approval, field reduction, environment controls, retention, and deletion.

**External sharing:** do not approve merely because the recipient uses HTTPS. Review specific purpose, legal/processing basis, genuinely required fields, contracts, recipient permissions, derived data, processing region, retention, and deletion. If only business metric optimization is needed, consider aggregated reports instead of detailed CSVs with emails.

A passing solution provides **justified labels**, task-based permissions, field reduction methods, joined-data risks, protective measures, and copy lifecycle handling.

## 15. Checklist for applying Confidential

- [ ] Confidential criteria are defined by impact, not just data names.
- [ ] Compared against Internal and Restricted to avoid over- or under-classification.
- [ ] Every Confidential dataset/column has an owner, purpose, and labeling rationale.
- [ ] Tables and derived datasets carry appropriate labels, especially after JOINs and aggregations.
- [ ] All roles are scoped by fields, rows, tenants, actions, and purposes.
- [ ] APIs, views, reports, and exports output only data genuinely needed for the task.
- [ ] Encryption in transit and at rest per policy; field-level encryption evaluated against risk.
- [ ] Masking is applied before data leaves the trust boundary; audits do not log plaintext.
- [ ] Logs, caches, queues, ETL, warehouses, backups, test, and partners are included in inventory/data map.
- [ ] New recipients or purposes are assessed and approved before opening flows.
- [ ] Purpose-based retention and deletion apply to sources and copies; post-restore mechanisms exist.
- [ ] Downgrade cases are reviewed based on output content and approved by the owner.
- [ ] Permissions and data contracts are tested when schemas, recipients, or apps change.

**Key takeaway:** Confidential is a classification level to **intentionally limit access and disclosure of data with significant impact**, while defining corresponding controls. The value of the label does not lie in slapping the word "Confidential" on a table; it lies in ensuring only **the right people, right tasks, right fields, and right timeframe** process the data, while all copies and sharing paths remain controlled through the end of their lifecycle.
