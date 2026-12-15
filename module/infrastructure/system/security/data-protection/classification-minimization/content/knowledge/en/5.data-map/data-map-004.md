# Processing Points on the Data Map: Identifying Where Data Is Used, Transformed, and Shared

## 1. What Is a Processing Point?

In the **Data map** chapter, a data map does not just list where data is stored. The map must also indicate **the points where data is received, read, modified, combined, filtered, exported, transmitted, logged, or deleted**. Locations or steps executing those operations are called **data processing points**.

A **processing point** is an identifiable component or business step through which data undergoes one or more purposeful operations. A processing point can be an input screen, API, business service, pipeline transformation, query statement, event handler, reporting system, backup task, or manual CSV export. This point may **store** data, though having a dedicated data store is not mandatory.

For instance, an order passes through processing points: API receiving address → order validation service → database → queue emitting events → adapter sending data to shipping carrier. In the same flow are often-missed points: request-logging middleware, tracing systems, backup jobs, report export tools, test datasets, and restore operations.

**The purpose of recording processing points** is to know **where, by whom, why, and in what form** data is used, and how it must be controlled. From there, classification, data minimization, masking, sharing restrictions, retention, and deletion can be checked across the entire lifecycle.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, identifying processing points bridges **data inventory and sensitivity labeling** with **policy enforcement at each location where data could be exposed or duplicated**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish processing points, storage locations, and data flows on a data map.
2. Identify primary, secondary, and easily overlooked processing points in multi-service systems.
3. Record metadata for input, operation, output, purpose, owner, and safeguards for each point.
4. Use the data map to evaluate excess collection points, places needing masking, sharing boundaries, and retention/deletion conditions.
5. Verify processing points in the map using technical evidence and update them when data flows change.

## 2. Distinguishing Processing Points, Storage Points, and Transmission Flows

Three concepts are related but must be clearly represented so risks are not missed.

| Concept | Role on the Map | Example | Question to Answer |
| --- | --- | --- | --- |
| **Processing point** | Place where operations are performed on data. | API validating requests, job merging records, service generating shipping labels. | How is data operated on and why? |
| **Data store** | Place where data persists temporarily or long-term. | Database, object storage, cache, index, backup, exported file. | What data is stored, kept how long, who can read it? |
| **Data flow** | Data transfer relationship between points. | HTTP request, queue message, SFTP file, data pushed to BI. | Which fields pass through, to which party, and across which trust boundary? |

One component can play multiple roles. A database is a storage point, and simultaneously a processing point when executing join and filter queries. An API may merely forward data, yet when authenticating, validating fields, or converting DTOs, it is also a processing point. A queue temporarily stores messages; a consumer may transform and copy the payload into another store.

### When to Split into Two Processing Points?

Split when **purpose, access permissions, data types, responsibilities, trust boundaries, or control enforcement methods change significantly**. For example, an order-receiving service can be modeled as two points: the input validation step and the step sending shipping details out to a partner. The two steps differ in permitted data and recipients.

Conversely, do not draw every internal function as a node if they share the same responsibility, purpose, and protection conditions. The granularity of a data map must be **sufficient to decide and verify controls**, not aimed at copying the entire source code structure.

## 3. Common Processing Point Categories

| Category | Illustrative Processing Points | Common Risks | Types of Decisions Needed |
| --- | --- | --- | --- |
| **Collection** | Registration form, order creation API, data-receiving webhook. | Collecting extra fields, entering info outside purpose. | Required fields, purpose, schema checks, and input limits. |
| **Validation and normalization** | Validators, address normalization, account matching. | Combining sources increases identifiability; errors corrupt data. | Access scope, accuracy, added fields, and records to keep. |
| **Business processing** | Order creation, fee calculation, determining assigned orders. | Over-privileged view/edit; acting on unrelated records. | Permissions by role, object, and purpose. |
| **Transformation/aggregation** | ETL/ELT, masking, aggregation, anonymization pipelines. | Intermediate data remains identifiable; joining tables raises sensitivity. | Minimal inputs, output assessment, permissions, and lifespan of temp data. |
| **Sharing/transmission** | Partner APIs, CSV exports, message publishers. | Sending too many fields or too broad a set of subjects. | Allowed field/record lists, recipients, onward usage terms. |
| **Lookup/display** | Dashboards, support pages, search APIs. | Exposing full fields or more records than needed. | Projection, masking, row filtering, and export limits. |
| **Observability/diagnostics** | HTTP access logs, tracing, error reports, APM. | Tokens and personal data appearing in logs. | Record only needed metadata, redact before writing, read access, and retention. |
| **Storage, backup, recovery** | Backup jobs, snapshots, cache writers, restore processes. | Duplicating sensitive info, restoring expired data. | Copy protection, retention cycle, restore permissions, and post-restore handling. |
| **Testing/development** | Data seeding, dump imports, fixture generation pipelines. | Production data or secrets leaking to weaker environments. | Prefer synthetic data or assessed de-identification. |
| **End of lifecycle** | Deletion jobs, anonymization, cache clearing, export cancellation. | Incomplete deletion across systems or deleting while valid obligations remain. | Retention rules, deletion scope, error tracking, and exceptions. |

