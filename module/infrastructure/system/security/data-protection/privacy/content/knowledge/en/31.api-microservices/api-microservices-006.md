# Separating Services by Data Purpose

> **Chapter:** APIs and Microservices  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose definition, collection minimization, transparency notices, and data subject rights to sharing governance, retention, deletion, privacy impact assessments, and Privacy by Design.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what **data processing purpose** means and why service boundaries, APIs, data stores, and event streams must reflect defined purposes.
2. Distinguish **separation by processing purpose**, **separation by business domain (bounded context)**, and **separation by data sensitivity**; know how to combine them without creating excessive services.
3. Map personal data flows across services, identifying the system-of-record service, copies, recipients, retention periods, and responsibilities for fulfilling data subject rights.
4. Design API/event contracts that transfer only necessary fields while verifying identity, authorization, processing context, and sharing conditions.
5. Apply Privacy by Design to analytics, marketing, operations, and customer support, including preference changes, deletion, and managing propagated information.
6. Evaluate trade-offs between data separation and operational complexity, and test out-of-purpose usage and lifecycle drift scenarios.

## 2. What Is a Data Processing Purpose?

**Processing purpose** answers the question: **"Why is this data collected, used, shared, or retained?"** An e-commerce system might process the very same email address for vastly different purposes:

- Sending order notifications or account confirmations.
- Replying to customer-submitted support tickets.
- Compiling service quality statistics.
- Sending marketing campaigns.
- Fulfilling record-keeping obligations under applicable rules.

These activities can differ in **legal/processing basis**, data requirements, authorized viewers, recipients, retention duration, and objection or preference-withdrawal capabilities. Consequently, storing an email to fulfill an order **does not automatically allow** every service to continue using that email for every other purpose.

In an API and microservices architecture, if multiple services freely fetch the entire user profile from a shared "customer profile," the organization struggles to answer:

- Which services truly need each data field?
- Who has used that field, and for which purpose?
- When a user changes privacy preferences, where must processing stop?
- When retention expires or a deletion request arrives, which copies, logs, and events must be handled?
- What have external recipients received, and for how long do they keep it?

**Separating services by data purpose** means organizing responsibilities, exchange flows, and controls so that **each component processes only the data required for its permitted purpose**. The goal is limiting personal data sprawl and turning privacy requirements into verifiable boundaries.

### 2.1. Purpose Separation Does Not Mean "One Microservice per Purpose"

Microservices architectures usually start from **business capabilities and bounded contexts**: account management, orders, payments, shipping, support. Data purpose is a **control dimension** that must be reflected within and across those boundaries.

A single service can serve several legitimate purposes if it enforces distinct rules for access, retention, and usage. Conversely, two services both working on orders may still need **different data projections** because their purposes differ.

| Separation Axis | Key Question | Example | Note |
|---|---|---|---|
| By business capability | Who owns executing the business behavior? | Order Service, Shipping Service | Clarifies logic ownership; does not automatically guarantee purpose limitation |
| By processing purpose | What is the data used **for**? | Delivery, customer care, marketing | Tied to basis, preferences, retention, and recipients |
| By sensitivity/trust zone | What protection level does data require, and who can see it? | Contact store, sensitive document service | Strengthens access control, shrinks blast radius on breach |
| By lifecycle | When is data created, updated, retained, and deleted? | Short-lived operational events, records with dedicated retention schedules | Prevents keeping data forever due to sharing a single table or topic |

**Good design sits at the intersection of these dimensions**, balancing sensible domain boundaries with enforceable privacy controls.

## 3. Why Is "Every Service Fetches the Full Profile" Risky?

Suppose an application has `Account`, `Order`, `Shipping`, `Support`, `Analytics`, and `Marketing` services. All services call:

```http
GET /internal/customers/12345/full-profile
Authorization: Bearer SERVICE_CREDENTIAL
```

The response contains:

```json
{
  "customerId": "12345",
  "fullName": "Sample Customer",
  "email": "test-user@example.invalid",
  "phone": "+84-000-000-000",
  "deliveryAddress": "Illustrative address",
  "birthDate": "1994-05-12",
  "paymentCardDetails": "DO_NOT_INCLUDE",
  "marketingOptIn": false,
  "supportNotes": "Illustrative notes"
}
```

This is synthetic data for learning purposes. Even so, this API pattern exhibits multiple flaws:

1. **Over-collection:** Shipping may need the delivery address, not birth date, support notes, or card details.
2. **Unintended propagation:** each service can cache, log, back up, and export the profile; storage locations multiply rapidly.
3. **Hard to verify purpose:** the same response serves support, analytics, and marketing; the gateway cannot tell which parts are allowed where.
4. **Hard to update permissions and delete:** each service keeps separate copies with differing retention timelines, risking missed records on user change requests.
5. **Large blast radius:** an authorization bug in one minor service can expose complete profiles.
6. **Schema change risk:** adding a sensitive field to `full-profile` automatically sends extra data to calling services.

