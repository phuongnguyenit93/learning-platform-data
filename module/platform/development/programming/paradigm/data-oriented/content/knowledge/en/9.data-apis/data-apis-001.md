# Designing Inputs and Outputs Around the Data Exchanged

> **Chapter:** Data APIs  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Start from the information a user or another system actually needs to send and receive; design explicit data contracts that are independent of storage structures and internal code organization.

An e-commerce application might store orders across multiple tables: orders, line items, payments, shipping, addresses, history, and fraud-control information. If an API returns objects straight from the database access layer, an order listing page could receive hundreds of unnecessary fields, while an order-creation client could be allowed to send fields that **only the server should decide**, such as total amount, payment status, or order ownership.

The problem is not just large payloads. The API is exposing the **internal model** as a public contract. Every time the database schema changes, clients risk breaking; every new field also risks becoming leaked sensitive data or unauthorized writable input.

In **Data-Oriented Programming (DOP)**, we explicitly model data and transformations over data, reduce hard-to-control shared state, and decouple processing from the storage model. For APIs, apply that mindset by designing **input as a purposeful request** and **output as a data projection tailored to a specific need**. These two structures do not need—and usually should not—be the same.

This article uses an order management example to illustrate everything from usage requirements, DTO design, field contracts, TypeScript, pagination, security, and versioning to cost measurement. Topics such as memory layout, SoA, ECS, batching, and SIMD can optimize internal server processing; they do not directly dictate the shape of the contract a client should receive.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an **API data contract**, a **domain model**, a **storage model**, and **task-specific representations**.
2. Identify input and output fields from actual usage needs rather than blindly copying every attribute of an entity.
3. Design separate contracts for **creating**, **listing**, **viewing details**, and **performing actions** on the same resource.
4. Specify IDs, identifier scopes, numeric types, units, date/time, statuses, missing values, and `null`.
5. Write input validators from `unknown` and transformation functions from domain models to response DTOs without leaking internal fields.
6. Understand the risks of **over-fetching**, **under-fetching**, **mass assignment**, unstable pagination, and concurrent update overwrites.
7. Establish error policies, authorization, performance targets, compatibility rules, and contract testing.

## 2. Start from the Exchange Task, Not the Database Table

Before sketching an API schema, ask: **Who is sending the data? What do they want the system to decide? What do they need to know to complete the next step?**

An order feature might have four tasks:

| Task | What the client needs to send | What the client needs to receive | What does not need to be exchanged |
| --- | --- | --- | --- |
| **Create order** | SKU, quantity, shipping address ID | New order ID, status, server-computed total | Client-set payment status; fraud score |
| **Order list** | Filters, row limit, cursor | ID, creation date, status, total amount, currency code | Full line-item details, internal inspection data |
| **Order detail** | Order ID in URL | Order info and viewable line items | SQL records, internal keys, security notes |
| **Cancel order request** | Order ID, reason or request key if required by contract | Acceptance/rejection result and updated status | Letting the client directly send `status = "cancelled"` to write to the database |

This table makes clear that **the same entity may require multiple API representations**. An order-listing endpoint can return a summary; a detail endpoint returns line items; a create-order endpoint accepts a command rather than a complete copy of the entity.

### 2.1. A Set of Questions for Designing a Contract

For each API operation, you should be able to document:

- **Caller:** an authenticated user, a partner app, or an internal service?
- **Purpose:** display, command execution, reconciliation, data sync, or batch processing?
- **Required fields:** without these fields, can the operation proceed?
- **Optional fields:** what does omitting a field mean? What default does the server apply?
- **Server-decided fields:** ID, status, total amount, timestamps, version?
- **Data relationships:** are nested details needed, or just reference IDs?
- **Limits:** maximum number of rows, string lengths, payload size, and nesting depth?
- **Authorization:** who is allowed to read each field and modify each attribute?
- **Change over time:** what will older clients do when the server adds a new field or status?

An API is an **agreement between parties**, not a snapshot of a table's current structure.

## 3. Three Distinct Models: Storage, Domain, and Exchange

Consider the server-side order data:

```typescript
type OrderRecord = Readonly<{
  tenantId: string;
  orderId: string;
  customerId: string;
  status: "pending" | "paid" | "shipped";
  version: number;
  createdAt: string;
  updatedAt: string;
  currency: "VND";
  totalMinor: bigint;
  lines: readonly Readonly<{
    lineId: string;
    sku: string;
    title: string;
    quantity: number;
    unitPriceMinor: bigint;
  }>[];
  internalRiskScore: number;
  internalNote: string | null;
}>;
```

The `OrderRecord` type is an **illustrative internal data model** fetched and assembled from storage. It contains attributes outside the client's access scope, such as `internalRiskScore` and `internalNote`.

The actual storage may consist of tables `orders`, `order_lines`, `payments`, and `shipping_addresses`; that does not force the response to mirror those tables.

| Layer | Primary Purpose | What causes it to change? |
| --- | --- | --- |
| **Storage model** | Store, update, index, and query | Schema, indexes, data partitioning, performance |
| **Domain model** | Express invariants and business rules | Changes in business rules |
| **Input DTO** | Express data the client **is allowed to request** | Changes in use cases and API contracts |
| **Output DTO** | Express data the client **is allowed to know and needs to use** | Changes in display/exchange needs |
| **Event/message DTO** | Represent an event or asynchronously sent data | Integration contracts and replayability |

A DTO (*Data Transfer Object*) here is primarily an **exchange data structure**, containing no methods to query a database, send emails, or make business decisions. Adapters convert between DTOs and internal models via explicit functions.

### 3.1. Why Not Return the Domain Object Directly?

```typescript
// Should not be used on records containing internal attributes.
function unsafeGetOrder(order: OrderRecord) {
  return order;
}
```

Even if there are no sensitive fields today, returning internal objects directly creates coupling: adding an internal field tomorrow may cause it to appear in responses if the framework automatically serializes objects.

Moreover, `bigint` in `totalMinor` is not supported by default in `JSON.stringify`. A response contract must choose an exchangeable representation for monetary amounts rather than letting runtime quirks decide.

The solution is **allowlist projection**, not copying everything and trying to delete a few fields via a denylist.

## 4. Designing Input: Express Intent, Do Not Allow Arbitrary Writes

