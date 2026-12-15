# Field-level labeling: Labeling and enforcing policies at the data field level

## Learning objectives

After this lesson, learners can:

1. Explain **field-level data labeling** and distinguish labels of a **field**, **dataset/table**, **record**, and **payload**.
2. Design a label set describing **data type, sensitivity, purpose, necessity, source, owner, recipients, and retention** without lumping everything into one vague label.
3. Apply labels to database columns, DTO properties, nested JSON paths, events, files, forms, and derived fields.
4. Build workflows to detect, label, verify, approve, update, and track **data lineage** from source to output.
5. Translate labels into technical controls for **field projection, authorization, masking/redaction, API contracts, sharing, logging, retention, and deletion**.
6. Evaluate cases where labels alone cannot decide protection: per-record sensitive values, combined data, embedded secrets, and schema changes.
7. Write tests ensuring sensitive data does not appear outside approved purposes or permission scopes.

> **Core principle:** Labels placed on data fields help answer **what this field is and how it must be treated**. Yet labels **do not protect data by themselves**: systems must use labels to **restrict collection, access, display, transmission, storage, and deletion**.

This lesson belongs to the **Label** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The learning scope connects data classification and minimization with inventory, sensitivity tiers, processing purposes, masking, sharing limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

## 1. What is field-level labeling?

A **field** is a meaningful unit of data within a structure: a table column, object attribute, event element, form field, API parameter, or element in a structured document. Field-level labeling attaches metadata to **field identifiers** to describe and control how systems may use values stored in that field.

For example, an orders table contains:

| Field | Data category | Expected sensitivity | Commonly related purpose |
|---|---|---|---|
| order_id | ORDER_REFERENCE | INTERNAL, depending on lookup capability | Order reconciliation |
| product_category | PRODUCT_CATEGORY | INTERNAL or other tier per data | Order handling and reporting |
| customer_email | PERSONAL_CONTACT | CONFIDENTIAL in illustrative policy | Permitted order confirmation/contact |
| shipping_address | PERSONAL_LOCATION | CONFIDENTIAL or higher per context | Home delivery |
| payment_reference | TRANSACTION_REFERENCE | Depends on query/fraud risk | Payment reconciliation |
| access_token | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE in example taxonomy | Should not reside in orders table if unneeded |
| support_note | FREE_TEXT_POTENTIALLY_SENSITIVE | Requires content and purpose assessment | Handling support requests |

If a single **CONFIDENTIAL** label is attached to the whole table, the system can hardly express that **BI only needs `product_category` and order counts**, while the delivery partner only needs **`shipping_address`** for assigned orders.

Conversely, if granular field labels are attached while the application still executes **`SELECT *`** or serializes entire objects, the protective benefit remains very limited.

### 1.1. Field labels, schemas, and values differ

A label can describe:

- **Expected category of the field**, e.g., `customer_email` is contact information.
- **Default sensitivity**, e.g., default CONFIDENTIAL.
- **Handling policy**, e.g., must be masked for general support roles.
- **Permitted purposes**, e.g., transactions or order notifications.
- **Verification status**, e.g., APPROVED or NEEDS_REVIEW.

However, **actual values** are sometimes more sensitive than the column's expected label. A **`support_note`** field may contain addresses, login secrets, or sensitive personal circumstances typed by users. Therefore, combine **field-level labels**, content inspection, and per-record safety rules where appropriate.

### 1.2. Not every label carries the same kind of meaning

| Attribute | Question answered | Example |
|---|---|---|
| **data_category** | What type of information is this? | PERSONAL_CONTACT |
| **sensitivity** | If mishandled, what protection level is needed? | CONFIDENTIAL |
| **purpose_id** | For which purpose is this field used? | ORDER_NOTIFICATION |
| **necessity** | Is the field needed for this purpose? | CONDITIONAL |
| **operation** | What can be done with the field? | READ_FOR_ASSIGNED_ORDER |
| **recipient_scope** | Which systems/recipients may receive it? | APPROVED_DELIVERY_PARTNER |
| **retention_policy_id** | Under which policy is the data retained? | RET_ORDER_CONTACT_V1 |
| **lineage** | Where did the field originate and transform from? | sales.orders.customer_email |
| **review_state** | Is the label approved and still valid? | APPROVED |

**Classification** and **labeling** are not synonymous: classification is the process of **deciding protection levels based on risk**, whereas labeling is **recording/representing that decision and related metadata** so people and systems can use it.

## 2. When are field-level labels needed instead of table-level?

### 2.1. Multiple sensitivity tiers in one table

A single table can hold order IDs, customer-visible statuses, addresses, contact numbers, and internal notes. Each field has different impact when displayed or forwarded.

Table-level labels show **where overall storage protection is needed**, while field-level labels enable **least privilege** and **field-level minimization**.

### 2.2. Different purposes and recipients

The same order data may serve:

- **Delivery:** order ID, delivery location, contact channel when needed.
- **Payment:** appropriate payment reference and payment status.
- **Support:** details related to the assigned ticket and order.
- **Operational reporting:** region, date, and aggregated counts.
- **Debugging:** error codes, trace IDs, and required technical metadata.

You cannot take **every field of the orders table** and share it across all purposes by default simply because they sit in the same domain.

### 2.3. Conditional control rules

A field may be:

- **REQUIRED** for a business case.
- **CONDITIONAL** when a user selects a specific feature.
- **NOT_NECESSARY** for reporting.
- **RESTRICTED** when a role requests plaintext view.
- **REDACTED** when showing only summaries.

Thus, labels must combine with **purpose, actor, operation, and context** instead of a simple **`sensitive=true`** flag.

### 2.4. Tracking derived data

The field **`shipping_address`** may be transformed into **`delivery_zone`**, then grouped into **`weekly_order_count`**. Derived sets may be evaluated at a different level than sources, yet **lineage** must remain to show where original data was used and what needs re-review when policies change.

## 3. Defining the labeling unit: field, path, column, or element?

A system may represent the same kind of data in several ways.