Points in the table do not always correspond to dedicated services. A scheduled task or manual admin action can be a critical processing point if it accesses sensitive data or creates copies.

## 4. Example Map: Delivery Information Flow

Suppose a sales application collects recipient info, records an order, sends data to a shipping partner, and generates reports of orders by province. The data map must indicate both **primary** and **secondary** flows.

~~~mermaid
flowchart LR
    U["Customer enters address"] --> A["P1: Ingress API"]
    A --> V["P2: Validate and create order"]
    V --> D[("S1: Order DB")]
    D --> Q["P3: Create shipping event"]
    Q --> M[("S2: Queue")]
    M --> P["P4: Shipping adapter"]
    P --> X["Delivery partner"]
    D --> T["P5: Aggregate by province"]
    T --> R[("S3: Reports")]
    A -. "Selective logging" .-> L[("S4: Log/Tracing")]
    V -. "Selective logging" .-> L
    D -. "Backup" .-> B[("S5: Backup")]
    D -. "Test data per policy" .-> E["P6: Generate test data"]
    E --> Z[("S6: Test environment")]
    D --> H["P7: Retention / deletion"]
~~~

Notation in the diagram: **P** is processing point; **S** is storage location. Dashed lines illustrate secondary channels. The diagram is only an example model: to complete a real data map, specify inputs/outputs, data fields, recipients, and protection conditions at each node and link.

### Seven Processing Points Must Answer Different Questions

| Point | Input Data | Operation | Output Data and Focus Controls |
| --- | --- | --- | --- |
| **P1 – Ingress API** | Order and delivery info sent by client. | Schema check, sender authentication, strip/reject unneeded fields. | Forward only permitted fields; restrict logging request bodies. |
| **P2 – Order creation** | Validated fields and user context. | Apply business rules, bind data to order, save. | Write only data needed for order processing; ensure edit permissions and integrity. |
| **P3 – Event creation** | Order info from trusted source. | Select records and fields to put into message. | Do not put the entire customer object into the queue by default. |
| **P4 – Shipping adapter** | Delivery info of orders needing shipment. | Verify recipient, build payload per contract. | Share only fields needed for delivery, via appropriate channel; bind purpose. |
| **P5 – Aggregation** | Status, delivery times, provinces of relevant orders. | Filter period, group, and count. | Limit personal data in intermediate tables; assess personal inference risks. |
| **P6 – Test data generation** | Schema templates/business rules or permitted source data. | Generate synthetic data, de-identify when approved. | Do not duplicate raw production data and secrets into test. |
| **P7 – Retention/deletion** | Records meeting expiration conditions per policy. | Delete, anonymize, or handle per approved rules. | Cover primary copy, indices, caches, temp data, and backup/restore handling. |

**Key observation:** Both P3 and P4 relate to sending data outward, but P3 may create internal messages while P4 crosses the boundary to a partner. Therefore, permissions, permitted fields, recipient identity, and usage limits for each point must be evaluated separately.

## 5. Metadata to Record for Each Processing Point

A processing point is not adequately described merely by the name "Order Service." Its record should show **purpose, inputs, actions, outputs, responsible parties, labels, and controls**.