A buyer creating an order wants the system to **order these products and deliver them to my chosen address**. They do not have the authority to decide whether the order is paid or what the official total price is.

Therefore, the input should be a small command:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-2026-12-01-abc
```

```json
{
  "shippingAddressId": "ADDR-001",
  "items": [
    { "sku": "BOOK-1", "quantity": 2 },
    { "sku": "PEN-2", "quantity": 1 }
  ]
}
```

Fields that are **intentionally absent** from the input:

- `orderId`: generated by the server or an authorized ID service.
- `customerId`: derived by the server from the trusted authentication context, not from a client-claimed value.
- `tenantId`: determined/authorized by the server based on the caller's permissions; never trust a self-selected value in the body.
- `unitPriceMinor` and `totalMinor`: looked up from the price catalog and calculated by the server according to applicable policies.
- `paymentStatus`, `createdAt`, `version`: lifecycle and state managed by the server.
- `internalRiskScore`: strictly for internal processing.

The `Idempotency-Key` header is an example of providing an **identifier key for an order-creation intent** for safe retries on timeout. It only works if the server actually implements storing and checking the key alongside the caller's scope and outcome; naming a header by itself does not prevent duplicate orders.

### 4.1. Accept Only Necessary Data, Reject Excess Fields

An API that accepts a full `OrderRecord` and ignores a few fields can still be dangerous if an adapter uses automatic mapping:

```typescript
// Code illustrating a risky design; do not use in production.
const patch = req.body;
await database.orders.update(orderId, patch);
```

A caller could send `customerId`, `tenantId`, `status`, or `internalRiskScore` and exploit **mass assignment** if storage writes those properties directly.

An input parser should validate **only the permitted fields**, while business logic constructs the new state from the command and trusted server facts.

### 4.2. Input for State Transitions Differs from Input for Attribute Updates

Instead of accepting:

```json
{ "status": "cancelled" }
```

You can define a business action:

```http
POST /v1/orders/ORD-42/cancellation-requests
Content-Type: application/json
```

```json
{
  "reasonCode": "changed_mind"
}
```

Cancelling is a **request that must be evaluated**, not a right to overwrite status directly. The server checks shipping status, refund policies, and conflicts before confirming the outcome.

Another API might use `PATCH` with controlled state-transition rules; the HTTP method name does not replace the business evaluation step.

## 5. Designing Output: Return the Exact Projection the User Needs

An **Order List** page typically needs a quick overview: order ID, status, update date, and total amount. It does not need hundreds of line items per order.

```http
GET /v1/orders?limit=2 HTTP/1.1
Accept: application/json
```

```json
{
  "items": [
    {
      "orderId": "ORD-42",
      "status": "paid",
      "totalMinor": "35000",
      "currency": "VND",
      "updatedAt": "2026-12-01T09:30:00Z",
      "version": 7
    },
    {
      "orderId": "ORD-41",
      "status": "shipped",
      "totalMinor": "78000",
      "currency": "VND",
      "updatedAt": "2026-11-30T16:00:00Z",
      "version": 4
    }
  ],
  "nextCursor": null
}
```

When the user opens an order, the **Order Detail** API also returns the lines:

```http
GET /v1/orders/ORD-42 HTTP/1.1
Accept: application/json
```

```json
{
  "orderId": "ORD-42",
  "status": "paid",
  "totalMinor": "35000",
  "currency": "VND",
  "updatedAt": "2026-12-01T09:30:00Z",
  "version": 7,
  "lines": [
    {
      "lineId": "LINE-1",
      "sku": "PEN-2",
      "title": "Pen",
      "quantity": 1,
      "unitPriceMinor": "10000",
      "lineTotalMinor": "10000"
    },
    {
      "lineId": "LINE-2",
      "sku": "BOOK-1",
      "title": "Book",
      "quantity": 2,
      "unitPriceMinor": "12500",
      "lineTotalMinor": "25000"
    }
  ]
}
```

Both responses share order concepts but differ in **detail according to need**.

### 5.1. Over-fetching and Under-fetching

- **Over-fetching:** the API returns unused fields, increasing payload size, processing, transfer time, and data exposure risk.
- **Under-fetching:** the API lacks information required for a task, forcing the client to call multiple extra endpoints and potentially causing an N+1 request pattern.
- **Over-fetching is not just in JSON:** if the server still reads entire tables and large relations before discarding fields, the payload is smaller but query cost remains high.
- **Under-fetching is not always bad:** splitting endpoints can enable proper authorization and caching; evaluate across the complete operation flow.

The goal is not the smallest payload at all costs, but **sufficient data for a task with reasonable cost, access control, and stability**.

### 5.2. Use-Case-Driven Responses Do Not Mean One Endpoint per UI Pixel

If every minor UI change forces a brand-new endpoint, the API can fragment. A meaningful set of projections such as `OrderSummary`, `OrderDetail`, and `OrderExportRow` is usually easier to manage.

A **Backend for Frontend (BFF)** layer can be used when web and mobile have vastly different aggregation needs; for some systems, GraphQL or field-selection parameters also fit well. However, field-level read permissions, cost limits, and load control must still be enforced on the server, never delegated entirely to the client.

## 6. Per-Field Contracts: Names Alone Are Not Enough

A field must have **semantics**, not just a name and a type.

| Field | What must be defined | Common mistakes |
| --- | --- | --- |
| `orderId` | Within what scope the ID is stable, and whether it is ever reused | Array index or local DB key mistaken for a global ID |
| `quantity` | Integer or float, whether 0/negative is accepted | Accepting string `"2"` and implicitly coercing to a number |
| `totalMinor` | Minor unit, currency, string format | Using `number` unsafe for large amounts |
| `status` | Valid statuses and exact meanings | Client inferring from text or failing to handle a new status |
| `updatedAt` | ISO 8601 instant with timezone or calendar date | Comparing two strings with different offsets as if they were different instants |
| `version` | Version of which snapshot, and when it increments | Assuming version is globally ordered across entities |
| `lines` | Does it have business ordering? What is each line's ID? | Using array index as an identifier when sorting |
| `shippingAddressId` | Does it belong to the caller and is it still usable? | Validating format only, forgetting ownership checks |

### 6.1. Identifiers Must Have a Scope

If each tenant can have an order `ORD-42`, the business key might be `(tenantId, orderId)`. Even if the user-facing API only sends `orderId`, the server **must apply tenant scope and access permissions from the authenticated context** when querying.

Never treat an unguessable ID as an authorization mechanism. A caller who knows another order's ID must still be prevented from reading or modifying it.

### 6.2. Monetary Amounts Are Data with Units and Precision

To exchange large monetary amounts, for example use a decimal integer string `"35000"` paired with `currency: "VND"`. Server-side, you can use `bigint` or an exact decimal type and convert to a string at the API boundary.

If the system supports USD, the minor unit may be cents; in the VND example, it represents dong. Never add two `amountMinor` values of different currencies just because both are integers.

An API must also specify **rounding rules, taxes, discounts, and price-lock timing** if those facts affect the total. Receiving only the total does not mean the client is allowed to compute an alternative "official" total.

### 6.3. Time Must Distinguish Instants from Calendar Dates

```json
{
  "createdAt": "2026-12-01T09:30:00Z",
  "deliveryDate": "2026-12-03"
}
```

`createdAt` is an **instant** with a timezone reference. `deliveryDate` can be a **calendar date**, which does not represent a specific UTC instant without additional timezone context and delivery rules.

Do not force every calendar date into a UTC timestamp if business logic needs to preserve local dates; nor should you return timestamps lacking an offset and leave clients to guess the timezone.

### 6.4. Missing Fields, `null`, and Empty Collections

Three states can carry different meanings:

```json
{}
```

```json
{ "note": null }
```

```json
{ "note": "" }
```

- **Missing `note`:** no information provided; for PATCH, this may mean keep unchanged.
- **`note: null`:** depending on the contract, may mean clear or no note present.
- **`note: ""`:** an empty string, which may be rejected or treated as a valid value.

For `lines`, `[]` usually means **a known empty list**, not "data not loaded yet." If a field may be hidden due to authorization or omitted from a projection, clearly document how to distinguish it from a genuine `null` value.

## 7. TypeScript Example: Validating Input from `unknown`

This section implements a validator for the order-creation request in the example. The code enforces **explicitly defined** rules rather than inferring them from a TypeScript interface when receiving JSON.

Illustrative contract:

- Top-level accepts only `shippingAddressId` and `items`.
- `shippingAddressId` starts with `ADDR-`, followed by 1–32 ASCII uppercase letters, digits, underscores, or hyphens.
- `items` has 1–50 elements; each element has only `sku` and `quantity`.
- `sku` must be a canonical code of 1–40 ASCII uppercase letters, digits, hyphens, or underscores.
- `quantity` is a safe integer from 1 to 100.
- Two lines with the same SKU may not be sent in the same request (illustrative rule, not a universal rule for all orders).
- Unknown fields are rejected to catch typos and prevent accidental submission of disallowed attributes.

### 7.1. Command and Issue Types

```typescript
type CreateOrderInput = Readonly<{
  shippingAddressId: string;
  items: readonly Readonly<{
    sku: string;
    quantity: number;
  }>[];
}>;

