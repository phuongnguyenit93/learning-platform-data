# Field-level sharing: sharing only the data fields that are genuinely necessary

## 1. What is field-level sharing?

Within the **Sharing Minimization** chapter, **field-level sharing** is the practice of deciding and enforcing **which data fields may be transferred to a recipient for a specific purpose**, rather than sharing full records, objects, tables, or documents by default. Every decision must consider **who receives, for what purpose, on which records, at what granularity, over which channel, and for what duration**.

For example, a business has an order record containing order ID, items, payment history, recipient name, contact number, delivery address, internal notes, and status. A shipping partner needs only **assigned orders** along with enough information to perform delivery; it generally does not need full purchase history or internal support notes. Sharing the entire object simply because the fields reside in the same table is **over-sharing**.

Field-level sharing is part of **data minimization**: reducing data **before it leaves the control boundary**, thereby narrowing the impact if a recipient or transmission channel suffers an incident. It does not mean hiding all sensitive values automatically; necessary data can still be shared within an authorized, appropriately protected flow.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, field-level sharing must connect to **asset inventory, sensitivity classification/labels, processing purpose, masking, collection limits, retention, deletion, log protection, backups, copies, and test data**. Even a small payload sent to the wrong recipient can still be unauthorized.

> **Principle:** A recipient authorized to access an asset **is not automatically authorized to access every field** in that asset. Sound decisions must constrain **columns + rows + granularity + recipient + purpose + duration**, enforced at the data transfer point.

### Learning objectives

After this lesson, learners can:

1. Distinguish field-level sharing from row-level authorization, masking, tokenization, redaction, DLP, and encryption.
2. Build a **purpose × recipient × field** matrix with owners, sensitivity levels, conditions, and necessity justifications.
3. Design **allowlists, DTOs/projections, and policy enforcement** to keep prohibited fields out of payloads.
4. Apply rules across APIs, events, CSV/exports, attachments, reports, and third-party services.
5. Handle schema changes, unknown fields, modification rights, copies, and time-bound exceptions.
6. Verify designs through SQL, Java/Spring, JSON, YAML, diagrams, test matrices, and business scenarios.

## 2. Distinguishing field-level sharing from related mechanisms

| Mechanism | What does it control? | What does it NOT guarantee on its own? |
|---|---|---|
| **Field-level sharing** | The set of fields transferred to a recipient in a defined use case. | Which **records** the recipient may access or what purposes apply unless checked separately. |
| **Row-level access** | Which records/objects the recipient may access. | Whether columns in each row are already minimal. |
| **Field-level authorization** | Who may read/modify a specific attribute. | That all exports, events, and derived files comply automatically without enforcement points. |
| **Masking** | Reduces displayed or disclosed data at a processing point. | That raw data stopped being loaded, stored, or transmitted at other layers. |
| **Redaction** | Removes information from an output when executed properly. | That originals, version histories, metadata, or attachments were deleted. |
| **Tokenization/pseudonymization** | Replaces values with reference codes or alternate representations per chosen mechanism. | That data is anonymous or unlinkable in all contexts. |
| **Encryption** | Protects content confidentiality against parties lacking decryption keys/capability. | That an authorized decrypting recipient is allowed to use all fields or purposes. |
| **Classification label** | Asset protection/impact level under policy. | That one label applies uniformly across all fields, recipients, or actions. |
| **DLP** | Detects/blocks/restricts transfer paths under conditions. | Minimal payload design when a service exports full entities through an approved API. |

**Field-level sharing and row-level authorization must both be correct.** A logistics partner may be allowed to receive delivery addresses, yet only for **assigned orders**, not delivery addresses of every customer in the system.

**Field-level sharing also differs from hiding a few values in the UI.** If the backend sends raw JSON containing a phone number and the frontend hides it, the data already reached the browser. Unneeded fields must be excluded **before building and sending responses**, ideally restricted right at the source query.

## 3. Sharing units: from fields to data packages

Before writing policy, identify **the actual artifact the recipient will receive**:

- **API responses:** field names and values in JSON/Protobuf/GraphQL.
- **Events or webhooks:** fields in messages delivered to consumers/partners.
- **CSV/Parquet and exports:** columns, rows, metadata, sheets, attachments, and access settings.
- **Documents/PDFs:** visible paragraphs, pages, tables, images, comments, text layers, and edit history.
- **Dashboards/BI:** metrics, dimensions, filters, drill-downs, and export capabilities.
- **Emails or shared files:** body content, attachments, previews, links, metadata, and recipients.
- **Cross-source joins:** fields harmless individually that form profiles when combined.

Each format carries distinct risks. With JSON, applications can use explicit DTOs. With spreadsheets, **hiding columns** does not remove them from the file. With PDFs, drawing a black rectangle over text **does not prove the text layer is gone**. With dashboards, hiding a person's name column does not ensure viewers cannot infer an individual from a tiny group.

Therefore, distinguish **logical fields** (attributes in a model) from **recoverable information in outputs**. A task labeled "shared three fields" achieves minimization only when no excess data remains in other output layers within scope.

## 4. Start from purpose and recipient, not from available columns

A common design mistake: opening a database table, selecting almost every column, and asking the recipient "do we need to remove any?" The right direction starts from **an approved task** and proves the necessity of each field.

### Purposes must be specific enough

| Purpose description | Assessment |
|---|---|
| "Partner sync" | Too broad; unclear task, record set, or fields. |
| "Operations analytics" | Insufficient; unclear metrics and granularity. |
| "Provide delivery location to assigned shipping partner" | Concrete enough to map by order, delivery method, and partner. |
| "Calculate on-time delivery rate by province/month" | Defines field set needed for statistics. |
| "Send schedule change alerts via user-selected channel" | Allows evaluating contact fields by exact channel without mixing with marketing. |

### Recipients must be verified from a trusted source

A request asserting `recipient_type=trusted_partner` is insufficient. A **trusted registry or mechanism** must verify recipient identity, role, approved purpose, transmission channel, and contractual/organizational scope. A partner permitted to receive data for delivery is not automatically allowed to receive marketing data or payment history.

### Sample justification statement

~~~text
Purpose: assigned_delivery_fulfillment
Recipient: assigned_carrier
Field: delivery_address
Condition: physical_home_delivery
Necessity: needed to locate delivery point for the selected method
Alternative considered: province code or pickup point
Conclusion: province code is insufficient for home delivery in this flow
Record scope: only orders assigned to the partner
Use restriction: perform delivery of the corresponding order
Retention: per approved schedule and processing agreement
Review trigger: delivery method, recipient, or address structure changes
~~~

This exemplifies **one hypothetical use case**, not a statement that all shipping services need the exact same address format.

## 5. Purpose × recipient × field matrix

Suppose a business operates four flows:

- **P1:** shipping partner receives info to fulfill assigned orders.
- **P2:** customer views status of **their own authorized order**.
- **P3:** analytics team calculates on-time delivery rate by province/month.
- **P4:** notification provider sends order updates via approved channels.

