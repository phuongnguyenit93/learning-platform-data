# Mapping at Boundaries Instead of Leaking Internal Structures Outward

In the **Data APIs** chapter of **Data-Oriented Programming (DOP)**, a core design principle is: **the data a system uses for computation and storage does not have to be the data it exposes externally**. An internal record may carry foreign keys, query-optimization fields, technical state, sensitive details, and high-performance buffers. API consumers only need a **task-appropriate data contract** that is stable and properly access-controlled.

Therefore, instead of returning internal objects verbatim or copying request payloads straight onto entities, create **boundary mapping** functions: convert validated external input into internal commands or values, and convert internal results into purposeful **DTOs** (*Data Transfer Objects*) or response schemas.

This is more than JSON formatting. Mapping boundaries **reduce coupling**, **prevent data leaks**, **stop unauthorized field updates**, **manage API versions**, and **preserve freedom to change storage layouts**. For hot processing paths in **Data-Oriented Design (DOD)**, these boundaries also let the core use **SoA, ECS, batching, or SIMD** without dragging those memory layouts into public contracts.

## 1. The Problem with Exposing Internal Structures Directly

Suppose an order system stores a record like this:

```ts
type OrderRecord = Readonly<{
  id: string;
  ownerUserId: string;
  state: "CREATED" | "PAID" | "PICKING" | "SHIPPED" | "CANCELLED";
  createdAtMs: number;
  version: number;
  shippingAddress: {
    recipient: string;
    line1: string;
    city: string;
  };
  lines: ReadonlyArray<{
    sku: string;
    quantity: number;
    salePriceMinor: number;
  }>;
  internalRiskScore: number;
  internalNote: string;
}>;
```

These fields serve very different roles: `ownerUserId` for authorization, `version` to prevent lost updates, `internalRiskScore` and `internalNote` for internal operations, `lines` for pricing calculations, and `state` for workflow tracking.

An API returning the raw record below carries clear risks:

```ts
// Anti-pattern: lacks permission checks and response contracts.
async function unsafeGetOrder(
  orderId: string,
  repository: { findById(id: string): Promise<OrderRecord | null> }
) {
  return repository.findById(orderId);
}
```

If the HTTP layer automatically serializes the return value, callers can see `internalRiskScore`, `internalNote`, or unauthorized addresses. Moreover, renaming `state` or moving `lines` into another table can accidentally change the JSON response. Clients become coupled to internal server engineering details.

**The issue is not that the record has many fields**, but that a representation designed for **internal management** becomes an **uncontrolled public contract**.

## 2. Data Boundaries and the Role of Mappers

You can picture the system along ingress and egress paths:

```mermaid
flowchart LR
    A["HTTP / Queue / SDK<br/>Untrusted data"] --> B["Parse + validate<br/>Input DTO"]
    B --> C["Map to command<br/>and business context"]
    C --> D["Processing logic<br/>Internal data"]
    D --> E["Persist / read data<br/>Repository"]
    D --> F["Output mapping<br/>Response DTO"]
    F --> G["Serialize per<br/>API contract"]
```

Responsibilities to keep distinct:

| Component | Responsibility | Must avoid |
|---|---|---|
| **Input schema / parser** | Validate JSON, types, lengths, ranges, and allowed fields | Assuming TypeScript automatically validates HTTP data |
| **Input mapper** | Convert input into commands or meaningful internal values | Blindly copying all request fields onto records |
| **Domain/application logic** | Enforce invariants, permissions, and business rules | Depending on JSON field names from a specific API version |
| **Repository/storage adapter** | Map stored data; manage transactions and versions | Exposing table/ORM layouts in public responses |
| **Output mapper** | Construct only publishable fields, renaming/formatting per contract | Spreading objects that hold sensitive data |
| **Serializer/transport** | Encode DTOs into JSON, Protobuf, or agreed formats | Deciding business semantics of fields |

