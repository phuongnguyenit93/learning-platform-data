# Sharing Points

In the **Data map** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, knowing where data resides solves only half the problem. To protect data across its entire lifecycle, an organization must know **who data is transferred to, through which path, for what purpose, within what scope, and where else it continues to exist after transfer**. Locations or operations allowing data to move from one actor or control zone to another are called **data sharing points**.

A sharing point can be an API allowing another service to retrieve profiles, a topic delivering events to multiple consumers, a downloaded report, an analytics pipeline, a SaaS tool, a backup copy, or a test environment. Each point can increase the number of readers, data volume, linkability with other information, and number of copies to protect. Therefore, the **data map** needs to link sharing points with **inventory, classification labels, purpose, minimization, masking, retention, data deletion, logs, backups, and test data**.

This lesson guides how to identify and document sharing points, control data before and after sharing boundaries, and verify policy on actual flows.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish data assets, storage systems, data flows, sharing points, and trust boundaries.
2. Identify internal, third-party, public, automated, manual, and indirect sharing points.
3. Map sources, transferred fields, recipients, purposes, data labels, and generated copies.
4. Identify appropriate controls: authentication, record-level authorization, export restrictions, masking, encryption, and auditing.
5. Design minimal purpose-bound sharing, instead of transferring entire records merely because they are available.
6. Manage retention, changes, revocation, and deletion of shared data, including at recipients.
7. Use the data map to review systems, handle incidents, and detect out-of-policy sharing flows.

## 2. Defining Sharing Points on the Data Map

A **sharing point** is where one entity receives data or is granted access to data from another entity. This point typically corresponds to a controllable technical interface or business operation, such as:

- An API endpoint returning customer info to a support service.
- A webhook sending shipment info to a shipping partner.
- An event topic allowing multiple services to subscribe.
- A dashboard or CSV file that employees, partners, or customers can view and download.
- A pipeline exporting data from production systems to an analytics warehouse.
- A replication or snapshot mechanism creating copies to another storage region.
- An observability SDK sending events, traces, or error payloads to an operations platform.

A sharing point is not just an arrow on a diagram. To make protection decisions, you must minimally know: **source, recipient, data types, purpose, boundaries, access permissions, post-receipt storage, and how sharing terminates**.

### 2.1. Distinguishing Components

| Component | Meaning | Example |
|---|---|---|
| **Data asset** | Governed dataset or information | Delivery recipient contact info |
| **Data store/system** | Where data is processed or stored | Orders database |
| **Data flow** | Direction or process of data movement | Order → shipping service |
| **Sharing point** | Interface or action granting read/receive rights | Shipment creation API |
| **Recipient/consumer** | Receiving person, service, team, or organization | Delivery partner |
| **Trust boundary** | Where control rights, environment, organization, or purpose changes | From internal production to partner system |
| **Downstream copy** | Data copy at destination or generated onward | Shipping store, logs, backups |

One data flow can cross multiple sharing points. For example, a record moves from a database into an API, is then published onto a message broker, and finally reaches a partner. The API, broker, and partner endpoint may have different policies, copies, and access permissions.

### 2.2. Not Every Technical Flow Needs a Separate Record

Data map granularity should serve accountability and control identification. Within the same component, passing data between two functions might not require a separate governed point. However, when data moves to another system, identity, network zone, environment, team, or purpose, explicitly record the sharing relationship.

Rule of thumb: **if a change could allow a new person to read data, a new copy to appear, or the processing purpose to change, evaluate whether a sharing point should be added to the map**.

## 3. Common Types of Sharing Points

| Sharing Point Category | Scenario | Risks to Watch |
|---|---|---|
| **Service-to-service APIs** | Support service calls API for order details | Overly broad permissions, exposing other orders or tenants |
| **Events and queues** | Topic emits order updates | New subscribers, replaying old data, long-lived messages |
| **ETL and analytics** | Job moves tables to data warehouse | Bulk copying, multi-year accumulation, purpose drift |
| **User interfaces** | Staff look up, view, or download profiles | Bulk viewing, downloads, screenshot sharing |
| **Files and reports** | CSVs sent to partners or saved to shared folders | Files existing outside source system, hard to revoke |
| **SaaS/vendors** | CRM, support, shipping tools | Onward recipients, usage terms, retention at destination |
| **Public dashboards** | Publishing aggregated data | Re-identifying individuals, data tampering |
| **Logs and telemetry** | Sending requests/responses to monitoring systems | Accidentally logging tokens, addresses, sensitive payloads |
| **Backups and snapshots** | Backing up data to another store or region | Restore permissions, encryption, retention, old copies |
| **Dev/test** | Copying production data to test | Weaker environment protection, shared accounts |

