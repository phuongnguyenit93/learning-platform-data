# Classifying Sensitive Data and Trust Levels Between Parties

## 1. Why Must Data Be Classified Before Designing an API?

An e-commerce marketplace integrates with a delivery partner. The partner needs to know the delivery address and how to contact the recipient to hand over the package. Yet the sales system also stores purchase history, payment methods, cost prices, customer support notes, and service access keys. If you build the API by exposing the entire `Order` object externally, the partner may receive far more information than delivery requires.

Conversely, if you only give the partner an order ID and an "in transit" status, they may lack sufficient details to complete the job. Therefore, API designers must solve **two distinct yet closely related questions**:

1. **Which data is exchanged, how sensitive is it, and why does it need to be shared?**
2. **Which party is authorized to perform which actions on which data, and under what conditions?**

This is a key part of **defining integration requirements and API contract scope**. Data decisions directly affect request/response structures, errors, authentication, authorization, storage, logging, performance, reliability, and future API evolution.

> In this lesson, classification labels and trust levels are **illustrative models** for requirements analysis. There is no single set of label names or trust tier system applicable to every organization. Actual classification must follow internal policies, data context, and relevant legal/contractual obligations.

## 2. Classifying Data by Sensitivity Level

**Sensitive data** is information whose exposure, unauthorized alteration, misuse, or loss of availability could cause significant harm to individuals, organizations, or system operations. Sensitivity does not just mean "password-like secrets"; a valid delivery address can still cause harm if shared with the wrong party.

A reference classification model:

| Level | Characteristics | Examples | API Exchange Guidance |
| --- | --- | --- | --- |
| **Public** | Intentionally permitted for public disclosure | Public branch directory, public API docs | Still protect integrity; never assume all related endpoints are public |
| **Internal** | Supports internal operations; not intended for broad release | Internal operational metrics, workflow codes, team reports | Grant only to systems/staff with a need; restrict partner exposure |
| **Confidential / Restricted** | Exposure could harm customers, operations, or business advantage | Delivery addresses, phone numbers, order lists, contracted pricing | Authenticate and authorize at object level; minimize fields, scope, and access duration |
| **Highly Sensitive / Secret** | Exposure or abuse could cause severe damage; may face strict regulations | Passwords, API keys, private keys, active access tokens, strictly regulated financial or health data | Avoid exchanging unless strictly necessary; use dedicated mechanisms, strict controls, never log secrets |

Examples in this table are **not default classifications**. For instance, public retail prices may be public data, while partner-specific discount pricing may be a trade secret. Location data, IP addresses, or customer IDs may require protection whenever they can be linked to an individual.

### 2.1. Look Beyond Field Data Types

Consider three fields that all have type `string`:

```json
{
  "shipmentId": "SHP-5831",
  "recipientPhone": "+84-***-***-521",
  "accessToken": "<secret>"
}
```

- `shipmentId` is a package identifier. Alone it may reveal little, but if looking up this ID returns the recipient's identity, the ID itself must be protected against enumeration.
- `recipientPhone` is personal contact information; access must be tied to delivery purpose and an appropriate time window.
- `accessToken` is an **authentication credential**. Anyone who captures a valid token can call APIs with the permissions that token represents. Tokens must be handled as secrets even though they share the `string` type with the other two fields.

A JSON schema only describes structure. **Meaning, usage context, and leak impact** determine sensitivity.

### 2.2. Evaluate Confidentiality, Integrity, and Availability Together

Three properties are commonly used to assess impact:

- **Confidentiality:** could data be exposed to unauthorized people or systems?
- **Integrity:** could data be altered improperly, forged, or lose accuracy?
- **Availability:** can authorized parties access data on time to complete the business process?

For example, leaking a recipient's address poses a **confidentiality** risk; replacing it with an attacker's address poses an **integrity** risk; failing to return the address while the driver is out for delivery creates an **availability** issue. The same data field can matter across all three dimensions, and the required protection level is not necessarily identical.

A preliminary assessment table:

| Data | Exposure | Tampering | Unavailability |
| --- | --- | --- | --- |
| Delivery address | Exposes personal info and delivery destination | Misdelivery or package redirection | Delayed or failed delivery |
| Delivery status | Can expose shopping activity when linked to a recipient | Incorrect workflow updates or customer notifications | Cannot track progress |
| API access keys | Risk of hijacked API calling rights | Loss of access or impersonation | Integration cannot authenticate |
| Product cost price | Leaks trade secrets | Wrong reporting, flawed pricing decisions | Affects certain internal workflows |

Specific impact ratings must be scored based on business context, data scale, and organizational policy. Never assign "high" or "low" from column names alone.