| Metadata Field | Corresponding Question |
| --- | --- |
| **point_id, point_name, type** | Which processing point, which group, and does it have a stable ID? |
| **system, environment** | Inside which application, service, and environment? |
| **business_purpose** | Why does the business function need to operate on the data? |
| **owner, technical_operator** | Who confirms purpose/policy, who operates the processing point? |
| **input_assets, fields, classification** | What data enters, which fields, labels, and rationale? |
| **operation** | Collect, read, filter, join, mask, aggregate, transmit, back up, or delete? |
| **output_assets, recipients** | Where does data go, who/which system can receive it? |
| **trust_boundary** | Does it cross environments, privilege domains, or organizational boundaries? |
| **allowed_scope** | Limits on records, fields, subjects, granularity, and time range? |
| **controls** | Access control, encryption, log filtering, export limits, retention, monitoring? |
| **retention, copies** | How long does intermediate/output data persist and where else do copies exist? |
| **evidence, review_trigger** | Which config snippets, API contracts, tests, or events prove/require review? |

### Example Record for the Shipping Adapter

~~~yaml
# Illustrative data map metadata, not an automatically enforced configuration.
point_id: p4.delivery_provider_adapter
point_name: Send shipping details
type: outbound_data_transfer
system: shipping_integration
environment: production
business_purpose: fulfill_assigned_orders
business_owner: order_operations
technical_operator: integration_team
input:
  asset: order.shipping_contacts
  classification: confidential
  fields:
    - order_reference
    - recipient_name
    - delivery_phone
    - delivery_address
  row_scope: orders_assigned_to_approved_provider
operation:
  - select_required_fields
  - map_to_provider_contract
  - send_over_approved_channel
output:
  recipient: contracted_delivery_provider
  permitted_use: delivery_and_related_support
trust_boundary: internal_to_external_provider
controls:
  - authorized_service_identity
  - approved_recipient
  - minimal_payload
  - secure_transport
  - no_contact_details_in_logs
retention_ref: approved_delivery_data_schedule
evidence:
  - provider_payload_contract
  - authorization_test
  - logging_test
review_triggers:
  - recipient_change
  - new_field
  - purpose_change
~~~

Fields in the example are descriptive and must be adapted to real governance systems. Specifically, **a YAML record does not block data by itself**; controls must be enforced in code, configuration, contracts, and operational procedures.

## 6. Connecting Processing Points to Classification Labels and Minimization

When a processing point receives **Confidential** data, the source label helps determine the level of caution. However, specific policy also depends on operation, purpose, and recipient. The following question sequence can be used:

1. **Does this data need to be processed?** If the feature does not need it, prefer not collecting or not sending it to that point.
2. **Which fields and records are needed?** Select minimal fields, filter by required subjects and time range.
3. **Are full values needed?** If only for statistics, consider aggregation; if only for verification, consider masking on display.
4. **Is data combined and increasing sensitivity?** Review re-identification capability, even if individual fields are non-sensitive.
5. **Does the receiving point have valid permissions and purpose?** Authorize by action, role, subject, and context.
6. **Are copies generated?** Record caches, temporary tables, queues, logs, exported files, and backups.
7. **When must processing end?** Define storage/deletion schedules for intermediate and output data per policy.

### Example: Same Source, Two Different Decisions

From an orders table containing **name, phone, address, province, delivery time, status**:

- The **shipping label creation** point receives contact details and address for orders assigned to an approved partner, within the scope necessary for delivery.
- The **on-time delivery rate by province report** point needs only province, timestamps, and status needed for calculation; it does not need name, phone, or detailed address.

If both points receive the full customer record and "just use a few fields," risk still increases because intermediate systems and logs may retain unneeded data. **Minimization should happen before or right at the data transfer boundary**, rather than merely hiding fields on the final screen.

### Derived Data Needs Re-Assessment

A join point combining email with purchase history can create a dataset more sensitive than each table individually. An aggregation point may reduce granularity, yet groups with few individuals sometimes allow guessing personal information. Thus, the data map needs to record **the label and assessment rationale for the output**, rather than automatically copying or automatically downgrading labels.

## 7. Which Specific Controls Go at Which Processing Points?