A sharing point can be **push** (source sends), **pull** (recipient queries), **stream** (continuous receipt), **batch** (periodic), or **manual** (human-executed). The data map should indicate the transfer pattern because it affects volume-limiting and revocation capabilities.

**Internal does not mean permitted by default.** An analytics service within the same organization still needs an appropriate purpose and permissions to read user data. Similarly, data sent to an external organization is not necessarily high-impact if it is only aggregated information approved for publication; evaluate actual content.

## 4. Finding Sharing Points from the Data Inventory

Start from **inventoried data assets**: asset name, fields, classification level, purpose, Data owner, Data custodian, and storage locations. Then trace every usage path.

An applicable workflow:

1. **Select an asset:** e.g., delivery contact details, transaction records, or event logs.
2. **Record where data forms:** forms, ingress APIs, batch imports, partner systems.
3. **List where data is read and sent out:** APIs, events, ETL, dashboards, exports, webhooks, admin tools.
4. **Identify actual recipients:** service accounts, user roles, internal teams, partners, SaaS systems.
5. **Trace copies at destination:** databases, caches, search indices, files, logs, backups, analytics tables.
6. **Identify boundaries and accountability:** who owns source/destination, who configures permissions, who approves purposes.
7. **Reconcile against live operations:** IAM permissions, topic consumer lists, job configs, integration contracts, audits.
8. **Record gaps:** points with unclear recipients, missing retention, or unknown copy deletion methods.
9. **Verify and review:** Data owner, steward, and custodian jointly confirm scope within their authority.

Sources to cross-check:

| Evidence Source | Helps Detect | Limitations |
|---|---|---|
| API specifications and gateways | Endpoints, methods, clients, schemas | Does not cover manual exported files |
| IAM/service account configs | Who has access permissions | Granted permissions may not actually be used |
| Topic and subscriber lists | Event flows, consumers | Must check replay, DLQ, and storage locations |
| ETL pipelines and schedulers | Periodic copies, receiving points | May not describe downstream permissions |
| Access audits | Actors and timestamps of access | Must not record sensitive payloads just for audit |
| Data catalog/lineage | Asset relationships and owners | Metadata may be stale |
| Partner contracts/docs | Purposes and processing conditions | Must verify actual implementation |
| User workflows | Exports, reports, manual exchanges | Must verify channels actually used |

**Note:** inventory metadata only needs to describe information types; do not store copies of real customer data, passwords, or API keys in the data map.

## 5. Metadata Required for a Sharing Point

A sharing point record can be viewed as an edge on a data graph, with a stable ID and the following attributes:

| Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | sharing_point_id, name, status, version | Identify and manage changes |
| Source | source_asset, source_system, source_custodian | Know where data comes from and who guards it |
| Recipient | recipient, recipient_system, recipient_owner | Know who is permitted to receive and accountable |
| Purpose | approved_purpose, decision_reference | Define sharing reason and approval |
| Scope | fields, row_filter, transforms, frequency | Share exact amount of data needed |
| Labels | classification, impact_C, impact_I, impact_A | Decide protection based on consequences |
| Channel | channel, direction, trust_boundary, environment | Know transfer method and boundaries |
| Protection | authn, authz, encryption, masking, audit | Verify controls |
| Lifecycle | retention_policy, delete_trigger, downstream | Manage data at source and destination |
| Governance | owner, review_date, evidence, review_triggers | Know who checks and when to re-evaluate |

If a topic has multiple subscribers with different purposes, do not simply write one line "internal consumers." Represent permissions and data for each consumer or consumer group sharing the same policy. For multi-partner APIs, specify **client identity, scope, operation, and record scope** for each partner.

### 5.1. Data Owner and Custodian

- **Data owner** defines valid purposes and usage requirements, sharing scope, and approves within authority.
- **Data steward** maintains consistency of metadata, data definitions, catalog, and data lineage.
- **Data custodian** operates source/destination, configures permissions, secures channels, filters fields, logs, retention, and deletion.
- **Security/Privacy** advises on or approves controls per organizational policy.
- **Recipient** uses and protects data within applicable obligations.

A service provider may operate receiving infrastructure, yet the sending organization still needs an accountable contact for the sharing, controls, and follow-up handling requests.

## 6. Identifying Trust Boundaries

A sharing point may cross multiple types of boundaries:

1. **Identity boundary:** from one service account to another account or role.
2. **Service boundary:** from data-managing service to consumer with separate permissions and errors.
3. **Environment boundary:** production, analytics, staging, dev, or test.
4. **Network boundary:** from private network to public environment or partner connection.
5. **Organizational boundary:** transferring data to a vendor or another processor.
6. **Geographic/legal boundary:** transferring storage or processing to a region with different applicable regulations.
7. **Purpose boundary:** using data collected for delivery for a new purpose like advertising.

A channel using TLS solves only part of protection in transit. The recipient can still store copies, grant broad permissions, or forward data. Therefore, **do not downgrade classification labels solely due to encryption, UI masking, or internal connections**.

### 6.1. Checking C, I, A Impact

- **Confidentiality (C):** if data is read out of scope, who is affected, at what scale, and can it be linked with other sources?
- **Integrity (I):** if payloads are altered erroneously, how are delivery, payment, reporting, or system decisions affected?
- **Availability (A):** if the recipient cannot access data on time, is the service severely disrupted?

For example, published pricing data has low C yet can have high I because unauthorized price changes cause damage. An aggregated table containing groups that are too small can also expose personal info when combined with auxiliary data.

Impact assessment is **severity of consequence**, distinct from incident likelihood. A well-protected point can still carry high impact if safeguards fail.

## 7. Minimization at Sharing Points

Minimization is achieved by restricting to **the exact data serving the exact task**, rather than simply masking names or dropping a few columns.

Examine six dimensions:

- **Fields:** only truly necessary attributes.
- **Records:** only orders, customers, tenants, profiles permitted to process.
- **Granularity:** use aggregates or ranges instead of exact details when appropriate.
- **Volume/frequency:** do not send an entire table daily if only change events are needed.
- **Duration:** how long the recipient may retain per actual purpose and obligations.
- **Linkability:** reference codes can identify individuals if the recipient holds a mapping table.

For example, an order status notification service may need only order ID, status, and approved contact channel; an order trend analytics service may need only daily counts by product group. Do not send full customer profiles to both out of convenience of reusing one entity.

### 7.1. Field-Reduction Example

| Source Data Field | Does Delivery Partner Need It? | Illustrative Rule |
|---|---|---|
| Tracking number | Yes | Transmit per-order reference code |
| Recipient name | May be needed | Transmit only when needed for delivery confirmation |
| Phone number | May be needed | Transmit within order handling scope; consider proxy number if feasible |
| Delivery address | Needed | Only for assigned orders |
| Marketing email | No | Exclude from payload |
| Date of birth | No | Exclude from payload |
| Purchase history | No | Exclude from payload |
| Session token | No | Never include in payload |
| Free-text notes | May contain excess info | Minimize or filter, restructure if needed |

If a recipient only needs shipment status after successful delivery, stop transmitting phone numbers and addresses.

### 7.2. Transforming Data Before Sharing

**Masking/redaction** hides or strips part of a value when the recipient does not need the full value. Should occur before the sharing boundary; UI masking does not stop APIs from returning raw data.

**Pseudonymization** replaces identifiers with re-linkable codes; can reduce exposure yet does not automatically render data anonymous.

**Aggregation** reduces granularity; still check re-identification potential when groups are too small or auxiliary data exists.

**Anonymization** requires assessing re-identification likelihood in real context; adjust output labels and usage rights only with verifiable grounds.

Even after transformation, **sharing purpose, recipient, and retention period must remain clear**.

## 8. Drawing a Data Map Showing Each Sharing Point

Suppose a sales system has the following outbound paths:

~~~mermaid
flowchart LR
    O["Order Service / DB\nDelivery contact PII"] -->|SP-01: Support API\ntask-scoped fields| S["Support Service"]
    O -->|SP-02: Shipping API\napproved fields| P["Delivery Partner"]
    O -->|SP-03: Field-filtering ETL| W["Analytics Warehouse"]
    O -->|SP-04: Order ID event| B["Message Broker"]
    B -->|SP-05: Consumer| N["Notification Service"]
    O -->|SP-06: Encrypted backup| K["Backup Storage"]
    S -->|SP-07: Data-minimized audit| L["Logging System"]
    W -->|SP-08: Aggregated reports| D["Dashboard"]
~~~

Each **SP** is a point requiring detailed description, including field scope, recipients, and retention obligations. An internal API and a partner API cannot share the same protection conclusion if permissions and purposes differ.

The diagram should display:

1. Source nodes, receiving nodes, and key intermediate systems.
2. Directed arrows, stable IDs, and transmitted data types.
3. Boundaries between production/test, internal/external, or different privilege zones.
4. Copies and onward usage paths if affecting classification/retention.
5. Links from sharing point IDs to full metadata.

