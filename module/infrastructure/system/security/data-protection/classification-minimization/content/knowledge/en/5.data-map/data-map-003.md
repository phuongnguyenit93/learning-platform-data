# Collection Sources in the Data Map

When inventorying data, the question "where is this data currently located?" solves only part of the problem. To classify, minimize collection, restrict sharing, and perform properly scoped deletion, an organization also needs to know **where data first enters the system, how, who provides it, for what purpose, and which intermediate points it passes through**. That is why **collection sources** must be identified in the **data map**.

This lesson belongs to the **Data map** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies: inventorying and sensitivity labeling, defining usage purposes, sharing scope, applying masking, collection limits, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

After the lesson, learners can:

- Explain collection sources, data ingress points, and **data provenance** in a data map.
- Recognize direct, automated, third-party, legacy-imported, and inferred or newly generated sources.
- Profile collection sources with data fields, purposes, responsible roles, timing, recipients, and safeguards.
- Trace data across APIs, forms, SDKs, message brokers, ETL, logs, analytics warehouses, and backups.
- Find sources or data fields that can be eliminated, restricted, masked, or given shorter retention.
- Check completeness and currency of the data map when the application changes.

## 1. What Is a Collection Source?

A **collection source** is the place, actor, channel, or mechanism through which a dataset is **first provided, observed, entered, or created within the processing scope under consideration**. A source can be a user filling out a form, a device sending events, a partner supplying files, or the application itself generating new information.

A valuable data map must answer these questions:

1. **Who or what creates/provides the data?** User, employee, device, vendor, internal system, or algorithm?
2. **Where does data enter?** Form, API, SDK, webhook, upload, message broker, batch import, log collector?
3. **Which fields are collected?** Email, order ID, location, free-text content, device ID, aggregated data?
4. **What is the actual purpose?** Order processing, authentication, notifications, fraud prevention, operational monitoring?
5. **Where is data sent and for how long?** Database, queue, analytics, logs, cache, backup, external services?
6. **Who decides and bears responsibility?** Business owner, operations team, data provider, recipient?

The phrase "first" is **relative to the map's scope**. A CRM system receiving information from an internal API has that API as its *ingress point*, but the original origin may be a form filled out by a customer. The map needs to represent both levels so a copying point is not mistaken for a true collection source.

### 1.1. Distinguishing Related Terms

| Term | Meaning | Example |
|---|---|---|
| **Origin** | First party/mechanism that creates or provides information | Customer enters email |
| **Collection channel** | Interface or method used to receive data | Registration form on web |
| **Ingress point** | Technical component receiving the payload | `POST /api/accounts` |
| **Source system** | System managing authoritative source data for the business scope | Customer service |
| **Data store** | Place where data is written and kept | PostgreSQL |
| **Recipient/consumer** | Component using or shared data | Notification service |
| **Data flow** | Data transfer relationship between points | API → DB → event → warehouse |
| **Traceable provenance** | Evidence of origin, creation method, and transformation process | Form version 3, field `email`, entry event |

An API can be both an ingress point for the current service and a source for downstream pipelines. Therefore, each mapping record should state clearly whether it describes the **original origin** or the **direct source of a processing stage**.

## 2. Common Collection Source Groups

Sources can be grouped by how data is provided and the risks to control.

| Group | Examples | Points to Inspect |
|---|---|---|
| **Directly from users** | Account forms, checkout pages, support chat | Which fields are truly needed; information provided to users; free-text fields |
| **Entered by employees** | Call center agents writing CRM notes | Permission to enter; where confirmation comes from; excess data in notes |
| **Automatically via app/device** | IP in access logs, SDK events, device identifiers | Default collection, frequency, accuracy, purpose, linkability |
| **From third parties/partners** | Payment APIs, shipping webhooks, partner customer files | Basis for receiving/sharing, provenance, reliability, contracts and retention |
| **From other internal systems** | CRM → analytics warehouse, order service → message broker | Is it a direct source or just a copy? Does it carry labels and purposes? |
| **Imported from historical data** | Legacy software migrations, CSV imports | Unclear initial purpose, freshness, labels, usage rights, excess data |
| **Generated from processing/inference** | Risk scores, behavioral segments, churn predictions | Which input data; new sensitivity and purpose; ability to infer personal info |
| **Test/synthetic data** | Generators creating test records | Is it truly synthetic; is it copied from production? |

A piece of data can have **multiple sources**. For example, an account email is entered by a customer during registration and later updated by an employee via CRM. The data map must represent the source of each significant update, avoiding attaching one fixed source to every version of a value.

