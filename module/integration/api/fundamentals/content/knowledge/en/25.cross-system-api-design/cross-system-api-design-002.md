# Translation Layer Between External Contracts and Internal Business Models

## 1. When Two Systems Both Talk About "Orders" Without Speaking the Same Language

An e-commerce platform exposes an API for ERP partners to create orders. The external HTTP contract accepts:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-order-000017

{
  "externalOrderId": "000017",
  "customerId": "CUST-009",
  "items": [
    {"sku": "SKU-12", "quantity": 2, "unitPriceMinor": 125000}
  ],
  "currency": "VND",
  "requestedDeliveryDate": "2026-12-02"
}
```

Internally, the Order Domain might use:

```text
PlaceOrder(
  tenant: TenantId,
  externalReference: ExternalOrderReference,
  buyer: CustomerIdentity,
  lines: List<OrderLine(Sku, PositiveQuantity, Money)>,
  delivery: LocalDeliveryDate,
  operationId: IdempotencyIdentity
)
```

The two data shapes look similar, yet cannot be used interchangeably:

- `externalOrderId` is a **partner-issued identifier**, preserving leading zeros; internal `OrderId` is an identifier issued by our system.
- `unitPriceMinor` is an **amount in the currency's smallest unit**; the domain needs a `Money` type with currency and proper rounding/precision rules.
- `customerId` may be a **customer code in the partner's system**, not an internal primary key; identity resolution must occur within the correct tenant.
- `requestedDeliveryDate` is purely a **local date**, which must not be arbitrarily converted into a midnight UTC timestamp.
- The caller sending `quantity=2` is a request; the domain still must verify valid merchandise, customer status, ordering permissions, and inventory policies.
- `Idempotency-Key` identifies an **execution attempt of an intent**, not an arbitrary attribute of the Order Aggregate.

If the controller converts JSON directly into a database entity or passes the DTO through every layer, changes to the integration contract can alter the business core. Conversely, a domain refactor can inadvertently change the JSON, error codes, or statuses received externally.

The solution is an **intentional translation layer at the boundary** between the communication contract and the business model. This lesson belongs to the **Designing APIs at Multi-System Boundaries** chapter of the `INTEGRATION_API_FUNDAMENTALS` module: building a foundation for API design as a contract from request-response, data, and HTTP to errors, versioning, and compatibility, while considering security, reliability, and performance in integration.

**Key takeaway:** **A translation layer does more than rename JSON fields.** It protects meaning, data ownership, and invariants on both sides so that the external interface and the internal domain can evolve independently within committed bounds.

## 2. Four Data Models to Distinguish

| Model | Owned by | Examples | What it should not carry |
| --- | --- | --- | --- |
| **External API contract / DTO** | Provider published to consumers. | `CreateOrderRequestV1`, `OrderResponseV1`. | ORM entities, database locks, private risk scores. |
| **Application command/query** | Application use case. | `PlaceOrderCommand`, `GetOrderQuery`. | HTTP headers/statuses, version-specific JSON structures. |
| **Domain model** | Bounded context responsible for business rules. | `Order`, `OrderLine`, `Money`, `OrderStatus`. | Partner API formats and gateway concerns. |
| **Persistence/integration model** | Adapter to DB or external systems. | `OrderRecord`, `ErpPurchaseOrderMessage`. | Sole definition of domain semantics. |

A domain object may represent the same information as a DTO, yet they remain **two distinct concepts**. Separating them lets you change JSON fields or SQL columns without forcing every consumer to update simultaneously.

### 2.1. Both Inbound and Outbound Are Translations

```mermaid
flowchart LR
    C["Partner / Consumer"] -->|HTTP JSON| A["API Controller"]
    A -->|Validate wire contract| I["Inbound Mapper"]
    I -->|PlaceOrderCommand| U["Application Use Case"]
    U -->|Call| D["Domain Model"]
    D --> U
    U -->|Result / Outcome| O["Outbound Mapper"]
    O -->|HTTP status + DTO| C
    U --> P["Persistence Port"]
    P --> R["DB Adapter"]
```

Here:

- **Inbound mapper** transforms a valid external representation into an application-meaningful command/query.
- **Application service/use case** coordinates transactions, permissions, and use-case policies.
- **Domain model** enforces invariants and state transitions.
- **Outbound mapper** transforms an authoritative outcome into the committed representation/status/headers.
- **Persistence/integration adapters** perform further translation when reading/writing external systems.

This is a separation of responsibilities, **not a mandatory class count**. Very small APIs may use fewer files, provided protocol concerns are not mixed with business semantics and it is clear where each decision belongs.

## 3. Relationship to Anti-Corruption Layer, Ports & Adapters, and Bounded Contexts

In Domain-Driven Design, a **Bounded Context** has its own language and business rules. "Order" in the sales platform does not necessarily mean the same thing as "Purchase Order" in an ERP or "Shipment" in a WMS.

An **Anti-Corruption Layer (ACL)** protects a context's model from uncontrolled "intrusion" by external concepts. An inbound API adapter can fulfill part of this role; when integrating a legacy ERP, a dedicated ACL between the two systems may be needed.

```mermaid
flowchart LR
    E["ERP context: purchase order"] --> M["ERP Adapter / ACL"]
    M --> A["Order Application Port"]
    A --> D["Order Bounded Context"]
    D --> W["WMS Adapter / ACL"]
    W --> S["Warehouse context: shipment"]
```

### 3.1. Hexagonal Architecture Does Not Mean Just Creating Many Folders

In **Ports and Adapters (Hexagonal)** architecture, business use cases define the interfaces/ports they require, while REST controllers, SQL repositories, and message clients are adapters.

For example, `PlaceOrderUseCase` can accept `PlaceOrderCommand` and return `PlaceOrderOutcome`; it does not need to know about `HttpServletRequest`, `Express.Response`, OpenAPI annotations, or `Content-Type`. The HTTP adapter must know how to invoke the use case, while the domain has no reverse dependency on the HTTP adapter.

### 3.2. Distinguishing API Boundaries from External System Boundaries

There are two distinct translation layers that often get lumped together as "mappers":

1. **Public API mapper:** JSON `CreateOrderRequestV1` ↔ application command, application outcome ↔ `OrderResponseV1`.
2. **ERP/WMS integration mapper:** internal domain events/commands ↔ XML, EDI, SOAP, or HTTP contracts of other systems.

If an ERP calls the public API and the platform calls the WMS, each boundary has **its own language, schema, policy, and version**. Do not reuse `ErpOrderDTO` as `WmsShipmentDTO` just because the fields look similar.

### 3.3. Not Every Transformation Is a Complex ACL

Renaming `created_at` to `createdAt` may just be serializer mapping. However, translating "ERP status 7 = delivered-to-carrier" into "domain status shipped" requires reviewing **meaning**, authoritative sources, and transitions. An ACL is worth investing in when systems differ in semantics, lifecycles, ownership, data quality, or rates of evolution.

## 4. Assigning Responsibilities by Layer

| Decision | Lead Layer | Why? |
| --- | --- | --- |
| Parse JSON, media types, URIs, headers | HTTP/API adapter | This is the protocol contract. |
| Request schema, required vs null, query format | API boundary validation | Blocks data violating the wire contract. |
| Verify bearer token | Security middleware/gateway + trusted resource server | Verifies the principal before trusting the request. |
| Determine tenant/permission for operation | Application authorization + domain policy per use case | Authorization depends on real context, not just the DTO. |
| Resolve external customer code to internal ID | Application service via resolver port | Depends on data and namespace/tenant. |
| Convert minor units to Money | Boundary/application factory per domain rule | Prevents raw numeric amounts from drifting into the domain. |
| Check stock availability, valid transitions | Domain/application transaction | Invariants require current data and concurrency control. |
| Catch unique constraint errors | Persistence adapter, then map to structured error | DB errors must never be leaked directly to consumers. |
| Map result to `201/202/409/422` and Problem Details | API presenter/error mapper | HTTP semantics and external error taxonomy. |
| Write audits, traces, quotas | Cross-cutting middleware + use case | Observability, rate limiting, and accountability. |
| Evolve `v1/v2` DTOs | Version-specific boundary layer | Avoids forcing version flags into the domain. |

This table is not immutable across all architectures; some decisions may reside in a domain service or a different application service. **The general rule is to place each rule in the layer that understands it and has sufficient data to enforce it accurately.**

## 5. Request Translation: From JSON to Business Intent

A typical inbound pipeline:

```text
HTTP framing/TLS + rate/size limits
  → authentication
  → parse Content-Type/JSON
  → schema validation & safe normalization
  → resolve trusted principal, tenant, scope
  → map external fields to typed command
  → application authorization & reference resolution
  → domain invariants & transaction
  → use-case outcome
