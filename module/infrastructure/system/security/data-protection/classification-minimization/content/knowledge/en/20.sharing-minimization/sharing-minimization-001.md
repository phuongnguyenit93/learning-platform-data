# Data sharing purpose

## Learning objectives

After this lesson, learners can:

- Explain **data sharing purpose**: why a dataset is transferred to **a specific recipient**, to perform **a defined activity**, within **the necessary scope and duration**.
- Distinguish sharing purpose from **original collection purpose**, **processing basis/conditions**, **contractual basis**, **technical reason for an API**, **classification labels**, and **access permissions**; without replacing this concept with a phrase like "to support business operations."
- Build a **purpose → recipient → data fields → row scope → action → timing → retention → onward sharing** matrix, thereby identifying which data is needed, which data must be excluded, and which data requires additional assessment.
- Design **purpose-bound sharing** for APIs, events/messages, CSV exports, dashboards/BI, vendor integrations, support tickets, and data replication paths; know when to use **projection, aggregation, masking, pseudonymization**, or not share at all.
- Determine requirements for approval, authorization, recipient verification, processing conditions, metadata, secondary-use restrictions, and change management.
- Manage the lifecycle of shared copies: metadata logs, copies, caches, logs, retry/DLQ, archives, backups, vendors, test data, retention, and valid deletion/restriction-of-processing requests.
- Practice verifying that **only the right data is transferred to the right recipient and for the right purpose**, with technical and governance evidence, rather than relying solely on statements in documentation.

## 1. What is data sharing purpose?

**Data sharing purpose** is **the specific, predefined processing objective** for which providing, transferring, granting access to, or permitting the use of data to a recipient is intended. The purpose must be clear enough to assess **what data the recipient genuinely needs, what they will use it for, for how long, and whether it may be transferred onward**.

For example, an online store sends order information to a shipping carrier to **deliver a package currently being processed**. This purpose may require the name, delivery address, appropriate contact number, and tracking number; it **does not automatically include** sending date of birth, search history, fraud risk score, marketing preferences, or the entire customer profile.

Example of a scoped statement:

> "Share the recipient and shipment information necessary for an approved shipping partner, in order to coordinate and complete the delivery of orders currently assigned to that partner, solely for the duration required for the delivery workflow and applicable obligations."

The statement above still needs to be checked against actual data, processing conditions, contracts, and policies; it is not automatic evidence permitting the transfer of any field.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this topic belongs to the **Sharing Minimization** chapter because defining purpose is the prerequisite for designing **reductions in the number of fields, records, recipients, copies, and the time data exists outside its source**. Classification/labels, masking, permissions, logs, backups, test data, retention, and deletion are linked controls applied after knowing **why data must cross a boundary**.

> **Principle:** The fact that a system **has data** does not mean every recipient **needs that data**. Every sharing path must have its own purpose and minimal dataset.

### 1.1. "Sharing" is broader than sending a file externally

In this lesson, *data sharing* is considered across:

- **Internal to the organization:** a support team viewing data from the orders team; an analytics service receiving events; a BI department loading data from a warehouse.
- **Between systems:** Checkout API calling Shipping API, a topic subscribed to by multiple consumers, ETL copying data into a search index.
- **With external parties:** shipping carriers, payment gateways, email providers, observability providers, analytics partners.
- **Via exports and access grants:** downloading CSVs, generating share links, providing dashboards, sending files via tickets, opening access to object storage, or allowing partners to call APIs.
- **Operational copies:** creating copies for staging/test, incident investigation, backup, or archive; not all of these flows are "sharing with a third party," but all have **destinations and access scopes** that require assessment.

Transmission paths are not limited to HTTP requests: caches, queues, retries, dead-letter queues, logs, and copies can also cause data to reach places outside its original purpose.

### 1.2. A clear purpose must be verifiable

"Product improvement," "analytics," "partner support," and "operations" are usually **too broad** if used as justification for all fields and all recipients.

Better verifiable purposes:

- "Calculate the count of successfully delivered orders per week, by shipping carrier."
- "Send payment status and transaction IDs required for reconciliation of a specific period."
- "Contact the recipient to handle the delivery of an assigned shipment."
- "Record privilege-change events for administrative accounts to detect and investigate anomalous actions."

These statements enable asking **which fields are necessary, which fields can be aggregated, and when there is no longer a reason to retain the data**.

## 2. Distinguishing non-interchangeable concepts

| Concept | Core question | Example |
|---|---|---|
| **Collection purpose** | Why is data collected at the source? | Collect address to fulfill a delivery order |
| **Data sharing purpose** | Why is data transferred or opened to this recipient? | Allow carrier to deliver assigned orders |
| **Recipient purpose / permitted use** | What is the recipient permitted to use the data for? | Plan routes, deliver goods, and handle returns per agreement |
| **Legal basis / processing condition** | What legal condition applies to the processing/sharing activity? | Must be assessed by law, role, and applicable context |
| **Classification label** | What level of protection does the data require? | `CONFIDENTIAL` or `RESTRICTED` per sample policy |
| **Authorization** | Who may view/transfer/modify which data? | Shipping Worker reads only orders it processes |
| **Data category** | Which group does the information belong to? | Contact, location, transaction, behavioral data |
| **Retention purpose** | Until when and why is a copy kept? | Support delivery/reconciliation/defined obligations |
| **Onward sharing** | Does the recipient transfer data onward to anyone? | Carrier transfers minimal fields to last-mile delivery unit |
| **Audit/evidence** | What proves what was approved and executed? | Policy version, recipient, field set, decision, outcome |

**Purpose is not authorization.** A service knowing the `P-DELIVERY` purpose is still not automatically permitted to read arbitrary orders; service identity, tenant, order, fields, and recipient must be verified.

**Purpose is not legal basis.** A statement "to send advertising" does not itself establish a lawful processing condition. Conversely, having a defined processing condition does not permit unlimited collection/sharing beyond what is necessary. Specific obligations such as transparency, consent, cross-border data transfers, data subject rights, or incident notification must be assessed in context rather than assuming one legal rule applies to all cases.

### 2.1. The same field can serve multiple purposes

A recipient's phone number may be needed for delivery, post-delivery support, or transaction verification. These purposes **do not automatically allow** a carrier to use the number for marketing or a BI team to read the number when only statistics are needed.

Designs should store each **purpose** independently with its list of **permitted fields and recipients**, rather than a single `share_phone=true` flag applied across all parties.

### 2.2. "Service provider" is not a license to transfer everything

Engaging a processor or signing a contract does not make every field in a customer profile necessary. **Roles, obligations, and usage boundaries** must be evaluated under applicable rules/contracts, paired with corresponding **field minimization, access control, and lifecycle**.

Do not use "the partner signed an NDA" as sufficient basis to send an entire database.

## 3. What components must a purpose statement have?

An actionable statement in design should describe **who – does what – on what data – for which subjects – under what circumstances and timeframe – with what limitations**.

### 3.1. Template for drafting a sharing purpose

You can use the structure:

> "Share **[data category or field set]** about **[in-scope subjects/records]** with **[identified recipient]** in order to **[specific action and outcome]**, during **[applicable event/timeframe]**; permitting only **[defined use/onward transfer]**, subject to **[processing conditions/policies requiring review]**."

Example:

> "Provide the tracking code, delivery address, and contact number of orders currently assigned to Carrier A via the delivery API, to coordinate and complete delivery, not for advertising or behavioral analytics; restricting permissions, onward transfer, and retention in accordance with approved agreements and policies."

### 3.2. Signs a statement is still too broad