A single boundary can combine roles in a small function when the system is simple. Still keep clear **which data is trusted**, **which data may be written**, and **which data may leave to consumers**.

## 3. Building Contracts from API Consumer Needs

Before writing mappers, define requests/responses around **consumer tasks**, not database column counts.

For example, a user's own order-lookup API can publish:

```json
{
  "id": "order-42",
  "status": "preparing",
  "placedAt": "2026-01-10T09:30:00.000Z",
  "currency": "VND",
  "totalMinor": 240000,
  "items": [
    {
      "sku": "BOOK-A",
      "quantity": 2,
      "unitPriceMinor": 120000
    }
  ]
}
```

Contract decisions should be explicit:

- `id` is the public order identifier, not necessarily the internal database key.
- `status` uses consumer-facing vocabulary without forcing clients to learn every internal workflow state.
- `placedAt` uses an ISO 8601 timestamp with defined timezone; the example uses UTC.
- `totalMinor` and `unitPriceMinor` are integers in the **currency's minor unit**; for VND here, that is dong, not cents.
- `items` reflect prices at **purchase time**, never replaced by current catalog prices.
- `ownerUserId`, `internalRiskScore`, `internalNote`, and shipping address are absent.

This is a **purpose-built contract**, not a complete mirror of the entity. A courier view might need shipping address and recipient name without internal pricing; an accounting view might need different totals. **Never force one giant DTO onto every role**.

## 4. Output Mapping Using an Allowlist of Fields

A mapper function can accept an authorized record and construct a brand-new object matching the contract:

```ts
type PublicOrderStatus =
  | "pending" | "paid" | "preparing" | "shipped" | "cancelled";

type OrderItemResponseV1 = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type OrderResponseV1 = Readonly<{
  id: string;
  status: PublicOrderStatus;
  placedAt: string;
  currency: "VND";
  totalMinor: number;
  items: ReadonlyArray<OrderItemResponseV1>;
}>;

function assertNever(value: never): never {
  throw new Error("Unmapped internal state: " + value);
}

function mapPublicStatus(
  state: OrderRecord["state"]
): PublicOrderStatus {
  switch (state) {
    case "CREATED": return "pending";
    case "PAID": return "paid";
    case "PICKING": return "preparing";
    case "SHIPPED": return "shipped";
    case "CANCELLED": return "cancelled";
    default: return assertNever(state);
  }
}

function toOrderResponseV1(order: OrderRecord): OrderResponseV1 {
  const items = order.lines.map((line) => ({
    sku: line.sku,
    quantity: line.quantity,
    unitPriceMinor: line.salePriceMinor,
  }));

  let totalMinor = 0;
  for (const line of order.lines) {
    const amount = line.quantity * line.salePriceMinor;
    totalMinor += amount;
  }
  if (!Number.isSafeInteger(totalMinor) || totalMinor < 0) {
    throw new Error("Invalid internal total amount");
  }

  return {
    id: order.id,
    status: mapPublicStatus(order.state),
    placedAt: new Date(order.createdAtMs).toISOString(),
    currency: "VND",
    totalMinor,
    items,
  };
}
```

`toOrderResponseV1` demonstrates an **explicit input → explicit output** transformation. It does not mutate `order`, read requests or databases, or rely on serializers to strip fields. Every published field appears intentionally in the returned object.

Adding `warehouseBin` to `OrderRecord` does not alter the response automatically. Changing internal state storage only requires updating `mapPublicStatus` if public vocabulary remains steady. `assertNever` lets the compiler catch unhandled enum cases when exhaustively matching `OrderRecord["state"]`.

**Limits of the example:** internal data is assumed already valid; real systems must ensure `createdAtMs` is a valid timestamp, quantities/unit prices are safe integers, and taxes/multiplications obey domain rules. `toISOString()` throws if the timestamp is invalid. The summation only multiplies unit price × quantity; if discounts, taxes, refunds, or shipping fees apply, compute totals per proper accounting contracts rather than inferring from missing fields.