For large systems, use one overview diagram and multiple detailed diagrams by asset or business flow. Keep IDs and source–destination relationships consistent.

## 9. Process for Reviewing and Approving Sharing Points

New sharing points or major scope changes need review and approval per authority.

~~~mermaid
flowchart TD
    A["New sharing request or change"] --> B["Identify source, recipient, purpose"]
    B --> C["Check inventory, labels, and impact"]
    C --> D["Minimize fields, rows, frequency, retention"]
    D --> E["Assess boundaries, permissions, and obligations"]
    E --> F{"Approved?"}
    F -->|No| G["Revise request or stop"]
    G --> B
    F -->|Yes| H["Implement controls at sharing point"]
    H --> I["Test permissions, payloads, logs, deletion"]
    I --> J["Record ID, evidence, and review date in data map"]
    J --> K["Monitor and review upon changes"]
~~~

A request lacks sufficient detail if it merely says "share with partner for business operations." Specify **exact partner, dataset, fields, record scope, access conditions, purpose, channel, frequency, retention, and revocation mechanism**.

Authority to decide purpose and scope typically belongs to the Data owner or authorized party; the custodian implements technically. Security/Privacy may require consultation or approval depending on organizational policy and applicable obligations. Do not use API admin rights as grounds to self-authorize sharing.

### 9.1. Illustrative Responsibilities

| Activity | Data owner | Data steward | Data custodian | Security/Privacy |
|---|---|---|---|---|
| Propose purpose, scope | A/R | C | C | C |
| Record and reconcile metadata | A | R | R system portion | C |
| Assess data labels | A | R | C | C |
| Design permissions, encryption, masking, logs | C | C | R | A/C per process |
| Approve opening sharing point | A per authority | C | C | C or co-approve |
| Implement and verify | I | C | A/R technical | C |
| Review/close point | A | R catalog | R technical | C |

This table is illustrative only and must be adapted to actual assignments. When recipients are outside the organization, responsibilities for retention, usage, deletion, incident notification, and onward transfer must be clarified per agreements and applicable requirements.

## 10. Technical Controls at Sharing Points

### 10.1. Authentication and Authorization

**Authentication** verifies who is accessing; **authorization** decides what that actor may do and on which records.

Sharing points must check:

- Each client/recipient has a distinct identity, independently revocable.
- Permissions are scoped by scope, operation, tenant, order, or subject when needed.
- Permission to read one record differs from permission to search or bulk download.
- Authorization checks occur server-side, not trusting client-supplied values.
- Tokens, credentials, and passwords must not appear in URLs, logs, exported files, or data map documentation.
- A process exists to review privileges and unused service accounts.

For example, shipping client A must not fetch orders belonging to partner B merely by changing an order ID in the URL.

### 10.2. Channel and Storage at Destination

- Protect transport using approved protocols like HTTPS/TLS, adding mutual authentication where suitable.
- Restrict allowed endpoints, server identities, and environments permitted to connect.
- Control encryption at rest, decryption rights, keys, and recipient export permissions.
- Clarify storage regions, backups, logs, and downstream systems.
- For files, protect creation, transfer, temporary storage, download, and expiration stages.

**TLS cannot replace destination authorization:** downloaded files or saved API responses still require separate lifecycle management.

### 10.3. Allowlists and Schema Testing

Prefer dedicated output schemas per purpose or recipient group. Construct payloads from an approved field allowlist instead of auto-serializing entire internal entities.

Must test:

- Adding a sensitive column to the database does not make it auto-appear in responses.
- APIs do not return other tenants' data or out-of-scope records.
- Headers, errors, traces, and logs do not accidentally contain payloads/secrets.
- Limits, pagination, and export rights are not bypassed via admin endpoints.
- Fallback access paths do not bypass policy.

### 10.4. Minimal Sufficient Audit

Audits should record **who, when, which point, what request, which scope, which policy version, and what outcome**, avoiding storing raw sensitive content.

~~~text
sharing_point=SP-DELIVERY-02
client_ref=partner_delivery_service
operation=create_shipment
shipment_ref=SHIP-2048
policy_version=3
decision=allowed
result=accepted
~~~

Reference codes may still link to individuals and require classification, access control, and retention. Do not log phone numbers, full addresses, or tokens just for debugging convenience.

## 11. Specific Characteristics of Each Sharing Channel

### 11.1. Synchronous APIs

The sharing point is the endpoint/operation and client access policy. Beyond authentication and authorization, limit records, fields, rate, and response size. Evaluate response caching at clients or gateways.

A field-minimized payload:

~~~json
{
  "shipment_ref": "SHIP-2048",
  "recipient_name": "Nguyen A",
  "recipient_phone": "09xxxxxxxx",
  "shipping_address": "[delivery address]"
}
~~~

This is dummy illustrative data. If the courier genuinely needs the full phone number, document purpose, access limits, and appropriate usage timeframe. Masking should not block valid tasks; instead limit who receives full values.

### 11.2. Event Buses and Queues

A message may persist long-term, be read by multiple subscribers, or be replayed after incidents. Record publishing source, schema, consumer list, subscribe permissions, topic retention, DLQ, and copies.

For an order-delivered event, emit order ID, timestamp, and status instead of the full customer profile. If a consumer needs more data, retrieve via authorized lookup at a separate point.

### 11.3. ETL, Data Warehouses, and BI

Pipelines can transfer many records, increasing impact via accumulation and data combination. Inspect transformations **before sharing**, field lists, frequency, and retention in the analytics warehouse.

If a report needs only daily order counts by product group, compute aggregates before transferring. When publishing dashboards, re-assess re-identification potential from overly small groups.

### 11.4. File Exports and Human Handling

A CSV file may be saved on personal machines, shared folders, or sent over messaging apps. File export points must record download permissions, exported fields, row limits, recipients, intended storage locations, and handling deadlines.

Distinguish permission to **view in the UI** from permission to **download all data**. Valid login does not inherently grant bulk export rights.

### 11.5. Logs, Traces, and Observability SDKs

Sending request/response bodies to logs or monitoring tools is also sharing, especially if the platform is operated by another provider. Filter at source; do not log passwords, session tokens, contact info, or unnecessary personal payloads.

If logged by mistake, treat logs as a sensitive data store, reclassify per actual content, restrict access, and remediate affected scope.

### 11.6. Backups, Snapshots, and Dev/Test

Backups can contain data identical to the source, even when encrypted. Record copy points, storage regions, key holders, restore permissions, rotation cycles, and verify deleted data does not reappear.

Copying production to test is a sharing point across environment boundaries. Prefer synthetic data or transformed and assessed data. If production data is truly needed as an exception, apply commensurate controls and deletion deadlines, including snapshots, logs, and export files.

## 12. Complete Example: Sending Data to a Delivery Partner

Suppose a sales platform uses order data to create shipments. The business owner defines the purpose: **transferring information needed to deliver the right order during service execution**.

### 12.1. Flawed Design: Sending Full Customer Object

~~~json
{
  "order_ref": "ORD-2048",
  "customer": {
    "name": "Nguyen A",
    "phone": "09xxxxxxxx",
    "shipping_address": "[address]",
    "email": "example@example.invalid",
    "birth_date": "1990-01-01",
    "purchase_history": ["ORD-1001", "ORD-1002"],
    "marketing_preferences": {"email_opt_in": true}
  },
  "session_token": "[do not share]"
}
~~~

The payload contains birth date, purchase history, marketing preferences, and session token unrelated to delivery. Transport encryption does not solve excess data already reaching the partner.

### 12.2. Minimal-Field Design

~~~json
{
  "shipment_ref": "SHIP-2048",
  "recipient_name": "Nguyen A",
  "recipient_phone": "09xxxxxxxx",
  "shipping_address": "[delivery address]",
  "delivery_instruction": "[filtered instruction if needed]"
}
~~~

Decisions to record in the data map:

1. Send only when the order is assigned to that partner and still in a valid state.
2. Authenticate partner with dedicated identity and scope permissions by shipment.
3. Apply approved field allowlist, excluding marketing data, history, and secrets.
4. Configure protected API/channel; audit metadata instead of logging payloads.
5. Determine which copies the recipient may store and for how long under approved grounds.
6. Clarify whether the partner transfers data to sub-contractors or other SaaS.
7. Define workflows to update info, cancel orders, stop sharing, and delete at destination.
8. Test permissions, logs, export files, backups, and test data.
9. Review when adding fields, partners, purposes, storage regions, or changing retention.

Condensed decision table:

| Attribute | Example |
|---|---|
| Sharing point | SP-DELIVERY-02 |
| Source | Delivery contact info of valid orders |
| Destination | Approved shipping service |
| Purpose | Create and fulfill shipment |
| Boundary | Internal production → external system |
| Scope | Assigned orders only; required delivery fields |
| Label | Confidential per illustrative model, separate C/I/A assessment |
| Controls | Partner/order-scoped permissions, encrypted channel, export limits |
| Retention | Per verified policy and obligations at recipient |
| Delete/revoke | Handling request and outcome tracking method exist |
| Review | On changes to schema, partner, purpose, channel, or retention |