| Point / Boundary | Priority Controls to Consider | Verification Method |
| --- | --- | --- |
| **Forms and receiving APIs** | Field allowlist; schema check; authentication/authorization; strip out-of-purpose data. | Send request with extra fields, verify data is not unexpectedly stored. |
| **Data read/write services** | Object- and action-level permissions; column/record limits; modification checks. | Try an account not owning the order, verify API denies access. |
| **Transformers / ETL / reports** | Strip unneeded identifiers; time filtering; check outputs and temp data. | Reconcile schemas and payloads before/after transformation. |
| **Queues and event producers** | Minimal payloads; consumer restrictions; message retention. | Inspect sample messages and valid consumer lists. |
| **External APIs/exports** | Sender/receiver authentication; field allowlists; recipient scope and onward sharing rights. | Inspect payloads, permission configs, and integration approval records. |
| **Support UI / search** | Masking and detailed-view authorization; export limits. | Use different roles to test display and downloading. |
| **Logging/tracing** | Field allowlist, secret filtering, read permission limits, and retention periods. | Use recognizable dummy values, search in logs and tracing. |
| **Backup/restore** | Restricted access, storage protection, retention cycle, and restore procedures. | Inspect backup configs and restore/expired-data-handling scenarios. |
| **Test data pipelines** | Use synthetic data or assessed de-identified data; no real secrets. | Inspect seed data, access permissions, and retention duration. |
| **Retention / deletion jobs** | Expiration conditions, valid exceptions, handling all necessary copies. | Monitor jobs, processed record counts, errors, and reconciliation results. |

**Note:** "encrypt everywhere" or "hide column names" is not enough to answer who may use data and why. Similarly, a "Restricted" label on a file does not prevent copying the file to another bucket if the export point does not check policy.

## 8. Trust Boundaries and Hidden Processing Points

The data map should mark a **trust boundary** where people, systems, environments, or organizations with different privilege domains begin receiving data:

- Browser/client → backend: data from untrusted sources enters the system.
- Internal service → third party: change of receiving entity and usage terms.
- Production → development/test: change of environment, accessors, and purpose.
- Primary database → analytics warehouse: change of users, operations, and retention period.
- Business service → logging/APM/monitoring: data may be written into monitoring systems with separate permissions.
- Live system → backup: creates copies with separate storage and restore procedures.

In particular, **hidden processing points** emerge when data copies are generated without the business team actively naming them. For example:

1. Reverse proxies logging headers containing authentication info or query strings containing personal info.
2. Frameworks logging stack traces alongside request bodies on errors.
3. ETL tasks creating temporary tables and forgetting to drop them after completion.
4. Services automatically retrying and placing full payloads into dead-letter queues.
5. Employees exporting CSVs for analysis on local machines or collaboration services.
6. Support tools creating screenshots, attachments, or snapshots.
7. Restores bringing back records previously deleted in the live system.

These points must be recorded on the map when they actually exist, along with operators and safeguards. **Do not assume every system has the same hidden processing points**; verify via configurations, observations, or discussions with management teams.

## 9. How to Survey and Map Real Processing Points

### Step 1: Choose a Survey Scope and Objective

Start from a **use case**, such as "delivery processing." Identify input data, expected outputs, and systems in scope. Scope can expand gradually; do not pick only databases just because they are easiest to find.

### Step 2: Trace the Path from Creation to End

Find data entry points, APIs/services, DBs, queues, batch jobs, reports, partners, logs, test, and backups. Interview business owners, stewards, developers, operations, and security when needed. For each transmission path, determine **fields sent and real recipients**.

### Step 3: Record Input → Operation → Output for Each Point

Do not just write "service A uses customer data." Know **which fields** service A reads, **which records** it processes, whether it transforms or combines, and where results go. If unverified, record "unverified" status and the contact needed for confirmation.

### Step 4: Attach Owners, Labels, and Processing Decisions

Data owners confirm purposes, labels, and sharing limits per authority; custodians specify implementation, storage locations, and copies. Personal data or cases exceeding authority must be evaluated per applicable policies and obligations.

### Step 5: Mark Controls and Gaps

At each point, record **required measures**, **implemented mechanisms**, and **evidence**. For example: "Logs must not record addresses" is the requirement; "logger accepts only a field allowlist" is the mechanism; "live check with dummy data finds no addresses" is the evidence.

### Step 6: Verify and Manage Changes

Compare the diagram against API contracts, schemas, queue rules, pipelines, log configs, backups, and test data samples. Set review triggers when adding fields, changing purposes, adding consumers, partners, jobs, storage systems, or retention schedules.

## 10. Outputs of an Assessable Data Map

A map can be stored as diagrams and linked metadata tables. **Diagrams show relationships; tables help inspect each point and transmission path**. Example minimal table:

| Point ID | Action | Purpose | Input → Output | Owner / Recipient | Control / Status |
| --- | --- | --- | --- | --- | --- |
| P1 | Receive and validate | Create order | Form → valid request | Order operations | Schema allowlist; need to check error logs. |
| P3 | Select fields for event | Trigger delivery | Order DB → queue | Integration team | Minimal payload; message contract exists. |
| P4 | Transfer data | Deliver order | Queue → partner | Order operations / carrier | Order and field limits; need to verify onward sharing terms. |
| P5 | Aggregate | Report by province | Order DB → stats table | Analytics owner | Drop identifiers; need to check small groups. |
| P7 | Handle expiration | Enforce retention | DB/copies → delete or handle per policy | Data owner and custodian | Scheduled; need to reconcile caches and restores. |

Statuses like "needs checking" are **real governance gaps** requiring assignment and resolution, rather than self-marking "protected" without evidence.

### Map Quality Check

A reliable data map should answer these questions:

1. Can you locate where sensitive data is **first** received and **last** retained?
2. Are points creating derived data, sending externally, and creating copies visible?
3. Does each point have inputs, operations, outputs, purpose, and an accountable person?
4. Do classification labels travel with data to recipients; are outputs re-assessed when needed?
5. Is there a clear rationale for every field, record, time window, and recipient?
6. Are paths for logs, backups, test data, export files, and caches identified?
7. Are controls and enforcement evidence present at key boundaries?
8. Is it known when data expires and which point is responsible for deleting or handling copies?
9. When APIs, consumers, or partners are added, does someone update the map and review policies?

## 11. Common Mistakes

| Mistake | Problem | How to Improve |
| --- | --- | --- |
| Drawing only databases and servers. | Cannot see how data is used, transformed, or shared. | Add processing points and operation labels on flows. |
| Treating all steps inside a service identically. | Ignores differences between internal reads and partner exports. | Split where purpose, permissions, recipients, or controls change. |
| Drawing every tiny function as a node. | Map becomes overly complex and hard to use for decisions. | Group operations sharing the same purpose and protection conditions. |
| Omitting logs and copies. | Believing deletion/protection is complete while data stays in secondary channels. | Inventory observability, caches, backups, test, and exported files. |
| Keeping source data labels for all outputs without assessment. | Misses increased sensitivity risks from joins or inferring info from stats. | Assess outputs in actual context. |
| Treating UI masking as data removal. | APIs and intermediate stores still hold full values. | Enforce field/record filtering at appropriate layers, check permissions. |
| Documenting controls without verifying. | Diagram and actual system diverge. | Record mechanisms, accountable owners, and technical evidence. |
| Not updating after product changes. | Map becomes outdated, missing new receiving points. | Tie data map review into schema/integration change processes. |

## 12. Practice Exercise: Identifying Missing Processing Points

**Scenario.** A team is building a data map for an appointment booking app. The current map has only the nodes "Mobile app", "Appointment API", "Database", and "SMS provider". Users enter name, phone number, request details, and appointment time. The development team also has a dashboard, application logs, daily backups, and a staging environment for testing.

Do the following:

1. List at least eight processing points or copy-creating points to survey, including secondary channels.
2. For each point, identify input → operation → output, purpose, operator, and recipient.
3. Propose which fields are needed for sending appointment reminder messages; which fields do not need to be sent to the SMS provider.
4. Mark trust boundaries and places where authorization, masking, logs, staging data, and retention must be checked.
5. State three pieces of technical evidence used to verify the data map accurately reflects the live system.

### Analysis Guidance

Points to survey may include: collection form; API validating schema; service storing appointments; service generating reminder messages; SMS sending adapter; dashboard page reading appointments; logger/tracer; backup job; staging data preparation pipeline; and appointment expiration job. Depending on actual architecture, some points may reside in the same service or some may not exist.

For the reminder flow, usually only contact details and minimal reminder content tied to the exact appointment are needed. Do not send full request details or user history to the SMS provider by default. If request details contain sensitive information, determine display purpose and scope, logs, test data, and deletion schedule. For staging, prefer synthetic or appropriately assessed de-identified data; for backups, record retention duration and post-restore handling.

**Example evidence:** inspect API contracts and sample payloads with dummy data, check logs/tracing with marker values, test permissions using an account unrelated to the appointment, review backup configs and retention task results.

## 13. Key Takeaway

**Processing points are the unit that turns a data map from a "where data sits" diagram into a "what is done to data, why, and who receives it" map.** When each point has clear inputs, operations, outputs, owner, sensitivity labels, purpose, and controls, learners can find where to reduce collection, filter fields, mask, limit sharing, protect logs and copies, and apply retention or deletion. A good data map must be verified with actual flow data and updated whenever processing points or usage conditions change.