**Legend:** R = required within hypothetical scope; C = conditionally required; D = derived from source data without sending raw value; N = do not share for this purpose.

| Field | P1: Shipping partner | P2: Customer status view | P3: Province/month KPI | P4: Send notifications |
|---|---|---|---|---|
| **order_ref** | R – reference for assigned order. | R – link to exact order. | D/N – may prevent double counting, omit from report output. | C – reference code for notification body if needed. |
| **delivery_status** | C – per delivery workflow. | R. | D – used to compute metric. | C – event type to notify. |
| **delivery_address** | C – if physical location delivery. | N on status-only screen. | N – separated `province_code` may suffice. | N. |
| **recipient_name** | C – if recipient verification required by workflow. | N in status use case. | N. | N or minimal display form only if truly needed. |
| **recipient_phone** | C – if phone contact channel is approved. | N. | N. | C – only if selected notification channel requires phone. |
| **contact_email** | N for physical delivery per hypothetical flow. | N. | N. | C – only for email channel under suitable conditions. |
| **purchase_history** | N. | N. | N. | N. |
| **payment_details** | N. | N. | N. | N. |
| **free_text_support_note** | N; necessary delivery instructions should use a separate approved flow/field. | N. | N. | N. |
| **province_code** | C – may be included in delivery address. | N. | R/D – statistical dimension. | N. |
| **delivery_month/on_time_flag** | N for per-order delivery. | N. | R/D – computed values for KPI. | N. |

This matrix illustrates the method; it **does not impose a mandatory field list on every business**. For pickup-point delivery, a partner might need only a pickup-point code; in an in-app messaging system, phone numbers might be unnecessary. Necessity and processing conditions must be reviewed per actual workflow.

### Reading the matrix across three dimensions

**One field, multiple purposes:** `contact_email` used for order notices via an elected channel **does not automatically permit** sending promotional content. Marketing is a distinct purpose requiring separate processing conditions and permissions.

**One purpose, multiple recipients:** support staff and shipping partners may both handle orders, yet do not automatically receive identical schemas. Access must depend on assigned tasks and protection levels.

**One recipient, multiple records:** a shipping partner may view the address field for specific orders, not every order in the same tenant.

## 6. What factors does a field-level sharing decision require?

A decision model can be expressed as:

~~~text
shareDecision = evaluate(
    trusted_actor,
    authorized_recipient,
    approved_purpose,
    asset_label_and_version,
    record_scope,
    requested_fields,
    needed_granularity,
    transmission_channel,
    approved_contract_and_exceptions,
    current_policy
)
~~~

Values must be verified against trusted sources. Client-sent `requested_fields` represent only a request, not proof the client is permitted to receive them.

### Key steps

1. **Identify actor and recipient:** service account, tenant, partner, role, and approved channel.
2. **Determine purpose:** reviewed use case and processing conditions, rejecting arbitrary caller-supplied strings.
3. **Identify asset and version:** source data, labels, content/format changes, and active restrictions.
4. **Constrain row scope:** only objects/records the recipient is authorized for; filter at source if purpose needs a subset.
5. **Map field allowlist:** each permitted or conditional field, and whether masking or transformation is required.
6. **Check granularity:** can full values be replaced by region codes, flags, statuses, or aggregates?
7. **Check operational limits:** record count, size, frequency, link/token TTL, and effective timing.
8. **Build minimal payload:** avoid serializing full entities or writing excluded data to logs/caches.
9. **Enforce at sharing point:** APIs/exports/events/emails/cloud links must enforce conditions, not merely display labels in UIs.
10. **Log minimal audit and lifecycle:** decision, policy version, recipient, field set, and enforcement state.

**Separate policy decision from enforcement.** A PDP may return "send only `order_ref`, `delivery_address`," yet if the downstream adapter still sends the full `OrderEntity`, the decision is unenforced.

## 7. Designing a field-level sharing architecture

~~~mermaid
flowchart TD
    A["Approved purpose + recipient + field registry"] --> P["Policy decision point"]
    B["Actor / service identity + authorization"] --> P
    C["Asset label / content version"] --> P
    U["API, event, or export request"] --> P
    P --> D{"Conditions met?"}
    D -- "No / unclear" --> H["Deny or hold for review"]
    D -- "Yes" --> Q["Query by row scope and field allowlist"]
    S[("Classified data source")] --> Q
    Q --> T["Verified projection / transform / redaction"]
    T --> E["Enforcement: API, file, event, or sharing channel"]
    E --> X["Verified recipient"]
    E -. "Minimal decision and outcome" .-> L[("Audit / monitoring")]
    H -. "Reason code" .-> L
    X --> R["Control receipt, duration, processing accountability"]
    A --> V["Review when purpose, field, or recipient changes"]
    V --> P
~~~

### Trust boundaries

**Source → service:** queries select only needed columns/rows; services have source read permissions commensurate with tasks. Do not grant a service account `SELECT` on unrelated tables merely because the final DTO has two fields.

**Service → policy:** policy reads labels and permissions from trusted registries, ignoring caller-supplied `approved=true` metadata.

**Policy → adapter:** adapters must use **approved projections** instead of re-fetching full entities.

**Adapter → recipient:** channels, destinations, data scope, and execution outcomes must be verified. An "allow" at the PDP does not prove the exact field set was transmitted.

**Recipient → lifecycle:** even after sending minimal data, establish usage terms, retention, onward-sharing rules, and end-of-purpose handling.

## 8. Enforce via allowlists, not denylists alone

An **Allowlist** specifies exact fields permitted for output. A **Denylist** tries to exclude known sensitive fields. Where schemas evolve frequently, allowlists prevent accidentally leaking newly added columns into responses/exports.

### Anti-pattern example

~~~java
// DO NOT DO THIS: serialize full entity then strip a few fields.
Map<String, Object> payload = objectMapper.convertValue(
    orderEntity,
    new com.fasterxml.jackson.core.type.TypeReference<>() {}
);
payload.remove("paymentDetails");
payload.remove("internalNote");
sendToPartner(payload);
~~~

When **supportHistory, fraudFlag, recipientIdentity** are added to the entity, the payload may expose them because the denylist was not updated. Furthermore, **the full entity was already loaded** and passed through `objectMapper`.

### Right direction: use-case schema allowlists

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-081",
  "delivery_location": {
    "province_code": "PROV-A",
    "destination_detail": "Dia diem gia lap"
  },
  "delivery_window": "2026-12-03"
}
~~~

Only needed fields are constructed in the DTO. If contact via a separate approved channel is needed, use an **appropriate contract/version**, rather than always sending phone numbers and asking partners to ignore them when unused.

### Do not equate null with omitted

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-081",
  "recipient_phone": null,
  "purchase_history": null
}
~~~