| Data form | Labeling identifier | Example |
|---|---|---|
| **SQL column** | database.schema.table.column | commerce.orders.shipping_address |
| **API request** | endpoint + request schema + field path | POST /orders → body.customer.email |
| **API response** | response schema + field path | OrderDetailResponse.customer.contact |
| **Nested JSON** | JSON path/schema path | customer.address.street |
| **Array of objects** | path to structured element | orders[].shipping.contact_phone |
| **Event** | topic/event type + schema version + field | OrderCreated.v2.customer_id |
| **CSV file** | dataset ID + column name | export.orders.csv.email |
| **Object/document** | asset ID + extracted field | document.customer_address |
| **Derived set** | dataset.table.field + lineage | analytics.daily_order_stats.region_code |

### 3.1. Prefer stable identifiers over display names

Names **`phone`**, **`mobile`**, **`contactNumber`** may belong to the same category across different systems. An identifier must be specific enough to avoid confusing two fields with the same name.

For example:

- **asset_id:** order_service.orders.shipping_phone
- **schema_version:** v3
- **field_path:** recipient.contact.phone
- **canonical_category:** PERSONAL_CONTACT

A path changing after refactoring does not necessarily alter business meaning. Maintain links between **logical field IDs** and **physical paths** to track renames, field splits, or database migrations.

### 3.2. Nested JSON and arrays

Synthetic JSON example:

~~~json
{
  "order_id": "DEMO_ORDER",
  "recipient": {
    "name": "Test recipient",
    "contact": {
      "phone": "DEMO_PHONE"
    },
    "address": {
      "street": "DEMO_STREET",
      "area": "DEMO_AREA"
    }
  },
  "items": [
    {
      "product_group": "DEMO_GROUP",
      "quantity": 2
    }
  ]
}
~~~

If you only attach **`recipient=PERSONAL_DATA`**, the system may not know **`recipient.contact.phone`** requires masking while **`recipient.address.area`** can be used for statistics. Labels can be attached to child paths with **inheritance rules** defined from parent objects.

For arrays, labels normally describe **each element's schema**, rather than manually labeling indices 0, 1, 2. When real data has per-element exceptions, supplemental record/content-level mechanisms are needed.

### 3.3. Do unstructured data have "fields"?

Free-text notes, PDFs, or images do not always have explicit schemas. You can:

- Label the **entire asset** by content and source.
- Extract verified structured components.
- Label extracted fields or regions/spans where tools support it.
- Maintain links to the **source text/file** and assess risk of the remainder.
- Never assume un-extracted content is non-sensitive data.

For free-text **`support_note`**, input limits, redaction, and content checks may be required rather than trusting a schema label alone.

## 4. Designing a field-level label taxonomy

A sound labeling system needs **few clearly defined categories** with supplemental rules, rather than hundreds of overlapping labels.

### 4.1. Data category labels

Example taxonomy may include:

| Category | Meaning | Field example |
|---|---|---|
| **PERSONAL_IDENTITY** | Personally identifying information | full_name, identity_reference |
| **PERSONAL_CONTACT** | Contact channels | email, phone |
| **PERSONAL_LOCATION** | Place/location linkable to an individual | shipping_address, device_location |
| **FINANCIAL_TRANSACTION** | Financial transactions | payment_reference, transaction_status |
| **AUTHENTICATION_SECRET** | Credentials or auth secrets | api_key, refresh_token |
| **HEALTH_INFORMATION** | Health-related information | medical_note if present |
| **BEHAVIORAL_EVENT** | Interaction/behavioral signals | device_event, browsing_event |
| **FREE_TEXT** | Open-content text | support_note |
| **BUSINESS_OPERATIONAL** | Business operational info | order_status, shipment_state |
| **AGGREGATED_METRIC** | Aggregated metric | order_count_by_week |

One field may hold **multiple categories**—for instance, **`support_note`** can carry **`FREE_TEXT`** plus a **`POTENTIALLY_PERSONAL`** flag. The organization must define relationships among labels, tiers, and how multiple categories are handled.

### 4.2. Sensitivity labels

Illustrative four internal tiers:

| Tier | Illustrative protection objective |
|---|---|
| **PUBLIC** | Approved for public release |
| **INTERNAL** | Internal scope only on a need basis |
| **CONFIDENTIAL** | Unauthorized access or misuse may cause significant harm |
| **HIGHLY_SENSITIVE** | Risk of particularly severe harm or high restriction requirements |

These tier names **are not a unified legal classification system**. Where laws or contracts stipulate data types and extra safeguards, manage those requirements separately or map them under control—do not assume `HIGHLY_SENSITIVE` alone fulfills every obligation.

### 4.3. Purpose and necessity labels

One field can have multiple rules:

| Field | Purpose | Necessity | Reason |
|---|---|---|---|
| shipping_address | PHYSICAL_DELIVERY | CONDITIONAL | Needed for home delivery |
| shipping_address | ORDER_ANALYTICS | NOT_NECESSARY_AT_OUTPUT | Reporting only needs derived region |
| customer_email | ORDER_NOTIFICATION | CONDITIONAL | Needed when email notification selected |
| customer_email | OPERATIONS_REPORT | NOT_NECESSARY | Not needed for order statistics |
| product_category | OPERATIONS_REPORT | REQUIRED | Used to group products in aggregates |
| support_note | INCIDENT_DIAGNOSTICS | NOT_NECESSARY | Logs only need technical traces |

Necessity **should not be a single global flag attached to a field across all contexts**. It must be evaluated by **purpose, operation, recipient, condition, and output granularity**.

### 4.4. Lifecycle and accountability labels

Other important metadata:

- **data_owner**, **system_owner**, **steward**: who oversees decisions?
- **source_asset**, **lineage**: where does data originate?
- **retention_policy_id**: under which rule is it retained/deleted?
- **residency/transfer constraints** where applicable: control processing/sharing locations.
- **quality_state**: inferred, pending review, or approved label?
- **policy_version**, **effective_at**, **review_due**: is the decision still valid?
- **handling_policy_id**: which rule does the system use for enforcement?

Never place real customer emails/addresses or secret values into label names, tickets, or approval metadata.

## 5. Managing inheritance and override rules

### 5.1. From dataset down to field

Suppose dataset **`orders`** is assessed to contain CONFIDENTIAL data. The system can apply corresponding **data-store protections**, while individual fields carry distinct labels to govern projection.

