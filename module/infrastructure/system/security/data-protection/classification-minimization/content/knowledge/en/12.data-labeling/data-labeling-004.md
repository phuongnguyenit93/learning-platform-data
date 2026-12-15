# Label propagation — Propagating Data Classification Labels

## 1. What is label propagation?

**Label propagation** is the process of **carrying, inheriting, combining, and updating classification labels** when data is copied, queried, transformed, transmitted between services, placed into reports, stored as copies, or used to build new data products. The goal is to ensure data remains **appropriately protected** even after leaving the place where it was first labeled.

In the module on **data classification and minimization**, a label is part of governance policy, not merely a comment line in a database. The system needs to know where data resides, for what purpose it is used, who receives it, until when it is retained, and where masking, encryption, or deletion must be applied.

For example, the field `customers.email` carries the `Restricted` label in the customer database. A pipeline sends the entire table to the warehouse and creates the `customer_segments` table. If the new table does not inherit classification metadata, BI users might be granted access to view emails even though they previously lacked permission on the source field.

Conversely, a revenue summary report **containing no customer information** might not need the labels of every source field if the transformation process has been assessed and proven not to allow inferring sensitive info. Therefore, label propagation is not a single command to "copy the source table's label": it requires rules on **sources, transformations, context, and output protection levels**.

**Terminology distinction:** in machine learning, "label propagation" can also refer to a semi-supervised algorithm spreading labels across a graph of data points. This lesson discusses **security/data-governance label propagation**, not class prediction algorithms in machine learning.

### Learning objectives

After this lesson, learners can:

1. Describe the types of labels and metadata components that must travel with data in a multi-service system.
2. Design label propagation rules across `SELECT`, `JOIN`, `UNION`, filtering, aggregation, masking, tokenization, and data export.
3. Distinguish **protective inheritance**, **contextual escalation**, and **assessed declassification**.
4. Connect labels with data lineage, processing purposes, recipients, storage locations, and retention.
5. Design enforcement points in databases, ETL, streams/events, APIs, object storage, and AI systems.
6. Test cases of lost labels across schema changes, backup/restore, exports, logs, or transfers to external vendors.
7. Handle undetermined labels, exceptions, and source/target disagreements without defaulting to allowing sharing.

## 2. What components does a label have?

A minimal label might be `Confidential`, yet complete governance usually requires additional **context**.

| Metadata component | Question answered | Example |
|---|---|---|
| **Classification level** | How strongly must the data be protected? | `Internal`, `Confidential`, `Restricted` |
| **Category/tag** | What type of data is this? | `personal_contact`, `contract_terms`, `payment_reference` |
| **Purpose constraint** | For which purposes may the data be used? | `order_fulfillment`, `transaction_notice` |
| **Recipient/share constraint** | Who may receive or read it? | Approved delivery service, contracts team |
| **Owner/steward** | Who is accountable for label decisions? | Customer Data Owner |
| **Source/lineage** | From which sources and transformations did it come? | `commerce.customers.email` → `support_view` |
| **Retention reference** | When is it processed/deleted per policy? | `policies/customer-contact-retention` |
| **Confidence/evidence** | Is the label verified or machine-inferred? | `confirmed`, `inferred`, `needs_review` |
| **Policy version** | Under which policy version was the label decided? | `classification-policy-v3` |
| **Location** | Which resources hold copies? | DB, object store, queue, SaaS, backup |

Clearly distinguish **classification label** from **policy constraints**. The `Confidential` level does not automatically encompass every rule regarding purpose, storage region, vendor, or duration. These attributes must be described and evaluated separately; a low tier label does not mean data may be used for any purpose.

### 2.1. Labels and display labels

Some systems allow attaching labels in the UI or in object metadata. This is a useful signal, but not enough:

- `document.classification = "confidential"` helps users and services see sensitivity levels.
- **Policy enforcement** decides who has permission to download, read, export, or edit the document.
- **Audit** records which actions occurred and whether they matched permitted purposes.
- **Lineage** identifies which reports or copies must inherit protection info.

Do not treat a metadata string as a security control if APIs or warehouses ignore it.

## 3. Label level model and combination rules

A common model uses four protection levels:

~~~text
Public < Internal < Confidential < Restricted
~~~

This is a **reference protection order**, not a mandatory classification table for every organization. When an output contains multiple components with different labels, default protection policy can take **the highest level** (*maximum/join in the level chain*):

~~~text
effective_level = max(level(input_1), level(input_2), ...)
~~~