### 2.3. Combined Data Can Be More Sensitive Than Individual Fields

A single tracking number may look harmless. Yet combining tracking numbers with addresses, phone numbers, delivery times, and order histories lets a partner infer recipient behavior. Therefore, assess the **entire response**, as well as cross-call correlation and data already held by the consumer.

Masking a few characters, hashing identifiers, or replacing names with aliases does not automatically anonymize data: if records can still be linked back to an individual, they must still be protected under applicable policies. Identifiers can become indirect access keys if an endpoint allows overly broad lookups.

## 3. Trust Levels Between Integrating Parties

**Trust level** here describes the degree to which a party has been verified and permitted to perform specific operations within an integration relationship. It is not a moral judgment of a company or an unlimited license to use data.

A pragmatic grouping during system discovery:

| Relationship | Example | What Must Be Verified and Bounded |
| --- | --- | --- |
| Within the same app/ops team | Frontend calling its own product backend | User identity, per-resource permissions, security assumptions between browser and server |
| Between internal services | Order Service calling Inventory Service | Workload identity, operation permissions, service scope, traceability |
| With a contracted partner | Marketplace calling carrier API | Organization and app identity, data usage purpose, assigned shipment scope, sharing limits, incident accountability |
| With external apps or end users | Customer calling order lookup API | Appropriate authentication, ownership of that specific order, anti-enumeration and abuse protection |

**Being on the same internal network does not mean inherently trustworthy.** An internal service can have bugs or be compromised; a contracted partner can still hold an overly broad token. API permissions should be decided by verified identity, role, resource, context, and published policy—never solely by network address or company name.

### 3.1. Distinguishing Authentication, Authorization, and Business Trust

Three questions often get conflated:

1. **Authentication:** Who is calling? For example, a valid token representing delivery app A.
2. **Authorization:** Given that identity, is the action on **this specific package** permitted? App A may only read packages assigned to A.
3. **Trust in data and behavior:** How far can information sent by the partner be trusted? For example, does a "delivered" event require signature verification, a reference code, or corroborating workflow evidence?

Successful authentication **does not automatically grant permission** to read all orders. Nor does it mean every field in the request body is factual. A partner might submit a `shipmentId` not assigned to them, or push a status transition invalid for the current workflow state.

### 3.2. Trust Boundaries

A **trust boundary** is where data or control passes from one domain—with different governance, identities, or security assurances—into the receiving system's domain. Every time a boundary is crossed, verify the assumptions in play.

```mermaid
flowchart LR
    subgraph Partner["Shipping Partner Domain"]
        P["Partner application"]
    end
    subgraph Company["E-Commerce System Domain"]
        G["API Gateway / Entry Point"]
        S["Shipment Service"]
        D[("Shipment Database")]
    end
    P -->|"HTTPS + credential"| G
    G -->|"Verified identity"| S
    S -->|"Authorized data"| D
    D --> S
    S -->|"Minimal authorized response"| G
    G --> P
```

In the diagram, the clearest boundary is **partner ↔ company API**. Inside the company, additional boundaries may exist between gateway, services, and databases. Checking tokens at the gateway helps, yet the business service must still enforce **per-shipment authorization** because the gateway may not know shipment-to-partner assignments.

When analyzing boundaries, record: caller origin, authenticated principal, input data, target resource, required permissions, verification mechanism, returned data, and required audit logs.

## 4. Translating Sensitivity and Trust into API Contract Scope

Every integration flow should answer:

**Who** needs **which data**, to perform **what business task**, during **which timeframe**, through **which operation**, and **what conditions deny access**?

For instance, "the partner needs order information" is too broad. A better-scoped requirement states:

> The shipping partner's application may read the delivery address and relay phone number of **packages currently assigned to that exact partner**, during the active delivery window; it must not view cost prices, purchase history, payment details, or orders belonging to other partners.

This rule drives both **response structure** and **authorization logic**, not merely whether a token exists.

### 4.1. Inventorying Data by Usage Need

| Data Field | Partner Delivery Purpose | Illustrative Sensitivity | API Design Decision |
| --- | --- | --- | --- |
| `shipmentId` | Identify package and reconcile status | Internal or confidential depending on linkability | Return to the assigned partner |
| `deliveryAddress` | Deliver package to the right destination | Confidential / personal data | Return only to responsible partner; time-bounded |
| `relayPhone` | Contact recipient | Confidential / contact data | Prefer time-limited relay numbers if supported |
| `deliveryWindow` | Plan delivery route | Internal or confidential if linked to recipient | Return only the time window needed for dispatch |
| `customerPurchaseHistory` | Not needed for package delivery | Confidential | **Exclude from shipping API** |
| `paymentCardData` | Not needed for package delivery | Highly sensitive | **Exclude from shipping API** |
| `internalCost` | Not needed for package delivery | Trade secret | **Exclude from shipping API** |
| Service token | Used only to authenticate requests | Authentication secret | Send via proper channel; never place in business response |

