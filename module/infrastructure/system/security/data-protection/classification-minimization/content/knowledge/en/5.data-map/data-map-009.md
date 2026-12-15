# Data Recipients

## 1. Who Is a Data Recipient and Why Must We Map Them?

In a **data map**, a **data recipient** is an individual, group, system, unit, or organization to which data is **transmitted, granted access, displayed, exported, or provided** to perform a specific activity. A recipient may be within the same organization, belong to a separate legal entity, or be a service provider contracted to process data.

For example, when a buyer completes an order, data may move from the order system to payment services, shipping carriers, support teams, analytics platforms, or notification providers. Each recipient needs **a different dataset**, for **a different purpose**, and for an **appropriate duration**.

This document belongs to the **Data map** topic within data protection, classification, and minimization activities. The focus is pinpointing *who receives what data, from where, via which channel, for what purpose, whether onward transfer is allowed, and when data must be processed/deleted*. The recipient map forms the basis for designing masking, collection limits, sharing restrictions, retention, log controls, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Distinguish **recipient**, **destination system**, **authorized accessor**, **processor acting on behalf**, **party deciding purposes**, and **onward recipient** per activity.
- Create a **recipient register** linked to datasets, data flows, sensitivity labels, processing purposes, and data locations.
- Design a **minimal sharing matrix** at field, row/record, and time levels.
- Review direct, indirect, and unintended sharing paths: ETL, webhooks, exports, logs, backups, support tools, and test environments.
- Place controls for permissions, encryption, masking, retention, access revocation, and data handling when purposes end.
- Recognize **onward transfer** risks (a recipient forwarding to another party) and update lineage when sources, recipients, or purposes change.

### Distinguishing Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Data source** | Place where data is created or retrieved | `orders` table in transactional database |
| **Data recipient** | Party receiving or able to view data in a specific flow | Delivery carrier receiving shipping info |
| **Destination** | System/resource data moves to; may just be a storage location | Shipping API, notification topic, export bucket |
| **Data owner** | Business owner accountable for dataset governance | Order operations team |
| **Custodian/operator** | Unit operating and safeguarding resources | Database/cloud administration team |
| **Processor** | Party processing data per another party's purpose/instructions, if under that relationship model | Notification provider under contract |
| **Party deciding purpose/means** | Entity deciding processing activity within its responsibility scope | Enterprise deciding order processing |
| **Onward recipient** | Subsequent recipient to whom an initial recipient transfers data | Subcontractor of a shipping carrier |

Governance or legal roles must be determined by **actual operations and applicable regulations**. Do not assume every partner is a "processor", or every internal department has the right to use data for any purpose. One organization may hold different roles across different processing activities.

## 2. What Problems Does a Recipient Map Solve?

A table recording only `customer.email: Restricted` answers sensitivity level, yet fails to answer:

- Which services may receive email?
- May support staff view the full email or only a partially masked version?
- May the email provider use recipient addresses for its own purposes?
- Does the shipping partner need date of birth, purchase history, or payment tokens?
- When users change contact choices or when the purpose completes, who must update or delete data?
- Is data written into logs, copies, BI platforms, error queues, or transferred to subcontractors?

Without a data map at the **recipient and flow** level, an organization might enable storage encryption while still oversharing data via APIs or exported files. Classification must accompany **limits on recipients, data types, purposes, scope, duration, and onward transferability**.

A foundational rule:

> Provide each recipient only the portion of data necessary to fulfill a **defined and permitted purpose**, on the right records and within the necessary timeframe.

For personal data, assess processing basis and applicable obligations for the sharing flow. Do not infer sharing validity just because two systems belong to the same organization or already have a commercial contract.

## 3. Categorizing Recipients by Boundary and Purpose

Recipients can be viewed along **two independent axes**: organizational/technical boundaries and processing role per purpose.

| Recipient Group | Example | What to Verify |
|---|---|---|
| **Internal services** | Identity Service, Order Service, Notification Service | Permitted tasks, service permissions, and minimal data |
| **Internal personnel** | Customer support, fraud operations, finance | Job roles, record/order-scoped rights, audit |
| **Analytics teams** | BI, data science, management reporting | Are personal identifiers needed; do aggregated data pose inference risks |
| **Affiliates/other legal entities** | Units within a corporate group | Legal entity, purpose, agreements, and processing boundaries |
| **Service providers** | Email, SMS, cloud, helpdesk, shipping | Field catalog, usage rights, processing locations, subcontractors |
| **Partners with independent purposes** | Commercial partners receiving data under agreement | Separate responsibilities, permission scope, transparency, and onward conditions |
| **Competent authorities** | Recipients under valid requests | Authority verification, request scope, approval, and audit trail |
| **Data subject themselves** | Users downloading their own account information | Subject authentication, data scope, download channel protection |
| **Automated systems/operational targets** | Queues, caches, log collectors, monitoring | Who actually views/exploits data at destination, retention, and onward flows |

