# Reducing Coupling with a Storage-Independent Exchange Data Model

An order management system has an API `GET /v1/orders/{orderId}` for a mobile app, shipping partners, and customer support services. Initially, all orders are stored in a single `orders` table with columns `id`, `customer_id`, `state_code`, `total_minor`, and `created_at`. After one year, the company extracts payments into a Billing Service, moves order status to a workflow engine, and changes the database primary key.

If the API response is generated directly from a database row or an ORM entity, internal changes can force all clients to fix their parsers, rename fields, change how they interpret statuses, and even change IDs. This is **unnecessary coupling**: partners want to know what an order contains and what state it is in, not which database table the business uses to store the data.

The solution is to design an **exchange data model** (*exchange model*, *API representation*, *DTO*) as a stable contract at the system boundary. A mapping layer transforms between internal data and the public model. Consequently, storage schemas, table relationships, ORMs, and service structures can evolve without automatically becoming breaking changes to the API contract.

This lesson belongs to the **Designing APIs at Multi-System Boundaries** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. Following the goal of building a foundation for designing APIs as communication contracts between systems, the lesson focuses on the request-response model, data types, and HTTP, while considering security, reliability, performance, and compatibility when multiple systems exchange data together.

After this lesson, you will be able to:

- Distinguish between a **storage schema**, an **internal business model**, and an **API exchange model**.
- Design representations that do not leak accidental constraints of tables, ORMs, and source systems.
- Choose IDs, statuses, currency units, timestamps, nullables, and linked lists with stable semantics.
- Build a transformation layer with authorization checks, source-of-truth rules, and consistency guarantees.
- Evolve databases/ERPs/CRMs while preserving existing client contracts.
- Identify risks of mass assignment, PII leakage, N+1 queries, improper caching, and slow aggregated data.
- Test schemas, mappings, behavior, versioning, and migrations at the integration boundary.

## 1. The Real Problem: Clients Get Pulled into Storage Decisions

Consider an API that responds directly using the table structure:

```json
{
  "id": 184752,
  "cust_fk": 3519,
  "state_cd": "P3",
  "gross_minor_vnd": 1290000,
  "created_ts": "2026-11-27 09:45:00",
  "deleted_flag": 0,
  "row_version": 17
}
```

This payload reveals many internal details:

- `id` is a numeric database primary key, which may not be stable during data merges/migrations.
- `cust_fk` is a foreign key, not necessarily a public customer identifier.
- `state_cd: "P3"` is a storage-specific status code, forcing clients to understand an internal code table.
- `gross_minor_vnd` ties the field name to a specific unit and storage policy.
- `created_ts` lacks a timezone, easily causing bugs when systems are distributed across multiple regions.
- `deleted_flag` and `row_version` are storage metadata, not necessarily intended for API consumers.

Suppose the database team renames the `gross_minor_vnd` column to `amount_minor` and moves status to an `order_state_history` table. If the API serializes the entity directly, clients may have to update even though the **"read order" business operation has not changed at all**.

A more stable exchange model:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Clients are promised clear meanings:

- `orderId` is a public and stable resource identifier.
- `status` belongs to a documented set of business values.
- `total` carries the amount along with an explicit unit/currency.
- `createdAt` is an instant with a defined timezone.
- Storage metadata is not leaked just because the entity has those columns.

**Key point:** The exchange model is determined by consumer needs and business semantics; the storage schema is determined by write needs, query patterns, constraints, and internal optimizations. The two models may share a few fields, but **should not be forced to be identical**.

## 2. Three Different Models Within the Same Application

| Model | Responsibility | Who owns it? | Examples |
|---|---|---|---|
| **Persistence model** | Storage, indexes, FKs, transactions, ORM mapping | DB/data-owning service | `orders.state_cd`, `payment_records` |
| **Domain/application model** | Rules, value objects, invariants, workflows | Domain/service | `Order`, `Money`, `PaymentStatus` |
| **Exchange/API model** | Data and semantics that other systems are allowed to rely on | API contract owner | `OrderResponse`, `CreateOrderRequest` |

Some small applications do not need three separate physical sets of classes, yet the three **responsibilities** remain distinct. The more independent consumers, data sources, or differing deployment cycles there are, the more valuable separating these boundaries becomes.

### 2.1. Read and Write Flows

```mermaid
flowchart LR
    C["Client / Partner"] --> H["HTTP API contract"]
    H --> V["Auth + request validation"]
    V --> A["Application / domain rules"]
    A --> R["Repositories / adapters"]
    R --> DB[("DB / CRM / ERP / Billing")]
    A --> M["Response mapper / projection"]
    M --> H
```

**Inbound flow**: request DTO → authentication and validation → command/domain operation → persistence or upstream calls.

**Outbound flow**: domain/read model → field selection and permission checks → response DTO → JSON/HTTP.

In real code, do not assume the mapper handles all security work on its own. Authorization often needs to be enforced from the moment data sources are selected, and field-level policies must continue to apply before constructing the response.

### 2.2. This Boundary Is a Contract, Not Just a Mapping Library

Splitting an `OrderEntity` class into an `OrderDto` and copying every field with the same name **does not automatically create independence**. If every time a DB column is added a DTO field is automatically added, or if the public response directly contains an internal enum, coupling remains.

Intentional decisions must be made:

- Which fields do consumers actually need?
- Which identifiers are guaranteed to remain stable?
- Which value semantics are appropriate across systems?
- Which data is allowed to be disclosed to which roles?
- When the DB schema changes, can the mapping preserve the API representation?
- When there are multiple sources of truth, who is responsible for consolidating them?

## 3. Forms of Coupling When Exposing the Storage Schema

| Coupling Type | Symptom | Consequence |
|---|---|---|
| **Structural** | Public fields share exact DB column names | Renaming/splitting/merging tables causes breaking changes |
| **Data type** | Public API uses DB-specific types or numeric FKs | Switching DB/ORM changes wire types |
| **Status code** | Clients know storage codes like `P3`/`S7` | Changing the workflow engine breaks clients |
| **Relationships** | Clients must traverse multiple tables or JOIN-like endpoints | N+1 calls, dependence on internal structure |
| **Ordering/keys** | Pagination uses row IDs with no stable meaning | Data migrations cause reordering/duplicates |
| **Security** | Entity serializer exposes all columns automatically | Leaks internal flags, PII, admin-only data |
| **Performance** | Response always loads the entire entity graph | Large payloads, N+1 queries, DB overfetch |
| **Deployment** | Clients must upgrade when schema migrations run | Impossible to deploy independently |
| **Semantics** | Same field, but unit, timezone, or status carries one DB's meaning | Consumers misinterpret business information |

An API coupled to the storage schema turns **internal optimization decisions into public integration obligations**. The highest costs usually appear later, once many partner clients are deployed and cannot all update on the same day.

## 4. Designing the Exchange Model from Use Cases, Not Column Lists

Before writing a DTO, ask:

1. Who is the consumer: web, mobile, shipping partner, accounting, dashboard, or another system?
2. What **decision does the consumer need to make** based on the response?
3. What data is mandatory to complete that decision?
4. Which fields have a clear source of truth and meaning?
5. What data is sensitive or prohibited from disclosure?
6. Which attributes can change rapidly and require dedicated freshness/consistency?
7. Which fields are expected to be extensible in the future?

For example, an order resource may serve multiple needs:

| Consumer | Needs to know | Should not be forced to know |
|---|---|---|
| Shopping app | ID, items, total, status, public timeline | DB FKs, fraud score, lock version |
| Shipping partner | Delivery ID, authorized receiving address, handover status | Payment details, cost price, full profile |
| Accounting system | Reference ID, monetary amounts, taxes, currency, vouchers | Session structure and cart state |
| Customer support | Summary, status, permitted actions | Credentials, internal risk information |

**One entity** does not always equal **one DTO for every consumer**. There can be distinct resource representations by operation, role, or purpose—with clear schemas/contracts to avoid over-fetching and data leakage.

### 4.1. Avoiding Both Extremes

**Extreme A — exposing ORM directly:** fast initially, but hard to change DB/schema and prone to data leaks.

**Extreme B — creating dozens of complex mapping layers that add no value:** increases maintenance cost, conversion bugs, and unnecessary latency.

Use **appropriate separation**: clear DTOs at the public boundary, tested mappings, and internal freedom to organize implementation. For very simple internal CRUD with a single consumer on the same deployment cycle, models may stay close; the decision should be **intentional**, not rigid coupling by default.

## 5. Example of Internal SQL vs. an Independent API Representation

### 5.1. Storage Schema Version A

Suppose a database has:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    public_id VARCHAR(40) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    state_cd VARCHAR(12) NOT NULL,
    total_minor BIGINT NOT NULL,
    currency_cd CHAR(3) NOT NULL,
    created_utc TIMESTAMP NOT NULL
);
```

This is a **hypothetical illustrative schema**, not a recommendation portable across every DB. Actual timezone/timestamp conventions depend on the database driver and storage mechanism. Some database engines support timestamp-with-timezone and others do not.

The API needs to return:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "createdAt": "2026-11-27T02:45:00Z"
}
```

Explicit mapping:

| Storage A | Domain/API | Rule |
|---|---|---|
| `orders.public_id` | `orderId` | Opaque public ID, do not use DB primary key |
| `orders.state_cd = P3` | `status = paid` | Mapped according to business semantics |
| `orders.total_minor` | `total.amountMinor` | Minor unit of the currency, do not convert implicitly |
| `orders.currency_cd` | `total.currency` | ISO currency code, validate |
| `orders.created_utc` | `createdAt` | Serialize as an RFC 3339/ISO 8601 instant with offset |
| `orders.customer_id` | Not returned | Used internally only for scope/permission checks |

### 5.2. Storage Schema Version B

After splitting the system, the data is reorganized:

```sql
CREATE TABLE order_headers (
    internal_id UUID PRIMARY KEY,
    external_order_key VARCHAR(40) NOT NULL UNIQUE,
    account_ref UUID NOT NULL,
    lifecycle_state VARCHAR(20) NOT NULL,
    opened_at_utc TIMESTAMP NOT NULL
);

CREATE TABLE order_amount_snapshots (
    order_internal_id UUID NOT NULL,
    revision BIGINT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    PRIMARY KEY (order_internal_id, revision)
);
```

Billing and fulfillment also have their own services/DBs. **The public response can remain unchanged** if the projection layer knows how to join snapshots and translate `lifecycle_state` into the committed values.

```mermaid
flowchart LR
    C["Consumer: GET /v1/orders/ord_7H2K9"] --> API["Order API v1 contract"]
    API --> MAP["Stable OrderResponse projection"]
    MAP --> A["Storage A: orders row"]
    MAP --> B["Storage B: header + amount snapshots"]
    MAP --> S["Billing / Fulfillment services"]
```

Branches A/B represent **architectural options or migration phases**, not an implication that a single request always needs to read both A and B. During rollout, there must be routing and source-of-truth mechanisms to avoid joining mismatched revisions.

### 5.3. What Can Change Without Changing the Contract?

You can rename columns, split tables, normalize data, optimize indexes, move from one DB to another service, or replace an ORM **when**:

- Public fields retain the same meaning and types.
- Public IDs remain stable.
- Returned statuses follow the old business rules.
- Authorization, visibility, and private data are not altered unintentionally.
- Freshness/consistency meets at least the committed contract guarantees.
- Statuses/headers/errors/retry semantics are not silently altered.
- Performance and SLOs do not degrade beyond acceptable thresholds.

**Schema independence does not mean internal changes are always harmless.** Mapping can hide storage changes, but it cannot "magically" restore semantics that the new system no longer provides.

## 6. Separating Read DTOs and Write DTOs

A common mistake is using a single model for the database, responses, and update request bodies:

```json
{
  "id": 184752,
  "customerId": 3519,
  "status": "paid",
  "totalMinor": 1290000,
  "isApproved": true,
  "createdAt": "2026-11-27T02:45:00Z"
}
```

If clients can submit the entire object to `POST`/`PATCH`, fields like `isApproved`, `totalMinor`, or `customerId` can be modified unlawfully (*mass assignment/overposting*).

Use purpose-specific contracts:

- **CreateOrderRequest**: fields the caller is allowed to supply, such as items and delivery preference.
- **UpdateOrderRequest** or **OrderPatch**: allowed updatable fields, with clear absent/null semantics.
- **OrderResponse**: public ID, state, and server-confirmed values.
- **OrderAdminResponse** (if applicable): fields restricted to appropriate roles, never carelessly reusing the public DTO.

### 6.1. Order Creation Requests Only Accept Intent

```json
{
  "clientOrderRef": "customer-cart-991",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ],
  "fulfillmentMethod": "delivery",
  "shippingAddressId": "addr_52H"
}
```

Clients must **not** submit `status: paid`, `totalMinor`, or `internalPaymentId` as the source of truth. The server calculates totals, verifies that the address belongs to the caller, and selects valid transitions.

### 6.2. Responses Are Server-Interpreted Outcomes

```json
{
  "orderId": "ord_7H2K9",
  "status": "reserved",
  "total": {
    "amountMinor": 1290000,
    "currency": "VND"
  },
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 2,
      "lineTotalMinor": 1290000
    }
  ],
  "createdAt": "2026-11-27T02:45:00Z"
}
```

This is a **response contract**, not a raw snapshot of a storage row. Even when the backend uses the same names for some fields, their mutability and calculation sources are different.

## 7. Defining Machine-Readable Contracts with OpenAPI/JSON Schema

OpenAPI 3.1 allows defining response schemas independently of entities/databases. Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Authorized order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '401':
          description: Missing valid credentials
        '403':
          description: Forbidden
        '404':
          description: Not found or not disclosed
components:
  schemas:
    Money:
      type: object
      additionalProperties: false
      required: [amountMinor, currency]
      properties:
        amountMinor:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          minLength: 3
          maxLength: 3
          description: Currency code per contract
    OrderResponse:
      type: object
      required: [orderId, status, total, createdAt]
      properties:
        orderId:
          type: string
          description: Stable public identifier; independent of DB PK.
        status:
          type: string
          enum: [reserved, payment_pending, paid, shipping, cancelled]
        total:
          $ref: '#/components/schemas/Money'
        createdAt:
          type: string
          format: date-time
          description: UTC instant when the order was created