### 2.1. Active Collection and Implicit Collection

Active collection usually has explicit fields on forms. Implicit or automatic collection is easily missed: IP addresses, user-agents, network-inferred locations, interaction timestamps, access paths, request bodies recorded in logs, events sent by default by SDKs.

For example, a registration page only displays the `email` field, yet the system may also log `ip_address`, `device_id`, `referrer`, and error payloads. Inventorying based only on the UI will not adequately reflect actual collection points.

**Principle:** examine both data **received by the application** and data **recorded, forwarded, stored, or used to generate other data**. Not every byte traversing the network needs to be stored or classified as a separate asset, but data that is kept or used must have intent and control.

## 3. Relationship Between Collection Sources and Data Assets

The collection map should link sources to **data assets** with clear identifiers and responsibilities. One source can feed multiple assets; one asset can aggregate from multiple sources.

Examples:

- Registration form → asset `customer-profiles`.
- Payment webhook → asset `payment-status-events`.
- App events → asset `behavioral-events`.
- Dataset joined from `customer-profiles` and `payment-status-events` → asset `fraud-features`.

If a table has an `email` column from a form and a `payment_status` column from a partner, protection levels and retention may differ. In that case, recording only "source: customer service" at the table level is too coarse; **mapping down to field or field-group level** is advisable.

Three relationships to record:

1. `COLLECTS_FROM`: which fields does the ingress point receive from which source?
2. `WRITES_TO`: into which asset or storage location is data written?
3. `DERIVES_FROM` / `SHARES_WITH`: what data is generated or sent out from the source asset?

These relationships help answer: "If we must stop collecting phone numbers, which forms, APIs, events, tables, and recipients need to change?".

## 4. Metadata to Record for a Collection Source

A collection source record should be specific enough to inventory, assess necessity, and re-verify after changes.

| Metadata Group | Suggested Fields | Control Question |
|---|---|---|
| Identification | `source_id`, name, description | Can this source be distinguished from other sources? |
| Origin actor/mechanism | `origin_type`, `producer` | Who/what provides or creates the data? |
| Channel and ingress point | `channel`, API/topic/form ID | How and at which point is data received? |
| Collection scope | `fields`, schema, version | Which exact fields are collected, are there free-text fields? |
| Purpose | `purposes`, business tasks | What is each field collected for? |
| Processing basis/conditions | Applicable policy/conditions, approval mechanism | Is there sufficient basis to receive and use from this source? |
| Classification | Data labels and field level | Are there sensitive fields or personal data? |
| Accountability | Business owner, steward, technical owner | Who approves purpose, who implements, who reviews? |
| Storage targets & recipients | `target_assets`, consumers, vendors | Where can the data appear? |
| Timing | Collection timing/event; retention rule | When does the retention period start counting? |
| Provenance | Original origin, version, batch/event ID | Can it be traced back to the source when explaining or correcting data? |
| Controls | Validation, masking, access control, log limits | Where is minimal collection and data protection enforced? |
| Verification | Last review, confirmer, evidence | Is the information still accurate against the live system? |

**Purpose** and **processing basis** should be recorded separately: a purpose may be technically reasonable yet still require permission verification or applicable conditions in legal/organizational context. Do not assume all collection relies on consent; nor can one generic purpose legitimize all fields.

Provenance usually includes event or version metadata rather than a full copy of source content. Do not place passwords, access tokens, personal identifier values, or raw payloads into the catalog as "evidence"; the data map itself must also have access control.

## 5. Collection Source Mapping Example

Suppose an e-commerce service has a checkout form needing only email to send an order confirmation. A record describing the collection source might look like this:

```yaml
source_id: storefront/checkout-contact-form
name: Checkout contact details
origin_type: data_subject_direct
channel: web_form
entry_point: POST /api/v1/checkout
producer: storefront-web
schema_version: 3

owner: commerce-data-owner
technical_owner: checkout-platform-team
purposes:
  - order_confirmation

collected_fields:
  - field: email
    classification: RESTRICTED
    category: PERSONAL_CONTACT
    required_for: order_confirmation
  - field: order_reference
    classification: INTERNAL
    required_for: order_processing

rejected_or_not_collected:
  - date_of_birth
  - personal_notes

targets:
  - asset_id: commerce/orders
    relation: writes_to
  - asset_id: commerce/order-confirmation-events
    relation: produces
  - asset_id: notification/order-email
    relation: shares_with

retention:
  policy_id: ORDER_CONTACT_DATA_V1
  anchor_event: order_fulfilled

controls:
  reject_unknown_fields: true
  log_request_body: false
  purpose_check_required: true
  downstream_metadata_required: true

provenance:
  origin_reference: checkout-form-v3
  ingested_by: checkout-api
  captured_at_field: collected_at

review:
  status: approved
  last_reviewed_on: "2026-11-30"
```

