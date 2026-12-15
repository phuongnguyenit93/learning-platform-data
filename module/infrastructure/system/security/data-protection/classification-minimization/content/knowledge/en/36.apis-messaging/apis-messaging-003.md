# Minimize response fields – Return only necessary data through APIs and messages

**Minimize response fields** is the practice of designing API responses, message payloads, webhooks, and data returns so that they **contain only the fields needed for an approved purpose and an authorized recipient**, rather than returning entire entities and hiding fields in the UI. Reducing fields lowers the risk of exposing personal data, business secrets, and credentials; decreases identity linkage; shrinks data entering caches, logs, analytics, SaaS, and user devices; and simplifies retention policies and deletion requests.

For example, an order listing screen needs only **`orderRef`, `status`, `totalDisplay`, `updatedAt`**. If the endpoint also returns **`contactPhone`, `deliveryAddress`, `identityDocumentRef`, `paymentToken`, `internalSupportNote`** and the frontend simply does not render them, the data has still left the backend and can appear in DevTools, caches, mobile offline storage, JavaScript errors, telemetry, or analytics tools. There is no basis to claim data has been minimized merely because a user cannot see a field on screen.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, chapter **APIs and messages**, this lesson connects response field selection to **data inventory, sensitivity classification, processing purpose, collection/processing/sharing limits, masking, retention, deletion, protecting logs and copies, and test data**. The focus is a **safe output contract per consumer, action, and version**, backed by technical evidence verifying which data is actually emitted.

> **Central principle:** a response is a **data disclosure** to a principal and systems along the path, not merely a JSON object. **Authorize access to the resource first**, select the **minimal field set for the purpose**, check **field-level permissions and context**, build output through an **explicit allowlist**, and verify the actual payload across all success, error, cache, export, and message branches. Never use frontend omission as a security control.

## 1. What problems does minimize response fields solve?

A shared API often evolves from a simple response into an ever-growing object. Development teams tend to reuse entities, add new fields for UI convenience, or share a single DTO across admins, customers, partners, and analytics. Over time, the response itself becomes a **source of data duplication** beyond necessary scope.

| Problem | Example | Impact |
| --- | --- | --- |
| **Overfetching** | Listing page returns full `CustomerProfile` | PII reaches browser/app even when unused. |
| **Excessive data exposure** | Customer API returns `internalRiskScore` | Leaks internal/inferred attributes even if UI hides them. |
| **Field privilege mismatch** | User viewing an order can read `identityDocumentRef` | Object access does not equate to reading every field. |
| **Mass export via pagination** | Listing endpoint returns all fields for thousands of records | Bulk disclosure exceeding single-screen needs. |
| **Serialization drift** | Adding `secretKey` to entity auto-exports to JSON | New fields silently appear in responses. |
| **Cross-tenant leakage** | Query fetches record B and mapper only hides phone | Other tenant's data leaks in remaining fields. |
| **Cache contamination** | Admin response cached and reused for customer | Privileged fields exposed via CDN/app cache. |
| **Event fan-out** | Publishing full `Order` object to multi-subscriber topic | Unrelated consumers receive PII. |
| **Log/error copies** | Serializer exception logs response body or entity | Data flows into observability. |
| **Retention gap** | Response exported to SaaS and retained long-term | Source deletion does not auto-purge dispatched copies. |

The objective is reducing **the count and sensitivity of transmitted fields**, not just network byte size. A tiny field like **`paymentToken`** or a **document download URL** can be riskier than many large operational fields.

## 2. Returned fields depend on who, why, and which resource

There is no single "minimal field set for every consumer." A response sufficient for a buyer's screen may lack details needed by a delivery service; a response sufficient for a delivery service contains data that must not be shared with analytics or advertisers.

| Consumer/use case | Reasonable fields to consider | Fields to exclude from this contract |
| --- | --- | --- |
| **Customer order list** | `orderRef`, `status`, `totalDisplay`, `updatedAt` | Full address, `contactPhone`, `identityDocumentRef`, internal notes. |
| **Owner order detail** | Order lines, shipping status, appropriate destination summary | Raw payment token, access credentials, internal risk signals. |
| **Delivery partner** | `ShipmentRef`, delivery address and contact relay if truly needed | Account history, payments, unrelated identity documents. |
| **Assigned customer support** | `ticketRef`, category, status, permitted messages | All other tickets, secrets, private fraud notes. |
| **Operations status admin** | `orderRef`, `status`, dependency, retry state | Contact/address if not serving the job. |
| **Regional BI** | Region bucket, order counts, aggregate metrics | Row-level identifiers, full addresses, raw free text. |
| **Case-scoped fraud review** | Approved case-specific risk evidence | Unlimited bulk export of other profiles. |
| **AI order-status tool** | `orderRef`, `status`, ETA, allowed summary | Full `CustomerEntity`, payment/identity records. |
| **Merchant status webhook** | `merchantOrderRef`, `eventType`, `status`, `eventId` | Customer PII not serving the notification. |

**The same field may have different decisions by context.** A delivery address may be required for a carrier fulfilling a shipment, yet unnecessary for an aggregate dashboard. Seeing **`customerRef`** as an opaque string does not make it anonymous: if a reverse lookup API exists, it is a linkable identifier.

## 3. Classification and response decision dimensions

A single field can simultaneously belong to multiple **data categories**, a **confidentiality** level, **purpose restrictions**, and **tenant/subject ownership conditions**. Decisions cannot be inferred solely from field names.

| Example field | Category | Illustrative level | Conditions for returning |
| --- | --- | --- | --- |
| `order.status` | `OPERATIONAL` | `INTERNAL` | Only for permitted object/tenant and corresponding workflow. |
| `order.orderRef` | `LINKABLE_IDENTIFIER` | `INTERNAL`/`CONFIDENTIAL` by context | Prevent enumeration; never use as a credential. |
| `customer.contactPhone` | `CONTACT` | `CONFIDENTIAL` | Only when needed, right recipient and purpose. |
| `order.deliveryAddress` | `LOCATION`/`CONTACT` | `CONFIDENTIAL` | Field projection per shipping/customer support. |
| `identity.documentRef` | `IDENTITY_DOCUMENT_LINK` | `RESTRICTED` | Avoid emitting dereferenceable locators without authorization. |
| `customer.internalRiskScore` | `INFERRED_PROFILE` | `CONFIDENTIAL`/`RESTRICTED` per policy | Only authorized decision workflows. |
| `payment.secretToken` | `AUTH_SECRET`/`PAYMENT` | `RESTRICTED`/`SECRET_POLICY` | Never return raw in normal responses. |
| `support.message` | `FREE_TEXT`/`UNKNOWN` | Content-dependent | Scanning/owner review; bound fields/attachments by scope. |
| `traceId` | `TECHNICAL_CORRELATION` | `INTERNAL`/context-linkable | Opaque; do not embed email or session secrets. |

Labels like `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` are merely an **illustrative taxonomy**. Data owners and privacy/security teams must define actual policies. Beyond sensitivity levels, **record class, residency, consent/authorization constraints, retention, and legal holds** still apply where relevant.

### Multi-dimensional decision model

~~~text
responseFieldDecision = f(
  authenticatedPrincipal,
  requestedAction,
  trustedResourceOwnerAndTenant,
  approvedProcessingPurpose,
  consumerTypeAndRecipient,
  fieldCategoryAndClassification,
  fieldSpecificRestrictions,
  responseContractVersion,
  currentPolicyAndDataLifecycleState
)
~~~

**An admin role does not replace purpose**, and READ permission on an object does not grant permission to export all fields. Each field should pass through **resource authorization + field authorization + purpose necessity + contract allowlist**.

## 4. Minimization has six dimensions, not just fewer JSON keys

| Dimension | Question | Approach |
| --- | --- | --- |
| **Field** | Which fields are actually needed? | Explicit DTO/selection allowlist, drop raw metadata. |
| **Precision** | Need full address or just region? | Region bucket, status, existence boolean if appropriate. |
| **Population** | Need one order, one tenant, or whole DB? | Object-level authorization, scoped filters, bounded pagination. |
| **Volume** | Need 20 records or 20,000? | Limits, quotas, no unrestricted bulk export. |
| **Time** | Need history or current status? | Do not return history/old PII without purpose. |
| **Recipient** | Who receives the response and can it be cached/forwarded? | Audience-specific contracts, cache controls, vendor governance. |

**Few fields does not mean minimized if too many rows are returned**. For example, a response returning only email yet returning one million emails remains high-risk. Conversely, reducing down to a boolean can still reveal a sensitive attribute; **semantics and inference** must be evaluated, not merely byte counts.

## 5. Response contracts differ from persistence entities and domain models

A persistence entity describes how the application stores and relates data; an API DTO describes **a data disclosure covenant**. The two layers may share field names **but must not be unified**.

### Anti-pattern

~~~java
// DO NOT USE: returns entity externally as schema continues expanding.
@GetMapping("/orders/{orderRef}")
public OrderEntity getOrder(@PathVariable String orderRef) {
    return orderRepository.findByOrderRef(orderRef).orElseThrow();
}
~~~

`OrderEntity` may hold customer relations, fraud flags, addresses, credentials, or lazy-loaded associations; serializers may emit extra fields whenever the entity is edited. Annotations hiding a few fields do not create a **field-level access policy with owner, purpose, and version**.

### Better model

~~~text
Persistence model:
  OrderEntity, CustomerEntity, PaymentRecord, IdentityVerification

Domain logic:
  OrderAuthorization, ShipmentPolicy, DataClassificationRegistry

Consumer response contracts:
  OrderListItemResponse
  OrderDetailResponse
  CarrierShipmentInstructionResponse
  SupportTicketSummaryResponse
  OrderStatusToolResponse

Serialization:
  explicit allowlisted DTO fields per approved use case
~~~

**You do not need to clone a DTO for every UI render**, yet you must separate contracts whenever fields, purposes, or permissions differ. Sharing one DTO across public catalog, internal admin, and carrier elevates **field leakage** risk.

## 6. Data flow: from source query to final output

~~~mermaid
flowchart TD
  A["Request / subscriber / webhook trigger"] --> B["Authentication and trusted recipient identity"]
  B --> C["Object/tenant/action authorization"]
  C --> D["Approved consumer + purpose + contract version"]
  D --> E["Field/category policy decision"]
  E --> F["Narrow source query and approved projection"]
  F --> G["Explicit DTO/event mapper"]
  G --> H["Response schema validation and disclosure gate"]
  H --> I["Serialize / encode"]
  I --> J["REST / GraphQL / gRPC / message / webhook"]
  J --> K["Browser, client, SaaS, cache, logs, offline copy"]
  L["Trusted classification registry"] --> E
  M["Data map, lifecycle and copy registry"] --> D
  M --> K
  N["Authorization audit metadata only"] --> H
~~~

### Steps that must not be reordered

**Check resource authorization before fetching data** or at least before passing data toward emission paths. **Select the field set prior to serialization and as close to the query as possible** so raw secrets are not fetched only to be masked in the controller. If a field is stripped at the API yet already logged by the ORM or sent to a tracing SDK, system-wide path minimization has failed.

### All branches must enforce the same policy

Successful GETs, 4xx/5xx errors, streaming responses, retries, partial responses, batch endpoints, internal service calls, webhook replays, cache hits, and export jobs can all **emit new response copies**. Do not test only the 200 OK branch in controllers.

## 7. How projection, omission, masking, and redaction differ

| Method | Output | When to use | Limitations |
| --- | --- | --- | --- |
| **Omit** | Key/field absent | Consumer does not need the data | First priority; drop at source projection when possible. |
| **Project** | Fixed subset of fields | Screen/operation has dedicated contract | Must test joins/serializers do not add fields. |
| **Aggregate** | Count, sum, category, bucket | Purpose-driven dashboards | Small groups/repeated queries may infer individuals. |
| **Mask** | Partially obscured value | Consumer needs partial signal | Partial masking may remain re-identifiable. |
| **Tokenize** | Reference replacing raw value | Managed relay/lookup workflows | Mapping/token vault and linkability remain sensitive. |
| **Redact** | Remove sensitive text or file sections | Free text/documents where permitted | Hidden metadata/attachments may remain. |
| **Encrypt** | Ciphertext | Protect transit/storage for authorized recipient | Does not reduce category/necessity; ciphertext can be linkable. |
| **Client-side hide** | Browser does not render | UI convenience only | Value was already returned; not data minimization. |

### Omit differs from null

If a user is unauthorized to see `contactPhone`, returning **`contactPhone: null`** can disclose **field existence or state** in some contexts and cause confusion with "this person has no number." **Omit the key completely** or use a separately designed response schema. Be consistent among **missing as inapplicable**, **redacted by permission**, and **null because data is absent**, without explaining control details to an unauthorized principal if that itself is sensitive.

## 8. Determining the minimal field set for a use case