**Starting fix:** eliminate endpoints returning everything to every service; design APIs around **business capability and actually needed fields**, paired with caller, purpose, object, and lifetime controls.

## 4. Sketching a Purpose-Driven Architecture

An illustrative diagram for an ordering application:

```mermaid
flowchart LR
    U["Customer"] --> A["Account / Identity"]
    U --> O["Order Service"]
    A --> P["Policy & Preference Service"]
    O --> S["Shipping Service"]
    O --> B["Billing Service"]
    O --> E["Event Gateway / Contract"]
    P --> G["Purpose Policy Enforcement"]
    G --> E
    E --> N["Analytics: minimal / aggregated data"]
    E --> M["Marketing: only when conditions are met"]
    A --> H["Support: info scoped to authorized work session"]
    O --> H
    X["Data subject rights / deletion"] --> A
    X --> P
    X --> O
    X --> S
    X --> B
    X --> N
    X --> M
    X --> H
```

**Explanation:**

- `Account / Identity` manages identities and account info; avoid turning it into an all-purpose personal data distribution API.
- `Order Service` processes purchase transactions; `Shipping Service` receives required delivery data; `Billing Service` handles invoicing/reconciliation data under dedicated policies.
- `Policy & Preference Service` supplies preference/processing policy states. That state is **one condition** in processing decisions; it does not replace legal basis, contracts, or applicable policies.
- `Event Gateway / Contract` enforces schemas, shared field lists, conditions, and version controls. It is **not** a "default pipe forwarding every event."
- `Analytics` and `Marketing` have distinct purposes; avoid sharing identity stores purely for development convenience when unnecessary.
- The subject rights workflow coordinates data-holding parties; this diagram shows responsibility, not an implication that every record can be deleted instantaneously in every case.

You do not strictly have to deploy this exact number of services or components. A well-modularized monolith can work if it **enforces purpose and lifecycle boundaries** better than a complex microservice mesh.

## 5. Build a Purpose Matrix Before Choosing Boundaries

Start from a **data map** rather than picking a service count based on tech preferences. For each processing activity, record:

- **Specific purpose** and appropriate basis under applicable laws/policies.
- **Minimal data**: which fields are mandatory, and which can be replaced by codes or aggregates.
- **Data source**: user-provided, another service, partner, or derived data.
- **Recipients / processing services**: an explicit list, not "the whole system."
- **Duration and end of purpose**: when data must be deleted, anonymized, or retained under another obligation.
- **Data subject rights requirements**: access, rectification, deletion, objection, preference withdrawal, and relevant exceptions.
- **Risks and controls**: copies, dataset linking, internal access, third-party vendors.

### 5.1. Example Matrix for a Commerce Service

| Purpose | Primary Service | Necessary Data (Illustrative) | Must Not Receive | Retention / Rights |
|---|---|---|---|---|
| Login and account management | Identity | Account ID, status, protected auth credentials | Product browsing history, support notes | Per account lifecycle and security policy |
| Order confirmation and fulfillment | Order | Order ID, items, payment status, customer ref | Passwords, marketing data | Per transaction purpose and related obligations |
| Delivery | Shipping | Shipment ID, recipient, delivery address and phone if needed | Search history, medical notes, payment tokens | Per delivery, claims, and approved schedule |
| Invoicing / reconciliation | Billing | Order ID, amounts, mandatory billing details | Marketing cookies, support chat transcripts | Per applicable accounting/reconciliation obligations |
| Customer support | Support | Ticket ID, order ref, contact info sufficient to resolve | Default full profile, card details | Per ticket lifecycle and defined retention schedule |
| App reliability monitoring | Reliability | Route template, error code, latency, reasonable correlation ID | Request bodies, detailed identities, tokens | Short-term logs for diagnostic purposes |
| Purchase trend statistics | Analytics | Counts or grouped stats from minimized events | Delivery address, email, phone number | Per analytics purpose and policy |
| Marketing outreach | Marketing | Eligible contact channel, preference, and campaign state | Full transaction history, support notes | Only when processing conditions are met; halt when no longer appropriate |

The "Must Not Receive" column acts as **design guardrails**: APIs must not return those fields merely because the source service happens to have them.

### 5.2. Analyzing One Field Across Multiple Purposes

A single `email` field may pass through several flows:

- **Identity:** account verification or service-related notices.
- **Order:** sending receipts, if email is a required and permitted channel.
- **Support:** replying to a ticket requested by the user.
- **Marketing:** sending promotional content under separate purposes and conditions.

All of these are "email," yet **usage permissions and retention schedules differ**. Do not give Marketing direct read access to the Identity table for all emails just because both teams use the same field type.

## 6. From Matrix to Service Boundaries

### 6.1. Four Questions for Choosing Boundaries