type ApiIssue = Readonly<{
  path: string; // JSON Pointer
  code:
    | "required"
    | "invalid_type"
    | "invalid_format"
    | "out_of_range"
    | "duplicate"
    | "unknown_field";
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ApiIssue[] }>;
```

Error codes are machine-readable; the UI can translate them into Vietnamese, English, or other languages. `path` follows JSON Pointer: `/items/0/quantity` refers to the quantity on the first line.

### 7.2. Input Validation Function

```typescript
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function parseCreateOrder(
  raw: unknown
): DecodeResult<CreateOrderInput> {
  const issues: ApiIssue[] = [];

  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{ path: "", code: "invalid_type" }],
    };
  }

  for (const key of Object.keys(raw)) {
    if (key !== "shippingAddressId" && key !== "items") {
      issues.push({
        path: "/" + key.replace(/~/g, "~0").replace(/\//g, "~1"),
        code: "unknown_field",
      });
    }
  }

  let shippingAddressId: string | undefined;

  if (raw.shippingAddressId === undefined) {
    issues.push({
      path: "/shippingAddressId",
      code: "required",
    });
  } else if (
    typeof raw.shippingAddressId !== "string"
  ) {
    issues.push({
      path: "/shippingAddressId",
      code: "invalid_type",
    });
  } else if (
    !/^ADDR-[A-Z0-9_-]{1,32}$/.test(raw.shippingAddressId)
  ) {
    issues.push({
      path: "/shippingAddressId",
      code: "invalid_format",
    });
  } else {
    shippingAddressId = raw.shippingAddressId;
  }

  const items: Array<{ sku: string; quantity: number }> = [];
  const seenSkus = new Set<string>();

  if (raw.items === undefined) {
    issues.push({ path: "/items", code: "required" });
  } else if (!Array.isArray(raw.items)) {
    issues.push({ path: "/items", code: "invalid_type" });
  } else if (raw.items.length < 1 || raw.items.length > 50) {
    issues.push({ path: "/items", code: "out_of_range" });
  } else {
    for (let i = 0; i < raw.items.length; i++) {
      const item: unknown = raw.items[i];
      const path = "/items/" + i;

      if (!isRecord(item)) {
        issues.push({ path, code: "invalid_type" });
        continue;
      }

      for (const key of Object.keys(item)) {
        if (key !== "sku" && key !== "quantity") {
          issues.push({
            path: path + "/" +
              key.replace(/~/g, "~0").replace(/\//g, "~1"),
            code: "unknown_field",
          });
        }
      }

      let sku: string | undefined;
      let quantity: number | undefined;

      if (item.sku === undefined) {
        issues.push({ path: path + "/sku", code: "required" });
      } else if (typeof item.sku !== "string") {
        issues.push({ path: path + "/sku", code: "invalid_type" });
      } else if (!/^[A-Z0-9_-]{1,40}$/.test(item.sku)) {
        issues.push({ path: path + "/sku", code: "invalid_format" });
      } else {
        sku = item.sku;
      }

      if (item.quantity === undefined) {
        issues.push({
          path: path + "/quantity", code: "required",
        });
      } else if (
        typeof item.quantity !== "number" ||
        !Number.isSafeInteger(item.quantity)
      ) {
        issues.push({
          path: path + "/quantity", code: "invalid_type",
        });
      } else if (item.quantity < 1 || item.quantity > 100) {
        issues.push({
          path: path + "/quantity", code: "out_of_range",
        });
      } else {
        quantity = item.quantity as number;
      }

      if (sku !== undefined) {
        if (seenSkus.has(sku)) {
          issues.push({
            path: path + "/sku", code: "duplicate",
          });
        }
        seenSkus.add(sku);
      }

      if (sku !== undefined && quantity !== undefined) {
        items.push({ sku, quantity });
      }
    }
  }

  if (
    issues.length > 0 ||
    shippingAddressId === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { shippingAddressId, items },
  };
}
```

The function returns a complete `CreateOrderInput` only when all checks pass. **Locally** mutable variables and arrays may be used to accumulate issues; they do not mutate the input object.

The parser step handles the **data-shape contract**, not address ownership or product pricing. After successful parsing, the application service must verify that `shippingAddressId` belongs to the authenticated user, look up prices from the server, and execute business logic within an appropriate transaction.

**Resource protection note:** the 50-item limit is checked before the loop. In a real API, the web server must also limit HTTP body size, JSON depth, and processing time to guard against oversized or malicious requests.

### 7.3. An Invalid Request

```typescript
const invalid = parseCreateOrder({
  shippingAddressId: "OTHER-1",
  status: "paid",
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
  ],
});