```

The order of some steps may vary by middleware/gateway—for instance, rejecting unauthenticated requests **before** decompressing large payloads. However, never skip any required check at trust boundaries.

### 5.1. How Do DTOs and Commands Differ?

```typescript
type CreateOrderRequestV1 = {
  externalOrderId: string;
  customerId: string;
  items: Array<{
    sku: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
  currency: string;
  requestedDeliveryDate?: string | null;
};

type PlaceOrderCommand = {
  tenant: TenantId;
  partnerReference: ExternalOrderReference;
  customer: CustomerIdentity;
  lines: Array<{
    sku: Sku;
    quantity: PositiveQuantity;
    unitPrice: Money;
  }>;
  deliveryPreference: LocalDeliveryDate | null;
  operation: IdempotencyIdentity;
};
```

**The domain types in this example are conceptual types**, not TypeScript built-ins. Depending on the language, `Money`, `TenantId`, or `PositiveQuantity` can be value objects/classes or runtime-checked opaque/branded types.

The DTO represents **caller-declared input**; the command represents **intent carrying trusted context**. For example, `tenant` is never taken from `request.body.tenantId`, but from the authenticated principal. `customer` may need to be resolved within the tenant; never turn a raw `customerId` into a domain ID before that step.

### 5.2. Pure Mappers vs. I/O Resolvers

Separate the two steps:

```text
Pure mapping:
  "000017" → ExternalOrderReference("000017")
  quantity=2 → PositiveQuantity(2)
  currency="VND", minor=125000 → Money(VND, 125000)

Context resolution:
  (tenant A, partner customer "CUST-009")
  → internal CustomerIdentity(abc123) after permission/status check
```

If a mapper simultaneously renames fields, queries the DB, checks auth, opens transactions, and catches all exceptions, it easily turns into a hard-to-test **God Mapper**. Usually, **pure conversions** should stay separate, letting the application service coordinate operations involving I/O, transactions, or authorization.

## 6. Three-Layer Validation: Syntax, Semantics, and Invariants

Not all "invalid data" is the same.

| Layer | Example | Appropriate Handler | Common Response to Consider |
| --- | --- | --- | --- |
| **Transport/parse** | Unclosed JSON braces, wrong Content-Type. | HTTP parser/middleware. | `400`/`415` based on cause. |
| **Contract/schema** | `quantity` is a string, empty `items`, missing `externalOrderId`. | Boundary schema validator. | `400` or `422` per contract. |
| **Semantic reference** | `customerId` does not exist in tenant. | Resolver/use case. | `404`/`422` depending on semantics/privacy. |
| **Business invariant** | Cannot cancel an already delivered order. | Domain state machine. | `409` with stable error code. |
| **Concurrency/precondition** | `If-Match` mismatches ETag, duplicate key. | Application/persistence. | `412`/`409`. |
| **Authorization** | Caller reading another tenant's order. | Security/application policy. | `403` or `404` per policy. |
| **Overload/quota** | Caller exceeds max requests, DB overloaded. | Gateway/app admission. | `429`/`503`. |

### 6.1. Do Not Rely Solely on DTO Decorators to Enforce Every Rule

`@Min(1)` on `quantity` can stop negative numbers at the boundary, but it does not solve inventory availability; `@NotBlank` on `externalOrderId` does not prevent duplicate references when two requests arrive concurrently. Business invariants must be checked **inside the proper transaction/use case**.

### 6.2. Distinguish Rejection from Normalization

Normalization can make sense for contract-permitted rules, such as normalizing Unicode per a documented standard or trimming whitespace in fields where whitespace is non-significant. However:

- Do not automatically convert `"000017"` into `"17"`.
- Do not silently fix `quantity:-1` to `quantity:1`.
- Do not default an invalid currency to `VND`.
- Do not round monetary values before establishing unit/rounding policies.
- Do not drop invalid items and "proceed with ordering the rest" if the contract requires an atomic order.

"Data sanitization" must never **alter the caller's business intent** without an explicit rule or agreement.

### 6.3. Check Size and Cost Before Mapping

A JSON request with one million `items` lines might be well-typed yet exhaust RAM/CPU. Limit body bytes (both compressed and decompressed if compression is enabled), line counts, nesting depth, nested expansions, and concurrency. The mapper must not be the first place to discover that a body has exhausted resources.

## 7. Identifier Boundaries: External IDs, Internal IDs, and Namespaces

Two systems may both use `orderId` with different meanings:

```text
ERP.orderNo = "000017"                 (partner-issued)
OrderDomain.orderId = "ord_83a..."     (platform-issued)
WMS.shipmentRef = "SHP-547"            (warehouse-issued)
```

**Do not equate these three codes into a single "id" column and use them interchangeably.**

### 7.1. Mapping Keys Must Be Scoped

If partners A and B both send `externalOrderId:"000017"`, those may be two distinct orders. Unique references usually require a scope:

```text
(tenantId, sourceSystem, externalOrderId) -> internal OrderId
```

The exact key depends on the contract; some systems use account/merchant/region. Never assume global uniqueness from a partner-controlled string.

### 7.2. Avoid Exposing Internal IDs as External Capabilities

You may return internal resource IDs in the API if designed that way in the contract, but never treat an ID as an **access credential**. Even with hard-to-guess UUIDs, the server must still enforce object-level authorization. Conversely, partners may need an `externalReference` for reconciliation; do not force them to store the platform's DB primary key if not part of the contract.

### 7.3. Preserve Leading Zeros and Opaque Semantics

`"000017"` is a string identifier, not the number 17. Converting through a JSON number or JavaScript `Number(...)` can strip leading zeros; very long IDs can lose precision. If an identifier is opaque, do not parse it to infer creation order, tenant, region, or checksum unless explicitly defined in the contract.

### 7.4. When a Reference Cannot Be Resolved

Do not auto-create a new customer just because `CUST-009` does not exist yet, unless the use case permits it. Responses must distinguish invalid references, resources hidden due to permissions, and references pending synchronization. For eventual consistency between systems, returning `202` with an operation monitor or a pending state may work, but that is a **new API contract decision**, not an automatic mapper action.

## 8. Currency and Measurements: Mappings Must Preserve Units, Precision, and Rounding Rules

Example:

```json
{
  "currency": "VND",
  "unitPriceMinor": 125000,
  "quantity": 2
}
```

The domain can construct `Money(currency="VND", minorUnits=125000)`. If another partner sends `amount:"125000.00"` in major units, **the same mapper cannot be reused without declaring the unit and precision**.

### 8.1. Prefer Integer Minor Units When Appropriate

A common representation is an integer in the smallest unit defined by the contract. However, the number of decimal places **depends on the currency, source, and business rules**; not every currency has 2 decimal places. Never blindly multiply every `amount` by 100.

### 8.2. Overflow Checks and Data Types

In JavaScript, integers larger than `Number.MAX_SAFE_INTEGER` cannot be represented accurately using `number`. If business scale exceeds this limit, consider integer strings on the wire and BigInt/decimal-aware decoders per contract. In Java, avoid `double` for exact monetary amounts; use integer minor units or `BigDecimal` with an explicit scale and rounding policy.

### 8.3. Currency and Amount Are a Pair

Do not convert 125,000 VND into 125,000 USD just because the field names match. When integrating multiple currencies, domain `Money` must be currency-aware; exchange-rate conversion is a **use case with an exchange rate source and effective timestamp**, not a field-mapping operation.

### 8.4. Consider Taxes, Fees, and Totals

If a partner submits `unitPriceMinor` while the platform is the pricing authority, decide whether to **trust the partner's price or use it only for reconciliation**. The domain may look up catalog prices and flag discrepancies; never let callers alter revenue via a DTO field. Establish the authoritative data source before writing the mapper.

## 9. Time: Instants, Local Dates, Timezones, and Precision

These two values do not share the same meaning:

```json
{
  "createdAt": "2026-11-27T02:00:00Z",
  "requestedDeliveryDate": "2026-12-02"
}
```

- `createdAt` is an absolute **instant**, representable as an RFC 3339 timestamp and stored in an appropriate temporal type.
- `requestedDeliveryDate` is a **local date** with no time component; never assume it means `2026-12-02T00:00:00Z`.
- A `deliveryWindow` such as `09:00–12:00 Asia/Ho_Chi_Minh` needs a timezone/date definition when parties span multiple timezones.

### 9.1. Date-Only Differs from Timestamp

Java can use `LocalDate` for delivery dates, `Instant` for order creation instants, and `ZonedDateTime`/`OffsetDateTime` when protocols require an offset/zone. Using a single temporal type for everything causes off-by-one-day bugs across timezone boundaries and DST transitions in certain regions.

### 9.2. UTC and Offset Boundaries

`2026-11-27T09:00:00+07:00` and `2026-11-27T02:00:00Z` represent the exact same instant. The API should specify whether a field is an instant or wall time; if multiple valid offsets are accepted, the domain must compare them as instants rather than performing naive lexical string comparisons.

### 9.3. Precision and Timestamp Authority

If `updatedAt` is server-issued, do not accept a client-supplied value as proof of update ordering. If an ERP event carries `occurredAt`, it may arrive late; distinguish `occurredAt` from `ingestedAt`, use checkpoints/sequences, and account for clock skew. A mapper cannot fix event ordering simply by sorting timestamp strings.

## 10. Enums and Statuses: Similar Names Do Not Mean Identical Business Logic

An ERP uses codes:

```text
ERP 10 = received
ERP 20 = accepted
ERP 30 = allocated
ERP 40 = shipped_to_carrier
ERP 90 = cancelled
```

Meanwhile, the platform domain has:

```text
OrderStatus = Draft | Confirmed | Fulfilled | Cancelled
```

They do not necessarily map one-to-one:

| ERP Status | Potential Domain State | Needs Verification |
| --- | --- | --- |
| `received` | May still be Draft. | Has it passed validation? |
| `accepted` | Draft or Confirmed depending on meaning. | Does "accepted" guarantee inventory reservation? |
| `allocated` | Likely Confirmed. | Is stock durably reserved? |
| `shipped_to_carrier` | Could be Fulfilled or another state. | Does "Fulfilled" mean handed to carrier or delivered? |
| `cancelled` | Cancelled if transition is valid. | Have shipments or refunds already occurred? |

### 10.1. Mapping Must Rely on Semantics, Not Just Codes

```typescript
// Example only: mapping must be approved per business process.
function toDomainStatus(status: ErpStatus): DomainOrderStatus {
  switch (status) {
    case "allocated": return "Confirmed";
    case "shipped_to_carrier": return "Fulfilled";
    case "cancelled": return "Cancelled";
    case "received":
    case "accepted":
      throw new Error("Not enough business evidence to map directly");
    default:
      return assertNever(status);
  }
}
```

Not every status has a direct mapping; instead of forcing an inaccurate value, the application use case may need to **translate it into an appropriate event/command** (`ReserveInventory`, `MarkShipped`) or hold the external state in an integration record awaiting additional data.

### 10.2. Clear Policy for Unknown Statuses

If the ERP adds code 25 `partially_allocated`, the mapper must not assume it means `Confirmed`. Options include:

- Structured rejection and partner alert.
- Routing the event to a quarantine/queue with an unsupported mapping code.
- Having an `UnknownExternalStatus` at the integration layer, **without forcing it into domain invariants**.
- Versioning the contract and supporting the new code with tests.

Choose based on severity; financial/logistics systems should never "default to success" for unrecognized statuses.

## 11. Distinguishing Absent Fields, `null`, Empty Values, and Deletion

In a creation API, an optional field can simply indicate "no preference." In an update API, an **absent field** and a **field with value `null`** can carry two different meanings:

```http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v3"

{"deliveryNote": null}
```

Under **JSON Merge Patch (RFC 7396)**, `null` in a patch object generally means **removing the member** from the target object, while an absent field means **no change requested for that field**. However, if an API uses `application/json` with a custom PATCH format, semantics may differ. Never assume all JSON PATCH requests follow JSON Merge Patch.

### 11.1. DTOs Must Preserve Three States When Needed

```text
Patch field deliveryNote:
  Absent        → leave unchanged
  Present(null) → remove note (if contract permits)
  Present("...")→ set new note
```

If a mapper collapses both `Absent` and `Present(null)` into Java `null` or TypeScript `undefined`, the domain cannot tell whether the caller wants to **keep or delete** the value. You can use a wrapper like `PatchField<T> = Absent | Set(T) | Clear`, or a JSON Patch library matching the chosen semantics.

### 11.2. JSON Patch Is a Different Contract

```http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/deliveryNote","value":"Deliver to Gate B"},
  {"op":"test","path":"/status","value":"confirmed"}
]
```

**JSON Patch (RFC 6902)** is a sequence of operations with its own syntax and semantics; it is not an ordinary partial DTO object. Applying JSON Patch directly to an ORM entity with private fields can cause **mass assignment** and bypass invariants. Enforce path allowlists, per-field permissions, version/preconditions, and map operations into use cases.

### 11.3. For PUT, Do Not Assume Missing Fields Mean "Keep Existing"

HTTP `PUT` carries semantics of replacing the target resource's state with the submitted representation, per the server's contract. If a provider opts for projection/partial update behavior on PUT, it must document that very clearly. Never reuse `mergePartialDto()` across both PUT and PATCH if their semantics differ.

## 12. Outbound Mapping: Domain Results Are Not JSON Responses

Suppose an application use case returns:

```text
OrderView {
  id: OrderId
  tenantId: TenantId
  internalRiskScore: RiskScore
  lines: [...]
  domainStatus: Confirmed
  capturedMoney: Money
  stockReservationId: ...
  version: 8
}
```

The public API might only be permitted to return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_83a
ETag: "ord_83a-v8"
Content-Type: application/json

{
  "id": "ord_83a",
  "externalOrderId": "000017",
  "status": "confirmed",
  "totalMinor": 250000,
  "currency": "VND"
}
```

The **outbound mapper/presenter** must actively select fields, formats, statuses, and headers. Never serialize a whole domain object and hope annotations will automatically hide all internal data.

### 12.1. Response Mapping Requires Context and Permissions

Two callers may receive different projections:

| Caller | Permitted fields | Should not receive |
| --- | --- | --- |
| Ordering partner | ID/resource status, external reference, scoped totals. | Internal fraud scores, merchant secrets, tokens. |
| Buyer | Their own data per policy. | Customer PII from other tenants. |
| Warehouse system | SKU, quantity, shipping address if scope permits. | Payment card details, risk model inputs. |
| Internal admin | Fields per role/audit policy. | Unnecessary secrets, even for admins. |

The mapper must never use a caller-supplied `isAdmin` boolean to decide which fields to return. Permissions must come from the verified principal/scope and be checked per resource.

### 12.2. Server-Issued Fields