```

This specification separates the *wire shape* from the storage schema, though it does not yet define all behaviors—such as status transitions, pricing calculation rules, timezones, permission updates, or write endpoints. Those parts require separate business documentation and testing.

### 7.1. Using an Independent Schema Does Not Guarantee Automatic Compatibility

If the server changes `amountMinor` from an integer to a string without versioning, older client SDKs can still break. If the `status` enum is expanded, SDKs with closed decoders may crash.

Independence from the database **allows you to intentionally decide when to change the API**; it does not exempt you from version management and backward compatibility responsibilities.

## 8. Public IDs and Internal Keys: Two Different Lifecycles

A database primary key typically optimizes access or table joins. A public ID is an **identifier that consumers are permitted to store and use in URIs, audits, and long-lived integrations**.

### 8.1. Rules to Consider

- Public IDs remain stable across backups/restores/migrations and storage provider switches.
- Do not use values containing secrets or directly leaking sensitive information.
- Avoid relying on sequential auto-increment values for authorization or pagination cursors.
- If multiple source systems exist, define uniqueness scopes and mapping rules.
- Do not recycle public IDs for different business objects after deletion/merging.
- When records are merged, publish appropriate alias/redirect/lookup semantics.
- Every endpoint accepting a public ID must still enforce **object-level authorization**.

Example:

```text
Public API ID:          ord_7H2K9
Order DB internal UUID: 1d5b... (internal example)
Billing external ref:   bil_74Q
ERP order reference:    ER-2026-10987
```

An internal *identity mapping* can link these values. Clients do not need to know when a record has moved from one internal UUID to another internal ID.

### 8.2. Do Not Treat Unpredictable IDs as Authorization

Even when public IDs use random/opaque strings, a client that knows another user's ID must **not** be allowed to read or update it without authorization. A proper endpoint must verify the principal's permissions against the resource/tenant on every request.

## 9. Standardizing Status Names and Values at the Boundary

An internal ERP might store:

```text
0  = NEW
15 = ALLOCATED
20 = WAIT_PAY
30 = PAID_CONFIRMED
40 = PICKING
90 = CANCELLED
```

Meanwhile, a CRM uses `OPEN`, `IN_PROGRESS`, `CLOSED`. Do not pass both raw code tables and expect consumers to reconcile them themselves.

A public contract can define:

| API status | Public meaning | Source statuses that may map |
|---|---|---|
| `reserved` | Order accepted and resources held per policy | ERP 15 |
| `payment_pending` | Payment outcome not yet finalized | ERP 20 |
| `paid` | Order confirmed paid according to authoritative source | ERP 30 |
| `shipping` | Order has entered the fulfillment workflow | ERP 40 |
| `cancelled` | Order cancelled per policy | ERP 90 |

**This table is illustrative only.** In a real system, an ERP status does not necessarily map directly to an API status if the payment source has not been verified. Mapping must be based on invariants, not merely string matching.

### 9.1. What If a New Status Appears in Storage?

If the ERP adds `ON_HOLD_RISK`:

- Do **not** default-map it to `paid` just so clients "don't error out."
- Consider mapping it to an existing public status **only if semantically accurate**.
- If no equivalent status exists, evolve the contract in a controlled way or use a general status published from the start.
- Monitor mapping errors and route the workflow to a safe state; do not silently drop the status.
- For financial/authorization data, unknown values must **fail safe**, never auto-confirm success.

A separate mapping layer helps detect source model divergence early, rather than letting client SDKs encounter unexplained internal values.

### 9.2. Distinguish Public Enums from Internal Enums

Even when value names match at some point in time, avoid importing an internal enum into a package containing public API schemas and vice versa. If both enums share the same file and are auto-exposed by a generator, adding an internal case can create an unintended breaking change.

## 10. Currency Units, Time, and Long-Lived Semantic Data

### 10.1. Currency

A legacy DB may store `amount_decimal` as `DECIMAL(18,2)`, while a new billing engine stores minor units and currency. The public API should choose one consistent representation, for example:

```json
{
  "amountMinor": 1290000,
  "currency": "VND"
}
```

Document clearly:

- `amountMinor` is measured in the **minor unit of the currency code**, not always "cents."
- For VND, the smallest unit by currency convention differs from a currency with two decimal places.
- Are negative numbers accepted for refunds/balances? Do not reuse a non-negative amount schema if business logic allows negatives.
- Can values exceed the exact representation range of JavaScript `number`? If needed, consider decimal strings or a dedicated mechanism **from the start**, rather than changing types later.
- Rounding, taxes/fees, and price-locking policies must be described with explicit rules.

If the internal system switches from `DECIMAL` to integer minor units, the mapper can still preserve `amountMinor` in the API, provided the conversion has rounding rules and tests confirming no data loss.

### 10.2. Time

Do not expose a `created_at` column in local server timezone without an offset:

```json
{"createdAt":"2026-11-27 09:45:00"}
```

Prefer an instant with an explicit offset:

```json
{"createdAt":"2026-11-27T02:45:00Z"}
```

If the business requires a "business date" in a local timezone, that is **a different value** from an instant; for example, use `businessDate` and document the timezone/cutoff. Never silently replace an instant with a local date.

### 10.3. Null, Missing, and Derived Values

- **Missing** field: not supplied or absent from the representation.
- **Null** field: has a specific meaning if the contract allows it, e.g., "not yet known."
- **Zero/empty string** field: an actual value, never arbitrarily equated with null.
- **Derived** field: computed by the server, such as `total` or `availableActions`, not necessarily backed by a DB column.

When switching storage, the mapper must preserve this distinction. If `estimatedDeliveryAt` was previously nullable and the new schema omits the field altogether, clients using generated SDKs may behave differently.

## 11. Exchange Models Should Capture Observable Behavior, Not Implementation Details

A good response returns:

- **What** the resource is, what state it is in, and what actions are permitted.
- Server-verified values and semantic sources.
- Public links or IDs needed for the workflow.
- Contract-valuable metadata: `ETag`, `createdAt`, `expiresAt` where appropriate.

A response should not automatically disclose:

- Table names, schemas, shards, partitions, or internal sequences.
- ORM lazy-loading proxies and internal FK chains.
- Database credentials, access tokens, or secret metadata.
- Internal fraud scores/feature flags not authorized for disclosure.
- Raw exceptions, stack traces, or SQL query text.
- Internal event payloads meant solely for replication.
- Other users'/tenants' data due to flawed joins.

**A public contract is designed for consumers**, not as an endpoint to "dump the state of every column."

## 12. Inbound Mapping: DTOs to Commands, Never Assigned Directly to ORMs

Client requests are **untrusted data**. A healthy write flow:

```mermaid
flowchart TD
  A["HTTP request JSON"] --> B["Parse + size limits"]
  B --> C["Schema validation"]
  C --> D["Authentication + tenant/object authorization"]
  D --> E["Allowlist field mapping -> command"]
  E --> F["Domain rules + concurrency control"]
  F --> G["Transaction / persistence / outbox"]
  G --> H["Build response DTO"]
  H --> I["HTTP status + headers + JSON"]
```

The exact order of steps (especially auth and parsing) can be adjusted to protect the system and prevent information leakage; the **invariant** is never bypassing required checks and never assigning arbitrary JSON fields directly onto entities.

### 12.1. Anti-pattern: Mass Assignment

```javascript
// Anti-pattern: arbitrarily copying all client fields onto the entity.
Object.assign(orderEntity, requestBody);
await repository.save(orderEntity);
```

If the request contains `{"status":"paid","tenantId":"tenant-other"}`, the code may inadvertently allow the caller to alter payment status or hijack another resource.

### 12.2. Allowlist Mapping with Validation

```typescript
type CreateOrderRequest = {
  clientOrderRef: string;
  items: Array<{ sku: string; quantity: number }>;
  fulfillmentMethod: "pickup" | "delivery";
  shippingAddressId?: string;
};

type CreateOrderCommand = {
  tenantId: string;
  actorId: string;
  clientOrderRef: string;
  items: Array<{ sku: string; quantity: number }>;
  fulfillmentMethod: "pickup" | "delivery";
  shippingAddressId?: string;
};