A payload with `null` values usually lacks **field values**, yet still exposes **structure**, can cause confusion over usage rights, and raises the risk of a future release populating them unintentionally. For out-of-contract data, **omit the fields from output**. However, semantics between **null, absent, and empty string** depend on contracts and must be clearly defined to prevent compatibility errors or mishandling.

## 9. SQL: filtering rows and selecting columns before data leaves the source

### 9.1. A pattern that easily causes over-sharing

~~~sql
-- Unsuitable: retrieves too many columns and lacks partner scoping.
SELECT *
FROM orders
WHERE status = 'READY_FOR_DELIVERY';
~~~

Filtering in Java after reading the table does not undo data from multiple customers or tenants leaving the DB. Mapping to a final DTO does not erase what passed through service memory/caches/logs.

### 9.2. Querying by assigned recipient

Assume tables **shipments** and **carrier_assignments** share tenant and shipment keys. The use case needs only location and delivery window.

~~~sql
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail,
    s.delivery_window
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.shipment_ref = :requested_shipment;
~~~

**Crucial:** tenant/carrier parameters must originate from verified identity/permissions, not raw caller values disguised as authorization. Queries may need assignment expiration, order status, and reassignment rules; this is illustrative, not complete access control.

### 9.3. When a field is only needed in filter conditions

For instance, `tenant_ref` and `carrier_ref` belong in **WHERE/JOIN**, not necessarily in **SELECT/output**. Conversely, if a recipient needs `shipment_ref` to perform the task, it is a clearly justified field.

### 9.4. Not just columns, also row counts

~~~sql
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE
  AND s.delivery_window_start >= :from_time
  AND s.delivery_window_start < :to_time
ORDER BY s.delivery_window_start, s.shipment_ref
LIMIT :server_enforced_page_size;
~~~

Ensure **deterministic pagination, server-enforced limits, and multi-page handling** if the use case genuinely needs many orders. Do not use a short `LIMIT` and silently drop deliveries that must be fulfilled. The goal is preventing uncontrolled responses/exports and ensuring jobs process only authorized records.

## 10. Java/Spring Boot: separating projections by recipient need

A subtle mistake: the service always `SELECT`s the phone number and then **skips serializing** it for some partners. That reduces the payload at the partner boundary, yet **still loads unneeded data inside the service**. Where feasible, choose **distinct DB projections** based on policy decisions.

### 10.1. Two contracts with different scopes

~~~java
package com.example.shipment;

public record BasicDeliveryView(
    String shipmentRef,
    String provinceCode,
    String deliveryLocationDetail,
    String deliveryWindow
) {}

public record DeliveryWithContactView(
    String shipmentRef,
    String provinceCode,
    String deliveryLocationDetail,
    String deliveryWindow,
    String recipientPhone
) {}
~~~

These classes illustrate DTO shapes; real Java implementations should place each public record in its own file or adjust visibility properly. The contact view should be used only when phone contact is a **necessary, approved field**.

### 10.2. Two separate queries, avoiding the union of all fields

~~~java
package com.example.shipment;

import java.util.Optional;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface ShipmentShareRepository
        extends Repository<ShipmentEntity, Long> {

    @Query("""
        select new com.example.shipment.BasicDeliveryView(
          s.shipmentRef, s.provinceCode,
          s.deliveryLocationDetail, s.deliveryWindow
        )
        from ShipmentEntity s
        join CarrierAssignmentEntity a
          on a.tenantRef = s.tenantRef
         and a.shipmentRef = s.shipmentRef
        where s.tenantRef = :tenantRef
          and s.shipmentRef = :shipmentRef
          and a.carrierRef = :carrierRef
          and a.active = true
        """)
    Optional<BasicDeliveryView> findBasic(
        @Param("tenantRef") String tenantRef,
        @Param("shipmentRef") String shipmentRef,
        @Param("carrierRef") String carrierRef
    );

    @Query("""
        select new com.example.shipment.DeliveryWithContactView(
          s.shipmentRef, s.provinceCode,
          s.deliveryLocationDetail, s.deliveryWindow,
          s.recipientPhone
        )
        from ShipmentEntity s
        join CarrierAssignmentEntity a
          on a.tenantRef = s.tenantRef
         and a.shipmentRef = s.shipmentRef
        where s.tenantRef = :tenantRef
          and s.shipmentRef = :shipmentRef
          and a.carrierRef = :carrierRef
          and a.active = true
        """)
    Optional<DeliveryWithContactView> findWithContact(
        @Param("tenantRef") String tenantRef,
        @Param("shipmentRef") String shipmentRef,
        @Param("carrierRef") String carrierRef
    );
}
~~~

**Example limits:** `ShipmentEntity`, `CarrierAssignmentEntity`, and their properties are hypothetical classes. JPQL must be verified against the project's mapping/provider; sample queries do not automatically cover all assignment-time, permission, and status rules. Even when DTOs select exact columns, **inspect generated SQL** in integration tests and avoid unnecessary fetch graphs.

### 10.3. Service invokes only queries with approved fields

~~~java
package com.example.shipment;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShipmentShareService {

    private final ShipmentShareRepository repository;
    private final SharingPolicy sharingPolicy;

    public ShipmentShareService(
        ShipmentShareRepository repository,
        SharingPolicy sharingPolicy
    ) {
        this.repository = repository;
        this.sharingPolicy = sharingPolicy;
    }

    @Transactional(readOnly = true)
    public Object payloadForAuthorizedCarrier(
        TrustedCarrierIdentity identity,
        String shipmentRef,
        String approvedPurposeRef
    ) {
        ShareDecision decision = sharingPolicy.requireApproved(
            identity, shipmentRef, approvedPurposeRef
        );

        if (decision.permitsPhoneContact()) {
            return repository.findWithContact(
                identity.tenantRef(), shipmentRef, identity.carrierRef()
            ).orElseThrow(ShareNotAllowedException::new);
        }

        return repository.findBasic(
            identity.tenantRef(), shipmentRef, identity.carrierRef()
        ).orElseThrow(ShareNotAllowedException::new);
    }
}
~~~

**TrustedCarrierIdentity, SharingPolicy, ShareDecision, ShareNotAllowedException** are hypothetical components. In production systems, policies must prove **recipient, purpose, row-scope, field-set, and decision version**, while queries enforce strong authorization including handling mid-flight assignment changes. If many schemas are needed, use explicit contracts/strategies rather than letting clients supply field names interpolated into `SELECT`.

### Why not rely solely on field-hiding annotations?

Mechanisms like **@JsonIgnore, JSON View, null suppression** help at serialization, yet **do not stop full entities from being loaded**, logged, or sent through another serializer. **Purpose-split DTOs/projections** constrain data across both DB → app and app → recipient boundaries.

## 11. Field-level authorization: never blindly trust requestedFields

An API letting clients choose columns can look flexible:

~~~json
{
  "purpose_ref": "assigned_delivery_fulfillment",
  "fields": ["shipment_ref", "delivery_location_detail", "recipient_phone"]
}
~~~