An unclassified field **should not default to PUBLIC** simply because it lacks a label. Use an **`UNCLASSIFIED/NEEDS_REVIEW`** state and safe default policies.

### 5.2. From field up to payload

An event containing three INTERNAL fields and one HIGHLY_SENSITIVE field needs a policy matching **the most sensitive accessible content in the payload**, unless verified isolation boundaries exist.

A payload's label can be derived from its fields, yet keep the **field list** as well so you know which fields to strip when a recipient needs lower-tier data only.

### 5.3. Downgrades and transformations

Certain transformations reduce risk, for example:

- Deriving **delivery zone** from detailed addresses.
- Creating **weekly order counts** from individual orders.
- Replacing credentials with **secret references**.
- Dropping emails from reporting datasets.

However, **masking, hashing, encryption, or aggregation do not automatically justify downgrading**. Re-identifiability, auxiliary data, decryption rights, and recipient purpose must be evaluated.

### 5.4. Label conflicts

Example:

- Catalog lists **`shipping_address=CONFIDENTIAL`**.
- API schema lists **`shipping_address=PUBLIC`**.
- DLP detects many records containing personal addresses.
- A pipeline already exported the field to a public environment.

Do not arbitrarily pick "last write wins." Instead:

1. Mark **`CONFLICT/NEEDS_REVIEW`**.
2. Apply safe interim handling per policy.
3. Verify label origin, content, purpose, and approvers.
4. Fix metadata and enforcement paths.
5. Inspect already-shared data and copies if mishandling was possible.

## 6. Field-labeling workflow from inventory to approval

~~~mermaid
flowchart TD
    A["Discover assets and schemas"] --> B["Create field ID, path, and owner"]
    B --> C["Detect category and expected sensitivity"]
    C --> D["Link purpose, necessity, recipient, lineage"]
    D --> E{"Sufficient verification evidence?"}
    E -- "Not yet" --> R["NEEDS_REVIEW: restrict to safe handling"]
    R --> C
    E -- "Yes" --> F["Data owner approves label and rules"]
    F --> G["Store policy version and evidence source"]
    G --> H["Enforce controls at API, DB, ETL, event, log"]
    H --> I["Test allow/deny, masking, retention"]
    I --> J{"Schema, purpose, or recipient changed?"}
    J -- "Yes" --> B
    J -- "No" --> K["Monitor and periodically review by risk"]
    K --> J
~~~

### Step 1 — Inventory where fields live

Inputs can include:

- Database schemas and data catalogs.
- API contracts, request/response DTOs, OpenAPI.
- Event schemas and consumer data contracts.
- CSV/JSON/Parquet files and object storage.
- Log indexes, trace attributes, and metric dimensions.
- Test data, backups, warehouses, and exports.
- Fields generated by ETL/analytics jobs or AI.

Do not inspect only transactional databases: the same field can flow into **logs, queues, BI, or partners**, where labels and policies risk being lost.

### Step 2 — Detect category and sensitivity

Combine:

- Field names and business descriptions.
- Data dictionaries, schemas, and API contracts.
- Controlled sample data scanning.
- Structural pattern rules such as email, token, or ID.
- Owner interviews and inspecting how fields are used.
- Security, privacy, and applicable-obligation assessment results.

**Field names are signals, not conclusions.** An **`id`** column may be an internal key, personal identifier, or record-lookup key. A **`notes`** field can hold sensitive data unpredictable from the schema.

### Step 3 — Attach purpose and check necessity

Ask for each field:

1. Which business outcome does the field serve?
2. Is the processing purpose approved and still active?
3. If the field is omitted, which business capability fails?
4. Can an aggregate result or reference ID replace plaintext?
5. Is the field needed only under specific conditions?
6. Which systems read, edit, forward, or export it?
7. When is the field no longer needed for that purpose?

If a purpose does not need the field, record **`NOT_NECESSARY`** and design not to collect/transmit it—**do not merely attach an extra CONFIDENTIAL label**.

### Step 4 — Data owner confirmation

Owners must know which evidence and risks support the label. Distinguish:

- **DISCOVERED:** field discovered.
- **INFERRED:** system-predicted label.
- **NEEDS_REVIEW:** missing or conflicting evidence.
- **APPROVED:** approved per policy.
- **RETIRED:** field no longer used; handle copies and lineage.

Automated labels can set **interim limits**, yet INFERRED values should never be assumed to be approved legal or business decisions.

### Step 5 — Enforce and test

Verify whether the system actually:

- Blocks unauthorized recipients.
- Returns only fields required for the request.
- Masks fields in views for restricted roles.
- Keeps plaintext out of logs, errors, events, or exports.
- Updates labels and policies for derived datasets.
- Executes retention and deletion per corresponding policy.

## 7. Field-level metadata template

**Illustrative** YAML example, not a mandatory metadata standard:

~~~yaml
field_id: commerce.order.shipping_address
physical_locations:
  - system: order_service
    asset: orders
    field_path: recipient.address
data_category:
  - PERSONAL_LOCATION
sensitivity:
  level: CONFIDENTIAL
  decision_state: APPROVED
  reason_code: IDENTIFIABLE_DELIVERY_LOCATION
owner:
  data_owner: order_data_owner
  system_owner: order_platform_team
source:
  collection_point: CHECKOUT
  supplied_by: CUSTOMER
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    allowed_operations:
      - READ_FOR_ASSIGNED_ORDER
      - UPDATE_BEFORE_DISPATCH
    allowed_recipients:
      - fulfillment_service
      - assigned_delivery_partner
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_ONLY
    allowed_operations:
      - DERIVE_DELIVERY_ZONE_IN_CONTROLLED_BOUNDARY
    allowed_recipients:
      - approved_aggregation_service
    disallowed_outputs:
      - RAW_SHIPPING_ADDRESS
handling_policy_id: ADDRESS_HANDLING_V1
retention_policy_id: ORDER_ADDRESS_RETENTION_V1
review:
  state: APPROVED
  policy_version: "1.0"
  evidence_reference: DATA_REVIEW_EXAMPLE_001
  triggers:
    - NEW_FIELD_USE
    - NEW_RECIPIENT
    - SCHEMA_CHANGE
    - PURPOSE_CHANGE
    - RETENTION_CHANGE
