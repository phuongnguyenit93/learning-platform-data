# Distinguishing Transport Data, Domain Data, and Storage Representations

In **Data Oriented Programming (DOP)**, data does not necessarily have a single shape everywhere. A message sent over HTTP, the data processed by business rules, and the columns written to a database have **different purposes, lifecycles, and constraints**. Reusing one object type across all three may look convenient at first, but it often causes API changes to break the database, exposes internal fields, or feeds unvalidated data into business decisions.

This lesson belongs to the **Data APIs** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will distinguish **transport/wire data**, **domain data**, and **persistence representation**; then build transformations with clear contracts, minimal mutable state, and high testability. Those same principles apply when designing batch-processing pipelines and optimizing memory layout, locality, ECS, or SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the responsibilities of **request/response DTOs**, **domain models**, **storage records**, and **read projections**.
2. Explain why two representations can contain similar fields yet **do not share the same contract**.
3. Place decoding, structural validation, normalization, business invariant checks, atomic writes, and response transformation in the right locations.
4. Design mappings between layers without letting the API or database accidentally dictate domain rules.
5. Safely handle differences in IDs, units, date/time, numeric types, missing/null values, enums, and version compatibility.
6. Know when to use array/column structures and batch processing internally **without altering external API contracts**.

## 2. Three Data Shapes, Three Reasons to Exist

Suppose a service receives an order-creation request. The client sends JSON over HTTP, the system decides whether the order can be created, and then persists the data into relational tables.

| Representation Layer | Question to Answer | Primarily Optimized For | Example |
| --- | --- | --- | --- |
| **Transport (wire / DTO)** | How do external parties send and receive data? | Protocol, compatibility, JSON/schema, authorization, error messages | `customerId`, `lines`, `quantityText`. |
| **Domain** | What does the data mean and how may it change? | Invariants, valid states, meaningful names, infrastructure-independent decisions | `CreateOrderCommand`, `Order`, `quantity: number`, `status: "pending"`. |
| **Storage** | How must data be stored and retrieved reliably and consistently? | Keys, column types, indexes, transactions, queries, migrations | `orders.status_code`, `order_lines.quantity_int`, foreign keys. |

An **API response** is also transport data, yet it does not necessarily share the shape of the **API request**: the client must not supply server-issued fields such as new IDs, official statuses, or write timestamps.

**Transport data does not mean only JSON**, and **storage data does not mean only SQL**. HTTP, gRPC, CSV, and message queues are all transport boundaries; relational databases, document stores, key-value stores, and binary files are all storage representations. What matters is **each boundary's contract**, not the technology name.

### One Object Should Not Carry Every Role

Example of a shared type:

~~~typescript
type EverythingOrder = {
  id?: string;
  customerId: string;
  statusCode?: number;
  quantityText?: string;
  quantity?: number;
  createdAtMs?: number;
  databaseVersion?: number;
};
~~~

This type raises hard-to-answer questions: Is `statusCode` sent by the client? When `quantityText` and `quantity` disagree, which field is authoritative? Can an order be created without an ID? Should `databaseVersion` be exposed on the public API? Optional properties do not prevent **invalid states**.

Instead, represent each stage with a structure containing sufficient information and only the fields permitted at that stage.

## 3. Viewing Transformations as a Pipeline

~~~mermaid
flowchart LR
    A["HTTP JSON / Message"] --> B["Decode: structural check"]
    B --> C["Convert: normalize types and units"]
    C --> D["Domain: check invariants and decide"]
    D --> E["Commit: atomic write"]
    E --> F["Storage: tables / documents / events"]
    E --> G["Presenter: response DTO"]
    G --> H["HTTP JSON response"]
    F --> I["Load + validate mapping"]
    I --> J["Domain / Read projection"]
~~~

Each arrow is a transformation with a contract:

| Step | Input | Output or Error |
| --- | --- | --- |
| Decode | `unknown` from external source | Structurally valid DTO or schema/type error. |
| Convert | Validated DTO | Command with internal types and units or conversion error. |
| Decide | Command + trusted domain facts | Domain decision/value or business error. |
| Commit | Decision + current storage state | Persisted result or conflict/infrastructure error. |
| Persist mapping | Accepted domain value | Records/columns matching storage schema. |
| Present | Publishable result | Public response DTO without leaking internal data. |

**Note on ordering:** in real implementations, mapping to storage records usually occurs **before** the commit operation, and the presenter returns success **only after** the commit completes. The diagram illustrates logical responsibilities; it does not require them to be independent services or execute in the exact same physical order in every system.