This list **is only a request**, not an entitlement. If the server concatenates field names directly into SQL or an unconstrained query builder, an attacker could request **payment_details, secret, internal_notes** or probe out-of-contract expressions.

### Safer approach

1. Maintain a **field registry** with field IDs, data types, labels, and permissions per purpose/recipient.
2. Intersect `requestedFields` on the server with the **approved allowlist**, rejecting unknown fields.
3. Use **predefined queries/DTOs** or a query builder allowing only **code-level allowlist identifiers**, never interpolating raw client strings into SQL.
4. Enforce row-scope, tenant, recipient, and record limits on the server.
5. If a request includes forbidden fields, **deny or apply the contract-defined field reduction**; never silently return values.
6. Check label, permission, and purpose changes prior to data transfer.
7. Audit approved/actually sent fields at metadata level without copying real values.

### Prevent clients from probing field/record existence

Errors can leak information if responses differ between "record not found," "record exists but lacks permission," and "phone exists but is hidden." Error handling must avoid exposing unauthorized data while still meeting legitimate diagnostics needs via separate authorized channels.

## 12. Masking, redaction, and transformations before sharing

Including a field in a payload does not mean sending **its full value**. If the purpose needs lower precision, transform data at a trusted point.

| Method | Use case example | Risks/limitations |
|---|---|---|
| **Omit field** | Dashboard does not need `contact_email`. | Cleanest reduction when a field is unnecessary. |
| **Partial masking** | Support staff only needs to verify last digits of a ref code. | Remaining value may still be sensitive; backend may still load full value if masked late. |
| **Generalization** | Analyze by province instead of exact address. | Small groups or combining other data can still infer individuals. |
| **Aggregation** | Period order totals without exporting customer lists. | Detailed filters or overlapping queries can expose information. |
| **Tokenization** | Partner processes via reference codes instead of direct IDs when design permits. | Token mapping systems must be protected; tokens remain linkable data. |
| **File redaction** | Generate PDFs with internal text removed prior to sending. | Must remove text layers, metadata, comments, attachments; visual cover alone fails. |
| **Encryption** | Transmit over protected channels and control who decrypts. | Does not replace purpose or permissions; decrypting recipients still see all sent fields. |

### Three reduction levels

1. **Do not share:** field serves no purpose → drop from query and payload.
2. **Share transformed:** only trailing digits, region code, or statistics needed → transform under control before sending.
3. **Conditional full share:** field is necessary and permitted → transmit over appropriate channel, recipient, permissions, and duration.

**Do not use masking to justify writing full raw values to logs, caches, or attachments.** If the output format permits recovering source data, technically verify the transformation.

## 13. Sharing via events, webhooks, and message brokers

A common issue is a service publishing **OrderUpdated** with the entire `OrderEntity` so "any consumer can take what it needs." Each consumer has different purposes and permissions; a consumer needing only status should not receive addresses, emails, or payment info.

### Overly broad event

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-0042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "support_history": ["Noi dung gia lap"],
  "payment_details": "EXCLUDED_IN_CORRECT_DESIGN"
}
~~~

`payment_details` here is merely a **placeholder marker**, highlighting an overly broad schema. A consumer ignoring it does not reduce data sent to the broker or stored in queues/replicas/dead-letters.

### Purpose-bound event

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-0042",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T06:00:00Z"
}
~~~

Shipping consumers may need a dedicated event/flow with an **approved delivery payload**. Do not cram every possible use into one event broadcast to many groups. Restricted information must also be protected via topic ACLs, tenant separation, broker encryption where needed, schema registries, retention, and DLQ controls.

### Often-overlooked data paths

- **Retries and DLQs:** may retain payloads longer than primary flows.
- **Message replay:** may resend data after permissions/partners change.
- **Schema evolution:** adding fields to events can expose them to all consumers automatically.
- **Monitoring and tracing:** may log full bodies into orchestration logs.
- **Data lake ingestion:** consumers may dump raw events into analytics stores with different purposes.

Event/queue classification and retention must examine **actual content**, not merely a topic name like `status-events`.

## 14. Files, CSVs, spreadsheets, PDFs, and emails: field-level sharing beyond APIs

Field-level sharing is not just JSON. In operations, file exports and forwarding documents can make over-sharing even easier.

### 14.1. CSV/spreadsheets

- Generate **export files from a purpose-specific query/DTO allowlist**.
- Remove unneeded columns **before writing the file**, rather than merely hiding columns in spreadsheets.
- Check workbooks for **hidden sheets, formulas, comments, metadata, named ranges, or copies** exposing unintended data.
- Avoid taking a file exported for an internal group and forwarding it to a partner needing only a subset.
- For CSVs, note that fields starting with certain characters can trigger **formula injection** when opened in spreadsheets; handle untrusted source values appropriately for the export format, without dropping permission checks just because columns were reduced.

### 14.2. PDFs/documents

Create **dedicated sharing copies** with permitted content; inspect text layers, comments, images, text inside scans, edit histories, and embedded files. Putting a black box over a phone number does not prove original content is gone. Redaction outputs must be verified with appropriate tools and processes prior to release.

### 14.3. Emails and attachments

An email body may look benign while an attachment holds customer records. Sharing policies must evaluate **the entire transmitted package**, recipients, forwarding addresses, and post-send storage paths. Do not use a low label on the email body to assume attachments are safe.

### 14.4. Dashboards/BI

Hiding a column on screen **is insufficient** if export permissions or underlying data APIs remain open. Enforce field/row policies at trusted layers, checking drill-downs, filters, and group counts. A group of size one can allow inferring personal information even if the dashboard displays a single number.

## 15. Derived assets and aggregate impact

**You cannot simply count fields** to determine sensitivity. One privileged token field can be more sensitive than dozens of public fields. Conversely, several seemingly ordinary columns can **combine into a personal profile**.

### Four easily misjudged scenarios

1. **No name remains, yet a stable identifier remains:** a `customer_ref` can link with data elsewhere to identify a person.
2. **No address remains, yet timestamps and precise locations remain:** a location sequence can suffice to infer behavior.
3. **Report contains only totals, yet groups are tiny:** filtering by location/week may let someone deduce data about an individual.
4. **Two bounded sources are shared, yet the recipient joins them:** combined impact can exceed each independent source.

### Output assessment principles

| Question | Reason |
|---|---|
| Can the recipient link this field with other IDs? | Tokens/pseudonyms may not eliminate identifiability. |
| Do filters allow isolating one person or event? | Aggregated outputs may still allow inference. |
| How many people/records fall into each group? | Scale and inference potential affect protection levels. |
| Can omitted fields be recovered from metadata, URLs, or sidecar files? | Field-level sharing must cover the entire package. |
| Does the recipient hold multiple datasets from the same organization? | Data combination can raise aggregate impact. |

**Do not automatically downgrade labels** because a direct identifier column was removed. Labels on derived outputs must be assessed by **content, context, recipient, and linkability**. Likewise, do not mechanically force every aggregated report to inherit the source's highest label if outputs have been properly evaluated and risk-reduced.