| Insufficient statement | Issue | How to narrow |
|---|---|---|
| "Support operations" | Unclear which operation | Tie to workflow, output, and event |
| "For all relevant partners" | No specific recipient | List each partner group/recipient ID |
| "Necessary customer data" | Fields undefined | Establish field allowlist and row scope |
| "For analytics" | Unclear analytical question | Specify metric, cohort, period, aggregation level |
| "Keep while useful" | No expiration condition | Approved retention trigger and rule |
| "Share when permitted" | Does not state who grants permission or on what basis | Specify authority, controls, and review basis |
| "To improve services" | Can expand from operations into profiling | State specific function, data, recipient, and limits |

A sufficiently specific purpose must make it possible to **reject an unrelated field**. If any data can be explained as serving the statement, it needs to be rewritten.

### 3.3. A Purpose ID does not replace a description

A code like `P-SHIPMENT-FULFILLMENT` helps systems look up policies but **is not enough for reviewers to understand**. A registry should record the description, owner, applicability conditions, field/recipient links, policy version, effective time, and approval status.

Do not attach one shared `purpose_id` to all of marketing, payments, shipping, error investigation, and support just because they all serve "customers."

## 4. Prerequisites: data inventory, classification, and data map

A team can only minimize sharing if it knows **which sources hold data, what types of data are present, and what the actual paths look like**.

### 4.1. Assets to inventory

At a minimum, identify:

- Source databases/tables/fields containing original information.
- Services/APIs and event producers reading source data.
- Topics/queues/DLQs, connectors, and subscribed consumers.
- API gateways, reverse proxies, caches, and search indexes.
- Export services, file stores, download links, email attachments.
- Data warehouses, BI, dashboards, and analytics tools.
- Logs, traces, APM, error reporting, SIEM, collectors, and observability vendors.
- Object archives, snapshots, backups, and restore copies.
- Staging/test, synthetic fixtures, and exceptions using production data.
- External partners, onward recipients if any, and where they store data.

### 4.2. How do data categories and labels affect decisions?

A payload may contain:

| Data category | Examples | Question when sharing |
|---|---|---|
| **Direct personal data** | Name, email, phone, address | Does the recipient need to see raw values? |
| **Indirect identifiers** | Customer ID, order ref, session ID, IP | Can a person be linked via other tables/sources? |
| **Financial/transaction** | Transaction ID, order value, payment method | Does the recipient need amount, status, or full history? |
| **Behavioral/inferred** | Clickstream, preference, propensity score | Does the purpose truly need per-person data at this granularity? |
| **Free text** | Delivery notes, complaint descriptions | May contain unpredictable sensitive information |
| **Credential/secret** | API token, cookie, OTP, private key | Do not include in sharing payloads unnecessarily; govern separately |
| **Business confidential** | Purchase price, internal algorithms, admin permissions | Could business secrets or protection mechanisms be exposed? |

Labels such as `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` are **examples of internal taxonomies**, not universal legal standards. A dataset can still be personal data even if it only contains pseudonyms or linkable order codes.

**Do not use a low label to automatically permit sharing.** Transferring classified data still depends on purpose, recipient, fields, records, authority, and processing conditions.

### 4.3. Data flows must describe fields, not just services

A diagram "Order DB → Shipping API → Carrier" does not answer:

- Which fields are retrieved from Order DB?
- Is additional data pulled from Customer Profile?
- Does the API return the entire customer object?
- Does Partner A receive the full address while Partner B only receives a region code?
- Do logs/gateways store the raw request before sending?
- What lifecycle and storage locations do copies have?

**Field-level lineage** is needed at a level commensurate with risk, especially when sharing personal data, sensitive data, or high volumes.

## 5. Purpose – recipient – field – scope matrix

This is the most important tool for turning purpose statements into verifiable decisions.

### 5.1. Example for an e-commerce platform

| Purpose ID | Recipient | Desired outcome | Candidate field set | Data not automatically permitted to send |
|---|---|---|---|---|
| `P-DELIVERY` | Approved carrier | Deliver assigned orders | Shipment ref, recipient name/address/contact needed for delivery | Date of birth, browsing history, marketing scores |
| `P-PAYMENT-SETTLEMENT` | Payment provider | Process/reconcile transactions | Transaction ID, amount, currency, status, integration-required fields | Full customer profile, delivery notes |
| `P-TRANSACTIONAL-NOTICE` | Email provider | Send order notifications | Recipient email address, minimal notification content | Multi-year purchase history, profiling data |
| `P-SUPPORT-CASE` | Approved support tool | Handle a specific ticket | Case ref, order ref, data needed for the scenario after permission checks | Full database, tokens, data for unrelated orders |
| `P-OPERATIONS-METRICS` | Internal BI | Calculate delivery success rate | Carrier code, period, totals, status | Name, phone, address if not needed |
| `P-SECURITY-AUDIT` | SIEM/Security | Detect/audit privilege changes | Actor ref, action, resource ref, outcome, appropriate timestamp | Passwords, session tokens, full request body |
| `P-OPTIONAL-MARKETING` | Approved marketing partner if appropriate | Execute a defined campaign | Only reviewed fields, recipients, and processing conditions | Automatically receiving data just because email was collected at checkout |

This table is a **design illustration**, not an assertion that the above transfers are legally permitted. Each row must be assessed against context and organizational policy.

### 5.2. Every row must have a row scope

Even when Carrier A is permitted to receive phone numbers for delivery, it **does not need the phone number of every customer**. Row scope may be:

- Orders currently **assigned** to Carrier A.
- Orders in **dispatching/delivering/return** states belonging to the defined purpose.
- Cases permitted for processing by appropriate **region/customer/tenant**.
- A specific **time window** or event window.

Filtering fields without filtering **records** can still result in excessive sharing.

### 5.3. Sharing timing is also a boundary

Not every field is needed at every step:

| Stage | May be needed | Not necessarily needed |
|---|---|---|
| Delivery fee estimation | Region/weight or reduced-precision address | Full name, recipient phone number |
| Create shipping request | Order ID, info needed to create waybill | Marketing profile, search history |
| Last-mile delivery coordination | Actual contact/delivery info needed | Full payment details |
| Shipping fee reconciliation | Tracking number, status, related cost | Phone number and private notes |
| Weekly operations report | Aggregated metrics | Raw recipient list |

**Just-in-time sharing** can help reduce how long partners hold identifying information. However, reliability, retries, and practical operational support must be designed for.

## 6. Purpose does not replace assessment of processing conditions

A clear purpose is a necessary part of governance, but **it does not by itself prove a processing or sharing activity is permitted**.

### 6.1. Areas requiring separate review

1. Does the processing activity have a **valid legal basis/condition** under applicable regulations?
2. Do data subjects need to be **informed**, and are any choices/rights involved?
3. Does specific data belong to **categories requiring special protection** in that context?
4. What roles do the organization and recipient hold in the processing activity? Legal roles **cannot be inferred solely from a contract title**.
5. Are there conditions for **cross-border sharing/transfer, subprocessors, third-party storage, or sector-specific security** requiring assessment?
6. Are there obligations for **retention, security, notification, audit, or handling individual requests**?
7. Is a new purpose compatible with the original purpose, or does it require an additional assessment process?

There is no universal rule that "all personal data sharing requires consent" or "having a contract eliminates further assessment." Specific decisions depend on the regulatory regime, organization, and activity; appropriate authorities/specialists must be involved when needed.

### 6.2. Consent and purpose must be governed accurately where applicable

If a purpose relies on user choice under applicable conditions, it is necessary to know:

- Which **purpose**, which recipient/recipient group, and which data does the choice cover?
- Was the choice recorded with the accurate source/timestamp/version?
- Are `UNSET`, `OPTED_IN`, and `OPTED_OUT` states confused with UI/DB defaults?
- When a choice changes or is withdrawn, which downstream systems and copies must be handled per policy?
- Is there a mechanism preventing an old campaign from continuing to use a list that is no longer valid?

**Do not use a client-asserted `consent=true` flag to bypass source and scope checks**, and do not assume every business workflow requires consent instead of another processing condition.

### 6.3. "Internal" also needs a purpose

A BI team in the same company may be permitted to view **order metrics**, but that does not mean every analyst may view raw phone numbers. Purpose, least privilege, and minimization still apply to sharing between internal units.

## 7. Approval workflow for a sharing path

### Step 1 — Register the request

Record the requester, business owner, recipient, data source, purpose statement, expected output, and planned timeframe. If the purpose is not yet specific, move it to `NEEDS_CLARIFICATION` instead of granting access.

### Step 2 — Identify data categories and classification levels

From inventory/metadata, verify data categories, label levels, free-text fields, direct/indirect identifiers, secrets, and linkability from additional sources.

If it is unknown whether a payload contains sensitive data, **inspect contracts, schemas, and code paths**, rather than assuming it is "just technical metadata."

### Step 3 — Conduct a necessity test

For **each field**, ask:

- If this field is removed, can the recipient still fulfill the purpose?
- If replaced with **a status, reference ID, truncated value, or aggregate**, is that sufficient?
- If the recipient only needs one **record/data group**, why send the entire table?
- If identifying data is needed, can it be sent only **at the time of use**?
- If needed for one month, why does the endpoint or export provide the entire history?

This is **field-to-purpose justification**: the basis for saying "no" to excess columns.

### Step 4 — Assess the recipient and processing conditions

Identify recipient identity, appropriate legal/contractual relationship, permitted activities, required protections, roles, onward transfer boundaries, storage regions, ability to fulfill rights/deletion requests, and incident handling.

Checking only an email address or hostname cannot tell you what purposes a recipient is allowed to use data for.

### Step 5 — Design technical controls

Select the field set/row scope, authentication mechanism, authorization, policy enforcement point, transport/storage protection, masking/pseudonymization, export limits, TTL/lifecycle, and metadata auditing approach.

### Step 6 — Review/approval and versioning

Approve through authorized roles per policy; this may require Security, Privacy/Legal, Data Governance, and the recipient owner depending on risk. Changing purpose/recipient/scope must create a new version and trigger review.

### Step 7 — Test the actual path

Test happy paths, errors, timeouts/retries, older clients, missing fields, unauthorized access, payload changes, exports, collectors/logs, and vendors. Approval on paper alone **does not prove enforcement works**.

### Step 8 — Maintain and terminate

Periodically check for drift, consumer changes, new data, contract/purpose end dates, permission revocation, retention/deletion, and lingering copies. Stopping an API does not automatically delete data sent earlier.

```mermaid
flowchart TD
    A[Sharing request] --> B[Purpose + recipient + owner]
    B --> C[Inventory and classification]
    C --> D[Field/row/time minimization]
    D --> E[Assess conditions, contract, onward use]
    E --> F{Approved?}
    F -->|No / missing evidence| N[Block or request clarification]
    F -->|Yes| G[Policy + contract + IAM + lifecycle]
    G --> H[Test API/event/export and downstream]
    H --> I{Checks pass?}
    I -->|No| D
    I -->|Yes| J[Deploy, monitor, retain evidence]
    J --> K[Change trigger or end of purpose]
    K --> B
```

The diagram illustrates the workflow; it is not a fixed legal rule or certification that a system is compliant.

## 8. Field minimization, row minimization, and recipient minimization

Turning a purpose into a dataset requires examining **three primary dimensions plus time**.

### 8.1. Field minimization

Select only necessary columns. For example, **do not use**:

```sql
-- Avoid: sharing every column in customer profile.
SELECT *
FROM customers
WHERE customer_id = :customer_id;
```

Replace with a projection for delivery purposes:

```sql
-- Illustrative: query minimal data for an assigned shipment.
SELECT
    s.shipment_ref,
    s.recipient_name,
    s.recipient_phone,
    s.delivery_address
FROM shipping_assignments a
JOIN shipping_details s ON s.shipment_ref = a.shipment_ref
WHERE a.carrier_ref = :authorized_carrier
  AND a.shipment_ref = :requested_shipment
  AND a.status IN ('ASSIGNED', 'IN_TRANSIT');
```

This is **illustrative SQL** and does not replace service authentication, tenant isolation, row/column policies, purpose controls, concurrency handling, or review of actual sharing conditions.

### 8.2. Row minimization

Restrict **records** by:

- The carrier or partner actually assigned.
- The tenant, customer, or subject group within the actor's scope.
- The specific order or case being handled.
- Business status and required time range.
- Maximum batch size, pagination, and read/export quotas.

Restricting columns while exposing every record can still be **bulk sharing of personal data beyond necessity**.

### 8.3. Recipient minimization

Do not send the same topic containing customer payloads to every consumer just because technology allows fan-out. Establish an **approved recipient ID/consumer group list** for each purpose.

For example, Shipping Worker receives addresses; Analytics Worker receives only statuses and aggregated metrics. If two purposes are needed, **two separate event contracts** can be used to protect field boundaries.

### 8.4. Time minimization

A recipient that only needs a contact number during shipment delivery may not need to retain it indefinitely in an analytics store. Design should include:

- The event **activating sharing**.
- The point when **need ends** or the retention milestone.
- Rules for **expiration of links/files/access tokens**.
- Distinct retention for received copies and valid exceptions.
- Verifiability of **stopping sharing and handling copies**.

Do not set one arbitrary day count for every transaction type or apply an "immediate deletion" rule if valid retention requirements have not been evaluated.

## 9. Purpose-bound sharing on APIs and services

An API serving multiple purposes should not return **one data-rich DTO** to every caller.

### 9.1. Avoid returning raw entities

Example of what not to do:

```java
// Data boundary anti-pattern example:
@GetMapping("/orders/{id}")
public CustomerOrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}

// If Entity contains email, transaction history, address, preferences,
// the API may return fields outside the caller's purpose.
```

This is an illustrative API design flaw, not a complete controller.

### 9.2. Use purpose-specific DTOs

```java
// DTO describing the data approved for the delivery purpose.
public record CarrierShipmentDto(
    String shipmentRef,
    String recipientName,
    String recipientPhone,
    String deliveryAddress
) {}

public CarrierShipmentDto readAssignedShipment(
        AuthenticatedService caller,
        String requestedShipmentRef) {

    // Must check service identity, carrier/tenant, purpose,
    // assignment state, and record-level permission on the server.
    authorization.requireAssignedCarrier(
        caller,
        requestedShipmentRef,
        "P-DELIVERY"
    );

    ShippingDetails details = repository
        .getApprovedShippingFields(requestedShipmentRef);

    return new CarrierShipmentDto(
        details.shipmentRef(),
        details.recipientName(),
        details.recipientPhone(),
        details.deliveryAddress()
    );
}
```

`AuthenticatedService`, `authorization`, and `repository` are **hypothetical** components. A production implementation must handle errors, concurrency, assignment changes, rate limiting, audit metadata, tokens/secrets, API versioning, and transport security.

**Do not trust client-asserted `purpose_id=P-DELIVERY`** if the caller has not been authorized for that purpose. Purpose must be checked against workload identity, active policies, and business context.

### 9.3. OAuth scopes and API keys are not enough