~~~

**This is a design example**, not confirmation that a purpose, legal condition, recipient, or retention policy is approved in a real system. IDs and states must link to actual records.

### 7.1. Why separate category, sensitivity, and purpose?

Suppose email is **`PERSONAL_CONTACT`**, tier **`CONFIDENTIAL`**. An organization may allow using email to send order confirmations yet **forbid** exporting it to aggregate analytics. Checking only CONFIDENTIAL cannot tell **which use is valid**.

Labels used for protection must be evaluated alongside:

**(field, purpose, operation, actor, recipient, record scope, environment, time)**.

### 7.2. Do not put personal values into policy metadata

Metadata should contain **field and rule identifiers**, e.g., **`contact_email`** or **`PERSONAL_CONTACT`**. Never write customer emails into labels "for easier management." Metadata can replicate to catalogs, docs, and search tools, so metadata itself must be governed.

## 8. Labeling in databases and data catalogs

Some systems support column-level tags or policies, some require external catalogs, and others allow only comments or custom metadata. **Enforcement capability depends on the specific technology**—never assume every database dynamically enforces permissions from labels.

### 8.1. Sample data table

~~~sql
-- Example schema, containing no real personal data.
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    product_group VARCHAR(80) NOT NULL,
    customer_email VARCHAR(254),
    shipping_address TEXT,
    order_status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

In the catalog, a mapping can be built:

| Column | data_category | sensitivity | Primary purpose | Handling |
|---|---|---|---|---|
| orders.order_id | ORDER_REFERENCE | INTERNAL | ORDER_FULFILLMENT | Only in-scope orders |
| orders.product_group | BUSINESS_OPERATIONAL | INTERNAL | ORDER_REPORTING | Can be aggregated |
| orders.customer_email | PERSONAL_CONTACT | CONFIDENTIAL | ORDER_NOTIFICATION | Masking, export limits |
| orders.shipping_address | PERSONAL_LOCATION | CONFIDENTIAL | PHYSICAL_DELIVERY | Assigned delivery partner only |
| orders.order_status | BUSINESS_OPERATIONAL | INTERNAL | ORDER_FULFILLMENT | Task-based access |
| orders.created_at | EVENT_TIMESTAMP | Contextual | ORDER_OPERATIONS | Do not automatically use for behavioral tracking |

The tiers above are **educational assumptions**. Real situations may yield different classifications.

### 8.2. Labels and permissions in SQL differ

**Tags/column comments** indicate what data is; they are **not** authorization statements. For enforcement, systems can use:

- Field-restricting views.
- Column-level privileges if supported by the DB.
- Row-level security or record filtering in the access layer.
- Data masking policies if supported and properly configured.
- Service-layer projections before returning data.
- External policy engines combining catalog with IAM.

Check **direct SQL, ORMs, BI, exports, and service accounts** so no path bypasses UI masking.

### 8.3. Example view for reporting only

~~~sql
-- Illustrative. Role permissions must be configured separately.
CREATE VIEW order_reporting_view AS
SELECT
    product_group,
    CAST(created_at AS DATE) AS order_day,
    COUNT(*) AS order_count
FROM orders
GROUP BY product_group, CAST(created_at AS DATE);
~~~

This view omits **`customer_email`** and **`shipping_address`** because the output only needs order counts by group/day. If reporting needs regional breakdown, **derive regions inside an authorized boundary** and feed assessed regions into aggregation.

**Do not assume creating a view automatically blocks users from querying the base table.** Restrict base table privileges, control jobs, manage definer rights, and verify reporting users cannot directly query source columns.

## 9. Field labels in APIs, DTOs, and schemas

An API may access database fields yet **must not automatically return all of them** to every client.

### 9.1. Separating DTOs by purpose

Hypothetical DTO classes for a Java/Spring Boot application:

~~~java
// Illustrative example: DTOs contain no secrets or real personal data.
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}

record AssignedDeliveryView(
    String orderId,
    String deliveryDestination,
    String necessaryContactChannel
) {}
~~~

**`OrderSummaryResponse`** excludes address and email. **`AssignedDeliveryView`** is solely for authorized delivery tasks. This **drops fields at the output contract** instead of serializing full entities and hoping clients hide sensitive portions.

### 9.2. Example OpenAPI vendor extensions

Some systems add custom metadata to link schemas with catalogs:

~~~yaml
components:
  schemas:
    OrderSummary:
      type: object
      properties:
        orderId:
          type: string
          x-data-category: ORDER_REFERENCE
          x-classification: INTERNAL
        status:
          type: string
          x-data-category: BUSINESS_OPERATIONAL
          x-classification: INTERNAL
    DeliveryView:
      type: object
      properties:
        deliveryDestination:
          type: string
          x-data-category: PERSONAL_LOCATION
          x-classification: CONFIDENTIAL
          x-purpose-id: PHYSICAL_DELIVERY
          x-handling-policy-id: ADDRESS_HANDLING_V1
~~~

Keys starting with **`x-`** are **illustrative vendor extensions**, not automatically enforced security controls. Generators/contract checkers and server-side enforcement are required. Disallowed fields must be **stripped before building responses or emitting events**.

### 9.3. Do not rely solely on annotations

A team might create a Java annotation like **`@DataLabel(...)`**. However:

- Annotations only act when scanned and applied properly.
- Raw SQL queries, batch jobs, and alternate serializers can bypass them.
- DTO labels can drift out of sync with database columns.
- Sensitive values can sit inside **`Map`**, free-form **`String`**, or dynamic objects.
- Never use reflection/annotations as an excuse to skip authorization testing.

A better approach uses an **authoritative catalog/policy**, schema-linking adapters, and **contract tests** catching inconsistencies.

## 10. From labels to policies: authentication, authorization, and projection

**Data labels** are inputs to access decisions, not the entire decision.

A rule may inspect:

- Field and sensitivity tier.
- Purpose and approval status.
- User/workload identity.
- Operation: READ, UPDATE, EXPORT, SHARE, DERIVE.
- Assigned records and relationship to the data subject.
- Environment: production, analytics, staging, external.
- Required output granularity.
- Effective date and policy version.