## 16. Policy-as-data: defining reviewable field-level sharing

A documented policy record should specify **who may receive, for what purpose, which fields, when, and under what conditions**, alongside evidence and owners.

~~~yaml
# Governance policy illustration, not a live DLP engine config.
sharing_policy_id: carrier_delivery_field_policy
policy_version: 3
business_owner: order_operations
security_review_ref: review-example-2026-11
purpose_id: assigned_delivery_fulfillment
source_asset: order_delivery_records
classification_policy_ref: approved_delivery_classification
recipient:
  category: approved_carrier
  identity_source: trusted_recipient_registry
  require_active_assignment: true
  approved_channel: partner_delivery_api
row_scope:
  tenant: authenticated_tenant
  carrier: authenticated_carrier
  assignment_state: active
  max_records_per_response: 100
field_contracts:
  basic_delivery_v2:
    allowed:
      - shipment_ref
      - province_code
      - delivery_location_detail
      - delivery_window
    prohibited:
      - purchase_history
      - payment_details
      - internal_support_note
      - marketing_profile
  phone_contact_v1:
    extends: basic_delivery_v2
    additional_allowed:
      - recipient_phone
    condition: approved_phone_contact_is_necessary
    require_separate_approval: true
transforms:
  validate_no_extra_fields: true
  deny_unknown_schema_fields: true
  do_not_serialize_source_entity: true
enforcement:
  check_access_before_query: true
  enforce_row_and_field_allowlist: true
  recipient_change_action: reauthorize
  stale_policy_action: hold
  approved_contract_only: true
  audit_actual_exported_field_set: true
exceptions:
  require_authorized_owner_approval: true
  time_bound: true
  exclude_non_overridable_prohibitions: true
retention_policy_ref: approved_partner_delivery_schedule
review_triggers:
  - recipient_changed
  - purpose_changed
  - new_field
  - schema_version_changed
  - new_downstream_consumer
  - classification_changed
  - data_scope_expanded
~~~

These values are **a design template** and have no effect unless implemented in backends, registries, queries, DTOs, adapters, and recipient controls. Writing `require_separate_approval` in YAML does not replace actual approval by authorized persons. Limits and field sets must be evaluated by owners in the real system.

### Field registries should include

| Attribute | Example | Role |
|---|---|---|
| **field_id** | `recipient_phone` | Stable identifier even if physical column names change. |
| **description** | Contact channel during order delivery. | Explains what the data actually holds. |
| **category/label** | Contact data / Confidential per policy. | Guides protection requirements; does not unilaterally decide sharing. |
| **allowed_purposes** | `assigned_delivery_fulfillment` conditionally. | Reduces out-of-scope reuse. |
| **allowed_recipients** | `approved_carrier` with assignment. | Bounds receiving endpoints. |
| **granularity** | Full phone only when contact method requires. | Avoids sending full values needlessly. |
| **owner/reviewer** | `order_operations` / `authorized_review_group`. | Accountability and change-handling path. |
| **retention_ref** | `approved_partner_delivery_schedule`. | Defines handling when purpose ends. |

Registries should not store **real phone numbers or real values** merely to explain what a field is used for.

## 17. Schema evolution and over-sharing bugs when adding fields

A schema can grow from 12 to 15 fields over a few sprints. If a system shares by **serializing entities or `SELECT *`**, those three new fields can appear in APIs/exports without review.

### Changes requiring scrutiny

- Adding columns **fraud_score, identity_document_ref, support_history** to an entity used by a partner endpoint.
- Changing an event from order status to a detailed payload because "a new consumer needs it."
- Adding fields to JSON responses without bumping version or updating contracts.
- Enabling a new field in GraphQL/BI queryable by any client.
- Switching a value source from masked data to full raw data.
- Changing data types from province code to exact coordinates.
- Changing permissions or recipients after a sharing agreement was approved.

### Preventive mechanisms

1. **Fixed DTOs/allowlists per contract version**; new fields do not leak in automatically.
2. **Contract tests** comparing actually emitted field sets against approved manifests.
3. **Code review / approval gates** when changing field-sets, purposes, recipients, or granularity.
4. **Schema registries** and controlled change policies for events/webhooks.
5. **Negative tests** ensuring new sensitive fields are not emitted even when source entities expand.
6. **Compatibility management:** provide consumer migration paths when removing old fields; when adding new fields, open only within appropriate scope.
7. **Inspect actual post-serialization payloads** in test environments rather than relying solely on declared DTO types.

**Do not automatically allow unknown fields for "forward compatibility"** on sensitive channels. If a contract allows ignoring unknown fields, verify those fields **are not stored, forwarded, logged, or propagated** by another layer.

## 18. Permissions, consent/processing conditions, and purpose limits

A partner with a confidentiality agreement or a validly logged-in employee **does not automatically inherit all processing rights**. Field-level sharing must independently check:

**Authorization:** actor is allowed to perform the action, recipient is permitted to receive **exact fields and records** by role/assignment, and the system supports revocation.

**Purpose/processing condition:** processing activity and purpose have been reviewed under applicable policy and law. **Do not assume every activity requires consent**, nor assume "having consent" permits using every field for every purpose. Assess suitability of processing conditions, scope, and related obligations.

**Classification:** sensitivity of fields/field groups and combined sets determines protection requirements. High labels do not prohibit all business workflows, nor do they automatically permit sharing once encrypted.

**Data minimization:** even when processing is permitted, share only **necessary** fields/rows/granularity.

**DLP/sharing controls:** an enforcement point must verify destinations, block disallowed channels, inspect files/attachments, and log outcomes. One cannot claim "DLP protects it" if running in monitor-only mode or if adapters bypass enforcement.

### Avoid implicitly reusing old data for new purposes

Having shared `contact_email` with an order notification service does not permit passing that list to a new marketing tool. Purpose changes require assessing **purpose, processing conditions, recipients, field-sets, notice/transparency where appropriate, contracts, and retention** before opening flows.

## 19. Exceptions and approving extra shared fields

In operations, a partner may temporarily need an extra field to resolve an issue. Do not turn exceptions into permanent entitlements or let users click "Override" themselves.

### Sample exception record

~~~yaml
exception_ref: field-share-exception-009
policy_ref: carrier_delivery_field_policy:v3
asset_scope_ref: assigned_shipments_for_case_042
asset_version_ref: approved_snapshot_7
requester_ref: staff-ref-017
recipient_ref: verified-carrier-ref-008
purpose_ref: resolve_failed_delivery_case_042
additional_fields:
  - recipient_phone
reason_code: temporary_contact_needed_for_reassignment
reviewed_by_ref: authorized-data-owner-ref-002
approved_channel: approved_partner_delivery_api
max_record_scope: assigned_case_shipments_only
effective_from: "2026-12-01T00:00:00Z"
expires_at: "2026-12-02T00:00:00Z"
hard_prohibition_override: false
audit_ref: field-share-audit-009
review_after_expiry: true
~~~