**A destination system is not always an independent legal recipient.** For instance, a queue is an intermediate resource; the consumers or provider operating the queue determine access rights. Still, queues must be recorded on the map because they can contain and duplicate data.

### 3.1. Direct Recipients and Indirect Recipients

Example of an app calling a shipping API:

1. **Order → Delivery Adapter:** internal service receives address and phone number.
2. **Delivery Adapter → Carrier A:** carrier receives data to deliver the order.
3. **Carrier A → Sub-delivery unit:** may be an *onward recipient*.
4. **Delivery Adapter → Log/APM:** if logging request bodies, observability also receives an unintended copy.

Both primary flows and supporting copies must be assessed. You cannot conclude "only Carrier A receives data" from an outbound API configuration.

### 3.2. Recurring Recipients and Event-Driven Recipients

- **Recurring:** daily sync to accounting system, hourly ETL batch runs, event streams.
- **Event-driven:** order confirmed, user requests data export, staff escalates support ticket, incident requiring investigation.
- **Exceptional:** temporary access for incident handling, valid requests from competent authorities, approved testing.

The inventory process must record **when flows occur** and who approves. Temporary flows can become long-term risks if export files, access accounts, or copies are not revoked afterward.

## 4. Minimal Data for Each Recipient

The concept "recipient needs customer profile" is too broad. Describe needed fields, source, purpose, and viewing conditions.

Suppose the system has:

~~~text
customers(customer_id, full_name, email, phone, birth_date, marketing_opt_in)
orders(order_id, customer_id, delivery_address, total_amount, status, placed_at)
payment_methods(customer_id, payment_token)
~~~

A suggested sharing matrix is as follows:

| Recipient / Task | Needed Fields or Outputs | What Should Not Be Sent |
|---|---|---|
| **Carrier A – deliver active order** | Reference `order_id`, recipient/name, contact number, delivery address, delivery notes when needed | Date of birth, marketing preferences, purchase history, payment tokens |
| **Notification Service – transaction notices** | Email or chosen channel, event ID, order ID, and necessary notification content | Full delivery address, payment tokens, entire profile |
| **Support staff – check status** | Order ID, status, and masked verification hints if needed | Full email/phone number by default, payment data |
| **BI team – monthly revenue** | Month, sufficiently broad region, order count, total revenue | Name, email, phone, specific address |
| **Payment service** | Request ID, amount, currency, and token/reference needed for payment flow | Date of birth, delivery address when unrequired by payment method |
| **Marketing provider** | Contact details eligible per approved purpose, relevant contact preference scope | Order records and other sensitive data unneeded for campaigns |

This is a technical learning example. Fields that must be provided in practice depend on business operations and applicable obligations. The `marketing_opt_in` field is not unlimited sharing permission: verify which **purposes, channels, and recipients** this preference covers, plus update processes when preferences change.

A minimization assessment method:

1. For each field, write a sentence *"The recipient needs this value to perform action X"*.
2. If necessity cannot be proven, **drop the field** from the payload.
3. If only condition confirmation is needed, send **eligibility result** instead of raw data; e.g., `age_eligible` instead of full birth date when appropriate.
4. If only statistics are needed, send **aggregated results** with small-group and inference controls.
5. If only verification is needed, send **masked hints** and verify at the source system instead of providing full data.
6. Clearly define which records may be received: one order, one tenant, one time window; do not grant the whole dataset just because the API supports bulk queries.

## 5. Building a Recipient Register and Linking to the Data Map

A **recipient register** is a catalog of recipients at the organizational/system and role level. A **transfer/flow record** is a record for each specific sharing flow. Separating the two layers allows one recipient to have multiple purposes, field sets, and retention durations.

### 5.1. Recipient Metadata