A token with scope `shipments.read` restricts the operation type, but does not guarantee:

- The caller reads **only its own orders**.
- The endpoint does not return marketing/financial fields outside the purpose.
- The caller only exports batches within approved volume.
- The recipient does not reuse data beyond approved conditions.

**Object-level authorization, field-level controls, purpose/recipient constraints, and runtime observability** are required. Do not share one API key across multiple partners if doing so eliminates the ability to distinguish recipients.

### 9.4. When purpose changes, the contract may need to change

Suppose Carrier A receives data to deliver orders. A new feature asks to "evaluate delivery experience" using recipient history. This may be a **new purpose**, not automatically inheriting all permissions granted for shipping.

Review fields, recipients, processing conditions, linkability, duration, copies, and lower-data alternatives such as **aggregates or opt-in surveys**.

## 10. Purpose-bound sharing on events, queues, and data pipelines

Event-driven architectures easily create **unintended sharing** when a data-rich event is subscribed to by many consumers.

### 10.1. Avoid "customer objects" in events

Do not emit:

```json
{
  "event": "OrderCreated",
  "customer": {
    "name": "Nguoi Dung Gia Lap",
    "phone": "0900000000",
    "address": "Dia chi gia lap",
    "marketingPreferences": "not-needed",
    "browsingHistory": "not-needed"
  },
  "order": {
    "shipment_ref": "SHIP-TEST-001"
  }
}
```

The values above are synthetic. An event like this can reach analytics, fraud services, search indexes, and log collectors even though each consumer needs different data.

A better design separates **business notification events** from **commands/payloads intended only for parties that genuinely need them**.

### 10.2. Illustrating two purpose-specific contracts

```json
{
  "event_name": "order_created",
  "schema_version": 3,
  "order_ref": "ORDER-TEST-001",
  "event_time": "2026-11-30T09:00:00Z",
  "status": "created"
}
```

```json
{
  "command_name": "prepare_shipment",
  "schema_version": 2,
  "recipient_service": "approved-shipping-worker",
  "purpose_ref": "P-DELIVERY",
  "shipment_ref": "SHIP-TEST-001"
}
```

The command above **contains only a reference**, so an authenticated and authorized Shipping Worker **fetches the exact fields and order** when needed. This is one design option; in some integrations, a payload containing minimal fields over a protected channel may be more suitable. The decision must be based on reliability, latency, security, and actual permissions.

### 10.3. A purpose header is not a single source of truth

A `purpose_ref` or `recipient_ref` header can assist routing and policy, but an untrusted producer could **attach a different purpose to bypass limits**. The consumer/authorization layer must verify service identity, contract, topic/queue policy, tenant, and permission to use the purpose.

In retry/DLQ flows, messages may be altered, lose headers, or be replayed after a sharing agreement expires. Test **when to reject, when to re-verify permissions, and when to purge temporary copies**.

### 10.4. Schema evolution must trigger review

Adding `recipient_email` or `customer_id` to an event already received by many parties can **expand sharing** even if the event name remains unchanged. Reviews cannot rely solely on version strings; **field diffs, consumer lists, purpose mappings, and downstream logs/SDKs** must be checked.

Do not use a default serializer that includes all entity fields in an event because it is "easy to maintain."

## 11. Sharing for BI, dashboards, and reports

Data shared for measurement can often be **significantly reduced** before reaching recipients.

### 11.1. Aggregate before sharing when possible

If a partner only needs weekly on-time delivery rates:

```sql
-- Statistical-only example, without transferring recipient profiles.
SELECT
    carrier_code,
    delivery_week,
    COUNT(*) AS total_shipments,
    SUM(CASE WHEN delivered_on_time THEN 1 ELSE 0 END) AS on_time
FROM approved_delivery_metrics
WHERE delivery_week BETWEEN :from_week AND :to_week
GROUP BY carrier_code, delivery_week;
```

This SQL is a conceptual pattern with hypothetical table and column names. Designers must still assess **small groups, drill-down, and the ability to infer an individual**, as well as source access for the job producing the data.

### 11.2. Pseudonymization does not automatically permit sharing

If a partner needs to track cohort retention, pseudonyms scoped by **recipient/purpose/time scope** may be considered; however, pseudonymized data can still be linked back to individuals via auxiliary information or rare attributes.

Do not use a shared `global_user_hash` across all partners. Field, row, join, and retention controls are needed, along with evaluating whether **sending only aggregates** suffices.

### 11.3. A minimal dashboard display does not mean the API returns minimal data

A dashboard that only renders charts while its backing API returns full personal data for the frontend to aggregate is still **excessive sharing to the client**.

Perform aggregation/projection on the server, and check download APIs, query consoles, caches, and CSV files. Permission to view a dashboard does not imply permission to export raw datasets.

## 12. External recipients, onward sharing, and vendors

### 12.1. Partners may have multiple layers of recipients

A shipping partner may use last-mile subcontractors; an email provider may use sub-infrastructure; an analytics system may have data processing subservices. This raises the question of **who else may receive the data and whether the purpose remains intact**.

A list or governance mechanism is needed for:

- Permitted recipients and subrecipient groups.
- Data scope, onward transfer conditions, and permitted purposes.
- Appropriate protections in transit/at rest and access controls at the recipient.
- Storage locations/international transfer flows if assessment is required.
- Retention period and handling when the contract/purpose terminates.
- Mechanisms for responding to valid requests, deletion/restriction, and incident investigation.
- Evidence and accountable contacts.

Do not claim "signing an NDA" satisfies all of these requirements.

### 12.2. Permitted use boundaries

For example, Carrier A receives phone numbers to coordinate delivery. That purpose **does not implicitly permit** Carrier A to send advertisements, build behavioral profiles, or sell phone lists to other parties.

Restrictions must be translated into **enforceable usage conditions and controls**: appropriate contracts/terms, permissions, export limits, exchange channels, retention, incident coordination, and termination procedures.

Sender-side technology **alone cannot prevent every action after a recipient has decrypted and retrieved data**. Partner assessment and appropriate organizational/contractual measures are required.

### 12.3. "Purpose creep" in partner chains

*Purpose creep* occurs when data is shared for purpose A and gradually becomes used for B/C without **appropriate assessment/approval**.

Example:

1. Initially sent data to deliver an order.
2. Later used the data to measure driver productivity.
3. Next combined it with purchase data to predict repeat buying.
4. Finally transferred the data to an advertising partner.

Each step can change **purpose, required data, linked sources, recipients, processing conditions, permissions, and duration**. One cannot assume "since we already have the data, just reuse it."

## 13. Sharing partial data instead of full datasets

A useful practice is designing a **purpose-specific data reduction strategy**, rather than applying a single technique to every party.

| Recipient need | Technique to consider | Risks to verify |
|---|---|---|
| Know order count by region | Aggregation, rounding/reduced precision if suitable | Very small groups and inference risk |
| Locate an operational error | Error code, controlled request ref | ID still linkable to an individual |
| Deliver an order | Field projection, row scope, just-in-time | Recipient retains too long or transfers onward |
| Display partial contact | Server-side role-based masking | Cleartext still in other APIs/caches/logs |
| Correlate events within a scope | Scoped pseudonym | Stable token enables profiling, mapping leaks |
| Verify payment status | Transaction ref and status | Full payment details or unnecessary credentials |
| Training/integration testing | Synthetic data or approved fixtures | Synthetic accidentally copies real people |
| Reconcile multiple sources | Authorized join service or aggregated output | Global IDs and out-of-purpose joins |

### 13.1. "Less data" is not just obscuring a few characters