### 10.1. Enforcement pseudocode

~~~text
function authorizeFieldUse(actor, asset, field, purpose, operation, context):
    label = fieldCatalog.resolve(asset, field, context.schemaVersion)
    purposeDecision = purposeRegistry.lookup(purpose)

    if label is missing or label.reviewState != APPROVED:
        return DENY_AND_REVIEW

    if purposeDecision is missing or purposeDecision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.hasPermission(operation, asset, context.recordScope):
        return DENY

    rule = label.purposeRules.findApplicable(purpose, operation, context)
    if rule is missing or not rule.isEffective(context.time):
        return DENY

    if not rule.permitsRecipient(context.recipient):
        return DENY

    if rule.necessity == NOT_NECESSARY:
        return DENY

    return rule.allowedRepresentation  // OMIT, REDACT, MASK, DERIVED, RAW
~~~

This pseudocode **expresses rules**, not a production library. Values for **`purpose`, `actor`, `assignment`** must be verified from trusted sources—never accept a request self-declaring **`ADMIN`** or **`DELIVERY`** and grant access.

### 10.2. Per-field decisions

| Actor/destination | customer_email | shipping_address | product_group |
|---|---|---|---|
| Approved order confirmation service | Conditional to send notice | Unneeded if confirmation only | May need order description |
| Partner delivering specific order | Only when needed contact channel | Allowed address of assigned order | Not needed by default |
| Reporting unit | No plaintext export | Derived region only if needed | Aggregated |
| Log diagnostics | No plaintext needed | No plaintext needed | Technical metadata only if needed |
| User viewing own order | Per feature and auth | Per feature and auth | Per feature |
| Unauthorized actor | Deny | Deny | Deny if out of scope |

A field may be permitted for an actor, yet **not for every record**. Thus field-level labeling must work alongside **row-level/access scope**, never replacing it.

### 10.3. Do not authorize based on sensitivity alone

For example, two fields are both CONFIDENTIAL:

- **`customer_email`** serves order notifications.
- **`payment_reference`** serves payment reconciliation.

A service allowed to read email is **not automatically** allowed to read `payment_reference`. **Data category + purpose + operation** define the appropriate scope.

## 11. Masking, redaction, and output representation

### 11.1. Choosing by need

| Representation | Output example | When appropriate |
|---|---|---|
| **OMIT** | Field absent from response | Recipient has no need whatsoever |
| **REDACT** | Value replaced with placeholder mask | Need to indicate field exists without revealing content |
| **PARTIAL_MASK** | Part of contact channel masked | Confirm info without needing plaintext |
| **DERIVED** | delivery_zone instead of address | Reporting needs only regional granularity |
| **TOKEN_REFERENCE** | Reference ID to restricted store | Recipient does not need original data |
| **RAW_ALLOWED** | Plaintext per task | Only when need and proper permissions are established |

**Prefer OMIT when data is unneeded.** Masking a field and passing it across many systems still creates unnecessary copies and dependencies.

### 11.2. Different response patterns

Synthetic source record:

~~~json
{
  "order_id": "DEMO_ORDER",
  "customer_email": "test-user@example.invalid",
  "shipping_address": "DEMO_PRIVATE_ADDRESS",
  "product_group": "BOOKS"
}
~~~

Response for reporting:

~~~json
{
  "product_group": "BOOKS",
  "order_count": 24
}
~~~

Response for authorized delivery partner:

~~~json
{
  "order_reference": "DEMO_ORDER",
  "delivery_destination": "DEMO_PRIVATE_ADDRESS"
}
~~~

Examples illustrate schemas and mock values only, not proof that real recipients are approved. Partners may receive only **assigned orders**, during task execution, under applicable contracts/policies.

### 11.3. Masking does not automatically anonymize data

- Partially masked emails can still deduce individuals when combined with other info.
- Tokens can link back to mapping tables.
- Hashing predictable data can be matched.
- Small-group aggregation can re-identify.
- Encryption lets key holders read plaintext.

Classification of derived copies must be **re-evaluated**, never auto-switched to PUBLIC just because a transformation was applied.

## 12. Field labels in events, queues, and ETL pipelines

Event buses and data pipelines frequently multiply data beyond initial intent.

### 12.1. Events should not carry entire entities

Anti-pattern:

~~~json
{
  "event": "OrderCreated",
  "customer": {
    "email": "test-user@example.invalid",
    "shipping_address": "DEMO_ADDRESS",
    "support_notes": "DEMO_PRIVATE_NOTE"
  },
  "order_id": "DEMO_ORDER"
}
~~~

If consumers only need **`order_id`** and **`order_status`**, a payload carrying the whole customer object is excessive, even if encrypted in transit.

More minimal version:

~~~json
{
  "event": "OrderCreated",
  "schema_version": 2,
  "order_id": "DEMO_ORDER",
  "order_status": "CREATED"
}
~~~

Consumers needing delivery info use a separate contract authorized by duty, rather than broadcasting buyer info to every consumer.

### 12.2. Labels must follow data through pipelines

Example:

~~~mermaid
flowchart LR
    S["Checkout fields"] --> O["Order Service"]
    O --> DB[("Orders DB + field labels")]
    DB --> ETL["ETL: derive delivery_zone"]
    ETL --> DW[("Analytics dataset + reviewed labels")]
    O --> EV["Minimal event schema"]
    EV --> F["Fulfillment consumer"]
    O --> LG["Redacted logs"]
    DB --> BK[("Backup: source-level controls")]
~~~

Questions to verify:

1. Which IDs and labels do source fields have?
2. Does the pipeline **raw-copy**, **rename**, **join**, **hash**, **aggregate**, or **delete** fields?
3. Are output fields classified by real risk?
4. Which data owner approved sharing to the destination?
5. Is the recipient allowed to use the data for a new purpose?
6. When the source must delete/restrict, which derived sets must be traced?

### 12.3. Label propagation rules are not simple copying