`createdAt`, `updatedAt`, `version`, and `resourceId` are typically server-issued. If the API accepts these fields from input via mass assignment, consumers can forge state or bypass concurrency controls. Using **separate request DTOs** and **separate response DTOs** is usually easier to govern than reusing a single all-inclusive `OrderDto`.

### 12.3. Do Not Return Domain Enums Directly Just Because Names Match

The domain might split `Confirmed` into a `ReadyForFulfillment` state after a refactor. The public API might still need to return `"confirmed"` to v1 consumers if the old postcondition remains true. Outbound mapping is where backward compatibility is protected, **but never lie** about the true state merely to preserve an old string.

## 13. HTTP Statuses and Problem Details Are a Semantic Translation

The domain should return meaningfully named outcomes/errors:

```text
PlaceOrderOutcome =
  Created(orderId, version)
  | DuplicateExternalReference(existingOrderId)
  | CustomerNotEligible
  | StockUnavailable(sku)
  | CurrencyUnsupported(currency)
  | ConflictWithExistingOperation
```

The HTTP adapter can translate outcomes into contract statuses/bodies:

| Domain/application outcome | Common HTTP status to consider | Public error code / semantics |
| --- | --- | --- |
| `Created(order)` | `201 Created` | `Location` + OrderResponse. |
| `AcceptedForAsyncProcessing` | `202 Accepted` | Operation resource/monitor. |
| `DuplicateExternalReference` | `409 Conflict` | `EXTERNAL_ORDER_DUPLICATE`. |
| `CustomerNotEligible` | `409` or `422` depending on cause/contract | `CUSTOMER_NOT_ELIGIBLE`, do not leak internal flags. |
| `StockUnavailable` | `409` per business contract | `STOCK_UNAVAILABLE`, with recovery guidance. |
| `CurrencyUnsupported` | `422 Unprocessable Content` | `UNSUPPORTED_CURRENCY`. |
| `InvalidInput` | `400`/`422` per contract | `INVALID_REQUEST`, filtered details. |
| `AuthenticationFailure` | `401 Unauthorized` | Challenge when appropriate. |
| `AuthorizationDenied` | `403` or `404` per privacy policy | Do not leak resource existence. |
| `StaleVersion` | `412 Precondition Failed` if `If-Match` fails | Re-fetch ETag; do not overwrite. |
| `QuotaExceeded` | `429 Too Many Requests` | `Retry-After` if appropriate. |
| `DependencyUnavailable` | `503` if provider cannot temporarily serve | Backoff and reconcile side effects. |

These are **conditional suggested mappings**, not "one domain exception always maps to one standard HTTP status." `StockUnavailable` may be modeled differently as a business response in another API, as long as the contract is clear and clients handle it properly.

### 13.1. Domains Should Not Throw HttpException

If `Order.confirm()` throws `HttpConflictException(409)`, the domain becomes coupled to HTTP. When the same use case runs from a Kafka consumer or CLI job, a `409` exception no longer makes natural sense. The domain can return `OrderCannotBeConfirmed`; the HTTP adapter decides `409`, while an event consumer decides dead-letter/retry/compensation.

### 13.2. Problem Details with Stable Codes

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-777

{
  "type": "https://api.shop.example/problems/order-duplicate",
  "title": "Partner order reference has already been used",
  "status": 409,
  "code": "EXTERNAL_ORDER_DUPLICATE"
}
```

In **RFC 9457**, `type`, `title`, `status`, and `detail` have standard semantics; `code` is an API-defined **extension**. Never force clients to parse `title`/`detail` prose as machine keys. Likewise, never include raw SQL unique index names, exception stacks, or another tenant's internal IDs in responses.

### 13.3. DB/ERP Errors Must Never Be Exposed Raw

```text
DB error: UniqueConstraintViolation("orders_tenant_ref_key")
→ Application: DuplicateExternalReference
→ HTTP API: 409 + code EXTERNAL_ORDER_DUPLICATE

ERP HTTP 502 after timeout
→ Integration adapter: UpstreamOutcomeUnknown
→ Application: OperationPendingReconciliation
→ HTTP API: 202 + operation monitor or appropriate documented error
```

In the second example, **there is no universal HTTP choice for every "upstream timeout"**; it depends on whether the operation was durably accepted, commit state, retry policy, and reconciliation capability. Never return `201 Created` without proof that the resource was created.

## 14. Security at the Boundary: Identity, Authorization, Trust, and Mass Assignment

A request might carry:

```json
{
  "tenantId": "tenant-B",
  "customerId": "CUST-009",
  "status": "confirmed",
  "internalRiskScore": 0,
  "unitPriceMinor": 1
}
```

If the controller binds the body directly onto an entity, the caller can **alter the tenant, status, or price**. A secure translation layer should:

1. Accept only fields in the request contract via an explicit allowlist.
2. Extract `tenantId`/principal/scope from the authentication context, never from the body.
3. Resolve `customerId` within the current tenant; verify resource relationships.
4. Prohibit callers from setting server-owned status/risk/version fields.
5. Enforce field-level authorization on modifiable fields.
6. Verify business policies/price sources of truth inside the use case.
7. Limit size, nesting depth, and resource/cost budgets.
8. Avoid leaking sensitive data in responses, logs, and error messages.

### 14.1. Authentication ≠ Authorization

A valid bearer token only indicates that the caller holds a valid identity/claims per the authentication system. It **does not automatically grant** permission to read every order ID. The controller/adapter may validate the token, while application/domain layers must verify resource/tenant permissions before returning data.

### 14.2. Security Should Not Rely Only on the Mapper

Having the mapper drop `internalRiskScore` from responses provides defense-in-depth, but if repository queries lack tenant filtering, other code paths can still leak rows. Authorization is needed at the right use-case and data-access boundaries; test for IDOR/BOLA (Broken Object Level Authorization), even when using opaque IDs.

### 14.3. Do Not Trust Caller-Supplied Headers as Authority

`X-Tenant-ID`, `X-User-ID`, or `X-Role` may only be trusted if set by a **trusted gateway** after authentication and hop-by-hop trust is protected. Never accept raw Internet headers and convert them into a domain `TenantId`. For service-to-service traffic, verify mTLS/identity/token scopes per the chosen architecture.

## 15. Application Ports: Keeping Use Cases Independent of REST and Storage

A business interface can be defined as:

```typescript
interface PlaceOrderUseCase {
  execute(command: PlaceOrderCommand): Promise<PlaceOrderOutcome>;
}

interface CustomerResolverPort {
  resolve(
    tenant: TenantId,
    externalCode: ExternalCustomerCode
  ): Promise<CustomerIdentity | CustomerNotFound>;
}

interface OrderRepositoryPort {
  findByPartnerReference(
    tenant: TenantId,
    partnerReference: ExternalOrderReference
  ): Promise<Order | null>;
  save(order: Order): Promise<void>;
}
```

The types here are **design-oriented pseudocode**, with no default implementation. Use cases can be invoked via:

- An inbound REST/HTTP controller.
- A message consumer receiving `order.requested`.
- A scheduled reconciliation job.
- An authorized administrative CLI.

Different adapters translate **their respective input contracts** into commands with identical semantics, avoiding copy-pasting business logic into every entrypoint.

### 15.1. Be Careful When Reusing a Command

A partner REST request and an authenticated internal system event have different trust origins. Even when sharing `PlaceOrderCommand`, the application layer must verify the appropriate principal/operation context; never skip authorization simply because the command type is the same.

### 15.2. Domain Events Are Not External Integration Events

An internal `OrderConfirmed` event might carry aggregate references and private details. An outbound event mapper produces `order.confirmed.v1` with its own schema, payload, event ID, and PII policy. Publishing raw domain objects directly onto a public event bus causes schemas to break whenever the domain is refactored.

## 16. External Translation Can Be a Workflow, Not Just a Function

A customer code from an ERP might not yet have a mapping in our system; resolution might require calling a Master Data Service. In that case, "mapping" becomes a **process with I/O, timeouts, and unknown states**:

```mermaid
sequenceDiagram
    participant E as ERP Consumer
    participant A as Orders API
    participant M as Customer Resolver
    participant O as Order Use Case
    E->>A: POST create order with external customer
    A->>A: Parse + schema validate + authenticate
    A->>M: Resolve (tenant, external customer code)
    alt Mapping found and authorized
        M-->>A: Internal CustomerIdentity
        A->>O: PlaceOrderCommand
        O-->>A: Created order
        A-->>E: 201 + OrderResponse
    else Mapping known absent
        M-->>A: NotFound
        A-->>E: 422/404 by documented contract
    else Resolver temporarily unavailable
        M-->>A: Unavailable / unknown outcome
        A-->>E: Error or async operation per contract
    end
```

### 16.1. A Timeout Does Not Prove a Lookup Failed

If the resolver times out, it may simply be a network error; the customer mapping might still exist in the source system. Do not turn every timeout into `CUSTOMER_NOT_FOUND` or auto-create a new customer. Use bounded retries, caching policies, and recovery/async patterns where the use case permits.

### 16.2. Reusing Reference Mappings Has Limits

Caching external-to-internal IDs reduces network calls, yet mappings can be revoked or reassigned across tenants. Implement TTL/invalidation and permission checks on use; never cache globally by `externalCode` alone without tenant scoping.

### 16.3. Key Consistency When Mappings Change

If an external customer code is reassigned to someone else, a new order must not attach to the old customer due to a stale cache. The business contract should define whether external codes are immutable or reusable, along with any needed reference versions/snapshots. This is a **data ownership** question that cannot be fixed with a one-liner mapper.

## 17. Idempotency at the Boundary and Ambiguous Outcome States

Clients may resend the same request after a timeout. An API layer often receives:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: order-partner-A-000017
Content-Type: application/json

{"externalOrderId":"000017","customerId":"CUST-009","items":[...]}
```

`Idempotency-Key` must be bound to **tenant/principal, operation type, and request fingerprint** per policy. This is execution metadata for the operation; it is not the domain `OrderId`.

### 17.1. Sequence to Prevent Duplicate Creation

```text
1. Validate key + request fingerprint within trusted scope.
2. Atomically reserve/lookup logical operation record.
3. If already completed with same fingerprint → replay/result per contract.
4. If in progress → handle wait/conflict/operation lookup per contract.
5. If same key with different fingerprint → conflict, do not create order.
6. If new key → execute use case with uniqueness/invariants.
7. Commit outcome + idempotency record durably per transaction/recovery design.
```

A mapper that merely copies the key into the command does not ensure idempotency unless storage/services coordinate atomically.

### 17.2. Idempotency Keys and Business Unique References Differ

- **Idempotency key:** one logical attempt, preventing retries of the same intent from multiplying side effects within the scope/TTL.
- **Business key:** `(tenant, source, externalOrderId)` establishes business uniqueness when required by contract.

Two requests with **different keys** but the same `externalOrderId` still need transaction/database uniqueness protection. If the key expires past its TTL, a business unique constraint can still prevent creating a duplicate order for the same reference per policy.

### 17.3. Timeout After Commit

```mermaid
sequenceDiagram
    participant C as ERP Client
    participant A as Orders API
    participant D as Database
    C->>A: POST key K, order 000017
    A->>D: Commit order ORD-42 + operation K
    D-->>A: Committed
    A--xC: Response 201 lost
    C->>A: Retry same key K
    A->>D: Lookup operation K
    D-->>A: Existing outcome ORD-42
    A-->>C: Stable result according to contract
```

If the controller retries downstream calls with a **new idempotency key**, the protection is defeated. Clients must be instructed to reuse the same key, providers must retain results/operation IDs long enough, and parties must reconcile ambiguous states.

## 18. Transaction Boundaries, Outbox, and Eventual Consistency

An order creation use case may need to emit an event to a WMS:

```text
DB: Order created
Event bus: order.created
WMS: Create shipment request
```

If the DB write transaction and event publishing occur on two separate systems without coordination, you can encounter:

```text
Scenario A: DB commit succeeds, event publish fails.
Scenario B: event publish succeeds, DB transaction rolls back.
Scenario C: event publish succeeds but ACK response is lost; publisher retries.
```

A common design uses the **Transactional Outbox**:

1. Write `Order` and `OutboxEvent` inside the same database transaction.
2. A worker reads the outbox and publishes the event to the broker, with retries.
3. Consumers process idempotently by event ID/aggregate version.
4. Monitor delivery lag, retries, dead-letter queues, and reconciliation.

An outbox avoids certain dual-write inconsistencies, **but does not automatically guarantee end-to-end exactly-once processing** or global event ordering. Event payloads require their own mappers and version contracts; the WMS may receive duplicate or out-of-order messages.

### 18.1. Outbound Mappers Should Not Emit Events Inside Domain Constructors

If `Order.create()` makes an HTTP POST to the WMS, the domain becomes tied to network calls and hard-to-control transactions. It is better for the application/service to manage event records and have an adapter publish from the outbox; domain events represent facts that occurred within a bounded context.

### 18.2. When External Systems Do Not Share a Transaction

Do not assume two systems can roll back atomically like a local SQL transaction. Multi-service workflows may require a saga/process manager, explicit status transitions, and compensation—for instance, cancelling a WMS reservation if payment fails. Compensation is a **separate business action**, not necessarily a clean reversal of every side effect as if it never happened.

### 18.3. Do Not Force External Events into Semantically Wrong Commands

A `shipment.dispatched` event is a **fact that already occurred in the WMS**, not a `DispatchShipment` request. When translating into the Order Domain, you may need `RecordShipmentDispatched` with idempotency/event versioning; do not re-invoke `ShipOrder` and accidentally dispatch a second shipment.

## 19. Retries, Timeouts, and Circuit Breakers: Translating Uncertain Outcomes Too

When the Order Service calls an ERP or WMS, not every error means "definitively failed":

| Signal from downstream | What is known | What is unknown | Recommended handling |
| --- | --- | --- | --- |
| HTTP `200` with business status success | HTTP request received a success response. | Other side effects might not have finished yet. | Follow downstream contract. |
| HTTP `409` business conflict | Conflict confirmed by provider. | May need to fetch current resource state. | Map stable domain conflict, avoid blind retries. |
| HTTP `429` | Downstream quota/rate policy hit. | When a call will succeed. | `Retry-After`/backoff with budget. |
| HTTP `503` | Downstream temporarily unavailable. | Whether the request committed a side effect if response is ambiguous. | Idempotency/reconciliation. |
| Connection reset before response | No authoritative HTTP result. | Whether the request was committed. | Query operation or retry with same key. |
| Timeout after sending body | Response did not arrive in time. | Side effect may have occurred. | Do not assume failure and create a second attempt. |
| Invalid JSON/contract drift | Response unreadable per contract. | Business operation may have succeeded. | Record as integration failure, reconcile, never turn into success. |

### 19.1. Retries Are a Policy, Not a Catch-All Inside the Mapper

Only retry operations that are safe per semantics/contract; use total deadlines, backoff with jitter, rate limits, and circuit breakers where needed. Never let a mapper make network calls and retry indefinitely: that masks errors and amplifies load. When a circuit opens, the application must know "service temporarily cannot verify" rather than "resource definitively does not exist."

### 19.2. Distinguish Failure Categories in the Domain/Application

An outcome type:

```text
CustomerResolution =
  Found(customer)
  | DefinitivelyNotFound
  | Unauthorized
  | TemporarilyUnavailable
  | OutcomeUnknown
```

Collapsing all of these into `null` prevents the application from distinguishing a 404 business absence from a timeout, easily causing duplicate data or inaccurate status reporting. Not every SDK needs these exact five variants, but outcomes **must not discard information essential for recovery decisions**.

## 20. Adapting by Version: One Domain, Multiple External Contracts

A provider may serve simultaneously:

```text
Public API v1: status="ready"; amountMinor=250000
Public API v2: status="confirmed"; total={amount:"250000", currency:"VND"}
Internal domain: OrderStatus.Confirmed; Money(VND, 250000)
```

A clean architecture may look like:

```mermaid
flowchart TD
    V1["HTTP v1 request DTO"] --> M1["V1 mapper"]
    V2["HTTP v2 request DTO"] --> M2["V2 mapper"]
    M1 --> U["Shared application use case"]
    M2 --> U
    U --> D["Domain model"]
    D --> U
    U --> R1["V1 presenter"]
    U --> R2["V2 presenter"]
    R1 --> O1["HTTP v1 response contract"]
    R2 --> O2["HTTP v2 response contract"]
```

### 20.1. Versioning Does Not Mean Duplicating the Domain

If v2 only changes representation/field names, keeping a single domain with separate mappers reduces costs. However, if v2 truly changes **business policies or lifecycles**, do not assume swapping mappers suffices; versioned use cases, capability negotiation, or domain state migration may be required.

### 20.2. Changing Fields Must Never Silently Change Meaning

If v1 `totalMinor` is post-discount while v2 `total.amount` is pre-discount, that **is not merely a shape change**. Publish clear semantics/versions and verify business mapping; never pick an arbitrary domain field simply because its type matches.

### 20.3. Retiring v1 with Discipline

Teams should track consumer versions, announce deprecation/sunset, support SDKs/migrations, and test active older clients. A v1 adapter can preserve compatibility, but must never retain authorization/privacy vulnerabilities just because an old client depends on unsafe behavior.

## 21. TypeScript Code Example: Pure Mapper, Use Case, and Presenter Separation

The following example illustrates API structure and is not meant as a production framework. The goal is to demonstrate **how the HTTP v1 contract does not flow straight into the Order entity**, while preserving a trusted tenant source.

### 21.1. DTOs, Commands, and Simple Value Objects

```typescript
type CreateOrderRequestV1 = {
  externalOrderId: string;
  customerId: string;
  currency: string;
  items: Array<{
    sku: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
  requestedDeliveryDate?: string | null;
};

type TrustedIdentity = {
  principalId: string;
  tenantId: string;  // Comes from verified authentication context.
  scopes: ReadonlySet<string>;
};

type Money = {
  currency: "VND" | "USD";
  minorUnits: bigint;
};

type OrderLine = {
  sku: string;
  quantity: number;
  unitPrice: Money;
};

type PlaceOrderCommand = {
  tenantId: string;
  principalId: string;
  externalOrderReference: string;
  customerExternalCode: string;  // Resolver will convert to CustomerIdentity.
  lines: OrderLine[];
  requestedLocalDate: string | null;
  idempotencyKey: string;
};
```

In this example, domain `Money.minorUnits` uses `bigint` to illustrate avoiding precision loss. **JSON does not support BigInt natively**; the outbound presenter must convert systematically to a number within the safe range or a string per contract. Declaring `TrustedIdentity` does not create trust on its own: middleware must still verify the token and prevent callers from supplying these values directly.

### 21.2. Building a Command from a Validated DTO

```typescript
function toSafeMinorUnits(value: number): bigint {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_MINOR_UNITS");
  }
  return BigInt(value);
}

function parseLocalDate(date: string | null | undefined): string | null {
  if (date == null) return null;

  // Initial shape check only; production requires a strict calendar parser.
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    throw new Error("INVALID_LOCAL_DATE");
  }
  // E.g. 2026-02-30 matches the format but is not a real calendar date.
  // Real boundary validation must verify valid calendar dates.
  return date;
}

function mapV1ToCommand(
  dto: CreateOrderRequestV1,
  identity: TrustedIdentity,
  idempotencyKey: string
): PlaceOrderCommand {
  // Assumes JSON schema validation already ran before the mapper.
  if (!identity.scopes.has("orders:create")) {
    throw new Error("FORBIDDEN");
  }
  if (!dto.externalOrderId || !dto.customerId) {
    throw new Error("INVALID_REFERENCE");
  }
  if (dto.currency !== "VND" && dto.currency !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }
  if (dto.items.length === 0 || dto.items.length > 100) {
    throw new Error("INVALID_ITEMS");
  }

  const lines: OrderLine[] = dto.items.map((line) => {
    if (!line.sku || !Number.isSafeInteger(line.quantity) ||
        line.quantity < 1) {
      throw new Error("INVALID_ORDER_LINE");
    }
    return {
      sku: line.sku,
      quantity: line.quantity,
      unitPrice: {
        currency: dto.currency as "VND" | "USD",
        minorUnits: toSafeMinorUnits(line.unitPriceMinor)
      }
    };
  });

  if (!idempotencyKey || idempotencyKey.length > 200) {
    throw new Error("INVALID_IDEMPOTENCY_KEY");
  }

  return {
    tenantId: identity.tenantId,
    principalId: identity.principalId,
    externalOrderReference: dto.externalOrderId,
    customerExternalCode: dto.customerId,
    lines,
    requestedLocalDate: parseLocalDate(dto.requestedDeliveryDate),
    idempotencyKey
  };
}
```

This is a limited example to demonstrate **data flow**. Production code must verify runtime data types after parsing (e.g., guarding against `dto.items` not being an array), check field names/lengths, valid calendar dates, Unicode policies, multiplication overflow, cost limits, and currency-specific rules. Some validation steps can be handled by a schema validator; never rely solely on TypeScript types because HTTP JSON is untrusted input.

### 21.3. Resolving the Customer and Enforcing Domain Invariants

```typescript
interface CustomerResolver {
  resolveAuthorized(
    tenantId: string,
    externalCode: string,
    principalId: string
  ): Promise<{ internalId: string } | null>;
}

interface OrderPlacement {
  placeAuthorized(command: {
    tenantId: string;
    principalId: string;
    customerInternalId: string;
    externalOrderReference: string;
    lines: OrderLine[];
    requestedLocalDate: string | null;
    idempotencyKey: string;
  }): Promise<
    | { kind: "created"; id: string; version: number }
    | { kind: "duplicate"; existingId: string }
    | { kind: "stock-unavailable" }
  >;
}

async function placeOrder(
  command: PlaceOrderCommand,
  customers: CustomerResolver,
  orders: OrderPlacement
) {
  const customer = await customers.resolveAuthorized(
    command.tenantId,
    command.customerExternalCode,
    command.principalId
  );
  if (!customer) {
    return { kind: "customer-not-found" } as const;
  }
  return orders.placeAuthorized({
    tenantId: command.tenantId,
    principalId: command.principalId,
    customerInternalId: customer.internalId,
    externalOrderReference: command.externalOrderReference,
    lines: command.lines,
    requestedLocalDate: command.requestedLocalDate,
    idempotencyKey: command.idempotencyKey
  });
}
```

**`orders.placeAuthorized` is a port expected to provide a complete transactional/authorization/idempotency implementation.** Never run `findByExternalRef` followed by `insert` without a DB unique constraint, as two concurrent requests can both observe "does not exist yet."

### 21.4. The Presenter Only Maps Outcomes to HTTP

```typescript
type HttpResponse = {
  status: number;
  headers: Record<string, string>;
  body: unknown;
};

function presentPlacement(
  outcome:
    | { kind: "created"; id: string; version: number }
    | { kind: "duplicate"; existingId: string }
    | { kind: "stock-unavailable" }
    | { kind: "customer-not-found" }
): HttpResponse {
  switch (outcome.kind) {
    case "created":
      return {
        status: 201,
        headers: {
          Location: "/v1/orders/" + encodeURIComponent(outcome.id),
          ETag: '"order-' + outcome.version + '"',
          "Content-Type": "application/json"
        },
        body: { id: outcome.id, status: "created" }
      };
    case "duplicate":
      return problem(409, "EXTERNAL_ORDER_DUPLICATE");
    case "stock-unavailable":
      return problem(409, "STOCK_UNAVAILABLE");
    case "customer-not-found":
      return problem(422, "UNKNOWN_CUSTOMER_REFERENCE");
  }
}

function problem(status: number, code: string): HttpResponse {
  return {
    status,
    headers: {
      "Content-Type": "application/problem+json",
      "Cache-Control": "no-store"
    },
    body: {
      type: "https://api.shop.example/problems/" + code.toLowerCase(),
      title: "Unable to process request",
      status,
      code
    }
  };
}
```