| Field | Description |
|---|---|
| `recipient_id` | Stable identifier, independent of display name |
| `name` / `type` | Recipient name, category (internal/partner/system/user) |
| `legal_entity_ref` | Reference to legal entity or accountable unit when relevant |
| `role_per_activity` | Role per activity, avoiding a single fixed legal label |
| `business_owner` / `technical_owner` | Accountable business and operational owners |
| `service_location_ref` | Reference to storage/processing locations and environments; mark needs verification if unknown |
| `contract_or_policy_ref` | Agreements, sharing policies, corresponding protection requirements |
| `subrecipient_policy` | Onward transfer conditions; subcontractor list/lookup source if any |
| `contact_for_incidents` | Contact point for incidents, deletion requests, permission changes |
| `verification` | Evidence source, timestamp, and confirmer |

Do not put passwords, API tokens, or unnecessary personal contact info into the catalog. The recipient register itself can reveal system topologies, vendors, and sensitive flows, so it requires appropriate access control.

### 5.2. Flow Metadata

| Field | Meaning / Example |
|---|---|
| `flow_id` | Unique code for the flow |
| `source_dataset` / `source_location` | Source dataset and location |
| `recipient_id` / `destination_location` | Recipient and destination endpoint/resource |
| `purpose` / `policy_basis_ref` | Purpose and policy/basis to reference |
| `data_categories` / `fields` | Information types, permitted fields |
| `classification` | Label of output content after transformation; not just source table label |
| `record_scope` | Records/tenants/orders permitted for export |
| `trigger` / `frequency` | When transmitted and frequency |
| `transformation` | Column drop, masking, aggregation, tokenization, or field encryption |
| `transport` / `access_control` | Transport protection and authentication/authorization |
| `location_and_transfer_review` | Processing locations, onward recipients, boundary checks |
| `recipient_retention_ref` | Retention policy at recipient |
| `deletion_and_revocation` | Deletion or revocation when purpose ends |
| `audit_evidence` / `last_reviewed` | Verification evidence and review timestamp |
| `status` / `unresolved_items` | Active, retired, pending review; unverified gaps |

**One recipient can appear in multiple flow records.** For example, the same email provider handling order notifications and marketing content may differ in purpose, data fields, sending conditions, and lifecycle. Do not lump them into "provider receives email" and ignore those differences.

### 5.3. YAML Example Describing a Flow

This is an illustrative documentation metadata example, not a setup configuration for a specific tool or law:

~~~yaml
flow_id: fulfillment-to-carrier-a
source:
  dataset: commerce.orders
  location_ref: loc-orders-primary
recipient:
  recipient_id: carrier-a
  type: external_service_provider
  role_for_activity: delivery_service
  destination_ref: loc-carrier-a-api
  location_status: needs_verification
purpose: order_delivery
policy_basis_ref: policies/sharing/order-delivery
classification: restricted
data:
  fields:
    - order_id
    - recipient_name
    - contact_phone
    - delivery_address
  record_scope: active_delivery_orders_only
  transform: select_required_fields
trigger: shipment_created
transport:
  protocol: https
  authentication: service_identity
  encryption_in_transit: required
controls:
  bulk_export: denied
  purpose_bound_access: required
  request_logging: metadata_only
  onward_transfer: approved_scope_only
recipient_lifecycle:
  retention_ref: policies/recipients/carrier-delivery
  deletion_trigger: purpose_complete_subject_to_obligations
  deletion_confirmation: required_when_applicable
governance:
  business_owner: fulfillment-team
  technical_owner: integration-team
  last_reviewed: 2026-11-30
  evidence_ref: reviews/fulfillment-to-carrier-a
status: active
~~~

Codes like `loc-...` and `policies/...` are hypothetical references. In real systems, resolve them to valid resources, documents, and evidence. Status `needs_verification` must be kept as an open item rather than guessing a vendor's data storage location.

## 6. Representing Recipients in Data Flow Diagrams

A data map is valuable when representing **sender → transmission medium → recipient → onward recipient or generated copies**.

~~~mermaid
flowchart LR
    USER["Customer"] --> API["Orders API"]
    API --> DB[("Orders DB")]
    API --> DEL["Delivery Adapter"]
    DEL --> CAR["Carrier A<br/>external recipient"]
    CAR -. "Must assess onward transfer" .-> SUB["Subcontractor<br/>if any"]
    API --> PAY["Payment Service"]
    PAY --> PSP["Payment Provider"]
    API --> MSG["Notification Queue"]
    MSG --> NOTI["Notification Service"]
    NOTI --> EMAIL["Email Provider"]
    DB --> ETL["ETL: strip excess data"]
    ETL --> BI["Warehouse/BI<br/>analytics recipient"]
    API --> OBS["Log/APM<br/>metadata only"]