Masking a phone number before sending a dataset of millions of behavioral history events can still be over-sharing. Indirect data, exact timestamps, locations, or rare characteristics can enable identification.

Consider **fields, rows, time scope, number of recipients, and combinability**; do not assess based solely on direct identifier columns.

### 13.2. A token is not an access license

An order token or pseudonym should not be treated as proof that whoever knows the code is authorized. The API must still authenticate the actor and check permissions by order/tenant/purpose.

### 13.3. Choosing not to share is a valid outcome

When a business question can be answered with internal aggregated metrics or a decision returned as `ALLOW/DENY`, there is no need to transfer the full source dataset to the recipient.

Good design includes **NO_SHARE / SHARE_DERIVED_ONLY / SHARE_MINIMUM_FIELDS** branches rather than only "share full" or "cannot build feature."

## 14. Metadata and policies for data sharing purpose

A structured record connects **purpose**, **recipient**, **data categories**, and **enforcement measures**.

### 14.1. Illustrative YAML

```yaml
sharing_id: SHARE-SHIPPING-CARRIER-A
policy_version: 2
status: example_only

purpose:
  id: P-DELIVERY
  statement: >-
    Cung cap truong can thiet cho don duoc phan cong de
    dieu phoi va hoan tat qua trinh giao nhan.
  outcome: shipment_fulfilled
  business_owner: logistics-operations

source:
  asset_id: orders.shipping_details
  data_categories:
    - personal_data
    - contact_information
    - delivery_address
  classification_reference: organization-classification-v1

recipient:
  id: carrier-a
  type: approved_external_partner
  permitted_uses:
    - arrange_delivery
    - execute_delivery
    - handle_approved_return
  onward_sharing_rule: review_and_approved_recipients_only
  recipient_review_reference: RECIPIENT-REVIEW-001

minimization:
  allowed_fields:
    - shipment_ref
    - recipient_name
    - recipient_phone
    - delivery_address
  prohibited_fields:
    - birth_date
    - marketing_preferences
    - browsing_history
    - fraud_risk_score
    - credential_secrets
  row_scope: assigned_active_shipments_only
  time_scope: approved_delivery_workflow
  export_batch_limit_reference: shipping-export-limits

controls:
  caller_identity: approved_shipping_workload
  authorization: shipment_assignment_and_purpose
  secure_transport: approved_partner_channel
  source_log_policy: metadata_only
  export_policy: approved_field_projection
  access_audit: sharing_audit_metadata_only

lifecycle:
  activation_event: shipment_assigned_to_carrier
  termination_event: approved_workflow_end
  retention_reference: agreed_shipping_retention_policy
  deletion_reference: approved_partner_data_lifecycle
  backup_and_restore_review: required

governance:
  approval_state: pending_independent_verification
  legal_review_reference: contextual_assessment_required
  review_triggers:
    - new_field
    - recipient_change
    - onward_recipient_change
    - new_purpose
    - new_export_path
    - retention_change
    - sdk_or_api_schema_change
```

This YAML is a **documentation model**, not an executable policy engine. All IDs, labels, and partner names are entirely synthetic. References starting with `approved_*` must correspond to actual decisions; do not treat field names themselves as proof of approval or legal compliance.

### 14.2. Metadata must include shared copies

Link `sharing_id` to:

- `source_asset_id` and `destination_asset_id`.
- `purpose_id`, `recipient_id`, and authorized user groups.
- `field_contract_version` and `row_scope_policy`.
- Transmission method, storage locations, permissions, and masking/pseudonymization/aggregation if used.
- Retention, deletion, backup, export, and owner.
- `review_status`, `last_verified_at`, open findings, and change triggers.

**Do not store raw phone numbers or real transaction details in approval records** merely to prove data categories were identified. Metadata can also be sensitive and needs restricted access.

### 14.3. Distinguishing approved from verified

A sharing agreement may be **business-approved** while the actual exporter still outputs excess columns. Track separately:

- `APPROVED`: sharing decision passed by an authorized party within scope.
- `DEPLOYED`: control/contract has been deployed.
- `VERIFIED`: tests/audits confirm enforcement in a **specific environment, version, and scope**.
- `STALE`: changes occurred requiring re-evaluation.

Do not declare `VERIFIED` merely because an "approved" checkbox is checked.

## 15. Designing policy enforcement points

### 15.1. From source to recipient

```mermaid
flowchart LR
    O[(Data source)] --> A[Business API]
    R[(Purpose/Sharing Registry)] --> P[Policy Decision]
    I[Identity + Role + Tenant] --> P
    A --> P
    P -->|Allowed fields + row scope| F[Projection / Masking]
    A --> F
    F -->|Approved payload| X[Gateway / Export]
    X --> C[Approved Recipient]
    X --> L[(Audit metadata)]
    X --> Q[(Retry / DLQ per policy)]
    C --> T[(Recipient retention / copies)]
```

The diagram emphasizes that **policy is evaluated before the payload leaves the boundary**. If purpose is only displayed in a dashboard while the API path returns raw entities, the design does not enforce limits.

### 15.2. Sharing decision pseudocode

```text
shareData(actor, recipient, asset, requestedPurpose, requestedRows):
    policy = trustedSharingRegistry.lookup(asset, recipient)

    require policy is approved and applicable
    require actor is authorized for policy.purpose and recipient
    require requestedPurpose matches trusted policy, not client claim
    require requestedRows are within policy.rowScope

    fields = policy.allowedFields
    records = source.readAuthorizedProjection(requestedRows, fields)

    protectedPayload = transformAsRequired(records, policy.controls)
    recipientChannel.send(protectedPayload)

    audit.writeMetadataOnly(
        sharingId, recipientId, purposeId,
        fieldContractVersion, recordCount, outcome
    )
```

This is **pseudocode**, not a full implementation. Systems must handle **idempotency, concurrency, disconnections, versioning, retries, TOCTOU**, batch limits, authentication at the receiving endpoint, and cases where a recipient has saved partial data before a request failed.

### 15.3. Do not rely on frontend-only checks

A dialog stating "Export for delivery only" does not stop a user from calling the export endpoint directly. Enforcement must be at the server or service gateway/policy enforcement point with verification.

A client sending `purpose_id` can help describe an operation, but **is not sufficient evidence of permissions or processing conditions**.

### 15.4. Permissions to modify sharing policies

The person requesting a sharing flow should not by default grant themselves permission or downgrade labels to expand a payload. Depending on risk, separate:

- `propose_sharing_policy`;
- `approve_sharing_policy`;
- `change_allowed_fields`;
- `manage_recipient`;
- `execute_export`;
- `view_audit_metadata`.

Maintain a change history and treat expanding field/record/recipient scope as **a change with security and data impact**.

## 16. Logs, traces, and sharing evidence

The need to prove a share occurred **does not require storing the entire payload sent**.

### 16.1. Useful audit metadata

| Field | Use | Note |
|---|---|---|
| `sharing_id`, `purpose_id` | Link to approved decision | Do not include secrets or excess personal info |
| `recipient_id` | Identify who received it | Restrict access to partner metadata |
| `source_asset_id` | Identify source/contract | May reveal internal structure |
| `field_contract_version` | Identify approved fields | Do not log all field values |
| `record_count` | Verify transferred volume | Do not equate directly with person count |
| `request_ref` / `transfer_ref` | Trace action, retry, outcome | Protect if linkable to individuals |
| `actor_ref` / `service_ref` | Who acted under what authority? | Avoid turning tokens into credentials |
| `outcome` / `error_code` | Success, denied, error | Do not log raw response |
| `occurred_at` | When was it shared? | Precision and retention per purpose |

