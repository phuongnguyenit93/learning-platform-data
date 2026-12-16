# Keeping Business Rules Independent of Databases, Networks, and UI

An order management system may receive orders via a website today, a mobile app tomorrow, and a scheduled job in the future. The database might migrate from PostgreSQL to another storage service; the inventory API might switch providers. Yet the rules **"do not sell quantities exceeding available stock"**, **"quantity must be a positive integer"**, and **"total amount must stay within the limit"** remain core business decisions.

In *functional design*, we strive to express those decisions as **pure functions taking data and returning outcomes**, without needing to know whether the data came from HTTP, SQL tables, or a particular UI. Fetching data, persisting results, and communicating with the outside world are pushed out to a **side-effect boundary** with explicit contracts.

This lesson belongs to the **Functional Design** chapter of the **FUNCTIONAL_PROGRAMMING** module. The topic connects directly to pure functions, immutable data, higher-order functions, composition, `Result`/`Option`, Functor/Monad, recursion, and lazy evaluation. The goal is not to proclaim one architecture universally best, but to know **what belongs to business rules, what belongs to I/O, and how to preserve that boundary in real code**.

After this lesson, learners can:

- Explain the **functional core, imperative shell** principle and its relationship to **ports and adapters**.
- Design a business decision as a function with explicit inputs/outputs, making no DB, network, or UI calls.
- Use data types, `Result`, and immutable data to represent outcomes along with business rejection cases.
- Place external operations behind small **ports**, injecting implementations via higher-order functions or dependency objects.
- Organize a use case to read state, call the pure core, and perform writes, without confusing a pure decision with a durable transaction.
- Test business rules without a database, while understanding what still requires integration testing.

## 1. Identifying the Problem: Rules Locked Tightly to I/O

Consider a common way of structuring code:

```ts
async function submitOrder(req: any, res: any) {
  const stock = await database.query(
    "SELECT available, price_cents FROM stock WHERE sku = ?",
    [req.body.sku]
  );

  if (req.body.quantity <= 0) {
    return res.status(422).json({ message: "Invalid quantity" });
  }

  if (stock[0].available < req.body.quantity) {
    return res.status(409).json({ message: "Out of stock" });
  }

  const total = stock[0].price_cents * req.body.quantity;

  await database.insert("orders", {
    sku: req.body.sku,
    quantity: req.body.quantity,
    total
  });

  return res.status(201).json({ total });
}
```

This snippet is **illustrative code**, not tied to a specific DB/HTTP library. It gets part of the job done, yet many responsibilities sit in one place:

1. Reading request data in HTTP-specific shape.
2. Querying database-specific tables and column names.
3. Checking quantity and inventory rules.
4. Calculating the total amount.
5. Writing the order.
6. Choosing the HTTP status and formatting the response.

As a result, testing "ordering 6 when 2 remain must be rejected" may require building fake request/response objects, connecting to a DB, or mocking a query library. When adding another interface, business rules easily get **duplicated** across handlers. When changing table schemas, business-validation code must be edited too.

The snippet also has issues that cannot be ignored in a real system: no runtime type validation, no check for monetary overflow, no guarantee that stock will not change between read and write, and no duplicate-submission guard. **Extracting pure functions improves reasoning, yet does not solve every transactional issue by itself**.

## 2. Principle: Functional Core, Imperative Shell

The **Functional Core** is the part that receives data already interpreted in business terms and **returns values or decisions**, without directly calling the network, accessing a DB, reading a clock, or mutating the UI. The **Imperative Shell** takes responsibility for accepting inputs, executing I/O, orchestrating steps, and delivering outcomes to the external environment.

```mermaid
flowchart TD
    UI["Web, Mobile, CLI"] --> AD["Input Adapter"]
    AD --> UC["Use case: orchestration"]
    UC --> CORE["Pure core: business rules"]
    UC --> P1["Stock read port"]
    UC --> P2["Order write port"]
    P1 --> A1["HTTP / DB Adapter"]
    P2 --> A2["Transaction / DB Adapter"]
    UC --> OUT["Use-case Result"]
    OUT --> AD
    AD --> UI
```

A typical flow looks like:

```text
External input
    → parse and validate data shape
    → fetch state data through ports
    → call pure business function
    → if valid, request effects through ports
    → translate outcome to HTTP/UI/event
```

**Code dependency direction matters:** the business rules module does not import `express`, SQL drivers, `fetch`, the DOM, or vendor SDKs. Outer modules may import or call the business core, never the reverse.

**Separate by behavioral nature, not directory naming.** A file named `domain.ts` that calls `fetch()` and `database.save()` while making decisions still depends on infrastructure. Conversely, a pure function can live in a small module without needing an elaborate directory hierarchy.

## 3. Three Responsibilities to Separate

| Responsibility | Question to Answer | Example | Appropriate Location |
| --- | --- | --- | --- |
| **Business rules** | Is this data acceptable? What is the mathematical/business outcome? | Stock less than requested quantity → reject | Pure functions in the core |
| **Use-case orchestration** | Which steps must run and in what order? | Read snapshot → check → request write | Application/service |
| **Infrastructure/UI details** | How is data read, written, or presented? | SQL, HTTP, UI components, logger | Outer adapters |