### Why Avoid Object Spread?

```ts
// Unsafe for public DTOs: carries along all internal fields.
const exposed = { ...order };

// Also risky: as soon as the model adds a sensitive field later,
// the serializer may emit it automatically.
const exposedAgain = { ...order, status: mapPublicStatus(order.state) };

// Instead: use a mapper with an explicit allowlist of fields.
const publicDto = toOrderResponseV1(order);
```

These lines assume `order` is an existing `OrderRecord`. Avoid "spread everything then delete a few sensitive fields": any newly added field can leak if a developer forgets to add it to the denylist. **Output allowlists** are safer and more stable than denylists.

## 5. Input Mapping: Requests Are Not Internal Entities

Ingress risks are commonly called **mass assignment / overposting**: clients send disallowed fields such as `state`, `ownerUserId`, or `internalRiskScore`, and the server copies the whole body onto the record.

```ts
// Anti-pattern:
function unsafeUpdateOrder(
  order: OrderRecord,
  body: Record<string, unknown>
) {
  return { ...order, ...body };
}

// Request might contain state: "SHIPPED" or another ownerUserId.
```

Instead, an address-update request should accept **only the address**, taking the order ID from the route, user identity from authentication, and evaluating business conditions on the server.

### 5.1. Dedicated Input Contract

```ts
type ShippingAddress = Readonly<{
  recipient: string;
  line1: string;
  city: string;
}>;

type ChangeAddressRequestV1 = Readonly<{
  shippingAddress: ShippingAddress;
}>;

type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: string; message: string }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseChangeAddressBody(
  body: unknown
): ParseResult<ChangeAddressRequestV1> {
  if (!isRecord(body) ||
      Object.keys(body).some((key) => key !== "shippingAddress")) {
    return {
      ok: false,
      code: "INVALID_BODY",
      message: "Body may only contain shippingAddress",
    };
  }

  const address = body.shippingAddress;
  if (!isRecord(address) ||
      Object.keys(address).some((key) =>
        !["recipient", "line1", "city"].includes(key)
      )) {
    return {
      ok: false,
      code: "INVALID_ADDRESS",
      message: "Invalid address structure",
    };
  }

  const keys = ["recipient", "line1", "city"] as const;
  for (const key of keys) {
    const value = address[key];
    if (typeof value !== "string" ||
        value.trim().length === 0 ||
        value.trim().length > 200) {
      return {
        ok: false,
        code: "INVALID_FIELD",
        message: "Address is missing a field or has invalid length",
      };
    }
  }

  // Construct a new record only after validating all fields.
  return {
    ok: true,
    value: {
      shippingAddress: {
        recipient: (address.recipient as string).trim(),
        line1: (address.line1 as string).trim(),
        city: (address.city as string).trim(),
      },
    },
  };
}
```

The parser accepts `unknown`, validates structure and length, rejects out-of-contract fields, and produces a new record with **only the three permitted fields**. If a client sends top-level `state` or `internalNote` inside the address, the request is rejected.

**Rejecting** unknown fields is an illustrative policy. Some APIs ignore unknown fields for forward compatibility; even with that policy, **map only permitted fields** and never copy unknown properties onto the model. Never trust hiding an input box in the UI as defense against mass assignment.

### 5.2. Use an Internal Command Decoupled from HTTP

```ts
type ChangeAddressCommand = Readonly<{
  orderId: string;
  actorUserId: string;
  newAddress: ShippingAddress;
}>;

function toChangeAddressCommand(
  orderId: string,
  actorUserId: string,
  request: ChangeAddressRequestV1
): ChangeAddressCommand {
  return {
    orderId,
    actorUserId,
    newAddress: request.shippingAddress,
  };
}
```

This decouples HTTP shape from operation intent. Another consumer like a queue or CLI can build the same `ChangeAddressCommand` through its own adapter without tying business logic to the HTTP JSON key `shippingAddress`.