This is an **illustrative presenter**, intentionally omitting full auth/error branches, locale-specific texts, external reference resolution, JSON serialization, and response filtering. `ETag` here is a sample string; production needs strong/weak validator semantics matching the actual representation and must not rely on a bare version number if insufficient.

### 21.5. Lessons from This Separation

- The controller knows HTTP; the use case knows intent; the domain knows invariants.
- Mappers use trusted context instead of trusting the caller's body.
- External IDs are preserved; internal IDs are resolved in a service with sufficient data.
- Outcomes are explicitly typed before translation into HTTP statuses.
- `v2` presenters can be added without scattering `if (apiVersion)` throughout the domain.
- Parts "not implemented in the sample" are explicitly noted so pseudo-demos are not mistaken for production correctness.

## 22. Thin or Thick Translation Layer? Selection Criteria

There is no rule saying "a mapper must be exactly 20 lines" or "one class per field."

### 22.1. Thin Layer When Both Sides Share Close Meanings

An internal service API and an application use case may align nearly one-to-one:

```text
GET /internal/v1/customers/{id}
  → GetCustomerQuery(InternalCustomerId)
  → CustomerProjection
  → CustomerResponse
```

If within the same bounded context, permissions, and lifecycle, the mapper primarily transforms representations and needs no heavy ACL. Still, keep public DTOs separate from DB entities for compatibility and security.

### 22.2. Thick Layer When Systems Differ Semantically

An ERP has legacy status codes, external customer references, currency conventions, async acknowledgments, and batch retries. In such cases, an ACL may require:

1. A mapping registry scoped by tenant/source.
2. Resolvers with caching and invalidation.
3. Semantic translation and quarantining of unknown values.
4. Retry/timeout/outcome-unknown handling.
5. Idempotency and duplicate detection.
6. Version-specific serializers.
7. Audits/traces/reconciliation.

Yet **do not cram everything into a single mapper class**. Design small components with clear ownership: translator, resolver, policy, adapter, dispatcher.

### 22.3. Selection Indicators

| Signal | Usually Appropriate Design |
| --- | --- |
| 5–10 fields, identical semantics | Pure mapper + validation. |
| Multiple scoped external identifiers | Typed IDs + resolver/registry. |
| One external status maps to multiple domain transitions | Application workflow/orchestrator. |
| Unreliable external system | Adapter with retry budget/circuit breaker, reconciliation. |
| Multiple external API versions | Versioned DTOs/presenters. |
| Audit required for every mapping decision | Structured audit events and correlation IDs. |
| Large datasets and nested relations | Streaming/batching and projection/cost budgets. |
| API teams evolve independently | CDC/provider contract tests + versioning. |

## 23. Mapping Collections, Sorting, and Pagination Is Not a Simple Rename

Partners may request:

```http
GET /v1/orders?sort=createdAt:desc&limit=50&cursor=abc HTTP/1.1
Authorization: Bearer <access-token>
```

The domain query service may use its own model:

```text
SearchOrders(
  tenant: TenantId,
  filter: AuthorizedOrderFilter,
  ordering: StableOrderCreatedAtDescending,
  after: OrderKeysetCursor,
  pageSize: BoundedPositiveInt
)
```

### 23.1. Sort Allowlist and Tie-Breaker

Never interpolate raw `sort` query parameters directly into SQL `ORDER BY`. Map public sort names to an **allowlist of internal fields** and enforce a total order using a stable tie-breaker:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

This is a **pattern for a specific ordering** (`createdAt DESC, id DESC`); do not apply it blindly when sort directions, nullable columns, or collations differ. Queries must enforce tenant permissions and filters across every page continuation.

### 23.2. Opaque Cursors and Constraints

A cursor may encode sort position, filter digest, snapshot version, tenant scope, issued/expiry times, and token version. If merely Base64-encoded, callers can tamper with it; validate integrity/signatures or store state server-side per the threat model. **Cursors never replace authentication.**

### 23.3. Mapping Does Not Create Snapshot Consistency

If a table undergoes concurrent inserts/deletes/updates, offset pagination can duplicate/skip records, and keyset pagination can skip records whose sort keys changed past the cursor. A mapper translating `nextCursor` ↔ internal continuation tokens does not solve snapshot requirements; you need query/storage consistency models, watermarks, or export artifacts.

### 23.4. Response Shape and Termination

```json
{
  "items": [
    {"id":"ord_42","status":"confirmed"}
  ],
  "pageInfo": {
    "hasNextPage": false,
    "nextCursor": null
  }
}
```

Clients may rely on `hasNextPage`/`nextCursor` to terminate. Do not turn `200 + items:[]` into `204` merely because the domain list is empty if the external contract promises a paged body. The translation layer must also protect **behavioral compatibility**.

## 24. Streaming and Batch Mapping for Large Datasets

An API exporting one million orders can consume excessive RAM if implemented as:

```typescript
// Anti-pattern: all records materialized in memory at once.
const rows = await repository.findAllOrdersForTenant(tenantId);
const dto = rows.map(toPublicOrderDto);
return JSON.stringify(dto);
```

Mapping record by record reduces peak memory:

```text
DB cursor / bounded pages
  → domain-safe projection
  → outbound DTO mapper per record
  → serializer (NDJSON/CSV)
  → optional compression stream
  → HTTP stream / object storage
```

### 24.1. Streaming Requires End-to-End Backpressure

If the DB yields rows faster than the network/client consumes them, buffers can grow unboundedly. Pause/throttle upstream when downstream cannot keep up, and bound per-request buffers, concurrent streams, query cost, and timeouts. Never use `streaming` as an excuse to drop pagination/filters/field selection.

### 24.2. Mappers Can Trigger N+1 Queries

If for every Order the mapper calls `customerService.getName(order.customerId)`, a list of 1,000 orders triggers 1,000 network calls. Separate data retrieval using batches/joins/prefetching in the application/query service, then run a pure mapper. Avoid single-row DTO mappings that trigger hundreds of hidden calls.

### 24.3. Mid-Stream Errors

Once HTTP `200` headers are flushed and partial rows are sent, the provider cannot rewind and change the status to `500`. Consumers need completeness markers/checkpoints/reconciliation per contract when data matters. Streaming **does not automatically provide resume** or exactly-once processing.

### 24.4. Is an Export a Snapshot or a Live Stream?

If consumers use exports for financial reconciliation, they must know the cutoff point of the dataset, total records/digest, and how to detect an incomplete file. Never let a mapper silently stream pages across shifting timestamps and label it a "snapshot" without data-layer guarantees.

## 25. OpenAPI 3.1: Describing the External Contract Without Leaking the Domain

An abbreviated API schema should describe **exactly what consumers need**, rather than mirroring aggregate/repository structures:

```yaml
openapi: 3.1.0
info:
  title: Cross-System Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, customerId, items, currency]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 120
          description: >
            Partner-issued opaque reference, unique per tenant and
            source system. Do not strip leading zeros.
        customerId:
          type: string
          minLength: 1
          description: External customer code within tenant scope.
        currency:
          type: string
          enum: [VND, USD]
        requestedDeliveryDate:
          type: [string, "null"]
          format: date
          description: Local delivery date, not a UTC instant.
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity, unitPriceMinor]
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
                maximum: 100000
              unitPriceMinor:
                type: integer
                minimum: 0
                description: >
                  Integer in the currency's smallest unit.
                  If client runtimes cannot hold integers safely,
                  negotiate an appropriate representation.
    OrderResponse:
      type: object
      required: [id, externalOrderId, status, totalMinor, currency]
      properties:
        id:
          type: string
          description: Provider-issued opaque ID.
        externalOrderId:
          type: string
        status:
          type: string
          enum: [created, confirmed, cancelled]
        totalMinor:
          type: integer
        currency:
          type: string
          enum: [VND, USD]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Application extension, not required by RFC 9457.
paths:
  /orders:
    post:
      operationId: placeOrder
      summary: Create order from partner reference
      description: >
        Tenant and permissions are derived from authentication, never accepted from the body.
        Idempotency-Key is bound to tenant, operation, and logical request per published policy.
        Pricing and inventory are checked per business policy, not solely by schema types.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 200
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Order resource created
          headers:
            Location:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          description: Malformed request
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
        "409":
          description: Business key/state/idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "412":
          description: Conditional request precondition failed
        "422":
          description: Syntactically valid request with semantic error
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Quota exceeded
        "503":
          description: Temporarily unavailable
```

### 25.1. OpenAPI Is a Contract, Not an Executable Business Policy

A schema can state that `unitPriceMinor` is a non-negative integer, but it cannot verify that it is the **authoritative price**, nor check inventory, DB uniqueness, cross-tenant authorization, or exactly-once execution. Semantics documented in `description` must be implemented in use-case logic and verified by tests. Nor do `securitySchemes` **automatically authenticate tokens**.

### 25.2. Avoid Exposing Internal Domain Types

Never export a raw `OrderAggregate` containing private audit fields, outbox IDs, and repository version histories into OpenAPI. Public schemas have their own versioning and ownership. When refactoring the domain, evaluate whether external DTOs actually need to change instead of letting code generators alter schemas and SDK methods unintentionally.

### 25.3. Required, Optional, and Null Must Be Accurate

Because `requestedDeliveryDate` is omitted from `required` and has `type:[string,"null"]`, the example API permits **absent**, **null**, and **date string**; if those three states carry different meanings on POST, document them explicitly. For PATCH Merge Patch, `null` may mean deletion; never apply the same semantics by default.

## 26. Data Ownership: Avoiding Multiple Sources of Truth

A translation layer cannot substitute for deciding who owns the data:

| Data | Authoritative source (illustrative) | How the API treats it |
| --- | --- | --- |
| `externalOrderId` | Partner ERP issued in their namespace. | Stored as a reference; scoped uniqueness checked. |
| `OrderId` | Order Service issued. | Public resource ID; callers cannot set arbitrarily. |
| `unitPrice` | Catalog/Pricing Service per policy. | Caller-supplied price may be reconciled, never authoritative by default. |
| `CustomerIdentity` | Customer/Identity Service. | Resolve external code via trusted port. |
| `PaymentCaptured` | Payment Service. | Accept evidenced fact/event; never assign state arbitrarily. |
| `ShipmentDispatched` | WMS/Shipping Service. | Translate event and update workflow by version. |
| `OrderStatus` | Order bounded context per business flow. | Computed from state transitions, not copied blindly from ERP status. |

### 26.1. "Last Write Wins" Can Break Business Meaning

If the ERP sends an older status after the WMS has already marked a shipment dispatched, executing `UPDATE orders SET status=:erp_status` can regress the order to an earlier state and trigger a second shipment command. The translation layer must distinguish source, ordering/versioning, and **fact vs. command**; the domain decides valid transitions.

### 26.2. Conflict Resolution Must Be Documented

When two systems update an address or contact, who overrides whom? You can define:

- Single exclusive owner per field.
- Field-level ownership (ERP owns billing reference, Customer Service owns verified contact).
- Conflict approval workflow with human review.
- Versioning/ETag and conditional updates.
- Higher-version event wins when an **authoritative sequence** exists; never use unsynchronized system clocks as an oracle.

No single model fits every organization; what matters is a **verifiable decision rule**, rather than letting a mapper arbitrarily pick whichever data arrived last.

### 26.3. Mapping Registries Also Have a Lifecycle