## 13. Metadata Template for a Sharing Point

The YAML example below **only illustrates a record in a data catalog/data map**. It is not a lesson YAML file structure or mandatory standard. Impact tiers T0–T3 and unit names are hypothetical for practice.

~~~yaml
sharing_point_id: SP-DELIVERY-02
name: outbound_shipment_creation
status: approved
source:
  asset_id: orders.delivery_contact
  system: order_service
  environment: production
  owner: order_business
  custodian: order_platform
destination:
  type: approved_external_processor
  system: delivery_partner_api
  contact_role: integration_operations
channel:
  type: outbound_https_api
  direction: push
  operation: create_shipment
  trust_boundary: internal_to_external
purpose:
  id: fulfill_customer_delivery
  approval_reference: governance_record
data_scope:
  row_filter: assigned_active_shipments_only
  fields_allowlist:
    - shipment_ref
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_instruction
  excluded_fields:
    - date_of_birth
    - purchase_history
    - marketing_preferences
    - session_token
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
  scheme: illustrative_only
controls:
  authentication: dedicated_client_identity
  authorization: partner_and_shipment_scope
  transport: approved_encrypted_channel
  bulk_export: separately_approved
  audit: references_only
  monitoring: unusual_access_and_volume
lifecycle:
  destination_retention: separately_approved_policy
  deletion_scope:
    - destination_primary_store
    - logs_if_containing_personal_data
    - downstream_processors
    - backups_under_rotation_policy
  confirm_delete_or_restrict: required
governance:
  review_triggers:
    - purpose_change
    - schema_change
    - recipient_change
    - classification_change
    - retention_change
  evidence_reference: controlled_governance_record
~~~

Example contents require **actual verification**. A field declaring bulk export is restricted does not prove the system blocks exports; configurations, behavior, and access permissions must be checked.

Do not store credentials, tokens, or real customer data in metadata records. Use reference IDs pointing to secret stores or permission-controlled evidence.

## 14. Example Controlling Fields and Permissions at Source

A query selecting only fields serving shipping:

~~~sql
-- Learning example: caller must be authenticated and authorized for the shipment.
-- :partner_id must come from authenticated identity, never trusting client claims.
SELECT
    shipment_ref,
    recipient_name,
    recipient_phone,
    shipping_address
FROM approved_delivery_shipment_view
WHERE shipment_ref = :shipment_ref
  AND assigned_partner_id = :partner_id
  AND shipment_status IN ('READY_FOR_DELIVERY', 'IN_TRANSIT');
~~~

In real applications, also check tenant, scope, search rights, response size, errors, and other access channels. Crucially, **permitted fields must be defined upfront**, rather than auto-serializing every field in the source entity.

Minimal pseudocode:

~~~text
function shareShipment(clientIdentity, shipmentRef):
    policy = loadApprovedSharingPolicy("SP-DELIVERY-02")
    assert policy.isActive()
    assert clientIdentity.isAuthorizedFor(shipmentRef, policy)

    data = loadAllowlistedFields(shipmentRef, policy)
    assert data.matchesApprovedPurpose()

    payload = validateAndMinimize(data, policy)
    response = sendOverApprovedChannel(clientIdentity, payload)

    recordAuditMetadata(
        sharingPointId = policy.id,
        clientRef = clientIdentity.reference,
        shipmentRef = shipmentRef,
        policyVersion = policy.version,
        result = response.status
    )
    return response
~~~

Real implementation must handle retries, idempotency, transient errors, rate limiting, record-level authorization, cancellation/revocation commands, middleware logs, and not repeating sensitive info in error messages.

### 14.1. Key Tests

- Partner A cannot read Partner B's shipment even if knowing the tracking number.
- A revoked token cannot access any operation belonging to the sharing point.
- Adding a field to the source model does not make it auto-appear in destination payloads.
- APIs, logs, traces, queues, and error messages do not record secrets or excess data.
- Permission to view one shipment does not equal permission to export thousands of shipments.
- Unapproved fields are always stripped, even with nulls or new nested objects.
- When closing a sharing point, jobs sending new data are disabled.
- Deletion requests can be traced to each relevant receiving system.

## 15. Retention and Deletion After Sharing

**Deleting data at the source does not mean it is deleted at the destination.** Files, messages, CRM copies, analytics warehouses, or backups may still hold data even after the source database deletes it.

At each sharing point, answer:

- For which purpose does the recipient use data, and do they have another basis to retain?
- From which event is retention counted, and does it differ from source retention?
- Where else does data exist: primary store, cache, index, logs, exports, backups, or onward recipients?
- When correcting wrong data, how does destination update to ensure integrity?
- Upon a valid deletion request, who sends, receives, executes, and confirms?
- Are there approved retention exceptions/holds and what is their specific scope?
- Can restores or replays recreate deleted data?

~~~mermaid
sequenceDiagram
    participant O as Request coordinator/owner
    participant S as Source custodian
    participant R as Destination custodian
    participant C as Catalog/tracking
    O->>S: Approved processing request
    S->>S: Check retention and valid holds
    S->>C: Identify sharing points and receiving systems
    S->>S: Delete or restrict at source
    S->>R: Send processing request to destination
    R->>R: Handle primary and copies in scope
    R-->>S: Outcome, confirmation ID, and exceptions
    S->>C: Record status per destination
    S-->>O: Return outcome and remaining items to handle
~~~

Retries and idempotency are needed so re-running commands produces no erroneous side effects. Deletion evidence should keep reference IDs, scope, policy version, and necessary outcomes, without re-copying deleted payloads.

### 15.1. Backups and Post-Restore Deletion

Immutable backups may not allow deleting an individual record. In that case, define expiration schedules, access permissions, usage controls, and how to **reapply deletion requests after restore**. Handling must align with real obligations rather than assuming all backups are exempt from deletion.

Backup encryption protects confidentiality; it does not by itself prove data has been destroyed. If planning to use key destruction as deletion, inspect key copies and recovery possibilities.

### 15.2. Closing a Sharing Point

Revoking tokens or disabling webhooks primarily **prevents further sharing**, without deleting already-transferred data. A point-closure procedure should:

1. Stop corresponding APIs, jobs, topic subscriptions, or download rights.
2. Check and revoke credentials/permissions of recipients no longer valid.
3. List transferred data and copies within traceable scope.
4. Request processing/deletion at destination and downstream within applicable accountability.
5. Record exceptions, backup expiration, and technical confirmation.
6. Change sharing point status to inactive with effective date and evidence.

## 16. Reviewing Sharing Points When Systems Change

The data map should reflect current operations. The following changes should trigger re-evaluation:

| Change | What to Check |
|---|---|
| Adding a data field | Does the new field auto-export to destinations, does it raise impact? |
| Adding a consumer/partner | Do they have dedicated purpose, permissions, channel, and retention? |
| Opening export rights | Does it increase bulk retrieval capability? |
| Changing usage purpose | Is the new purpose approved, can data be reduced? |
| Changing environment/storage region | Are there new boundaries, new copies, or applicable obligations? |
| Increasing scale/frequency | Does accumulated data alter impact tier? |
| Changing retention policy | Do destinations and deletion/downstream mechanisms need updates? |
| Adding SDK or SaaS | Are payloads/logs sent to a new system? |
| Discovering data leak via logs | How to remediate secondary stores and control log sources? |
| Ending integration | Where is sent data revoked, restricted, and deleted? |

When API schemas or data processing contracts change, simultaneously check **technical configs, data map metadata, classification labels, and retention policies**, rather than updating only diagrams while ignoring real systems.

### 16.1. Metrics That Help Spot Gaps

| Metric | Meaning |
|---|---|
| Percentage of sharing points with identified recipient and owner | Measures clarity of accountability |
| Percentage with purpose, classification, and field allowlist | Measures data-limiting capability |
| Count of points with unclear retention at destination | Detects data persisting outside lifecycle |
| Count of points with overly broad export permissions | Prioritizes access control |
| Divergence between actual schema and approved schema | Detects excess data |
| Deletion outcomes per destination | Verifies downstream handling capability |
| Credential and permission revocation results | Detects permissions still active after closure |
| Percentage of points reviewed after changes | Reduces drift between data map and system |

Do not just count drawn arrows. A sharing point with complete metadata and diagrams yet lacking real controls still requires remediation.

## 17. Common Errors