~~~

To read the diagram accurately, distinguish:

- **Primary flow:** payloads needed for delivery, payment, notifications.
- **Derived flow:** analytics from database, potentially creating new datasets with new labels.
- **Onward recipients:** providers or subcontractors receiving onward after the sharing step.
- **Operational targets:** queues, logs, telemetry that may hold copies or allow others access.

The diagram is only a starting point. Each arrow must tie to a **flow_id** and minimal data on the edge. In practice, one "Orders API → Delivery Adapter" edge might carry multiple event types; the inventory needs to separate flows with differing purposes and scopes.

### 6.1. Data Edge Matrix

| Source → Recipient | Trigger | Properly Scoped Payload | Controls Needed |
|---|---|---|---|
| `Orders API → Delivery Adapter` | Create shipment | Order ID, delivery info | Per-order rights, do not carry shopping history |
| `Delivery Adapter → Carrier A` | Place delivery request | Minimal delivery data | Receiver authentication, check onward transfer |
| `Order Service → Payment Provider` | Payment | Reference, amount, token if needed | Isolate payment scope, do not export excess data |
| `Orders DB → BI pipeline` | Periodic aggregation | Month/day, region, transaction value per design | Column and small-group limits, pipeline audit |
| `Notification Service → Email Provider` | Order notice | Recipient address, content to send | Control purpose and template/log data |
| `Orders API → APM` | Trace/error | Correlation ID, status, permitted latency | No request body/secret logging, log retention |

Evaluate **re-identification capability** when joining multiple flows. A BI dataset without emails can still expose personal info if join keys, exact timestamps, or overly small groups exist.

## 7. Process to Discover and Verify Recipients

### Step 1: From Source Data, Find Every Output

Start with data classified at a sensitivity level needing tracking (e.g., `customers.email` or `orders.delivery_address`). List all paths that can transmit or grant access:

- Outbound APIs, webhooks, event publishers, message queues, and consumers.
- Batch/ETL tasks, warehouse/BI connections, replication, and syncs.
- Export files, CSVs, emailed reports, file-sharing areas.
- CRM, helpdesk, notification, advertising, shipping, and payment platforms.
- Query permissions of internal teams, support tools, and service accounts.
- Logs, traces, APM, alerts, dashboards, backups, or test environments.
- Vendor integrations that may have subcontractors or forwarding services.

Reading only current code configs can miss legacy exports, files on employee machines, or flows declared via a SaaS UI. Combine multiple evidence sources to verify.

### Step 2: From Recipients, Back-Check Data Currently Held

For each partner or destination system, confirm:

1. Which datasets are received, via which API/topic/file, and from which source?
2. Is broader data received than specified in the contract/purpose?
3. Are copies, backups, caches, logs, reports, or syncs to sub-providers stored?
4. Who inside the recipient can read plaintext, bulk export, or re-access after work concludes?
5. Where is storage/processing located; what is verified and what is unknown?
6. What are the retention period, deletion process, incident reporting mechanism, and accountable contact?

**Bidirectional** checking—source → destination and destination → source—helps detect data transferred beyond expectations.

### Step 3: Business Reconciliation and Allowed Scope Decision

Each flow should be evaluated by the business owner and technical custodian; for flows with sensitive data, security, legal, or data protection teams may be needed per organizational process. The outcome is a decision:

- Flow permitted with current fields/scope.
- Flow permitted **after data reduction** or increased controls.
- Flow pending clarification of purpose, responsibilities, or onward recipients.
- Flow must stop or be revoked due to lacking necessary purpose or lacking approval.

Do not treat **having a technical connection** as sufficient grounds to continue sharing. Do not treat **an existing contract** as proof that every transferred data field matches the purpose.

### Step 4: Store Evidence and Confidence Level

| Status | Meaning | Example |
|---|---|---|
| `declared` | Recipient or flow declared by project team | Integration diagram, API docs |
| `observed` | Technical evidence exists that flow operates | Route config, job, webhook, audit metadata |
| `confirmed` | Owner confirms data, purpose, and scope | Review record with evidence |
| `needs_review` | Missing purpose, recipient, location, or retention | Partner has unverified subcontractors |
| `retired_pending_cleanup` | Flow stopped yet permissions/copies remain | Unhandled API keys, CSVs, queues, or data stores |