Sometimes **business rules depend on external data**, such as current stock or a point-in-time exchange rate. Depending on **data values** does not mean the decision function itself must depend on **how data is fetched**.

Instead of:

```ts
async function canPurchase(sku: string, quantity: number) {
  const stock = await fetchStockFromVendor(sku);
  return quantity <= stock.available;
}
```

separate it into:

```ts
const canPurchase = (
  quantity: number,
  available: number
): boolean => quantity <= available;
```

The application reads `available` from the appropriate source and **passes the value into the pure function**. The business function can then be tested on `quantity` and `available` values with no network connection.

Still, `canPurchase` is only a **check on a snapshot**. It does not lock, reserve, or decrement stock. Durable persistence still needs to handle consistency.

## 4. Defining Domain Data Contracts with Clear Types

Let's build a single-line-item order example. Assume adapters have validated external data structure before passing it into the core.

```ts
type PlaceOrderCommand = Readonly<{
  sku: string;
  quantity: number;
  requestId: string;
}>;

type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
  version: number;
}>;

type OrderPolicy = Readonly<{
  maxQuantity: number;
  maxTotalCents: number;
}>;

type OrderDraft = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
  expectedStockVersion: number;
}>;
```

Intentional design of the types:

- `PlaceOrderCommand` represents **business intent**, containing no `Request`, `Response`, or SQL column names.
- `StockSnapshot` is a snapshot of **current available state**, supplied from outside.
- `OrderPolicy` holds configuration rules that may vary by product/policy, passed **explicitly** rather than read from hidden globals.
- `OrderDraft` is a **prepared decision**. It does not mean the order was saved or inventory was reserved.

Notice `unitPriceCents` uses the **smallest currency unit** as an integer to avoid several floating-point pitfalls. Even so, JavaScript `number` still has a **safe integer** limit, so arithmetic must be checked. Complex monetary domains may require a `Money` type, currency identifiers, and explicit rounding rules.

### Using `Result` Instead of Mixing Domain Errors with Infrastructure Exceptions

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> => ({
  ok: true,
  value
});

const err = <E>(error: E): Result<never, E> => ({
  ok: false,
  error
});
```

Domain errors carry codes and business details:

```ts
type DomainError =
  | Readonly<{
      kind: "invalid_quantity";
      min: number;
      max: number;
      received: number;
    }>
  | Readonly<{
      kind: "out_of_stock";
      sku: string;
      requested: number;
      available: number;
    }>
  | Readonly<{
      kind: "total_limit_exceeded";
      maxTotalCents: number;
      calculatedCents: number;
    }>
  | Readonly<{
      kind: "invalid_calculation";
    }>;
```

Here `invalid_quantity` differs from `out_of_stock` in how it is handled; `total_limit_exceeded` also carries the calculated amount. These codes **do not depend on Vietnamese or English UI text**, nor do they force the core to pick HTTP status codes.

`Readonly` helps restrict property mutation **at the TypeScript type level**, without calling `Object.freeze()` at runtime. Practical immutability also depends on how data is shared and how adapters handle references.

## 5. Writing Business Decisions as Pure Functions

Sample rules:

- Quantity must be a safe integer from `1` up to the policy limit.
- Requested quantity must not exceed stock in the snapshot.
- Total amount must be a safe integer not exceeding the limit.
- If valid, return a **draft** tagged with the stock version that was read.

```ts
function prepareOrder(
  command: PlaceOrderCommand,
  stock: StockSnapshot,
  policy: OrderPolicy
): Result<OrderDraft, DomainError> {
  const { quantity, sku } = command;

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > policy.maxQuantity
  ) {
    return err({
      kind: "invalid_quantity",
      min: 1,
      max: policy.maxQuantity,
      received: quantity
    });
  }

  if (quantity > stock.available) {
    return err({
      kind: "out_of_stock",
      sku,
      requested: quantity,
      available: stock.available
    });
  }

  const totalCents = quantity * stock.unitPriceCents;

  if (!Number.isSafeInteger(totalCents) || totalCents < 0) {
    return err({ kind: "invalid_calculation" });
  }

  if (totalCents > policy.maxTotalCents) {
    return err({
      kind: "total_limit_exceeded",
      maxTotalCents: policy.maxTotalCents,
      calculatedCents: totalCents
    });
  }

  return ok({
    sku,
    quantity,
    totalCents,
    expectedStockVersion: stock.version
  });
}
```

Invoke directly with data:

```ts
const policy: OrderPolicy = {
  maxQuantity: 10,
  maxTotalCents: 100000
};

const command: PlaceOrderCommand = {
  sku: "PEN-01",
  quantity: 3,
  requestId: "request-123"
};

const stock: StockSnapshot = {
  sku: "PEN-01",
  available: 8,
  unitPriceCents: 5000,
  version: 12
};