This exception example **does not grant permissions on its own**. Reviewers must verify the recipient, necessity, lower-data options, and non-overridable prohibitions. Certain fields or use cases may be **ineligible for exceptions** under applicable rules/policies.

### Exception lifecycle

1. Requester specifies **extra fields, records, reason, recipient, and duration**.
2. Owner/reviewer compares against purpose-to-field mapping, considering masking or alternate channels.
3. Check processing conditions and non-overridable hard-deny rules.
4. Approve within narrow scope or deny; record reason code.
5. Enforcement updates per verified grant; **do not modify global allowlists** for a single case.
6. Auto-expire per mechanism and re-check; handle recipient copies per appropriate obligations.

Do not paste raw requested data into tickets merely to explain an exception; use `asset_ref`, `field_id`, synthetic samples, and authorized evidence-access channels.

## 20. Protecting payloads at enforcement points and in transit

Even a minimized payload needs protection when transmitted.

### For APIs

- Authenticate actor/service and recipient; check authorization **before queries and at data emission points** as appropriate.
- Serialize only verified DTOs; restrict record/page sizes and filter conditions.
- Use appropriate transport security; avoid passing secrets in URLs/query strings when unnecessary.
- Limit rate/export volume so partners cannot query incrementally to reconstruct entire out-of-scope datasets.
- Prevent error handlers or debug middleware from logging full request/response bodies.
- When authorization depends on versions/snapshots, handle **TOCTOU** if assignments, labels, or data change between check and send.

### For file exports

- Create a **new file from the allowlist**, rather than editing a full file hoping hidden columns stay unread.
- Limit record sets, column names, sheets, metadata, and output formats.
- Set download permissions, link expiration, destinations, and storage/forwarding conditions.
- Inspect post-export files to ensure no out-of-contract columns/values/attachments exist.
- Track temporary exports and delete on schedule; do not assume a source command deletes copies held by the recipient.

### For messages/events

- Use topics/queues with ACLs and purpose-bound schemas.
- Restrict replays, retries, DLQs, retention, and ingestion into new stores.
- Classify events by **actual content** and limit consumers.

### For partners

Define processing responsibilities, usage scope, appropriate subprocessors/storage locations, timeframes, incidents, and return/deletion methods under applicable conditions. An HTTPS channel does not prevent a recipient from keeping data too long or using it for other purposes.

## 21. Audit: recording shared field sets without retaining raw data

For accountability, know **who shared what in terms of schema and scope**, with whom, under which rules, and the enforcement outcome. There is no need to duplicate entire sensitive payloads into audit logs by default.

~~~json
{
  "event_id": "field-share-00042",
  "occurred_at": "2026-11-30T08:00:00Z",
  "actor_ref": "partner-service-ref-08",
  "recipient_ref": "approved-carrier-ref-008",
  "purpose_ref": "assigned_delivery_fulfillment",
  "asset_ref": "shipment-data",
  "asset_version": 7,
  "policy_ref": "carrier_delivery_field_policy:v3",
  "contract_ref": "basic_delivery_v2",
  "exported_fields": [
    "shipment_ref",
    "province_code",
    "delivery_location_detail",
    "delivery_window"
  ],
  "row_scope_ref": "assigned_shipments",
  "record_count": 14,
  "channel": "partner_delivery_api",
  "decision": "ALLOW_WITH_CONTROLS",
  "enforcement_status": "delivered_to_verified_recipient",
  "correlation_ref": "request-ref-0042"
}
~~~

All IDs and timestamps above are **synthetic data**. Audit metadata can help link to individuals or business behavior, so audits also require **appropriate labels, restricted permissions, integrity protection, retention, and end-of-life handling**.

### Decision vs. delivery

| State | Interpretation |
|---|---|
| **ALLOW_DECIDED** | Policy permits conditionally; does not prove exact content was transferred. |
| **PAYLOAD_VALIDATED** | Fields/rows/schema verified against contract at control point. |
| **TRANSFER_ATTEMPTED** | Adapter initiated transmission. |
| **TRANSFER_CONFIRMED** | Appropriate technical evidence of transmission outcome to destination. |
| **BLOCKED_BEFORE_TRANSFER** | Stopped at enforcement point prior to transfer. |
| **DETECTED_AFTER_TRANSFER** | Violation detected post-send; treat as incident, do not record as successful block. |

Do not claim a recipient **deleted data after receipt** merely because an API returned 200 or the source expired a link. Track downstream according to technical capabilities and agreed terms.

## 22. Retention, deletion, backups, and copies after sharing

Field-level sharing **reduces the volume transferred**, yet once data reaches another system, it may appear in the recipient's **databases, logs, caches, search indexes, events, downloaded files, backups, snapshots, and test environments**.

### Lifecycle map

~~~mermaid
flowchart LR
    S[("Classified source")] --> P["Projection by field/row policy"]
    P --> T["Approved payload"]
    T --> A["API / event / file"]
    A --> R[("Recipient store")]
    A -. "Minimal log" .-> L[("Source audit")]
    A -. "Retry / queue" .-> Q[("Temporary copy")]
    R --> C[("Recipient cache / export")]
    R --> B[("Recipient backup")]
    R --> D["End of purpose / retention / processing obligation"]
    D --> E["Delete / return / restrict use per conditions"]
    Q --> F["Clean temporary copies on schedule"]
    T --> V["Review when scope, schema, or partner changes"]
~~~

### Mandatory questions

1. How long does the recipient retain each field and for which exact purpose?
2. Is it forwarded to other systems or third parties? What conditions apply?
3. What retention applies to copies in retries, DLQs, exports, and tickets?
4. Is data copied to staging/test or other analytics stores?
5. When an order is canceled or processing rights change, which copies can be updated, deleted, or retired?
6. Backups/restores can resurrect expired data; what is the post-restore reconciliation process?
7. Can deletion/revocation tasks be evidenced via metadata without duplicating raw data?

**There is no single universal retention period for all fields.** Schedules must reflect purpose and applicable obligations. **Instant deletion across all backups or recipient devices cannot be promised** if architectures do not support it. Document responsibilities, limitations, and suitable measures clearly.

### Relabeling does not revoke previously shared data

If a source file is upgraded from Internal to Confidential, old exports at recipients may still exist. Verify permissions and sharing paths, and handle links, exported files, copies, and appropriate notifications. Changing metadata labels in a catalog does not recall data from every place it passed through.

## 23. Testing field-level sharing end-to-end

Do not merely assert that an API returns few fields. Verify **queries, authorization, schemas, actually serialized data, copies, and outcomes at the recipient**.