When mapping external customer IDs to internal IDs, the registry must handle **creation, changes, expiration, merges/splits, bad mappings, and audits**. An existing mapping record does not mean it remains valid forever. Design TTL/versioning/history according to business impact and reconciliation needs.

## 27. Boundary Observability: Tracing, Auditing, and Reconciliation

Every integration incident becomes harder when you cannot trace which command and events an external request produced:

```text
requestId=req-77
correlationId=corr-ERP-001
tenant=tenant-A
sourceSystem=ERP-PARTNER
externalRefHash=...
operationId=op-44
mappingVersion=erp-orders-map-v3
domainOrderId=ord_83a
outcome=OrderCreated
httpStatus=201
processingTimeMs=...
```

These are **illustrative telemetry fields**, not a standard logging schema. Never log raw access tokens, customer addresses, payment details, or full request bodies. Hashing references reduces direct exposure, yet carries guessing risks for small value spaces; apply appropriate PII policies.

### 27.1. Distinguish Request ID, Correlation ID, Idempotency Key, and Trace ID

| Identifier | Purpose | Common Mistake |
| --- | --- | --- |
| `requestId` | Identifies a specific HTTP request/response. | Using it as a business key. |
| `correlationId` | Links multiple workflow steps across systems. | Trusting an Internet-supplied header as authorization identity. |
| `traceId` | Distributed tracing across services. | Exposing sensitive data in baggage/span attributes. |
| `idempotencyKey` | Identifies a logical operation for safe retries. | Generating a new key on each attempt. |
| `externalOrderId` | Partner business reference within namespace. | Using as globally unique without tenant. |
| `OrderId` | Provider resource identity. | Treating it as a bearer access capability. |

Never collapse all of these into a single `transactionId` used interchangeably across logs, mappings, authorization, and retries.

### 27.2. Which Metrics Help Catch Mapping Bugs?

- Rate of `INVALID_EXTERNAL_REFERENCE` by source/version.
- Count of quarantined unknown external statuses.
- Count of request mapping validation failures.
- `409` duplicate errors by tenant/source, without attaching raw IDs to metric labels.
- Resolver cache hit/miss/stale rates, p95/p99 latency.
- Downstream timeouts/unknown outcomes and reconciliation backlog.
- Idempotency replays/conflicts, duplicate event suppression.
- Deserialization failure rates per external schema version.
- Outbox lag and delivery retries, orphaned operations.
- Count of unauthorized mapping attempts and cross-tenant denials.

### 27.3. Audits Are Facts, Not Debug Logs

When a request alters monetary amounts or statuses, the system may need an audit trail: actor, before/after business state, source evidence, mapping version, and reason. Audit records require access control, integrity, and retention. Never rely on raw debug logs (easily rotated away, leaking PII, or lacking semantics) as the sole source for financial reconciliation.

## 28. Testing the Translation Layer at Multiple Levels

A sound testing strategy progresses from pure transformations to real behavior:

```mermaid
flowchart TD
    A["Unit tests: pure field/type mapping"] --> B["Application tests: resolver & business outcomes"]
    B --> C["HTTP contract tests: DTO, status, headers"]
    C --> D["Provider/integration tests: DB, auth, concurrency"]
    D --> E["Cross-system tests: retries, events, fault injection"]
    E --> F["Observability & reconciliation in deployment"]
```

### 28.1. Unit Tests: Verifying Exact Mappings

A fixture suite should cover:

```text
External ID "000017" → preserves "000017"
External ID "17"     → preserves "17" (distinct reference from "000017")
quantity 2           → PositiveQuantity(2)
quantity 0/-1/1.5    → reject, do not auto-correct
unitPriceMinor 125000 VND → Money(VND, 125000)
unitPriceMinor unsafe number → reject or use published string codec
local date "2026-12-02" → LocalDate(2026-12-02)
local date "2026-02-30" → reject calendar-invalid
null vs missing PATCH field → Clear vs Unchanged
unknown ERP status 25 → explicit error/quarantine, never default to Confirmed
```

### 28.2. Property-Based Tests: Rules Independent of a Single Fixture

For mappings designed to be validly reversible:

```text
For every valid external ID string s:
  serialize(parseExternalReference(s)) = s

For every representable Money(currency, minorUnits):
  decode(encode(money)) = money

For every supported enum mapping:
  no unmapped external value is silently treated as a success state
```

These invariants apply only when **the mapping is defined to be reversible**. Folding multiple external statuses into one domain state is not a bijection; do not write `decode(encode(x))=x` tests where the contract intentionally drops information. Instead, test that the information loss is intentional, documented, and does not impair required recovery decisions.

### 28.3. Application Tests: Resolution and Authorization

Test the resolver for:

- External customer in the right tenant → resolves to trusted internal ID.
- Same external code in a different tenant → resolves to a different ID or denied per policy.
- Non-existent reference → clear outcome, never auto-created.
- Resolver timeout → `Unavailable/OutcomeUnknown`, never turned into NotFound.
- Customer disabled after mapping was cached → check status/permissions at the right layer.

### 28.4. Contract Tests: Shape Alone Is Insufficient if Semantics Are Wrong

HTTP tests check statuses, headers, bodies, Problem Details, unknown fields, null/absent, version-specific responses, and conditional behavior. For provider/consumer contracts, include the exact business statuses clients depend on. If a test only checks `status is string`, a server returning `"cancelled"` for a confirmed order still passes erroneously.

### 28.5. Integration Tests: Testing Transactions and Real Transport

Essential tests:

1. Two concurrent POSTs with the same `(tenant, externalRef)` → never create two orders.
2. Same idempotency key and fingerprint → no duplicate side effects.
3. Same key with different payload → conflict per contract.
4. DB commits, then response is lost → retry returns the right operation.
5. Duplicate outbox publish → consumer deduplicates by event ID.
6. Out-of-order events → state transitions do not regress incorrectly.
7. Stale `If-Match` → `412`, no overwrite.
8. Tenant B token reading Order A → denied without leaking state.
9. Both v1 and v2 responses accurately reflect business state per their respective contracts.
10. Quotas/timeouts/retries never cause mappers or workers to consume unbounded resources.

## 29. Multi-System Boundary Test Matrix

| Category | Scenario | Expectation |
| --- | --- | --- |
| JSON types | Integer sent as string or float | Validation rejects or decodes per explicit contract. |
| Null vs absent | PATCH missing field vs null field | Distinguishes Unchanged/Clear per media type. |
| Mass assignment | Caller sends non-contract `status`, `riskScore`, `tenantId` | Does not update server-owned fields; rejects/ignores per policy. |
| Customer ID | Two tenants use same `CUST-009` | Never resolves cross-tenant. |
| Opaque reference | `"000017"` and `"17"` | Never merged into one. |
| Money | Invalid currency, unsafe integer, negative | No silent rounding or conversion. |
| Decimal rounding | Price requires scaling/rounding per business rule | Domain stays accurate, no float drift. |
| Date-only | `2026-02-30` or timezone offset | Rejects non-existent date; never turns local date into UTC instant. |
| Enum | Unknown ERP status | Never auto-maps to business success. |
| State transition | Shipping completed but stale status arrives later | Never reverts order back to Draft. |
| Error | DB unique violation | `409` + stable code, no table/index leak. |
| Auth | Valid token targeting another tenant's resource | Access/data disclosure blocked. |
| Missing scope | Caller lacks `orders:create` | Order creation use case does not run. |
| Idempotency | Replay same key/body | Stable result, single logical effect. |
| Business key | Different keys with same externalRef | Protected by unique constraint. |
| Outage | Customer resolver timeout | Never mapped to definitive "customer absent." |
| Reconciliation | Response lost after commit | Lookup/retry creates no new order. |
| Outbox | DB commits, publish worker crashes | Event persists for republishing after recovery. |
| Duplicate event | Two deliveries with same eventId | Shipment not duplicated. |
| Event ordering | Older event version arrives after newer | Never overwrites state backward. |
| Cursor | Preserves filter/sort/tenant and validator | Next page stays within scope and contract. |
| Cache | Different caller/tenant/version | Cached responses never leak. |
| V1/V2 | Two DTO shapes, same domain view | Each version preserves promised semantics. |
| Streaming | Slow-reading client, cursor over many rows | Bounded buffers, cleanup on abort. |
| Observability | Mapper failure | Correlation/audit sufficient for investigation, no secret logs. |
| Contracts | Provider changes error code/status | Consumer contract catches breaking behavior. |
| Performance | One thousand orders with customer names | No unbounded N+1 downstream calls. |

### 29.1. Do Not Just Compare Output JSON While Skipping Authorization

A mapper unit test running on an object already fetched from the database will not catch a controller that queried **another tenant's order**. Tests must exercise authentication, application scope, and real repository filters where appropriate. Likewise, a well-formed API response does not prove an order committed or an event emitted exactly once.

### 29.2. Syncing with OpenAPI Versions

If v1 `totalMinor` is an integer while v2 returns a string to support large values, SDK tests for each version must preserve exact numbers; never cast via `Number(...)` in the v2 adapter merely to reuse an old domain method. Contract tests must verify both request serialization and response deserialization.

## 30. Common Anti-Patterns and Fixes

| Anti-pattern | Why it is dangerous | Fix |
| --- | --- | --- |
| **Controller returns ORM entity directly** | Leaks fields, SQL schema changes break API, serialization cycles. | Outbound DTO with allowlist and presenter. |
| **V1 DTO leaks deep into domain** | Domain coupled to API version and field names. | DTO → typed command at the boundary. |
| **Mapper calls multiple services silently** | N+1 queries, hidden timeouts, impure tests. | Resolve/batch in application use case. |
| **Catch-all null/default success** | Timeouts/unknown statuses treated as absent/succeeded. | Explicit outcome/error variants, fail safely. |
| **Copy tenantId from request body** | Cross-tenant access and privilege escalation. | Trusted principal + authorization. |
| **Use external ID as global internal PK** | Collisions, reassignments, structure leaks. | Scoped external-reference mapping. |
| **Use float/double for all money** | Precision, rounding/currency drift. | Money value object, explicit unit/scale. |
| **Treat every time as ISO string** | Confuses LocalDate/Instant/timezones. | Typed temporal semantics. |
| **Switch enum default = Confirmed** | Unknown statuses dangerously turn into success. | Quarantine/explicit error/versioning. |
| **Return raw DB exceptions to clients** | Leaks internals, unstable codes. | Application error → Problem Details mapper. |
| **Share one mapper across all API versions** | V2 changes break v1, messy conditionals. | Versioned mappers/presenters. |
| **Put HTTP status codes in domain** | Domain coupled to REST. | Domain outcomes; adapter picks HTTP status. |
| **Publish event via HTTP inside DB transaction** | Dual-write bugs and timeout ambiguity. | Outbox/async dispatch/reconciliation. |
| **Change idempotency key per retry** | Duplicate side effects. | Stable logical operation identity and server dedup. |
| **Silently normalize invalid values** | Alters caller intent; corrupts data. | Validate/reject or normalize per contract. |
| **Cache mappings without tenant scope** | Duplicate IDs cause data leaks or wrong customers. | Tenant/source-aware keys, invalidation. |
| **Enable streaming while buffering into an array** | Peak RAM remains O(n). | End-to-end backpressure and bounded batches. |
| **Mapper holds all business policies** | "God Mapper," fragmented transactions and rules. | Place invariants in domain/application layers. |

### 30.1. Renaming a Class Does Not Fix Wrong Boundaries

Renaming a controller `AntiCorruptionLayer` while still binding raw JSON to an ORM entity, retrying infinitely, and returning stack traces still leaves the architecture broken. Evaluate based on **data ownership, dependency direction, and failure behavior**, not folder or class names.

### 30.2. Avoid Premature Abstraction