**Data minimization** should happen at design time: pick only needed fields, split endpoints for distinct purposes, and avoid returning raw database objects while expecting callers to discard extras.

### 4.2. Minimal Request and Response Example

A hypothetical endpoint:

```http
GET /v1/shipments/SHP-5831/delivery-brief HTTP/1.1
Host: shipping-api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Success response **only when the token represents the partner assigned to the shipment**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "shipmentId": "SHP-5831",
  "deliveryAddress": {
    "line1": "12 Duong Minh Hoa",
    "district": "Quan 3",
    "city": "TP. Ho Chi Minh",
    "country": "VN"
  },
  "relayPhone": "+84-***-***-521",
  "deliveryWindow": {
    "from": "2026-11-28T02:00:00Z",
    "to": "2026-11-28T05:00:00Z"
  }
}
```

Values are illustrative; `relayPhone` here is shortened for presentation, not a formatting standard for any telecom carrier. **If the courier actually needs to place a call**, the system must supply a usable relay number or contact channel per policy rather than an uncallable masked string.

`Cache-Control: no-store` instructs HTTP-compliant caches not to store the response; it **does not replace** storage restrictions inside the partner's application. The partner must still honor contractual retention and deletion rules.

### 4.3. Authorization Must Bind to Objects, Not Just Endpoints

Suppose Partner A has the scope `shipments:read-assigned`. When Partner A queries a `shipmentId` belonging to Partner B, checking the scope alone is insufficient: both A and B hold the scope to read assigned shipments.

The authorization rule must be:

```text
can_read =
    valid_token
    AND scopes_include("shipments:read-assigned")
    AND shipment.assigned_partner == partner_from_verified_identity
    AND shipment_is_within_permitted_access_phase
```

This is pseudocode, not official policy-engine syntax. The "assigned" relationship must come from the service's trusted source, **never trusting a `partnerId` supplied by the client**. Without resource-level authorization checks, the API is vulnerable to *Broken Object Level Authorization* (BOLA/IDOR).

In the contract, specify whether unauthorized access returns `403 Forbidden` or hides resource existence with `404 Not Found` per policy. Either choice can fit different designs; what matters is consistent usage, avoiding information leaks via differing responses, and testing cross-partner access attempts.

## 5. Choosing Controls Matched to Trust Boundaries

No single safeguard solves every risk. Defense in depth works best when you understand what each layer actually protects.

| Control | Primary Protection | Limit to Keep in Mind |
| --- | --- | --- |
| HTTPS/TLS | Protects data in transit from eavesdropping or tampering within TLS guarantees | Does not decide which records a caller may read |
| OAuth 2.0 access token or appropriate credential | Authenticates/authorizes apps per deployment model | A token with a valid scope still requires per-resource checks |
| mTLS for workload-to-workload auth | Verifies connection identity between configured systems | Does not replace end-user or order-level authorization |
| Resource-, attribute-, and context-based authz | Restricts which operations callers may perform on specific data | Requires reliable sources for relationships and attributes |
| Returning only required fields | Reduces data exposed in responses | Does not protect sensitive fields that still must be returned |
| Encryption at rest and key management | Reduces risk if storage is accessed improperly | Authorized services decrypting data can still leak via wrong permissions |
| Rate limits, quotas, anti-enumeration | Curbs abuse and supports availability | Cannot stop a misauthorized request from reading data |
| Monitoring and audit logs | Detects and investigates access or incidents | Logs themselves become leak vectors if they contain tokens/PII |

### 5.1. Identity and Permission Controls

For service-to-service integrations, separate **application identity** from **end-user identity**. Client-credentials tokens prove an app is authorized; if an operation also depends on end-user permissions, add mechanisms to authenticate and propagate user context reliably. Never treat a `userId` field in JSON as proof that the user is authenticated.

If using OAuth 2.0, validate signatures (or follow the appropriate token validation mechanism), issuer, audience, expiration, and relevant scopes/claims. Exact checks depend on token type and architecture; you cannot apply one validation check blindly to every credential type.

**Principle of least privilege:** a token meant only to read assigned packages must not permit updating delivery states, viewing payments, or reading all orders. Access must also be revoked when a partnership ends, an assignment finishes, or an incident occurs.

### 5.2. Content and Data-Flow Controls