**Identity never comes from the body.** `actorUserId` must come from a server-verified authentication context, never a client-claimed string.

## 6. Orchestration: Authorization, Invariants, and Conditional Writes

Mappers do not replace business services. After parsing a request, the server must still verify the user is allowed to change the address and the order is in an editable state. Under concurrent updates, protect against overwriting newer versions.

Here is an orchestration pattern composing the types and functions above:

```ts
type OrderRepository = Readonly<{
  findById(id: string): Promise<OrderRecord | null>;
  saveIfVersion(
    updated: OrderRecord,
    expectedVersion: number
  ): Promise<boolean>;
}>;

type ApiError = Readonly<{
  error: Readonly<{ code: string; message: string }>;
}>;

type ApiResult<T> =
  | Readonly<{ status: 200; body: T }>
  | Readonly<{ status: 400 | 404 | 409; body: ApiError }>;

function apiError(
  status: 400 | 404 | 409,
  code: string,
  message: string
): ApiResult<never> {
  return { status, body: { error: { code, message } } };
}

async function changeOrderAddress(
  orderId: string,
  actorUserId: string,
  requestBody: unknown,
  repository: OrderRepository
): Promise<ApiResult<OrderResponseV1>> {
  const parsed = parseChangeAddressBody(requestBody);
  if (!parsed.ok) {
    return apiError(400, parsed.code, parsed.message);
  }

  const command = toChangeAddressCommand(
    orderId, actorUserId, parsed.value
  );
  const order = await repository.findById(command.orderId);

  // Example uses 404 for both missing and unauthorized,
  // avoiding revealing whether an ID belongs to another user.
  if (order === null || order.ownerUserId !== command.actorUserId) {
    return apiError(404, "NOT_FOUND", "Order not found");
  }
  if (order.state !== "CREATED") {
    return apiError(409, "ORDER_LOCKED",
      "Order no longer permits changing address");
  }

  const nextOrder: OrderRecord = {
    ...order, // Internal spread, not public response.
    shippingAddress: command.newAddress,
    version: order.version + 1,
  };
  const saved = await repository.saveIfVersion(
    nextOrder, order.version
  );
  if (!saved) {
    return apiError(409, "VERSION_CONFLICT",
      "Order was updated by another request");
  }
  return { status: 200, body: toOrderResponseV1(nextOrder) };
}
```

In a real implementation, `saveIfVersion` must **check the version and write atomically**, e.g., via a conditional update `WHERE id = ? AND version = ?` or an appropriate transaction. Reading the version first and writing unconditionally later lets concurrent requests overwrite each other.

A note on permissions and errors: returning 404 for resources not owned by the caller is **one policy**. Some APIs return 403; pick consistently and avoid leaking sensitive info through error messages or response timing.

This example omits HTTP token authentication, rate limiting, retries, database errors, safe logging, and idempotency. Those belong to transport and infrastructure layers. Also ensure `version` increments remain within safe integer bounds; database-managed versions can be used.

## 7. Distinguishing Three Kinds of Mapping Across Boundaries

There are typically at least three mapper families:

| Boundary | Input | Output | Goal |
|---|---|---|---|
| **API ingress** | Request JSON, query, message | Validated internal command/value | Prevent arbitrary inputs from tampering with models |
| **Storage adapter** | Database rows/documents | Domain record or compute structure | Prevent storage schemas from dictating logic |
| **API egress** | Domain outcome or read model | Response DTO/protocol schema | Prevent internal fields/lifecycle from leaking |

**Input mappers** should not decide whether a user is allowed to edit an order: that belongs to business rules and authorization. **Output mappers** should not open transactions to fetch more data: if relations are needed, the query layer or application service should prepare authorized data up front. **Storage mappers** know column names, while business logic stays decoupled from how an ORM represents relationships.

Explicit boundaries do not mean every function needs a mapper class and deep abstractions. A small, pure, well-tested `toOrderResponseV1` function is often enough. Add shared machinery only when contract count and real needs demand it.