Keep `evidence_ref`, `observed_at`, `verified_by`, and `next_review`. If you know only a partner's name without knowing where data goes, mark information missing instead of filling in a region or retention period yourself.

### Step 5: Integrate into the System Change Cycle

Re-assess flows whenever any of these changes occur: adding fields to responses, new API versions, adding webhook consumers, deploying new SaaS/partners, changing recipients or subcontractors, opening new processing regions, adding automated exports, changing purposes, changing retention, or ending contracts/connections.

## 8. Mapping Classification Labels to Recipient Controls

**Source protection labels must travel with transferred data**, then be re-assessed on outputs after transformation. Do not downgrade labels by default just for using HTTPS, database encryption, or dropping one field.

Illustrative reference policy:

| Transferred Data Tier | Typical Recipients and Cases | Protection Decisions to Consider |
|---|---|---|
| **Public** | CDN/website receiving published product descriptions | Ensure exact approved content, integrity, and publishing rights |
| **Internal** | Operational dashboards, internal systems | Authentication, authorization, export limits, log management |
| **Confidential** | Scoped analytics partners, internal finance | Purpose limits, encryption in transit/at rest, audit, and retention |
| **Restricted** | Shipping receiving addresses, notifications receiving emails, payment services receiving tokens | Constrain fields/records, permissions and duration, masking mechanisms, key management when needed, check onward recipients and deletion |

Not all personal data carries the same impact; classification depends on system traits and approved policies. A token may be low or very high sensitivity depending on whether it can execute transactions or trace back to individuals.

### 8.1. Minimizing Right at the Sharing Source

The safe approach is creating **task-scoped DTOs/views**, rather than returning the full entity and expecting the recipient to drop excess fields.

The pseudocode below illustrates a shipping payload generation flow; functions `authorize...`, `select...` are logical contracts to be implemented and tested in a concrete system:

~~~text
function createShipmentForCarrier(actor, orderId, carrierId):
    order = loadOrderAuthorizedFor(actor, orderId)

    require(order.status in ["READY_FOR_SHIPMENT", "SHIPPING"])
    requireCarrierApprovedForOrder(carrierId, order)
    requirePurposeAllowed("order_delivery", carrierId)

    payload = {
        order_reference: order.publicShippingReference,
        recipient_name: order.shippingRecipient.name,
        delivery_address: order.shippingRecipient.address,
        contact_phone: order.shippingRecipient.phone
    }

    auditMetadataOnly(actor, orderId, carrierId, "shipment_requested")
    sendToApprovedCarrierEndpoint(carrierId, payload)
~~~

Here, permissions on `orderId`, permission to send to `carrierId`, and purpose must be evaluated at **execution time**. Do not rely on caller-supplied order IDs to assume they may view all data of that order. `auditMetadataOnly` must avoid containing plaintext addresses, phone numbers, or credentials.

### 8.2. Controlling Transport Channels and Recipient Identities

TLS protects data in transit when properly implemented; **endpoint authentication, authorization, and request limits** are still required. For partner APIs, consider:

- Identity and permissions of service accounts/connection keys, rotation and revocation mechanisms.
- Permitted endpoints, certificate verification, preventing misdirected sends or exports to unlisted endpoints.
- Production/test environment separation; avoid using real data in sandbox integrations.
- Rate limits, record counts, and bulk export operations; payload format validation.
- Error handling, retries, dead-letter queues, logs, and traces not creating extra secret copies.
- Once data is decrypted at the recipient, **encryption in transit is insufficient** to control how they use it.

Do not pass confidential information via URL query strings when more suitable channels and formats can be used; URLs are frequently recorded in logs, browser histories, and intermediate systems.

### 8.3. Data Contracts for Recipients

A **data contract** between source and recipient can specify schema, purpose, data categories, labels, frequency, volume thresholds, deletion requirements, and change conditions. Example:

~~~yaml
contract_id: order-status-analytics-v1
producer: order-service
recipient: analytics-platform
purpose: monthly_sales_reporting
schema:
  month: date_month
  region_code: generalized_region
  order_count: integer
  revenue_total: decimal