Separating transformations limits hard-to-track mutable state: instead of continually mutating one object from request arrival to DB write, each step **receives qualified data and produces a new value**. Local mutation inside a function can still be used when memory ownership is clear.

## 4. Example: An Order Across Three Representation Layers

Suppose API version 1 accepts quantity as a **decimal digit string** for compatibility with a legacy client. A brand-new API could choose JSON numbers, but using strings here highlights the conversion boundary clearly.

### 4.1. Request DTO on the Wire

~~~http
POST /v1/orders
Content-Type: application/json
~~~

~~~json
{
  "customerId": " C-01 ",
  "lines": [
    { "productId": "P-10", "quantityText": "2" },
    { "productId": "P-20", "quantityText": "3" }
  ],
  "note": null
}
~~~

This request contract specifies:

- `customerId` is a client-supplied string; leading/trailing whitespace is normalized per API policy.
- `lines` is an array of objects, each having string `productId` and `quantityText`.
- `quantityText` is a string containing only non-negative decimal digits, no plus sign, no whitespace, and no leading zeros (except `"0"` itself). `"0"` is **parseable** but invalid for placing an order.
- `note` may be absent or `null`; **specifically for CREATE in this example**, both mean "no note". The note string needs length validation at the business step.
- The client cannot choose `orderId`, `status`, or `createdAt`; the server is responsible for determining them.

In particular, **the wire contract has no authority to assert stock availability**. The client may have seen a quantity in the UI, but that value can be stale.

### 4.2. Domain Data After Conversion

~~~typescript
type CreateOrderCommand = Readonly<{
  customerId: string;          // normalized
  lines: readonly Readonly<{
    productId: string;
    quantity: number;          // parsed integer
  }>[];
  note: string | null;
}>;

type OrderStatus = "pending" | "confirmed";

type Order = Readonly<{
  id: string;                  // system-assigned
  customerId: string;
  status: OrderStatus;
  createdAtMs: number;         // Unix epoch, milliseconds
  lines: CreateOrderCommand["lines"];
  note: string | null;
}>;
~~~

The domain model does not carry `quantityText`, because here quantity has already been interpreted as a number. Status uses meaningful names (`"pending"`, `"confirmed"`) rather than database column codes. `createdAtMs` carries an **explicit time unit**; never mix seconds and milliseconds.

### 4.3. Storage Representation

An illustrative relational schema:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    status_code SMALLINT NOT NULL CHECK (status_code IN (1, 2)),
    created_at_ms BIGINT NOT NULL,
    note_text VARCHAR(500) NULL
);

CREATE TABLE order_lines (
    order_id VARCHAR(64) NOT NULL REFERENCES orders(id),
    line_index INTEGER NOT NULL CHECK (line_index >= 0),
    product_id VARCHAR(64) NOT NULL,
    quantity_int INTEGER NOT NULL
        CHECK (quantity_int BETWEEN 1 AND 100),
    PRIMARY KEY (order_id, line_index),
    UNIQUE (order_id, product_id)
);
~~~

For example, `status_code = 1` represents `pending` and `2` represents `confirmed`. That is a **storage adapter convention**, not something the client needs to know. Some databases might use an enum type, string, or lookup table instead of numeric codes.

The one-to-many relationship is split into `orders` and `order_lines`; the domain structure can still hold the lines inside a single `Order`. **Storage representation is an implementation choice** and should not force all business code to work with separate flat rows.

Here we illustrate only two tables. A real system also needs references to customers/products, historical pricing data, transaction details, query indexes, and business-appropriate deletion policies.

## 5. TypeScript Example: Explicit Staged Transformations

The code snippets in this section can be placed in order in a single TypeScript file. They describe the **decode → decide → map** portion without connecting to a database or executing transactions.

### 5.1. Results and Errors as Data

~~~typescript
type Stage = "structure" | "conversion" | "domain";