| Transformation | Label handling direction |
|---|---|
| Rename field | Keep meaning/lineage and map old label to new field |
| Raw copy to another dataset | Protect commensurately with source; verify purpose and recipient |
| JOIN with another table | Assess combined output; identifiability may rise |
| Partial masking | Do not auto-downgrade; assess still-exposed data |
| Group aggregation | Assess small groups, external linkage, and reporting purpose |
| Hash/tokenization | Inspect mapping keys, matchability, and residual risks |
| Completely drop field | Check whether equivalent inferable data remains in output |
| Generate embeddings/AI features | Check inference/re-identification and new processing purpose |

**Lineage integrity** is vital for verifying retention and deletion rules across copies/derived data.

## 13. Labeling in logs, traces, and telemetry

Logs use key/value structures similar to fields yet **do not necessarily follow business schemas**. Sensitive values can slip into:

- Request/response bodies in middleware.
- Query parameters and URLs.
- Exception messages or stack traces with payloads.
- Headers containing tokens/cookies.
- Logs from third-party libraries.
- Trace attributes, baggage, event logs.
- Build/test logs or error messages.
- Dead-letter queues and retry payloads.

### 13.1. Designing log schemas

Instead of serializing entire requests, define a **log field allowlist**:

| Log field | Purpose | Requirement |
|---|---|---|
| trace_id | Correlate request flow | Avoid becoming a long-retained personal identifier |
| route_template | Locate failing endpoint | Use normalized routes; never store paths with arbitrary addresses/IDs |
| response_status | Analyze errors | Contains no payloads |
| error_code | Group incidents | Embeds no customer data |
| operation_duration | Performance | Appropriate granularity |
| safe_actor_reference | Audit when needed | Separate view permissions and retention |
| raw_request_body | Usually unneeded | Do not log by default |
| authentication_token | Unneeded | Plaintext logging forbidden |

A field labeled **`AUTHENTICATION_SECRET`** must trigger a **do-not-log** rule or block passing into loggers. If a logger receives pre-formatted strings, key-name scanning may miss secrets; test error paths and libraries.

### 13.2. Classifying logs by content

An index with technical metadata may be less sensitive than customer data, yet if it holds PII or tokens, handle it by **actual content**. Do not treat "technical logs" as exempt from classification or retention.

## 14. Field labels, retention, and data deletion

Retention does not attach solely to tables; multiple **purposes and retention rules** can coexist in one system.

### 14.1. One table with multiple lifecycles

Examples:

- **`one_time_code`**: needed very briefly for verification.
- **`shipping_address`**: needed for delivery and potentially transaction-related obligations.
- **`order_status`**: may be needed for reconciliation or reporting.
- **`derived_zone_aggregate`**: may have its own duration post-aggregation.

You cannot assume all fields share the same expiration just because they share a row. However, per-field deletion can be complex; data design must weigh **splitting tables, splitting services, nullification, retention tiers, or other patterns** depending on needs and technology.

### 14.2. Retention labels must point to enforced policies

Example:

~~~yaml
field_id: auth.temporary_code
data_category: AUTHENTICATION_SECRET
sensitivity: HIGHLY_SENSITIVE
purpose_id: ONE_TIME_VERIFICATION
retention_policy_id: RET_EPHEMERAL_CODE
deletion_action: INVALIDATE_AND_REMOVE_WHEN_NO_LONGER_NEEDED
review_state: APPROVED
~~~

Do not pick specific seconds/days arbitrarily without business requirements and policy. The **`RET_EPHEMERAL_CODE`** label only has value if the system enforces expiration, purges data, and verifies outcomes.

### 14.3. Copies must be brought into the lifecycle

A field can appear in:

- Primary databases and replicas.
- Caches, queues, DLQs, and event archives.
- Logs, APM, and trace stores.
- Object storage, CSV exports, BI, ETL.
- Notebooks, test fixtures, staging.
- Backups, snapshots, archives.
- Vendors or partners that received it.
- Prompts, embeddings, AI datasets where processed.

When deleting or restricting by purpose, check **lineage and where data actually remains**—never conclude deleting a column in the primary DB deleted every copy.

### 14.4. Backups and restores

Backups usually protect by **source dataset/system**, so a field-level label cannot instantly purge single values inside every snapshot. Needed:

1. Backup retention policies and restricted access/restore rights.
2. Appropriate encryption and key controls.
3. Inventory of backup sources and versions.
4. Workflow to re-apply deletion/restriction decisions on restore.
5. Verification evidence that fields are not reused outside valid bases.

Do not promise instant deletion of every byte across all backups if architecture does not support and verify it.

## 15. New fields, schema evolution, and safe defaults

One of the most dangerous bugs is **a new field appearing while policy does not yet know it exists**.

### 15.1. API change example

Version v1:

~~~json
{
  "order_id": "DEMO_ORDER",
  "status": "CREATED"
}
~~~

Version v2:

~~~json
{
  "order_id": "DEMO_ORDER",
  "status": "CREATED",
  "recipient_phone": "DEMO_PHONE"
}
~~~

If event consumers, serializers, or loggers **automatically accept every field**, `recipient_phone` can leak to unapproved systems. Therefore, when schemas add fields:

- Create field ID and expected label.
- Define purpose/necessity and which consumers need it.
- Review classification/recipients and policy.
- Update contracts and migrations.
- Check logs, exports, events, and derived data.
- **Do not auto-export new fields** just because schemas are backward compatible.

### 15.2. Fail-safe for missing labels

A workable rule set:

- **Unknown field/category:** mark `NEEDS_REVIEW`.
- **No approved purpose rule:** block new export/usage.
- **Conflicting labels:** apply interim restrictions, route to owner review.
- **Missing lineage in critical pipelines:** do not claim data has reduced sensitivity.
- **Missing retention mapping:** route to review to decide storage and actions.

Practical defaults must balance safety and service availability, yet **never default to PUBLIC** just because metadata is missing.

### 15.3. Contract tests for schema evolution

~~~text
GIVEN event_schema_v2 adds recipient_phone
WHEN  policy validation executes
THEN  recipient_phone must have a reviewed field label
AND   each consumer must have an approved necessity decision
AND   no unapproved consumer receives the new field
~~~

Do not just check whether a field sits in the schema; verify **the field matches the right recipients and purpose**.

## 16. Testing field-label policies

### 16.1. Purpose-based API testing