if (!invalid.ok) {
  console.log(invalid.issues);
}
```

Expected issues include:

| Path | Code | Meaning |
| --- | --- | --- |
| `/status` | `unknown_field` | Client is not allowed to send order status |
| `/shippingAddressId` | `invalid_format` | Does not match the ID contract |
| `/items/0/quantity` | `out_of_range` | Quantity is outside 1–100 |
| `/items/1/sku` | `duplicate` | SKU appears a second time |

Error data can be emitted as a 400 or 422 response per the API contract. Do not include the raw request body or credentials in error responses or logs merely for debugging convenience.

## 8. TypeScript Example: Projections for Responses

From the internal model in Section 3, we create two purposeful output types.

### 8.1. Order Summary

```typescript
type OrderSummaryDto = Readonly<{
  orderId: string;
  status: "pending" | "paid" | "shipped";
  totalMinor: string;
  currency: "VND";
  updatedAt: string;
  version: number;
}>;

function projectOrderSummary(
  order: OrderRecord
): OrderSummaryDto {
  return {
    orderId: order.orderId,
    status: order.status,
    totalMinor: order.totalMinor.toString(10),
    currency: order.currency,
    updatedAt: order.updatedAt,
    version: order.version,
  };
}
```

The function selects only the listed fields and converts `bigint` to a string. It **does not return** `customerId`, `tenantId`, `internalRiskScore`, or `internalNote`.

In a multi-tenant system, omitting `tenantId` from the response **does not remove the requirement to check read permissions**. The adapter fetches the order within the authenticated tenant scope before calling the projection function.

### 8.2. Order Detail

```typescript
type OrderLineDto = Readonly<{
  lineId: string;
  sku: string;
  title: string;
  quantity: number;
  unitPriceMinor: string;
  lineTotalMinor: string;
}>;

type OrderDetailDto = Readonly<OrderSummaryDto & {
  lines: readonly OrderLineDto[];
}>;

function projectOrderDetail(
  order: OrderRecord
): OrderDetailDto {
  const lines: OrderLineDto[] = order.lines.map((line) => ({
    lineId: line.lineId,
    sku: line.sku,
    title: line.title,
    quantity: line.quantity,
    unitPriceMinor: line.unitPriceMinor.toString(10),
    lineTotalMinor:
      (line.unitPriceMinor * BigInt(line.quantity)).toString(10),
  }));

  return {
    ...projectOrderSummary(order),
    lines,
  };
}
```

Both projections are **pure data transformation functions**, performing no network or database access. Given the same immutable `OrderRecord` under the contract, they return the same output values.

The code assumes all lines and the order total have been computed **in accordance with the product's pricing policy**. In a real system, line totals may involve discounts, taxes, rounding, point-in-time prices, and surcharges; in that case, use the **official recorded line total** rather than substituting `quantity × unitPrice` if that formula does not match the contract. The example intentionally uses a simple pricing rule to focus on API structure.

### 8.3. Verifying the Output Data

```typescript
import { strict as assert } from "node:assert";

const order: OrderRecord = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  customerId: "CUST-7",
  status: "paid",
  version: 7,
  createdAt: "2026-12-01T08:00:00Z",
  updatedAt: "2026-12-01T09:30:00Z",
  currency: "VND",
  totalMinor: 35000n,
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      title: "Pen",
      quantity: 1,
      unitPriceMinor: 10000n,
    },
    {
      lineId: "LINE-2",
      sku: "BOOK-1",
      title: "Book",
      quantity: 2,
      unitPriceMinor: 12500n,
    },
  ],
  internalRiskScore: 0.12,
  internalNote: "Internal data",
};

const summary = projectOrderSummary(order);
const detail = projectOrderDetail(order);

assert.equal(summary.orderId, "ORD-42");
assert.equal(summary.totalMinor, "35000");
assert.equal("internalRiskScore" in summary, false);
assert.equal("customerId" in summary, false);
assert.equal("lines" in summary, false);

assert.equal(detail.lines.length, 2);
assert.equal(detail.lines[1].lineTotalMinor, "25000");
assert.equal("internalNote" in detail, false);

JSON.stringify(summary); // serializable
JSON.stringify(detail);  // contains no bigint
```

The output selects only the fields needed for exchange. This demonstrates using a **contract-based allowlist**; avoid switching to `{ ...order }` and trying to delete `internalNote`, because any newly added internal field could accidentally leak.

## 9. Designing Application Flow Around Data Transformations

A request can flow through the following steps:

```mermaid
flowchart TD
    A["Client sends create-order JSON"] --> B["Parse + validate Input DTO"]
    B --> C{"Contract valid?"}
    C -->|No| X["Return issues by path/code"]
    C -->|Yes| D["Obtain authenticated identity"]
    D --> E["Look up address, price catalog, policies"]
    E --> F["Business decision function"]
    F --> G{"Accepted?"}
    G -->|No| Y["Return business reason"]
    G -->|Yes| H["Write transaction and deduplication check"]
    H --> I["Build response DTO from accepted data"]
    I --> J["Return HTTP response"]