type Issue = Readonly<{
  stage: Stage;
  path: string;
  code: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T>(issues: readonly Issue[]): Result<T> {
  return { ok: false, issues };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}
~~~

Keeping errors as data lets clients or the HTTP layer return specific codes and field locations. It is an **output contract**, rather than forcing callers everywhere to catch exceptions and parse message strings.

### 5.2. Decode: Check Request Shape Only

~~~typescript
type WireLine = Readonly<{
  productId: string;
  quantityText: string;
}>;

type CreateOrderRequest = Readonly<{
  customerId: string;
  lines: readonly WireLine[];
  note: string | null;
}>;

function decodeRequest(input: unknown): Result<CreateOrderRequest> {
  if (!isRecord(input)) {
    return failure([{
      stage: "structure", path: "$", code: "OBJECT_REQUIRED",
      message: "Body must be an object"
    }]);
  }

  const issues: Issue[] = [];
  const rawCustomerId = input["customerId"];
  const rawLines = input["lines"];
  const hasNote = Object.prototype.hasOwnProperty.call(input, "note");
  const rawNote = hasNote ? input["note"] : null;
  const lines: WireLine[] = [];

  if (typeof rawCustomerId !== "string") {
    issues.push({
      stage: "structure", path: "customerId", code: "STRING_REQUIRED",
      message: "customerId must be a string"
    });
  }

  if (!Array.isArray(rawLines)) {
    issues.push({
      stage: "structure", path: "lines", code: "ARRAY_REQUIRED",
      message: "lines must be an array"
    });
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const raw: unknown = rawLines[i];
      const path = "lines[" + i + "]";
      if (!isRecord(raw)) {
        issues.push({
          stage: "structure", path, code: "OBJECT_REQUIRED",
          message: "Order line must be an object"
        });
        continue;
      }

      const productId = raw["productId"];
      const quantityText = raw["quantityText"];
      if (typeof productId !== "string") {
        issues.push({
          stage: "structure", path: path + ".productId",
          code: "STRING_REQUIRED", message: "productId must be a string"
        });
      }
      if (typeof quantityText !== "string") {
        issues.push({
          stage: "structure", path: path + ".quantityText",
          code: "STRING_REQUIRED", message: "quantityText must be a string"
        });
      }
      if (typeof productId === "string" &&
          typeof quantityText === "string") {
        lines.push({ productId, quantityText });
      }
    }
  }

  if (rawNote !== null && typeof rawNote !== "string") {
    issues.push({
      stage: "structure", path: "note", code: "INVALID_NOTE",
      message: "note must be a string or null"
    });
  }

  if (issues.length > 0) return failure(issues);
  return success({
    customerId: rawCustomerId as string,
    lines,
    note: rawNote as string | null
  });
}
~~~

`decodeRequest` intentionally does not ask whether `"0"` can be ordered, nor does it look up the customer. It only proves the fields have the expected shape. Values like `undefined` can exist on a JavaScript object yet **are not valid JSON values**; in this example, if a caller directly passes `note: undefined`, the decoder rejects it.

### 5.3. Convert: Normalize and Interpret Values

~~~typescript
function toCommand(
  wire: CreateOrderRequest
): Result<CreateOrderCommand> {
  const issues: Issue[] = [];
  const customerId = wire.customerId.trim();
  const lines: { productId: string; quantity: number }[] = [];

  for (let i = 0; i < wire.lines.length; i++) {
    const line = wire.lines[i];
    const path = "lines[" + i + "]";

    if (!/^(0|[1-9][0-9]*)$/.test(line.quantityText)) {
      issues.push({
        stage: "conversion", path: path + ".quantityText",
        code: "INVALID_INTEGER_TEXT",
        message: "quantityText must be non-negative integer digits"
      });
      continue;
    }

    const quantity = Number(line.quantityText);
    if (!Number.isSafeInteger(quantity)) {
      issues.push({
        stage: "conversion", path: path + ".quantityText",
        code: "INTEGER_OUT_OF_RANGE",
        message: "Quantity exceeds safe integer range"
      });
      continue;
    }

    lines.push({ productId: line.productId.trim(), quantity });
  }

  if (issues.length > 0) return failure(issues);
  return success({
    customerId,
    lines,
    note: wire.note === null ? null : wire.note.trim()
  });
}
~~~

The conversion function produces domain values with explicit units; it does not enforce the rule "quantity must be between 1 and 100". The string `"0"` successfully converts to `0`, leaving the business rule to decide. `"2.5"` fails parsing; calling `parseInt("2.5")` and silently getting `2` would be a data-loss bug.

### 5.4. Domain: Check Rules Without Mutating External State

~~~typescript
type OrderFacts = Readonly<{
  orderIdFromServer: string;
  nowMs: number;
  activeCustomers: ReadonlySet<string>;
  availableByProduct: ReadonlyMap<string, number>;
}>;