prohibited_fields:
  - customer_name
  - email
  - phone
  - delivery_address
  - payment_token
controls:
  aggregation_review: required
  recipient_access_policy: analytics-aggregate-read
  schema_change_approval: required
  export_scope: approved_reports_only
lifecycle:
  retention_ref: policies/analytics-aggregate
~~~

**A data contract does not enforce policy by itself.** Pipelines/APIs or actual checks must be configured to reject prohibited fields and detect schema drift. If fields are added to the source, the contract must specify whether new fields are emitted to the recipient; the prudent default is **do not auto-expand payloads**.

## 9. Controlling Onward Transfer, Subcontractors, and Usage Rights

A common error is controlling only **tier-one recipients**. For example, an email-sending system uses provider A, yet A may use another party's infrastructure or services for delivery, log storage, or technical support. The data map needs to record:

- Is the recipient permitted to forward data, and for which purposes?
- Is the list or mechanism identifying onward recipients approved?
- Which data categories may be forwarded, within what scope?
- Have storage locations, processing, and access permissions at involved parties been assessed to the necessary extent?
- What are notification, change approval, incident response, and deletion request processes?
- Upon ending collaboration, who is responsible for confirming deletion or return of data?

Legal classification of each participant must follow actual operations and applicable laws/regulations; no single role label fits every case. Internal policy may require data processing/sharing agreements, vendor assessments, and cross-region transfer checks for certain flows.

If subcontractors or processing regions remain unverified, set status to `needs_review` with an assignee. Do not claim data "never leaves the region" just because the initial API endpoint resides in that region.

### Onward Transfer Diagram

~~~mermaid
flowchart LR
    A["Labeled data source"] -->|"Only approved fields"| B["Recipient A"]
    B -->|"If onward transfer permitted"| C["Sub-recipient B"]
    B --> D["Recipient logs / backups"]
    C --> E["B's store or service"]
    A -.-> F["Recipient register<br/>flow + purpose + retention"]
    B -.-> F
    C -.-> F
~~~

Paths to logs/backups are **data locations** needing attention even when they do not create an independent legal recipient.

## 10. Retention and Data Deletion at the Recipient Side

When the sharing purpose ends or a valid deletion request arrives, data may still persist at:

- Source system and historical tables.
- Recipient's database, cache, or queue.
- Search indices, warehouses, exported reports, CSV/Parquet files.
- Logs, traces, support systems, screenshots, and backups.
- Onward recipients' systems and personnel granted download rights.

**Retention at the source does not automatically apply at the destination.** Each recipient and each flow needs a retention policy tied to purpose and relevant obligations, along with handling when the purpose ends. Do not set an arbitrary day-count TTL across all flows.

A recipient-based deletion management process:

1. Identify relevant data/records and verify deletion conditions per policy.
2. From the data map, trace **every flow_id** and **recipient_id** that received relevant data.
3. Determine which destinations need deletion, modification, processing restriction, or continued retention under an approved exception.
4. Send requests and minimal identifying evidence to each recipient; do not expose extra sensitive data in deletion tickets.
5. Receive results, track errors, deadlines, and exceptions; handle onward recipients per agreed mechanisms.
6. Confirm handling at active locations while managing snapshots/backups per lifecycle and corresponding restore mechanisms.
7. If restoring backups, ensure recorded deletion requests are **re-applied** before returning data to active processing.
8. Update evidence and flow/location status instead of merely marking "sent deletion request email."

Example tracking statuses:

| Recipient | Status | Meaning |
|---|---|---|
| `carrier-a` | `completed_confirmed` | Response/confirmation of handling received within agreed scope |
| `email-provider` | `pending_ack` | Requested, no completion evidence yet |
| `analytics-platform` | `processing` | Job deleting/updating derived tables is running |
| `legacy-export` | `needs_investigation` | Custodians of exported copy not yet identified |
| `backup-store` | `retention_scheduled` | Handled per backup lifecycle, with safeguards on restore |

Do not consider a "data deletion" request complete for the entire system while unverified recipients or copies remain. Cases that cannot be deleted immediately due to retention obligations or technical constraints must be recorded with rationale, scope, and accountable owner.

## 11. Handling Easily Overlooked Recipients

### 11.1. Logging, APM, and Error Monitoring Tools

If `Orders API` sends raw request bodies to APM, APM has received the data, even if the original intent was purely performance monitoring. This can create extra copies containing emails, addresses, and tokens. **Avoid logging sensitive fields right at the source** or redact before data enters the pipeline; enforce retention, access control, and provider usage restrictions.