```

**Separation of responsibilities**:

- **Parser/validator:** does the data conform to the contract structure and limits?
- **Authentication/authorization:** who is the caller, and which data may they access and act upon?
- **Use case/domain:** is this command valid given the current state and policies?
- **Persistence/I/O:** how are reads, writes, external service calls, and conflicts handled?
- **Projection/serializer:** out of the data permitted to be returned, which fields should the client receive and in what format?

The TypeScript parser and projection examples are functions that can be tested **without a database**. However, integration tests are still needed for authentication boundaries, tenant-scoped queries, transactions, and actual serialization.

## 10. Large Lists: Filtering, Sorting, and Pagination Are Contracts

When a resource has millions of records, a `GET /orders` API that returns all data is unsuitable. Instead, define filters, limits, and a stable ordering:

```http
GET /v1/orders?status=paid&limit=20&cursor=opaque-value
```

An example response:

```json
{
  "items": [
    {
      "orderId": "ORD-42",
      "status": "paid",
      "totalMinor": "35000",
      "currency": "VND",
      "updatedAt": "2026-12-01T09:30:00Z",
      "version": 7
    }
  ],
  "nextCursor": "opaque-next-page-token"
}
```

**Decisions to specify explicitly**: minimum/maximum `limit`, default limit, filterable status set, sort criteria, semantics of `nextCursor = null`, and how expired cursors are handled.

### 10.1. Why Is a Tie-Breaker Sort Key Needed?

If you sort only by `createdAt DESC`, multiple orders can share the same timestamp. When paging, the system lacks a strict total order and may duplicate or skip records.

You can choose:

```text
ORDER BY createdAt DESC, orderId DESC
```

provided `orderId` is unique **within the queried tenant scope** and `createdAt` is properly managed. The cursor can store the key tuple `(createdAt, orderId)` of the last record on the page, combined with the applied filters.

If sorting by `updatedAt`, continued updates to a record can move its position between pages. **Cursor pagination does not automatically create an immutable snapshot**; if the product requires traversing an entire fixed result set, add a snapshot or query-versioning mechanism supported by the data store.

### 10.2. Do Not Trust Client-Crafted Cursors

A cursor should be treated as **opaque** by the client. The server must validate syntax, expiration, access rights, filters, and integrity (for example via signature or server-side stored token) so users cannot tamper with a cursor to cross data boundaries.

A cursor is also no excuse to skip authentication and authorization on each subsequent request.

### 10.3. Avoid Paginated APIs That Query Everything

If the server loads millions of rows into memory, sorts them, and takes the last 20 rows, the response is small but the cost remains huge. Data-oriented design links the **exchange contract** with the **data-access plan**: select needed fields, filter by scope, and push limit/ordering down to storage where appropriate with supporting indexes.

Do not assume keyset pagination is always optimal over offset in every scenario: workload, order stability, filter types, and the database engine determine real cost.

## 11. Nested Relationships, Reference IDs, and N+1 Risks

Suppose each order has 20 lines and each line references the product catalog. The API can choose:

1. **Return IDs:** each line includes only `sku` or `productId`, and the client fetches details elsewhere.
2. **Return display snapshots:** include `title` and price at purchase time so the detail page does not have to query the catalog per line.
3. **Return full relational data:** only when the use case truly requires it, with size limits and per-part authorization.

An example worth considering: if a product's current name changes from "Book A" to "Book B", should an old invoice display the current name or the **name at purchase time**? This is a **data-semantics** decision, not just a JOIN choice.

If the detail page needs the product name at purchase time, you can store a `titleAtPurchase` snapshot in the order line. If only the current catalog name is needed, looking up by ID may work, provided you use a batch/load strategy to avoid one query per line.

**N+1** can occur both on the client (one list request plus N detail requests) and on the server (one order query plus N line/catalog queries). Measure the full flow and structure data loading accordingly.

### 11.1. Sort by Line Order or by Key?

If the order line list reflects the sequence the buyer entered, include a `position` or business sequence key. If order is meaningless, return sorted by `lineId` for stability. **Never use array index as an identifier** if the list can be filtered, appended, deleted, or reordered.

This rule applies to both API responses and storage: line IDs must be stable enough to edit the right line after client-side sorting.

## 12. Partial Data Changes: `PATCH`, Missing Fields, and `null`

An API that updates an order note might accept:

```json
{ "note": "Call before delivery" }
```

However, the meaning of the following two payloads must be defined in advance:

```json
{}
```

```json
{ "note": null }
```

A common contract for a **product-specific partial update** is:

- Missing `note`: **leave note unchanged**.
- Present `note: null`: **clear** the note.
- Present `note: "..."`: **set** a new note subject to length rules.

This is an illustrative policy, not a mandatory interpretation for every `PATCH`. If you choose JSON Merge Patch or JSON Patch, you must follow the published patch format's semantics, including `null` behavior and array operations.

### 12.1. Do Not Let Patch Structures Break Business Rules

A note-update endpoint must not let users also send `totalMinor` or `status` and write them straight to the database. The endpoint's parser accepts **only modifiable fields**, while the service checks permissions and state.

For critical state changes such as payment, refund, or cancellation, a clearly named command is usually easier to govern for state-transition rules than a free-form patch.

## 13. Concurrent Updates: Distinguish Response Version from Write Authority

An API may return:

```json
{
  "orderId": "ORD-42",
  "status": "paid",
  "version": 7
}
```

If a client uses an old snapshot to update a note while the server has already updated the order to version 8, an unconditional write can lose updates or apply a command on an invalid state.

You can implement **optimistic concurrency control**:

```text
Client reads version=7
Client sends update request with expectedVersion=7
Server attempts UPDATE ... WHERE orderId=? AND version=7
  success → write version=8
  mismatch → return conflict / ask client to re-read