function decideCreateOrder(
  command: CreateOrderCommand,
  facts: OrderFacts
): Result<Order> {
  const issues: Issue[] = [];

  if (!facts.activeCustomers.has(command.customerId)) {
    issues.push({
      stage: "domain", path: "customerId",
      code: "CUSTOMER_INACTIVE",
      message: "Customer is inactive"
    });
  }
  if (command.lines.length === 0) {
    issues.push({
      stage: "domain", path: "lines",
      code: "ORDER_EMPTY",
      message: "Order must contain items"
    });
  }
  if (command.note !== null && command.note.length > 500) {
    issues.push({
      stage: "domain", path: "note",
      code: "NOTE_TOO_LONG",
      message: "Note must be at most 500 characters"
    });
  }

  const seen = new Set<string>();
  for (let i = 0; i < command.lines.length; i++) {
    const line = command.lines[i];
    const path = "lines[" + i + "]";

    if (line.productId === "") {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "EMPTY_PRODUCT_ID", message: "Missing product ID"
      });
    }
    if (seen.has(line.productId)) {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "DUPLICATE_PRODUCT", message: "Duplicate product in order"
      });
    }
    seen.add(line.productId);

    if (line.quantity < 1 || line.quantity > 100) {
      issues.push({
        stage: "domain", path: path + ".quantity",
        code: "INVALID_QUANTITY", message: "Quantity must be between 1 and 100"
      });
    }

    const available = facts.availableByProduct.get(line.productId);
    if (available === undefined) {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "UNKNOWN_PRODUCT", message: "Product not found"
      });
    } else if (line.quantity > available) {
      issues.push({
        stage: "domain", path: path + ".quantity",
        code: "OUT_OF_STOCK", message: "Insufficient stock"
      });
    }
  }

  if (issues.length > 0) return failure(issues);
  return success({
    id: facts.orderIdFromServer,
    customerId: command.customerId,
    status: "pending",
    createdAtMs: facts.nowMs,
    lines: command.lines,
    note: command.note
  });
}
~~~

A command that passes validation **does not automatically become a saved order**. `activeCustomers` and `availableByProduct` are snapshots: if another request reserves stock in the meantime, the "in stock" check must be enforced again at the **atomic commit** step via a transaction, lock, or appropriate concurrency mechanism. `orderIdFromServer` and `nowMs` are facts supplied by the orchestration layer; the domain layer does not call the clock, query the database, or generate random IDs.

In a real system, the adapter/orchestrator must also validate the format of server-issued IDs and timestamps, ensure ID uniqueness on write, authorize order creation, and use idempotency keys to handle retried requests. This example illustrates only the decision contract.

### 5.5. Mapping Domain Values to Storage Records

~~~typescript
type OrderRow = Readonly<{
  id: string;
  customer_id: string;
  status_code: 1 | 2;
  created_at_ms: number;
  note_text: string | null;
}>;

type OrderLineRow = Readonly<{
  order_id: string;
  line_index: number;
  product_id: string;
  quantity_int: number;
}>;

type StoredOrder = Readonly<{
  header: OrderRow;
  lines: readonly OrderLineRow[];
}>;

function toStorage(order: Order): StoredOrder {
  return {
    header: {
      id: order.id,
      customer_id: order.customerId,
      status_code: order.status === "pending" ? 1 : 2,
      created_at_ms: order.createdAtMs,
      note_text: order.note
    },
    lines: order.lines.map((line, index) => ({
      order_id: order.id,
      line_index: index,
      product_id: line.productId,
      quantity_int: line.quantity
    }))
  };
}
~~~

`toStorage` does not write to the database itself. The persistence layer is responsible for executing a transaction that writes **both header and all lines**, preventing a state where the header is saved while lines are missing if the contract requires an intact order.

When **reading back from the database**, map `status_code` back to a domain value and check for unsupported codes, foreign-key consistency, `line_index` ordering, numeric bounds, and timestamp validity. Never blindly cast a raw DB row to `Order` and assume it is valid. For example:

~~~typescript
function decodeStoredStatus(code: number): Result<OrderStatus> {
  switch (code) {
    case 1: return success("pending");
    case 2: return success("confirmed");
    default: return failure([{
      stage: "conversion",
      path: "orders.status_code",
      code: "UNKNOWN_STORED_STATUS",
      message: "Unsupported stored status code"
    }]);
  }
}
~~~

**Do not silently default an unknown value to `"pending"`**, as that can turn a corrupted or newer-version record into a bogus valid state.

### 5.6. Presenter: Building the Response DTO

~~~typescript
type OrderResponse = Readonly<{
  orderId: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: string; // ISO 8601 UTC
  lines: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
}>;

function toResponse(order: Order): OrderResponse {
  return {
    orderId: order.id,
    status: order.status === "pending" ? "PENDING" : "CONFIRMED",
    createdAt: new Date(order.createdAtMs).toISOString(),
    lines: order.lines.map(line => ({
      productId: line.productId,
      quantity: line.quantity
    }))
  };
}
~~~