prepareOrder(command, stock, policy);
// Ok({
//   sku: "PEN-01",
//   quantity: 3,
//   totalCents: 15000,
//   expectedStockVersion: 12
// })
```

Given identical inputs, the function produces identical outputs; it does not touch the network, write to a DB, emit events, or alter the UI.

**Preconditions to state clearly:** `stock` must be a **validated snapshot matching `command`'s SKU**; `policy` must be validated when loading configuration. Specifically, `stock.available`, `stock.unitPriceCents`, `stock.version`, `policy.maxQuantity`, and `policy.maxTotalCents` must be safe integers conforming to the contract. Adapters/application layers are responsible for **validating external data** and ensuring SKU alignment before calling the function. If the domain cannot guarantee these preconditions, it should model corresponding errors or use validated types/smart constructors.

### Purity Does Not Mean Complete Absence of State

The function above **uses inventory state** as an input. The difference is that state is **passed explicitly** rather than accessed covertly via a global variable or API call. It does not mutate the snapshot:

```ts
const result = prepareOrder(command, stock, policy);

// stock.available remains 8 by design; no write command was issued.
// The return value has type Result, not a committed transaction.
```

Keeping data immutable lets you compare "before/after" and replay decisions with the same snapshot in tests or event analysis.

## 6. Do Not Let Raw Infrastructure Data Leak into the Domain

A database might store:

```text
stock_items:
  item_code       VARCHAR
  qty_on_hand     INTEGER
  unit_price_minor BIGINT
  row_version     BIGINT
```

An inventory API might return:

```json
{
  "product_code": "PEN-01",
  "remaining_units": 8,
  "unit_price": 5000,
  "etag": 12
}
```

The `prepareOrder` function should not directly depend on `row_version`, `etag`, or the field name `remaining_units`. Adapters translate them into:

```ts
type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
  version: number;
}>;
```

This translation serves two purposes:

1. **Translating technical vocabulary into business vocabulary**: `item_code` → `sku`, `qty_on_hand` → `available`.
2. **Validating external data**: types, bounds, non-null objects, matching requested SKU, valid version.

Example adapter validating the response:

```ts
type InventoryError =
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "bad_response" }>;

function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null;
}

function decodeInventory(
  input: unknown,
  expectedSku: string
): Result<StockSnapshot, InventoryError> {
  if (!isRecord(input)) {
    return err({ kind: "bad_response" });
  }

  const { product_code, remaining_units, unit_price, etag } = input;

  if (
    typeof product_code !== "string" ||
    product_code !== expectedSku ||
    typeof remaining_units !== "number" ||
    !Number.isSafeInteger(remaining_units) ||
    remaining_units < 0 ||
    typeof unit_price !== "number" ||
    !Number.isSafeInteger(unit_price) ||
    unit_price < 0 ||
    typeof etag !== "number" ||
    !Number.isSafeInteger(etag) ||
    etag < 0
  ) {
    return err({ kind: "bad_response" });
  }

  return ok({
    sku: product_code,
    available: remaining_units,
    unitPriceCents: unit_price,
    version: etag
  });
}
```

Even if the API's specific field names change, the **translation** layer can adapt without modifying the domain function `prepareOrder`.

If actual numeric values are represented as integer strings or exceed safe integers, the adapter must use appropriate parsing and representations; never blindly cast to `number` and assume validity.

**A practical rule:** never let the domain accept `Request`, `Response`, `SQLException`, `AxiosResponse`, or arbitrary DB records. Pass in only the **business-meaningful data** the domain needs to decide.

## 7. Put I/O Behind Narrowly Contracted Ports

A **port** is an interface describing a **required capability**, without specifying the implementing library. For the order placement use case, we need:

- Reading an inventory snapshot.
- Requesting order creation and stock update with consistency guarantees.

Infrastructure and persistence result types:

```ts
type CommitError =
  | Readonly<{ kind: "version_conflict" }>
  | Readonly<{ kind: "storage_unavailable" }>;