## 8. Mapping Relationships: IDs, Nested DTOs, and Lists

Internal models may store `customerId`, `productId`, `orderId`, and related tables; the API does not need to return a huge object graph.

| Need | Reasonable response | Avoid |
|---|---|---|
| List of 20 orders | ID, status, timestamp, total | Loading full addresses, all history rows, and internal notes |
| Single order detail | Lines and locked prices; authorized info | Recomputing historical prices from current Product prices |
| Product picker | ID, name, price, availability status | Sending the entire inventory/warehouse model |
| Summary report | Grouped by day/status; counts/totals | Returning millions of rows for client-side summation when queries can aggregate |

A listing API should define **filtering, sorting, pagination, and max item limits**. If the server loads 100,000 orders and then calls `slice(0, 20)`, a small DTO will not fix source query cost.

Watch out especially for **N+1 queries**: fetching 100 orders and then running separate customer and line queries per order. Use batch loading, field-selective joins, or database-level projections; note that one-to-many joins multiply rows and require proper grouping. Never assume one strategy is fastest across all workloads.

### Views by Permission and Role

Shipping addresses may be needed by delivery couriers yet unnecessary for revenue reports. Instead of returning one all-inclusive `OrderResponseV1` and expecting each client to hide fields, define dedicated contracts such as `PickingOrderV1` for users authorized to handle fulfillment. **Authorization runs before building or serving sensitive views**; separate DTO names do not replace authorization.

## 9. Normalizing Type and Semantic Differences

Internal structures and external protocols may represent the same concept differently. Mappers must bridge those differences explicitly:

| Concept | Internal representation | API representation | Note |
|---|---|---|---|
| Timestamp | `createdAtMs` (epoch milliseconds) | `placedAt` ISO 8601 UTC | Never use timestamps with unclear units |
| Currency | Minor-unit integer / Decimal | `totalMinor` + `currency` | Avoid ambiguity between VND and cents |
| Status enum | `PICKING` | `preparing` | Exhaustively checked state mapping |
| Missing data | `undefined` or absent relation | `null` or omitted field per schema | Distinguish "unknown" from "none" |
| ID | Internal key or ID object | Stable public string | Avoid guessable IDs if secret; IDs themselves do not grant access |
| List | Internal collection or iterator | Ordered array | Cap sizes and define ordering contracts |
| Binary/buffer | Typed array, ArrayBuffer | Defined binary format or numeric JSON | Document endianness, types, versions, layout if needed |
| Errors | Exceptions, domain errors, typed results | HTTP status + stable error code | Never leak stack traces or internal SQL |

**Never serialize structures containing `Map`, `Set`, `Date`, `BigInt`, or cyclic references directly and assume JSON handles them properly.** For example, `JSON.stringify(new Map(...))` does not serialize entries as objects/arrays, and `JSON.stringify(1n)` throws without a custom converter. Map boundary data into representations the protocol actually supports.

For numbers exceeding JavaScript's safe integer range, never casually convert `bigint` to `number`: precision loss can occur. Contracts can choose decimal strings or protocol-supported numeric formats paired with explicit parsing rules.

### Missing Values Have Special Meaning in Updates

In PATCH, an **omitted field** usually means "no change"; `null` can mean "clear value" or be a valid value. Merging both with `??` can accidentally clear fields or fail to process clear requests. Define dedicated PATCH contracts with per-field semantics; if needed, use explicit `set`/`clear` operations.

## 10. Version Independence Between API and Internal Models

One of the biggest benefits of boundary mapping is that **the API does not have to change on every internal refactor**.

For example:

- Initially the database had one `status` column; later internally split into `workflowState` and `fulfilmentState`.
- Internally timestamps switched from milliseconds to a different datetime library.
- Product data moved from one table to multiple tables, or from ORM entities to SoA.
- An optimization field was added to the record for caching.