This is an **illustrative metadata sample**, not a standard format or ready-to-use policy parameters. Fields such as `classification`, `policy_id`, and asset names must match the organization's actual definitions and data.

Notice that `entry_point` is the receiving point, `producer` is the application sending the request, while `origin_type` indicates the original data is provided directly by the user. These three values have different meanings.

Another source could be a shipping webhook for the same order. In that case, `origin_type` is third-party, `channel` is webhook, and details about the sender, message authentication, permitted data, deduplication mechanism, and reconciliation source should be added.

## 6. Drawing Flows from Source to Usage

A data map should show the path data takes across **system or responsibility boundaries**. Example:

```mermaid
flowchart LR
    U["Customer fills checkout"] --> F["Web form"]
    F --> A["Checkout API"]
    A --> D["Orders database"]
    A --> Q["Order confirmation event"]
    Q --> N["Notification service"]
    D --> W["Analytics pipeline"]
    W --> R["Aggregated reports"]
    D --> B["Backup"]
    A -. "Minimal telemetry" .-> L["Logs and monitoring"]
```

The diagram alone does not prove all flows are safe. For **each edge**, the data map must state at least:

- Which fields or field groups actually move.
- Who creates and who receives; whether systems belong to the same trust domain.
- Permitted purpose and processing scope.
- Authentication, transport protection, access control, and masking if needed.
- Whether data is stored at the receiving side or used transiently; where retention and deletion occur.
- Whether classification/provenance metadata is preserved or needs re-establishing.

For example, `Analytics pipeline` may need only order statuses and counts, not email addresses. If the pipeline is sent every column verbatim "for convenience," the data map has uncovered a minimization opportunity.

### 6.1. Direct Source vs. Original Origin

Consider the flow `checkout form → checkout API → orders database → analytics ETL → warehouse`. For the warehouse:

- **Direct upstream source:** the table or stream read by ETL.
- **Original origin of email:** checkout form provided by the customer.
- **Producer of warehouse dataset:** ETL job.
- **Newly stored asset:** table or file in the warehouse.

If you only record "source = ETL", the analytics team struggles to determine which purposes email is allowed for. If you only record "source = customer", the engineering team struggles to find the ingest point to alter the schema or disable a pipeline. Therefore, both technical relationships and business provenance are needed.

## 7. Finding Collection Sources in a Running System

Inventorying collection sources should start from **entry points and automated flows**, then reconcile against currently stored data.

### Step 1: Define Scope

Select the product, business process, environment, or asset set to inventory. Example: "data related to order placement on web and mobile, including logs, analytics events, and backup data."

If the scope covers only the primary database while the system also has an analytics SDK and email provider, results will miss important sources and destinations.

### Step 2: List Ingress Points

They can be found in:

- Web forms, mobile apps, employee interfaces, and upload features.
- REST/GraphQL APIs, webhooks, batch import portals, SFTP.
- Topics/subscriptions on message brokers, stream processing.
- Monitoring SDKs, analytics, crash reporting, and logging systems.
- Periodic sync tasks with CRM, ERP, payment providers, or vendors.
- Historical data from migrations and legacy systems.
- Inference pipelines, analytical models, or AI generating new attributes.

To verify, cross-check **API/schema contracts**, pipeline configs, product specs, event paths, and operational logs at the metadata level. There is no need to collect more real data just to complete the map when metadata suffices.

### Step 3: Reconcile Data Fields Against Purpose

For each field, ask: "Which feature would stop working if this field were removed? Can less detailed information be used? Must the full value be kept?"

For instance, a report needing only order counts by city may not need to store exact GPS locations of every user. If a source has collected overly granular location data, **collection at source**, **pipelines**, and **retention of old copies** must all be reviewed.

### Step 4: Determine Provenance and Accountability

Assign owners to sources and ingress points. For third-party data, know the provider, channel, permitted reception conditions, reuse limits, and how to correct/delete or report erroneous data.

For data inferred from multiple sources, record input assets and transformations. Output data does not inherently have lower sensitivity than source data; conversely, combining multiple sources may allow inferring more sensitive information.

### Step 5: Trace to Destinations and Copies

Follow both primary and secondary flows: databases, events, caches, search indices, logs, data lakes, reports, CSV exports, snapshots, backups, dev/test. If there are external recipients, represent the sharing interface and responsibilities.