| Test case | Synthetic data / condition | Expected result |
|---|---|---|
| **Basic contract** | Order with name, phone, payment, support note; partner uses `basic_delivery`. | Only allowlisted fields are loaded and sent. |
| **Conditional contact** | One partner approved for contact channel, another not. | Query/DTO with phone runs only for authorized use case. |
| **Cross-tenant** | Tenant A/B share identical `shipment_ref`. | Cannot retrieve fields or records of the other tenant. |
| **Row scope** | Partner assigned only 2 of 10 orders. | Only the two matching orders; remaining 8 not loaded/pushed. |
| **Unauthorized field** | Client requests `payment_details`. | Denied or handled per contract; value never emitted. |
| **Schema evolution** | Entity adds `identity_document_ref`. | Old contract does not automatically include new field. |
| **Stale label** | Content/version changes after sharing approval. | Reauthorize/review per policy; do not reuse stale approval. |
| **Recipient changed** | Partner permissions revoked mid-job. | Revalidated at appropriate point; no out-of-scope sends. |
| **Cache/event leakage** | Forbidden field contains synthetic marker string. | Absent from shared caches, messages, or sent payloads. |
| **Log leakage** | Serialization error on field holding synthetic marker. | Logs/traces do not dump full objects or raw data. |
| **CSV hidden column** | Synthetic workbook has hidden column, comment, extra sheet. | Export drops out-of-contract data, not just hidden. |
| **PDF redaction** | Test PDF has text layer with marker under redaction box. | Redacted copy fails until marker is unextractable from output. |
| **Aggregate small group** | Report has a single-person group. | Disclosure policy blocks/coarsens or routes to review. |
| **Exception expiry** | Phone approval expires. | Additional field sharing permission ceases. |
| **Direct API bypass** | Call export endpoint directly, bypassing UI. | Backend enforces same row/field/purpose policy. |
| **Transfer outcome** | PDP decides block, or adapter fails. | Reports accurate enforcement outcome; never logs blocked if sent. |
| **Replay** | Old event replayed after recipient changes. | Permissions and replay rules evaluated; no out-of-scope expansion. |
| **Retention/restore** | Synthetic backup holding expired export is restored. | Reconciled and handled per current policy; no continued mis-sharing. |

### Illustrative Gherkin

~~~gherkin
Feature: Field-level sharing for partner delivery

  Scenario: Basic recipient gets only approved fields
    Given an order contains delivery contact and purchase history
    And the carrier is authorized for the shipment
    And the approved contract is basic_delivery_v2
    When the carrier requests its assigned shipment
    Then the service selects only fields allowed by basic_delivery_v2
    And the response contains no phone, payment or purchase history
    And the audit event lists field identifiers without field values

  Scenario: Partner cannot obtain a field outside its purpose
    Given the partner is approved for delivery but not payment processing
    When the partner requests payment_details in a field selection
    Then the service does not return that field
    And the policy decision is recorded with a safe reason code

  Scenario: A recipient change invalidates an earlier approval
    Given an export was approved for a particular carrier
    And the shipment is reassigned to another carrier
    When the original carrier retries the export request
    Then current assignment and recipient policy are re-evaluated
    And the original carrier receives no data outside current authorization

  Scenario: A new entity property must not leak into an old contract
    Given a new sensitive property is added to the source entity
    When the application serializes basic_delivery_v2
    Then the new property is not present in the API or event payload
    And integration tests verify the emitted schema and source projection
~~~

These are **intended test criteria**, not evidence that a real system ran them. Use strictly synthetic fixtures and verify steps not directly visible in the UI.

## 24. Monitoring field-level sharing quality

A system can boast "100% of APIs use DTOs" yet still send more columns than the purpose requires, or use clean DTOs while queries load entire profiles and write them to cache. Multiple complementary metrics are needed.

| Metric | Meaning | Note |
|---|---|---|
| **Field-contract coverage** | Share of sharing channels with approved field allowlist/owner/purpose. | Presence of a schema file does not prove enforcement. |
| **Unexpected-field rate** | Frequency of payloads emitting fields absent from the contract. | Use schemas/fixtures; do not record real values in metrics. |
| **Rows per recipient/response** | Detects exports exceeding row scope or rising volume. | Tie to purpose; fewer records is not always right. |
| **Sensitive-field exposure surface** | How many channels/layers hold sensitive fields. | Avoid measuring by collecting new sensitive values. |
| **Recipient-purpose mismatch** | Sending right fields to wrong recipient or purpose. | Requires checking registries and policy decisions. |
| **Denied field requests** | Count of disallowed fields requested. | Do not assume every invalid request is an attack; may be integration bugs. |
| **Schema-change review lag** | Delay from field addition to contract/policy update. | Automate leak prevention during wait windows. |
| **Enforcement outcome** | Are field/row policies enforced at actual transfer points? | Distinguish allow decision, transfer attempted, and delivered. |
| **Downstream retention coverage** | Recipients and copies have lifecycle accountability. | Do not claim successful deletion without appropriate evidence. |
| **Review/exception backlog** | Pending approvals and overdue exceptions. | Backlogs can incentivize uncontrolled shadow sharing. |

### Balancing performance and minimization

Reducing fields often lowers network payload, memory, and serialization overhead, yet does not guarantee faster queries if schemas, indexes, or joins are poorly designed. Monitor **actual SQL, DB → app bytes, app → recipient bytes, field counts, record counts, p95 latency, and query counts**. Do not trade away authorization, accuracy, or needed data merely to cut bytes.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing full entities because "partner has an NDA." | Sends out-of-purpose fields to recipient. | Purpose-to-field contracts and row/field allowlists. |
| Hiding columns in UI while backend returns data. | Browser/client still receives values. | Drop at query/DTO before transmission. |
| Using denylists for exports. | New fields slip through automatically. | Contract/versioned allowlists, schema-change tests. |
| Filtering fields only, without filtering records. | Partner receives unassigned order data. | Row-scope authorization in trusted queries. |
| Trusting client-sent recipients or purposes. | Easy spoofing of permissions/context. | Server-verified registries/identities/approvals. |
| Using null to represent all unauthorized fields. | Bloated schema, confusion, leaks on refactors. | Contract specifies omitted fields and clear semantics. |
| Masking after logging/caching the full object. | Raw data still duplicated. | Transform or exclude at earliest appropriate boundary. |
| Encrypting and assuming sending anywhere is valid. | Recipients can decrypt and misuse data. | Verify purpose, permissions, scope, and decryption keys. |
| Letting all consumers share one "full record" event. | Data flows to brokers/DLQs/data lakes unnecessarily. | Purpose-bound event schemas and narrow consumer ACLs. |
| Hiding spreadsheet columns instead of deleting. | Recipients can unhide columns. | Generate fresh files from allowlists and inspect output. |
| Covering PDF text with black boxes. | Text layers, metadata, or revisions retain data. | Real redaction, verified on released output. |
| Ignoring small groups in reports. | Individuals inferable even from counts. | Assess outputs, granularity, and aggregate impact. |
| Forgetting DTO/source queries still load all fields. | Backend over-processing and side-channel leaks. | Proper projection at source, verify SQL. |
| Using Confidential label as license to send all fields. | Classification does not replace purpose/minimization. | Evaluate fields and records per recipient. |
| Unbounded or unapproved exceptions. | Extra field access persists indefinitely. | Scope, authority, expiration, audit, and review. |
| Letting API clients pick arbitrary fields. | Can read unauthorized fields or inject queries. | Trusted field registries/allowlists and query builders. |
| Ignoring replays, retries, and backups. | Old data keeps propagating after permissions change. | Data maps, invalidation/re-auth, retention/restore. |
| Audits storing raw payloads as "proof." | Creates secondary sensitive stores. | Metadata field IDs, scope, outcomes, and dedicated access. |