Examples:

- `Internal + Confidential → Confidential`.
- `Confidential + Restricted → Restricted`.
- A table containing Public, Internal, and Restricted fields may need a **table-level protection of Restricted** to protect table-wide read grants.

However, **the max rule only fits ordered sensitivity axes**. Tags for data categories, rights, obligations, retention limits, and purposes generally do not sit on a single scale:

- `personal_contact` and `trade_secret` are **two data categories**, not one being "higher" than the other.
- Purposes `order_delivery` and `fraud_prevention` cannot simply be added together into a new authorization.
- Two sources with different allowed recipient lists cannot default to taking the **union** of both lists to widen sharing.
- Two different retention policies require evaluating obligations and the output dataset; do not automatically pick the larger or smaller value based solely on label names.

A representation that can be used:

~~~text
classification = (level, categories, purpose_constraints,
                  recipient_constraints, retention_ref, lineage)

combine_level(inputs)       = max(inputs.level)
combine_categories(inputs)  = union(inputs.categories)
combine_permissions(inputs) = policy_review_required
combine_retention(inputs)   = lifecycle_review_required
~~~

`combine_permissions` is not necessarily simple set intersection in every situation: distinct legal bases and conditions may apply to the output-generating activity. The goal is **not to automatically expand** permissions simply because two datasets are joined or copied.

## 4. Label propagation units: asset, table, column, row, message

Labels can be attached at multiple levels of granularity:

| Unit | Labeling method | Advantages | Risk of using this unit alone |
|---|---|---|---|
| **Store/asset** | Entire database, bucket, or storage account | Sets default policy for whole storage area | Cannot distinguish fields, files, or datasets with different labels |
| **Dataset/table** | `commerce.orders = Confidential` | Easy tracking of owners and ETL flows | A Restricted column may be treated too loosely |
| **Column/field** | `customers.email = Restricted` | Supports masking/projection and DLP | JOIN/lookup may create new sensitivity |
| **Row/record** | By tenant, contract type, or case | Limits which records can be read | Overhead to manage lineage and per-record permissions |
| **Object/file** | Label on PDF, CSV, image, object storage | Fits exports, unstructured data | File metadata may drop on download/format conversion |
| **Event/message** | Label on payload/topic/field | Tracks cross-service transmission | Headers not understood by consumers or dropped |
| **Span/chat segment** | Label for sensitive spans in conversations | Enables precise masking | Thread-level label must protect when multiple spans combine |
| **Derived dataset/model artifact** | Label on report, index, embedding | Covers derived data | Easy to underestimate re-identifiability |

**Default inheritance policy:** containers are protected strongly enough for the most sensitive data they contain or allow access to, unless real partitioning and verified controls exist. A file assessed as having no remaining sensitive fields can still carry its own lower label, provided evidence exists.

### 4.1. Escalation rule

If an `Internal` table, after being JOINed with a lookup table, forms an identifiable customer profile, the result may need `Confidential` or `Restricted` depending on context. **Never take only the level of one displayed column** while ignoring that the output may reveal information via filter conditions, ordering, counts, or relationships.

## 5. Propagation rules for common transformations

### 5.1. Exact copy, replica, backup, and verbatim export

When data is **copied without changing content**, the copy must receive the corresponding classification level and governance constraints of the source, while recording the new location and recipient:

~~~text
Source: commerce.customers.email
Label:  Restricted
Copy:   backup-objects/customers-snapshot
Label:  Restricted  (inherited by default)
~~~

Encrypting export files or backups does not automatically lower sensitivity: anyone authorized to decrypt can view original content. Apply permissions, encryption, key management, retention, and restore controls.

### 5.2. Projection — selecting a subset of columns

When `SELECT` picks only permitted fields, the output label is computed from **the fields actually contributing information to the result** and query context.

Example:

~~~sql
SELECT order_id, status, order_total
FROM commerce.orders
WHERE tenant_id = :authenticated_tenant_id;
~~~

If `delivery_address` is not returned, the result table does not necessarily inherit the Restricted level of the address column alone. However, `order_id`, `status`, `order_total`, and filter predicates can still reveal personal transaction history; assess the label of the **actual result**.

Beyond output columns, **predicates, JOIN keys, groupings, and ordering** can also create inferences. A `COUNT(*) WHERE sensitive_condition` query does not become harmless just because no sensitive column is output.

### 5.3. Filter — reducing rows

Filtering rows does not by default lower sensitivity. Data of **a single specific customer** can still be Restricted; sometimes fewer rows make identification easier.