An audit log may require integrity protection and its own retention; do not strip **actor/action/recipient/outcome** fields needed for policy investigations in the name of payload reduction.

### 16.2. Sources that easily capture raw payloads

- HTTP body logging at gateways, reverse proxies, or client libraries.
- Exception messages containing requests/responses, full URLs with queries, or SQL parameters.
- Event retries, DLQs, and collector logs prior to redaction.
- Tracing span attributes, baggage, APM/error reporting.
- Temporary exporter files, post-download CSVs, support tickets.
- Debug copies in staging using production data.
- Backups and snapshots of indexes/caches or objects.

**Encrypting logs at rest does not legitimize excessively logged data**; prioritize avoiding creating raw copies at the source.

### 16.3. Do not use full payloads as "proof of successful transfer"

To prove schema compliance, use **contract tests, synthetic fixtures, contract IDs, record counts, appropriate checksums/manifests, and audit metadata**. Do not attach CSVs containing real customers into review team tickets.

## 17. Retention, deletion, and usage limits after sharing

A payload that reaches a recipient has **a lifecycle independent of the source table**. The sender needs to understand scope requirements, responsibilities, and verification capabilities for received copies.

### 17.1. Storage points to identify

```mermaid
flowchart TD
    S[(Source DB)] --> P[Approved Projection]
    P --> A[API / Event / Export]
    A --> R[Recipient Service]
    A --> L[(Sender Log / Transfer Audit)]
    A --> Q[(Retry / DLQ)]
    R --> C[(Recipient DB / Cache)]
    R --> E[Onward Recipient if approved]
    C --> B[(Recipient Backup)]
    A --> X[(Sender Archive / Export)]
    X --> T[(Sender Backup)]
```

Each node may require **retention, permissions, an owner, and a deletion/expiry path**. Changing a contract today does not retroactively fix copies sent under older versions.

### 17.2. Retention by purpose, not by label alone

Some delivery data must be kept long enough to handle complaints, reconciliation, or defined obligations; some temporary caches only need to exist during the delivery workflow. There is no single retention day count across all recipients.

A `RESTRICTED` label only describes protection level; **it does not determine whether retention should be short or long**. Retention decisions must consider purpose, obligations, necessity, recoverability, copies, and related data rights.

### 17.3. When the purpose ends

Reference process:

1. Receive an end-of-purpose/contract/order trigger, or a valid data-related request.
2. Verify scope, processing basis, obligations/exceptions, and decision authority.
3. Use the data map to identify recipients, exports, caches, logs, queues, archives, backups, and subrecipients.
4. Send requests to cease use, delete/restrict/rectify, or take appropriate action per policy.
5. Check execution status, handle retries and open exceptions.
6. Retain necessary metadata evidence without creating a new raw copy of the data.
7. When restoring old backups, **reapply expired states or necessary deletion requests** before data is put into use.

Do not promise "immediate deletion from all backups" when architecture or legal exceptions do not support it; document limits, controls, and specific plans.

### 17.4. Terminating an integration does not revoke already-shared data

Disabling API keys and closing endpoints only stops **new sharing**. Recipients may still hold files, caches, backups, exports, or onward-transferred data.

Offboarding must include **recipient inventory, active permissions, ceasing purpose, legacy copy lifecycle, and completion verification** within permitted audit scope.

## 18. Changing purpose, reuse, and exceptions

### 18.1. Distinguishing adjustments within the same purpose from a new purpose

Changing a carrier code to optimize dispatch within the same workflow may be a technical change; using delivery history to profile shopping preferences may be a **different processing purpose**.

Do not assume compatibility merely because the same department manages both. Review:

- Original purpose and information previously provided.
- Reasonable expectations and impact on data subjects.
- Data types/sensitivity, combinability, or inference potential.
- New recipients, new uses, and copies.
- Processing conditions, transparency obligations, and related safeguards.
- Feasibility of fulfilling with aggregated or further reduced data.

Specific legal criteria must be vetted against applicable rules and responsibilities.

### 18.2. Incident investigation exceptions

When detailed data is needed to investigate a specific incident, do not default to enabling raw payload exports system-wide. An exception may require:

- Incident/case ID and clear purpose.
- Required field/record set, handler scope, and expiration.
- Authorized approver and risk-based review.
- Restricted investigation store with appropriate encryption/masking.
- Metadata log of access/purpose changes.
- Plan for copy handling and exception closure.

Having an investigation request does not authorize unauthorized staff to read all personal data or use it for other purposes.

### 18.3. Requests from competent authorities

This is a case requiring a dedicated process to verify authenticity, scope, authority, obligations, and data to provide under applicable regulations. Do not build a `government=true → export all` endpoint or assume every request permits transferring the entire dataset.

Authorized teams must assess each specific request, limit scope, and record appropriate evidence while still observing related confidentiality obligations.

## 19. Practical risks to check

### 19.1. Purpose creep

The `P-DELIVERY` purpose is reused for marketing or profiling. Review whenever adding fields, recipients, workflows, and new consumers.

### 19.2. Over-sharing by convenience

Developers return full entities or use `SELECT *` for maintainability. Solution: **purpose-specific DTOs/projections, schema diff reviews, and field-limit tests**.

### 19.3. Over-sharing by volume

A caller authorized to read one order can export 100,000 orders via an API. Solution: **row-level authorization, batch limits, pagination, and monitoring**.

### 19.4. Hidden downstream recipients

Events are broadcast to analytics, vendor APM, or debug collectors missing from the registry. Solution: check **subscribers, SDKs, data maps, logs, and copies**.

### 19.5. Cross-purpose joins

Stable pseudonyms or customer IDs allow BI to join delivery, payment, and behavioral data outside purpose. Solution: **purpose-scoped identifiers**, restricted mapping permissions, reduced fields, and join controls.

### 19.6. Policy drift

Reviewers approve contract v1, while v2 adds phone numbers or full URLs. Solution: field diffs, versioning, owner review, and downstream tests prior to release.

### 19.7. Shadow exports

Staff download CSVs and send them via email/tickets outside the data map. Solution: separate **view and export permissions**, restrict links, monitor destinations, and establish authorized investigation workflows.

### 19.8. Default sharing

A checkbox or SDK setting automatically enables sharing all events; data is sent even if the client made no selection. Solution: **default value review**, purpose/recipient binding, and inspecting actual payloads.

### 19.9. Stale recipient access

A contract ends, yet API keys, service accounts, bucket policies, or webhooks remain active. Solution: offboarding and revoking permissions **on both sender and destination sides**, plus reviewing legacy copies.

### 19.10. Reidentification from "safe" output

An aggregated report with very small groups or long-lived pseudonyms can still expose individuals. Solution: assess combinability, small groups, precision, and drill-down permissions.

## 20. Testing data sharing purpose

A passing test proves not only that an API responds correctly, but also that **the recipient does not receive extra data outside the purpose**.

### 20.1. Test matrix