`toResponse` intentionally **does not** publish `note` and does not leak `status_code` or `created_at_ms`. Another application might expose notes depending on access rights; the key is **deliberately selecting public fields**, not returning the entire database row. The function assumes `createdAtMs` was issued and validated as a timestamp within `Date`'s supported range.

Example output:

~~~json
{
  "orderId": "O-900",
  "status": "PENDING",
  "createdAt": "2026-12-10T10:00:00.000Z",
  "lines": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-20", "quantity": 3 }
  ]
}
~~~

This is the **API's response contract**, not a directly serialized row. The server should return the order-created success status only after the storage layer confirms the corresponding transaction has committed.

### 5.7. Composing the Steps: Preparation vs. Successful Commit

~~~typescript
function prepareOrder(
  input: unknown,
  facts: OrderFacts
): Result<Order> {
  const wire = decodeRequest(input);
  if (!wire.ok) return wire;

  const command = toCommand(wire.value);
  if (!command.ok) return command;

  return decideCreateOrder(command.value, facts);
}

// In a real adapter (pseudocode):
// 1. Authenticate/authorize.
// 2. Decode and prepareOrder.
// 3. Inside a transaction: check current inventory,
//    reserve stock, and atomically persist toStorage(order).
// 4. Only after commit succeeds, return JSON from toResponse(order).
// 5. On failure, return an appropriate error; never fake success.
~~~

If `prepareOrder` returns `ok: true`, we have **a valid decision based on the supplied facts**, not yet a final guarantee that the write will succeed under concurrency.

## 6. Subtle Differences: Same Field Name, Different Semantics

### 6.1. Identifiers

An API ID may be a formatted string, the domain ID a dedicated type, and the database may use an integer or UUID. Changing representations requires **validated mapping**:

~~~text
Request:        "customerId": "C-01"
Domain:         CustomerId("C-01")
Storage:        customer_id = "C-01"  or internal key 4102
Response:       "customerId": "C-01"  (if allowed to publish)
~~~

If the database uses numeric key `4102`, do not assume `4102` can be exposed as the public value. Typically you need an `externalId ↔ internalId` mapping layer with uniqueness and lifecycle rules. **Never treat a client-supplied ID as access permission**; check authorization in the adapter/use case.

### 6.2. Date and Time

~~~text
Wire:       "2026-12-10T17:00:00+07:00"
Domain:     same instant, represented uniformly in UTC or epoch ms
Storage:    TIMESTAMPTZ, epoch ms, or database-compatible format
Response:   "2026-12-10T10:00:00.000Z"
~~~

These two time strings represent **the exact same instant**, even though their characters differ. Never drop the offset and treat local time as UTC. Clearly specify precision, timezone, calendar, and handling of timestamps without offsets. Every boundary must know whether the unit is **seconds, milliseconds, or microseconds**.

### 6.3. Monetary Amounts and Measurements

An API can transfer money in minor units as a **decimal integer string**:

~~~json
{ "amountMinor": "125000", "currency": "VND" }
~~~

The domain layer can use a `Money` type combining an exact integer amount and currency code; the storage layer uses `DECIMAL` or `BIGINT` as specified. When using `bigint` in JavaScript, it cannot be passed straight into `JSON.stringify` without a serialization rule. Convert it to a validated string or published API format.

Never convert money into a floating-point `number` and assume addition/multiplication stays exact. Never add VND and USD just because both are "amounts".

### 6.4. Missing Values, `null`, and Defaults

For **CREATE** in the example, omitting `note` and sending `note: null` both mean "no note". But for **PATCH**, they can carry two different intents:

| PATCH input | Assumed contract | Outcome |
| --- | --- | --- |
| `note` field omitted | Do not change | Keep existing note. |
| `"note": null` | Clear note | Store `null`. |
| `"note": "Deliver in the afternoon"` | Replace content | Store new value. |

A DTO used for CREATE should not be reused verbatim for PATCH when this distinction matters. And **defaults are rules at a specific boundary**, not an excuse for layers everywhere to silently replace `null`, `0`, or empty strings with other values.

### 6.5. Enums and Statuses

~~~text
Wire response:   "PENDING"
Domain status:   "pending"
Storage code:    1
~~~

All three refer to the same status in the example, yet have **different encodings and stability guarantees**. If a `cancelled` status is added, decide how to remain compatible with older clients and how to migrate the storage column. Avoid a default mapping of "any unknown value = pending".

## 7. An API Is Not a Mirror of the Database Schema

Returning `SELECT *` straight to the API **exposes storage structure**, making database changes hard without breaking clients. Conversely, writing request JSON directly into DB rows lets clients inadvertently control disallowed fields.