## 26. Practical exercise: designing data sharing for a booking platform

### Context

A booking platform has an **appointments** table with fields:

~~~text
appointments(
  appointment_ref, tenant_ref, service_type, location_code,
  appointment_time, appointment_status, updated_at,
  customer_name, contact_email, contact_phone,
  home_address, identity_document_ref, free_text_note,
  support_history, payment_reference
)
~~~

The platform has four recipients:

1. **Booking location/store:** needs service, time, appointment point, and workflow-defined appointment identifier.
2. **Reminder provider:** needs only info to send via the customer-chosen channel when processing conditions apply.
3. **Operations analyst:** needs only total appointment counts by location/week.
4. **Payment processing partner:** needs payment references/details per approved use case, without home address or support history.

The application currently has `getAppointmentFull(ref)` returning the full entity. Services then apply `@JsonIgnore` to hide some fields. Event `APPOINTMENT_UPDATED` pushes the entire entity onto a shared topic. Excel files sent to stores have the `identity_document_ref` column hidden. The export endpoint lets clients send an arbitrary `fields` array and `tenant_ref`. The analytics job loads the entire `appointments` table, filters by week in Java, and counts; test data uses copies of the real database.

### Assignment requirements

1. Write **specific purposes** for the four recipients; name one activity each party must **not** infer permission for.
2. Build a `purpose × recipient × field` matrix using R/C/D/N and justify `contact_email`, `home_address`, `identity_document_ref`, `support_history`, and `payment_reference`.
3. For stores, propose a **minimal DTO** for the appointment list and **row scope** by tenant/location/assignment.
4. For the reminder provider, design two schemas by channel (**email or in-app**) if needed; why should both email and phone not always be sent?
5. Write a `SELECT` projection from `appointments` fetching only fields needed for the store use case, with source-level permission/tenant conditions.
6. Design verification for `requestedFields` without trusting the client, combining registries and approved allowlists.
7. Propose replacing the full-entity event with **purpose-specific event schemas**; list replay and DLQ risks.
8. Explain why **hidden Excel columns** and **`@JsonIgnore` after full entity load** fail to minimize data across boundaries.
9. For counts by location/week, propose an SQL aggregate and how to assess very small groups.
10. Design an audit event containing only field IDs, recipient, purpose, row scope, timestamp, policy version, and enforcement outcome.
11. Write at least **eight tests** covering cross-tenant, out-of-allowlist fields, new schemas, serializers, exported files, caches/logs, events, and retention.
12. Describe the workflow when a sensitive field is mistakenly sent to a recipient: scoping, stopping further sends, preserving evidence, notifying/escalating, and handling copies per applicable processes.

### Reference solution guidance

**Stores** may need appointment code, service type, location, time, and status; contact fields are added only if check-in or communication workflows require and approve them. **Reminder providers** need only the chosen contact address/channel plus minimal info to send the notice; no document images, support history, or home addresses. **Analysts** should receive counts by location/week, not individual names or emails. **Payment partners** need fields defined under the payment contract, not the full appointment.

The export endpoint must authenticate the actor, resolve tenant from trusted context, filter permitted appointments, and export only approved field sets. Shared Excel files must be **regenerated with exact columns**, leaving no `identity_document_ref` in hidden columns. Events must separate status notifications from contact data; do not push full entities into brokers for consumers to filter.

### Evaluation criteria

| Criterion | Passing indicator |
|---|---|
| **Purpose and recipient** | Sufficiently specific descriptions, owners, and condition check paths. |
| **Column + row minimization** | Field allowlists paired with tenant, object, and time limits. |
| **Trust boundary** | Client-asserted fields/tenants/approvals not trusted. |
| **Technical projection** | Queries/DTOs/events/files use right schemas without excess load/serialization. |
| **Derived impact** | Small-group stats and linkable data assessed. |
| **Audit + lifecycle** | Minimal evidence recorded; retention, deletion/backup, and recipient accountability defined. |
| **Validation** | Tests cover source → app → recipient, not just UI. |

## 27. Field-level sharing implementation checklist

1. **Is the purpose specific enough?** Which fields are needed for the real task, and why?
2. **Is the recipient verified?** Partner/actor/tenant/channel approved via trusted source?
3. **Is there a mapping owner?** Who approves field sets and changes?
4. **Does each field have an explicit decision?** Allowed/conditional/derived/prohibited with rationale?
5. **Is granularity limited?** Need full address, region code, or aggregate counts?
6. **Is row scope right?** Only records the recipient is authorized for by tenant/assignment/purpose?
7. **Are current labels and policies checked?** Never trust stale labels or client requests?
8. **Do DTOs/allowlists block new fields?** No full entities, `SELECT *`, or denylists by default?
9. **Are only needed fields fetched from source?** SQL/JPA projections truly verified?
10. **Do transforms prevent hidden data leaks?** Masking/redaction, file metadata, text layers, and histories reviewed?
11. **Do events and APIs use purpose-bound contracts?** Are consumers spared fields they do not need?
12. **Do exports/CSVs/Excel truly drop columns?** Not merely hiding columns or sheets?
13. **Is re-identification from outputs prevented?** Linkability, small groups, and aggregate impact checked?
14. **Is there a policy for unknown fields?** Not silently passed for "compatibility"?
15. **Are exceptions bounded?** Authority, reason, recipient, asset/version, fields, rows, and expiration?
16. **Are audits minimal?** No raw payloads, secrets, or unneeded personal data logged?
17. **Are copies in the data map?** Queues, DLQs, caches, exports, search, logs, tests, backups, and destinations?
18. **Are retention/deletion verifiable?** Recipient accountability and clear limits on copied data?
19. **Are there end-to-end tests?** Cross-tenant, direct API, schema changes, events, files, serialization, and revocation?
20. **Are reviews triggered on purpose or partner changes?** Field sets do not persist indefinitely after use cases end?

**Field-level sharing turns minimization into a verifiable data contract per purpose and recipient.** Rather than sharing full records hoping recipients discard extras, systems must **filter the right rows, select the right fields, reduce granularity at the source, and enforce permissions at transfer points**. Linked with classification, DLP, masking, audits, retention/deletion, and management of all copies, organizations can share business-critical information without unnecessarily expanding data exposure and incident impact.