### 11.2. Test Environments and Production Copies

Production database copies to QA expand the group of people with access and the number of locations requiring deletion. Replace with synthetic or artificial data if sufficient for testing. If controlled handling of real data is unavoidable, define a clear flow covering purpose, field scope, recipients, data transformations, permissions, and lifespan.

### 11.3. Warehouses and Dashboard Viewers

An analytics warehouse may receive customer IDs while dashboards display only aggregated metrics. Examine both **intermediate storage** and **dashboard users**. People with SQL access to the warehouse can see different data than people with only dashboard view rights. The two recipient levels must be separated when assessing permissions.

### 11.4. Exports and Manually Handled Files

Files downloaded to employee machines or sent to file-sharing systems may persist after API connections close. The inventory must record actual destinations, recipients, purposes, timestamps, and revocation/deletion plans. Do not assume files inherit protection under source database policies.

### 11.5. Automated Replication and Infrastructure Boundaries

Read replicas, backups, and DR can be **copy locations** rather than new business recipients. However, operators or providers with access to copies still require recording under accountability relationships, resources, and trust boundaries. When a file exports to another cloud account/project, check who holds actual permissions there.

## 12. Detecting Drift and Testing Sharing Policies

The recipient map should not be built just once during integration deployment. Combine:

- **Schema diff / API contract checks:** detect new fields added to responses or events.
- **Field allowlists:** serialize only fields approved for each recipient.
- **Authorization tests:** prove users/services cannot fetch records belonging to other tenants or orders.
- **Outbound destination controls:** detect endpoints or destination buckets outside the catalog.
- **Configuration reviews:** inspect webhooks, connectors, ETL sinks, jobs, and accounts holding access to sensitive data.
- **Audit metadata:** log caller, recipient, operation type, timestamp, and outcome; avoid logging plaintext.
- **Retention monitors:** reconcile queue TTLs, staging tables, export files, and partner confirmations against policy.
- **Periodic reconciliation:** compare the recipient register against actual services/vendors and real flows.

Example acceptance test suite for a shipping API:

| Test Case | Expectation |
|---|---|
| Send valid order to approved carrier | Send only necessary delivery fields |
| Add `birth_date` to shared order DTO | Export contract still **does not** add this field |
| Carrier unauthorized for that order | Deny, send no payload |
| Request from another tenant's account | Deny before reading/returning sensitive data |
| API timeout/retry | No unintended duplicate transactions, no payload logged |
| Order completed and retention purpose ended | Trigger appropriate retention/deletion workflow at destination |
| Carrier changes endpoint or adds onward recipient | Re-review, approve, and update data map |
| Unauthorized bulk export | Deny and record necessary audit metadata |

CI tests verify only part of technical state; accountability, purpose, and onward transfer details require confirmation from owners and vendors.

## 13. Practice Scenario: Customer Sharing Map

A platform has the tables:

~~~text
customer_profiles(
  customer_id, full_name, email, phone,
  birth_date, marketing_opt_in
)

orders(
  order_id, customer_id, delivery_address,
  order_status, amount, created_at
)

payment_methods(
  customer_id, payment_token
)
~~~

Initial inventory reveals flows:

- `Order Service` sends order info to `Carrier A` for delivery.
- `Notification Service` sends emails via `Email Provider B`.
- `BI Pipeline` pulls entire orders and customers tables to aggregate revenue.
- Support staff can look up all customer fields using an internal tool.
- The APM system logs request/response bodies on API errors.
- `Carrier A` announces plans to subcontract part of the work.
- A marketing team proposes using the customer list in the warehouse for a new campaign.

### Practice Tasks

1. Identify at least **six recipients or destination systems**, distinguishing business recipients from supporting copy locations.
2. For each flow, record **source, recipient, purpose, fields, classification, destination, retention, onward transfer**, and owner.
3. Point out three places risking **oversharing** and measures to drop fields or restrict records.
4. Draw a diagram of source → recipient → onward recipient, marking information currently `needs_review`.
5. Propose controls for permissions, masking, transport encryption, logs, schema changes, and deletion per recipient.
6. Explain conditions to clarify before using existing warehouse data for the new marketing purpose.

### Solution Guidance and Evaluation Criteria