function toCommand(
  dto: CreateOrderRequest,
  principal: { tenantId: string; actorId: string }
): CreateOrderCommand {
  // Assumes dto has already passed parser/schema validation.
  return {
    tenantId: principal.tenantId,  // Never taken from request body.
    actorId: principal.actorId,    // Never taken from request body.
    clientOrderRef: dto.clientOrderRef,
    items: dto.items.map(x => ({
      sku: x.sku,
      quantity: x.quantity
    })),
    fulfillmentMethod: dto.fulfillmentMethod,
    shippingAddressId: dto.shippingAddressId
  };
}
```

This snippet is **illustrative code**, not a production validator. Schema validation alone does not guarantee that `shippingAddressId` belongs to the caller, the SKU is still for sale, total quantity is valid, or the client has not already created an order with that `clientOrderRef`. Business rules and transactions must handle those separately.

### 12.3. PUT/PATCH Require Different Contracts from Create

- `PUT` follows target state replacement semantics as documented; do not default to allowing clients to write every field present in a response.
- `PATCH` requires a media type, absent/null semantics, and a set of permitted paths/fields.
- With `application/merge-patch+json`, null usually means deleting a property; DTOs must not serialize unset optional fields as null if doing so could erase data.
- Read-only and derived fields must be protected from modification even if the request satisfies a generic JSON schema.
- When preventing lost updates is required, use versions/`ETag` and `If-Match` per contract.

## 13. Outbound Mapping: Domain/Read Models to Controlled Responses

An outbound mapper can construct a response explicitly:

```typescript
type DomainOrderView = {
  publicId: string;
  internalState: "ALLOCATED" | "WAIT_PAY" | "PAID_CONFIRMED";
  totalMinor: bigint;
  currency: string;
  createdAt: Date;
};

type OrderResponse = {
  orderId: string;
  status: "reserved" | "payment_pending" | "paid";
  total: { amountMinor: number; currency: string };
  createdAt: string;
};

function mapOrderResponse(view: DomainOrderView): OrderResponse {
  const statusMap = {
    ALLOCATED: "reserved",
    WAIT_PAY: "payment_pending",
    PAID_CONFIRMED: "paid"
  } as const;

  const mappedStatus = statusMap[view.internalState];

  if (!mappedStatus) {
    throw new Error("Unmapped internal order state");
  }

  const amountMinor = Number(view.totalMinor);
  if (!Number.isSafeInteger(amountMinor) || amountMinor < 0) {
    throw new Error("Amount cannot be represented safely");
  }

  return {
    orderId: view.publicId,
    status: mappedStatus,
    total: {
      amountMinor,
      currency: view.currency
    },
    createdAt: view.createdAt.toISOString()
  };
}
```

**Note on integer limits:** The OpenAPI specification above defines `amountMinor` as `integer/int64`, whereas JavaScript `number` only safely represents all integers in the range `-(2^53 - 1)` to `2^53 - 1`. This mapper checks the range before converting from `bigint` to `number`; financial data must never be silently rounded. A production API must choose a contract suitable for its entire valid value domain and supported SDKs:

- Keep JSON integer if clients/serializers accurately handle the entire published value range, or if the business contract safely bounds values within JavaScript's safe range.
- If decimal strings are needed to preserve cross-language precision, define `type: string` with patterns/constraints from the start, or introduce it in a new field/API version with a migration path.

Do not switch `integer` to `string` merely because storage changed types: **that is a breaking wire change**. In this example, if an out-of-range value is encountered, the application must handle it according to an error/failure policy rather than returning `200` with an inaccurate amount.

### 13.1. Avoiding Leaking Internal Exceptions from Mappers

If an unknown internal state is encountered, record a metric/log with a correlation ID and handle the error safely. Do not blindly serialize unknown enums or return public stack traces. If a mapping failure prevents building a valid representation, treat it as an incident requiring investigation; avoid returning `200` with incorrect data.

## 14. From One Storage Schema to Multiple Representations

An API can split representations by purpose:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"}
}
```

That is `OrderSummary`. For a detailed GET:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"},
  "items": [
    {"sku": "SKU-001", "quantity": 2, "lineTotalMinor": 1290000}
  ],
  "createdAt": "2026-11-27T02:45:00Z"
}
```

There is no need to serialize the entire entity graph just to return a list summary. An **endpoint-optimized read projection** can be built straight from the DB or read model, as long as schemas and access controls are preserved.

### 14.1. Should Clients Be Allowed to Choose Fields?

Endpoints can support sparse fieldsets like `fields=orderId,status` or relationship includes. However, when doing so:

- Cache keys, ETags, and validation must account for the projection.
- Field-level authorization must still be enforced.
- Mandatory/optional fields in the schema must be documented accurately.
- Limit include-depth and join counts to prevent resource abuse.
- Do not turn the API into an arbitrary query mechanism that bypasses permissions.

For simple needs, multiple purpose-built response DTOs are often easier to operate than a large customizable query engine.

## 15. From Multiple Source Systems to One Exchange Contract

When data lives in Orders, Billing, Inventory, and Shipping, an API gateway or Backend-for-Frontend may need to aggregate it.

```mermaid
flowchart LR
  C["Client"] --> A["Order Composition API"]
  A --> O["Orders service"]
  A --> B["Billing service"]
  A --> S["Shipping service"]
  O --> M["Response projection"]
  B --> M
  S --> M
  M --> C
```

There are two independent questions:

1. **Schema contract:** Which fields does the client receive and with what semantics?
2. **Consistency contract:** Do those fields belong to the same business point-in-time/snapshot?

An aggregated response might look valid yet combine:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "payment": {"status": "pending"},
  "shipment": {"status": "not_started"}
}
```

This could be a **valid eventual consistency state** if the order was just paid and projections haven't caught up yet, or a serious mapping bug if `status: paid` is promised to appear only after the payment ledger confirms it.

### 15.1. Source-of-Truth Table per Field

| Public field | Source of truth | Freshness/consistency | Behavior when source fails |
|---|---|---|---|
| `orderId` | Orders service | Stable | Do not fabricate IDs |
| `status` | Order workflow + payment rules | Per finalized state machine | Use grounded state or error |
| `total` | Pricing/ledger snapshot | Bound to quote/order revision | Do not recalculate from current item prices |
| `payment.status` | Billing ledger | May update asynchronously | `pending/unknown` if contract allows |
| `shipment.status` | Shipping service | Bounded eventual consistency | Partial response or error per contract |
| `createdAt` | Orders service | Immutable | Never replace with request timestamp |

**The source of truth must be explicit.** If two services simultaneously "own" the `total` field yet calculate it differently, a mapper only hides surface differences without resolving the business conflict.

### 15.2. When a Dependency Is Unavailable

Choices must follow the business contract:

- Return 503 if a mandatory field is missing and correctness cannot be guaranteed.
- Return a partial representation **only if the schema explicitly defines** unavailable/unknown states and permissions.
- Use a cached snapshot if freshness and privacy policies permit; state the last-updated timestamp when needed.
- Split out separate endpoints for loosely coupled data or data changing at different rates.
- Use a materialized read model if synchronous fan-out aggregation incurs unacceptable latency.

Never return `200` with `payment.status: "paid"` just to mask Billing Service downtime when there is actually no proof of payment.

## 16. Anti-Corruption Layer at the System Boundary

An **Anti-Corruption Layer (ACL)** is a translation layer that prevents one system's domain from being dominated by the concepts or internal models of another system.

For example, a company uses a legacy ERP:

```json
{
  "DOC_NO": "ERP-2026-9981",
  "CUST_KUNNR": "0000001250",
  "DOC_ST": "L2",
  "AMT_LOC": "1290000",
  "CURRENCY_LOCAL": "VND"
}
```

The external API does not need to return raw ERP fields or enums. An adapter can:

1. Receive/send the ERP format via authorized interfaces.
2. Validate and convert customer codes, statuses, and money.
3. Map to domain concepts and public resource IDs.
4. Handle ERP errors according to a unified error contract.
5. Keep the API stable when the ERP is replaced.

### 16.1. An ACL Is Not "Just Adding a Proxy Layer"

A proxy that merely renames `DOC_ST` to `status` while still requiring clients to know what `L2` means has not established a real semantic boundary.

A good ACL needs:

- Mapping tables grounded in **business meaning**, not just field names.
- Verification of important invariants.
- Rules for handling unknown values/types.
- Proper error translation without leaking raw internal errors.
- Tests against supported upstream versions.
- Observability for mapping failures and faulty data sources.
- Clear ownership when the adapter must be updated due to source system changes.

An ACL is not mandatory for every internal call. It is especially valuable when **domains differ, legacy systems are involved, or parties have independent evolution cycles**.

## 17. Principled Mapping Design Instead of "Copy Field"

A mapping can be:

- **1 → 1:** `public_id` → `orderId`.
- **N → 1:** multiple internal states → one semantically accurate public status.
- **1 → N:** one amount object → amount + currency in the storage model.
- **Computed:** total = a snapshot with calculation rules, not necessarily a single column.
- **Enrichment:** adding shipping/billing metadata from other systems.
- **Redaction:** removing PII or fields restricted to other permissions.
- **Normalization:** converting timestamps with timezones, country codes, numeric units.
- **Lookup:** mapping public ID ↔ internal ID via a reference table.

### 17.1. A Reviewable Mapping Specification

| API field | Source | Transform | Conditions and errors |
|---|---|---|---|
| `orderId` | `orders.public_id` | Copy opaque ID | Must not be null |
| `status` | Workflow state + payment proof | Map via state table | Unknown → fail safe, log incident |
| `total.amountMinor` | Order pricing snapshot | Exact copy/conversion | Never use current catalog price |
| `total.currency` | Order currency snapshot | Normalize ISO code | Invalid currency → source data error |
| `createdAt` | Created instant | Serialize RFC 3339 | Never use local clock with ambiguous TZ |
| `customerEmail` | PII profile | Only if caller has field permission | Unauthorized → omit from serialization |
| `availableActions` | Domain policy | Derive from state + permissions | Never treat as final authorization |

A mapping table enables review across API design, domain, data, security, and partners. It also serves as the blueprint for targeted unit tests.

### 17.2. Mappings Must Not Erase Traces of Invalid Data

If the internal system has an unpublished state `UNKNOWN_17`, silently assigning `cancelled` can corrupt business logic. A safe option is blocking the projection, incrementing a mapping failure metric, and returning an error per contract; if the API has a pre-designed public `unknown` state, it may be used where invariants allow.

## 18. Optimizing Performance Without Leaking DB Schemas

When adding a mapping layer, implementers often worry that "adding DTOs makes the API slow." In many systems, **the cost of allocating/mapping a few fields is far smaller than network, DB, and upstream costs**, though this is an assumption to measure, not a law.

Performance risks usually stem from query patterns:

- N+1 queries caused by ORM lazy-loading.
- Selecting all columns when the response only needs 5 fields.
- Joining too many tables for a list endpoint.
- Synchronous fan-out to multiple services without deadlines.
- Each item in a page individually calling Billing/Shipping.
- Serializing entity graphs with circular references and large payloads.
- Repeating expensive computed mappings multiple times.
- Cache keys ignoring variants/tenants, causing misses or leaks.

### 18.1. From Entity Graphs to Projection Queries

Instead of:

```text
GET 100 orders
  SELECT * FROM orders LIMIT 100
  foreach order:
    SELECT * FROM order_items WHERE order_id = ...
    SELECT * FROM payments WHERE order_id = ...
    SELECT * FROM customers WHERE customer_id = ...
→ Hundreds of queries
```

A summary endpoint can select minimal data:

```sql
SELECT
  o.public_id,
  o.state_cd,
  o.total_minor,
  o.currency_cd,
  o.created_utc
FROM orders o
WHERE o.tenant_id = :trusted_tenant_id
ORDER BY o.created_utc DESC, o.id DESC
LIMIT :page_size;
```

The query returns sufficient data for mapping. The `trusted_tenant_id` filter must come from a trusted authentication/authorization context, never just a client-supplied query string.

When multi-table data is needed, consider batch retrieval, controlled joins, precomputed read models, or asynchronous composition. **Do not skip permission checks when switching from ORM entities to faster projection queries.**

### 18.2. Metrics to Monitor

| Metric | Indication |
|---|---|
| API p95/p99 latency | Client impact |
| DB queries/request | Detecting N+1 |
| Rows read/rows returned | Overfetching |
| Response bytes | Lean DTO vs bloated fields |
| Mapping CPU/allocations | Transformation cost |
| Dependency fan-out count | Number of upstream calls |
| Cache hit/miss | Value of read models/caches |
| Timeout/partial response ratio | Multi-source aggregation reliability |
| Mapping failures | Divergence between source and contract |

Do not optimize by letting clients query the database directly just to save a few microseconds of mapping; weigh total cost, stability, and access control.

## 19. Separating Read Models from Write Models When Needs Differ

An application can use:

- A write model serving transactions and invariants.
- A read projection serving queries, search, lists, or dashboards.
- Public DTOs as the chosen consumer representation.

```mermaid
flowchart LR
  C["Client"] --> API["Orders API"]
  API --> CMD["Command / write service"]
  CMD --> DB[("Transactional DB")]
  DB --> O["Outbox / change events"]
  O --> PROJ["Projection updater"]
  PROJ --> READ[("Read model")]
  READ --> API
```

In CQRS/read-model architectures, **data freshness** can differ from the transactional DB. The public contract must state clearly if GET returns an eventually consistent snapshot, especially when a client immediately executes a GET right after a POST.

### 19.1. Read-Your-Writes Is Not Automatic

If POST commits to the primary DB successfully but the projection updater has not run yet:

```text
T0 POST /orders → 201 Created, orderId=ord_7H2K9
T1 GET /orders/ord_7H2K9 → read projection not yet updated
T2 Projection receives event
T3 GET /orders/ord_7H2K9 → 200 with order
```

If the contract promises immediate read-after-write, this implementation requires solutions such as reading from the authoritative source, waiting for the projection within a bounded timeout, or using consistency tokens/other mechanisms. If eventual consistency is acceptable, documentation must describe temporary states, retry/backoff, and timelines/guarantees where appropriate.

**An independent exchange model does not replace a consistency contract.** An API can hide storage layout, but it should not misrepresent data synchronization characteristics.

## 20. Mapping and Consistency Across Multi-Source Fields

Suppose an `OrderResponse` contains:

- `status` from Orders Service revision 18.
- `total` from Billing revision 16.
- `shipment` from Fulfillment revision 19.

If the client needs to display reference information, eventual consistency may be acceptable. However, if shipment approval depends on **"paid" and "address verified" at the exact same consistency point**, an aggregated read combining three disjoint revisions can be dangerous.

You must define:

1. Which fields require a snapshot from the same transaction?
2. Which service decides final business conditions?
3. Is there an operation-level version or event sequence?
4. How much data lag is acceptable?
5. If sources are out of sync, does the API return `pending/unknown` or an error?
6. Should command and query endpoints be separated so read projections aren't used for write decisions?