1. **Does the service have a clear business responsibility?** If it is primarily a "shared warehouse for everything," the boundary is usually poor.
2. **Can processing purposes be enforced at that boundary?** Verify who can call which API, receive which fields, preference states, and extra conditions.
3. **Are data lifecycles independent?** Delivery data may expire sooner than records retained for statutory obligations; if kept in one store, does deletion become ambiguous?
4. **Is the operational cost proportional?** Every microservice adds network calls, access controls, copies, traces, retries, backups, and failure points.

**Pragmatic rule:** split a service or data store when the boundary enables independent control over **business capability, access, retention, or sharing**. If only output fields differ, two controlled API projections may suffice.

### 6.2. Who Owns the Data?

Distinguish three technical roles:

- **System of record service:** accountable for accuracy and currency of the business data.
- **Consuming service:** receives minimal projections or computed outputs to execute tasks; avoid holding indefinite copies.
- **Privacy orchestration service:** locates stores, propagates rectification/deletion/restriction requests, collects responses, and verifies completion.

Having a **system of record** does not exempt other services from controls, nor does it mean the system of record automatically deletes copies created elsewhere.

### 6.3. Is a Separate Database per Service Enough?

**No.** Separate databases clarify ownership and curb direct table access, yet if every service replicates the entire `customer_profile` into its own database, the risk surface grows larger.

You must also control:

- **Fields included in copies.**
- **Freshness and retention limits of copies.**
- **Linkability of copies to individuals.**
- **Who accesses them and for what purpose.**
- **Synchronized deletion/rectification upon rights requests or updates.**
- **Logs, caches, search indexes, data warehouses, and backups derived from copies.**

This is **data lineage**: knowing where data originates, how it moves and transforms across components, where it resides, and what purpose it serves.

## 7. Designing Purpose-Driven API Contracts

### 7.1. Avoid "Get Everything"

A generic API like `GET /customers/{id}` returning the whole profile makes it easy for callers to overreach. Instead, apply **business-scoped projections**:

```http
GET /internal/shipping-contacts?shipment_id=shp_42
Authorization: Bearer <service-access-token>
```

Illustrative response containing only delivery-essential info:

```json
{
  "shipmentId": "shp_42",
  "recipientName": "Sample Recipient",
  "deliveryAddress": "Hypothetical address",
  "contactPhone": "+84-000-000-000",
  "validUntil": "2026-12-31T00:00:00Z"
}
```

The provider must independently verify:

- The calling service **is authenticated** and authorized for the corresponding delivery task.
- `shipment_id` belongs to an order genuinely assigned to the authorized task/partner; never let callers arbitrarily pick other IDs.
- Returned fields match the contract, without automatically adding new properties.
- Access/caching durations and post-delivery data handling are defined.
- Reuse for other purposes, such as marketing, derives no authorization from the shipping API.

**Never treat a caller-asserted header** like `X-Purpose: shipping` as sufficient proof of purpose. A buggy or compromised caller can send any value. Decisions must rest on **verified service identity, real permissions, business workflow, policy, and server-trusted facts**.

### 7.2. Inter-Service Authentication and Authorization

Multiple layers can work together:

| Layer | Role | Limitation to Understand |
|---|---|---|
| mTLS / transport protection | Authenticates endpoints, encrypts channel | Does not establish for what purpose the caller may use data |
| Service-to-service tokens with audience and scope | Restricts which APIs/resources a service may call | Overly broad scopes or misused tokens still pose risks |
| Object-level authorization | Checks caller permission for a specific order/customer | Cannot rely solely on whether an ID exists |
| Purpose policy | Evaluates basis, preferences, task constraints, recipients | Requires trusted data sources and policy versioning |
| Field-level schema and response allowlist | Returns only task-mandatory fields | Requires schema change control |
| Auditing and retention limits | Supports traceability, deletion, exception management | Audit logs themselves can be personal data |

**Authorization may require several conditions simultaneously:** permitted caller, right object, permitted task, necessary data, active processing basis, and restriction states checked accurately. If a critical condition is unknown, design to **deny or defer** sensitive sharing per policy rather than allowing by default.

### 7.3. Example Function Enforcing Policy and Allowlist

This Python example illustrates **verification structure**, not a complete authorization system:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ServiceIdentity:
    service_name: str
    scopes: frozenset[str]

SHIPPING_FIELDS = (
    "shipmentId",
    "recipientName",
    "deliveryAddress",
    "contactPhone",
)