| Transformation | Example | Protection rule |
|---|---|---|
| Take only orders of one tenant | `WHERE tenant_id = ...` | Keep data label; verify tenant permissions |
| Take only pending orders | `WHERE status = 'PENDING'` | Do not downgrade just because result set is smaller |
| Output only permitted fields | `SELECT order_id, status` | Re-evaluate output and join/lookup capability |
| Fully exclude confidential content from result | Verified projection | May propose lower label after proper review |

### 5.4. JOIN — combining data

JOINs can escalate labels due to **re-linking identities** or inference:

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_total,
    o.placed_at
FROM commerce.customers AS c
JOIN commerce.orders AS o
  ON o.customer_id = c.customer_id;
~~~

If the initial transaction table only had customer IDs, the JOINed table containing real names plus spending history may require stronger protection. Policy must not merely take the max of each source; it must **examine combinatorial risks**.

### 5.5. UNION and merging sources

`UNION ALL` often gathers records from multiple sources. If sources have different tiers, the protection label for the entire result must be at least sufficient for **the most sensitive row**, unless the system manages row-level permissions and proves safe separation.

If sources have differing allowed purposes, merging does not create a valid shared purpose. Processing conditions and data scope transferred to the target set must be reviewed.

### 5.6. Aggregation and statistics

Aggregation can reduce identifiability if outputting appropriate statistics, yet **does not automatically make data anonymous**:

- Overly small groups may let someone infer an individual's information.
- Multiple near-identical queries can be subtracted to find individual values.
- Narrow areas or precise timestamps can link with public data.
- Metadata and join keys in intermediate tables may still contain confidential info.

A view may output month, broad region, order count, and total revenue; policy must check **small groups, differencing queries, and linkability** before downgrading.

### 5.7. Masking and redaction

Masking part of a phone number or removing confidential content can produce output needing fewer privileges, yet must evaluate:

- Are enough characters left to match a person?
- Can the recipient query repeatedly to deduce masked parts?
- Does original data remain in network responses, logs, caches, or export files?
- Does masking happen **before leaving the trust boundary** or only in the UI?

**UI masking does not downgrade backend payloads** if the backend already returned plaintext. Masked outputs and source data must be managed as separate assets.

### 5.8. Hashing, tokenization, encryption

| Transformation | Does sensitivity auto-drop? | Reason |
|---|---|---|
| TLS/encryption at rest | **Not automatically** | Decryption points and plaintext read rights exist |
| Unsalted/poorly designed email hash | **Not automatically** | Risk of guessing or dictionary matching |
| Tokenization with mapping table | **Not automatically** | Can look up original values; keys/tokens remain linkable |
| Pseudonymization | **Not automatically** | Data may still be re-identified under certain conditions |
| Verified field removal, assessed aggregation | **Reduction may be proposed** | Must prove what residual risks remain |
| Non-reproducing synthetic/mock data | **Can be assessed separately** | Must verify sources, generation method, and sample leakage |

### 5.9. Models/AI and derived data

When Confidential documents enter RAG, summarizers, or training pipelines, labels must be examined across **prompts, excerpts, embeddings, vector indexes, model outputs, logs, and artifacts**. An embedding lacking human-readable original sentences can still carry information about the source; do not treat it as Public just because it cannot be read directly.

A summary removing phone numbers may be less sensitive than the raw conversation, yet must be evaluated: does it mention names, order IDs, unique traits, or other linkable info? Outputs require verification for proper purpose and permissions before sharing.

## 6. Lineage model for label propagation

**Data lineage** describes where data comes from, which transformations it undergoes, and where it ends up. It is the foundation for computing labels, locating copies, and determining where deletion is required.

~~~mermaid
flowchart LR
    A[("Customers DB<br/>email: Restricted")] --> E["ETL projection<br/>drop unneeded columns"]
    B[("Orders DB<br/>customer_id: Confidential")] --> E
    E --> S[("Staging<br/>protect per source")]
    S --> R["Aggregate + check<br/>inference risks"]
    R --> W[("Revenue report<br/>label after review")]
    A --> C[("Backup<br/>Restricted")]
    A --> N["Notification event<br/>minimal fields"]
    N --> P["Email provider<br/>recipient review"]
    S -. "audit lineage" .-> L["Label registry<br/>policy + evidence"]
    W -. "review record" .-> L
~~~

Each edge should carry information:

- `flow_id`, `source_asset`, `destination_asset`, `transformation_id`.
- Lists of columns/data categories **used** and columns **output**.
- Purpose, recipients, owner, and record scope.
- Source classification, output classification, escalation/declassification rationale.
- Storage/processing location, creation timestamp, and policy version.
- Retention, deletion triggers, and verification status.

If an edge is missing (for example, uncatalogued data from an external source), the resulting label cannot be confirmed as complete.

### 6.1. Example flow metadata

~~~yaml
flow_id: orders-to-monthly-revenue
source_assets:
  - commerce.orders
  - commerce.customer_regions
transformation:
  id: monthly-revenue-aggregate
  kind: group_by_and_sum
  output_fields: [month, broad_region, order_count, revenue_total]
destination:
  asset_id: analytics.monthly_revenue
  location_ref: warehouse.reporting
  recipient_ref: finance-analytics
purpose: approved_financial_reporting
classification:
  source_levels: [confidential, restricted]
  output_provisional_level: confidential
  output_status: needs_inference_review
  basis: aggregated_without_direct_identifiers
constraints:
  output_schema_allowlist: required
  group_size_review: required
  recipient_access_review: required
  onward_transfer: approval_required
lifecycle:
  retention_ref: policies/monthly-revenue
lineage:
  source_contract_refs: [orders-v3, customer-regions-v2]
  policy_version: classification-policy-v3
  reviewed_by: null
~~~

This is a **descriptive template**, not a runtime configuration of a specific tool. The value `needs_inference_review` means it cannot be auto-downgraded to Internal/Public. Actual outputs and inference risks must be verified.

## 7. Label propagation algorithm in pipelines

A pipeline can handle three distinct steps:

1. **Collect:** retrieve labels and constraints from sources actually affecting the output.
2. **Transform:** apply transformation rules, assess output content and new risks.
3. **Decide:** compute provisional protection level, perform required reviews, enforce policy at destination.

Pseudocode:

~~~text
function propagateLabels(inputs, transform, destination, purpose):
    requireKnownAndAuthorizedSources(inputs, purpose)

    sourcePolicies = loadEffectivePolicies(inputs)
    provenance = buildColumnAndRecordLineage(inputs, transform)
    outputShape = inspectTransformSchema(transform)

    provisionalLevel = maxProtectionLevel(
        sourcePolicies.relevantTo(provenance)
    )

    categories = combineDataCategories(sourcePolicies, provenance)
    newRisks = analyzeJoinInferenceAndIdentifiability(
        transform, outputShape, categories
    )

    provisionalLevel = elevateIfNecessary(
        provisionalLevel, newRisks
    )

    if transform.claimsReducedSensitivity:
        requireVerifiedReductionEvidence(transform)
        requireAuthorizedDeclassificationDecision(
            transform, destination, purpose
        )
        finalLevel = approvedOutputLevel(transform)
    else:
        finalLevel = provisionalLevel

    requireRecipientAndPurposeAuthorization(
        destination, purpose, sourcePolicies, finalLevel
    )

    requireRetentionAndLocationReview(destination, sourcePolicies)

    saveLineageAndLabelDecision(
        inputs, destination, transform, finalLevel,
        purpose, provenance, evidence, policyVersion
    )

    enforceDestinationControls(destination, finalLevel)
    return finalLevel
~~~

This is a conceptual algorithm and does not guarantee full automation. `provisionalLevel` is a conservative starting tier; if input labels are missing or evidence is untrusted, a `needs_review` policy or higher protection is required—never assign `Public` by default.

### 7.1. Handling missing or conflicting labels

| Situation | Safe response |
|---|---|
| A source lacks a label | Mark `unknown/needs_review`; temporarily restrict sharing, ask owner to verify |
| Two sources assign different labels to the same object | Maintain sufficiently high protection while reconciling |
| Source says Confidential yet output detector finds secret | Escalate protection, flag discrepancy, review source label |
| Copy sent to target lacking label metadata support | Record label in trusted registry/manifest, enforce permissions at target |
| Pipeline fails to collect complete lineage | Flag lineage as unverified, restrict broad export |
| User requests label downgrade | Require transformation evidence, approval authority, rationale, and audit |
| Policy updates to a new version | Re-evaluate affected assets and flows on a planned scope |

## 8. Enforcing label propagation across system components

### 8.1. Databases and SQL

Labels can be stored in a data catalog, metadata tables, or per-field policies. **SQL `COMMENT` is only display metadata**; it does not enforce read rights.

Illustrative source definition:

~~~sql
-- Illustrative labels are governed outside this SQL statement.
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320),
    display_name VARCHAR(255)
);

COMMENT ON COLUMN customers.email
    IS 'classification=Restricted; category=personal_contact';
~~~

Actual protection requires controlling `GRANT`, roles, row-level security, view rights, encryption, and APIs. Do not grant the whole table to a party needing one column; dedicated views can be created while verifying read access on underlying tables.

Example view for tasks not needing email:

~~~sql
CREATE VIEW customer_order_refs AS
SELECT customer_id, display_name
FROM customers;
~~~

This view is not automatically classified Public: `customer_id` and `display_name` can still identify a person. Output labels must rely on actual accessibility and processing purposes.

### 8.2. ETL / batch

When a pipeline creates a new table, it should:

1. Retrieve source labels and policies.
2. Document source column → target column mapping.
3. Evaluate filter conditions, JOINs, groupings, transformation functions, and output fields.
4. Set labels before opening permissions to users or downstream jobs.
5. Record `lineage_version`, owner, origin point, and review evidence.
6. Clean up staging, temporary files, and test outputs according to each location's lifecycle.

**Never assume staging data is Internal** solely because staging serves technical pipelines. If staging holds unmasked emails and addresses, protect it according to actual content.

### 8.3. Events, queues, and message brokers

An event containing PII can carry label metadata in its **envelope/header**, yet labels must be enforced at consumers with registry synchronization:

~~~json
{
  "eventId": "evt-10027",
  "eventType": "order.shipment.created",
  "purpose": "order_delivery",
  "classification": "restricted",
  "schemaVersion": 3,
  "payload": {
    "orderRef": "ORD-1042",
    "recipientContactRef": "contact-opaque-42"
  }
}
~~~

The ID `recipientContactRef` can be traced back to customer info: risks and lookup rights must still be assessed. A producer-attached `classification` field must not be treated by consumers as **independent attestation** if the producer is untrusted; schema contracts, service identity, permission checks, and trusted policy sources are required.

Consumers must handle payload labels even when headers are lost through bridges, retries, or dead-letter queues. DLQs may retain data longer than main queues and hold the same Restricted data.

### 8.4. Files, object storage, and exports

Label metadata can live in object tags, document properties, or a controlled **manifest/sidecar**. However:

- Downloading CSVs, converting formats, or compressing files can **strip label metadata**.
- Renaming files or moving buckets does not change sensitivity.
- If the destination lacks label support, policy enforcement is required at the exporting system, with a registry tracking destination, content, protection level, and retention.
- Files may hold multiple datasets; evaluate sensitivity of **all actual contents**.
- Download links must restrict recipients, duration, and permissions; avoid uncontrolled public sharing URLs.

### 8.5. APIs and microservices

Do not send whole entities expecting the receiver to drop sensitive columns. Design DTOs/schemas by purpose, filtering fields and records before serialization:

~~~text
function sendDeliveryEvent(actor, orderId, carrier):
    requireShipmentPermission(actor, orderId)
    requireApprovedRecipient(carrier, purpose="order_delivery")

    order = loadAuthorizedOrder(orderId, actor)
    payload = projectFieldsNeededForShipment(order)

    labels = deriveLabelsFromPayloadAndSource(payload)
    requireOutboundPolicy(carrier, labels, purpose="order_delivery")

    publishWithTrustedMetadata(carrier, payload, labels)
    auditWithoutPlaintext(actor, orderId, carrier, labels)
~~~

If an app only masks content in the UI while the API still returns emails, the Restricted label still applies to the API response. Likewise, being "logged in" does not grant permission to view every tenant's data.

### 8.6. SaaS and external partners

For receivers not sharing the same labeling system, what matters is **preserving protection obligations** via data contracts, sharing terms, real access controls, and evidence:

- Permitted data categories and fields.
- Purpose and scope of use.
- Access rights, encryption, masking, and onward transfer restrictions.
- Storage/processing regions and subprocessors within review scope.
- Retention/deletion policies and processing confirmations.
- Mechanisms for reporting flow changes or incidents.

A SaaS platform marking all imported files "internal" **does not mean** Confidential data was validly downgraded. The source registry must record labels, recipients, and applied policies.

## 9. Propagating purpose, recipient, and retention constraints

Enforcing `Confidential` properly is still insufficient if data is used for a new, unassessed purpose. For example, data collected for **order fulfillment** cannot automatically be used for **personalized advertising**.

A metadata-level policy sample:

~~~yaml
asset_id: commerce.orders
classification:
  level: confidential
  categories: [transaction_data, indirect_identifier]
governance:
  owner: order-data-owner
  permitted_purposes: [order_fulfillment, approved_financial_reporting]
  approved_recipients: [order-service, finance-reporting-service]
  purpose_change_review: required
lineage:
  parent_assets: [commerce.order_events]
  transforms: [validated_ingestion]
lifecycle:
  retention_ref: policies/order-retention
  deletion_propagation: required
controls:
  tenant_scope_enforcement: required
  schema_allowlist: required
  encryption_in_transit: required
  logging: metadata_only
~~~

When transforming this data into a new dataset:

- **Sensitivity level** must be inherited or re-evaluated based on actual information.
- **Target purpose** must fall within reviewed scope; do not grant new rights just because outputs use the same fields.
- **Recipients** must be approved per purpose, including internal services or new vendors.
- **Retention** must be set by the output dataset and applicable obligations; do not add durations together to keep data longer.
- **Deletion** must propagate to copies and derived products when valid deletion conditions occur.
- **Location** must be checked if moving regions/accounts/clouds or transferring to partners.

A single `max(level)` expression cannot resolve these rules. Store them as **separate policy attributes** with approval steps when they conflict.

## 10. Controlled declassification and label changes

**Declassification** is the decision to lower protection after evaluating evidence that output content has lower sensitivity under policy. **Reclassification** is re-evaluating a label because data, context, recipients, regulations, or risks changed; it may escalate or downgrade.

### 10.1. Downgrade proposal workflow

1. Identify output asset, owner, and intended purpose.
2. Trace source lineage and transformations creating the output.
3. Prove which sensitive fields/links were removed or transformed.
4. Assess small groups, join keys, inference from external sources, remaining permissions, and metadata.
5. Check obligations by purpose, recipient, and agreements.
6. Authorized role approves the new label and applicability scope.
7. Record policy version, approver, evidence, and effective timestamp.
8. Verify enforcement in data stores and export flows before relaxing protections.
9. Periodically re-evaluate if content or context changes.

Examples:

| Output | Auto-downgrade allowed? | Handling direction |
|---|---|---|
| Encrypted CSV with emails and addresses | No | Keep Restricted, control readers and keys |
| Table with only matchable email hashes | No | Assess linkability, purpose, and keys |
| Total revenue report for very small regions | No | Inference risk, requires broader aggregation |
| Aggregated report with thresholds and verified re-ID checks | Can be considered | Review and record evidence, do not default to Public |
| Contract document validly approved for publication | Can be considered | Verify no unpublished sections/confidential terms remain |

### 10.2. Escalation must address already-propagated data

If `customer_ref` is discovered to be a traceable identifier previously marked Internal, identify **where the field was sent** in warehouses, logs, exports, and vendors. Do not just fix the source label and assume all copies are protected. Permissions may need revocation, excess copies cleaned up, data contracts updated, and incidents assessed depending on facts.

## 11. Synchronizing labels on changes and incidents

Events that should trigger re-propagation:

- Schema adds or alters columns (especially `SELECT *` in ETL).
- Changes in JOIN/aggregation definitions or results.
- Adding recipients, data sources, purposes, or vendors.
- Moving data to a new region, cloud account, test, or storage location.
- Creating bulk exports, snapshots, backups, or restores.
- Feeding data into vector indexes, model pipelines, or new logs.
- Discovering PII/secrets previously labeled too low.
- Deleting, rectifying, or fulfilling processing-restriction requests.
- Changes in classification policies or protection requirements.

### 11.1. Label versioning

A system can store:

~~~yaml
asset_id: analytics.customer_segments
classification:
  level: restricted
  status: confirmed
  policy_version: classification-policy-v4
  label_version: 7
decision:
  reason: joinable_customer_segments
  owner: analytics-data-owner
  reviewed_at: 2026-11-30
lineage:
  parent_assets:
    - commerce.customers
    - commerce.orders
  transform_version: segmentation-pipeline-v6
revalidation:
  triggers: [source_label_change, schema_change, purpose_change, recipient_change]
~~~

Versioning does not replace audit logs; it enables answering: *at which time did this table carry which label, under which rule, and which copies remain from prior versions?*

### 11.2. Reconciliation and detecting label drift

Periodically reconcile:

- Actual schemas against the data catalog.
- Source column labels against warehouse classification results.
- Declared data lineage against running jobs/connectors.
- Topics/queues, buckets, exports, and partner destinations against inventory.
- Label metadata against ACL/RBAC permissions and encryption configs.
- Retention policies against actual object, DLQ, and backup lifecycles.