Never let an HTTP composition layer "finalize payment" just because two responses happen to have compatible values.

## 21. API Error Contracts Must Also Be Independent of Storage Errors

A database might return:

```text
duplicate key value violates unique constraint orders_public_id_key
```

Or an ERP returns `E_DUP_REF`. Do not pass raw messages straight out to the public HTTP API.

An illustrative RFC 9457 response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-reference-conflict",
  "title": "Order reference is already in use",
  "status": 409,
  "code": "ORDER_REFERENCE_CONFLICT",
  "detail": "Use a different reference or look up the existing order."
}
```

Public error codes are stable contracts when relied upon by clients; **they do not need to match constraint names**. The same type of storage error across two different DBs can map to the same public code based on meaning.

### 21.1. Do Not Map Every DB Error to 409

| Source error | Reasonable public meaning | Note |
|---|---|---|
| Unique business reference conflict | `409 Conflict` if conflicting with current state | May require looking up prior intent |
| DB timeout before outcome is clear | `503/504/500` depending on layer and contract | Do not claim rollback if unknown |
| Unknown internal state | 5xx or a defined unknown status | Never silently turn into 200 |
| Record not found/not visible | `404` per visibility policy | Beware tenant enumeration |
| Stale conditional update | `412 Precondition Failed` when `If-Match` fails | Do not overwrite |
| Validation/syntax | `400/422` per contract | Never forward raw SQL errors |
| Business stock conflict | `409` with domain code | Do not expose inventory ledger structure |

Even an error with a duplicate-key message must identify **which constraint** was violated and its permissions/business meaning; do not blindly return `ORDER_REFERENCE_CONFLICT` for every unique constraint.

### 21.2. Timeout After Commit and Idempotency

If a POST write succeeds but the response is lost, retries must follow the idempotency contract. Database migrations must not break deduplication mechanisms or alter request fingerprints in a way that causes **the same intent** to be mistaken for a different intent.

This is an example of a storage detail that should remain hidden from clients while **idempotency guarantees across migrations** must still hold.

## 22. Do Not Expose DB Tables as a Generic API

A common pattern seen in the wild:

```text
GET /database/orders?select=*&join=customers&where=...
PATCH /database/orders/184752
```

Directly offering query/write capabilities tied to the storage schema makes clients dependent on columns, tables, FKs, normalization, and runtime limits. It also increases risks of expensive queries, injection, and poor field/permission controls.

An integration API should model **business-oriented resources and operations**, for example:

```text
GET  /v1/orders
GET  /v1/orders/{orderId}
POST /v1/orders
POST /v1/orders/{orderId}/cancellation-requests
```

You can support allowlisted filters/sorting/pagination and resource limits without exposing full SQL semantics or every entity relationship.

**API boundaries are not meant to forbid powerful queries**, but to keep decision-making over contracts, security, and performance with the service owner.

## 23. Exchange Data for Events/Webhooks Must Also Be Independent

A system might emit an event when an order is paid:

```json
{
  "eventId": "evt_810",
  "eventType": "order.paid",
  "occurredAt": "2026-11-27T02:47:00Z",
  "resourceId": "ord_7H2K9",
  "orderVersion": 18,
  "data": {
    "orderId": "ord_7H2K9",
    "status": "paid"
  }
}
```

This event should **not** be a raw internal CDC row dump:

```json
{
  "table": "orders",
  "pk": 184752,
  "op": "UPDATE",
  "before": {"state_cd": "P2"},
  "after": {"state_cd": "P3"}
}
```

CDC has valid roles in internal data synchronization, analytics, or materialization, but **a database change event does not automatically equal a business event**. A column update might carry no business meaning, and a single business event might originate from multiple tables.

For partner-facing webhooks/events:

- Use event types and schemas with versioning/compatibility policies.
- Use **public resource IDs** and stable identifiers.
- Publish ordering, duplicate delivery, retry, and idempotency expectations.
- Include only necessary fields; do not emit raw DB rows/PII.
- Distinguish between when an event occurred and current state when events arrive late.
- If the payload is a snapshot, identify the snapshot's version/source.
- Provide a way to GET the current resource or reconcile when needed.

Separating the event exchange model from the CDC schema reduces the risk of a DB migration breaking hundreds of consumers.

## 24. ETag, Caching, and Representation Versioning

If an API uses `ETag`, the validator must reflect the **selected representation**, not just a single table's version.

For example, `GET /v1/orders/ord_7H2K9` returns both Orders status and the amount from Billing. If ETag only uses `orders.row_version`, Billing could update the amount while the ETag stays identical, causing the server to return an incorrect `304 Not Modified`.

Design approaches:

- Generate a representation snapshot/version guaranteed across relevant sources.
- Use a content hash of serialized response bytes when overhead is acceptable.
- Use an aggregate revision updated whenever any public field changes.
- For eventually consistent data, bind the validator to the served snapshot and document freshness.
- Review `Vary`, tenant, field permissions, and cache policies before sharing.

**Do not mechanically use a DB row version as a public ETag.** It may work for a single simple record if every change affecting the representation increments the version, but it does not always hold when projections depend on multiple sources.

### 24.1. Identity- and Permission-Aware Caching

If a public response depends on permissions/tenants, caching requires:

- Authentication and object-level authorization before returning a response or 304.
- Never sharing bodies across unauthorized identities.
- Scoped, trusted cache keys if the application caches internally.
- `Cache-Control: private/no-store` where policy dictates.
- ETags containing no secrets and never reused outside their representation scope.
- Invalidation when permissions or field projections change.

Separating storage schemas achieves nothing if a shared cache returns another tenant's data by mistake.

## 25. Replacing a Database While Preserving the API Contract: Expand → Migrate → Contract

Suppose the system must migrate from table `orders` to `order_headers + order_amount_snapshots`.

### 25.1. Expand: Prepare the New Schema and Compatibility Layer

1. Add new tables/fields while keeping existing read/write paths working.
2. Write mappers/projections capable of reading from the new schema.
3. Define the source of truth for each phase.
4. Choose CDC/outbox, backfill, or **controlled** dual writes.
5. Add reconciliation metrics keyed by public ID and business values.
6. Run tests against the API contract serving existing clients.

Do not enable naive dual writes without handling the case where one write branch succeeds and the other fails. Outbox/eventual projections and reconciliation are often easier to operate if cross-DB transactions are unavailable.

### 25.2. Migrate: Move Data and Switch Reads Observably

- Backfill historical data in batches and verify counts/checksums/semantics.
- Shadow-read both old and new paths, comparing **public projections** rather than raw rows.
- Use cohort/region canaries when switching read sources.
- Keep public IDs, statuses, money, timezones, and field-level rights consistent.
- Verify performance/latency, timeouts, error codes, and cache validators.
- Test with supported SDKs/clients; do not force upgrades simply because storage changed.
- Reconcile in-flight operations or asynchronous states.

### 25.3. Contract: Retire the Old Schema Once Evidence Is Sufficient

- Remove old paths only after data and read projections are reconciled.
- Maintain stop/cancel migration triggers if mapping failures spike.
- Keep a rollback plan for both code and **new data written to the new schema**.
- Verify batch jobs, offline clients, and infrequently executed tasks.
- Delete unused internal fields/tables without changing the public contract.

A well-executed schema migration typically **does not require a major API version bump** if the contract truly stays the same. If field meanings or behaviors must change, that is a separate API evolution decision requiring announcements and a compatibility roadmap.

```mermaid
flowchart LR
  A["Expand: new schema + mapping"] --> B["Backfill + compare projections"]
  B --> C["Canary reads from new source"]
  C --> D{"Public contract and SLO met?"}
  D -->|No| E["Stop/revert to old source, investigate"]
  E --> B
  D -->|Yes| F["Controlled read/write cutover"]
  F --> G["Contract: remove old storage per plan"]