For a small internal API, creating dozens of interfaces just to map `name` ↔ `name` makes code harder to follow. Start with a clear, testable mapper; split out resolvers/adapters when I/O, multiple versions, semantic gaps, or multiple external systems require integration.

## 31. Case Study: ERP Sends Orders, WMS Receives Shipments, and the Translation Layer Is Bypassed

### 31.1. Context

A platform receives orders from two ERP partners and sends fulfillment requests to a WMS:

```text
ERP A: orderNo "000017", status=20 (accepted)
ERP B: orderNo "000017", status=30 (allocated)

Order Domain: OrderId, CustomerId, Confirmed/Fulfilled
WMS: shipmentReference, dispatchStatus, deliveryWindow
```

An initial team wrote the controller as:

```typescript
// Anti-pattern: blindly trusting and assigning all properties.
async function postOrder(req: Request, db: OrderDatabase) {
  const order = await db.orders.create(req.body);
  await fetch("https://wms.example/shipments", {
    method: "POST",
    body: JSON.stringify(order)
  });
  return { status: 201, body: order };
}
```

**This is intentionally unsafe pseudocode**, lacking auth/error handling and unsuitable for deployment. Issues:

1. Two ERPs sharing `orderNo` cause collisions due to missing source/tenant scoping.
2. The body can contain self-declared `tenantId`, `status`, `price`, or `riskScore`.
3. ERP status 20 is treated as Confirmed even though stock is not reserved.
4. The raw DB entity goes straight to the WMS, exposing unnecessary internal fields.
5. The WMS HTTP call runs immediately after insert without a transaction/outbox, allowing the DB to commit while the WMS misses the request.
6. If the WMS accepts the request but the HTTP response drops, retries can create two shipments.
7. `req.body.externalOrderId` gets coerced to number 17 in one processing path, losing `"000017"`.
8. Returning the raw entity can leak internal risk scores, versions, or PII.
9. Does not distinguish a non-existent reference from a Customer Service timeout.
10. Changing a DB column or domain status immediately breaks the API/partners.

### 31.2. Reorganizing the Architecture

```mermaid
flowchart LR
    EA["ERP A"] --> GA["Public API v1"]
    EB["ERP B"] --> GA
    GA --> MP["Partner-specific DTO mapping"]
    MP --> RES["Scoped identity resolution"]
    RES --> UC["PlaceOrder Use Case"]
    UC --> DOM["Order Domain"]
    DOM --> OUT["Order + Outbox commit"]
    OUT --> PUB["Event publisher"]
    PUB --> WM["WMS ACL & shipment request"]
    UC --> PRES["Response presenter v1"]
    PRES --> GA
```

**Step 1 — Contract and security.** Publish `CreateOrderRequestV1` containing only caller-writable fields. Authenticate the caller, scope tenant/source from trusted claims, and validate body/rate/size.

**Step 2 — Identifiers.** Store `(tenantId, sourceSystem, externalOrderId)` and map to internal `OrderId`; preserve leading zeros. Resolve the customer within the right tenant.

**Step 3 — Money/date/state semantics.** Create `Money` with currency + exact amount, `LocalDate` for delivery date, and translate ERP statuses into permitted commands/events. Code `accepted` does not automatically become confirmed without reservation proof.

**Step 4 — Domain transaction.** Verify order invariants, price source, uniqueness, idempotency, and customer authorization. Write `Order` + `OutboxEvent` in the same transaction where appropriate.

**Step 5 — Send to WMS via a dedicated ACL.** Map `OrderConfirmed` to `CreateShipmentRequest` with event ID/idempotency and recovery. WMS statuses are translated into separate facts for domain processing rather than blindly overwriting `OrderStatus`.

**Step 6 — HTTP presenter.** Map results to `201` + resource ID, `409` duplicate, `422` invalid data, `503/202` depending on operation state; withhold private DB fields from partners.

**Step 7 — Observability/reconciliation.** Record correlation, source/tenant scope, mapping version, outbox lag, and reconciliation jobs for operations with unknown outcomes.

### 31.3. Why Not Wrap Everything in One Global Transaction?

The ERP, Order DB, and WMS have separate technologies and ownership boundaries; requiring an end-to-end ACID transaction is difficult or impossible. The use case can guarantee a **local transaction** and achieve **eventual consistency** via outbox/saga/compensation. The API contract must clarify that `201` means the Order resource was created, **not necessarily** that the WMS shipment finished processing. If "accepted for later processing" is needed, `202 + operation monitor` may fit better—which is a protocol/behavior decision.

### 31.4. Distinguishing Technical Success from Business Success

```text
HTTP 201 order created:
  Order persisted with valid invariants
  WMS fulfillment may still be pending

HTTP 200 GET /operations/OP-9:
  GET succeeded; body.status may be failed

WMS HTTP 200:
  Response received; inspect business status if specified by its contract
```

Do not declare "shipment delivered" simply because an HTTP `200` came back from a WMS status API. All parties must know the **guaranteed postconditions** at each point.

### 31.5. Acceptance Tests

A sound acceptance test suite:

- ERP A and B both submit `"000017"` → two references remain distinct.
- ERP A resends the same key after a lost response → no duplicate order/shipments created.
- Invalid price/currency → order is not silently committed.
- Unknown ERP status → quarantined/errored per policy.
- Customer Service timeout → never turned into NotFound or auto-created customer.
- Tenant B token attempts to read Order A → denied.
- DB commits, publisher crashes → outbox remains, event retries idempotently.
- Duplicate WMS event → same order is not shipped twice due to event retry.
- New domain field/DB schema refactor → API v1 response leaks no extra internal data outside contract.
- New outbound status/event version → WMS adapter tests detect drift before release.

## 32. Decision Process When Designing a Translation Layer

When designing an API between two systems, start with six questions in order:

### 32.1. What Is the External Commitment?

Write down:

```text
Request:
  method/path/media type/headers
  required vs optional vs null
  IDs, units, enums, timestamps
  authentication and idempotency requirements

Response:
  success status/body/headers
  error status/type/code
  pagination/caching/consistency semantics
  compatibility and version guarantees
```

**Without a clear contract, do not rush into writing a mapper**, because every "similar" field will be converted based on assumptions.

### 32.2. Who Is the Authoritative Source?

For each business attribute, mark the owner: caller, Order Domain, Customer Service, Pricing Service, Payment Service, or WMS. A consumer-supplied field is not automatically authoritative, especially money, status, tenant, or timestamps.

### 32.3. Is the Difference Purely Structural or Semantic?

| Case | Approach |
| --- | --- |
| `snake_case` ↔ `camelCase` | Serializer/pure mapper usually suffices. |
| `"000017"` ↔ internal `OrderId` | Scoped reference resolver. |
| `125000 minor VND` ↔ Money | Typed conversion with unit and validation. |
| ERP `accepted` ↔ domain `Confirmed` | Review business postconditions; may need a workflow, not a rename. |
| DTO v1/v2 differ in fields for same use case | Versioned boundary mappers/presenters. |
| External event arrives late with duplicates | Event ACL + version/ordering + idempotent processing. |

### 32.4. Decide What to Do When Mapping Is Impossible

A translation **lacking sufficient data** can return `UnsupportedMapping`, `ReferenceNotFound`, `TemporarilyUnavailable`, or `OutcomeUnknown`. Never silently pick a default business state. If the payload is valid but needs deferred processing, create an asynchronous operation per contract; if it cannot be processed safely, reject with a clear error code.

### 32.5. Decide Where Errors, Retries, and Transactions Live

- **Pure mapper:** deterministic data/type conversion, no I/O.
- **Resolver/application service:** reads data sources, checks permissions, coordinates use cases.
- **Domain:** invariants and transitions.
- **Persistence/integration adapters:** DB constraints, external client/protocol quirks.
- **API presenter:** status/body/headers and public error contract.
- **Infrastructure policy:** retry budgets, circuit breakers, tracing/metrics.

Some cross-cutting concerns span layers, yet every decision needs a clear owner and data source.

### 32.6. Validate with Tests and Telemetry

Before release, answer:

1. Does the mapping preserve exact meaning on round-trip or when information loss is intentional?
2. Are invalid/unknown/unauthorized inputs rejected safely?
3. Do retries after timeouts multiply side effects?
4. Do API statuses/errors/headers match the active contract?
5. Do mappers or resolvers introduce N+1 queries, cache leaks, or memory/CPU amplification?
6. Are reconciliation criteria and per-operation/source troubleshooting capabilities in place?

## 33. Practice Exercises

**Exercise 1 — Layering.** What are the four types: `CreateOrderRequestV1`, `PlaceOrderCommand`, `OrderAggregate`, and `OrderRecord`? Why not use a single class for all four by default?

**Exercise 2 — ACL.** Does ERP `accepted` always equal Order Domain `Confirmed`? When is an ACL needed rather than renaming an enum?

**Exercise 3 — Trusted tenant.** The caller sends `tenantId:"tenant-B"`, but the bearer token belongs to tenant A. Which tenant should the application use case use?

**Exercise 4 — External ID.** ERP A and ERP B both send `externalOrderId:"000017"`. Should they be treated as one order or two? What decides this?

**Exercise 5 — Leading zeros.** What reconciliation bugs can occur when mapping `"000017"` → number `17`?

**Exercise 6 — Money.** The client sends `unitPriceMinor:125000` and `currency:"VND"`. Why does the domain need `Money` rather than just a `number`?

**Exercise 7 — Authoritative price.** The client submits a price lower than the catalog price. Should the mapper write that price straight into the order?

**Exercise 8 — int64.** An external amount reaches 9,007,199,254,740,993 minor units. Why does using a JavaScript `number` risk inaccuracy?

**Exercise 9 — Date-only.** Is `requestedDeliveryDate:"2026-12-02"` equal to `2026-12-02T00:00:00Z`?

**Exercise 10 — Timestamp.** Do `09:00+07:00` and `02:00Z` on the same date represent the same instant? If sorting by instant, is raw string comparison safe?

**Exercise 11 — New enum.** The ERP adds `partially_allocated`. Should the mapper default to `Confirmed` to avoid errors?

**Exercise 12 — Null vs absent.** Under `application/merge-patch+json`, how do an omitted `deliveryNote` and `"deliveryNote":null` usually differ?

**Exercise 13 — PUT/PATCH.** Is it safe to reuse one generic partial mapper for both PUT and PATCH without documenting semantics?

**Exercise 14 — Mass assignment.** The JSON request includes `status:"fulfilled"` even though the user is only creating an order. What are the risks and defenses?

**Exercise 15 — Response leak.** A controller serializes the entire `OrderAggregate` containing `internalRiskScore`. What should be done?

**Exercise 16 — HTTP error.** A DB unique constraint throws `ConstraintViolation(orders_tenant_ref_key)`. Should that raw error be returned to the client?

**Exercise 17 — Error taxonomy.** Why shouldn't `CustomerNotFound`, `CustomerResolverTimeout`, and `CustomerUnauthorized` all be mapped to `null`?

**Exercise 18 — Retry.** A client POSTs an order, the server commits successfully, but the response is lost. Should the client generate a new `Idempotency-Key` or keep the old key?

**Exercise 19 — Two keys.** The same `externalOrderId` is sent with two different idempotency keys. Is key-based idempotency alone enough to protect business uniqueness?

**Exercise 20 — Outbox.** The DB commits, but publishing the event to the WMS fails. How does Transactional Outbox help? Does it guarantee end-to-end exactly-once?

**Exercise 21 — Fact vs command.** Upon receiving `shipment.dispatched` from the WMS, should it be translated straight into a `DispatchShipment` command calling the WMS again?

**Exercise 22 — HTTP 200.** The WMS returns `HTTP 200` for `GET /shipments/SHP-1` with body `status:"failed"`. Did the shipment action succeed?

**Exercise 23 — V1/V2.** The domain renames an internal enum from `Confirmed` to `ReadyToShip`. Must public v1 `status` change?