If Restricted data exists in a place marked only Internal, that is **classification drift** requiring remediation—not merely a documentation fix.

## 12. Testing label propagation

| Test case | Input | Expectation |
|---|---|---|
| Exact table copy | Restricted dataset → staging | Destination preserves minimum label and permissions |
| Export non-sensitive columns only | Projection from mixed table | Output evaluated by actual fields, not auto-Public |
| Identifiable JOIN | Customer ID + name table | May escalate label due to combined risk |
| UNION mixed-tier sources | Internal + Confidential | Result protected at least to Confidential, unless verified partitioning |
| Small-group aggregation | Revenue report with single-customer group | Do not auto-downgrade when inferable |
| Email hashing | Email → hash for joining | Do not treat hash as automatically anonymous |
| Source schema change | Add `email` to record | Data contract blocks exporting new column outside allowlist |
| Consumer drops label header | Restricted event over bridge | Do not default to Public; registry/contract and policy still enforce |
| Warehouse file export | Downloaded CSV | Record label/manifest and control recipients, download rights |
| Backup/restore | Database with Restricted fields | Restore labels and permission policies; handle deleted data |
| AI generates summary | Restricted thread → summary | Classify output, do not auto-propagate raw transcript |
| Cross-tenant user | Read Confidential dataset | Deny via row/tenant authorization |
| New purpose | Marketing data from transaction data | Trigger review, do not open flow by default |
| Downgrade without evidence | Admin manually changes Restricted → Internal | Deny or route to approval |
| New policy | Classification policy version changes | Identify assets/flows needing re-evaluation |

### 12.1. Testing metadata and enforcement separately

Both types of verification are needed:

1. **Metadata test:** does the output carry accurate labels, provenance, policy version, owner, and constraint scope?
2. **Enforcement test:** are unauthorized users genuinely blocked at DB, API, view, file, or receiving systems?

A pipeline may record flawless labels while the warehouse still permits `SELECT *` for unauthorized users. Conversely, good access control is hard to sustain if data moves to SaaS without lineage and deletion terms.

## 13. Practical scenario: propagating labels through a data pipeline

An order processing platform has three sources:

~~~text
customers(
    customer_id, full_name, email, phone, home_city
)

orders(
    order_id, customer_id, order_total, placed_at,
    delivery_address, status
)

product_catalog(
    product_id, display_name, published_price
)
~~~

Example policy:

| Field | Source label |
|---|---|
| `product_catalog.display_name`, `published_price` | Public (published) |
| `orders.order_id`, `customer_id`, `order_total`, `status` | Confidential |
| `customers.full_name`, `email`, `phone`, `orders.delivery_address` | Restricted |
| `customers.home_city` | Confidential in customer profile context |

The data team builds branches:

**Branch A — Delivery:** creates an event with `order_id`, `full_name`, `phone`, `delivery_address` and sends it to the carrier.

**Branch B — BI:** takes `order_total`, `placed_at`, `home_city` to calculate monthly/city revenue totals. Some cities have very few orders.

**Branch C — Customer support:** creates a view with `order_id`, `status`, `email`, and masks email in the UI.

**Branch D — AI:** feeds ticket transcripts and order IDs into a chatbot to suggest replies; the system logs prompts and responses.

**Branch E — Backup and testing:** snapshots the primary DB, then clones a copy to QA for ETL testing.

### Tasks

1. Draw lineage for the five branches and identify contributing source columns in outputs.
2. Assign provisional labels for the event, BI report, support view, AI prompt/output, backup, and QA.
3. Explain when **max-level** is sufficient and when **linkability/inference** must also be assessed.
4. Propose **three minimization changes** to reduce data flowing through the pipeline.
5. Design label + purpose + retention metadata for one branch.
6. Identify two scenarios eligible for downgrade proposals and the evidence to verify.
7. Propose tests to detect **label loss on schema change, export, or restore**.
8. Outline a workflow to delete a customer profile at the source and handle copies at targets per policy.

### Reference solution guide

| Branch | Label/output assessment | Key controls |
|---|---|---|
| A | Event contains name, phone, and address; protect as Restricted per sample policy | Only necessary delivery fields, approved carrier, access control, and retention |
| B | Report may drop direct identifiers yet small groups increase inference risk | Aggregate to sufficiently broad regions, small-group check, protect staging |
| C | View contains plaintext Restricted email; UI masking does not downgrade view/API | Projection and masking before API, order/tenant authorization |
| D | Transcript and prompt may have Restricted data; output must be reclassified | Minimize context, control provider and output, do not log plaintext |
| E | Snapshot/clone keeps source info, do not auto-downgrade in QA | Backup policy, restrict rights, prefer mock/synthetic data |