### Step 6: Verify and Update

Technical leads verify ingress points and storage destinations; owners confirm purpose, scope, and policy. Record version, review timestamp, and unknown points so "not yet verified" is not equated with "does not exist."

## 8. Minimizing Right at the Collection Source

The priority principle is **do not collect unnecessary data in the first place**. Deleting or masking after data has traversed multiple systems is more complex and risks missing logs or copies.

| Situation | Collection Reduction Approach | What to Verify |
|---|---|---|
| Form asks for birth date for a feature not needing age | Remove birth date field | Field is no longer sent in requests or telemetry |
| Only need to verify user meets minimum age | Process age eligibility condition at source if fitting purpose and verification mechanism | Are original birth date or identifiers still kept? |
| SDK records all interactions by default | Enable only necessary and permitted events/attributes | Are auto-capture mechanisms and downstream copies turned off? |
| Logging raw requests | Log status, error code, controlled correlation ID | No more emails, tokens, or free-text contents |
| Receiving import file with many columns | Accept only columns matching schema and purpose | Is the original file processed or securely deleted? |
| Collecting overly precise location for regional analysis | Reduce granularity at source if requirements allow | Is precise data sent to analytics or logs? |
| Storing free-form text in forms | Drop field if unnecessary; constrain content and protect unexpected sensitive data | Could unexpected sensitive info arise? |

Blocking excess data must happen at both the UI and server-side trust boundaries. Simply hiding an input box is insufficient, as clients or partners can still send extra fields directly to the API.

### 8.1. Example Payload Check at Ingress

Illustrative pseudocode:

```text
acceptCheckout(request, authenticatedContext):
    schema = registry.getApprovedSchema("checkout-contact", version=3)
    data = validateAndRejectUnknownFields(request.body, schema)

    if not allowedToCollect(data.fields, purpose="order_confirmation",
                            authenticatedContext):
        reject("Fields are not permitted for the requested purpose")

    normalized = normalizeOnlyRequiredFields(data)
    source = registry.getVerifiedCollectionSource(
        "storefront/checkout-contact-form"
    )

    if source is missing or source.reviewStatus != "approved":
        reject("Collection source is not approved")

    order = saveWithSourceMetadata(
        normalized,
        sourceId=source.id,
        sourceSchemaVersion=schema.version,
        purpose="order_confirmation"
    )

    publishMinimalEvent(order, approvedPurpose="send_confirmation")
    auditMetadataOnly(sourceId=source.id, outcome="accepted")
    return order.reference
```

The example highlights four actions: verifying source and purpose, blocking unpermitted fields, forwarding a minimal dataset, and keeping sensitive payloads out of audits. A real application also needs anti-forgery protection, access control checks, and error handling.

### 8.2. Indirect Collection and New Purposes

Data entering from a partner or another internal system does not imply the recipient may freely use the data for any purpose. The map must show the sender's purpose, the recipient's purpose, and the confirmed sharing scope.

If the analytics team wants to use customer emails to build a new predictive feature, assess the new purpose, data types, and related obligations; if raw email is unnecessary, remove or transform it appropriately before granting data access.

## 9. Linking Collection Sources to Classification, Retention, and Deletion

Collection sources are the start of the data lifecycle, so mapping must connect to subsequent protection decisions.

**Classification:** a source may provide especially sensitive data categories, including free-form text containing unexpected information. Labels can derive from field policies and be re-evaluated at transformation stages; links to assets must be preserved during transmission.

**Purpose and sharing:** the map must record consumers and the fields they actually need. When collection is purpose-limited, pipelines should not expand usage merely due to technical access rights.

**Retention:** retention anchors can be entry time, transaction completion, session expiration, or contract termination. One field from a form may be kept for a different duration than transaction records or anti-fraud logs; do not apply one timeframe to all data from the same source.

**Deletion:** when deletion is needed, provenance and lineage help trace source records, copies, and derived data still in scope. If a recipient cannot link data back to its source or target subject, completing deletion requests may be limited.

**Logs, backups, and test:** collection sources can be duplicated by operational mechanisms invisible to business teams. Specify masking at ingress/logging, retention for backups, and processes to avoid using real data in tests when unnecessary.

For example, with email from checkout: after the order confirmation purpose finishes, the system is not automatically allowed to keep all email copies in the analytics pipeline. Data needed for transaction obligations must have separate rules, clear scope, and restricted usage.

## 10. Verifying Reliability of Source Information

A good data map must be **verifiable**, not just a hand-drawn diagram. Common techniques:

- **Schema reconciliation:** do fields in OpenAPI, event schemas, or table schemas match `collected_fields`?
- **Collection config inspection:** do SDKs, log middleware, auto-instrumentation, or import jobs add data outside the mapping?
- **Flow observation at metadata level:** verify producers, consumers, topics, and mapped fields without copying sensitive content.
- **Copy checking:** is a source written to warehouses, object storage, caches, logs, or backups outside the declared list?
- **Accountability review:** has an owner confirmed, is the purpose still valid, and are sharing conditions still in force?
- **Change testing:** does adding a field, creating an endpoint, or connecting a new vendor cause the mapping to require updating and re-approval?

### Specific Test Scenarios

| Test | Action | Expected Result |
|---|---|---|
| Adding extra field | Send `date_of_birth` to checkout API allowing only email | Server rejects or drops field per approved policy; value not stored/logged |
| Unknown source | Webhook arrives from unauthenticated sender | Rejected before data enters primary stores |
| Multi-version source | Legacy client sends previous schema | Compatibility behavior defined; no unauthorized extra fields collected |
| Logging on error | Trigger validation error containing email | Logs do not print request body or sensitive values |
| Tracing lineage | Select email field in warehouse | Can trace back to initial source point and main transformations |
| Stopping collection source | Stop SDK event that no longer has a purpose | Event stops entering broker, warehouse, and export channels |
| Data deletion | Trigger valid deletion for a subject | Destinations and copies with processing obligations are found |
| Adding receiving service | Pipeline exports data to new vendor | Mapping and approval updated before sharing |

Useful metrics include: percentage of ingress points with source mappings, percentage of fields with purpose and classification, number of sources without owners, number of fields detected outside schema, number of data flows with unidentified recipients, percentage of mapping records overdue for review, and time to detect new collection sources.

These metrics must rely on **actual discovery**. "100% of sources inventoried" is trustworthy only with mechanisms to detect new sources, implicit sources, and auxiliary data.

## 11. Common Mistakes

1. **Confusing storage location with collection source.** Putting "PostgreSQL" in the source column does not explain whether email was entered by the user or sent by a partner.
2. **Looking only at visible forms.** Missing SDKs, request headers, telemetry, logs, free-text notes, and system metadata.
3. **Failing to distinguish direct source from origin.** Knowing data comes from ETL without knowing the original collection purpose.
4. **Recording one source for all fields in a table.** Missing columns enriched by partners, employees, or inferred sources.
5. **Keeping every field sent by partners.** Failing to check purpose, sharing scope, and minimal needs of the receiving app.
6. **Assuming data is "anonymous."** Inferred values, tokens, or aggregates may still allow re-identification in some contexts.
7. **Using payload copies as metadata.** The data map becomes an unintended concentration point for sensitive data.
8. **Not updating when schemas change.** An API adds a sensitive field while inventory and retention rules still use the old version.
9. **Diagramming only the main flow.** Data continues appearing in caches, backups, logs, dead-letter queues, and test environments.
10. **Lacking accountable people.** No one confirms why data is collected or addresses existing sources of unclear purpose.

## 12. Applied Exercise: Building a Collection Source Map

**Context:** A booking app provides a form with name, email, notes, and appointment time. The app uses an analytics SDK, an API from a partner sending schedule updates, a primary database, a notification system, an analytics warehouse, logs, and backups. The development team says "the data source is the appointments database."

**Tasks:**

1. List at least four different collection or generation sources, distinguishing origin and ingress point.
2. For each source, record main fields, purpose, owner, preliminary classification, and data destinations.
3. Draw data flows from each source to database, messages/events, analytics, logs, and backups; clearly show system boundaries.
4. Propose data that can be removed from the form, SDK, or logs if unneeded for defined purposes.
5. Indicate which fields may have different retention and how to find copies when receiving a deletion request.
6. Choose three tests that can prove the mapping reflects actual collection behavior.

**Solution guidance:** The direct source is the booker via the form; automated sources may include SDK and server telemetry; indirect source is the partner API; generated sources are appointment status or analytics metrics. Do not treat the database as the original origin. The free-text notes field risks containing unexpected sensitive data, so review whether it is truly needed and control where it is written and who views it. The SDK should restrict attributes, logs must not contain personal payloads, and copies must have appropriate source mapping, purpose, and retention.

**Remember:** Identifying **collection sources** is the step describing *where data comes from and why it is received*, alongside where it is stored and where it goes next. Linking origin, ingress point, asset, data fields, owner, purpose, classification, and lineage turns the data map into the foundation for collecting less, sharing within scope, masking data when needed, and handling retention/deletion across the entire lifecycle.