When responses are constructed per the published contract, mappers can absorb those changes while clients continue seeing a stable `OrderResponseV1`, provided public semantics stay intact.

### When API v2 Is Needed

Not every change can be hidden inside a mapper. If `totalMinor` changes from pre-discount total to post-discount total, or public status enums change in a way that breaks older clients, manage the **breaking change**:

1. Identify the semantic change and affected clients.
2. Define a v2 schema or versioning scheme per product conventions.
3. Maintain the v1 adapter when transition compatibility is required.
4. Write **contract tests** for both v1 and v2.
5. Monitor legacy usage before retiring older versions.

```ts
// Two contracts can be built from the same source model.
type OrderResponseV2 = Readonly<{
  orderId: string;
  lifecycle: Readonly<{ stage: PublicOrderStatus }>;
  placedAt: string;
  money: Readonly<{ currency: "VND"; totalMinor: number }>;
}>;

function toOrderResponseV2(order: OrderRecord): OrderResponseV2 {
  const v1 = toOrderResponseV1(order);
  return {
    orderId: v1.id,
    lifecycle: { stage: v1.status },
    placedAt: v1.placedAt,
    money: { currency: v1.currency, totalMinor: v1.totalMinor },
  };
}
```

This shows **structural divergence** to illustrate versioning; in practice, introduce v2 only for necessary changes to avoid multiplying versions and maintenance burden. Having `toOrderResponseV2` call v1 can work while semantics align, yet once v2 rules diverge, map independently to avoid unwanted coupling.

## 11. Data Ownership and Mutable State

Separating models from DTOs also **limits who can mutate data**:

- The server owns internal records and business invariants.
- Consumers receive read-contract DTOs, not references capable of mutating server memory.
- To make changes, consumers send a **command/request** with permitted fields.
- The server verifies permissions, input data, current state, and version before committing.

With HTTP JSON, serialization over the network ensures clients hold no references to server objects. However, **within the same process**, a mapper returning internal mutable arrays or nested objects directly can let another consumer mutate source data:

```ts
// Do not let internal DTOs share mutable arrays:
function unsafeItemsView(order: OrderRecord) {
  return { items: order.lines };
}

// Create new result records publishing only required fields:
function safeItemsView(order: OrderRecord) {
  return {
    items: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
    })),
  };
}
```

`safeItemsView` builds new item objects; containing only primitive strings/numbers, it leaks no mutable nested references this way. TypeScript's `Readonly` helps, yet does not freeze objects at runtime. Likewise, avoid blindly deep-copying everything: allocation costs can be high; choose based on ownership, lifecycles, and consistency needs.

## 12. Is Mapping Expensive? Trade-Offs with DOD

Mapping into new objects and formats consumes CPU, memory, and GC time. Yet **eliminating boundaries altogether** to save a copy risks tight coupling, data leaks, and hard-to-fix authorization bugs. Evaluate **total pipeline cost**:

| Processing path | Reasonable design | Performance considerations |
|---|---|---|
| API returning one order | Mapper from record/read model to DTO | Creating a few objects is usually tiny relative to network/DB I/O; measure |
| API returning thousands of orders | Query only needed fields, map in batches | Avoid N+1, unused objects, oversized payloads |
| Exporting millions of records | Streaming/iterators/chunks + output schema | Never hold all intermediate DTOs in RAM |
| Internal numeric vector math | SoA/typed arrays, batch loops | Never build DTOs inside hot loops |
| ECS simulation | Component stores tuned for systems | Map to DTOs at API exit; never serialize raw archetypes/chunks |
| High-performance binary protocol | Explicit versioned buffer schema | Control padding, alignment, endianness, lifetime, ownership |

### 12.1. Map at Boundaries, Not on Every Loop Iteration

Suppose an ECS system updates 100,000 entities across `positionX`, `positionY`, `velocityX`, and `velocityY` arrays. Do not turn every entity into an HTTP object each frame before computing movement. Build DTOs only for the entities actually requested by the API, at **egress time**.