~~~text
GIVEN purpose = OPERATIONS_REPORTING
AND   actor = approved_reporting_service
WHEN  actor queries order data
THEN  result excludes customer_email and raw_shipping_address
AND   only approved aggregates are returned
~~~

### 16.2. Record-scoped access testing

~~~text
GIVEN purpose = PHYSICAL_DELIVERY
AND   delivery_partner is assigned to order_A
WHEN  partner requests shipping_address of order_B
THEN  access is denied
AND   a safe audit event is recorded
~~~

**Field labels do not replace record-level authorization**: address is permitted for delivery, yet only for orders within the recipient's scope.

### 16.3. Masking and bypass testing

~~~text
GIVEN user_role = GENERAL_SUPPORT
WHEN  order details are displayed
THEN  restricted fields are masked or omitted according to policy

GIVEN the same user attempts direct export or raw API access
WHEN  authorization is evaluated
THEN  the underlying restricted fields remain protected
~~~

Test SQL, BI, and file exports too if those paths exist. Never accept **UI masking** as proof the whole system is safe.

### 16.4. Log and test-data verification

~~~text
GIVEN a test request contains controlled fake PII and secret markers
WHEN  normal and error paths run
THEN  markers do not appear in allowed log sinks and traces

GIVEN a non-production fixture is prepared
WHEN  test data provenance is checked
THEN  no unapproved production personal-data values are included
~~~

Use synthetic markers in controlled environments. Never put production tokens or real customer data into tests.

### 16.5. Testing purpose or retention changes

~~~text
GIVEN a field is needed for ORDER_NOTIFICATION
AND   marketing_purpose.state = NEEDS_REVIEW
WHEN  marketing_job requests customer_email
THEN  the request is denied pending approval

GIVEN a field's approved retention purpose has ended
WHEN  lifecycle processing executes
THEN  cleanup follows the effective policy
AND   copy/restore handling is checked against the deletion decision
~~~

### 16.6. Testing unapproved labels

~~~text
GIVEN new field risk_indicator has review_state = INFERRED
WHEN  an external integration attempts to export it
THEN  policy denies export or requires the approved review path
AND   the exception is traceable
~~~

Examples are test requirements, **not proof a real system already implements them** without run results and evidence.

## 17. End-to-end example: labeling in Order Service

Suppose an application has these components:

- Checkout API collects order info.
- Order Service stores and processes it.
- Payment Adapter reconciles transactions.
- Delivery Integration sends delivery location to partner.
- Analytics aggregates revenue and order counts by region.
- Logging/Monitoring records technical events.
- Backup and Test Environment have separate requirements.

### 17.1. Field, purpose, and recipient matrix

| Field | Category | Expected sensitivity | Needed purpose | Recipient/representation |
|---|---|---|---|---|
| order_id | ORDER_REFERENCE | INTERNAL, contextual | ORDER_FULFILLMENT | In-scope orders only |
| customer_email | PERSONAL_CONTACT | CONFIDENTIAL | ORDER_NOTIFICATION | Notification service, needed channel |
| shipping_address | PERSONAL_LOCATION | CONFIDENTIAL or higher | PHYSICAL_DELIVERY | Assigned partner, plaintext when needed |
| product_group | BUSINESS_OPERATIONAL | INTERNAL | REPORTING | Can be aggregated |
| payment_reference | FINANCIAL_TRANSACTION | By impact | PAYMENT_CONFIRMATION | Approved payment workload |
| support_note | FREE_TEXT | NEEDS_REVIEW | SUPPORT_CASE | Ticket handlers only |
| device_token | AUTHENTICATION_SECRET if credential | HIGHLY_SENSITIVE by risk | AUTHENTICATION | Never in reports or logs |
| delivery_zone | DERIVED_LOCATION | By linkability | OPERATIONS_REPORT | Can be aggregated after review |

The table is a **hypothetical scenario**, not a mandatory sensitivity schedule. In particular, **`device_token`** must be classified by actual function: not all tokens share equal privileges or risk.

### 17.2. Flow to avoid

A developer uses one **`OrderEntity`** object to:

1. Save to database.
2. Return API response.
3. Publish `OrderCreated` event.
4. Log request/response.
5. Generate reports.

This sends **unneeded** fields to many targets. Field labels cannot rescue an architecture if every path serializes all attributes.

### 17.3. Improved design

- **Order persistence:** store fields with specific purposes and defined retention limits.
- **Order summary:** DTO with only order ID, status, and display-needed fields.
- **Delivery view:** separate DTO, per-assigned-order authorization, and field allowlist.
- **Events:** minimal schema per consumer.
- **Analytics:** pipeline deriving zones/aggregates within authorized boundaries; do not grant BI unnecessary plaintext read access.
- **Logs:** allowed technical schema, redaction, TTL, and access controls.
- **Tests:** synthetic data, never production snapshots by default.
- **Backups:** source-commensurate protection, controlled restores, and deletion tracking.

### 17.4. Design review questions

1. Is any field missing data category or sensitivity?
2. Is any field collected without an active purpose?
3. Does any payload include fields unneeded by a consumer?
4. Can BI/SQL read fields out of authorization scope?
5. Is any sensitive field logged or sent to testing?
6. Are derived-field labels evaluated?
7. Is retention applied per actual data type and purpose?
8. If a new field is added, does release gating block unreviewed exports?
9. When a subject requests policy-based data handling, can lineage and storage locations be traced?
10. Is there test evidence for **every critical rule**?

## 18. Common mistakes in field-level labeling