type SavedOrder = Readonly<{
  id: string;
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type OrderPorts = Readonly<{
  loadStock: (
    sku: string
  ) => Promise<Result<StockSnapshot, InventoryError>>;

  commitOrder: (
    requestId: string,
    draft: OrderDraft
  ) => Promise<Result<SavedOrder, CommitError>>;
}>;
```

The `commitOrder` contract is **an effectful business unit**: the adapter must check `expectedStockVersion` and write the order/update stock under an appropriate atomic policy, or return a conflict error. `requestId` serves as an **idempotency** key if the system commits to deduplicating repeated requests.

**Atomicity cannot be guaranteed by a TypeScript interface alone.** That is the responsibility of the real adapter and infrastructure; it must be tested using transactions, conditional updates, or corresponding coordination designs.

Port signatures do not say "must use PostgreSQL" or "must call REST". One adapter can use a SQL transaction; another calls a service offering an atomic ordering API. Backend choice is pushed out of the core.

### Why Not Write One Giant `Database` Port?

```ts
// Overly broad, drags DB details into every use case.
type Database = {
  query(sql: string, params: unknown[]): Promise<unknown[]>;
  beginTransaction(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
};
```

A use case must know SQL queries and table structures if it depends on such a port. Instead, ports should express **intent**, such as `loadStock` or `commitOrder`, letting the adapter choose how to implement them.

Still, **do not split ports into meaningless fragments**: if two operations must always belong to the same transaction, separating them into independent ports without an atomic contract makes consistency hard to guarantee. Port boundaries should reflect **transactional boundaries and business responsibilities**, not merely the number of SQL statements.

## 8. The Application/Use Case Orchestrates Without Swallowing Rules

The use case knows **it must read, decide, then write**, without re-implementing quantity and pricing rules itself. It uses the domain function already written.

```ts
type PlaceOrderError =
  | Readonly<{
      source: "domain";
      error: DomainError;
    }>
  | Readonly<{
      source: "inventory";
      error: InventoryError;
    }>
  | Readonly<{
      source: "commit";
      error: CommitError;
    }>;

async function placeOrder(
  command: PlaceOrderCommand,
  policy: OrderPolicy,
  ports: OrderPorts
): Promise<Result<SavedOrder, PlaceOrderError>> {
  const loaded = await ports.loadStock(command.sku);

  if (!loaded.ok) {
    return err({
      source: "inventory",
      error: loaded.error
    });
  }

  const prepared = prepareOrder(command, loaded.value, policy);

  if (!prepared.ok) {
    return err({
      source: "domain",
      error: prepared.error
    });
  }

  const committed = await ports.commitOrder(
    command.requestId,
    prepared.value
  );

  if (!committed.ok) {
    return err({
      source: "commit",
      error: committed.error
    });
  }

  return ok(committed.value);
}
```

Looking at this function, you can immediately read the flow:

```text
loadStock → prepareOrder → commitOrder
```

It **is effectful** because it invokes asynchronous ports, yet domain conditions and monetary math stay inside `prepareOrder`. Later, if a CLI or batch job is added, it can invoke `placeOrder` with the same contract without copying rules.

Using `Result` models **expected** errors and propagates key details across layers. In reality, `loadStock` or `commitOrder` can still reject a Promise or hang indefinitely if an adapter violates its contract; code needs boundaries for monitoring unexpected errors, timeouts, and cancellation per system requirements.

### Functor/Monad Perspective

`prepareOrder` is a function from data to `Result<OrderDraft,DomainError>`. When multiple pure steps can fail, `map` transforms success values and `flatMap` chains steps **that depend on previous outcomes**. The `placeOrder` use case also has a data-dependent sequence, combined with `Promise` and `Result`; a `TaskResult` library can support composing it with `flatMap`.

The core of the design is **not forcing every step into Monads**, but **keeping result types and side-effect boundaries clear**. For three steps like in this example, explicit `if`/`await` can be easier to read and control than a chain of abstract combinators.

## 9. Databases and Consistency: Pure Checks Are Not Enough

Suppose two requests both read `available = 5`, each wanting to buy `4` items.

```text
T1: reads stock = 5
T2: reads stock = 5
T1: prepareOrder -> Ok(4)
T2: prepareOrder -> Ok(4)
T1: saves order, decrements stock
T2: saves order, decrements stock
```

If the two writes are unprotected, the system can oversell stock. **Both calls to `prepareOrder` were right given the snapshot read**, yet that result **does not guarantee the state still holds at write time**.

This is the *time-of-check to time-of-use* (TOCTOU) problem: the gap between **checking** and **acting on the check result**.

### Atomic Boundaries in the Adapter

A storage adapter can apply strategies such as:

- **Conditional update / optimistic concurrency:** decrement stock only if `version` matches and `available` is sufficient.
- **Transaction with appropriate locking:** check and update state inside a transaction ensuring consistency under the chosen isolation level.
- **An atomic infrastructure API:** an inventory service accepting a "reserve or reject" command with a clear contract.

Conceptual illustration (not a DB-independent production SQL implementation):

```sql
UPDATE stock_items
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available >= :quantity;
```

If affected rows equal `0`, the adapter can interpret this as a **version conflict or inventory condition no longer holding**. Once updated, inserting the order must also sit inside a **consistent write unit** if the business requires "an order implies deducted stock and vice versa".

Atomicity guarantees **do not come from the SQL syntax above alone**: order insertion, error handling, locking, transactions, and isolation must be designed and verified on the concrete DB or service. Across distributed services, a single DB transaction usually cannot cover everything; reservations, sagas, outboxes, or compensation mechanisms may be required.

**Domain rules should be DB-independent, while business invariants must be enforced at the write boundary.** That is not a contradiction: the core returns **decisions from data**, and infrastructure ensures those decisions are applied safely to real state.

## 10. UI Does Not Decide Business Policy

A UI may perform quick checks for a better user experience:

```ts
const quantityLooksValid = (raw: string): boolean =>
  /^[0-9]+$/.test(raw) && Number(raw) > 0;
```

However, browser validation **is not the source of truth**. Users can send requests directly, mobile app versions may be outdated, or two interfaces might have diverging logic.

Input adapters should **convert transport data into typed commands**, then pass commands to the use case. Never pass DOM events, `Request` objects, or unvalidated JSON straight into the domain.

```ts
type InputError = Readonly<{ kind: "invalid_body" }>;

function decodeOrderBody(
  body: unknown,
  requestId: string
): Result<PlaceOrderCommand, InputError> {
  if (!isRecord(body)) {
    return err({ kind: "invalid_body" });
  }

  if (
    typeof body.sku !== "string" ||
    typeof body.quantity !== "number" ||
    body.sku.trim().length === 0
  ) {
    return err({ kind: "invalid_body" });
  }

  return ok({
    sku: body.sku.trim(),
    quantity: body.quantity,
    requestId
  });
}
```

`decodeOrderBody` checks **shape** and normalizes strings; `prepareOrder` checks **business rules** such as allowed quantity ranges.

If an HTML form sends `"3"` as a string, the adapter can parse it into a number under explicit rules; that is an **input format decision**, not a domain responsibility. If the domain needs to decide how to handle `"03"`, commas, whitespace, or locale formats, model those as explicit business input rules rather than relying on UI utilities.

### Mapping Domain Errors to HTTP at the Boundary

```ts
type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function domainErrorToHttp(error: DomainError): HttpResponse {
  switch (error.kind) {
    case "invalid_quantity":
      return {
        status: 422,
        body: {
          code: "INVALID_QUANTITY",
          min: error.min,
          max: error.max
        }
      };

    case "out_of_stock":
      return {
        status: 409,
        body: {
          code: "OUT_OF_STOCK",
          requested: error.requested,
          available: error.available
        }
      };

    case "total_limit_exceeded":
      return {
        status: 422,
        body: {
          code: "TOTAL_LIMIT_EXCEEDED",
          maxTotalCents: error.maxTotalCents
        }
      };

    case "invalid_calculation":
      return {
        status: 422,
        body: { code: "INVALID_CALCULATION" }
      };
  }
}
```

The domain knows nothing about `422`, `409`, or JSON. The adapter decides **how to expose errors**. Exposing `available`, SKU codes, or prices to users must also respect **access permissions and security policies**.

A mobile app can map the same `DomainError` to a different dialog, and a batch job can log an error record, without modifying `prepareOrder`.

## 11. Separating Data and Effects Without Erasing Use-Case Responsibilities

A misconception is that "FP design means everything must be pure". In real applications, some operations **cannot be pure** if they interact with the outside world.

Assign clear roles:

```text
decodeOrderBody  : unknown × requestId → Result<Command, InputError>
prepareOrder     : Command × Stock × Policy → Result<Draft, DomainError>
loadStock        : sku → Promise<Result<Stock, InventoryError>>
commitOrder      : requestId × Draft → Promise<Result<SavedOrder, CommitError>>
domainErrorToHttp: DomainError → HttpResponse
placeOrder       : Command × Policy × Ports → Promise<Result<SavedOrder, AppError>>
```

In this breakdown:

- `decodeOrderBody` and `domainErrorToHttp` are **data transformation** functions (pure if free of environment-dependent exceptions).
- `prepareOrder` is a **pure business decision** function.
- `loadStock` and `commitOrder` are **I/O capabilities**.
- `placeOrder` is an **effectful orchestrator**, yet contains no SQL or HTTP details.

Having `await` inside `placeOrder` does not make the architecture "an FP failure". Functional thinking here focuses on **isolating side effects and keeping the core computation easy to reason about**.

**You do not have to build a service/repository class per file.** For small projects, a few functions and directly passed parameters can be simpler and easier to test than a tree of interfaces, classes, and DI containers. Independence comes from **dependency direction and contracts**, not directory count.

## 12. Dependency Injection: Passing Capabilities Instead of Opening Connections Inside

A function directly coupled to infrastructure:

```ts
async function issueOrderDirectly(command: PlaceOrderCommand) {
  const db = connectToProductionDatabase();
  // Read, decide, write in one hard-to-test function...
}
```

Here `connectToProductionDatabase` is just an illustrative, undefined function. Calling it may unexpectedly open real connections.

Instead, the use case receives **functions implementing required capabilities** via `OrderPorts`. This is *dependency injection* via parameters:

```ts
const livePorts: OrderPorts = {
  loadStock: async sku => {
    // Real adapter queries DB/API, validates response, and returns Result.
    // The sample below does not implement real infrastructure:
    return err({ kind: "unavailable" });
  },
  commitOrder: async (_requestId, _draft) => {
    return err({ kind: "storage_unavailable" });
  }
};
```

`livePorts` is a **contract-illustrating skeleton**, not a production adapter. In real usage, developers must provide read/write logic and verify transactional guarantees.

Tests can pass type-compatible fake ports:

```ts
let committedDraft: OrderDraft | null = null;

const testPorts: OrderPorts = {
  loadStock: async sku => ok({
    sku,
    available: 8,
    unitPriceCents: 5000,
    version: 12
  }),

  commitOrder: async (_requestId, draft) => {
    committedDraft = draft;

    return ok({
      id: "order-test-1",
      sku: draft.sku,
      quantity: draft.quantity,
      totalCents: draft.totalCents
    });
  }
};
```

Then:

```ts
const response = await placeOrder(command, policy, testPorts);

// response = Ok({
//   id: "order-test-1",
//   sku: "PEN-01",
//   quantity: 3,
//   totalCents: 15000
// })
//
// committedDraft?.expectedStockVersion === 12
```

No network or DB needs to be opened to verify that the use case calls steps in the right order and produces records from pure decisions.

**Remember:** a stub returning the expected result does not prove the real adapter handles race conditions or idempotency properly. That requires **integration/contract tests** against the actual storage or service.

## 13. Testing Business Rules with Case Tables

Pure functions are well-suited for **input → output** table tests without mocking frameworks.

| Case | `quantity` | `available` | Unit Price | Expected |
| --- | ---: | ---: | ---: | --- |
| Valid | 3 | 8 | 5,000 | `Ok(totalCents = 15,000)` |
| Zero quantity | 0 | 8 | 5,000 | `Err(invalid_quantity)` |
| Negative quantity | -2 | 8 | 5,000 | `Err(invalid_quantity)` |
| Exceeds policy limit | 11 | 20 | 5,000 | `Err(invalid_quantity)` if `maxQuantity = 10` |
| Exceeds stock | 9 | 8 | 5,000 | `Err(out_of_stock)` |
| Exceeds total limit | 3 | 8 | 40,000 | `Err(total_limit_exceeded)` if max 100,000 |
| Total exceeds safe integer | 3 | 8 | Huge price | `Err(invalid_calculation)` |

A test check sample:

```ts
const unavailableStock: StockSnapshot = {
  ...stock,
  available: 2
};

const denied = prepareOrder(command, unavailableStock, policy);

if (denied.ok || denied.error.kind !== "out_of_stock") {
  throw new Error("Expected out_of_stock");
}

if (
  denied.error.requested !== 3 ||
  denied.error.available !== 2
) {
  throw new Error("Lost business error detail");
}
```

Other important edge cases:

- Quantities like `NaN`, `Infinity`, decimals, or non-safe integers.
- `maxQuantity` and `maxTotalCents` changing per policy.
- Unit price or stock data violating contracts at the **adapter boundary**.
- Processing must not mutate input objects.
- `expectedStockVersion` accurately reflects the snapshot used.

Pure tests catch rule bugs quickly and deterministically, yet **do not replace end-to-end tests for real reads/writes, transactions, timeouts, access control, retries, and data security**.

### Property-Based Testing

For valid positive integers, we can state properties:

```text
If quantity > available:
  prepareOrder must return out_of_stock,
  provided other quantity and data-contract conditions hold.
```

Or:

```text
If prepareOrder returns Ok(draft):
  draft.quantity = command.quantity
  draft.totalCents = command.quantity * stock.unitPriceCents
  draft.expectedStockVersion = stock.version
```

These properties can be tested over many auto-generated datasets. Be careful to exclude or handle **inputs outside preconditions**, avoiding false conclusions from missing assumptions.

## 14. Testing Use Cases: Mocking Infrastructure While Preserving Contracts

The use case has a dependency chain:

```text
loadStock → prepareOrder → commitOrder
```

Tests should verify that **if an earlier step fails, subsequent steps do not run**.

Example when loading stock fails:

```ts
let commits = 0;

const failingPorts: OrderPorts = {
  loadStock: async _sku =>
    err({ kind: "unavailable" }),

  commitOrder: async (_requestId, _draft) => {
    commits += 1;
    return err({ kind: "storage_unavailable" });
  }
};

const failed = await placeOrder(command, policy, failingPorts);

// failed.ok === false
// failed.error.source === "inventory"
// commits === 0
```

If `prepareOrder` returns `out_of_stock`, the use case must likewise not call `commitOrder`. We can check write counts with a counter stub like above.

Version conflicts must be reported distinctly from connection errors:

```ts
const conflictPorts: OrderPorts = {
  loadStock: async sku => ok({
    sku,
    available: 8,
    unitPriceCents: 5000,
    version: 12
  }),

  commitOrder: async (_requestId, _draft) =>
    err({ kind: "version_conflict" })
};

const conflict = await placeOrder(command, policy, conflictPorts);

// Err({ source: "commit", error: { kind: "version_conflict" } })
```

This signals that **the decision based on the stale snapshot no longer applies**. The application can ask the user to retry, reload fresh data, or follow a bounded retry policy. When retrying, verify **idempotency and business safety**; never assume conflict errors disappear by themselves or allow unbounded loops.

## 15. Where Do Time, Randomness, Configuration, and Access Permissions Go?

Not every business dependency is a DB. Examples include a time-limited promo code, a configurable purchase limit, or role-based pricing policies.

Instead of reading the clock directly inside a business function:

```ts
function isPromotionActiveBad(expiresAt: number): boolean {
  return Date.now() < expiresAt;
}
```

pass the **chosen timestamp** in:

```ts
const isPromotionActive = (
  nowEpochMs: number,
  expiresAtEpochMs: number
): boolean => nowEpochMs < expiresAtEpochMs;
```

`isPromotionActive` is pure with respect to its inputs. The application/adapter reads real time:

```ts
type Clock = Readonly<{ now: () => number }>;

const realClock: Clock = {
  now: () => Date.now()
};

function checkPromotion(
  expiresAtEpochMs: number,
  clock: Clock
): boolean {
  return isPromotionActive(
    clock.now(),
    expiresAtEpochMs
  );
}
```

`checkPromotion` **depends on time via a port**, whereas `isPromotionActive` does not depend on the real clock.

Similarly:

| Dependency | Input to Pure Core | Source at Boundary |
| --- | --- | --- |
| Time | `nowEpochMs` | Clock port |
| Exchange rate | `ExchangeRateSnapshot` | Exchange rate API |
| Access permissions | `ActorPermissions` or `PolicyContext` | Auth/identity service |
| Limit configuration | `OrderPolicy` | Configuration port |
| Randomness | Seed / supplied chosen value | Randomness port |
| Inventory | `StockSnapshot` | Inventory port |

**Beware of time and permissions:** a timestamp snapshot or permission check can expire between reading and acting. Security-sensitive or high-consistency actions must be **re-verified at critical write/operation boundaries** when required, just like inventory.

## 16. UI, Networks, and Databases Can Change Without Editing Rules

Suppose the business expands from a web form to a mobile app.

- The web adapter receives JSON, validates structure, and builds `PlaceOrderCommand`.
- The mobile adapter may receive a differently versioned DTO and build the **same command type**.
- A scheduled job can read queue messages, build commands, and call the same use case.

Similarly for infrastructure:

- A SQL adapter reads table columns and maps them to `StockSnapshot`.
- An HTTP adapter calls an inventory service and maps the response to `StockSnapshot`.
- A fake adapter returns preset snapshots in tests.

All paths funnel into the same `prepareOrder`. If the max quantity changes from `10` to `20`, update `policy` and test **one rule set**, without editing every handler.

Still, "independent" does not mean **never editing the core**. If actual business policy changes—such as adding complex promotions or multi-line orders—the domain must evolve to match requirements. What we want to avoid is **modifying the domain merely because an SDK, column name, HTTP framework, or UI layer changed**.

## 17. Trade-offs: When Is Separation Reasonable?

Some small projects only do simple CRUD with almost no business rules. Building dozens of adapter, repository, and DTO layers there can create more **boilerplate** than value.

A pragmatic progression from simple to sufficient:

1. **Extract a pure function** for conditional rules and calculations.
2. **Pass data in** instead of letting functions call APIs directly.
3. **Wrap outer effects** in named I/O functions with explicit contracts.
4. **Add ports/injection** when you need isolated use-case testing, swappable infrastructure, or multiple adapters.
5. **Add transaction guarantees** when concurrency, idempotency, or strict consistency is required.

| Criterion | Benefit of Core Separation | Cost / Consideration |
| --- | --- | --- |
| Testability | Test rules without DB/network | Must maintain fakes and contract tests |
| Infrastructure swap | Limits impact when swapping SDK/DB | Requires DTO mappings and ports |
| Reasoning | Data, errors, and effect boundaries are clear | Increases intermediate types/functions |
| Multi-interface reuse | Share rules across web/mobile/jobs | Must prevent adapter assumptions from leaking |
| Transactions | Clearer points of responsibility | Does not create atomicity automatically |
| Performance | Core can be benchmarked with sample data | Mapping and data copying carry cost; measure it |

**How to evaluate:** weigh rule change frequency, number of interfaces, domain complexity, testing needs, project lifespan, and transactional risk. Never insist every application must have the same number of layers.

## 18. Anti-Patterns: Looking Like FP While the Domain Remains Coupled

### 18.1. A "Pure" Function That Calls the DB

```ts
async function calculateDiscount(userId: string) {
  const user = await db.getUser(userId);
  return user.vip ? 0.2 : 0;
}
```

This looks like "calculating discount" yet actually depends on the DB. Split into:

```ts
type CustomerTier = "regular" | "vip";

const discountRate = (tier: CustomerTier): number =>
  tier === "vip" ? 0.2 : 0;
```

The application reads `tier`; the domain computes the discount rate.

### 18.2. Domain Receiving Requests or Returning HTTP Statuses

```ts
function validateOrderHttp(req: any): number {
  return req.body.quantity > 0 ? 200 : 422;
}
```

This couples business rules to HTTP and untrusted input. Translate requests into commands and let the domain return typed error codes; the **HTTP adapter** selects status codes.

### 18.3. Configuration and Time Hidden in Global Variables

```ts
const maxQuantity = globalSettings.orderLimit;
```

If rules depend on mutable external state, outcomes are hard to reproduce. Pass `OrderPolicy` in so dependencies are explicit.

### 18.4. "Repository" That Is Just Disguised `query(sql)`

```ts
type Repo = {
  query: (sql: string) => Promise<unknown>;
};
```

If the use case still writes SQL and knows table schemas, infrastructure coupling has not been inverted. Ports should describe **semantic capabilities**, not just rename `database` to `repository`.

### 18.5. Turning All Errors into One Generic String

```ts
try {
  // ...
} catch {
  return { ok: false, error: "FAILED" };
}
```

This hides programming bugs, authorization errors, timeouts, and business rejections. Expected failures should be **categorized**, preserving enough detail for follow-up action. Unexpected exceptions must be observed at an appropriate boundary.

### 18.6. Splitting Read/Validate/Write While Forgetting Race Conditions

A pure core checking `available` does not lock inventory rows. If the write adapter fails to enforce version or stock conditions, the system still oversells. Separation of responsibilities is **never** an excuse to skip atomicity guarantees.

## 19. Self-Check Exercises and Solutions

### Exercise 1 — Classify Responsibilities

Given these operations: (a) `quantity * unitPriceCents`, (b) reading an order from SQL, (c) mapping `out_of_stock` to HTTP 409, (d) deciding whether an order in `SHIPPED` status may be cancelled.

**Suggested Answer:** (a) and (d) are pure domain rules/calculations when given required values; (b) is an infrastructure adapter; (c) is a transport adapter. The use case orchestrates them as needed.

### Exercise 2 — Check Purity

Is the function below pure? How do you fix it?

```ts
const shouldExpire = (expiresAt: number): boolean =>
  Date.now() >= expiresAt;
```

**Answer:** Impure because it depends on real time outside its arguments. Fix as `(now: number, expiresAt: number) => now >= expiresAt`, reading `now` at the application boundary.

### Exercise 3 — From HTTP to Domain

Input JSON looks like:

```json
{ "sku": "PEN-01", "quantity": 3 }
```

Should a domain function directly accept the framework's `Request` object?

**Answer:** No. An adapter validates and translates the JSON into a valid `PlaceOrderCommand`, supplying `requestId` or other fields per contract. The domain receives domain types, not framework details.

### Exercise 4 — Handling Out-of-Stock

If `command.quantity = 9`, `stock.available = 8`, and quantity is within policy limits, what must `prepareOrder` return?

**Answer:** `Err({ kind: "out_of_stock", sku: command.sku, requested: 9, available: 8 })`. It makes no DB call, saves no order, and picks no HTTP status.

### Exercise 5 — Concurrent Conflict

Two customers both see stock `5` and each buys `4`. Why cannot `prepareOrder` alone solve this?

**Answer:** Two checks using the **same stale snapshot** can both yield `Ok`. Protection is required at the write boundary: re-check version/stock or use an atomic transaction, along with conflict error handling.

### Exercise 6 — Designing a Port

Convert:

```ts
type Repo = { query(sql: string): Promise<unknown> };
```

into a port suited for reading inventory in the use case.

**One Answer:** `(sku: string) => Promise<Result<StockSnapshot, InventoryError>>`. The adapter handles SQL/API calls and data validation; the use case sees only `StockSnapshot`.

### Exercise 7 — Designing Network-Free Tests

How do you test that `placeOrder` does not write an order when inventory is insufficient?

**Hint:** Supply a fake `loadStock` returning `available = 2` while the command asks for `quantity = 3`. Have a fake `commitOrder` increment a counter when called. Expect the `out_of_stock` domain error and a counter equal to `0`.

### Exercise 8 — Security Boundary

An authorization service returns `canViewPrices = false`. If the web client hides prices already included in the response, is hiding the UI component enough protection?

**Answer:** No. Permission checks and **data filtering must be enforced at the appropriate server/adapter boundary**. A pure rule `canViewPrice(permissions)` can be reused, yet does not replace enforcement when accessing or publishing sensitive data.

### Exercise 9 — Real Benefit of Swapping a DB

If switching from one DB to a new storage service leaves `prepareOrder` unchanged, what does that prove and what does it **not** prove?

**Answer:** It proves business rules do not directly depend on storage details; it **does not** prove the new adapter preserves transaction isolation, idempotency, performance, schemas, or consistency. Those require contract and integration tests.

## 20. Checklist Before Finalizing a Functional Design

1. **Where are business rules written?** Can you point to functions taking data and returning decisions without calling DB/HTTP/UI?
2. **Are inputs typed in domain terms?** Has external data passed through adapters and runtime checks before entering the core?
3. **How is state passed?** Are snapshots, policies, time, permissions, and config supplied explicitly?
4. **Are functions pure?** Do they read mutable globals, log, call APIs, mutate input data, or depend on hidden clocks?
5. **Are errors structured?** Does `Result` preserve codes and enough context for next decisions?
6. **Is the use case orchestrating or duplicating business logic?** Is logic duplicated across HTTP handlers, jobs, and mobile adapters?
7. **Do ports describe intent?** Do they keep SQL, table names, SDKs, or external HTTP contracts out of the use case?
8. **Is the write boundary consistent?** Are TOCTOU, race conditions, transactions, version checks, or reservations addressed?
9. **Are retries safe?** Are idempotency keys, timeouts, cancellation conditions, and conflict handling rules defined?
10. **What is tested?** Are there pure table tests for rules, fake-port tests for use cases, and contract/integration tests for adapters?
11. **Is the UI decoupled?** Does the domain return business codes rather than prose or HTTP status codes?
12. **Is the abstraction level justified?** Does every layer/port solve a real dependency or testability requirement?

**Conclusion:** Keeping business rules independent of databases, networks, and UI does not mean ignoring the real world. It means **clearly separating pure business decisions from fetching data, applying decisions, and presenting outcomes**. When inputs, state, errors, and policies are passed as typed data, the business core is easy to test and reuse; when ports and adapters handle I/O and consistency, the system can evolve its technology without accidentally breaking core rules.