Before coding, perform a **field necessity assessment** tied to a specific action and recipient.

1. **Define the exact task:** "view shipping status of order A" rather than "view Order."
2. **Identify the principal/consumer:** customer, support staff, service, vendor, or AI tool.
3. **List candidate fields from data contracts/schemas**, including nested fields and metadata.
4. **Justify each field's role** in the task; if unused, drop it from the contract.
5. **Identify data classification, purpose, tenant/record owner**, and allowed recipients per field.
6. **Minimize precision/rows/time window**, e.g., region instead of full address.
7. **Select query projections and explicit output DTOs**; avoid automatic entity mapping.
8. **Review caches, logs, search indexes, vendors, and mobile retention**.
9. **Test negative cases**: out-of-contract fields or unauthorized principals.
10. **Record contract version, owner, decision, and evidence** for future migrations/reviews.

### Illustrative necessity matrix

| Field | Order list | Owner order detail | Carrier instruction | Aggregate BI |
| --- | --- | --- | --- | --- |
| `orderRef` | Yes | Yes | Use `shipmentRef` when possible | No raw needed |
| `status` | Yes | Yes | Relevant states only | Aggregate |
| `totalDisplay` | Yes per UI | Yes | No | Aggregate |
| `deliveryAddress` | No | Approved scope only | Yes when actively delivering | Region bucket |
| `contactPhone` | No | When contact needed | Contact relay over raw if feasible | No |
| `identityDocumentRef` | No | Not by default | No | No |
| `fraudScore` | No | No | No | Risk team only, separate purpose |
| `supportNote` | No | Per owner/field review if applicable | No | No |
| `paymentToken` | No | No | No | No |

"No" here means **excluded from the response** of the stated use case; it does not assert the data does not exist at the source or lacks another valid purpose.

## 9. Linkability and inference from seemingly low-sensitivity fields

A response containing only `orderRef`, timestamp, coarse location, and purchase category can still identify an individual when combined with external data. A boolean **`isHighRisk`**, **`hasMedicalOrder`**, or **`isAccountUnderInvestigation`** can disclose sensitive information despite being a few bytes.

### Questions before granting derived fields

- Is this a **direct identifier** or key enabling lookup into another dataset?
- Does the consumer have **auxiliary data** to join against, such as merchant databases or email campaign lists?
- Can a flag field expose an attribute the subject does not expect the recipient to know?
- Does the response allow **repeated queries** to infer hidden fields or subject presence?
- Can the endpoint enumerate object IDs or distinguish unauthorized/not found to leak record existence?
- Does an aggregate output have **small groups or overly fine granularity**?

**Field-level minimization requires semantic review**, not merely regex string filters or field counts.

## 10. API contracts must explicitly state included and excluded fields

A solid response contract defines **audience, operation, schema version, allowed fields, per-field classification, and return conditions**, including nested objects that may grow over time.

### Example GET order list contract

~~~yaml
responseContract:
  contractRef: ORDER_LIST_ITEM@3
  endpointRef: GET_CUSTOMER_ORDERS
  audience: AUTHENTICATED_ORDER_OWNER
  purposeRef: CUSTOMER_ORDER_OVERVIEW
  ownerRef: order-platform-data-owner
  responseType: OrderListItemResponse
  allowlistedFields:
    orderRef:
      category: LINKABLE_IDENTIFIER
      required: true
    status:
      category: OPERATIONAL
      required: true
    totalDisplay:
      category: ORDER_SUMMARY
      required: true
    updatedAt:
      category: TECHNICAL_TIMESTAMP
      required: true
  prohibitedFields:
    - customerProfile
    - contactPhone
    - deliveryAddress
    - identityDocumentRef
    - paymentToken
    - internalSupportNote
    - rawRiskScore
  pageLimitRef: CUSTOMER_ORDER_PAGE_LIMIT
  dataPolicyRef: API_FIELD_MINIMIZATION@3
  cachePolicyRef: PRIVATE_USER_SCOPED_CACHE
~~~

This is **illustrative policy-as-data**, not built-in Spring Boot configuration. Keys such as `prohibitedFields` do not stop serialization if code still returns entities; inspect Java DTOs, response serializers, API gateways, and cached responses.

### A contract is not "a list of currently existing fields"

Contracts must state **which fields are permitted across the boundary**, rather than scraping all class properties and publishing documentation. When adding a field to a source schema, by default it **must not appear in responses** until a decision, implementation, and tests exist.

## 11. Spring Boot: explicit response DTO allowlists

In Java, use **records or immutable DTOs** to specify serializable fields. Never pass persistence entities out of controllers.

~~~java
package com.example.orders.api;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItemResponse(
    String orderRef,
    String status,
    BigDecimal totalDisplay,
    Instant updatedAt
) {}
~~~

For structured pagination responses, use a field-bounded wrapper:

~~~java
package com.example.orders.api;

import java.util.List;

public record OrderListPageResponse(
    List<OrderListItemResponse> items,
    String nextCursor
) {}
~~~

Controllers should invoke a use-case service that **authenticates the principal, verifies tenant/ownership, and checks purpose**, rather than using `OrderEntity` as an output contract:

~~~java
package com.example.orders.api;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderOverviewController {
    private final OrderOverviewService service;

    public OrderOverviewController(OrderOverviewService service) {
        this.service = service;
    }

    @GetMapping
    public OrderListPageResponse listOwnOrders(Authentication identity) {
        // Trusted identity has been verified by authentication middleware.
        // The service must resolve tenant/subject from server-side authorization.
        return service.listAuthorizedOrderSummaries(identity);
    }
}
~~~

**`OrderOverviewService`** must enforce authorization and projection; method names do not prove safety. Even with a **page wrapper**, the service must enforce **bounded pagination, rate limits, and cursors bound to current permissions**. Never accept arbitrary client-sent `ownerRef`/`tenantRef` and trust them in queries.

### Explicit mapping reduces schema drift risk

~~~java
static OrderListItemResponse mapApprovedRow(OrderSummaryRow row) {
    return new OrderListItemResponse(
        row.orderRef(),
        row.status(),
        row.totalDisplay(),
        row.updatedAt()
    );
}
~~~

If `internalRiskScore` is added to `OrderEntity`, the mapper has no path to auto-emit it. Conversely, name-based automatic mappers must be configured with **explicit allowlists and tests on serialized responses** to prevent tools from silently absorbing new properties.

## 12. Query projection: do not fetch data you do not intend to return

DTO allowlists prevent fields from leaving the response, yet an ORM may still **fetch entire entities**, load sensitive relations, cache, and log raw values. Minimization is stronger when **querying only approved columns directly from the database**.

### Illustrative SQL

~~~sql
-- Purpose: order list for authenticated subject and tenant.
SELECT
    o.order_ref,
    o.status,
    o.total_display,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :trusted_tenant_ref
  AND o.customer_ref = :trusted_customer_ref
ORDER BY o.updated_at DESC, o.order_ref DESC
LIMIT :bounded_limit;
~~~

**:trusted_tenant_ref** and **:trusted_customer_ref** must originate from trusted post-authentication authorization context, never directly from query params. Projection alone does not replace object-level authorization; a query selecting few columns without tenant filtering still exposes multiple users' data.

### Spring Data JPA constructor projection

~~~java
package com.example.orders.data;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummaryRow(
    String orderRef,
    String status,
    BigDecimal totalDisplay,
    Instant updatedAt
) {}
~~~

~~~java
package com.example.orders.data;

import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface OrderSummaryRepository extends Repository<OrderEntity, Long> {

    @Query("""
        select new com.example.orders.data.OrderSummaryRow(
            o.orderRef, o.status, o.totalDisplay, o.updatedAt
        )
        from OrderEntity o
        where o.tenantRef = :tenantRef
          and o.customerRef = :customerRef
        order by o.updatedAt desc, o.orderRef desc
        """)
    List<OrderSummaryRow> findAuthorizedSummaries(
        @Param("tenantRef") String trustedTenantRef,
        @Param("customerRef") String trustedCustomerRef
    );
}
~~~

This is an **example of a JPA DTO projection**, not a complete system; real implementations need **page/limit, tie-breakers, indexes, transaction boundaries, and permission checks**. Constructor projections, entity/field names, and query semantics depend on real codebases.

### Three benefits of narrow queries

1. Reduces sensitive data flowing through **ORM memory, service context, and serialization**.
2. Reduces accidental logging via **`toString`, exceptions, logs, and profiling**.
3. Clarifies the data contract and surfaces **unpurposed new fields**.

However, narrow queries do not reduce the sensitivity of **source tables, read replicas, snapshots, or backups**. Source classification and database permissions remain required.

## 13. Java/Jackson: serialization traps

Jackson and other serialization frameworks can emit properties developers did not notice when sending responses.

| Trap | Why dangerous | Control |
| --- | --- | --- |
| Returning JPA entities directly | New fields/relationships auto-exposed | Dedicated output DTOs. |
| Using one generic DTO with all fields | Every caller sees sensitive fields | Audience-specific contracts. |
| Unbounded map auto-by-name | Source schema adds field, mapper forwards | Explicit mapping + contract tests. |
| Jackson getters or computed properties | Serializer emits fields beyond constructor params | Serialized key allowlist tests. |
| Nested objects/collections | Relations hold PII, recursion, or lazy-loading | Explicit nested DTOs, depth/cardinality caps. |
| Wrong default Mixins/`JsonView` | Sensitive view applied to regular requests | Negative tests per endpoint/audience. |
| Ignore annotations on entities | Do not protect exports, logs, or other serializers | Never rely on annotations as primary boundary. |
| Dynamic `Map<String,Object>` | New keys pass unreviewed | Validate against approved output schema. |
| Reflection-based generic responses | Copies all fields except a denylist | Allowlist + schema validation. |
| Custom serializers | May add metadata or raw content | Review/contract-test entire pipeline. |

### `@JsonIgnore` is only a supplementary layer

~~~java
// Do not treat this as an authorization strategy.
class CustomerEntity {
    public String email;

    @com.fasterxml.jackson.annotation.JsonIgnore
    public String internalNote;
}
~~~

If another endpoint returns a DTO copying `internalNote`, raw logs, GraphQL resolvers, or CSV exporters, an annotation on `CustomerEntity` will not stop it. Moreover, if the entity gains a new field lacking `@JsonIgnore`, that field may be emitted externally. **Allowlisted output contracts** are a more reliable boundary.

### Runtime object graphs

Lazy relationships can be queried when a serializer invokes getters, depending on ORM/config. Never rely on lazy loading as a privacy control. An object held in session and serialized to JSON can pull in **sub-objects, identifiers, and internal audit fields** not serving the response.

## 14. Nested responses and collections: minimize at every level

Many APIs avoid root leakage yet still transmit sensitive data inside **customer, shipping, payment, metadata, attachments, or history**.

### Unminimized response example

~~~json
{
  "orderRef": "order-opaque-42",
  "status": "IN_TRANSIT",
  "customer": {
    "displayName": "Synthetic Customer",
    "contactEmail": "example-synthetic@invalid.test",
    "identityDocumentRef": "identity-doc-opaque-7"
  },
  "shipping": {
    "eta": "2026-12-02T08:00:00Z",
    "fullAddress": "Synthetic Address Example",
    "carrierInternalComment": "Restricted operational detail"
  },
  "payment": {
    "paymentToken": "SYNTHETIC_DO_NOT_USE_TOKEN"
  }
}
~~~

### Response suited for a tracking screen

~~~json
{
  "orderRef": "order-opaque-42",
  "status": "IN_TRANSIT",
  "shipping": {
    "eta": "2026-12-02T08:00:00Z"
  }
}
~~~

**The example uses synthetic data**, containing no real tokens or profiles. If a view needs destination region, **`regionCode` can be added after review**. Never return `fullAddress` by default just because the shipping table has that column.

### Guard components outside the body too

Fields can appear in **HTTP headers, `Set-Cookie`, `Location`, `Link` pagination, `Content-Disposition` filenames, error details, attachment metadata, or server-timing values**. Omitting a field from the JSON body while leaving customer email in a filename or query URL is still data disclosure.

## 15. Object-level and tenant-level authorization must precede field mapping

Some field minimization failures are actually **missing authorization**, such as returning 4 fields belonging to another tenant. You cannot fix cross-tenant disclosure merely by shrinking the response to `orderRef` and `status`.

### Two-gate rule

~~~text
Gate A: Is access to this resource/record permitted?
  - authenticated principal
  - tenant and object ownership / assignment
  - requested action and workflow purpose
  - current lifecycle restrictions

Gate B: Within an authorized resource, which fields may be returned?
  - recipient-specific approved response contract
  - field classification and restrictions
  - necessity for the current action
  - masking/precision constraints if approved
~~~

### Wrong example