Signs of broken boundaries:

- The public API exposes `password_hash`, `internal_status_code`, or `deleted_at` merely because those columns exist in the table.
- An order-creation request lets clients pass `orderId`, `isPaid`, or `unitPriceAtPurchase` unchecked.
- Renaming column `customer_id` to `buyer_id` breaks clients even though business meaning has not changed.
- A database `NULL` column stands in for "unknown", "not applicable", and "deleted" even when business logic needs to distinguish them.
- Read queries are slow because every endpoint loads an entire object graph; a projection returning only needed fields may fit better.

**The three representations do not always have to look completely different.** For a small application, DTOs and domain models may share field names and types. Still **separate responsibilities at boundaries**: validate external input, make business decisions, publish fields deliberately, and choose storage layout. Do not create three layers with hundreds of lines of boilerplate just to "match a diagram".

## 8. Versioning and Schema Evolution

The three contracts evolve at different rates:

| Change | Impact | Approach |
| --- | --- | --- |
| API changes `quantityText` to numeric `quantity` | Older clients may send the old type | Support separate v1/v2 decoders mapping to the same domain command. |
| Domain adds `cancelled` status | Transition rules and output change | Add explicit case and define older-client behavior. |
| Storage splits one table into two | Different migration/query needed | Keep API/domain stable; update storage adapter. |
| Storage changes epoch ms to TIMESTAMPTZ | Storage type and parsing change | Re-map time with unit/timezone checks. |
| API adds an optional field | Older clients omit the field | Specify default, compatibility, and preserve old field meaning. |

A pragmatic strategy:

1. **Expand:** add capability to read old and new data, or add new columns as needed.
2. **Migrate:** backfill and move writers/readers according to plan.
3. **Contract:** drop legacy support only after verifying consumers no longer depend on it.

Never arbitrarily change a field's meaning just because the technical type stays the same. **API version** refers to the client contract; **database migration version** refers to storage structure; the two do not necessarily advance together.

### Event Data Is a Separate Contract

If the system emits `OrderCreated` to other services after creating an order, that is **another transport contract**, not a raw domain object or database row:

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "eventId": "evt-001",
  "orderId": "O-900",
  "occurredAt": "2026-12-10T10:00:00.000Z"
}
~~~

Events may require unique IDs for idempotent consumption, standardized timestamps, and schema versions. If committing data and publishing events must be consistent, consider a **transactional outbox** or equivalent pattern. Never publish a "created" event before committing and assume both side effects always succeed together.

## 9. When Reading Data: Domain Models and Read Projections Are Not the Same

Not every query needs to hydrate a full `Order`. For instance, an order list screen may only need:

~~~json
[
  { "orderId": "O-900", "status": "PENDING", "lineCount": 2 },
  { "orderId": "O-901", "status": "CONFIRMED", "lineCount": 1 }
]
~~~

`lineCount` can be computed from `order_lines` or from a separately maintained **read model/projection**. It does not have to live inside the domain aggregate. Using projections makes reads lighter, though if the projection updates asynchronously you must publish its **consistency lag**.

**Do not use a potentially stale read projection to make business decisions that depend on current state**, such as checking sellable inventory. Writes must read/lock the authoritative source or use an appropriate version-control mechanism.

This is the difference between **a shape suited for display** and **a shape suited for decisions**: they describe the same entity yet carry different guarantees.

## 10. DOP Connection: Batching, Memory Layout, ECS, and SIMD

When ingesting millions of records, performance can depend on **internal** data layout. You do not need to force clients to send columnar arrays in the API just because an internal processor uses **Structure of Arrays (SoA)**.

~~~text
Wire (JSON/CSV):
  [{ productId:"P-10", quantity:2 },
   { productId:"P-20", quantity:3 }]

Domain (validated data):
  [{ productId:"P-10", quantity:2 },
   { productId:"P-20", quantity:3 }]

Internal batch (an optimization option):
  productIndex: [17, 42]
  quantity:     [ 2,  3]
  valid:        [ 1,  1]
~~~

`productIndex` values are internal codes/indexes resolved from authoritative IDs within a processing session; they are **not stable public IDs**. If data is compacted or reordered, the ID ↔ index mapping must be updated too.

Example summing total units from a validated quantity column:

~~~typescript
function totalUnits(
  quantities: Uint32Array,
  valid: Uint8Array
): number {
  if (quantities.length !== valid.length) {
    throw new Error("Column lengths do not match");
  }
  let total = 0;
  for (let i = 0; i < quantities.length; i++) {
    if (valid[i] === 1) {
      const next = total + quantities[i];
      if (!Number.isSafeInteger(next)) {
        throw new Error("Total exceeds safe integer range");
      }
      total = next;
    }
  }
  return total;
}
~~~

In this pipeline, the **domain contract** ensures data is decoded and validated; the **internal batch contract** guarantees equal column lengths, buffer write ownership, and validity-reading rules. Computed results can then be mapped back to DTOs or records per processing goals.

### Practical Performance Considerations

- **Locality:** contiguous numeric columns are often favorable when scanning huge element counts, though gains depend on operations and runtime.
- **Batch processing:** separating parsing/validation from arithmetic steps can reduce branching and enable uniform processing across records.
- **SIMD:** uniform arithmetic over numeric columns suits vectorization better than JSON parsing, hash-table lookups, or permission checks. Simply using `TypedArray` does not guarantee automatic vectorization.
- **ECS:** entity IDs exchanged over the network and runtime component handles/slots may differ; adapters translate and validate mappings. Systems update columns according to defined read/write permissions and execution order.
- **Memory trade-offs:** converting AoS to SoA, adding status bitmaps, or interning IDs incurs conversion steps and memory overhead; apply only when profiling proves a benefit.

The guiding principle is **publish stable representations at boundaries**, while internal optimization structures can change as long as transformations preserve data meaning.

## 11. Security and Data Ownership Across Boundaries

Every boundary is a point where untrusted data can enter or confidential data can leak:

| Boundary | Risk | Mitigation |
| --- | --- | --- |
| Request → domain | Mass assignment: client sends extra `isAdmin`, `isPaid`, `status` | Select only allowed fields; never spread raw input into models. |
| Request → domain | ID belonging to another user's resource | Authenticate and authorize by action and target, not just checking ID existence. |
| Domain → storage | Writing state bypassing invariant checks, race conditions | Transactions, unique/foreign keys, compare-and-set, or appropriate locks. |
| Storage → response | Leaking internal fields, PII, tokens, deleted data | Public DTO/serializer with field allowlist and permission checks. |
| Domain → event | Sending sensitive data to consumers that do not need it | Minimal event schemas, access control, and retention policies. |
| Storage → domain | Legacy/corrupt rows with unrecognized enum codes | Validated decoding; never blindly cast or assign arbitrary defaults. |

A useful rule: **a field should cross a boundary only when there is a valid business reason and authorization**. The convenience of copying whole objects never outweighs security and schema-evolution costs.

## 12. Testing Individual Contracts and the Full Flow

Do not test only whether an endpoint "returns 201". Write tests for each mapping:

| Test Case | Expectation |
| --- | --- |
| Request missing `lines` | Decode reports a structural error without running domain logic. |
| `quantityText: "2.5"` | Conversion error; not coerced to 2. |
| `quantityText: "0"` | Converts to 0; domain rejects invalid quantity. |
| `quantityText: "2"`, valid customer and sufficient stock | Domain produces an `Order` in `pending` state. |
| Client sends extra `status: "confirmed"` | Adapter must not use it to set status; contract must specify rejecting or ignoring extra fields. |
| Database contains `status_code=99` | Storage decode returns an error; never pretends it is pending. |
| DB renames a column | API response does not change if domain meaning stays the same. |
| Two concurrent requests compete for stock | Commit must not accept both when combined demand exceeds stock. |
| DB writes header only, fails to write lines | Transaction rolls back; no created order is published. |
| Result row contains a secret field | Presenter omits that field from the response. |

Several invariants should be tested as properties:

1. **No silent data loss:** unparseable strings must return errors, never arbitrary replacements.
2. **No input mutation:** decoders and converters do not mutate client-passed objects.
3. **No invalid states:** an `Order` value is created only after gathering required facts and passing domain checks.
4. **Consistent persistence:** records belonging to one order are written/deleted under transactions and foreign keys.
5. **Controlled responses:** only published fields appear; no internal database attributes.
6. **Version compatibility:** v1/v2 DTOs map to the same domain contract where feasible, or return clear compatibility errors.

### Illustrating Two Input Cases

~~~typescript
const validInput = {
  customerId: " C-01 ",
  lines: [
    { productId: "P-10", quantityText: "2" },
    { productId: "P-20", quantityText: "3" }
  ],
  note: null
};

const facts: OrderFacts = {
  orderIdFromServer: "O-900",
  nowMs: Date.parse("2026-12-10T10:00:00.000Z"),
  activeCustomers: new Set(["C-01"]),
  availableByProduct: new Map([
    ["P-10", 5],
    ["P-20", 10]
  ])
};