def get_shipping_contact(
    caller: ServiceIdentity,
    shipment_id: str,
    shipment_repository,
    policy_engine,
) -> dict:
    # Caller identity must come from a trusted auth layer,
    # not from self-declared body/header values.
    if caller.service_name != "shipping-service":
        raise PermissionError("Caller not allowed")
    if "shipment.contact.read" not in caller.scopes:
        raise PermissionError("Missing scope")

    shipment = shipment_repository.get_authorized_shipment(
        shipment_id=shipment_id,
        carrier_service=caller.service_name,
    )
    if shipment is None:
        raise PermissionError("Shipment not assigned to caller")

    if not policy_engine.may_disclose_shipping_contact(
        shipment=shipment,
        recipient_service=caller.service_name,
    ):
        raise PermissionError("Purpose policy denied")

    # Repository/DTO restricts fields strictly.
    return {
        field: shipment[field]
        for field in SHIPPING_FIELDS
    }
```

The core point is **verifying purpose and permissions before returning data**, then building the response from an allowlist of fields. In real deployments, explicitly define authentication/mTLS or token verification, repository-layer protection, bulk-query throttling, safe error codes/logs, object-level permission tests, and caching controls.

If Shipping genuinely needs a new field, revise the contract with a review of **purpose, sensitivity, and retention**, rather than switching to a full-profile endpoint.

## 8. Asynchronous Events: Where Data Easily Multiplies

Microservices often use an event bus to avoid synchronous calls. Yet a single event published via a broker can be **subscribed to by many consumers**, persisted in dead-letter queues, logs, data lakes, and backups.

### 8.1. Over-Stuffed Event

```json
{
  "eventType": "OrderCreated",
  "orderId": "ord_1001",
  "customerId": "cus_700",
  "customerEmail": "sample@example.invalid",
  "recipientName": "Sample Recipient",
  "shippingAddress": "Illustrative address",
  "products": ["sku-1"],
  "paymentToken": "DO_NOT_BROADCAST",
  "supportNotes": "DO_NOT_BROADCAST",
  "marketingPreferences": {"email": false}
}
```

Broadcasting this event to every consumer creates risks because:

- Analytics only needs order counts or normalized values, not names/addresses.
- Marketing may need an eligibility signal, not payment details or street addresses.
- Search/monitoring tools may inadvertently index sensitive fields.
- Future consumers may replay old events and receive data outside the original purpose.
- Deleting data later becomes harder because brokers, replays, and DLQs retain copies.

### 8.2. Minimal Event and Per-Consumer Projections

A minimal business event can look like:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "eventId": "evt_8a4c",
  "orderId": "ord_1001",
  "occurredAt": "2026-11-30T03:30:00Z"
}
```

From this event:

- Shipping retrieves delivery data via an API scoped to the **shipment**, with authentication and authorization.
- Billing receives information needed for invoicing under a separate contract and retention schedule.
- Analytics receives events with aggregated or purpose-transformed metrics, omitting user IDs when unnecessary.
- Marketing receives policy-checked signals when processing conditions are satisfied, carrying only campaign-needed data.

Even `orderId` can still be linked to an individual in another system: **a pseudonymous ID does not equal anonymized data**. Control access to mapping tables and dataset combination risks.

### 8.3. Safer Topology Suggestion

```mermaid
flowchart TD
    O["Order Service"] --> E["Minimal OrderCreated"]
    E --> R["Event router / policy"]
    R --> S["Shipping projection / restricted topic"]
    R --> B["Billing projection / restricted topic"]
    R --> A["Analytics projection: aggregated/reduced detail"]
    R --> M{"Marketing allowed?"}
    M -- "Yes" --> C["Dedicated marketing projection"]
    M -- "No" --> D["Do not emit marketing data"]
    S --> L["TTL / rectify / delete per policy"]
    B --> L
    A --> L
    C --> L
```

**Why is naming a topic after a purpose not enough?** A topic named `marketing-events` does not stop a producer from publishing full profiles or a consumer from misusing data. You need **contracts, ACLs, policies, schema validation, replay controls, and inspection of actually emitted data**.

### 8.4. Asynchronous System Traits to Manage

- **Retries and at-least-once delivery:** events can arrive multiple times. Consumers must be idempotent during syncs and especially deletions.
- **Out-of-order:** edit/delete events may arrive before delayed stale updates. Use versions, state/sequences, or reject stale data to prevent "resurrecting" records.
- **Replay:** recovering a consumer from old logs can pull data from before a user changed preferences. Enforce replay policies and re-apply current state.
- **Dead-letter queues:** can hold personal payloads for a long time without TTLs and handling workflows.
- **Outbox/CDC:** improves event consistency, but database CDC changes may carry sensitive columns; publish only contract-approved changes.
- **Schema evolution:** new fields require privacy review; legacy consumers must not automatically receive added fields via "object dump" serializers.

When long-term analytics are needed, consider **aggregated metrics or de-identified data with assessed risk and access controls** rather than storing full-PII events indefinitely.

## 9. Managing Processing Basis, Preferences, and Purpose Changes

**"Purpose" is not just a string in an access token.** Every processing activity needs an appropriate basis, and changing purpose may require re-assessment, notice, new choices, or halting usage. Exact conditions depend on applicable laws and processing context.

### 9.1. How to Identify Purposes and Policies