```ts
type PositionColumns = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float32Array;
  y: Float32Array;
}>;

type PositionDto = Readonly<{
  id: string;
  x: number;
  y: number;
}>;

function toPositionDtos(
  columns: PositionColumns,
  selectedIndices: ReadonlyArray<number>
): PositionDto[] {
  const count = columns.ids.length;
  if (columns.x.length !== count || columns.y.length !== count) {
    throw new Error("Position columns do not match in length");
  }

  return selectedIndices.map((index) => {
    if (!Number.isInteger(index) || index < 0 || index >= count) {
      throw new Error("Invalid entity index");
    }
    return {
      id: columns.ids[index],
      x: columns.x[index],
      y: columns.y[index],
    };
  });
}
```

This converts **only** the selected entities into response DTOs. The buffers remain in SoA layout for hot scans. In real systems, derive `selectedIndices` from authorization, cap element counts, ensure consistent snapshots, and handle `NaN`/`Infinity` (JSON cannot represent these as normal numbers). `Float32Array` has limited floating-point precision.

### 12.2. Batching, Cache, and SIMD Do Not Replace Contracts

Batching cuts per-item orchestration overhead; contiguous layouts aid locality and can enable SIMD. Yet faster computation does not license leaking internal layouts on the API. If binary formats are needed for throughput, **define an external binary schema** with versions, units, byte order, and bounds, and map internal buffers to that schema. Never ship raw memory regions and force consumers to guess.

Optimization decisions must rest on measurements: query time, mapping time, response size, allocated objects, allocations, p95/p99 latency, cacheability, and serialization cost. Speeding up a pipeline must preserve **semantics and security**.

## 13. Contract Testing and Mapper Verification

Tests can be organized by boundary:

1. **Input validation tests:** valid data; wrong types; missing fields; extra fields; disallowed fields caller attempts to overwrite; length/size limits.
2. **Output allowlist tests:** responses contain only approved fields and never leak `internalRiskScore`, `internalNote`, or `ownerUserId`.
3. **Mapping semantics tests:** internal state → public status; epoch milliseconds → ISO UTC; currency units and historical pricing; `null`/missing.
4. **Authorization/ownership tests:** cannot read or mutate others' orders; different roles receive their respective views.
5. **Concurrency tests:** two requests with the same version; only one conditional write succeeds; newer updates are not overwritten.
6. **Contract/version tests:** v1 response schema stays unchanged across storage refactors; v2 obeys its own contract.
7. **Integration tests:** serialization, API status/error codes, pagination limits, join queries, and realistic data.
8. **Performance tests:** large record counts; batch mapping, streaming export, payload size, and I/O vs. mapping cost breakdown.

### Example Allowlist and Mass-Assignment Test

These checks use the types/functions from earlier sections:

```ts
const sampleOrder: OrderRecord = {
  id: "order-42",
  ownerUserId: "user-7",
  state: "PICKING",
  createdAtMs: Date.parse("2026-01-10T09:30:00.000Z"),
  version: 3,
  shippingAddress: {
    recipient: "Mai",
    line1: "5 Street A",
    city: "Ho Chi Minh City",
  },
  lines: [{
    sku: "BOOK-A",
    quantity: 2,
    salePriceMinor: 120_000,
  }],
  internalRiskScore: 0.8,
  internalNote: "Do not expose to API",
};

const response = toOrderResponseV1(sampleOrder);
const serialized = JSON.stringify(response);
if (serialized.includes("internalRiskScore") ||
    serialized.includes("internalNote") ||
    serialized.includes("ownerUserId")) {
  throw new Error("Response leaked internal fields");
}
if (response.status !== "preparing" ||
    response.totalMinor !== 240_000) {
  throw new Error("Incorrect response semantic mapping");
}

const injected = parseChangeAddressBody({
  shippingAddress: {
    recipient: "Mai",
    line1: "5 Street B",
    city: "Ho Chi Minh City",
  },
  state: "SHIPPED",
});
if (injected.ok) {
  throw new Error("Parser must reject client-supplied state field");
}
```