| Mistake | Consequence | Fix |
|---|---|---|
| Labeling only tables | Unknown which fields to mask or drop per purpose | Label at field level alongside dataset protection |
| Classifying solely by column name | Misses free text, tokens, or indirect IDs | Combine schema, sample data, owners, and context |
| Using a single **`is_sensitive`** flag | Fails to express category, purpose, recipient, retention | Multi-axis taxonomy, task-based rules |
| Assigning PUBLIC to unlabeled fields | May export unreviewed new data | Safe defaults, `NEEDS_REVIEW` state |
| Identical necessity across all purposes | Reports receive addresses/emails needlessly | Rules by purpose, operation, recipient |
| Copying source labels to outputs unreviewed | Misses risk shifts on JOIN or aggregation | Assess derived datasets and lineage |
| Downgrading when encrypted | Plaintext can still be decrypted | Classify by content and context |
| UI masking while API returns raw | Bypassed via SQL/export/BI | Enforce at server and data layers |
| Metadata disconnected from policies | Neat labels that do not protect | Test decisions from catalog/policy engine |
| Trusting annotations without checking serializers | Sensitive fields leak via other paths | Contract tests, schema and raw-query controls |
| Not labeling nested JSON/arrays | Nested fields missed | Use schema paths, inheritance, and review |
| Ignoring `FREE_TEXT` fields | PII or secrets appear unexpectedly | Suitable DLP, input limits, and redaction |
| Uncontrolled label edits | Unauthorized downgrades possible | Approvals, versioning, audits, and triggers |
| Ignoring logs/queues/tests | Sensitive data still multiplies outward | Lifecycle data maps and per-destination policies |
| Assuming retention labels self-delete | Expired data persists | Jobs, failure alerts, evidence, and restore policy |
| Writing customer values into metadata | Creates a new data copy | Record asset IDs and policy refs, never plaintext |

## 19. Practical exercise: labeling and controlling fields

An order service has this schema:

~~~text
orders(
  order_id,
  customer_email,
  customer_phone,
  shipping_address,
  payment_reference,
  product_group,
  order_status,
  created_at,
  support_note
)
~~~

Four consumers exist:

- **Delivery Partner:** delivers assigned orders.
- **Reporting Service:** reports order counts by product/period.
- **Support Agent:** handles tickets within assigned scope.
- **Logging Service:** receives diagnostic events.

The dev team plans to send the **entire `OrderEntity`** in every response/event to reduce DTO boilerplate.

### 19.1. Tasks

1. Build a field inventory and label **`data_category`, `sensitivity`, `owner`, `purpose`, `necessity`** for at least eight fields.
2. Identify which fields each consumer needs per task; mark **`REQUIRED` / `CONDITIONAL` / `NOT_NECESSARY`**.
3. Design labels/controls for **`support_note`**, since it is free text.
4. Describe two scenarios where protection level depends on **record scope** or **value content**.
5. Write YAML metadata for **`shipping_address`** or **`customer_email`**.
6. Create two distinct output DTOs or event contracts.
7. Explain how to prevent **direct SQL and exports** from bypassing API masking.
8. Design three tests: purpose-based projection, partner reading wrong order, and logs containing sensitive data.
9. Describe how to re-evaluate labels when adding **`device_location_history`**.
10. List where copies must be checked during policy-driven deletion.

### 19.2. Reference solution guide

| Consumer | Fields likely needed | Fields not to transfer for stated task |
|---|---|---|
| Delivery Partner | order_id, shipping_address, conditional contact channel | payment_reference, support_note, order history |
| Reporting Service | product_group, period, order_count, or needed aggregates | customer_email, customer_phone, raw shipping_address |
| Support Agent | order_id, status, ticket-relevant and authorized details | Unrelated sensitive/transaction data |
| Logging Service | route, error code, timestamp, appropriate trace ID | Email, phone, address, raw body, token |

**`support_note`:** mark **`FREE_TEXT/POTENTIALLY_SENSITIVE`**, restrict inputters and readers, potentially apply redaction/DLP and procedures for unexpected content. Never assume strings missed by scanners contain no personal data.

**Record scope:** a partner may read **`shipping_address`** for assigned order A, yet must be denied for order B. **Content:** a `support_note` might simply read "deliver before 6 PM" or hold unexpected sensitive info; apply case-appropriate controls.

**Adding `device_location_history`:** this change can increase privacy impact and behavioral inference; assess purpose, necessity, classification, duration, and recipients prior to deployment. Do not include in events/reports by default.

**Deletion:** check databases, caches, queues, events, logs, BI, exports, staging, backups, and partner copies per data map.

### 19.3. Sample tests

~~~text
GIVEN purpose = OPERATIONS_REPORTING
WHEN  report is generated
THEN  output contains aggregates
AND   excludes raw customer contact and shipping address

GIVEN delivery_partner is assigned to order_A
WHEN  delivery_partner reads order_B.shipping_address
THEN  access is denied

GIVEN a test order contains controlled fake contact markers
WHEN  normal and exception logging runs
THEN  markers do not appear in allowed log sinks
~~~

The exercise is complete when learners demonstrate **enforcement paths** and **test evidence** for each label, not merely filling out a category table.

## 20. Field-level labeling implementation checklist

- [ ] Field inventory exists with stable IDs, schema paths, owners, and sources.
- [ ] Separated data category, sensitivity, purpose, necessity, and retention.
- [ ] Policies cover nested fields, arrays, free text, and derived data.
- [ ] Automated labels carry status/evidence; missing or conflicting labels handled safely.
- [ ] Reviews examine actual data and impact, not column names alone.
- [ ] Every field has rules by purpose, actor, operation, record scope, recipient, and conditions.
- [ ] Data minimization prioritizes **not collecting/exporting** unneeded fields.
- [ ] Masking, redaction, and derived representations chosen per actual need.
- [ ] APIs, DTOs, event schemas, and BI enforce projection/allowlists, never serializing full entities.
- [ ] SQL, batches, exports, and service accounts cannot bypass policies.
- [ ] Logs, traces, error responses, and queues do not keep sensitive data out of purpose.
- [ ] Copies, backups, tests, and AI data are mapped in data maps/lineage.
- [ ] Retention labels lead to verifiable deletion policies and mechanisms.
- [ ] Policy versions, change histories, and approvals exist for downgrades/broader sharing.
- [ ] Schema evolution triggers review before new fields are exported.
- [ ] Tests cover allow/deny, masking, excess fields, out-of-scope records, and bypass paths.
- [ ] Implementation evidence and accountable owners exist for every critical rule.

**Key takeaway:** **Field-level labeling** accurately describes **which data components need protection, why, for which purposes, and for which recipients**. Real effectiveness comes from combining labels with **classification, minimization, authorization, masking, data contracts, retention, deletion, and lineage** across all data flows. A label does not prevent data exposure if the system still collects, serializes, logs, or exports that field outside approved scope.