An internal registry can define purposes:

| Illustrative Purpose ID | Meaning | Permitted Systems | Typical Conditions |
|---|---|---|---|
| `account_security` | Session protection and anti-fraud | Identity, Security | Functional necessity, field limits, access scope |
| `order_fulfillment` | Order processing and delivery | Order, Shipping, Billing | Valid order, task-required data |
| `customer_support` | Answering support inquiries | Support | Related ticket, staff and time limits |
| `service_reliability` | Error/latency tracking | Reliability | Minimal logs, appropriate TTL and permissions |
| `product_analytics` | Understanding product trends | Analytics | Basis assessment, minimization, and choices where applicable |
| `direct_marketing` | Direct marketing | Marketing | Contextual processing/preference/objection checks |

These are **internal labels**, not a standard legal purpose taxonomy. A registry can attach policy versions, owners, allowed data, retention, and involved services.

### 9.2. Avoid the "Just Check `consent=true`" Rule

Not all processing relies on consent, and **a single boolean does not adequately describe purpose**. Where choices/consent apply:

- Record purpose, notice version, status, timestamp, and source of change per requirements.
- Sync status to enforcing services; distinguish "saw banner" from "consented."
- Design **halting further processing** when users object or withdraw preferences within applicable scope.
- Assess impacts on already stored or shared data; preference withdrawal does not automatically dictate identical handling for every past lawfully processed record.
- Have a policy when the registry is unavailable: for optional higher-risk processing, do not allow by default simply because verification failed.
- Avoid spreading one global user ID across all systems solely to sync consent if narrower linkage works.

### 9.3. When Asked to Reuse Data for a New Purpose

Suppose Analytics computes weekly order counts, and now Marketing wants individual purchase histories for ad targeting.

Do not automatically grant read access to Order topics or Analytics tables. Instead:

1. Clearly define the new purpose, data categories, and business value.
2. Check alignment with processing basis, user expectations, and notices under applicable requirements.
3. Check whether **aggregated segments or non-identifying criteria** can replace granular personal data.
4. Assess risks, access permissions, recipients, retention/deletion, and user rights.
5. Provision a **dedicated contracted flow** with purpose and condition controls.
6. Document the decision; conduct a privacy impact assessment if risk or regulations require.

"The data is already inside the same company" does not automatically legitimize out-of-purpose reuse.

## 10. Data Lifecycle and Data Subject Rights

Microservices distribute data. Architecture must design paths to **rectify, restrict, halt use, and delete** from day one, rather than waiting until real requests arrive.

### 10.1. Classifying Copies

A customer record can exist as:

1. Master record in Identity.
2. Order references in Order.
3. Temporary delivery details in Shipping and carrier partners.
4. Billing records with statutory retention schedules.
5. Tickets and attachments in Support.
6. Event identifiers in Analytics or Marketing.
7. Copies in caches, search indexes, logs, traces, backups, and DLQs.

**You cannot mark "deleted" in Identity and assume every copy vanished.** You need a data inventory, orchestrator, and verification from each service/recipient.

### 10.2. Illustrative Deletion Request Flow

```mermaid
sequenceDiagram
    participant U as User
    participant P as Privacy Request Service
    participant I as Identity
    participant O as Order
    participant S as Shipping
    participant B as Billing
    participant A as Analytics
    U->>P: Request deletion/restriction
    P->>P: Authenticate requester, classify scope
    P->>I: Check records and conditions
    P->>O: Check transactions and obligations
    P->>S: Check delivery data
    P->>B: Check mandatory retained data
    P->>A: Check copies / identifiers
    I-->>P: Result and action status
    O-->>P: Result and action status
    S-->>P: Result and action status
    B-->>P: Result and justified exceptions
    A-->>P: Result and action status
    P->>P: Orchestrate, retry, reconcile, record evidence
    P-->>U: Notify result per requirements
```

**Essential implementation points:**

- Safely authenticate the requester, verify identity, and determine scope.
- Identify obligations **requiring retention** of certain records or valid exceptions; execute deletion/restriction on actual basis instead of blindly wiping mandatory records.
- Dispatch tasks with `requestId`, `subjectReference` or internal equivalent ID, `action`, and deadline; minimize sensitive data in task messages.
- Use **idempotent handlers** for retries and avoid deleting wrong records if IDs are reused.
- Update search indexes, caches, analytics stores, and export destinations—not just primary database rows.
- Track `pending`/`completed`/`exception`/`failed` states, valid reasons, and processing times; restrict who views request details.
- For backups, define retention schedules and restore procedures so deleted data is not resurrected; do not promise instant physical removal from every copy when unfeasible.
- Data processors/partners must have aligned coordination obligations under contracts/policies and applicable rules.

### 10.3. Retention Limits by Purpose