~~~java
// DO NOT USE: may return order info of another tenant.
OrderEntity order = repo.findByOrderRef(untrustedOrderRef);
return new OrderStatusResponse(order.getOrderRef(), order.getStatus());
~~~

### Correct design-level pattern

~~~text
trustedActor = authenticateRequest()
authorizedScope = resolveTenantAndOwnership(trustedActor)
order = loadOrderWithinAuthorizedScope(orderRef, authorizedScope)
assertActionAndPurposeAllowed(trustedActor, order, "READ_ORDER_STATUS")
return explicitOrderStatusProjection(order)
~~~

Never accept `tenantRef` from a caller-sent HTTP header as evidence; if the database uses session context for RLS, a client-settable session variable is not an authentication source. Use a trusted authorization service and verify **queries, roles, pooling, and bypass paths**.

## 16. Field-level authorization and ties among purpose, role, and consent

Someone allowed to open an order screen is not automatically allowed to view addresses, identity documents, or fraud scores. Decisions can change when **purpose, assignment, data subject, or account state** changes.

| Level | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is calling? | Principal from identity provider, not self-asserted role. |
| **Resource authorization** | May they view this record? | Order owner, assigned support agent. |
| **Purpose** | Used for what? | Status lookup, delivery support, case investigation. |
| **Field classification** | What kind of field and what restrictions? | Address, secret, risk flag, `documentRef`. |
| **Recipient policy** | May it travel to this consumer type? | Public web, mobile, carrier API, SaaS. |
| **Lifecycle** | Is data still allowed to be served? | Active correction/deletion/restriction. |
| **Export volume** | Does a single request become bulk disclosure? | 1 order vs 50,000 orders. |

**Consent does not replace all other conditions.** Having a consent flag (where obligations apply) does not mean a webhook can emit all fields or every employee may read them. Systems must enforce **basis/purpose/recipient/necessity** under policies approved for the specific context, rather than assuming one generic legal rule.

### Do not return fields "just in case"

If the client might add a feature later, create **a new contract with purpose review**. Returning everything up front hoping the client uses only a slice leaves data in caches/telemetry and increases attack surface.

## 17. Valid sparse fieldsets vs arbitrary client requests

An API may support **`fields=orderRef,status`** or **`include=shippingEta`** to reduce overfetching. However, **client-controlled field selectors must never become privilege escalation mechanisms**.

### Two-layer filtering model

~~~text
requested = clientRequestedFields
contract = trustedResponseContract(consumer, action, version)
authorized = fieldPolicy(actor, resource, purpose)

effective = requested ∩ contract.allowlist ∩ authorized

if requested contains prohibited or unknown field:
    reject or safely ignore according to a documented contract
return only effective fields
~~~

### Aspects to constrain

- **Nested paths**: `fields=customer.*` must not open all child fields.
- **Aliases**: multiple names for the same field must not bypass rules via legacy names.
- **Duplicate keys/normalization**: parser handling of duplicate fields must be defined.
- **Case/Unicode/canonicalization**: avoid splitting policies over key casing differences.
- **Default fields**: never default-include more fields than the explicit allowlist.
- **Computed fields**: newly calculated fields may infer sensitive details.
- **Max depth/width**: avoid overly deep queries, data graph leaks, and DoS.
- **Server-supplied include logic**: never honor client requests exceeding access decisions.

**Sparse fieldsets are a performance convenience**, not proof of data minimization if the server still fetches whole entities or logs raw rows. Test both outputs and query/access paths.

## 18. Conditional fields and partial responses

A response can have conditional fields: for example, shipping ETA only after handoff to a carrier, or contact relay only while a support agent actively handles a case.

| Case | Decision |
| --- | --- |
| Field unneeded for action | Omit always. |
| Field needed only in one state | Return only when state and purpose match. |
| Field needed but user unauthorized | Deny field portion or deny operation per contract; never return raw. |
| Client requests invalid sensitive field | Do not return field; error response reveals no value. |
| Batch with records of differing permissions | Decide per record/field; never take union of batch permissions. |
| Unclassified `UNKNOWN` field | Restrict/review per policy; never auto-publish. |

### Field presence itself can disclose information

Returning an object only when a user has a verification record can disclose **whether identity has been verified**. Avoid turning response shapes, status codes, or timing into existence oracles when attribute existence needs protection. Handling depends on the threat model and API contract; omitting a field does not always eliminate inference.

## 19. GraphQL: selection sets reduce overfetching but are not authorization

GraphQL lets clients request needed fields in a selection set. This helps **response shaping**, yet does not prove the user is authorized to read the requested fields.

### Contract-compliant safe query example

~~~graphql
query MyOrderStatus($orderRef: ID!) {
  myOrder(orderRef: $orderRef) {
    orderRef
    status
    shipping {
      eta
    }
  }
}
~~~

The server must still **verify permissions on `orderRef` and each field**, while blocking clients from adding:

~~~graphql
query AttemptExcessiveFields($orderRef: ID!) {
  myOrder(orderRef: $orderRef) {
    orderRef
    status
    internalRiskScore
    customer {
      contactPhone
      identityDocumentRef
    }
  }
}
~~~

### Required control layers

| Layer | Requirement |
| --- | --- |
| **Schema exposure** | Do not expose sensitive fields to API audiences lacking purpose. |
| **Resolver authorization** | Check principal, ownership/tenant, and per-object/field permissions. |
| **Data loaders/query projection** | Do not load full entities/graphs when only status is needed. |
| **Query depth/complexity** | Bound nested traversals, aliases, fragments, and record counts. |
| **Batching** | Prevent one allowed field from expanding into tenant-wide extraction. |
| **Introspection/errors** | Metadata and errors must not leak unnecessary policy/hidden data. |
| **Caching** | Field-sensitive caches must not reuse higher-privileged responses. |
| **Subscriptions** | Permissions and fields must be enforced at subscribe time and event emission. |

### Aliases, fragments, and nested resolvers

A field can be invoked via aliases or fragments; servers must not inspect raw query strings for sensitive field names. Rely on **schema/field identity and authorization at the resolver or policy layer**, tested against nested objects and field aliases. When a public GraphQL schema still contains sensitive fields for internal roles, pay special attention to **field-level authorization** rather than only root resolvers.

### GraphQL selection sets do not auto-minimize fetches

If a resolver always loads a full `CustomerEntity` and serializes only requested fields, excess data still crosses memory/caches/traces. Use **query projections/DataLoaders** aligned with accepted selection sets, always applying **authorization first** and never letting selection sets drive arbitrary SQL.

## 20. gRPC/Protocol Buffers: clear contracts still require minimization

Protobuf defines fields via message schemas. An RPC returning an entire `CustomerProfile` with unneeded fields remains excessive data exposure despite a compact wire format.

### Purpose-aligned message design

~~~proto
syntax = "proto3";
package commerce.orders.v1;

message GetOrderStatusRequest {
  string order_ref = 1;
}

message OrderStatusResponse {
  string order_ref = 1;
  string status = 2;
  string eta_iso8601 = 3;
}

service OrderStatusService {
  rpc GetOrderStatus(GetOrderStatusRequest) returns (OrderStatusResponse);
}
~~~

**`GetOrderStatus`** must authenticate the caller and resolve resource/tenant scope from trusted metadata, never treating `order_ref` alone as proof of ownership. Do not add `contact_phone`, `internal_notes`, or `identity_document_ref` to this message when a new client needs different data; create a **separately reviewed RPC/response contract** if the purpose genuinely differs.

### `FieldMask` and client requests

Protobuf has a **`FieldMask`** concept describing field sets in many API patterns; it does not grant permissions. If the server supports response field masks, compute **`requested ∩ allowedContract ∩ fieldAuthorization`**, handle nested paths, renames, and unknown paths rather than translating requested field names straight into data queries.

### Compatibility and field removal

When removing a sensitive field from a published protobuf contract, assess backward compatibility and avoid reusing field numbers against schema evolution rules. If a field has been retired, **reserved field numbers/names** may be used where appropriate, while ensuring **producers stop emitting the data through legacy API versions**. Marking deprecated alone does not reduce exposure.

## 21. Event-driven messaging: messages are also a form of response

Events, queue messages, and webhooks disclose information to consumers. **Lacking an HTTP response directly to a browser does not mean data has not been disclosed**.

### Event-driven facts instead of full entities