- **Inbound:** validate schemas, enforce length/size limits, check permissions, reject disallowed fields per policy, and distrust client-asserted state values.
- **Outbound:** select fields by purpose and permissions; avoid leaking internal details in errors, headers, or logs.
- **In transit:** use proper TLS; for incoming webhooks from partners, consider signature verification, timestamps, event IDs, and replay protection per contract.
- **At rest:** define retention windows, deletion/revocation triggers, replica and backup protection; avoid logging request/response bodies with personal data by default.
- **On change:** re-review classification and authorization whenever adding fields, endpoints, partners, or use cases.

Signing webhooks **does not guarantee the event payload is business-valid**; signatures only help verify sender identity and integrity per the signing scheme. The server must still confirm the event targets a valid object and an allowed state transition.

## 6. Data Boundaries Also Affect Business Behavior and Reliability

Trust levels shape not only who may **read** data, but also who may **alter** business facts.

Suppose a partner calls:

```http
POST /v1/shipments/SHP-5831/events HTTP/1.1
Host: shipping-api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: event-partner-a-927

{
  "eventId": "EVT-927",
  "type": "DELIVERED",
  "occurredAt": "2026-11-28T03:15:00Z"
}
```

A valid token proves application identity under the auth mechanism, yet it does not automatically confirm the package was delivered. The contract should specify:

1. Partner A may submit events only for shipments assigned to A; Partner B is rejected.
2. `type` accepts only defined enum values; `occurredAt` must obey published timestamp and staleness rules.
3. New events must fit current state; for example, do not silently revert from `DELIVERED` to `IN_TRANSIT` unless a return/reversal workflow exists.
4. When requests repeat due to lost responses, deduplication rules must be defined: key scope, retention TTL, and conflict behavior if the same key carries a different payload.
5. When discrepancies appear between partner events and internal records, establish a reconciliation or dispute workflow; never assume all data from a "trusted" system is infallible.

In multi-party integrations, designating the **authoritative data source** for each business fact is vital. For instance, orders belong to the sales system, while delivery scan events are supplied by the shipping partner. The API must specify which system may create, confirm, or alter each piece of info, and with what guarantees the other party consumes it.

### 6.1. Balancing Security, Reliability, and Performance

Every safeguard carries cost and latency impact. Resource-level authorization may require extra lookups; encryption, signature checks, and audit logging take CPU/I/O. Yet skipping permission checks to shave milliseconds is the wrong trade-off whenever APIs share sensitive data.

Optimizations include caching **authorization decisions with bounded TTLs and proper revocation triggers**, indexing lookup tables, trimming returned fields, and limiting fan-out to dependencies. Account for risks such as cached permissions serving the wrong partner or stale caches persisting after reassignment or token revocation. For personal data, caching policies must align with privacy and retention mandates.

When partners burst traffic or systems degrade, enforce rate limits, timeouts, and controlled retries; retry write operations only when idempotency or reconciliation mechanisms are established. Those behavioral and operational clauses directly underpin data reliability.

## 7. Security Requirements Analysis Template for an Integration API

Before finalizing a contract, fill out a concise worksheet. Example for a delivery-info read API:

| Question | Sample Answer |
| --- | --- |
| Business goal | Partner delivers package to the right recipient |
| Who is the provider? | Marketplace's Shipment Service |
| Who is the consumer? | Approved shipping partner's backend app |
| Authenticated principal | Partner application via access token |
| Permitted resources | Shipments currently assigned to that partner |
| Fields to share | Shipment ID, delivery address, necessary contact channel, delivery window |
| Fields to exclude | Payment card data, purchase history, cost prices, system secrets |
| Rejection conditions | Invalid/expired token; insufficient permissions; shipment belongs to another partner; assignment expired |
| Data usage limits | Delivery fulfillment only; retention and deletion per confirmed agreement |
| Monitoring and investigation | Minimal audit logs covering partner ID, action, resource, outcome, timestamp, and request ID |
| Contract changes | Re-review sensitivity when adding fields or onboarding new partner groups |

This worksheet helps teams clarify requirements, though it does not replace detailed policies on retention, data rights, or applicable legal compliance.

### 7.1. Writing Verifiable Acceptance Criteria

Vague requirement: "The API must be secure and only show partners necessary data."

This can be turned into concrete criteria:

1. **Identity enforcement:** requests without valid credentials are rejected per the authentication contract.
2. **Resource-level authorization:** Partner A can read shipments assigned to A, but cannot read shipments belonging to B even with the exact `shipmentId`.
3. **Field scoping:** successful responses omit `paymentCardData`, `internalCost`, and `customerPurchaseHistory`.
4. **No leaks via errors:** errors omit tokens, personal data, and internal stack traces; existence of unauthorized shipments is hidden per chosen policy.
5. **Timely revocation:** after an assignment is revoked, new requests cannot read the shipment within the defined validity window.
6. **Observable without leaks:** logs support investigating cross-partner access without recording raw access tokens or sensitive payloads.
7. **Operational limits:** when rate limits are exceeded, responses follow policy without mixing data across callers.

Test both success and rejection paths. Testing only "with a token it returns 200" misses per-shipment authorization bugs.

### 7.2. Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| A reads a shipment assigned to A with proper read scope | `200`, exact published fields |
| Missing or invalid credentials | `401` per API authentication contract |
| A reads a shipment belonging to B | `403` or `404` per published hiding policy; no shipment content leaked |
| A has read-only token but calls write update operation | Rejected; state unchanged |
| A reads a shipment whose assignment was just revoked | Rejected per permission validity policy |
| Payload sends event with unsupported status | Input/semantic validation error; data unchanged |
| Partner exceeds rate limit | `429` per policy; no cross-request data bleed |
| Logs on authorization failures | Include trace ID/metadata; zero raw credentials |

In this lesson, `401`, `403`, `404`, and `429` reflect standard HTTP conventions. **Exact error codes and final response policies must be settled in the specific API contract**, including cases that intentionally conceal resource existence.

## 8. Roles and Review Process When Changes Occur

To keep classification from gathering dust in a spreadsheet, embed it into the API lifecycle:

- **Data/business owners** confirm sharing purpose, sensitivity levels, partner scope, and retention periods.
- **API providers** implement schemas, field filtering, resource-level authorization, authentication, auditing, and operational limits; test both success and rejection paths.
- **API consumers** use data strictly for approved purposes, safeguard credentials, honor retention/deletion obligations, monitor misuse, and report incidents per agreement.
- **Security, privacy, or legal teams** participate when data or flows require specialized review under policies or regulations.

One team or several may fulfill these roles; what matters is having clear decision authorities, implementers, and coordination channels.

Whenever adding a field like `recipientBirthDate`, opening an API to a new partner, enabling bulk exports, or altering retention periods, re-evaluate **need**, **classification**, **trust relationships**, **permissions**, **impact**, and **tests**. A new optional field may stay backward-compatible with schemas yet introduce entirely new data risks.

## 9. Misconceptions to Avoid

| Misconception | Better Understanding |
| --- | --- |
| "The API uses HTTPS, so data is secure." | TLS protects data in transit; authn, authz, data minimization, and storage protection are still needed. |
| "Contracted partners may view all orders." | Permissions must bind to specific purposes, operations, and resources. |
| "Internal services need no authorization." | Internal services also cross trust boundaries and can malfunction or be compromised. |
| "Knowing a shipment ID grants read access." | Identifiers are input data, not proof of authorization. |
| "Masking a few digits anonymizes data." | Records may still be linkable to individuals or leaked through other endpoints. |
| "Schema-valid records mean trustworthy data." | Schemas cannot verify permissions, source of truth, or business validity. |
| "Adding a field is just a response change." | New fields can raise sensitivity, retention duties, and sharing risks. |
| "More detailed logs are always safer." | Logs holding tokens or PII create another leak vector. |

## 10. Case Study

An external customer support app asks for an API to search orders by **phone number**. They want the API to return every order matching that phone number, including addresses, payment amounts, communication history, and delivery statuses.

Analyze across four steps:

1. **Purpose and data:** which orders must be verified and which tasks supported? Are all orders, full addresses, and payment histories genuinely needed?
2. **Trust boundary:** whom does the external app represent? A support agent, a buyer, or a partner service? How is the relationship to each order proven?
3. **Contract and controls:** how should search be scoped to authenticated context, results capped, fields filtered by permissions, phone enumeration prevented, and errors/logs defined?
4. **Testing:** if an agent is authorized only for Region A and queries Region B orders, does the system reject it? If a token is revoked, can subsequent requests still access data?

One viable design restricts queries to orders within the **assigned scope** of an authenticated session, returns minimal summary fields first to identify the order, and releases additional data only when business tasks and permissions justify it. Specifics depend on support workflows, data policies, and organizational rules; never treat knowing a phone number as proof of authorization.

When designing APIs as **communication contracts between systems**, data classification establishes **what may be shared**, while trust analysis establishes **who may do what under what conditions**. Both must materialize in request/response shapes, resource-level authorization, error codes, retention policies, operational limits, and tests. A well-scoped API serves callers effectively while upholding agreed data boundaries.