These tests help catch regressions, yet **do not replace** access-control audits and live endpoint testing. Also verify no alternate code path returns raw `sampleOrder` or logs/serializes sensitive records elsewhere.

## 14. Common Misconceptions

**"Using DTOs is just renaming fields."** No. DTOs define public contracts, data scope, permissions, and semantics independent of internal storage.

**"Marking fields `private` or `Readonly` in TypeScript makes serialization safe."** No. Compile-time type modifiers do not control which JSON keys are emitted. Use mappers/serializers with explicit allowlists.

**"Having a mapper means input validation isn't needed."** False. Mappers are only safe when backed by input contracts validated at trust boundaries; TypeScript types do not validate runtime HTTP payloads.

**"Having an input schema means authorization checks aren't needed."** False. A structurally valid request can still attempt to modify another user's record or perform an unauthorized action.

**"Hiding sensitive fields in the client UI is enough."** False. Data returned to the client can still be inspected in network/debug tools. The server must filter at the source.

**"Everything must always be deep-copied everywhere."** No. Mappings can project a few fields, stream chunks, or adapt layouts; copying cost must be balanced against immutability and ownership.

**"Changing database schema means bumping the API version."** Not necessarily. When external semantics stay identical, mappers hide internal changes. Change the API only when the public contract genuinely changes.

**"Using ECS/SoA makes clean APIs impossible."** False. Keep optimized layouts in the core and convert to stable contracts at boundaries only for requested data.

## 15. Practice Exercises

### Scenario A — User Profile API

An internal record has `id`, `email`, `displayName`, `passwordHash`, `roles`, and `lastLoginIp`. Public pages need only ID, display name, and avatar. An API currently returns the full record and lets the client hide fields.

> **Hint:** Create `PublicProfileV1` with only permitted fields and an allowlist output mapper; enforce separate authorization for "my own profile" APIs. Never send `passwordHash` or `lastLoginIp` and rely on the UI to hide them.

### Scenario B — Mass Assignment When Editing an Order

`PATCH /orders/:id` allows changing shipping address, yet the code runs `{ ...order, ...request.body }`. A caller adds `state: "SHIPPED"`.

> **Hint:** Parse input accepting only the address, obtain user identity from authentication context, convert into a command, check order state and permissions, and perform a version-conditional write. Never copy request bodies straight onto entities.

### Scenario C — Storage Refactor

The backend changes `createdAtMs` to another timestamp type and splits `state` into two technical states. Older mobile apps still expect `placedAt` and `status`.

> **Hint:** Preserve the v1 contract through the output mapper. Convert timestamps to ISO UTC and map internal states via explicit rules. Introduce API v2 only when external semantics must change.

### Scenario D — 100,000 Positions in ECS

A simulation loop stores positions in SoA. A monitoring API requests coordinates for only 100 visible entities. Should the entire SoA be converted into an array of objects every frame?

> **Hint:** No. Keep SoA for the simulation loop, determine the 100 authorized entity IDs/indexes, and build DTOs only for the requested subset at egress time. Under concurrent updates, define snapshots or consistent read rules.

## Conclusion

**Mapping at boundaries instead of letting internal structures leak outward** keeps **API contracts aligned with real consumer needs**, rather than becoming snapshots of databases, internal objects, or memory layouts. On ingress, parse/validate and build commands with permitted fields and identities; on egress, construct DTOs via **allowlists**, normalize types, units, and semantics, and protect sensitive info. Keep business rules, authorization, and conditional writes in their rightful layers rather than letting mappers silently take over those jobs. With explicit boundaries, DOP preserves clear contracts, testable logic, and minimal shared mutation, while DOD remains free to optimize SoA, ECS, batching, or SIMD in the core without breaking the public API on every internal optimization.