```

## 26. Backward Compatibility of the Exchange Model Must Also Be Proactive

A DTO insulated from storage schemas **may still need to evolve** to serve new use cases. Distinguish between:

| API DTO Change | Common Impact | Risk Mitigation |
|---|---|---|
| Add optional response field | May fail strict parsers | Contract tests with older SDKs |
| Add new status enum | Clients with exhaustiveness checks | Fallback/unknown handling or new version |
| Remove/rename field | Older clients needing it break | Aliases/deprecation/major version |
| Change number → string | Wire/type breaking | New field or versioning |
| Change required → optional field | Null/missing assumptions shift | Test deserialization and semantics |
| Change currency unit | Semantic breaking despite unchanged type | New field/contract version |
| Change default sort/pagination | Clients may miss/duplicate items | Document/test cursor semantics |
| Change `200` to `202` | Business outcome shifts to async | Migration workflow/SDK |
| Change field permissions | Projection changes and cache risks | Auth tests, policy, version notes |
| Change storage schema while keeping DTO | Ideally transparent | Contract/behavior/performance tests |

**A public API contract is a governed stable boundary**, not an eternally immutable snapshot. When changes are needed, assess impact on long-deployed clients and apply appropriate versioning/deprecation policies.

## 27. Testing Contract and Storage Separation

Test across at least three layers.

### 27.1. Mapper Unit Tests

| Scenario | Expectation |
|---|---|
| Internal status P3 | Public `paid` per invariant |
| Unknown internal status | Never silently maps to `paid` |
| Timestamp with internal timezone | Accurate public UTC instant |
| Large amount | No overflow/precision loss |
| Missing mandatory source field | Never returns 200 violating schema |
| PII field with unauthorized caller | Omitted from response |
| Public ID mapped across migration | Unchanged |
| DB A and DB B with same business snapshot | Equivalent public DTO |
| Source null vs missing | Follows contract, no fabricated false values |
| Request containing internal-only field | Not assigned to domain/entity |

### 27.2. HTTP/SDK Contract Tests

- Responses match OpenAPI schema, statuses, headers, and error codes.
- Older SDKs deserialize representations served by the new server.
- GET/HEAD/ETag reflect the selected representation accurately.
- Auth/tenant/object/field-level authorization cannot be bypassed.
- POST/PATCH enforce allowlists and block mass assignment.
- Public IDs do not change during migrations.
- Pagination/filtering/sorting/URLs preserve contract behavior.
- Caching neither leaks cross-tenant data nor reuses stale versions.
- Retries/idempotency across schema migrations do not duplicate side effects.

### 27.3. Migration/Integration Tests

- Backfill matches record counts, snapshots, and references.
- Shadow reads from A/B yield identical public DTOs for identical canonical data.
- Out-of-sync sources report freshness accurately.
- Query counts and p95/p99 latency stay within bounds.
- Rolling back after writing new data to schema B does not break invariants.
- CDC/outbox events are neither duplicated nor lost; consumers still receive the public schema.
- Database outages affect endpoints per failure policy without returning fake successes.

**Comparing raw rows between A and B is not enough.** Two schemas may differ completely in structure while representing the same order; the crucial criterion is **public behavior and business invariants**.

## 28. Comprehensive Test Matrix

| ID | Scenario | What to Verify |
|---|---|---|
| `XM-001` | GET an order on storage A | DTO matches schema |
| `XM-002` | GET the same order on storage B | Equivalent public DTO |
| `XM-003` | Change DB PK from number to UUID | Public ID unchanged |
| `XM-004` | Rename state column | Public status preserves meaning |
| `XM-005` | New unmapped internal status | Fail-safe and mapping failure metric |
| `XM-006` | Join Billing Service | Never returns mismatched revision amount |
| `XM-007` | Billing timeout | Follows failure policy, no fake paid |
| `XM-008` | VND currency minor units | Correct unit/precision |
| `XM-009` | Timestamp from system with different offset | Normalized accurately to instant |
| `XM-010` | Null/absent fields | Do not turn "unknown" into zero/empty |
| `XM-011` | Request sends `isApproved` | Server-only field cannot be modified |
| `XM-012` | Request sends different tenantId than principal | Cannot bypass tenant scope |
| `XM-013` | Caller knows another tenant's public ID | Cannot view/modify |
| `XM-014` | PII field visible only to admins | Not leaked to other users |
| `XM-015` | List 100 orders | No severe N+1 queries |
| `XM-016` | Pagination across migration | Stable ordering/cursor semantics |
| `XM-017` | Source B returns eventually consistent data | Clear freshness/state policy |
| `XM-018` | POST then immediate GET | Matches read-after-write policy |
| `XM-019` | ETag using only old row version | No false 304 when Billing changes |
| `XM-020` | Multi-tenant CDN cache | No cross-tenant leak |
| `XM-021` | Duplicate request after timeout | Idempotency preserved across migration |
| `XM-022` | Payment result unknown | Never assumes paid |
| `XM-023` | ERP returns internal error | Public Problem Details leak no SQL/ERP secrets |
| `XM-024` | Webhook emitted across DB migration | Public event schema unchanged unexpectedly |
| `XM-025` | Duplicate CDC event | Consumer event dedup per contract |
| `XM-026` | Old SDK calls new server | Compatibility within support window |
| `XM-027` | Shadow read DTO from A and B | Detects field/semantic discrepancies |
| `XM-028` | Canaries read source B | Metrics/alerts segmented by source/version |
| `XM-029` | Rollback after writing to schema B | Data neither lost nor semantically altered |
| `XM-030` | Response adds optional field | Tested against strict old decoders |
| `XM-031` | Aggregate combining Orders + Shipping | No mismatched terminal statuses |
| `XM-032` | Unknown enum from ERP | Never mapped to dangerous state |
| `XM-033` | Cache hit for private response | Never returned to wrong identity |
| `XM-034` | Gateway/proxy rewrites response | Accurate headers/body/Content-Type |
| `XM-035` | Source schema renames columns again | Clients not forced to edit serializers |
| `XM-036` | P95 after switching read model | Meets performance SLO |
| `XM-037` | User loses field permission | DTO/ETag/cache do not validate stale fields |
| `XM-038` | Partner bulk import | Per-item input validation and mapping errors |
| `XM-039` | Backfill misses one record | No fabricated data, reconciliation exists |
| `XM-040` | One source unavailable mid fan-out | Deadline/fallback per contract, system does not hang |

Not every API needs to run all 40 cases; select based on risk, use case, and infrastructure. However, **auth/tenant, data types, consistency, unknown mappings, and migrations** are areas that should never be skipped when decoupling schemas across multiple systems.

## 29. Practical Scenario: Replacing an ERP Without Changing Partner Apps

A retailer has an API:

```http
GET /v1/orders/ord_7H2K9 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Published contract:

```json
{
  "orderId": "ord_7H2K9",
  "status": "paid",
  "total": {"amountMinor": 1290000, "currency": "VND"},
  "createdAt": "2026-11-27T02:45:00Z"
}
```