| Storage Location | How to Set Retention | Example End-of-Life Action |
|---|---|---|
| Operational data store | Per function and related obligations | Delete, restrict access, or retain with basis |
| Another service's read model | TTL and lifecycle agreed with source | Delete copy once task completes |
| Event broker / DLQ | TTL policy, replay rights, payload retention limit | Expire old items; control restore jobs |
| Cache/search index | TTL, invalidation, deletion sync | Purge record upon update/delete events |
| Analytics | Per purpose, identifiability, and basis | Delete, coarsen, aggregate, or anonymize per review |
| Logs/traces | Minimum diagnostic window | Scheduled deletion; avoid logging personal payloads upfront |
| Third parties | Contract, purpose, retention schedule, contact channel | Coordinate deletion/restriction and verify where needed |
| Backups | Backup/restore policy and retention limit | Safe expiration and block out-of-scope restoration |

**Note:** actual TTL numbers must come from organizational policies and concrete requirements, never guessed from technical examples. Do not let default retention on a message broker or data lake dictate personal data lifecycles.

## 11. Data Minimization at Every Boundary

**Collection minimization** must happen as data crosses every boundary, not just when users fill out forms.

### 11.1. Four Forms of Minimization

- **Field reduction:** Shipping receives only delivery name/address, not support notes or marketing info.
- **Granularity reduction:** Analytics receives age bands, broad regions, and grouped metrics if exact birth dates or street addresses are unnecessary.
- **Time reduction:** per-shipment tokens or contact details expire; do not keep copies after fulfillment and valid need end.
- **Recipient reduction:** only services and partners needed for the business workflow receive data; grant by scope, object, and purpose.

You can combine **pseudonymization, tokenization, encryption, masking/redaction, and aggregation** depending on the scenario; these techniques support purpose policies but **do not automatically render data anonymous or allow arbitrary purpose reuse**.

### 11.2. Do Not Use Shared Databases to Bypass APIs

If Analytics queries Identity tables directly in a shared database, all purpose checks and field projections in APIs are bypassed.

Controls:

- Enforce per-service database permissions, restricting table/schema and row/column access where appropriate.
- Expose data only through purpose-controlled APIs, views, or pipelines.
- Verify service accounts lack excessive read rights, including in staging, BI tools, and notebooks.
- Audit export/batch query policies, as bulk exports can be riskier than single-record endpoints.
- Review "temporary shortcuts" during debugging, backfills, or migrations; they often harden into permanent usage paths.

## 12. Logs, Tracing, and Observability Are Also Data Processing

Purpose boundaries break if an API returns few fields while observability captures full payloads.

**Risk sources:** access logs, query strings, request/response bodies, exception stacks, span attributes, baggage, audit trails, dead-letter queues, and support export files.

Design should:

1. Log events via **allowlist**: route template, error code, latency, status, non-identifying request ID.
2. Never log credentials, tokens, card data, addresses, phone numbers, or full DTOs by default.
3. Restrict trace baggage and correlation IDs; never use emails as trace IDs.
4. Restrict log viewing by service/purpose, with TTLs, encryption, and auditing.
5. Redact sensitive data when source elimination isn't possible, without assuming dashboard redaction erases prior copies.
6. When investigations truly require special personal data, use an approved exception workflow with time bounds, viewer logging, and export cleanup.

**Example:** on a shipping error, instead of logging the delivery address JSON, log an authorized `shipmentId`, error code `ADDRESS_VALIDATION_FAILED`, and service version. Even `shipmentId` can link to an individual and requires access controls and retention limits.

## 13. Change Control and Governance Practices

### 13.1. Where Does Accountability Sit?

| Role | Design Responsibility |
|---|---|
| Business / purpose owner | Defines purpose, needed values, retention, and recipients |
| Product / privacy / legal per org | Assesses basis, notices, choices, subject rights, and impact assessment needs |
| Source service team | Controls schemas, APIs, master data, permissions, and change reviews |
| Receiving service team | Ensures purpose-aligned usage, copy management, deletion, and logging |
| Platform / security team | Service identities, mTLS/tokens, policies, broker ACLs, secrets, audits, monitoring |
| Data ops / partner team | Manages lineage, exports, data lakes, retention, access, and external sharing |

Clear accountability prevents a common failure mode: the source team assumes the recipient handles compliance, while the receiving team assumes data was already "privacy-approved" because an API existed.

### 13.2. Checklist When Adding an API or Event

Before merging or releasing a new contract, verify:

- Is **purpose** defined, approved by owner, and are recipients identified?
- Can **minimal data** be replaced with references, grouped metrics, or aggregate queries?
- Is the caller authenticated and **object-level authorization** checked?
- Do sharing decisions use **trusted facts** rather than caller-declared headers?
- Are **sensitive fields** clearly flagged; does the schema forbid unexpected extra fields?
- When must **preference/objection/restriction** states be checked?
- Will the consumer store, cache, log, index, or share data with third parties?
- Does every copy have a clear **TTL, owner, and deletion/rectification path**?
- For events, are subscription rights, replay, DLQs, and backfills restricted?
- If purpose changes, does it trigger policy re-review and impact assessment?