```

If the API uses HTTP `If-Match`, generate and check ETags according to HTTP **resource representation** semantics rather than assuming a database `version` column is automatically a complete ETag for every response format. For a failed precondition, `412 Precondition Failed` is often appropriate; for a custom version contract, an API may use `409 Conflict` per its policy.

**Note:** pure projection functions and immutable DTOs do not prevent *lost updates* by themselves. Conditional writes and transactions are required at the storage layer.

### 13.1. Idempotency Is Not Optimistic Concurrency

- **Optimistic concurrency:** detects whether data has changed since the caller read it.
- **Idempotency key:** identifies a retry of **the same intent** to avoid repeating side effects.
- **Transaction:** enforces atomicity and consistency across storage changes.

An order-creation API using `Idempotency-Key` may still need transactions and database unique constraints; an update API using `expectedVersion` may still need idempotency when integrating external services. No single field solves all concurrency problems on its own.

## 14. API Errors Are Also Exchanged Data

An error response should have a stable structure, for example:

```json
{
  "type": "validation_error",
  "requestId": "req-example-42",
  "issues": [
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    }
  ]
}
```

The goal is for clients to know **which field failed** and **under which error code**, rather than parsing prose messages in a fixed language.

Beyond validation, separate error categories may be needed:

| Category | Example | Handling direction |
| --- | --- | --- |
| **Invalid input data** | `/items/0/quantity` invalid | Fix input before resending |
| **Unauthorized / Forbidden** | No permission to view another tenant's order | Reject without leaking sensitive data |
| **Not found** | Order ID not found in permitted scope | Return not-found per security policy |
| **Business conflict** | Order already shipped, cannot cancel | Return a meaningful rejection code |
| **Version conflict** | Stale `expectedVersion` | Re-read, resolve conflict, or retry safely |
| **Infrastructure unavailable** | Database timeout | Separate retry and observability policy |

Do not turn every internal exception into an input-field error; infrastructure errors must not "blame" the customer. Likewise, never return stack traces, secret keys, or raw SQL in responses.

## 15. Security Lies in Data Shape and Flow

### 15.1. First Rule: Projections Return Only Permitted Data

A response DTO should be designed with an **allowlist of publishable fields**, not by taking the whole entity and deleting a few sensitive fields. This is especially important for linked objects that may gain new attributes in the future.

### 15.2. Second Rule: Authorize Before and During Queries

A user must not be allowed to view someone else's order even if they only request `orderId` and `totalMinor`. Constrain queries by the authenticated identity/tenant and enforce permissions on the server.

Never accept:

```text
GET /orders/ORD-42?tenantId=SHOP-B
```

and treat the client-supplied `tenantId` as proof of permission to read `SHOP-B` data. A client parameter can only be a **scope selection request**; the server must verify the user is allowed to select that scope.

### 15.3. Third Rule: Never Let Clients Decide Server-Owned Values

Fields such as `ownerId`, `paidAt`, `approvedBy`, `riskScore`, or `totalMinor` must generally be set by the server or a trusted source. The sender must not be able to make them directly writable merely by including the property in JSON.

### 15.4. Keep Secrets Out of Errors and Telemetry

Error paths can be safer than echoing raw values, yet even a dynamic key can contain sensitive content. Logs should use request/correlation IDs, error codes, and controlled paths; never log passwords, tokens, or full payment details.

**Security is not just in the schema:** you also need authentication, authorization, resource limits, business checks, and tests across both the API and storage adapters.

## 16. Data-Exchange APIs and In-Memory Data Layout Are Two Different Problems

DOP covers both **data contracts and transformations** and **hardware-friendly data layout and processing**. However, CPU-optimized structures should not directly dictate public schemas.

For example, an analytics service stores data in **Structure of Arrays (SoA)** form:

```text
orderIds:       ["ORD-1", "ORD-2", "ORD-3"]
totalsMinor:    [10000,    20000,   30000]
statusCodes:    [1,        2,       1]
```

The server can scan contiguous arrays in batches, use typed arrays, and optimize cache/SIMD where the workload fits. Meanwhile, a client needing an order list can receive:

```json
{
  "items": [
    {
      "orderId": "ORD-1",
      "totalMinor": "10000",
      "currency": "VND",
      "status": "paid"
    }
  ]
}
```

**There is no need for the client to know** that `statusCodes = 1` means `paid` in an internal lookup table, or that the server stores the data across three separate arrays. An adapter transforms high-performance processing data into an understandable exchange contract.

In specialized APIs exchanging massive datasets between systems that agree on a binary schema (such as columnar data), a columnar format may be the right choice. Even then, you still must agree on **data types, schema versions, IDs, ordering, units, access control, and compatibility**; a memory-optimized format does not replace those requirements.

### 16.1. Batch APIs Can Reduce Multi-Round-Trip Overhead

Instead of fetching 200 orders with 200 separate requests, consider an endpoint supporting multi-ID queries—for example, a request with an `orderIds` array returning results clearly tagged with their IDs.

In that case, specify:

- Maximum number of IDs per batch.
- Whether input order is preserved, or results are always keyed.
- How duplicate IDs are handled.
- Whether one missing or unauthorized ID fails the whole batch or only that item.
- Whether the response needs to distinguish per-item success from per-item error.

**Do not rely solely on response array index to correlate results**, especially if the server is allowed to filter missing items or process in parallel. Attach IDs to each element or publish explicit ordering rules.

## 17. Evolving Contracts Without Breaking Clients

APIs do not stand still: new statuses, new field requirements, and changing business rules arrive. Think in terms of **compatibility**, not just adding `v2` to the URL.

### 17.1. Changes That Are Usually Easier to Keep Compatible

- Adding an **optional field to a response** if clients are instructed to ignore unknown fields.
- Adding a new endpoint/projection without changing the semantics of existing endpoints.
- Adding an optional filter whose default preserves old behavior.
- Adding metadata that does not alter the interpretation of existing fields.

### 17.2. Changes That Risk Breaking the Contract

- Changing `totalMinor` from a string to a floating-point number.
- Changing `orderId` to a key with a different scope without a compatible migration.
- Changing `status = "paid"` from "payment succeeded" to "payment started".
- Changing the meaning of `null` or a missing field in PATCH.
- Removing a required field that clients actively use.
- Adding a new enum value when older clients assume a **closed value set** and do not handle unknown cases.
- Changing a list order that was established by the contract.

Adding a new enum value **is not always safe**. If clients use exhaustive switching without a fallback, a new status can break rendering or logic.

### 17.3. Versions at Different Levels

- **API version:** the exchange contract version, e.g., `/v1`.
- **Schema version:** the structure of a payload or event.
- **Entity version/revision:** how many times a record has changed under the contract.
- **Policy version:** the pricing, tax, or shipping rules applied.

These versions **are not synonymous**. A `/v1/orders` API can return an entity with `version = 7`, priced using `pricingPolicyVersion = "2026-12"`.

When auditing or reproducing decisions is required, store the relevant facts and effective policy versions, not merely the API version number.

## 18. REST, GraphQL, and Event-Driven Data: Choose by Need

The same set of use cases can be built using different communication styles:

| Approach | Strengths when suitable | What must be controlled |
| --- | --- | --- |
| **REST/HTTP resource-oriented** | Clear resources and operations, works well with HTTP caching/conditional requests | Projections, aggregation endpoints, pagination, not leaking storage models |
| **GraphQL** | Client selects a subset of fields, convenient for aggregating certain relations | Field-level authorization, query depth/cost, N+1, caching, and schema evolution |
| **RPC/gRPC** | Explicit request/response contracts, structured formats, often suited for service-to-service | Schema versioning, deadlines, retries, and client compatibility |
| **Event/message API** | Event notifications and asynchronous integration | Idempotency, ordering, schema versions, duplicate delivery, and recovery workflows |
| **Batch/columnar data interface** | Suited for exchanging/computing large data volumes | Size limits, schema descriptions, access control, and interoperability |

No choice automatically turns a weak contract into a good one. Regardless of technology, define **which data the sender is authorized to provide, what information the receiver needs, how errors are expressed, and what consistency rules are guaranteed**.

## 19. Testing Input and Output Contracts

An API can pass domain unit tests yet still fail over the network: monetary strings turned into numbers, sensitive attributes leaking into responses, unstable pagination order, or parsers accepting invalid fields.

### 19.1. Testing Validators at Data Boundaries

```typescript
import { strict as assert } from "node:assert";