The old ERP had one `orders` table; the new ERP uses three entities: `OrderHeader`, `PaymentLedger`, and `CurrencyAmount`. Additionally, the new system introduces a `PAYMENT_REVIEW` state that the old ERP lacked. The shipping partner uses a Java SDK updated once every six months.

**Solve the following:**

1. Which public fields must stay stable across the migration?
2. Should `PAYMENT_REVIEW` be sent immediately to the old Java SDK?
3. Which source of truth determines `status: paid`?
4. Can the new ERP be allowed to round `amountMinor` to a different unit?
5. If splitting out `PaymentLedger` slows GET down by 2 seconds, where should optimization happen?
6. When `If-None-Match` matches the `OrderHeader` version but `PaymentLedger` changed, may 304 be returned?
7. If POST commits in the new ERP but HTTP times out, what must the client do?
8. What tests are required before shutting down the old ERP?

**Suggested solution approach:**

- Keep `orderId`, `total` type/units, `status` semantics, `createdAt` format, errors, auth, and cache contracts stable.
- Map `PAYMENT_REVIEW` to a public status only if semantically accurate; if no equivalent exists, use versioning/compatibility mechanisms or a previously published safe state.
- Return `paid` only when the authoritative source confirms the corresponding business conditions.
- Never silently change currency/precision/rounding; use exact conversions in the mapper or a new public version if needed.
- Optimize queries/projections/read models, cache with proper authorization, avoid unnecessary synchronous fan-out; measure p95/p99 and failures.
- Never return 304 when the selected representation has changed; ETag must reflect all relevant dependencies.
- Keep the idempotency key and look up the operation/resource per contract; do not create a new intent due to timeout.
- Test A/B public projections, tenant/field permissions, canaries, old SDK contracts, migration backlogs, rollbacks, and data reconciliation.

**Grading criteria:** Learners must distinguish **changing storage schemas** from **changing public contracts**, identify mappings/sources of truth, and explain consumer impacts. An answer that merely says "use a DTO to hide the database" is insufficient if it fails to address new states, consistency, authorization, and rollback.

## 30. Anti-Patterns to Avoid

**"Just serializing the ORM entity for API responses is fastest."** Can leak fields, couple to DB/ORM, trigger lazy loading, and cause circular references.

**"Having a DTO class means we're decoupled."** If the DTO is auto-generated 1:1 from tables and changes with every migration, coupling remains intact.

**"One entity always equals one DTO."** Different consumers/use cases have different permissions and representation needs.

**"Column names and public field names should match to skip mapping."** They can match when helpful, but do not turn that into a compatibility obligation.

**"Internal status codes can be sent directly; clients will figure them out."** Ties clients to a specific ERP/workflow source.

**"Just use DB auto-increment for public IDs; no migration plan needed."** Changing data sources/merging causes instability and enumeration risks.

**"Opaque IDs mean no authorization is needed."** False: object-level/tenant-level rights are still mandatory.

**"Same JSON shape means same semantics."** Differences in currency units, timezones, state transitions, or rounding can break business logic.

**"If the data source returns unknown, map it to paid for simplicity."** Dangerous, especially with payments.

**"With a mapper, API versioning is unnecessary."** Public contracts can still evolve with use cases.

**"A read model returning 200 means the data is always up-to-date."** Consistency/freshness must be documented if projections are asynchronous.

**"One ETag from a DB row suffices for an aggregated response."** Wrong when the representation depends on other services/tables.

**"Mapping adds overhead, so let partners query the DB directly."** Increases coupling, leakage, and severe performance/security risks.

**"Once schema migration finishes, delete old storage immediately."** Need backfills, shadow reads, in-flight handling, rollbacks, and rarely online consumers.

**"Having CDC means having standard business events."** CDC row changes and business events have different purposes and semantics.

**"Clients must update whenever the ERP changes."** That is a sign to revisit the anti-coupling layer at the API boundary.

## 31. Checklist for Designing an Independent Exchange Model

- [ ] Clearly distinguish persistence, domain/application, and API exchange responsibilities.
- [ ] Public DTOs are designed from use cases/consumers, not copied verbatim from all DB columns.
- [ ] Every public field has defined contract semantics, source of truth, and owner.
- [ ] Public IDs remain stable across splits/merges/migrations and never replace authorization.
- [ ] API statuses do not leak internal state codes; unknowns are handled safely.
- [ ] Money includes explicit currency, units, range, precision, and rounding.
- [ ] Timestamps carry timezone/instant semantics; local business dates are separated when needed.
- [ ] Missing, null, zero, and computed fields are distinguished.
- [ ] Create/update request models are separated from responses; allowlist field mapping is used.
- [ ] No mass assignment, BOLA/BOPLA, or PII leaks via serializers.
- [ ] Field-level and tenant permissions are enforced before building representations/caches.
- [ ] OpenAPI/JSON Schema matches runtime JSON accurately without depending on entity names.
- [ ] Mappers have unit tests covering all business states, conversions, and error cases.
- [ ] Anti-corruption mapping plans exist when integrating ERPs/CRMs/legacy systems.
- [ ] Aggregated fields have explicit authoritative sources and freshness/consistency semantics.
- [ ] When dependencies fail, never return 200 with guessed business data.
- [ ] Eventually consistent read models have a read-after-write policy or client guidance.
- [ ] Projections/queries limit overfetch/N+1/fan-out with a latency budget.
- [ ] API errors follow business/HTTP contracts, never returning raw DB/ERP errors.
- [ ] ETag/cache validators cover the selected representation across relevant sources.
- [ ] Public event/webhook schemas are not uncontrolled CDC table dumps.
- [ ] Database migrations include expand, backfill, shadow read, canary, and reconciliation.
- [ ] Rollbacks are designed for **new data**, not just source code.
- [ ] Older SDKs/clients are tested within the support window; no accidental breaking changes.
- [ ] Metrics exist for mapping failures, dependency latency, p95/p99, data mismatches, and error rates.
- [ ] Documentation clearly publishes statuses, field semantics, errors/retries, and deprecation.
- [ ] Clear criteria exist for when overly complex mapping layers are unnecessary.

**Conclusion:** An API becomes a durable integration boundary when **exchange data is a stable business contract**, while storage schemas remain an implementation choice of the data-owning system. A mapping/anti-corruption layer transforms IDs, statuses, money, time, and multi-source data without pushing every database change onto clients. However, truly reducing coupling also requires **sources of truth, authorization, consistent semantics, contract testing, performance measurement, and controlled migrations**. Separating DTOs from ORMs is only the first step; the ultimate goal is allowing systems to evolve **independently while still communicating exactly what was promised**.

### References

- **OpenAPI Specification 3.1** — request/response models, schemas, security, and versioned contracts: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — types, required, null, enums, constraints, and contract validation: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — methods, statuses, representation metadata, validators, and conditional requests: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — public errors decoupled from internal exceptions: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 7396 — JSON Merge Patch** — missing/null semantics during updates: https://www.rfc-editor.org/rfc/rfc7396
- **OWASP API Security Top 10 (2023)** — object/field authorization and API security risks: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **Martin Fowler — Anti-Corruption Layer** — reducing intrusion of foreign domain models into internal models: https://martinfowler.com/bliki/AntiCorruptionLayer.html
- **Microsoft Azure Architecture Center — Anti-Corruption Layer pattern** — adapters protecting domain models when integrating external systems: https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer
- **Martin Fowler — CQRS** — separating read/write models when needs diverge: https://martinfowler.com/bliki/CQRS.html
- **Pact — Consumer-driven contract testing** — verifying interactions that consumers actually rely on: https://docs.pact.io/