One central group does not need to sign off on every line of code; what matters is a **risk-based review process with evidence**.

## 14. Testing Purpose Boundaries

A system is only safe when policies are tested across success, failure, and reprocessing paths.

| Scenario | Expected Result |
|---|---|
| Shipping calls API for assigned order's address | Receives only delivery-needed fields; no marketing email, card, or support notes |
| Shipping swaps `shipment_id` to unassigned order | Denied; no information disclosed through errors |
| Marketing calls Shipping endpoint | Denied even if caller knows a valid ID |
| Producer adds new PII field to event serializer | Schema/contract check catches and blocks or requires review |
| User changes marketing preference | Marketing flow halts where needed; copies and related systems handled properly |
| Policy service temporarily unavailable | Does not auto-emit optional processing data whose permissions are unverified |
| Consumer replays old events after delete command | Does not recreate processed records without basis and latest state |
| DLQ contains events with personal IDs | Permissions, TTL, and deletion mechanisms applied |
| Support opens ticket of unrelated person | Object/internal permission check denies access |
| API error or trace captures personal DTO | Logs are minimized; contain no forbidden data |
| Sending report to external partner | Contains only needed data, matching contract/conditions and duration |

### 14.1. Field-Set Contract Test

Illustrative Python test example:

```python
ALLOWED_SHIPPING_RESPONSE_FIELDS = {
    "shipmentId",
    "recipientName",
    "deliveryAddress",
    "contactPhone",
    "validUntil",
}

def test_shipping_response_has_no_extra_fields(api_client):
    response = api_client.get(
        "/internal/shipping-contacts?shipment_id=shp_test",
        headers={"Authorization": "Bearer TEST_SERVICE_TOKEN"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert set(payload).issubset(ALLOWED_SHIPPING_RESPONSE_FIELDS)
    assert "paymentToken" not in payload
    assert "supportNotes" not in payload

def test_cannot_read_another_carriers_shipment(api_client):
    response = api_client.get(
        "/internal/shipping-contacts?shipment_id=shp_other_carrier",
        headers={"Authorization": "Bearer TEST_SERVICE_TOKEN"},
    )
    assert response.status_code in (403, 404)
```

**Limitation:** these tests require shipment fixtures, test tokens, and properly implemented APIs. Field checks catch excess response fields, yet you must still check hidden content in free-text fields, metadata, logs, event buses, and deletion flows.

### 14.2. Monitoring Metrics

- Number of API/event contracts with documented **purpose owner, field allowlist, TTL, and recipients**.
- Count of out-of-purpose access denials and time to remediate misconfigurations.
- Number of copies lacking owners or clear retention limits.
- Rate of consumers completing rectification/deletion requests on schedule per policy.
- Number of topics, DLQs, or exports containing out-of-schema personal data.
- Number of purpose-change or new-recipient requests reviewed.
- Latency of privacy state sync across services and handling during policy unavailability.

Operational metrics must not spawn a new monitoring table containing unnecessary personal data.

## 15. Practical Scenario: Separating Analytics and Marketing From Order

**Context:** a company wants to use order data for two needs:

- Product team needs weekly order completion rates by product category and broad region.
- Marketing team wants to send campaigns to customers interested in a product category.

Initially, one `orders` table contains email, address, items, and order value. Both teams receive read-only access to the table; scheduled BI reports export data to an analytics vendor.

### 15.1. Option 1 — Sharing the Entire Table

Fast to ship with fewer APIs. Yet Analytics receives personal data unneeded for aggregate reporting; Marketing can use transaction history without purpose verification. BI exports, caches, and staging environments all create extra copies.

This is a **poor design for purpose control**, even with read-only database rights and encrypted connections.

### 15.2. Option 2 — Dedicated Contracts per Purpose

- Order maintains the authoritative source for orders and approved constraints.
- Analytics receives a projection with `week`, `productCategory`, `regionBucket`, `orderCount`, and appropriate totals. Assess small groups, rare values, and differencing across reports to avoid identifying individuals.
- Marketing receives only contact lists or segment signals when **specific processing conditions** are verified by policy; restrict fields, sources, and lifetimes.
- Handle marketing preference changes as a stateful workflow with consumer acknowledgments.
- Prohibit BI or Marketing from directly reading Order's database; every export has an owner, purpose, recipient, and expiration.
- If individual-level analytics is genuinely needed, establish a separate purpose and assessment with corresponding access conditions and minimal data. Do not force every report into aggregates if a valid need requires finer detail, provided justification and controls exist.

**Expected outcome:** Product still measures trends; Marketing processes only data aligned with purpose and conditions; personal data storage stays bounded, easing subject rights execution and deletion.

### 15.3. Design Decisions to Document