**Exercise 24 — Public compatibility.** V2 changes integer `totalMinor` to string `total.amount`. Why shouldn't the shape be silently altered on v1?

**Exercise 25 — Query cost.** Mapping 1,000 orders, calling Customer Service per row to get the name. What performance problems can arise?

**Exercise 26 — Cursor.** Why does a mapper converting `nextCursor` into an opaque string not automatically prevent missing/duplicate records while the table changes?

**Exercise 27 — CDC.** A consumer test with a mock reads `id/status` properly. Does that prove the real provider enforces authorization and transactions?

**Exercise 28 — Cache mapping.** A resolver cache key uses only `externalCustomerCode`, without tenant. What is the risk?

**Exercise 29 — Timeout.** Calling the ERP encounters a connection reset after sending the body. Should it be mapped to a definitive "ERP rejected request"?

**Exercise 30 — Event dedup.** An outbox publisher resends the same `order.created` after losing an ACK. What must the WMS consumer do?

**Exercise 31 — Audit.** Do `requestId` and `idempotencyKey` serve the same function? Why distinguish them?

**Exercise 32 — Architecture choice.** One internal service shares fields with the domain; a legacy ERP has distinct status codes and frequent timeouts. Do both require equally complex ACLs?

<details>
<summary>Suggested Answers</summary>

1. In order: external DTO, application command, domain aggregate, and persistence record. They have different owners, lifecycles, validations, and schemas and change independently; one single class couples all boundaries together.
2. No. `accepted` may not yet have reserved inventory or satisfied the business postconditions of Confirmed. Review semantics, state machines, and potentially route through a separate workflow/ACL.
3. Tenant A from the trusted authentication context; never trust caller-declared `tenantId`. Operation/resource permissions must still be checked, not just picking the right ID.
4. They can be two orders if business uniqueness is scoped by `(tenant, source, externalRef)`. Contracts and data ownership determine this.
5. Loss of opaque identity, conflating two references, lookup/uniqueness bugs, and reconciliation errors; preserve as a string.
6. `Money` binds quantity with currency/units/precision/rounding; a bare number risks misinterpreting currency or mixing currencies.
7. Not automatically. Apply pricing ownership policy, reconcile, or reject discrepancies; never let callers overwrite authoritative prices via arbitrary DTOs.
8. Exceeding `Number.MAX_SAFE_INTEGER`, JS `number` cannot represent every integer accurately. Requires a string/precise wire contract and internal bigint/decimal handling.
9. No. It is a local date with no timezone; assigning UTC midnight can shift the delivery date and meaning.
10. Same instant. Lexical comparison of strings with differing offsets can be wrong; normalize/compare as temporal instants.
11. No. Unknown statuses require explicit handling (reject/quarantine/versioning) and workflow review, avoiding turning unknown states into success.
12. Missing field usually means "leave unchanged," while `null` means "delete member" under JSON Merge Patch; preserve the difference in the patch mapper.
13. No. PUT and PATCH have distinct HTTP semantics/formats requiring corresponding public contracts and validation.
14. Callers could force server-owned states. Use allowlisted request DTOs, reject out-of-contract fields per policy, auth, and domain invariants.
15. Use an outbound presenter/response DTO actively selecting fields per principal/resource scope; never serialize raw aggregates.
16. No. Translate into a domain/app duplicate outcome, then `409 + stable code` per contract; strip SQL/internal details.
17. These three conditions require different recovery paths: absent, unavailable, and denied; collapsing into null causes duplicate creation or improper leaks/blocks.
18. Keep the same logical idempotency key per scope/TTL, and query the operation if needed; never generate a new key because of a lost ACK.
19. Not sufficient. Requires a `(tenant, source, externalRef)` unique business constraint and concurrency protection.
20. Writing `Order + OutboxEvent` in a local transaction prevents dropping events on publish failure; a dispatcher retries. It does not automatically guarantee end-to-end exactly-once delivery/processing.
21. No. `shipment.dispatched` is an already-occurred fact; the domain should idempotently record the fact/transition, not emit another dispatch command.
22. Not necessarily. The HTTP GET succeeded, but the business status is failed. Read the response contract properly.
23. Not necessarily if external semantics still hold. The outbound mapper protects v1; if postconditions genuinely change, versioning/migration is needed.
24. V1 clients parse integers; changing types/shapes is breaking and requires v2 or an opt-in migration with tests.
25. N+1 downstream calls, increased latency/traffic/quota usage, and timeouts; batch/prefetch in the application query service, then run a pure mapper.
26. The mapper does not control DB snapshots/ordering; cursors also rely on consistent queries, sort keys, and dataset mutations. Data consistency protocols/reconciliation are needed.
27. No. Mocks test shapes/requests; provider integration, security, and transaction tests verify real behavior.
28. Two tenants sharing an external code get resolved to each other's customers, risking wrong orders and data leaks. Cache keys must be scoped by tenant/source with invalidation.
29. No. The outcome may have committed. Use `OutcomeUnknown`, operation lookup/retry per idempotency, and reconciliation.
30. Deduplicate by event ID/aggregate version, persist processed records durably, and guard the business action against repetition.
31. No. Request ID tracks a single HTTP attempt; idempotency key tracks a logical operation across retries. Mixing them breaks deduplication or tracing.
32. No. Simple boundaries can use pure DTO mappers; legacy ERPs with semantic gaps require resolvers, ACLs, retries/reconciliation, and versioning. Complexity follows risk, not architectural labels.

</details>

## 34. Pre-Release Checklist for Evaluating a Translation Layer

1. **Context:** Are both bounded contexts and the public API boundary clearly defined?
2. **Contract:** Are request/response/status/headers/media types and compatibility properties published?
3. **Ownership:** Does each field have an owner/source of truth; are caller-declared prices, statuses, and permissions untrusted?
4. **Inbound validation:** Are parsing, schemas, lengths/depths/sizes, enums, and unknown fields checked before the use case?
5. **Trusted identity:** Do tenant/principal/scopes come from authentication context rather than untrusted JSON bodies/headers?
6. **Authorization:** Are object/field-level permissions and data-access tenant isolation enforced at authoritative boundaries?
7. **Identifiers:** Are external IDs separated from internal IDs, uniqueness scoped, and leading zeros preserved?
8. **Customer/reference resolution:** Are resolution rules, invalidation, and missing/unavailable/denied states distinguished?
9. **Money:** Are currency, minor/major units, precision, overflow, rounding, and authoritative pricing clear?
10. **Time:** Are date-only, local time, instant, timezone/offset, precision, and timestamp authority clear?
11. **Enums:** Do unknown values avoid defaulting to business success; have mappings had business review?
12. **PATCH semantics:** Are missing/null/clear and JSON Merge Patch/JSON Patch/PUT distinguished?
13. **Commands:** Do application commands carry intent and trusted context without raw HTTP/ORM semantics?
14. **Domain invariants:** Are state transitions and validations transactional and backed by business sources of truth?
15. **Errors:** Are domain outcomes mapped to stable HTTP codes/Problem Details without leaking internal exceptions?
16. **Success:** Does `201` mean resource created and `202` mean accepted for processing, with accurate postconditions?
17. **Response projection:** Are only authorized, version-appropriate fields returned without directly serializing domain entities?
18. **Idempotency:** Are logical operation keys scoped/fingerprinted/TTL-bound with replay and concurrent request handling?
19. **Business uniqueness:** Do DB constraints/transactions prevent duplicates across different keys?
20. **Downstream failures:** Are timeouts/lost ACKs kept as unknown outcomes when definitive proof is absent?
21. **Retry policy:** Are budgets/backoff/circuit breakers configured without blindly retrying operations with side effects?
22. **Outbox/events:** Are domain events separated from integration events, with DB/event dual-writes handled?
23. **External messages:** Are fact/command, event ordering, dedup, schema versions, and WMS/ERP ACLs clear?
24. **Consistency:** Under changing data or eventual consistency, does the API promise only what it can enforce?
25. **Pagination:** Are sort/filter/tenant/cursor properly bounded with stable ordering and page completion?
26. **Caching:** Are cached external mappings/responses isolated by tenant with policy-driven TTL/validation?
27. **Performance:** Do mappings avoid N+1 I/O, unbounded memory, object expansion, or slow streaming?
28. **Versioning:** Are v1/v2 DTOs/presenters independent without pulling API version flags into the domain?
29. **Testability:** Are pure mappers, application use cases, HTTP contracts, DB/concurrency/security, and E2E faults tested?
30. **Observability:** Are mapping versions/sources, correlation, operation states, audits, and reconciliation sufficient for investigation?
31. **Privacy:** Do logs, errors, events, external references, and responses avoid leaking secrets/PII beyond permissions?
32. **Unknown mappings:** Is unrecognized data never silently coerced, instead using reject/quarantine/recovery?
33. **Compatibility:** Are consumer-driven contracts, OpenAPI diffs, and deprecation/sunset plans in place when needed?
34. **Right-sized design:** Is the translation layer split by responsibility—neither a "God Mapper" nor useless abstractions?
35. **Business correctness verification:** Do tests verify actual state, side effects, and data consistency rather than only JSON parsing/HTTP 2xx?

## 35. References and Key Takeaways

- [Eric Evans — Domain-Driven Design](https://www.domainlanguage.com/ddd/): concepts of bounded contexts, ubiquitous language, and Anti-Corruption Layers. This is foundational reading on modeling, not an HTTP standard.
- [Martin Fowler — Anti-Corruption Layer](https://martinfowler.com/bliki/AntiCorruptionLayer.html): rationale for using a translation layer to protect domain models when integrating external systems.
- [Alistair Cockburn — Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/): Ports and Adapters, decoupling the domain from UI/DB/transport.
- [Chris Richardson — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox): handling database and message-publishing dual writes, along with limits of at-least-once delivery.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, statuses, representations, authentication-related responses, conditional requests, and idempotent method principles.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error notifications and application extensions.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): semantics of `null` and missing fields in merge patches.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `add/remove/replace/move/copy/test` operations for patch documents.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): how PATCH expresses partial modifications via patch document formats.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): timestamps expressing time/offset; never substitutes for the business meaning of local dates.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request/response contracts, schemas, headers, security schemes, and versioned documentation.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): required/optional, nullable unions, and constraints for JSON payload validation.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization, unrestricted property access, and resource consumption.
- [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html): why not to bind requests directly to domain/persistence models; allowlists and DTO design.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authorization, validation, API errors, logging, and headers.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): further reading on authoritative data sources, distributed failures, consistency, messages, and reconciliation.

**Key takeaway:** At a **multi-system boundary**, JSON/HTTP contracts and domain models typically differ not only in field names, but also in **business language, ownership, identifiers, statuses, money, time, and failure recovery**. A proper translation layer serves to **understand and protect meaning**, not merely copy data:

- **Inbound:** accept the exact contract, authenticate/authorize, and convert external DTOs into commands with trusted context; resolve references and enforce invariants only in layers with sufficient data.
- **Outbound:** translate domain outcomes into committed public representations/statuses/errors without leaking internals, preserving versioned compatibility.
- **Between systems:** use ACLs/ports/adapters to protect bounded contexts; handle idempotency, unique references, outbox, retries, events, and uncertain states through explicit workflows.
- **During evolution:** change DTOs/mappings at the boundary if only representation changes; if business semantics change, review domain policies, contract versions, and migrations. Never assume mappers can hide every breaking change.
- **For reliability:** test not only wire contracts, but also permissions, transactions, concurrency, lost ACKs, eventual consistency, and data completeness; observe mappings/reconciliation in live operations.

A good integration API **neither forces partners to understand your domain or database structure, nor forces your domain to live by partner status codes**. It establishes an understandable, testable, and accountable translation path between systems—while upholding every promise made to consumers.