Three possible improvements: **remove email from the view if only order status is needed; export only statistics across sufficiently broad regions instead of individual data; use synthetic data for QA and avoid logging raw prompts**.

If Branch B creates a table with only aggregate counts, a downgrade may be proposed after verifying small groups, linkability, purpose, and recipients. If Branch C builds an API genuinely **free of emails and protectable identifiers**, output still needs assessment before downgrading. Conversely, hashing emails or encrypting files is not enough to auto-downgrade.

**Passing criteria:** submissions clearly show *which data goes where, how labels arise, where review is needed, and how permissions/retention are enforced*. Simply writing "everything takes the highest label" is insufficient because it ignores minimization, derived data, and purpose.

## 14. Common mistakes

| Mistake | Why dangerous | Remedy |
|---|---|---|
| Labeling only source tables | Copies and reports lose protection | Integrate labels into lineage and output registration |
| Copying ciphertext then downgrading | Decryption points and key permissions exist | Keep label by content, manage keys/ACLs |
| Defaulting staging/test to Internal | Source data may be Restricted | Inherit labels and restrict permissions in all environments |
| Taking only max label while ignoring JOIN risks | Results may be more sensitive than individual sources | Assess context, inference, and identifiability |
| Assuming aggregation is always anonymous | Small groups or differencing queries leak | Check disclosure and combined queries |
| Downgrading after dropping one column | Other columns or predicates still reveal info | Assess entire output and lineage |
| Storing labels without enforcing access | Unauthorized users still read data | Test enforcement in DB, API, export, and SaaS |
| Consumers trusting self-declared headers | Untrusted producer or dropped metadata | Authenticate source, schema contracts, registry |
| Merging purposes of two sources | Expands processing out of scope | Purpose change review and per-flow permissions |
| Picking longest retention on JOIN | Retains data long without basis | Lifecycle review by obligations and purpose |
| Not recording onward recipients | Data map misses copies | Recipient register, onward transfer, deletion confirmation |
| Ignoring logs/vector indexes/backups | Sensitive data lives elsewhere | Label and control all copies |
| Not handling escalated labels | Old copies still have overly broad rights | Reconciliation, revoke access, investigate if needed |
| Using low confidence as Public | Increases exposure of unrecognized data | `unknown/needs_review` and conservative controls |

## 15. Label propagation design checklist

- [ ] Consistent classification system and protection tier definitions with accountable owners.
- [ ] Labels at asset, dataset, column/row, or object level as required by risk.
- [ ] Metadata for purpose, recipient, retention, source, and policy version.
- [ ] Copies, replicas, snapshots, backups, and exports retain matching protection policies.
- [ ] Projections, filters, JOINs, UNIONs, and aggregations handled per output semantics.
- [ ] Re-identification, inference, small groups, and derived data assessed.
- [ ] Hashing, tokenization, and encryption do not automatically lower labels.
- [ ] Downgrades have approvers, rationale, and evidence, not just metadata string edits.
- [ ] Undetermined labels carry `unknown/needs_review` state, never defaulting to Public.
- [ ] Pipelines record source → transform → target lineage and participating fields.
- [ ] Label metadata is not lost over event bridges, exports, format conversions, or restores.
- [ ] Access control and masking enforced at DB/API/ETL/recipient, not just displaying labels.
- [ ] Data contracts/schema allowlists prevent new columns from auto-exporting via `SELECT *`.
- [ ] Purpose, recipients, and retention checked independently of classification tier.
- [ ] Labels cover logs, caches, queues, DLQs, indexes, AI, QA, backups, and third parties.
- [ ] Changes in schema, purpose, recipients, or data sources trigger label re-evaluation.
- [ ] On data deletion, copies and derived products are handled or tracked per policy.
- [ ] Metadata and enforcement tests exist alongside classification drift detection.

**Key takeaway:** *Label propagation* ensures labels and protection obligations **travel with data rather than stopping at the source system**. The max-level rule provides an initial protection baseline when combining data, yet results may require **escalation due to JOIN/inference** or **declassification after verified transformation and review**. Meaningful label propagation requires linking it with lineage, purpose, recipients, retention, and real controls everywhere data is used.