| Mistake | Consequence | Improvement |
|---|---|---|
| Recording only source–destination systems | Unknown purpose, data scope, recipients | Attach IDs and metadata to sharing points |
| Treating all internal sharing as valid | Receiving service rights may exceed needs | Authorize by task, resource, and client |
| Sending full entities for ease of implementation | New fields auto-expose; excess payloads reach destination | Field allowlists and dedicated output schemas |
| Masking only in UI | APIs, logs, or exports still hold raw values | Minimize data before the real boundary |
| Multiple partners sharing credentials | Cannot revoke or track individually | Per-recipient identity and permissions |
| Ignoring event replay/DLQ | Old data persists or reaches unexpected consumers | Record subscribers, retention, and read rights |
| Not inventorying exported files | Data leaves system with no TTL | Record download points and copy custodians |
| Assuming aggregated data is always public | Individuals may be inferred from small groups | Re-assess output datasets |
| Treating pseudonymous codes as anonymous | Linkability still exists | Examine mapping tables, auxiliary sources, and context |
| Deleting source completes the request | SaaS, backups, caches still retain data | Track handling and confirmation at each destination |
| Turning off API closes sharing | Old data at destination goes unhandled | Inventory transferred copies and termination process |
| Not updating data map when adding fields | Actual schema diverges from policy | Tie reviews to changes and tests |
| Storing tokens in catalog | Catalog becomes a secret leak source | Store only metadata and controlled references |

## 18. Practice Scenarios

### Scenario A — Shared Topic

Three consumers receive order update events. One needs only status, one counts total orders, one sends notifications; yet the event contains full contact info and address.

**Question:** which sharing points need review, and how should payloads be minimized?

**Hint:** Examine publishing rights and relationships with each consumer by purpose. Emit order ID, status, and timestamp; consumers with valid needs fetch other fields via authorized APIs. Check retention, replay, DLQ, and logs.

### Scenario B — Partner Wants to Keep Data Indefinitely

A delivery partner asks to receive purchase history to "optimize shipping" and retain it indefinitely.

**Question:** can this be approved immediately?

**Hint:** Not yet. Clarify purpose, necessity of each field, scope, basis, duration, onward transfer rights, and deletion capability. Purchase history may be unnecessary for shipping. Do not use data labels to self-set retention or approve new purposes.

### Scenario C — Public Report

A dashboard publishes order counts by district and age group; one group has only one customer. The developer claims it is safe because there are no names.

**Question:** what are the sharing points and what needs assessment?

**Hint:** The dashboard and export API are sharing points. Check re-identification potential, small groups, auxiliary data, publishing rights, and integrity. Groups can be merged or overly small cells suppressed before release.

### Scenario D — Decommissioning SaaS While Copies Remain

An organization revokes tokens for a customer support SaaS, yet the SaaS still keeps attachments, logs, and old backups.

**Question:** is the sharing point completely closed?

**Hint:** No. Revoking tokens only prevents new connections. Reconcile old data, determine obligations and duration at destination, request deletion/restriction, obtain confirmation, and record appropriate exceptions for backups.

### Scenario E — Copying Production to Test

A nightly job transfers all customers to test. Test uses shared accounts and logs request bodies.

**Question:** what are the sharing points and priority actions?

**Hint:** Production → test, test → logs, snapshots, and exports are relationships to inventory. Prefer synthetic data, strip unneeded fields, restrict accounts, control logs, set deletion deadlines, and check copies.

### Scenario F — Unintended Field Added to API

An API uses an automatic serializer. When the entity adds an identity document number, that field appears in partner responses.

**Question:** which layer is the bug in?

**Hint:** Missing output allowlist/schema, missing data-change review and regression testing. Handle transferred data per process, fix the API, review classification, update the data map, and increase testing.

## 19. Sharing Point Checklist

- [ ] Has clear ID, name, status, and position on the data map.
- [ ] Identifies source asset, recipient, and key intermediate systems.
- [ ] Has Data owner, source custodian, destination contact/custodian, and approver.
- [ ] Has defined purpose, usage scope, and authorized recipients.
- [ ] Has field allowlists, record filters, frequency, and suitable transformations.
- [ ] Assesses classification and C/I/A impact in context.
- [ ] Records service, environment, organization, storage region, or purpose boundaries when relevant.
- [ ] Server-side authentication and authorization; restricts bulk access.
- [ ] Protects transmission channels, storage, and authentication credentials.
- [ ] Logs, errors, traces, and exported files contain no sensitive fields beyond needs.
- [ ] Has retention at source and destination, defining triggers, responsibilities, and copies.
- [ ] Has permission revocation, deletion request handling, and downstream confirmation workflows.
- [ ] Has plans for holds, backups, restores, and retries.
- [ ] Has tests for payloads, permissions, schema changes, and revocation behavior.
- [ ] Has review schedule, enforcement evidence, and sharing point closure procedure.

---

**Key takeaway:** On a data map, a **sharing point** is where data transfers access rights or crosses into another control zone. Each point must answer **who receives, why they receive, which fields and records, through which permissions and channels, how long it is stored, and how it is handled when the purpose ends**. Tying these answers to inventory, classification, minimization, masking, retention, and copies makes data protection policies enforceable and verifiable across the lifecycle.