const good = prepareOrder(validInput, facts);
console.log(good.ok); // true: valid against snapshot

const bad = prepareOrder({
  customerId: "C-01",
  lines: [{ productId: "P-10", quantityText: "0" }]
}, facts);
console.log(bad.ok); // false: domain error INVALID_QUANTITY
~~~

These examples verify **data-preparation** outcomes; they do not replace integration tests against real databases, transactions, live APIs, and authorization systems.

## 13. Choosing Just-Enough Architecture

Not every project needs three framework layers, three sets of DTOs per property, or an automatic mapper framework. You can start with **small pure functions, clearly named data types, and easily testable boundaries**.

| Context | Reasonable Implementation Approach |
| --- | --- |
| Small CRUD API, simple rules | Decoder/validator + explicit mappings, minimal abstraction. |
| Business logic with invariants and complex states | Domain commands/models separated from requests and DB rows. |
| Multiple client versions | Versioned DTOs/decoders normalized to a unified domain. |
| Specialized reporting queries | Dedicated read projections without materializing full domain objects. |
| Processing millions of records | Decode/validate at boundary, then convert to batch/columnar layout when needed. |
| Multiple services and events | Independent event contracts, versioning, idempotency, and eventual consistency handling. |

**Signs you need stronger separation:** protocol changes break business rules; DB schema changes force client updates; clients can overwrite server-owned fields; testing business rules requires spinning up HTTP and a database; or performance requires switching internal data structures without changing the API.

**Signs of over-engineering:** multiple layers copying identical fields with no distinct rules or compatibility rationale, forcing every change through tedious boilerplate mappers. Separate **meaning and responsibility**, not just to multiply type counts.

## 14. Practice Exercises

**Exercise 1 — Client-submitted permissions.** An account-creation request contains `{"email":"a@example.com","role":"admin","isVerified":true}`. The API lets clients provide email, while `role` and `isVerified` are server-managed. How would you transform the data?

*Hint:* Public DTOs accept only defined fields; disallowed fields must be rejected or ignored per published policy. The domain sets roles/status from authoritative facts; storage never receives arbitrary flags straight from the request.

**Exercise 2 — Changing storage schema.** Previously the database stored status as `status_code=1`. After migration, status is stored as string `"pending"`. The API still returns `"PENDING"`. Which layers need changes?

*Hint:* Update the DB read/write adapter and migration; the domain and response contracts can remain unchanged. During transition, define how old and new records are read without losing meaning.

**Exercise 3 — Timezones.** A request sends `"2026-12-10T17:00:00+07:00"` while the database stores UTC timestamps. What should the API return if the output contract requires ISO UTC?

*Answer:* `"2026-12-10T10:00:00.000Z"`. Never strip the offset and save `17:00Z`, as that alters the actual instant.

**Exercise 4 — Batch processing.** A pipeline receives transactions and must aggregate quantities by product across 10 million rows. Should the public endpoint accept only columnar arrays `productIndex[]` and `quantity[]`?

*Hint:* Not necessarily. Keep an ergonomic wire contract, decode/validate once, and then use numeric codes, columnar arrays, or bitmaps internally for high performance. If changing the public protocol to columnar format, ensure clear justification and versioning.

**Exercise 5 — Read queries.** An order list displays only ID, status, and line count. Must you hydrate every business object and all order lines to serve the API?

*Hint:* No. Query or maintain a projection containing only the required fields, as long as status semantics, access control, and consistency guarantees are preserved.

## 15. Key Takeaways

- **Transport data** answers "how is it exchanged?"; **domain data** answers "what does it mean and what is allowed?"; **storage representation** answers "how is it stored and retrieved?".
- **Establish named boundaries and contracts:** decode → convert → domain → commit → persist/present. Never pass raw JSON objects across every layer or return raw database rows.
- **Core invariants belong to the domain and authoritative writes**, not to DTO appearances. Snapshot checks do not replace atomic writes.
- **Transformations must preserve meaning:** IDs, monetary units, instants, nullables, enums, and defaults need explicit rules. Never silently "fix" invalid data.
- **API compatibility, domain evolution, and storage migration are three separate concerns.** An internal change should not automatically become a public contract change.
- **DOP balances clarity and performance:** keep exchange formats stable, and use internal representations suited for batching, cache locality, ECS, or SIMD once real benefits are verified.

**Closing question:** For every field of data, can you state **who is allowed to send it, who decides its meaning, who has authority to update it, how it is encoded in storage, and which parts can change without breaking the external API**?