const good = parseCreateOrder({
  shippingAddressId: "ADDR-001",
  items: [
    { sku: "BOOK-1", quantity: 2 },
    { sku: "PEN-2", quantity: 1 },
  ],
});

assert.equal(good.ok, true);

const bad = parseCreateOrder({
  shippingAddressId: "ADDR-001",
  status: "paid",
  items: [{ sku: "BOOK-1", quantity: 0 }],
});

assert.equal(bad.ok, false);
if (!bad.ok) {
  const codes = bad.issues.map(
    (issue) => issue.path + ":" + issue.code
  );
  assert.ok(codes.includes("/status:unknown_field"));
  assert.ok(codes.includes("/items/0/quantity:out_of_range"));
}
```

The test suite should also cover: `null` input, an array instead of an object, missing `shippingAddressId`, 51 line items, duplicate SKUs, Unicode in codes, negative numbers, decimals, and `Number.MAX_SAFE_INTEGER` violating business rules.

### 19.2. Testing Projections Against Data Leaks

```typescript
const output = projectOrderDetail(order);

assert.equal("internalRiskScore" in output, false);
assert.equal("internalNote" in output, false);
assert.equal("customerId" in output, false);
assert.equal("tenantId" in output, false);
assert.equal(output.totalMinor, "35000");