1. Approved purpose–service–field–recipient–retention matrix.
2. API and event contracts, versions, and field control mechanisms.
3. Policy mechanism, service identities, and object authorization.
4. Lineage diagram and copy inventory, including warehouses, logs, and backups.
5. Preference-change flows, deletion requests, and retry/replay handling.
6. Tests, monitoring metrics, and privacy impact assessment decisions where needed.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Microservices automatically ensure privacy." | Each service can create extra copies; enforced data, purpose, and permission boundaries are required. |
| "Each service has its own DB, so data is separated." | Replicating full profiles indefinitely still carries high risk. |
| "Having an OAuth scope guarantees proper purpose." | Must check business flow, objects, data, and policies; scopes can be overly broad. |
| "An `X-Purpose` header sent by the caller is valid proof." | Self-declared values can be spoofed; policies must rely on trusted identity and state. |
| "Internal events can carry every field." | Brokers, DLQs, new consumers, replays, and exports spread data widely. |
| "Customer IDs are anonymous data." | Stable IDs usually link back to an individual and still require controls. |
| "Deleting at the source service removes data everywhere." | Caches, read models, logs, warehouses, partners, and backups require lifecycle handling. |
| "All processing permission relies on `consent=true`." | Legal basis and choice mechanisms depend on purpose, law, and context. |
| "Best separation means one service per field." | Too many services add overhead and new data paths; choose meaningful, controllable boundaries. |
| "Encrypting data is enough." | Encryption protects confidentiality to a degree, not usage purpose by actors holding decryption keys. |

## 17. Privacy by Design Architecture Checklist

- [ ] Defined **specific processing purposes** for each personal data category and purpose owners.
- [ ] Built minimal data, recipient, processing basis, retention, and sharing policy matrix.
- [ ] Clear system of record exists and **full-profile fan-out** to consumers is avoided.
- [ ] API/event contracts have field allowlists, versioning, and reviews when adding fields or consumers.
- [ ] Every caller is authenticated and checked for **object- and task-level authorization**, not merely knowing an ID.
- [ ] Purpose policies rely on trusted sources, privacy states, and real constraints.
- [ ] Brokers, topics, DLQs, caches, search indexes, warehouses, and recipients have approved permissions and TTLs.
- [ ] Flows for preference changes, processing restrictions, and subject rights are designed and tested for retries/replays.
- [ ] Evaluated data handling when services fail, policy is unavailable, or overdue data deletion requests occur.
- [ ] Logs/traces and debug exports are minimized and contain no full personal DTOs.
- [ ] Data lineage, owners, deletion schedules, backup/restore handling, and justified exceptions exist.
- [ ] Checked DPIA/impact assessment needs, transparency, and third-party processor relationships under applicable rules.

## 18. Self-Check

**Q1.** Shipping needs only the delivery address yet has access to `GET /customers/{id}/full-profile`. What should change first?

**Hint:** Review exact needs, create a contract returning only assigned-shipment info, verify caller and object, and remove the full-profile flow and unnecessary copies.

**Q2.** Order emits an `OrderCreated` event containing email, phone, and address onto a topic with 20 consumers. Why does this differ from a service calling a scoped API to retrieve the address?

**Hint:** Events can be read/replayed/copied by many parties and stored long-term; revoking and controlling purpose is difficult. Task-scoped APIs check permissions at access time and return only needed fields, though caches and logs still need management.

**Q3.** A caller sends `X-Purpose: customer_support` to an API reading support notes. Is that header alone sufficient to grant access?

**Hint:** No. Callers can assert any purpose. Authenticate the service/user, verify the related ticket, permission scope, policy, and actual business purpose.

**Q4.** A user requests account data deletion, yet invoices must be kept under applicable obligations. Should all data across all services be wiped immediately?

**Hint:** Classify by purpose and obligation, delete/restrict what should be removed, retain obligated portions in minimal scope, and notify appropriately; track copies, backups, and recipients.

**Q5.** A consumer processed `DeleteSubject`, yet afterward replayed old events and recreated personal data. What is missing in the design?

**Hint:** Missing latest-state/tombstone or version tracking, replay controls, and idempotency. Design so stale events cannot resurrect records after a valid rights request without a basis.

**Q6.** Why can a cleanly modularized monolith sometimes outperform many microservices for privacy?

**Hint:** What matters is enforcing purpose, access, sharing, and lifecycle boundaries. Too many services increase network data transfer, caches, logs, copies, and policy synchronization costs.

### Core Takeaway

**Separating services by data purpose** means turning the principle of **collecting, using, and sharing only data needed for a specific purpose** into enforceable, testable technical boundaries. Those boundaries live in **APIs, events, access controls, copies, retention, and privacy rights workflows**, aligned with business responsibilities. Microservices support Privacy by Design only when the organization governs **where data goes, who uses it, for what purpose, for how long, and how to halt/delete it when needed**.