| Check | Scenario | Expected result |
|---|---|---|
| **Approved purpose** | Valid carrier requests assigned order | Only fields and row scope matching policy |
| **Unapproved purpose** | Client self-sends `purpose=P-MARKETING` | Does not expand data scope without granted permission |
| **Recipient isolation** | Carrier A requests Carrier B's order | Denied; no existence/details leaked outside policy |
| **Field allowlist** | Source entity adds `birth_date` | Response/event does not automatically add new field |
| **Row minimization** | Request exports outside assigned set | Denied or reduced to permitted scope |
| **Time/phase scope** | Carrier calls after workflow ends | Only actions allowed by lifecycle policy |
| **Direct API bypass** | Bypass export dialog, call endpoint | Server still enforces permission/field/recipient policy |
| **Schema evolution** | New version has `marketingPreferences` column | Build/tests or review detect discrepancy |
| **Event fan-out** | Consumer not on approved list | Does not receive payload with out-of-scope data |
| **Retry/DLQ** | Failed message retried multiple times | Does not create raw copies or route to invalid recipients |
| **SDK/log tracing** | Exception contains synthetic sensitive marker | Does not expose raw body/secrets in gateway, logs, APM |
| **BI reporting** | Dashboard only needs counts | Does not transmit full personal data to client |
| **Missing/stale policy** | Registry has no active policy version | Conservative fallback; never auto-"allow all" |
| **Onward transfer** | Recipient attempts transfer to subparty | Review process/conditions enforced or blocked per policy |
| **Recipient offboarding** | Partner terminates contract | Revoke permissions, stop new flows, manage legacy copies |
| **Retention/deletion** | Purpose ends / valid request | Process copies, vendor, cache, backup per workflow |
| **Restore** | Restore old snapshot | Does not resurrect expired/validly deleted access/data outside policy |
| **Staging/test** | Integration testing | Synthetic data or controlled exception; no real data sent to vendor |

### 20.2. Results to verify at each layer

- **Code review:** controllers, DTOs, serializers, event schemas, queries, and export services.
- **Policy review:** owner, purpose, recipient, row/field scope, change history.
- **Integration tests:** caller identity, tenant, assignment, retries, DLQs, legacy clients, and vendor mappings.
- **Authorized data inspection:** actual output at the recipient or simulated receiver in a test environment.
- **Access/IAM tests:** unauthorized identities denied at both API and storage.
- **Lifecycle tests:** caches/indexes/files/downloads/backups have retention and end-of-purpose handling.
- **Audit verification:** logs record metadata only, sufficient for traceability without storing raw sensitive data.

A test in staging **does not prove production configuration is equivalent**. Evidence should state version, environment, date, scope, method, owner, and known limitations.

### 20.3. Governance metrics

Track:

- Percentage of sharing flows with defined purpose, recipient, and owner.
- Percentage of flows with approved **field allowlists and row scopes**.
- Number of flows using raw entities/`SELECT *` needing remediation.
- Number of unreviewed or expired recipients/subrecipients.
- Number of schema changes increasing the shared field set.
- Number of detected out-of-scope client/API exports.
- Number of copies, vendors, or test environments lacking retention/deletion paths.
- Pass rate of purpose/row/field enforcement tests.
- Incidents of purpose creep or unrevoked stale permissions.

A metric of "100% of flows have a purpose ID" does not show whether purposes are specific enough or whether data was actually reduced. **Necessity and real flows must be verified**.

## 21. Case study: delivery, reconciliation, and marketing campaign

### 21.1. Hypothetical system

An e-commerce platform has:

- `orders`: order ref, customer ref, order value, status.
- `shipping_details`: name, phone, address, delivery notes.
- `payments`: transaction ID, amount, status.
- `customer_profiles`: email, purchase history, preferences.
- `web_events`: session, page, event, device reference.
- `exports`: CSV files previously sent to vendors.
- API gateway, event bus, log collector, backup, and staging.

Recipients include Carrier A, Payment Provider B, Email Service C, the BI team, and an Agency proposing campaign effectiveness analysis.

### 21.2. Error-prone initial design

An `OrderCompleted` event contains full `customerProfile` and `shippingDetails`; all consumers subscribe. The BI team exports all fields, while the Agency requests emails, purchase history, phone numbers, addresses, and clickstream data to "optimize growth."

Issues:

1. **Purpose is not specific enough** for the Agency.
2. Many consumers **do not need identifying data**.
3. No row scope by order/campaign.
4. Events and raw CSVs create copies in queues, logs, warehouses, files, and vendors.
5. Onward sharing and retention are unclear.
6. Choices/processing conditions for marketing activities have not been assessed.

### 21.3. Purpose-based redesign

| Recipient | Purpose | Minimal payload to evaluate | Additional rules |
|---|---|---|---|
| Carrier A | Complete assigned delivery | Shipment ref, recipient name/contact/address needed for delivery | Rows by assignment; no other use |
| Payment Provider B | Process and reconcile transactions | Transaction ref, amount, currency, status, integration-specific fields | Do not send delivery notes/behavioral history |
| Email Service C | Send defined transactional notices | Target email, template, minimal notice data | Do not auto-sync full profile |
| Internal BI | Operational statistics | Aggregates by period/carrier/status | Do not permit raw drill-down by default |
| Agency | Campaign objective needing clarification | Prefer aggregated metrics or reduced dataset after review | Do not send raw profiles per broad initial request |
| Log Collector | Error investigation/monitoring | Error code, request ref, service, duration | No raw body, secret-bearing headers, or addresses |
| Staging | Integration testing | Synthetic fixtures with fake relationships | No need to send production data to vendor for testing |

There is no assumption that the Agency is always allowed/disallowed to receive data; every case must **evaluate purpose, processing conditions, permissions, recipients, and necessity**. Until sufficient information exists, do not open the flow.

### 21.4. Flow diagram after sharing minimization

```mermaid
flowchart TD
    O[(Orders + Customer DB)] --> S[Shipping Projection]
    O --> P[Payment Projection]
    O --> A[Analytics Aggregator]
    S --> C[Approved Carrier]
    P --> M[Payment Provider]
    A --> B[(BI Metrics)]
    B --> G[Campaign Report if approved]
    O --> N[Transactional Notice Projection]
    N --> E[Email Provider]
    S --> L[(Audit metadata)]
    P --> L
    N --> L
    O --> T[(Backup per policy)]
    O --> X[Synthetic Test Generator]
    X --> Z[Test / Staging]
```

**Projection** is where fields are dropped and rows are limited before sharing. The diagram does not remove the need for authentication, IAM, secure transport, retention, and copy controls at each recipient.

### 21.5. Change scenario

After one quarter, Carrier A wants to use recipient phone numbers to conduct delivery experience surveys outside delivery confirmation. This may be a **new purpose** even though the data is identical.

Required process:

1. Record the new purpose and survey objective.
2. Determine whether an aggregate channel or customer opt-in mechanism can be used instead of providing all phone numbers.
3. Assess processing conditions, subject notices, roles, and related permissions.
4. Review fields, row/time scope, recipients, onward sharing, and retention.
5. Approve and create a separate contract/version if appropriate.
6. Test and store evidence; do not reuse old tokens or endpoints to bypass checks.

## 22. Practical exercise: evaluating a customer data sharing request

**Scenario:** The Product team wants to launch a "Delivery Tracking & Experience Optimization" feature. Three systems/recipients propose receiving data:

- Carrier: wants name, email, phone, address, purchase history, and date of birth for all orders.
- BI: wants raw per-person delivery data to calculate weekly success rates.
- Agency: wants email, clickstream, and full transaction history to evaluate campaign effectiveness.

The system currently has CSV exports, an event bus, request body logging, object archives, backups, and staging built from production copies.

### 22.1. Tasks