const serialized = JSON.stringify(output);
assert.equal(serialized.includes("internalRiskScore"), false);
```

Do not rely solely on substring searches in JSON for security testing; a stronger approach checks the **allowlisted key set** at every DTO level and runs authorization tests through the real API.

### 19.3. End-to-End Contract Testing

Beyond unit tests, integration or contract tests are needed:

- User `A` cannot read or modify orders belonging to user or tenant `B`.
- The create-order endpoint rejects client-submitted `status` or `totalMinor`.
- Two retries with the same idempotency key behave according to contract without creating two unauthorized orders.
- Conditional updates with a stale version return a conflict instead of overwriting.
- Pagination with identical filters and stable data does not duplicate or skip records.
- Actual responses serialize large monetary amounts, timestamps, and enums accurately.
- Clients do not receive newly added internal fields in the storage model.
- Infrastructure failures do not return stack traces or sensitive user data.

These tests verify **boundary constraints**, where contract bugs surface most clearly.

## 20. Measure Performance by Task Instead of a Single Response

To choose the right contract, measure **an entire user action**, not just the size of one JSON payload:

| Metric | Question |
| --- | --- |
| **Requests per task** | Does the list page require 1 request or N+1 requests? |
| **Transferred payload size** | Are there unnecessary fields, images, or details? |
| **p50/p95/p99 latency** | Do users on realistic networks wait too long? |
| **Queries and storage reads** | Are we reading everything before picking 20 rows? |
| **CPU/heap allocation** | What allocation do projections, serializers, parsers, and batches cause? |
| **Cache hit ratio / staleness** | Are cached responses authorized and sufficiently fresh? |
| **Errors, timeouts, retries** | Do client retries create duplicate data? |
| **Schema extensibility** | Does adding a new requirement force breaking old contracts? |

Define a benchmark suite around representative workloads: a 20-row list page, a 100-line detail order, a 200-ID batch, or a slow-network user. Compare projection choices across CPU, bandwidth, security, and client complexity.

**Do not optimize by the slogan "fewest bytes is best"**. A response so small that the client must send 30 extra requests can cost more time and resources than a response properly shaped for the use case.

## 21. Common Misconceptions

**"An internal entity should have one shared JSON type across all endpoints."** No. Order creation input, listing, and detail views serve different purposes; sharing one structure increases coupling.

**"Hiding the button in the UI keeps users from editing that field."** No. Clients can craft requests directly. The server must validate allowlisted fields and check permissions.

**"Returning fewer fields means the query is already optimized."** Not necessarily. If the server still loads entire objects and relations before stripping fields, storage and CPU costs remain high.

**"An unguessable ID is enough to protect a resource."** No. Authentication, authorization, and scoped queries are still required.

**"Money is a number, so just use JavaScript `number`."** Not always safe. You need exact representation, currency units, and rounding rules.

**"`null` and an omitted field mean the same thing."** Not necessarily; in partial updates, the difference can decide whether data is kept or cleared.

**"A cursor automatically prevents all duplicates/skips when data changes."** No. Cursors need a deterministic sort order and, when required, snapshots or additional consistency guarantees.

**"The frontend can send the computed total to save the server work."** The server must not trust official prices from the client when business rules govern price catalogs, discounts, and taxes.

**"GraphQL automatically solves over-fetching and all performance issues."** No. You still need to control query depth, complexity, N+1, field-level authorization, and rate/cost limits.

**"Immutable DTOs mean conflict-free updates."** No. Data immutability at boundaries is separate from transactions and version checks on write.

**"If the backend uses SoA/TypedArrays, the API should expose that memory layout directly."** Not necessarily. CPU-optimized layouts and exchange contracts serve different needs.

## 22. Checklist Before Publishing a Data API

Before finalizing a contract, answer these questions:

| Group | Check |
| --- | --- |
| **Purpose** | Which specific task does each endpoint serve? What must callers send or know? |
| **Input** | Are only permitted fields accepted? Are types, ranges, and limits validated at runtime? |
| **Output** | Is there a field allowlist? Are internal models and sensitive data prevented from leaking? |
| **Identifiers** | Are IDs stable, clearly scoped, and distinct from array positions? |
| **Semantics** | Are currency units, time, enums, null/absent, ordering, and defaults clear? |
| **Security** | Are permissions enforced server-side, including tenant- and field-level reads? |
| **Writes** | Are business validation, concurrency control, and idempotency handled where needed? |
| **Lists** | Are filters, limits, cursors, and stable ordering defined? Is behavior under data changes clear? |
| **Errors** | Are codes and paths documented without leaking secrets? |
| **Performance** | Are over-fetching, N+1, and unbounded payloads avoided? |
| **Evolution** | Are compatibility rules defined for new fields, enums, versions, and older clients? |
| **Testing** | Do unit, integration, and contract tests cover both success and failure cases? |

A checklist is a design tool, not an excuse to add unnecessary layers. A small API can have fewer DTOs and adapters as long as **the exchange contract remains precisely defined**.

## 23. Practice Exercises

### Exercise 1: Design Two Projections for the Same Data

A course management API stores `courseId`, title, tuition fee, long description, lesson list, learner progress, and internal moderation notes.

**Task:** Design `CourseListItemDto` for listings and `CourseDetailDto` for the detail page. Identify fields that must not appear in regular user responses.

**Hint:** The list needs ID, title, summary price, and display status. Detail can include description and lesson structure. Progress is user-specific, and moderation notes may not be publishable. Access permissions must be defined per caller role.

### Exercise 2: Prevent Mass Assignment

A client sends an order-creation request containing:

```json
{
  "items": [{ "sku": "BOOK-1", "quantity": 1 }],
  "shippingAddressId": "ADDR-001",
  "status": "shipped",
  "totalMinor": "0",
  "customerId": "CUST-OTHER"
}
```

**Task:** Identify which fields must be rejected or ignored per parser policy, and which facts the server must establish itself.

**Hint:** The example contract rejects all unknown fields; price, owner, and status are decided by the server. Never rely solely on hiding those fields in the UI.

### Exercise 3: Paginating a Mutating List

An API sorts orders by `updatedAt DESC`. While a user loads page 2, an order on page 3 is updated and moves to the top of the list.

**Task:** Explain why the list can differ between the two calls; when is a query result snapshot required, and when is a live list acceptable?

**Hint:** A cursor protects navigation boundaries to a degree, but does not keep the result set fixed if the sort key changes. Define the consistency contract appropriate to the task.

### Exercise 4: Representing Monetary Amounts and Time

An API response uses:

```json
{
  "total": 199.99,
  "createdAt": "2026-12-01 09:00"
}
```

**Task:** Point out what is ambiguous and redesign the data so clients never have to guess units, currency, or timezone.

**Hint:** Use string-formatted `totalMinor` and `currency`, plus an ISO 8601 instant with an explicit offset. If a field is a calendar date, define a dedicated date representation.

### Exercise 5: Design an Order Cancellation Action

**Task:** Propose a request/response for cancelling an order and describe how the server rejects it when the order has shipped, when the caller lacks permission, or when the version has changed.

**Hint:** Use a business-meaningful command with clear accepted/rejected results; handle authorization, concurrency control, and idempotency if the operation triggers refunds or external side effects.

### Exercise 6: Find Hidden Response Costs

A list page needs 20 order summaries, yet the API returns all 200 line items per order. The server still executes one large query and trims the JSON afterward.

**Task:** Analyze over-fetching on both network and storage. Design a corresponding projection and query strategy, and explain why measuring on realistic workloads is necessary.

**Hint:** Do not just shrink the JSON; avoid reading unnecessary relations in the first place. Measure CPU, memory, queries, latency, and request count to see actual gains.

### Exercise 7: Design a Batch Endpoint

An application needs the status of 100 orders at once.

**Task:** Design input/response, max ID limits, handling of nonexistent IDs, unauthorized IDs, and response ordering.

**Hint:** Return a result list with explicit IDs and per-item status codes. Security policy may avoid distinguishing publicly between "does not exist" and "unauthorized" if doing so leaks resource existence.

### Exercise 8: Maintain Compatibility When Adding a New Status

Previously, the API had `status = "pending" | "paid" | "shipped"`. The product adds `"partially_shipped"`.

**Task:** Analyze how older clients handle the new value; propose a transition and testing strategy.

**Hint:** You cannot assume adding an enum value is safe if clients use exhaustive switches without fallbacks. Combine versioning, client updates, documented extensible statuses, or generalized representations suited to UI needs.

## 24. Key Takeaways

**API input describes what the caller needs to request, not everything the server can store. API output describes what the caller needs and is permitted to know, not all internal data the server holds.**

Good contracts clarify field lists, identifiers and scopes, units, missing values, ordering, errors, limits, and versions. Validation and projection functions separate the outside world from domain and storage; I/O operations and business decisions live in their proper layers.

This design fits **DATA_ORIENTED_PROGRAMMING**: data is modeled explicitly, processing is easy to test, and mutable state is not shared arbitrarily. When optimization is needed, the server can use SoA, ECS, batch loops, and SIMD internally without **forcing clients to absorb memory layouts or implementation details**.

A well-designed API is not the one that returns the most or fewest fields, but the one that **exchanges the right information for the right task, for the right caller, under a contract stable enough for all parties to evolve together**.