~~~json
{
  "eventId": "evt-opaque-204",
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderRef": "merchant-order-opaque-81",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

If the receiver only needs to know the order moved to `IN_TRANSIT`, omit `contactEmail`, `deliveryAddress`, `internalRiskScore`, and full support history. When consumers legitimately need extra data, they can **call a dedicated API under separate permissions and purpose**, rather than stuffing every field into a shared event.

### Event fan-out amplifies risk

| Behavior | Risk | Mitigation |
| --- | --- | --- |
| Publish full `OrderEntity` | Every subscriber gets unneeded fields | Minimal event schemas and consumer-specific projections. |
| Share events across internal and vendors | Vendors see raw internal-service fields | Separate topics/contracts/audiences per boundary. |
| Header contains customer email | PII enters broker metadata, logs, DLQs | Opaque `correlationRef`, never treat headers as profiles. |
| Consumer retries log full message | Raw data enters log stores | Metadata-only diagnostics. |
| DLQ retains original event | PII persists outside main queue | Scope/TTL/owner/retention for DLQs. |
| Replay from old event history | Fields once present in v1 keep firing | Version-aware filtering and reclassification/replay gates. |
| New subscriber joins broad topic | Data spreads to new purposes | Topic ACLs, contract/subscriber approvals. |

### Do not equate event schemas with database schemas

Databases store full state; **event contracts need only what happened**. A status event should contain `eventId`, `eventType`, `entityRef`, `status`, and appropriate timestamp, rather than copying full before/after images unless consumers have an approved need.

## 22. Webhooks: sharing with partners and controlling retries

Webhooks egress to recipients outside the boundary. If a webhook emits contact data, partners may store it in logs, queues, or databases outside the sender's direct control.

### Minimal fields for a status callback

| Field | Needed? | Note |
| --- | --- | --- |
| `eventId` | Usually yes | Idempotency/replay detection, no embedded PII. |
| `eventType`/version | Yes | Consumer decodes exact contract. |
| `merchantOrderRef` | If partner has valid mapping | Avoid substituting unnecessary internal `customerRef`. |
| `status`/`occurredAt` | Yes | Notification purpose. |
| `customerEmail` | Not by default | Only in a separate contract if legitimately valid. |
| `deliveryAddress` | Not for status-only webhook | Do not send "just in case". |
| `paymentToken` | No | Secret outside purpose. |
| `identityDocumentRef` | No | Can enable dereferencing sensitive profiles. |

### Retry cautions

Webhook retries, DLQs, and dead-letter stores can hold **repeated copies of the same payload**. Therefore enforce **field minimization before first dispatch, PII-free idempotency keys, TTL/copy lineage, destination allowlists, and appropriate signature verification**. Signatures prove origin/integrity by design; they do not replace field-level minimization or recipient purpose checks.

### Callback endpoints and errors

Do not log raw webhook payloads to error trackers when a receiver returns 500. Log `eventId`, `statusCode`, `retryAttempt`, approved `destinationRef`, and `reasonCode`. If replay is needed, retain a **minimal event copy with defined retention**; never use full customer entities as default "evidence."

## 23. Streaming APIs, SSE, and WebSockets: response fields over time

Streams can emit data repeatedly over a single connection. Permissions can change after a stream opens: user assignments get revoked, tenant scopes change, or subjects request deletion/restriction.

### Common risks

- **Authorized at subscribe time**, yet authorization is never re-evaluated during later event emission.
- Streaming payloads send **full object state** on every update, repeating contacts/secrets.
- A WebSocket connection subscribes broadly across an entire tenant instead of needed records/cases.
- Stream errors print raw request bodies, event states, or last messages.
- Servers retain **buffers/replay history** longer than purpose and access policies allow.
- Clients store history in local storage or logs beyond intended retention.

### Design

1. **Authenticate connections** and authorize each topic/resource subscription by tenant/action.
2. **Per-event-type field contracts**; state deltas over full snapshots where sufficient.
3. **Revalidate on delivery** when permissions/labels may change, or use bounded revocable authorization leases.
4. **No replay beyond approved history windows** and govern offsets/cursors.
5. **Bounded buffers/backpressure** to avoid holding long raw state chains.
6. **Safe error channels** without embedding sensitive attributes.

**A stream returning 4 fields per event can still expose data if it emits unbounded events across many subjects.** Bound population, frequency, and per-event permissions.

## 24. Pagination, filtering, and sorting can also disclose data

Pagination bounds rows per request, yet does not by itself prevent enumeration or bulk disclosure.

### Aspects to evaluate

| Mechanism | Risk | Handling |
| --- | --- | --- |
| **`pageSize`/limit** | Caller requests huge counts | Bounded max, quotas, action-specific permissions. |
| **Cursor** | Cursor contains plaintext email/ID/SQL predicates | Opaque signed/encrypted cursors where appropriate, no plaintext PII. |
| **Filtering** | Filtering on hidden sensitive fields | Authorization for filter dimensions, inference review. |
| **Sorting** | Ordering by risk score reveals relative ranks | Allowlist sort keys per contract. |
| **`TotalCount`** | Can disclose existence/small groups | Scope-limited counts or suppress when needed. |
| **Page links** | URLs carry query tokens, emails, `subjectRef` | Keep secrets/PII out of links/logs. |
| **ETag/last-modified** | May leak private record changes in special cases | Scope and validate against authorized representations. |

### Cursor example

A cursor can be built from query state scoped to tenant/actor/permission and protected against tampering. **Never put raw `contactEmail` or arbitrary SQL text inside cursors**. When authorization changes, old cursors must not continue reading out-of-scope collections.

### Volume ceiling by purpose

Listing screens must not act as bulk exports via thousands of paged calls if policy forbids it. Require a **separate EXPORT action with approval/trace/copy lifecycle**, rather than relying solely on `pageSize`.

## 25. Error responses: do not leak fields when operations fail

Validation, authorization, serialization, backend timeouts, and batch failures can push **requests/records/cause chains** into error JSON or stack traces.

### Anti-pattern

~~~json
{
  "error": "ORDER_VALIDATION_FAILED",
  "receivedCustomerObject": {
    "contactPhone": "synthetic-phone",
    "internalRiskScore": 98,
    "paymentToken": "synthetic-test-token"
  },
  "databaseError": "invalid value near a sensitive column"
}
~~~

### Controlled error contract

~~~json
{
  "errorCode": "ORDER_OPERATION_REJECTED",
  "message": "Unable to complete the request.",
  "correlationRef": "corr-opaque-78"
}
~~~

If reporting invalid fields is required, return only **disclosable field paths** and `reasonCode`, never echoing raw input values. Do not distinguish "Tenant B's record exists but you lack access" from "record not found" in a way creating an enumeration oracle when the threat model demands hiding existence.

### HTTP statuses and response sizes

Error statuses, latency, item counts, or body sizes can leak information depending on context. You need not make every response identical, yet evaluate **account enumeration, resource existence, and sensitive-condition inference**.

### Audit differs from error bodies

Security audits can log **`actorRef`, `action`, `resourceRef`, `reasonCode`, and `policyDecisionRef`** to a restricted sink; callers receive minimal errors. Never move full audit records into response bodies just for debugging ease.

## 26. Batch endpoints: evaluate permissions per item and per field

A request may contain multiple `resourceRefs`; authorizing once for the batch and returning full items can leak an unauthorized item's data.

### Rule

~~~text
for each requestedRef:
    item = resolveWithinTrustedScope(requestedRef)
    if not resourceActionAllowed(actor, item):
        produce safe denial/absence according to API contract
        continue

    permittedFields = approvedFieldsFor(actor, item, purpose)
    output += projectExactly(item, permittedFields)

return boundedAuthorizedResults(output)
~~~

Never take the **union of field permissions** from one item and apply it across the batch. If a field is permitted on A's record yet restricted on B's, B's response must obey B's decision. Test batches with **multiple tenants, mixed labels, partial failures, and recent permission revocations**.

### Partial success must not leak via errors

207-like batch responses or per-item statuses can inadvertently reveal item existence, owners, or detailed reasons. Design error disclosure per policy; sometimes returning only succeeded/rejected counts with caller-authorized opaque references suffices.

## 27. Internal APIs and Backends-for-Frontend also need field minimization

Calling something an "internal service" does not authorize transferring full `CustomerProfile` objects. A mobile BFF may need a different subset than a web admin BFF; service-to-service calls have distinct scopes, logs, and caches.

### Examples

~~~text
WebOrderListBFF:
  allowed: orderRef, status, totalDisplay, updatedAt

ShippingService:
  allowed: shipmentRef, shipping address scope, contact relay

SupportCaseService:
  allowed: caseRef, assigned ticket fields, approved notes

AnalyticsAggregator:
  allowed: region bucket, counts, approved derived metrics

AIOrderStatusTool:
  allowed: order status, eta, high-level reason code
~~~

**Network position does not replace purpose.** A service with valid mTLS and tokens must still pass **action/field/tenant-specific authorization**. Never invoke "internal trust" to skip pre-send field checks.

### BFFs and mobile-specific responses

A BFF can optimize responses for screens, trimming fields and round trips. Yet if the BFF calls an internal API returning raw full entities and logs/caches the upstream response, **the internal path remains overexposed**. Where reasonable, design **narrow internal endpoints/queries** or field-scoped data access.

## 28. Caches, CDNs, and conditional requests: responses outlive requests

Response field minimization does not end when bytes leave the server. Cache layers can **retain or re-serve a representation** after permissions, data, or purposes have changed.

| Cache layer | Risk | Control |
| --- | --- | --- |
| **Browser HTTP cache** | PII persists on shared devices | `Cache-Control` per sensitivity, TTL, and device constraints. |
| **CDN/shared proxy** | User A's response cached and served to User B | Never shared-cache personalized responses without safe isolation design. |
| **API gateway cache** | Key omits auth/tenant/permission scope | Representation-aware keys or disable caching sensitive data. |
| **Application cache** | Admin DTO reused for customer | Separate cache keys by contract/audience/policy version. |
| **GraphQL/DataLoader cache** | Data leaks across requests/tenants | Request-scoped loaders or verified scope keys. |
| **Mobile offline storage** | Profiles/notes survive logout | Store only offline-needed fields, enforce lifetime and device controls. |
| **Message replay store** | Old events retain retired fields | Version-aware filtering, retention, and consumer policy. |

### Header guidance

Highly sensitive endpoints can use **`Cache-Control: no-store`** if aligned with purpose and client capabilities, yet a single header never guarantees absence of copies in app logs, mobile storage, misconfigured CDNs, or third parties. Where private caching is needed, govern **scope, keys, invalidation, TTL, and entitlement changes**.

### Cache invalidation by classification

When someone loses access to internal notes, **cache entries containing notes** must not keep being served merely because TTL hasn't expired. Policies may require **permission-aware validation, invalidation on privilege changes, and contract versioning**, not caching solely by `orderRef`. Corrections/deletions also require lifecycle propagation to cached responses.

## 29. Logging, tracing, and observability: avoid recording raw responses

Even a field-minimized response DTO can still hold PII valid for its recipient; do not print that entire response into logs with wider readership and different retention. **Logging response bodies** discloses data to observability.

### Surfaces to inventory

- HTTP request/response logging in **gateways, filters, interceptors, client SDKs, and service meshes**.
- Error reporting auto-capturing **payloads, breadcrumbs, local variables, screenshots, or session replays**.
- ORM debug logs printing **SQL bound values** queried even if output DTOs have few fields.
- APM/tracing capturing **GraphQL variables, gRPC metadata, URL params, or response attributes**.
- Test reports/CI snapshot tests storing synthetic or production-like JSON responses.
- Message retries, DLQs, and webhook delivery logs saving event bodies.
- Support tickets/chats containing response snippets pasted by on-call engineers.

### Better log event

~~~json
{
  "event": "api_response_completed",
  "routeTemplate": "/api/v1/orders",
  "responseContractRef": "ORDER_LIST_ITEM@3",
  "statusClass": "2XX",
  "recordCount": 20,
  "responseFieldCount": 4,
  "policyDecisionRef": "policy-decision-opaque-34",
  "elapsedMs": 38,
  "correlationRef": "corr-opaque-24"
}
~~~

**You do not need to log full response bodies** to verify an endpoint returned the right fields. If investigating a case requires specific content, inspect it at the source or an evidence store with **separate access/auditing**, rather than flipping DEBUG on to duplicate raw responses.

### Privacy tests for logging

Test with **synthetic contact/secret canaries** and inspect app logs, gateway logs, collector spools, SIEM, vendors, and error SDKs within permitted visibility. Never equate "dashboard masked the value" with "agent/vendor never received raw bytes."

## 30. Browsers, mobile, and SDKs: client receipt means a copy exists

Any field reaching a client can be stored in **browser memory, IndexedDB, localStorage, service-worker caches, mobile databases, crash reports, analytics SDKs, or screenshots**. Therefore never rely on CSS, hidden inputs, or unrendered components to protect data.

### Client output design criteria

| Scenario | Design |
| --- | --- |
| Listing page | Small summary DTO, no full entity. |
| Detail needing extra fields | Separately authorized endpoint per resource/purpose. |
| Mobile offline | Sync only strictly offline-needed subset with retention/access constraints. |
| Push notifications | Omit identity/contact/secrets from previews unless needed. |
| Browser analytics | Event name, route template, and counts; never full responses. |
| Crash/error SDKs | Scrub prior to ingest; never auto-attach response bodies. |
| Session logout/revocation | Address client-side cached sensitive representations and revalidation. |
| Screen sharing/screenshots | Do not treat server-side masking as replacing all UX/privacy controls. |

### "HTTPS encryption" is not enough

TLS protects transit; **recipients still receive plaintext and can create copies**. Selecting the right fields and recipients remains the core control.

## 31. Export endpoints, reports, and file downloads are separate responses

An API returning 4 JSON fields might have a CSV export path returning 40 columns from the same table. **Export is a distinct action from READ**, typically carrying higher volume/recipient/retention risks.

### Layers to inspect

| Export path | Risk | Control |
| --- | --- | --- |
| **CSV/Excel export** | `SELECT *` or dynamic column mapping | Approved export schema/field allowlist and volume caps. |
| **PDF report** | Hidden metadata, comments, attachments | Proper redaction and inspection of rendered + underlying content. |
| **Object download link** | Signed URL exposing raw file | Action-specific authorization, short-scoped links, recipient review. |
| **Database dump** | Exposes all tables/columns/rows and secrets | Never use as normal response; strict approval/backup controls. |
| **Async export job** | File persists in object store after request | Owner, TTL, access/region, copy registry. |
| **SaaS bulk export** | Data classification metadata may be lost | Recipient/contract/retention and evidence. |

### Architecturally safe export pattern

~~~text
Export request
  -> Authenticate + authorize EXPORT action
  -> Resolve approved export contract and recipient
  -> Project allowed columns and rows at source
  -> Validate output schema, count and classification
  -> Write to private temporary storage with owner/TTL
  -> Issue scoped download authorization
  -> Audit metadata and register copy lineage
  -> Dispose file according to approved lifecycle
~~~

**Do not grant export just because a user has READ**. Even with few fields, bulk download capability requires independent review. Furthermore, never put `contactEmail` or sensitive subject IDs into filenames, URL queries, or `Content-Disposition` headers.

## 32. Search and analytics responses: prevent inference via filters/aggregations

A search API may omit raw confidential fields while still letting callers **filter or count** on them to infer information.

### Example

A search endpoint returns counts of people matching specific transaction criteria. If a caller alters a filter and counts differ by 1, they can infer an individual's membership. Likewise, autocomplete on `customerEmail` or `contactPhone` can act as an **account-existence oracle**.

### Design

- Classify **filter fields and sort keys**, not only output fields.
- Control **row populations and query purposes** prior to aggregation.
- Apply **bucketing, suppression, limits, request budgets, or appropriate statistical disclosure techniques** where required; never assume a fixed threshold alone guarantees anonymity.
- Do not return **highlight snippets** containing raw support notes when search only needs title/status.
- Search indexes and embeddings are **derived copies** requiring classification/ACL/retention.
- Metadata like **`totalHits`, facets, and suggested values** can also carry sensitive information.

### Search results and previews

If search results serve only navigation, return **`recordRef`, approved title, category, and status**. Never auto-return raw document contents/highlights across all matches, especially in multi-user lists or vendor-accessible search.

## 33. AI tool responses and RAG: minimize data before the model

An AI assistant or agent may call APIs to check order status, summarize tickets, or look up documents. **Tool responses are also a data-sharing boundary**: payloads can flow onward to model providers, tracing, vector stores, and workflow memory.

### Unminimized tool example

~~~json
{
  "toolName": "getOrder",
  "result": {
    "orderRef": "order-opaque-12",
    "status": "DELIVERING",
    "customerEmail": "synthetic@example.invalid",
    "identityDocumentRef": "identity-doc-opaque-9",
    "internalRiskScore": 83,
    "supportHistory": ["synthetic confidential text"]
  }
}
~~~

### Purpose-aligned tool response

~~~json
{
  "toolName": "getOrderStatus",
  "result": {
    "orderRef": "order-opaque-12",
    "status": "DELIVERING",
    "eta": "2026-12-02T08:00:00Z"
  }
}
~~~

### Controls to enforce

1. **Tool authorization** checks the end-user principal and purpose, not solely the AI's service account.
2. **Task-specific tool APIs** restrict fields at the source; avoid generic `getFullCustomerProfile`.
3. **RAG retrieval** filters by label/ACL before selecting chunks; models are not responsible for enforcing permissions.
4. **Tool arguments/results** are classified, never sending raw text blindly to tracing/vendors.
5. **Structured output schemas** bound fields the model may return to clients; verify outputs rather than trusting models to strip PII.
6. **Conversation context** retains no raw data beyond approved scope and retention.
7. **Derived summaries** can repeat or infer sensitive data and must be classified by output content.

### Field minimization differs from prompt instructions

Telling a model "do not reveal personal data" does not replace **not passing unnecessary personal data to the model**. If a task needs only status, source projection must happen before prompt construction; this is a far more reliable exposure reduction.

## 34. Schema evolution and backward compatibility must protect responses

When source schemas change, **response contracts do not automatically widen**. The issue is not merely whether the API version stays compatible, but whether new fields are permitted for emission.

### Common changes

| Change | Risk | Response rule |
| --- | --- | --- |
| DB adds `identityNumber` | Mapper auto-adds to shared DTO | Preserve explicit allowlist; migration/review. |
| REST DTO adds `fraudScore` | Old clients may receive new data | Audience/field necessity approval before release. |
| GraphQL adds nested customer field | Clients can query unauthorized data | Resolver/schema policy + tests. |
| Protobuf adds new field number | Legacy consumers may observe unneeded data | Output contract version and recipient scope. |
| Event schema changes v1 → v2 | Subscribers receive new raw fields | Consumer contract/version migration. |
| Field renamed | Old-name policies fail to match | Stable field identities and alias mappings. |
| Field deprecated | Server continues emitting it | Removal plan with security/privacy validation. |
| New response format | CSV/gRPC lacks the same filter | Uniform contract enforcement per encoder. |

### Additive changes are not always "safe"

From an API compatibility view, adding an optional field is often considered non-breaking. From a privacy view, **adding sensitive data to a response creates a new disclosure** even if legacy clients ignore it. Assess **purpose, recipient, and field authorization** prior to release, not just schema validator compatibility.

### Contract tests

For each endpoint/audience/version, maintain a **serialized field allowlist snapshot** with synthetic fixtures. When a new field appears, CI requires the owner to confirm classification/necessity rather than blindly updating golden files to pass tests.

## 35. Policy-as-data: standardizing response minimization decisions

The YAML example below is a **governance and enforcement model**, not ready-to-use configuration for Spring Boot, GraphQL, gRPC, or brokers. Map rules to gateways, service authorization, DTO mappers, serializers, and message publishers with runtime tests.

~~~yaml
responseFieldMinimizationPolicy:
  policyId: API_MESSAGE_RESPONSE_MINIMIZATION
  version: "3.0"
  approvalState: APPROVED
  ownerRole: api_data_governance
  serviceOwnerRole: service_data_owner
  securityReviewerRole: application_security
  privacyReviewerRole: data_protection
  classificationRegistryRef: TRUSTED_FIELD_CLASSIFICATION
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
  consumerRegistryRef: APPROVED_API_MESSAGE_CONSUMERS

  sourceOfTrust:
    requireAuthenticatedPrincipal: true
    requireTrustedTenantAndObjectBinding: true
    ignoreClientClaimedClassificationForDowngrade: true
    disallowClientClaimedPurposeWithoutValidation: true
    requireVersionedSourceAndOutputContracts: true

  outputRules:
    defaultUnknownFieldAction: DENY
    fieldDecisionMode: INTERSECT_CONTRACT_NECESSITY_AUTHORIZATION
    requireExplicitFieldAllowlist: true
    requireNestedPathAllowlist: true
    allowlistInsteadOfBlacklist: true
    prohibitSerializationOfPersistenceEntities: true
    prohibitUnreviewedMapOrObjectDump: true
    prohibitSecretsInNormalResponses: true
    requireActionAndPurposeForSensitiveFields: true
    requireRecordAndFieldLevelAuthorization: true
    requireDataPrecisionReview: true
    requireResponseContractSchemaValidation: true
    requireSourceQueryProjectionWhenFeasible: true

  interfaces:
    rest:
      requireAudienceSpecificDtos: true
      prohibitRawEntityResponse: true
      enforceAllowedFieldsets: true
    graphql:
      requireObjectAndFieldResolverAuthorization: true
      requireQueryDepthAndComplexityBudgets: true
      prohibitUnsafeNestedTraversal: true
    grpc:
      requireVersionedProtoResponseContracts: true
      validateRequestedFieldMaskAgainstRights: true
    events:
      prohibitUnreviewedFullEntityPublication: true
      requireConsumerSpecificFieldContracts: true
      registerReplayAndDlqCopies: true
    webhooks:
      requireApprovedRecipientAndPurpose: true
      requireMinimalExternalEventSchemas: true
      prohibitRawErrorPayloadForwarding: true
    aiTools:
      requireEndUserScopedToolAuthorization: true
      prohibitFullCustomerProfileByDefault: true
      prohibitRawToolPayloadInTelemetry: true

  volumeAndInference:
    requireBoundedPageSizeAndBatchSize: true
    reviewSensitiveFilterAndSortFields: true
    requireBulkExportAuthorizationSeparateFromRead: true
    reviewSmallGroupAggregationAndRepeatedQueries: true
    limitNestedGraphDepthAndCardinality: true

  copiesAndTelemetry:
    classifyResponseBodiesAndDerivedCopies: true
    prohibitRawResponseBodyLogsByDefault: true
    requireUserAndContractScopedCacheRules: true
    requireRecipientAndRegionReview: true
    registerExportAndWebhookCopyLineage: true
    applyRetentionAndDeletionReconciliation: true

  releaseGate:
    requireApprovalForNewExposedField: true
    requireContractVersionAndOwner: true
    requireSerializedOutputAllowlistTests: true
    requireCrossTenantAndDeniedFieldTests: true
    requireErrorAndPartialResponseTests: true
    verifyRuntimeMapperSerializerAndSinks: true

  reviewTriggers:
    - new_field_or_nested_json_path
    - new_consumer_or_vendor_recipient
    - changed_purpose_or_owner_permission
    - new_export_stream_or_graphql_resolver
    - new_jackson_or_serialization_behavior
    - new_ai_tool_or_agent_workflow
    - schema_or_classifier_version_change
    - unauthorized_data_exposure_finding
    - changed_retention_or_deletion_decision
~~~

### Two key implementation notes

**`defaultUnknownFieldAction: DENY`** can be implemented via serialization contract allowlists or validation gates; it does not mean every request throws HTTP 500. Depending on the API, systems can **fail responses safely, omit unapproved fields, or block deployments**, provided behavior is predefined and never emits raw data. **`requireSourceQueryProjectionWhenFeasible`** acknowledges engine/API constraints without treating post-fetch mapper stripping as sufficient everywhere.

### Policy takes effect only with enforcement

A YAML stating `prohibitRawEntityResponse` does not stop a controller from returning `OrderEntity`. **Build-time linters/contract tests, role/field decisions, runtime serialization checks, and log/copy tests** are required; otherwise policy remains mere intent.

## 36. JSON manifest: a response contract with field-level evidence

Manifests should record **schema/version, owner, purpose, audience, allowed fields, source mappings, label provenance, and control decisions**. Never include raw customer data, bearer URLs, or tokens.

~~~json
{
  "contractRef": "ORDER_LIST_ITEM@3",
  "surfaceRef": "REST_GET_CUSTOMER_ORDERS",
  "method": "GET",
  "routeTemplate": "/api/v1/orders",
  "ownerRef": "commerce-order-data-owner",
  "approvedPurposeRef": "CUSTOMER_ORDER_OVERVIEW",
  "audienceRef": "AUTHENTICATED_ORDER_OWNER",
  "classificationVocabularyRef": "DATA_LABELS@2",
  "sourceSchemaVersionRef": "commerce-orders-schema@18",
  "contractVersion": 3,
  "fields": [
    {
      "fieldRef": "order.summary.orderRef",
      "jsonPath": "$.items[*].orderRef",
      "sourceFieldRef": "orders.order_ref",
      "categoryRef": "LINKABLE_IDENTIFIER",
      "sensitivity": "CONFIDENTIAL_IN_CONTEXT",
      "necessityDecisionRef": "necessity-opaque-11",
      "authorizationRef": "OWNER_SCOPED_READ"
    },
    {
      "fieldRef": "order.summary.status",
      "jsonPath": "$.items[*].status",
      "sourceFieldRef": "orders.status",
      "categoryRef": "ORDER_STATUS",
      "sensitivity": "INTERNAL",
      "necessityDecisionRef": "necessity-opaque-12"
    },
    {
      "fieldRef": "order.summary.totalDisplay",
      "jsonPath": "$.items[*].totalDisplay",
      "sourceFieldRef": "orders.total_display",
      "categoryRef": "ORDER_TOTAL",
      "sensitivity": "CONFIDENTIAL_IN_CONTEXT",
      "necessityDecisionRef": "necessity-opaque-13"
    },
    {
      "fieldRef": "order.summary.updatedAt",
      "jsonPath": "$.items[*].updatedAt",
      "sourceFieldRef": "orders.updated_at",
      "categoryRef": "OPERATIONAL_TIMESTAMP",
      "sensitivity": "INTERNAL",
      "necessityDecisionRef": "necessity-opaque-14"
    }
  ],
  "excludedCategoryRefs": [
    "CONTACT",
    "ID_DOCUMENT",
    "AUTH_SECRET",
    "INTERNAL_SUPPORT_NOTE"
  ],
  "policy": {
    "decisionRef": "response-policy-opaque-31",
    "policyRef": "API_MESSAGE_RESPONSE_MINIMIZATION@3.0",
    "fieldsetState": "APPROVED",
    "requireTrustedTenantCheck": true,
    "separateBulkExportAction": true,
    "clientFieldRequestCanOnlyNarrow": true
  },
  "lifecycle": {
    "cachePolicyRef": "PRIVATE_USER_SCOPED_CACHE",
    "telemetryPolicyRef": "METADATA_ONLY_API_EVENTS",
    "retentionPolicyRef": "API_RESPONSE_COPY_LIFECYCLE",
    "reviewEventRef": "schema-or-permission-change"
  }
}
~~~

### Manifests are not snapshots of live data

They describe **intended contracts**. Verify **actual serialized responses**, including nested fields, error responses, GraphQL resolvers, and async events. A field with a valid `sourceFieldRef` may still be **unnecessary for the recipient**; registry existence does not authorize emission.

### Response classification differs from source classification

A source table holding `RESTRICTED` data does not mean every API response must carry it. A verified output projection can have distinct handling, yet **the source, query plans authorized to read raw data, and backups keep their original labels**. Never use a narrow output's label to downgrade the database.

## 37. SQL catalog: tracking which fields are emitted to which consumers

The PostgreSQL example below is a **metadata catalog**, not self-enforcing permissions. It helps flag risky new outbound fields and separate **`READ_ORDER_SUMMARY`** from **`EXPORT_ORDER_DATA`**.

~~~sql
CREATE SCHEMA IF NOT EXISTS api_governance;

CREATE TABLE api_governance.response_contract (
    contract_ref          text PRIMARY KEY,
    surface_ref           text NOT NULL,
    contract_version      text NOT NULL,
    audience_ref          text NOT NULL,
    action_ref            text NOT NULL,
    purpose_ref           text NOT NULL,
    owner_ref             text NOT NULL,
    policy_ref            text NOT NULL,
    source_schema_ref     text NOT NULL,
    approval_state        text NOT NULL,
    last_verified_at      timestamptz
);

CREATE TABLE api_governance.contract_output_field (
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    field_ref             text NOT NULL,
    output_path_ref       text NOT NULL,
    source_field_ref      text NOT NULL,
    data_category_ref     text NOT NULL,
    sensitivity_ref       text NOT NULL,
    necessity_decision_ref text NOT NULL,
    authorization_rule_ref text,
    field_state           text NOT NULL,
    PRIMARY KEY (contract_ref, field_ref)
);

CREATE TABLE api_governance.response_consumer (
    consumer_ref          text NOT NULL,
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    recipient_ref         text NOT NULL,
    approved_purpose_ref  text NOT NULL,
    access_policy_ref     text NOT NULL,
    enabled_at            timestamptz,
    PRIMARY KEY (consumer_ref, contract_ref)
);

CREATE TABLE api_governance.output_copy_registry (
    copy_ref              text PRIMARY KEY,
    contract_ref          text NOT NULL
        REFERENCES api_governance.response_contract(contract_ref),
    recipient_ref         text NOT NULL,
    destination_ref       text NOT NULL,
    copy_kind             text NOT NULL,
    effective_label_ref   text NOT NULL,
    retention_policy_ref  text NOT NULL,
    disposition_state     text NOT NULL,
    verified_at           timestamptz
);
~~~

### Query to locate response contracts with unapproved fields

~~~sql
SELECT
    c.contract_ref,
    c.surface_ref,
    c.audience_ref,
    f.field_ref,
    f.output_path_ref,
    f.field_state
FROM api_governance.response_contract AS c
JOIN api_governance.contract_output_field AS f
  ON f.contract_ref = c.contract_ref
WHERE f.field_state <> 'APPROVED'
   OR c.approval_state <> 'APPROVED'
ORDER BY c.contract_ref, f.output_path_ref;

-- Export/response copies still lacking a verified state.
SELECT
    copy_ref,
    contract_ref,
    recipient_ref,
    destination_ref,
    disposition_state
FROM api_governance.output_copy_registry
WHERE verified_at IS NULL
   OR disposition_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL');
~~~

**A catalog does not auto-detect new Java fields** without schema/serialization extractors or CI reconciliation tests. Compare catalog allowlists against **OpenAPI/GraphQL schemas/proto descriptors and serialized payloads**, and test actual runtime permissions. Never conclude safety merely because SQL queries return zero rows.

## 38. Pseudocode: building responses from the intersection of contract and permissions

~~~text
function produceMinimalOrderResponse(request, authenticatedPrincipal):
    actor = trustedIdentity.authenticate(authenticatedPrincipal)
    resourceScope = trustedAuthorization.resolveOwnerTenantScope(actor)
    purpose = trustedWorkflow.resolveApprovedPurpose(
        actor, request.action, request.route
    )
    if purpose is null:
        return SAFE_DENIAL("PURPOSE_NOT_AUTHORIZED")

    resource = trustedOrderRegistry.resolveWithinScope(
        request.orderRef, resourceScope
    )
    if resource is null:
        return SAFE_NOT_FOUND_OR_DENIAL()

    if not trustedAuthorization.canPerform(
        actor, request.action, resource, purpose
    ):
        return SAFE_DENIAL("RESOURCE_NOT_AUTHORIZED")

    contract = trustedResponseContractRegistry.resolve(
        request.route, request.action, actor.consumerType,
        version = request.negotiatedContractVersion
    )
    if contract is null or not contract.isApproved:
        return SAFE_FAILURE("OUTPUT_CONTRACT_UNAVAILABLE")

    requested = validatedClientFieldSelection(request.fields)
    fieldClassification = trustedClassificationRegistry.resolve(
        contract.sourceFieldRefs, contract.sourceSchemaVersion
    )
    if fieldClassification.incompleteOrStale:
        return SAFE_FAILURE_OR_RESTRICT("CLASSIFICATION_UNVERIFIED")

    necessary = trustedNecessityRegistry.allowedFor(
        contract, purpose, resource.currentLifecycleState
    )
    authorizedFields = trustedFieldPolicy.allowedFor(
        actor, resource, purpose, fieldClassification
    )

    effectiveFields = intersect(
        contract.allowedFields,
        necessary,
        authorizedFields,
        requested.ifPresentElseContractDefault()
    )
    if requested.hasUnknownOrForbiddenPaths:
        return SAFE_FIELD_SELECTION_ERROR_WITHOUT_RAW_VALUES()

    if not effectiveFields.satisfyMandatoryContractRequirements:
        return SAFE_DENIAL("REQUIRED_FIELDS_NOT_AUTHORIZED")

    rows = trustedQueryService.fetchMinimalProjection(
        resource, effectiveFields, tenantScope = resourceScope,
        volumeBudget = contract.recordLimit
    )
    output = trustedMapper.buildExactContractDto(rows, effectiveFields)
    if not trustedOutputValidator.onlyContainsAllowedPaths(output, effectiveFields):
        trustedAlerting.raiseMetadataOnly("OUTPUT_FIELD_CONTRACT_VIOLATION")
        return SAFE_FAILURE("OUTPUT_VALIDATION_FAILED")

    response = trustedSerializer.serialize(output)
    trustedAudit.recordDecisionMetadataOnly(
        actor, contract.ref, resource.opaqueRef,
        effectiveFields.ref, result = "SCOPED_RESPONSE"
    )
    return responseWithApprovedCachePolicy(response, contract)
~~~

### Non-negotiable rules

**No raw input values in errors/logs.** If a client requests a disallowed field, never echo field/record values into validation errors. **No automatic permission union** across multiple records/consumers. **No output after failed validation.** If serialization occurs after output validation and custom serializers can add fields, **validate serialized keys at the final boundary** or ensure encoders are constrained by tested schemas.

### Query projection under authorization and performance criteria

Never construct SQL by concatenating client field strings directly. Map **stable approved field IDs** to parameterized query expressions with engine-specific validation. Even a query fetching few fields still needs **object authorization, row limits, tenant ownership, and result-set sensitivity checks**.

## 39. Pseudocode: emitting messages per consumer and version

~~~text
function publishOrderStatusChanged(sourceEvent):
    sourceRef = trustedEventSource.verifyOrigin(sourceEvent)
    consumers = trustedConsumerRegistry.approvedSubscribers("ORDER_STATUS_CHANGED")

    for consumer in consumers:
        contract = trustedEventContractRegistry.getApproved(
            eventType = "ORDER_STATUS_CHANGED",
            consumer = consumer,
            version = consumer.negotiatedContractVersion
        )
        if contract is null:
            markDeliveryRestricted(consumer, "CONTRACT_UNKNOWN")
            continue

        if not trustedPolicy.isPurposeAndRecipientAllowed(
            consumer, sourceRef, contract
        ):
            markDeliveryRestricted(consumer, "RECIPIENT_NOT_ALLOWED")
            continue

        eventProjection = trustedEventMapper.projectExactAllowedFields(
            sourceEvent,
            contract.fields,
            classification = trustedFieldRegistry.current()
        )
        if not trustedOutputValidator.valid(
            eventProjection, contract
        ):
            markDeliveryRestricted(consumer, "OUTPUT_SCHEMA_VIOLATION")
            continue

        trustedBrokerPublisher.publishToApprovedDestination(
            consumer.destinationRef,
            eventProjection,
            retention = contract.retentionRef
        )
        trustedCopyRegistry.registerOutboundEvent(
            consumer.ref, contract.ref, eventProjection.opaqueEventRef
        )
~~~

### Why not a single full-entity topic?

A broker topic can have consumers with differing **purposes, regions, permissions, and retention lifetimes**. When PII genuinely needs to be shared with an approved consumer, choose **audience-specific topics or authorized API retrieval** rather than broadcasting the same payload to every subscriber. Mind **retained messages/replay history**: removing a field in v2 does not remove v1 payloads sitting in queues/DLQs or provider backups.

## 40. Java unit test: asserting exact serialized field sets

Inspecting only DTO source code is insufficient. Serialize through the exact runtime `ObjectMapper`/encoder and **match the keyset against the allowlist**. For nested structures, validate the **path tree** and all collection elements, not just the root.

### JUnit 5 + Jackson for `OrderListItemResponse`

~~~java
package com.example.orders.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderListItemResponseTest {

    private final ObjectMapper mapper =
        new ObjectMapper().findAndRegisterModules();

    @Test
    void responseContainsOnlyApprovedFields() throws Exception {
        OrderListItemResponse response = new OrderListItemResponse(
            "order-opaque-42",
            "IN_TRANSIT",
            new BigDecimal("120.00"),
            Instant.parse("2026-11-30T09:00:00Z")
        );

        String serialized = mapper.writeValueAsString(response);
        JsonNode json = mapper.readTree(serialized);

        Set<String> actualFields = new HashSet<>();
        json.fieldNames().forEachRemaining(actualFields::add);

        assertEquals(
            Set.of("orderRef", "status", "totalDisplay", "updatedAt"),
            actualFields
        );

        assertFalse(json.has("contactPhone"));
        assertFalse(json.has("deliveryAddress"));
        assertFalse(json.has("identityDocumentRef"));
        assertFalse(json.has("paymentToken"));
        assertFalse(json.has("internalSupportNote"));
    }
}
~~~

**Test assumptions:** the record class from Section 11 and the Jackson Java Time module dependency are on the classpath. This does not claim the test has run in an actual project; match the test environment and `ObjectMapper` to runtime (modules, serializers, naming policies, mixins, filters). A passing root-level keyset test does not replace **authorization, nested output, cache, and transport tests**.

### Additional tests needed across DTOs/contracts

- **Exact key allowlist** per audience and API version.
- **Nested path allowlists** for customer/shipping/attachments and arrays.
- **Unauthorized principals** receive no higher-labeled fields.
- **Negative tenant/ownership** returns no out-of-scope records.
- **Errors/partial successes** print no raw input, entities, or credentials.
- **GraphQL aliases/fragments, gRPC field masks, event replays** cannot bypass controls.
- **Backward compatibility** does not retain retired sensitive fields.
- **Mapper/schema drift** when new fields are added to source does not alter outputs.

## 41. OpenAPI/JSON Schema: closed output contracts by audience

API specifications can document response schemas and drive clients/test fixtures. Excerpt of OpenAPI 3.1:

~~~yaml
openapi: 3.1.0
info:
  title: Order Overview API
  version: 3.0.0
paths:
  /api/v1/orders:
    get:
      operationId: listMyOrders
      responses:
        "200":
          description: Authorized minimal order list
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [items]
                properties:
                  items:
                    type: array
                    maxItems: 100
                    items:
                      $ref: "#/components/schemas/OrderListItem"
                  nextCursor:
                    type: [string, "null"]
components:
  schemas:
    OrderListItem:
      type: object
      additionalProperties: false
      required: [orderRef, status, totalDisplay, updatedAt]
      properties:
        orderRef:
          type: string
        status:
          type: string
        totalDisplay:
          type: number
        updatedAt:
          type: string
          format: date-time
~~~

**`additionalProperties: false`** expresses closed-contract intent, yet **an OpenAPI file does not stop actual serializers from emitting extra fields**. Use appropriate validators/tests rather than assuming a spec file guarantees enforcement. Moreover, **`maxItems`** in a response schema does not replace server-side pagination limits or authorization.

### Backward compatibility considerations

If v1 clients need an old field, evaluate whether they can **retire/migrate**. Keeping legacy endpoints returning raw customer profiles indefinitely perpetuates exposure. Use **versioned contracts, expiry/deprecation plans, and consumer inventories**; sensitive fields should not stay merely because "some client might be using them."

### Contracts for other surfaces

- **GraphQL schemas** need field-level resolver policies and query complexity controls.
- **Protobuf descriptors** need field identity, version/compatibility, and output-mask enforcement.
- **AsyncAPI/event schemas** need audience/topic/retention and consumer approvals.
- **Webhook contracts** must define exact recipient/purpose and payload projection.
- **AI tool schemas** must bound input/output fields rather than relying on natural-language model instructions.

## 42. End-to-end testing matrix for Minimize response fields

| Scenario | Expected result |
| --- | --- |
| GET order list by valid owner | Only approved summary fields, proper tenant, bounded records. |
| GET order list by user in another tenant | Zero out-of-scope record data returned. |
| Entity adds `identityDocumentRef` | Serialized DTO/order list does not auto-expose new field. |
| DTO adds unreviewed field automatically | Contract test FAILS; release gate demands review. |
| Client requests `fields=paymentToken` | Field request safely denied/ignored; token never leaked. |
| Client requests nested `fields=customer.*` | No child fields outside nested allowlist returned. |
| Client uses alias/case variation | Normalization cannot bypass policy. |
| Endpoint uses `SELECT *` with small DTO | Review identifies source overfetching; optimize projection. |
| ORM lazy association holds customer profile | Sensitive graph not serialized/loaded via response path. |
| Unauthorized record even with status-only field | Still denied by object/tenant authorization. |
| Batch has orders A and B with differing rights | Evaluated per item; no leakage of B's fields/metadata. |
| Employee role has support ticket access | Assigned cases only, fields matching purpose. |
| Employee lacks permission for `riskScore` | Field omitted/denied despite order view access. |
| Missing vs redacted contact phone | Null/shape never discloses state outside policy. |
| Order list `pageSize=1,000,000` | Server caps or rejects per approved volume budget. |
| Enumerate sequential cursors | Cannot bypass owner/tenant or bulk export policy. |
| Sort/search on restricted field | Filter/sort fields checked; no inference oracle created. |
| GraphQL requests nested `customer.identityDocumentRef` | Field resolver/access policy denies. |
| GraphQL aliases/fragments and deep query | Cannot bypass auth or query complexity budget. |
| GraphQL subscription after permission revocation | Stops emitting protected events after policy transition. |
| gRPC response `FieldMask` requests secret field | Requested mask cannot exceed contract/field auth. |
| Protobuf v2 adds sensitive field | Legacy v1 recipients do not auto-receive raw field. |
| Kafka event `ORDER_STATUS_CHANGED` | Payload holds only event metadata and approved status fields. |
| Unapproved new broker subscriber | Cannot receive out-of-scope topic/payload. |
| Status-only partner webhook | Zero email/address/payment/identity fields. |
| Webhook retry/DLQ | No raw full-entity copy created; TTL and lineage enforced. |
| SSE/WebSocket emits change event | Minimal event schema, subscription/permission rechecked. |
| Error 400 validation with raw request | Response has only safe `errorCode`/`correlationRef`. |
| Error 500 upstream containing response body | Raw payload excluded from caller response/vendor logs. |
| CDN cache holds admin representation | Never served to customer due to cache key/scope. |
| Principal loses access post cache fill | Cache invalidation/re-evaluation stops serving old fields. |
| Browser offline mode | Approved fields only, with lifetime and controls. |
| CSV export from order list | Separate export contract; never defaults to `SELECT *`. |
| PDF report with hidden metadata | No out-of-contract fields in underlying file. |
| AI order-status tool | Order status/ETA only, no full customer profile. |
| RAG retrieval with another tenant's document | ACL/field policy blocks prior to model input. |
| Source has support note PII in free text | Raw note never emitted through summary contract. |
| Metric/span attribute has email or phone | Field stripped from telemetry; never becomes log copy. |
| Schema changes with stale contract registry | High-risk response never auto-opens new field. |
| Classification registry unavailable | Never fails open for high-risk fields. |
| Purpose/recipient changes | Re-authorize and pick matching contract. |
| Subject correction/deletion post cache/event | Lifecycle review, suppression/reconciliation where appropriate. |
| Raw event from old version replayed | Consumer version/policy/replay gate blocks retired raw fields. |
| External vendor requests bulk customer export | READ does not grant EXPORT; requires separate approval. |
| Synthetic secret canary in response logging | Absent from gateway/collector/vendor sinks. |

### Three verification layers

**Unit:** mappers, field contracts, classification lookups, auth predicates, missing/unknown field handling. **Integration:** JPA/SQL projections, Jackson, GraphQL resolvers, gRPC serializers, brokers, webhooks, caches, and API gateways. **End-to-end:** synthetic data across real consumer paths, negative cross-tenant/field tests, inspecting payloads and observable copies.

### Why body snapshot tests alone are insufficient

A test returning the right 4 JSON keys does not prove **the user was authorized for the record, SQL skipped raw secrets, error bodies do not leak, vendor logs lack responses, or caches are unshared**. Reports must state **verified scope and limitations**, never claiming the whole system is safe from one passing test.

## 43. Metrics, monitoring, and response overexposure alerts

| Metric | Meaning | Investigation direction |
| --- | --- | --- |
| **Contract coverage** | Ratio of API/event surfaces with owner, purpose, schema | Legacy endpoints lacking contracts. |
| **Field necessity coverage** | Output fields with documented justification | Excess fields or unclear purpose. |
| **Unknown output field violations** | Serialized keys outside allowlist | DTO/mapper/serializer drift. |
| **Source vs output field ratio** | Queries fetching more columns than returned | Overfetching and ORM graph loads. |
| **Sensitive field exposures by purpose** | Which audiences/actions emit sensitive fields | Overbroad recipient rights. |
| **Denied field request rate** | Clients requesting unauthorized fields | Misuse, deprecated clients, or probing. |
| **Cross-tenant negative test pass** | Policy returns zero other-tenant records | Authorization regression. |
| **Export volume by category** | Row/field scope during bulk export | Unusual disclosure and approval bypass. |
| **Webhook payload contract violations** | New fields or unexpected nested data | Serializer/version drift. |
| **Message subscriber scope drift** | New consumers/expanded topic access | Missing purpose/recipient review. |
| **Cache representation mismatch** | Serving field sets to wrong principals | Shared cache contamination. |
| **Excessive response bytes/record count** | Signals of oversized responses | Full entities or overly broad batches. |
| **Error response sensitive findings** | Validation/errors emitting raw PII | Exception mapping or gateway bypass. |
| **Response body telemetry leakage** | Logs/APM/vendored copies with raw payloads | HTTP body logging/SDK settings. |
| **AI tool response excess fields** | Models receiving unneeded fields | Generic tool APIs/overbroad retrieval. |
| **Stale contract and classification versions** | New producer on old policy | Migration/release gates. |
| **Revoked-access cache hits** | Cached sensitive views still served | Stale invalidation/policy. |
| **Derived copy disposition backlog** | Out-of-purpose exports/replays/offline copies | Retention/deletion workflows. |

### Measure without creating new sensitive data

Monitoring should count by **`contractRef`, `serviceRef`, `eventType`, `dataCategory`, `action`, `decisionCode`, `errorClass`, and `timeWindow`**; never attach email, phone, or `customerRef` as metric labels. To investigate specific records, use an **`opaque evidenceRef`** with case-scoped permissions rather than plaintext in dashboards.

### Shallow KPIs

"Responses 50% smaller in bytes" does not prove sensitive fields are gone: a 32-character secret can still leak. "100% endpoints documented" does not prove runtime returns only published schemas. Measure **exact fieldsets, authorization correctness, real data paths, and leak regressions**.

## 44. Runbook when APIs/messages emit excess data

When a response contains out-of-scope fields, treat it as a **data disclosure incident**, not merely deleting a field from a DTO and closing the ticket.

### Procedure

1. **Confirm:** endpoint/event/contract version, field/category, consumer, sample timestamp, and confidence level; never paste raw PII/secrets into tickets.
2. **Contain source:** temporarily restrict the field/endpoint/export or subscriber as needed; fix mappers/serializers/queries and stop caches from serving stale entries.
3. **Determine start/end timestamps:** deployed versions, migrations, SDK/contract changes, and potentially affected recipients.
4. **Discover copies:** browser/mobile caches, CDNs, gateways, app logs, APM/vendors, Kafka/DLQs, webhook retries, exports/BI, SaaS, and offline devices.
5. **Assess actual exposure:** who had rights, what access/download/replay logs show, which regions/partners; distinguish **potential exposure** from **confirmed read/export**.
6. **Secret response:** if usable tokens/credentials leaked, coordinate with owners to evaluate revoke/rotate; code fixes alone do not invalidate secrets.
7. **Reclassify affected outputs:** protect copies per actual data category, owner/purpose/retention, and valid holds.
8. **Remediate:** invalidate caches, cap exports, require partners/vendors to handle copies per contract, and address logs/queues/backups where appropriate.
9. **Verify:** serialized output keys, cross-tenant/access tests, cache behavior, message replay, vendor routing, and incident timeline.
10. **Prevent recurrence:** contract gates, API schema version reviews, field necessity evidence, CI tests, alerts, and assigned owners/action items.

### Never claim all copies deleted without evidence

Revoking a presigned link or purging a response cache **does not erase files already downloaded by vendors/clients**. Statuses should distinguish **`SOURCE_FIXED`, `CACHE_INVALIDATED`, `PARTNER_NOTIFIED`, `COPY_PENDING_DISPOSITION`, `PROVIDER_ATTESTED`** and unverified scopes.

### Incident audits must still be minimized

For investigations, audits can store **`fieldRef`, `contractRef`, `policyDecisionRef`, `recipientRef`, affected count/time window, and evidence references**, without duplicating raw contact records. If preserving evidence under a valid hold, isolate a narrowly permissioned/retained evidence store from general debug logs.

## 45. Case study: response fields exceeding needs on a delivery platform

An e-commerce platform runs Spring Boot with REST APIs, GraphQL, internal gRPC, and Kafka/Webhooks to communicate with partners. Data lives in multi-tenant PostgreSQL.

### Architecture and data

~~~text
Database:
  orders:
    tenantRef, orderRef, customerRef, status, totalAmount,
    deliveryAddress, contactPhone, updatedAt, internalRiskScore,
    internalSupportNote, identityDocumentRef

  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    savedAddress, preferences, identityVerificationStatus

  payment:
    orderRef, paymentState, paymentProviderRef,
    paymentToken, retrySecret

  support_ticket:
    ticketRef, orderRef, assignedAgentRef, message,
    attachmentRefs, internalNotes

Applications:
  web and mobile BFF: list order cards, view shipment status
  shipping-service: create shipment for approved carrier
  support portal: agent handles assigned tickets
  analytics pipeline: counts and delivery latency by region
  AI assistant: tool getOrder to answer "where is my order?"
  merchant webhook: notify order status changes

Existing implementation:
  Spring MVC returns OrderEntity from GET /orders/{orderRef}
  list endpoint returns List<OrderEntity> with nested customer
  JPA repository uses SELECT entire entity for all use cases
  GraphQL Order type exposes customer.contactEmail and internalRiskScore
  GraphQL resolver checks authentication at root only
  gRPC GetOrder returns an OrderFullResponse shared by all services
  Kafka publishes whole OrderEntity on ORDER_UPDATED
  webhook forwards the same Kafka payload to merchants
  AI tool getOrder receives full customer and payment objects

Permissions:
  tenantRef is accepted from a caller-supplied HTTP header
  one support role has broad orders table SELECT
  every authenticated user can query GraphQL order by orderRef
  merchant can receive events for its own orders only by contract
  mobile app stores last 100 API responses offline

Caching and logs:
  CDN cache key contains only URL path
  response body logging is enabled at API gateway
  collector forwards sampled errors to observability SaaS
  async export job stores CSV for 180 days by default
  Kafka event and webhook replay history are retained separately

Recent changes:
  orders.identityDocumentRef newly added to OrderEntity
  a new serializer auto-includes all non-null getters
  support notes sometimes contain sensitive free text
  one customer has approved contact-data correction/deletion
  a support agent loses access to a ticket during a live session
  merchant API client asks fields=* for convenience
  the team wants a single generic DTO for REST, GraphQL and Kafka

Observed:
  web list needs only orderRef, status, totalDisplay and updatedAt
  carrier requires address and contact relay for an active shipment
  BI only needs daily counts and delay rates by region bucket
  AI only needs orderRef, shipping state and ETA
  actual JSON response includes identityDocumentRef and internalRiskScore
  a user from tenant A can guess tenant B's orderRef and see status

Proposed quick fix:
  hide sensitive fields in the frontend
  add @JsonIgnore to paymentToken
  keep one response entity for all endpoints and brokers
  encrypt network traffic with TLS
  wait until mobile apps update before removing any fields
~~~

### Practical tasks

1. **Data map:** list sources, data categories, field classifications, approved consumers, copies, and recipients.
2. **Necessity matrix:** pick exact output fields for web list, owner detail, carrier, support, BI, AI tool, and merchant webhook.
3. **Root cause:** explain why frontend hiding and TLS do not fix excessive data exposure.
4. **Authorization:** fix tenant ownership, per-resource/action, and field-level policies; handle caller-supplied `tenantRef`.
5. **REST:** design allowlisted DTOs, query projections, and minimal error contracts.
6. **GraphQL:** check resolver authorization, selection sets, aliases, nested fields, and query depth.
7. **gRPC:** separate response contracts and explain how to apply `FieldMask` if requested by clients.
8. **Kafka/webhook:** design status event payloads, subscriber approvals, replays, and DLQs.
9. **Caching:** fix CDN cache keys, user/tenant scopes, permission changes, and offline mobile copies.
10. **AI:** design tool responses holding only fields needed to answer order status, omitting profiles/payments.
11. **Exports:** distinguish READ from EXPORT permissions; inspect CSV fields/volume/retention.
12. **Schema drift:** build release gates when `OrderEntity` adds `identityDocumentRef` or serializers change.
13. **Correction/deletion:** assess data emitted across caches, webhooks, logs, and exports.
14. **Tests/metrics:** prove Tenant B does not leak, forbidden fields do not emit, and runtime does not log raw responses.
15. **Evidence:** distinguish configured/policy state from effective enforcement and unverifiable copies.

## 46. Reference solution for the scenario

### Step 1 – Select contracts by purpose and recipient

| Consumer | Proposed contract | Field scope |
| --- | --- | --- |
| **Web order list** | `ORDER_LIST_ITEM@3` | `orderRef`, `status`, `totalDisplay`, `updatedAt`. |
| **Owner order detail** | `OWNER_ORDER_DETAIL@2` | Approved order items, totals, shipment summary, limited address if needed. |
| **Carrier** | `CARRIER_SHIPMENT_INSTRUCTION@4` | `shipmentRef`, strictly needed address fields, contact relay, and time window. |
| **Support assigned case** | `SUPPORT_CASE_SUMMARY@3` | `ticketRef`, approved message excerpt, status, relevant `orderRef`; sensitive details per case. |
| **BI** | `DELIVERY_REGION_METRICS@2` | `regionBucket`, `dayBucket`, `orderCount`, delay metrics; small-group review. |
| **AI tool** | `ORDER_STATUS_TOOL@2` | `orderRef`, `status`, ETA, high-level `reasonCode`. |
| **Merchant webhook** | `MERCHANT_ORDER_STATUS_CHANGED@2` | `eventId`, `merchantOrderRef`, `eventType`, `status`, `occurredAt`. |

These contracts may read from the same source, **but never take the union of all fields** and hand it to every consumer. A partner receiving an address for delivery is not automatically permitted to read `paymentToken` or `identityDocumentRef`. If contact relay meets the need, omit raw `contactPhone`.

### Step 2 – Block cross-tenant leakage first

Rely strictly on **trusted principal → authorized tenant/record scope**; never trust self-asserted `tenantRef` headers. APIs fetch resources within scope, check ownership/assignment and action, and only then select fields. In GraphQL, resolvers for `order` and nested `customer` must enforce the same rules. Test that User A guessing `orderRef` B **receives no status**, even though status is a single field.

### Step 3 – Replace entity responses with DTO projections

Separate **`OrderEntity`** from **`OrderListItemResponse`**, **`OrderDetailResponse`**, and other contracts. Queries select exact columns needed per use case; avoid `SELECT *` or auto-serialization. When `identityDocumentRef` is added to the entity, **no path auto-exposes it** to approved DTOs; CI exact-keyset tests block schema drift.

### Step 4 – Separate internal APIs, GraphQL, gRPC, and messages

GraphQL field resolvers check permissions per field, nested object, and resource; client selection sets can only **narrow**, never expand access. gRPC defines **`OrderStatusResponse`** instead of sharing `OrderFullResponse`; if supporting field masks, the server intersects them with the allowlist. Kafka emits **`ORDER_STATUS_CHANGED`** with minimal event fields, never full entities; merchant webhooks map merchant-scoped authorized events. DLQs/replays still enforce retention and versioning rules.

### Step 5 – Protect caches and logging

Disable or isolate shared CDN caching for personalized responses per sensitivity; apply **principal/tenant/contract cache keys/policies** and revalidate on permission changes. Disable raw response-body logging at gateways, SDKs, and APM; log only `contractRef`, status, `recordCount`, `fieldCount`, and `correlationRef`. Mobile offline storage retains only strictly needed subsets with proper lifecycle/permissions.

### Step 6 – Minimize data for BI, exports, and AI

BI receives only **aggregated metrics by region/day bucket** reviewed for inference; never full customer/order joins without purpose. CSV exports are a **separate action** with projections, row limits, recipient/retention controls, and private temporary storage. The AI tool `getOrderStatus` receives only status/ETA; retrieval/access checks execute before the model rather than relying on "do not disclose PII" prompts.

### Step 7 – Remediate already-exposed data

Discovering that live JSON included `identityDocumentRef` and `riskScore`: tighten endpoint/response contracts, assess exposure duration, and trace **copies across CDNs, mobile, gateway logs, vendors, CSVs, Kafka replays, webhooks, and QA artifacts**. For corrections/deletions, update sources by record class/purpose and **copy lifecycles**; never claim all copies are deleted merely because a field vanished in API v3. If usable secrets leaked, coordinate with credential owners to evaluate revoke/rotate.

### Step 8 – Verify results

Build **synthetic test fixtures** containing `contactPhone`, `documentRef`, `paymentToken`, `internalRiskScore`, and `supportNote`; verify response fieldsets per consumer and version. Test root/nested/batch auth, gRPC masks, GraphQL aliases, webhook payloads/replays, cross-tenant caches, exporters, AI tools, and log sinks. Inspect **actual serialized bytes** and DB source projections, not merely DTO code during reviews.

### Step 9 – Reviewable evidence

Store **contract manifests, field necessity decisions, classification refs, authorized query projections, OpenAPI/GraphQL/proto/event schemas, serialized keyset tests, runtime auth checks, copy lineage/retention, and remediation statuses**. Do not mark complete while a vendor is still processing old exports; explicitly note unverified scopes.

## 47. Common anti-patterns and misconceptions

| Anti-pattern | Why flawed or dangerous | Improvement |
| --- | --- | --- |
| "Frontend hid the field" | Browser already received and can cache/log it | Omit at server. |
| Return JPA entity straight from controller | New fields and nested graphs auto-emit | Dedicated DTO + explicit projection. |
| One generic DTO for all audiences | Field union exceeds any consumer's necessity | Purpose/recipient-specific contracts. |
| Open default JSON serializer | Unknown getters/fields auto-emit | Exact field allowlist tests. |
| Rely only on `@JsonIgnore` on a few fields | Misses other DTOs, serializers, exports | Allowlist contracts and multi-boundary enforcement. |
| Client `fields=*` as full authority | Field selection is not authorization | `Requested ∩ contract ∩ policy`. |
| Narrow query lacking tenant filter | Leaks other tenants' records | Object/tenant authorization before field mapping. |
| RBAC alone without field policy | Role viewing order does not need `riskScore` | Purpose/action/field-level decisions. |
| Rely on client-sent tenant headers | Users can spoof them | Trusted authenticated tenant context. |
| GraphQL selection set protects PII | Clients can query sensitive fields | Field resolver authorization. |
| Root GraphQL query auth suffices | Nested resolvers have distinct scopes | Object + nested field checks. |
| Compact gRPC wire format means minimal | Messages can still carry full entities | Narrow response proto + field mask validation. |
| Convert `FieldMask` straight to SQL | Clients select unauthorized fields | Approved stable field IDs and query mapping. |
| Internal Kafka topic emits full records | Subscribers have different purposes/rights | Minimal event contracts per consumer boundary. |
| Replaying old event versions is safe | Retired raw fields persist in history | Version-aware replay gates and retention. |
| Signed webhooks can send any field | Signatures do not replace recipient/purpose necessity | Approved payloads, scoped recipients, and TTL. |
| SSE sends whole entity per state change | Amplifies duplication and risk | Delta/minimal events, revalidate subscriptions. |
| 500 error prints full request/response | Payloads/secrets reach clients/logs | Safe `errorCode` and metadata. |
| Return `null` for unauthorized fields | Leaks existence/state; semantic ambiguity | Omit or safe response contract per threat model. |
| Omit phone but leave unguarded download URL | Link acts as capability to read data | Field/access/expiry review for locators. |
| Shortening bytes is sufficient | Tiny fields can be highly sensitive | Semantic risk + category review. |
| Bounded page size prevents bulk export | Callers can paginate the whole dataset | Action/volume policies, quotas, and approvals. |
| Filtering on `RESTRICTED` fields is harmless | Can infer existence/sensitive categories | Query inference and allowed filter policies. |
| Cache keyed solely by URL | User/tenant/permission views mix | User/contract-scoped caching or `no-store`. |
| Enabling HTTPS equals data minimization | Recipients still receive plaintext | Field projections/recipient controls. |
| BFF hides raw data behind internal API | Internal services/logs still receive full entity | Narrow internal API/query contracts. |
| CSV exports reuse `SELECT *` | Leaks new fields, bulk downloads | Dedicated export schemas and action rights. |
| AI receives profile, told not to mention PII | Data left source and reached model | Tool response minimization before prompts. |
| Clean JSON body, PII in headers | Data remains in URIs, filenames, metadata | Inspect full response representation. |
| Test only status 200 | Errors, batches, caches, streams still leak | E2E negative matrix. |
| API docs show schema so runtime matches | Serializer/mapper drift | Serialized payload/schema gates. |
| API-compatible new fields auto-released | New privacy disclosure despite compatibility | Necessity/field review before release. |
| Removing response field deletes all copies | CDNs, apps, vendors, logs, DLQs remain | Copy lineage and disposition evidence. |
| READ access grants EXPORT | Exports differ in volume/recipients | Separate actions + approvals. |
| Incident closed just by fixing DTO | Already-emitted copies remain | Containment/copy discovery/IR workflow. |

## 48. Self-assessment checklist and learning outcomes

- Can I explain how **Minimize response fields** differs from frontend field hiding?
- Do I treat responses as **data disclosures** to principals and copies/caches?
- Do I identify **consumer, action, purpose, resource, tenant, and contract version** before picking fields?
- Do I maintain a **field necessity matrix per use case/recipient** instead of returning field unions?
- Do I know each field's **category, sensitivity, linkability, and field-specific restrictions**?
- Do I distinguish **object-level authorization** from **field-level authorization**?
- Do I avoid assuming a role authorized to read a record can read all its fields?
- Do I distrust client-asserted `tenantRef`, purpose, or classification?
- Do I prioritize **omission/projection** over fetching raw and hiding in browsers/DTOs where possible?
- Do I understand the distinct limits of **masking, tokenization, aggregation, and encryption**?
- Do I distinguish **null, missing, redacted, and unauthorized** per contract and threat model?
- Do I avoid `SELECT *` in APIs/ETL/exports where it risks schema drift?
- Do I use **dedicated response DTOs/records and explicit mapping**, avoiding raw JPA entities?
- Do I check **nested objects, arrays, serializer getters, and custom JSON encoders**?
- Have I examined response data in **headers, URLs, filenames, attachments, and errors**, beyond JSON bodies?
- Are new persistence fields **blocked by default from outputs** until reviewed?
- Do I keep **OpenAPI/JSON Schema/protobuf/event schemas** aligned with actual outputs?
- Are GraphQL selection sets **authorized down to every resolver/field**?
- Do GraphQL aliases, fragments, depth, and nested traversals have negative tests?
- Do gRPC/Protobuf responses use **minimal messages**, preventing requested `FieldMask`s from widening access?
- Do events/webhooks use **schemas with only consumer-needed fields**, never full entities?
- Do topic subscribers and webhook recipients have **purpose/field/region scopes**?
- Do retries/DLQs/replay histories enforce **labels, retention, owners, and version filtering**?
- Do SSE/WebSocket streams enforce **per-event field contracts, current permissions, and replay limits**?
- Do batch responses enforce **per-item resource/field checks**?
- Does pagination enforce **row limits, cursor protection, export thresholds, and request budgets**?
- Have filters/sorts/`totalCount`/highlights been evaluated for **inference**?
- Have query results/aggregates been assessed for **linkability and small-group disclosure**?
- Do caches/CDNs use exact **principal/tenant/contract/permission-scoped keys** or `no-store`?
- Does mobile/browser offline storage retain **only needed fields with lifecycles**?
- Do logs/metrics/APM/error trackers avoid auto-capturing **raw response bodies or secrets**?
- Do AI tools receive **only fields needed for the end user's task**, never full profiles?
- Do RAG retrievals/tool responses enforce **ACLs/field policies** before model input?
- Is bulk export a **separate action with schema, volume, recipient, TTL, and audit**?
- Do schema/contract version changes trigger **new-field reviews and CI tests**?
- Do I verify **actual serialized payloads**, not just Java DTO sources?
- Do tests cover **unauthorized field requests, cross-tenant, errors, batches, caches, GraphQL, gRPC, and message replays**?
- Do tests use **synthetic PII/secret canaries**, keeping real production data out of test suites?
- Do metrics track **fieldset violations, overfetching, sensitive disclosures, unauthorized exports, cache drift, and copies**?
- When excess data is emitted, do I know how to **contain, discover copies, assess exposure, remediate, and verify**?
- Do I understand API fixes **do not erase CDN/vendor/DLQ/mobile copies** emitted earlier?
- Do I keep **contract manifests, field necessity decisions, authorization rules, and audit metadata** as evidence?
- Can I explain why a field **may exist in the database while being barred from current API responses**?
- Can I prove each API/message emits **the right fields, right records, right recipients, right purpose, right time, and right lifecycle**?

### Minimum implementation dossier

1. **Field classification and necessity matrix** per consumer/action/purpose.
2. **Versioned response contracts and source query projections** across REST, GraphQL, gRPC, events/webhooks, exports, and AI tools.
3. **Runtime authorization and serializer tests** covering forbidden-field/cross-tenant cases and cache/log checks.
4. **Lifecycle/copy inventory and incident runbook** covering caches, mobile, exports, DLQs, vendors, and retention.

Without (1), unnecessary fields are hard to spot. Without (2), DTOs or serializers easily leak new fields. Without (3), documented policies fail to prove effective enforcement. Without (4), already-emitted data persists and risks misuse even after the endpoint is fixed.

**Expected learning outcome:** learners can design **Minimize response fields** for APIs and messaging systems grounded in data classification, purpose, and real record/field/tenant authorization; determine field necessity per recipient; build explicit DTOs and narrow SQL/JPA projections; constrain outputs across REST/GraphQL/gRPC, events, webhooks, streaming, and AI tools; govern errors, filters, pagination, exports, caches, logs, and schema evolution; and use **policy YAML, manifest JSON, SQL catalogs, Java tests, OpenAPI, pseudocode, test matrices, metrics, and case studies** to prove data is returned only for **the right fields, right records, right recipients, right purpose, and a verifiable lifecycle**.