1. Write a clear **purpose statement for each party**. For requests lacking detail, mark `NEEDS_REVIEW` rather than approving by default.
2. Build a **recipient/purpose → allowed fields → excluded fields → row/time scope** matrix and justify every retained field.
3. Explain the differences between **delivery purpose**, **operational analytics**, and **marketing**; explain why one shared data contract must not be used.
4. Assess whether BI needs **raw records**, pseudonyms, or only **aggregates**; check small groups and drill-down capabilities.
5. Create a data map from source database to APIs, event bus, CSVs, logs, archives, vendors, backups, and staging.
6. Identify conditions/contacts requiring review before transferring to the Agency, including reuse or onward sharing risks.
7. Design access boundaries: carrier identity, assigned orders, roles, purpose, fields, export limits, and duration.
8. Propose event schemas to replace serializing the full customer object.
9. Propose retention/deletion and how to stop flows when a recipient ends its contract or purpose.
10. Write at least **eight test cases** proving APIs, events, exports, logs, retries, backups, and vendors do not receive excess data.

### 22.2. Suggested solution

**Purpose statement for carrier:** "Share minimal identification and contact fields for assigned orders to create waybills, coordinate, and complete delivery." Does not automatically include purchase history, date of birth, or marketing preferences.

**Purpose statement for BI:** "Aggregate weekly delivery counts and success rates by carrier." If only these metrics are needed, **do not pass emails, phone numbers, or addresses** to the dashboard; assess small groups/outputs before opening access.

**Agency:** "Measure campaign effectiveness" is too broad; ask for metrics, target cohort, period, event sources, recipients, processing conditions, whether aggregates can substitute, and onward use requirements. There is no basis to send full transaction history or identifying data as initially proposed.

**A condensed matrix:**

| Recipient | Potentially needed fields | Excluded or pending review fields |
|---|---|---|
| Carrier | Shipment ref, name, phone, address for assigned orders | Date of birth, purchase history, clickstream; email only with clear reason |
| BI | Carrier code, week, shipment count, successful count | Name, phone, address, raw customer ID |
| Agency | Aggregated campaign metrics after assessment | Raw email/clickstream/history without specific review |

**Key tests:** Carrier A cannot read Carrier B's orders; backend does not return fields outside allowlist; client cannot self-select purpose to bypass permissions; new events do not fan out raw data; direct export API does not bypass UI; logs/SDKs do not store raw requests; vendor contracts/permissions are revoked upon offboarding; old copies are managed per retention/deletion workflow.

### 22.3. Self-assessment criteria

The submission passes if a reviewer can clearly determine:

- **What data, for whom, for what purpose, with what actions and outputs?**
- **Why are these fields/rows/timeframes minimal?**
- **What processing conditions, permissions, contracts, and onward sharing still require verification?**
- **How do we know actual paths comply with decisions, not just documentation?**
- **What happens when the purpose ends or changes?**

Do not fabricate legal deadlines, claim ready-made legal bases exist, or put real customer data into the exercise.

## 23. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| "Having a business purpose justifies sharing everything." | Overly broad purpose fails to bound fields/recipients | Write specific outcomes, map field-to-purpose |
| "A contract or NDA automatically permits all data." | Lacks assessment of processing conditions, necessity, and recipients | Separate legal/contract review and technical controls |
| "Collected at checkout means it can be used for marketing." | Purpose creep, invalid processing boundaries | Assess new purpose, conditions, and permissions |
| "One full DTO for every service." | Unneeded fields leak to consumers | Use-case-specific DTOs/projections |
| "Column filtering is enough; no need to filter records." | Recipient reads too many people/orders | Row scope/tenant/assignment/period |
| "Recipient can only view, not export." | Can use API, CSV, screenshots, or SDKs | Server-side controls, export permissions, and copy governance |
| "With pseudonyms, share as much as desired." | Profiling or re-identification still possible | Purpose scoping, field minimization, retention |
| "Consent checkbox = all purposes allowed." | Wrong choice scope, source, and processing conditions | Govern per purpose, verify state and applicable law |
| "A purpose ID in the request is trustworthy." | Client spoofs purpose to bypass policy | Bind to identity, registry, and backend permissions |
| "Event bus is internal so all consumers can read." | Out-of-purpose data fan-out | Subscriber review, topic ACLs, event contracts |
| "Log raw transfers for audit." | Creates sensitive copies in collectors/vendors | Audit metadata and schema tests |
| "Changing contract deletes old copies." | Exports/caches/backups still contain data | Data map and remediation lifecycle |
| "Revoking API key suffices for offboarding." | Recipient retains old data or subrecipients | Track received copies, retention/deletion, confirmation |
| "Aggregated reports are always PUBLIC." | Small groups and drill-downs allow inference | Re-identification review and permissions |
| "Each purpose must keep its own raw copy." | Duplicates data, increases risk | Projections/aggregates and need-based sharing |
| "Testing one response proves the whole flow." | SDKs, DLQs, logs, vendors may receive more | End-to-end verification per environment/version |
| "All personal data sharing always needs consent." | Legal conclusion ignores context | Assess processing conditions by activity and regulation |
| "RESTRICTED level means impossible to share." | Confuses label with absolute prohibition | Apply policy, permissions, purpose, and corresponding controls |
| "Same company means no purpose needed." | Internal over-access, BI viewing raw data | Purpose and least privilege across every boundary |
| "One day-count retention fits all recipients." | Ignores purpose, obligations, backups, and copies | Dedicated approved lifecycle policy |

## 24. Data sharing purpose design checklist

- [ ] Purpose statement is **specific and verifiable**, not just "for business/analytics."
- [ ] Defined `purpose_id`, business owner, source, and recipient/recipient group.
- [ ] Original purpose, recipient purpose, processing conditions, labels, and permissions are distinguished.
- [ ] Data categories, free-text fields, direct/indirect identifiers, secrets, and inferred data are inventoried.
- [ ] **Field-to-purpose** mapping established and unneeded fields excluded.
- [ ] **Row scope**, tenant, assigned objects/orders, batch size, and time window defined.
- [ ] Evaluated whether **aggregation, masking, pseudonymization**, or not sharing is feasible.
- [ ] Recipients, permissions, onward sharing possibility, and related third parties identified.
- [ ] Necessary obligations, processing conditions, contracts, and transfers vetted by authorized contacts.
- [ ] APIs use purpose-specific DTOs/projections, not raw entities/`SELECT *` for all callers.
- [ ] Server checks service identity, object, role, purpose, recipient, and export permissions.
- [ ] Unverified client-asserted `purpose_id`, classification, or recipient is not trusted.
- [ ] Events/queues/DLQs have schema/consumer allowlists without broad payload fan-out.
- [ ] Exports have field/row limits, expiration, destination, and separate download permissions.
- [ ] BI/dashboards reduce granularity server-side, checking small groups and drill-down permissions.
- [ ] Logs, gateways, tracing, APM, and audits do not create raw copies of transferred data.
- [ ] Data map/flows cover caches, indexes, archives, backups, vendors, and staging/test.
- [ ] Recipients have rules for retention, purpose termination, deletion/restriction, and copy handling.
- [ ] Offboarding process exists to revoke access and verify previously sent data.
- [ ] Review triggers exist when adding fields/consumers/recipients/purposes or changing contracts/retention.
- [ ] Business approval and technical verification have separate statuses/evidence.
- [ ] Tested happy paths, wrong recipients, wrong objects, schema changes, retries, exports, logs, and lifecycle.
- [ ] Synthetic data used for testing; real customer records omitted from review documents.
- [ ] Owner, policy version, approval history, finding statuses, and re-evaluation schedule recorded.

**Key takeaway:** **Data sharing purpose is the boundary that determines what data must actually leave a system or be opened to a recipient**. A clear sharing purpose must lead to **specific recipients, minimal fields and records, contextual permissions, onward transfer controls, and copy lifecycle management**. Only by combining **data classification, field/row/time minimization, API/event/export enforcement, log/backup/test management, and verifiable retention and deletion** does sharing truly stay within purpose rather than existing merely as a sentence in documentation.