| Flow | Appropriate Output Map | What to Review |
|---|---|---|
| `Order Service → Carrier A` | Tracking/reference ID, recipient name, address, needed contact number | Order status, permissions, onward transfer, retention |
| `Notification Service → Provider B` | Contact address, purpose-appropriate template/notification content | Contact conditions, provider copies/logs |
| `Orders → BI` | Month, region, order count, revenue, and minimal intermediate data | Join/re-identification risk, permissions at warehouse |
| `Support Tool → Staff` | Order status, masked identification hints when needed | Permissions by record/task, do not return all data |
| `API → APM` | Only permitted correlation ID, endpoint, error code, latency | Redaction, log retention, who views APM |
| `Carrier A → Subcontractor` | Fields unapproved until scope verified | Role, recipient info, locations, onward transfer conditions |
| `Warehouse → Marketing` | Not permitted by default from old analytics purpose | Purpose/processing basis, contact preferences, recipient scope, and minimal data |

Three classic oversharing risks are: ETL pulling entire tables into the warehouse, support having permission to view all fields, and APM logging requests/responses. Corresponding measures include **controlled projection/aggregation**, **task-based permissions and field masking**, and **stripping sensitive payloads from telemetry**.

For the new marketing purpose, usage rights cannot be inferred from data already existing in the warehouse. Determine an appropriate processing basis, contact preference scope, field necessity, and recipients; if unmet, do not open the new flow.

**A submission passes** when the data map shows each recipient and the exact field set needed, internal/external boundaries, owners, receipt/onward conditions, locations/copies, and retention/deletion mechanisms. Simply listing vendor names is insufficient.

## 14. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Listing only external partners | Misses internal services, staff, BI, and logs | Map by data flows and access permissions |
| Merging all purposes of one vendor | Cannot accurately define fields and retention | Give each activity a separate flow |
| Viewing HTTPS as proof sharing is permitted | Channel encryption does not decide purpose/permissions | Authenticate, authorize, and approve scope |
| Sending full entities and letting recipients filter | Leaks many sensitive fields | Per-recipient DTO/schema projection |
| Downgrading labels once data is encrypted | Plaintext can be decrypted at recipient | Keep labels by semantics and context |
| Treating tier-one vendor as final recipient | Misses subcontractors, backups, or monitoring | Check onward transfers, obligations, and copies |
| Trusting contracts without checking actual flows | Payloads may exceed purpose and scope | Reconcile configs, audits, and owner confirmation |
| Logging raw requests to audit sharing | Creates extra copies of restricted data | Log metadata only, redact per policy |
| Allowing new purposes just because data already exists | Exceeds initial usage scope | Re-evaluate purpose, basis, and recipients |
| Treating source deletion as handling everything | Data remains in partner systems/copies | Query recipient register, track confirmations and backups |
| Not updating when partners change subcontractors | Diagrams and risks become inaccurate | Change management and periodic reviews |
| Omitting unverified points | Inventory looks complete yet is untrustworthy | Attach `needs_review`, owner, and resolution deadline |

## 15. Checklist When Operationalizing the Data Map

- [ ] Every dataset has sensitivity label, owner, and usage purpose.
- [ ] Internal recipients, partners, and authorized accessors are identified accurately per activity.
- [ ] Each flow has `flow_id`, source, destination, recipient, and transferred data categories.
- [ ] Fields, records, and time windows are restricted to recipient needs.
- [ ] Map covers queues, logs, warehouses, exports, test, backups, and copies where data exists.
- [ ] Information exists on onward recipients or pending-verification status.
- [ ] Each recipient has an owner, referenced policy/agreement, and change conditions.
- [ ] Payloads are protected in transit; receiving subjects are authorized and scoped accurately.
- [ ] Viewers in receiving systems are appropriately authorized with audit metadata.
- [ ] New flows or new fields are not auto-shared when schemas/endpoints change.
- [ ] Retention/deletion ties to receiving locations with outcome reconciliation mechanisms.
- [ ] Unverified locations and responsibilities have assigned owners.
- [ ] Recipient register and data flows are reviewed when changing purpose, partner, processing region, or system.

**Key takeaway:** A data map must describe **who actually receives data, which part they receive, via which path, for what purpose, whether they forward or copy it, and when processing ends**. Classification identifies protection levels; minimization limits payloads; and permissions, masking, encryption, contracts/policies, and retention turn the recipient map into practical protection.
