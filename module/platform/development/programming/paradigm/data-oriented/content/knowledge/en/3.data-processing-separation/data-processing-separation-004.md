# Organizing Processing Around Use Cases

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **use case** is, and why processing should be organized around user or system goals rather than only around database tables.
2. Explicitly define the **inputs, outputs, preconditions, invariants, expected errors, and external effects** of a use case.
3. Separate **application orchestration** from **data transformations** and from components that read/write databases, networks, and queues.
4. Distinguish **command** flows (mutation requests) from **query** flows (read requests), while understanding that separating the two does not require full CQRS architecture.
5. Design processing functions that are appropriately reusable, independently testable, and enforce access control and concurrency control.
6. Recognize where data-oriented thinking helps organize batching and improve data access patterns, and when techniques like ECS/SIMD are irrelevant to a business problem.

## 1. The Problem: Same Data, Many Processing Goals

Suppose an e-commerce system has a `Cart` object. There are at least four related operations:

- **Add an item to the cart:** check that the cart is open, verify the product SKU, fetch a trusted price, update quantity, and save.
- **View a cart quote:** read line items, calculate totals, return the result without modifying state.
- **Check out the cart:** validate checkout eligibility, apply pricing policies, coordinate with inventory and payment services.
- **List carts:** search, paginate, and select specific fields for display.

All four "do something with Cart," yet their **goals, required data, rules, outputs, and effects** differ significantly.

If all code is placed inside a giant `CartService`, its methods can end up sharing too much state and too many dependencies:

```typescript
// Sketch of a problematic design.
class CartService {
  // One object may simultaneously depend on repository, catalog,
  // payment, search, cache, logger, and email...
  async addItem(...) { /* ... */ }
  async getQuote(...) { /* ... */ }
  async checkout(...) { /* ... */ }
  async listCarts(...) { /* ... */ }
}
```

When `getQuote` only needs to sum totals, it can still be dragged into initializing dependencies required for checkout. The rule "do not add items to a closed cart" can end up scattered across methods. Reasoning about a single request's behavior therefore takes extra effort.

**Organizing around use cases** means designing each processing path around **a goal expressible as a business verb**: "add item," "get quote," "confirm checkout." Each use case has a clear contract and responsibility; shared business calculations go into small, independent functions.

> Core mindset of Data-Oriented Programming: **what data does each goal need to read, how does it transform that data, what result does it produce, and where must I/O occur?**

## 2. What Is a Use Case, and What Is It Not?

A **use case** describes an interaction that achieves a meaningful goal for a user or another system. It may be triggered by an HTTP API, UI, background job, message queue, or CLI command.

Examples:

| Use case | Goal | Primary inputs | Primary output | Mutates state? |
|---|---|---|---|---|
| `AddItemToCart` | Add an item to an open cart | Cart, SKU, quantity, actor | Cart ID and new version or error | Yes |
| `GetCartQuote` | View total amount using recorded cart prices | Cart ID, requester | Subtotal and cart version or error | No |
| `CheckoutCart` | Initiate a valid checkout process | Cart ID, payment info, request key | Workflow/order state or error | Yes, often multi-step |
| `ListMyCarts` | Display carts matching search criteria | User, filters, pagination | List of summary records | No |

**Do not equate** the following concepts:

- **Use case ≠ HTTP endpoint:** the same use case can be invoked from web, mobile, or a queue; the adapter is what maps HTTP/protocols to inputs.
- **Use case ≠ a CRUD operation:** `updateCart` states that data is modified, whereas `AddItemToCart` states the purpose, preconditions, and rules of that modification.
- **Use case ≠ a pure function:** a use case may need I/O reads/writes, authorization checks, and multi-component orchestration. The **business decision** inside should be extracted into testable transformations where appropriate.
- **Use case ≠ an entire business process:** "complete purchase" may span multiple steps or coordinating use cases; do not cram everything into one function merely because they appear on the same screen.

A well-defined use case usually reads like a **request**, with clear criteria for when it succeeds, when it fails, and the consequences of re-running it.

## 3. Documenting the Use Case Contract Before Writing Code

Before implementing, answer these questions:

| Contract element | Question | Example: `AddItemToCart` |
|---|---|---|
| Actor | Who is allowed to make the request? | Cart owner |
| Inputs | What info is needed, and where does it come from? | `cartId`, `sku`, `quantity` |
| Preconditions | What state must hold before processing? | Cart exists, belongs to user, is open |
| Business rules | What makes a result valid? | Positive integer quantity; price taken from trusted catalog |
| Output | What is returned on success? | `cartId` and `newVersion` |
| Expected errors | Which situations are rejected? | Cart missing, product not found, cart closed |
| External effects | What needs to be read/written? | Read cart/catalog; write cart if version matches |
| Concurrency | How are two simultaneous requests handled? | Atomic write with version check |
| Re-execution | Is resending the request safe? | Adding items may double quantities; requires idempotency strategy when demanded |

For `GetCartQuote`, the contract differs: read the cart with permission, calculate totals, and return the quote, **saving no changes**. Two use cases may share the `Cart` structure without necessarily sharing orchestration logic.

### Distinguishing Technical Inputs from Business Inputs

An HTTP request can carry cookies, headers, sessions, tokens, and JSON. Not every one of these fields should enter business calculations.

For example, the API layer validates a token and builds a trusted context:

```text
POST /carts/C-17/items
  body: { "sku": "BOOK-01", "quantity": 2 }
  authentication: request authentication credentials

          |
          v

ActorContext { actorId: "U-51" }  // from authentication layer
AddItemInput { cartId: "C-17", sku: "BOOK-01", quantity: 2 }
```

**Never trust a self-reported `userId` in the body as proof of ownership.** The requester's identity must come from the authentication layer or an equivalent trusted mechanism. The use case receives verified identity info and still checks authorization against the target resource.

## 4. Three-Part Structure: Adapter, Orchestration, and Computation

A practical structure to follow is:

1. **Input adapter:** receives raw requests, validates protocol details, and invokes the use case.
2. **Application use case:** orchestrates reading data, checking permissions, calling transformations, persisting results, and producing responses.
3. **Domain/data transformation:** defines domain data and easily testable rule functions; does not call databases or the network.

Operations accessing the outside world sit behind a **port/interface**, implemented by storage or integration adapters.

```mermaid
flowchart TD
    H["HTTP / Queue / CLI adapter"] --> U["AddItemToCart use case"]
    U --> R["CartRepository port"]
    U --> P["ProductCatalog port"]
    U --> D["addLine(cart, product, quantity)"]
    D --> S["New Cart or error"]
    S --> U
    U --> O["Result for adapter"]
    R -.-> I["Database adapter"]
    P -.-> C["Catalog adapter"]
```

In this diagram, arrows from the use case to ports represent **source-code dependencies**. The database adapter implements that port. Depending on the framework, instantiating and wiring dependencies can live in the composition root.

### Do Not Split Layers Just for a Diagram

A small application can keep functions in a single file while maintaining clear boundaries: for example, `handleAddItem` calls `addLine` and then `repository.saveIfVersionMatches`. As the system grows, split files/modules by reasons to change and ownership.

Splitting code across many directories while everything still depends on global variables or mutates a shared object arbitrarily **does not solve the root problem**.

## 5. Running Example: Organizing Two Use Cases Around a Cart

We will build a TypeScript example focused on:

- **Command:** `AddItemToCart` — writes data.
- **Query:** `GetCartQuote` — only reads and calculates a subtotal.

The model assumes prices are **snapshotted when adding a line item**. If an SKU is already in the cart and the user adds more quantity, the example keeps the existing line's unit price; refreshing prices at checkout is a separate policy outside this example. Cart prices serve as illustrative quote data, not proof of locked-in checkout pricing or completed payment.

### 5.1. Defining Domain Data

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  ownerId: string;
  status: "open" | "checked_out";
  version: number;
  lines: ReadonlyArray<CartLine>;
}>;

type Product = Readonly<{
  sku: string;
  unitPriceVnd: number;
  sellable: boolean;
}>;

type AddItemInput = Readonly<{
  cartId: string;
  sku: string;
  quantity: number;
}>;

type GetQuoteInput = Readonly<{
  cartId: string;
}>;

type ActorContext = Readonly<{
  actorId: string;
}>;

type CartQuote = Readonly<{
  cartId: string;
  cartVersion: number;
  currency: "VND";
  subtotalVnd: number;
}>;

type AddItemReceipt = Readonly<{
  cartId: string;
  newVersion: number;
}>;
```

**Why aren't these structures combined into one?**

- `Cart` and `CartLine` represent the **state** and invariants of the cart.
- `AddItemInput` describes a **change intent**.
- `GetQuoteInput` describes a **read request**.
- `CartQuote` and `AddItemReceipt` describe **each use case's output**.

Do not return the entire `Cart` by default from every API just because it is handy. Each use case needs an output tailored to its purpose, avoiding leaking internal fields and reducing client coupling to storage structures.

### 5.2. Expected Errors Are Also Data

```typescript
type UseCaseErrorCode =
  | "INVALID_INPUT"
  | "NOT_FOUND"
  | "FORBIDDEN"
  | "CART_CLOSED"
  | "PRODUCT_NOT_FOUND"
  | "PRODUCT_UNAVAILABLE"
  | "CATALOG_INVALID"
  | "INVALID_STATE"
  | "QUANTITY_OVERFLOW"
  | "AMOUNT_OVERFLOW"
  | "VERSION_CONFLICT";

type UseCaseError = Readonly<{
  code: UseCaseErrorCode;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: UseCaseError }>;

function fail(
  code: UseCaseErrorCode,
  message: string
): Result<never> {
  return { ok: false, error: { code, message } };
}
```

Returning errors via `Result` helps the caller distinguish `VERSION_CONFLICT` from `INVALID_INPUT`. In the HTTP adapter, error codes can be mapped to appropriate status codes; for example, a version conflict can return HTTP 409. Do not let the domain directly contain `Response` objects or web-framework-specific error codes.

**Boundary:** database disconnects, timeouts, or bugs are not necessarily expected business errors. They should be caught, categorized, and monitored at the appropriate boundary instead of silently turning every failure into `NOT_FOUND`.

### 5.3. Validating Raw Data at the Boundary

TypeScript only protects types at compile time; JSON payloads must still be checked at runtime:

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function nonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function positiveSafeInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function parseAddItem(raw: unknown): Result<AddItemInput> {
  if (!isRecord(raw) ||
      !nonEmptyString(raw.cartId) ||
      !nonEmptyString(raw.sku) ||
      !positiveSafeInteger(raw.quantity)) {
    return fail("INVALID_INPUT", "Invalid add-item request");
  }

  return {
    ok: true,
    value: {
      cartId: raw.cartId,
      sku: raw.sku,
      quantity: raw.quantity
    }
  };
}

function parseGetQuote(raw: unknown): Result<GetQuoteInput> {
  if (!isRecord(raw) || !nonEmptyString(raw.cartId)) {
    return fail("INVALID_INPUT", "Invalid cart ID");
  }
  return { ok: true, value: { cartId: raw.cartId } };
}
```

Both parse functions have **use-case-specific** contracts: fetching a quote does not require `sku` or `quantity` fields. This parsing step does not yet verify permissions or check database properties; those checks occur once user identity and resource data are available.

### 5.4. Pure Domain Transformation for the Add-Item Use Case

```typescript
function addLine(
  cart: Cart,
  product: Product,
  quantity: number
): Result<Cart> {
  if (cart.status !== "open") {
    return fail("CART_CLOSED", "Items can only be added to an open cart");
  }
  if (!positiveSafeInteger(quantity)) {
    return fail("INVALID_INPUT", "Quantity must be a positive integer");
  }
  if (!nonEmptyString(product.sku) ||
      !Number.isSafeInteger(product.unitPriceVnd) ||
      product.unitPriceVnd < 0) {
    return fail("CATALOG_INVALID", "Invalid product pricing data");
  }
  if (!product.sellable) {
    return fail("PRODUCT_UNAVAILABLE", "Product is not available for sale");
  }
  if (!Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      cart.version === Number.MAX_SAFE_INTEGER) {
    return fail("INVALID_STATE", "Invalid cart version");
  }

  const current = cart.lines.find(line => line.sku === product.sku);
  let nextLines: ReadonlyArray<CartLine>;

  if (current !== undefined) {
    const nextQuantity = current.quantity + quantity;

    if (!Number.isSafeInteger(nextQuantity)) {
      return fail("QUANTITY_OVERFLOW", "Total quantity exceeds limit");
    }

    // Keep the snapshot price recorded on the existing line.
    nextLines = cart.lines.map(line =>
      line.sku === product.sku
        ? { ...line, quantity: nextQuantity }
        : line
    );
  } else {
    nextLines = [
      ...cart.lines,
      {
        sku: product.sku,
        quantity,
        unitPriceVnd: product.unitPriceVnd
      }
    ];
  }

  return {
    ok: true,
    value: {
      ...cart,
      version: cart.version + 1,
      lines: nextLines
    }
  };
}
```

The `addLine` function does not know who made the HTTP call, whether the cart came from PostgreSQL or a cache, or when it will be saved. It handles only the **business decision**: if the cart is closed, reject; if open, produce a valid new state.

The function's input assumption is that the internal `Cart` was validated when created/restored and existing lines contain no duplicate SKUs. If stored data can be corrupted, check those invariants at the restoration boundary or add domain checks. In production systems, constructing a `Cart` value should never be a way to bypass invariants.

Although fields are declared `Readonly`, the copy in the example is a **shallow copy**, and TypeScript does not freeze objects at runtime. Discipline around data ownership and boundary layers must still be maintained.

### 5.5. Pure Calculation for the Quote Use Case

```typescript
function calculateQuote(cart: Cart): Result<CartQuote> {
  let subtotalVnd = 0;

  for (const line of cart.lines) {
    if (!nonEmptyString(line.sku) ||
        !positiveSafeInteger(line.quantity) ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0) {
      return fail("INVALID_STATE", "Cart line contains invalid data");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      return fail("AMOUNT_OVERFLOW", "Total amount exceeds safe limit");
    }

    subtotalVnd += lineTotal;
  }

  return {
    ok: true,
    value: {
      cartId: cart.id,
      cartVersion: cart.version,
      currency: "VND",
      subtotalVnd
    }
  };
}
```

For the same `cart`, the function returns the same result and does not mutate the cart. Thus it can be used in `GetCartQuote`, or in another use case when checking a subtotal.

However, **do not automatically call `GetCartQuote` from `CheckoutCart`** just to reuse the calculation: a read use case may carry separate authorization, API formatting, caching, or display policies. Reuse **`calculateQuote`** or an independent domain service with a suitable contract instead.

Note that the example only computes a subtotal from prices recorded in the cart, excluding taxes, shipping fees, discounts, or fresh price confirmation from the catalog. To compute a final quote, all relevant policies and price-locking timestamps must be explicitly represented.

## 6. Use Case Layer: Orchestrating I/O and Calling Pure Functions

The domain functions above have clear inputs and outputs. Now we wire them to persistence and lookup sources via ports.

### 6.1. Defining Ports Based on Actual Needs

```typescript
interface CartRepository {
  findById(cartId: string): Promise<Cart | null>;

  // Adapter must check version and write in a single atomic operation.
  saveIfVersionMatches(
    nextCart: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}

interface ProductCatalog {
  findBySku(sku: string): Promise<Product | null>;
}

type AddItemDependencies = Readonly<{
  carts: CartRepository;
  products: ProductCatalog;
}>;

type GetQuoteDependencies = Readonly<{
  carts: CartRepository;
}>;
```

Compare the two dependency sets:

- `AddItemToCart` needs **repository and catalog**.
- `GetCartQuote` only needs **repository**.

This is a key benefit of organizing by use case: each processing path's dependencies are scoped to what it actually needs. A read-only task does not have to initialize connections to payment gateways or inventory services if it never uses them.

### 6.2. The `AddItemToCart` Use Case

```typescript
async function handleAddItem(
  rawInput: unknown,
  actor: ActorContext,
  deps: AddItemDependencies
): Promise<Result<AddItemReceipt>> {
  const parsed = parseAddItem(rawInput);
  if (!parsed.ok) return parsed;

  const { cartId, sku, quantity } = parsed.value;

  const cart = await deps.carts.findById(cartId);
  if (cart === null) {
    return fail("NOT_FOUND", "Cart not found");
  }
  if (cart.ownerId !== actor.actorId) {
    return fail("FORBIDDEN", "Not authorized to modify cart");
  }

  const product = await deps.products.findBySku(sku);
  if (product === null) {
    return fail("PRODUCT_NOT_FOUND", "Product not found");
  }
  if (product.sku !== sku) {
    return fail("CATALOG_INVALID", "Catalog returned mismatched SKU");
  }

  const changed = addLine(cart, product, quantity);
  if (!changed.ok) return changed;

  const saved = await deps.carts.saveIfVersionMatches(
    changed.value,
    cart.version
  );
  if (!saved) {
    return fail(
      "VERSION_CONFLICT",
      "Cart was updated concurrently; please reload and retry"
    );
  }

  return {
    ok: true,
    value: {
      cartId,
      newVersion: changed.value.version
    }
  };
}
```

Reading the function top to bottom reveals the **exact sequence**: parse → find cart → verify owner → fetch product → transition state → save with version check → build response.

The `saveIfVersionMatches` write must **perform the check and update atomically** in the database. Checking `version` in code and writing separately afterward creates a race condition. Storage adapters must also guard permissions/state accordingly if multiple write paths exist.

`AddItemToCart` is a **state-mutating command**. If a client resends the same request after a dropped connection, the system could add the quantity **a second time**. APIs requiring safe retries need an idempotency strategy (such as storing a request key alongside its result at the transaction boundary), rather than relying solely on `version`.

### 6.3. The `GetCartQuote` Use Case

```typescript
async function handleGetCartQuote(
  rawInput: unknown,
  actor: ActorContext,
  deps: GetQuoteDependencies
): Promise<Result<CartQuote>> {
  const parsed = parseGetQuote(rawInput);
  if (!parsed.ok) return parsed;

  const cart = await deps.carts.findById(parsed.value.cartId);
  if (cart === null) {
    return fail("NOT_FOUND", "Cart not found");
  }
  if (cart.ownerId !== actor.actorId) {
    return fail("FORBIDDEN", "Not authorized to view cart");
  }

  return calculateQuote(cart);
}
```

This use case **does not call `saveIfVersionMatches`**. What needs verification is that the request is authorized to view the cart, the read state is valid, and the calculation is correct. This is a **query** flow.

If the system needs quotes from the latest data in a scenario where multiple actors edit concurrently, define the consistency level of reads; the `cartVersion` field in the output tells clients which snapshot was used. A read query does not automatically mean "always immediately fresh data."

### 6.4. Illustrating Both Flows Side by Side

```mermaid
flowchart LR
    subgraph C["Command: AddItemToCart"]
      direction TB
      C1["Parse + authorize"] --> C2["Read cart + product"]
      C2 --> C3["addLine()"]
      C3 --> C4["CAS save"]
      C4 --> C5["Receipt / Error"]
    end
    subgraph Q["Query: GetCartQuote"]
      direction TB
      Q1["Parse + authorize"] --> Q2["Read cart"]
      Q2 --> Q3["calculateQuote()"]
      Q3 --> Q4["Quote / Error"]
    end
```

The diagram shows a form of **Command–Query Separation** at the use-case level. It is **not automatically full CQRS** with two storage models, two databases, event sourcing, or asynchronous synchronization. Apply those complex mechanisms only when scale and data-model requirements truly demand them.

## 7. Sharing Logic in the Right Places Without Coupling Use Cases

When organizing around use cases, a common question arises: "If two use cases both calculate subtotals or check open status, won't code be duplicated?"

The answer is to **share calculations or rules that have the same meaning**, while keeping orchestration separate when goals differ.

| Should share | Why? | Should not share mechanically |
|---|---|---|
| `calculateQuote(cart)` | Pure business calculation, consistent contract | Calling `handleGetCartQuote` from `handleCheckout` just to get a total |
| `addLine(cart, product, qty)` | Protects invariants and builds next state | Using one `updateCart(anyPatch)` for every business operation |
| Small parse or validation functions | Same invariants, same input errors | One giant shared schema full of optional fields for all use cases |
| Domain-scoped `Cart`, `CartLine` types | Multiple operations use the same meaningful model | Returning raw database records from every API |
| Clear-responsibility storage ports | Use cases need to read/write shared resources | Injecting every service into a "God Service" even when unused |

**Design principle:** if two use cases change for different reasons, they need independent orchestration boundaries. If two calculations enforce the same **domain invariant**, place the shared calculation in the domain.

For instance, `CheckoutCart` can reuse `calculateQuote`, yet still remains responsible for effective prices, inventory, payment conditions, and consistency. It should not reuse the entire `GetCartQuote` flow because a display flow may not satisfy payment-collection requirements.

## 8. Organizing Code by Usage Goal

A reference layout for a system with multiple cart features:

```text
cart/
  domain/
    cart-types.ts
    cart-rules.ts             # addLine(), calculateQuote(), invariants
  use-cases/
    add-item/
      input.ts                # AddItemInput and validate/parse
      handle.ts               # handleAddItem()
    get-quote/
      input.ts
      handle.ts               # handleGetCartQuote()
    checkout/
      handle.ts               # Dedicated checkout flow
  ports/
    cart-repository.ts
    product-catalog.ts
  adapters/
    http-cart-routes.ts
    sql-cart-repository.ts
    external-product-catalog.ts
```

The layout above is an **illustrative example of separating responsibilities**, not a requirement to create physical files in this lesson.

Two common organization styles exist:

| Organization | Advantage | Consideration |
|---|---|---|
| By app-wide technical layer: `controllers/`, `services/`, `repositories/` | Familiar, low friction for small apps | Parts of one use case are scattered across distant directories |
| By feature/use case: `cart/use-cases/add-item/`, `cart/use-cases/get-quote/` | Easy to trace one goal from input to output; limits unnecessary coupling | Can produce many small files; needs clear rules for shared code |

No directory structure is optimal for every project. A small team might only use two modules and a few functions, as long as the boundary between **data, rules, and side effects** remains visible.

### Naming by Intent

Prefer names like `AddItemToCart`, `GetCartQuote`, `CancelOrder`, and `ApproveRefund` over overly broad names like `ProcessData` or `Execute`.

A use case name should answer: **"What outcome does the user or system expect after this operation?"** When requirements change, specific names also make it easier to locate the exact code, tests, logs, and documentation involved.

## 9. When a Use Case Needs Multiple I/O Steps

`AddItemToCart` is relatively simple because there is only one write after the transformation. `CheckoutCart` is more complex:

```text
Validate cart and buyer
  -> check checkout eligibility
  -> recalculate effective prices/policies
  -> coordinate inventory reservation
  -> initiate payment
  -> update order/workflow state
  -> emit appropriate notifications
```

You cannot assume all steps belong to a single database transaction; the payment gateway, warehouse inventory, and notification system may live in separate services.

Responsibilities can be divided as follows:

- **Domain:** validate cart eligibility, compute amounts from locked-in facts, determine allowed state transitions.
- **Application:** orchestrate step ordering, pass context, invoke ports, handle outcomes, and decide retry strategies.
- **Infrastructure:** connect to external systems, run local transactions, and enforce timeout/retry policies.
- **Process manager/saga (when needed):** coordinate multi-step workflows, record progress, execute controlled retries, and compensate completed steps.

Distinguish *requesting payment* from *payment succeeded*. A use case initiating checkout may return `payment_pending`; only after receiving and verifying a trusted payment confirmation should the system transition to `paid`.

**You do not solve distributed transactions merely by naming a function `checkout()`.** Clear use-case organization helps surface the problem and place consistency mechanisms at the right boundaries.

## 10. Concurrency Control, Idempotency, and Versioning

Use cases that mutate data must handle multiple requests arriving simultaneously. For example:

1. Requests A and B both read cart version 5.
2. A adds item X, creating cart version 6, and saves successfully.
3. B adds item Y based on version 5.
4. If B overwrites unconditionally, A's change can be lost.

With **compare-and-swap** or version-conditioned updates, B receives a conflict; the use case can instruct the client to reload or run an appropriate retry policy.

```sql
-- Conceptual illustration only; actual SQL depends on schema.
UPDATE carts
SET payload = :new_payload,
    version = :new_version
WHERE id = :cart_id
  AND version = :expected_version;
-- Succeeds only when exactly one row is updated.
```

Ensure that the check and write execute atomically alongside permission and state guards. If requests can be resent due to network failures, add **idempotency**: a unique key per intent whose processed outcome is recorded within an appropriate scope, preventing double-adding quantities or double-charging.

**Idempotency differs from concurrency control:**

- Version checking resolves two requests modifying **the same state based on a stale snapshot**.
- Idempotency resolves a **repeated intent**, usually caused by retries after timeouts.
- A system may need both.

## 11. Testing Each Operation at the Right Level

Because the domain takes data and returns results, rules can be tested without a real database.

```typescript
const cart: Cart = {
  id: "C-17",
  ownerId: "U-51",
  status: "open",
  version: 3,
  lines: []
};

const book: Product = {
  sku: "BOOK-01",
  unitPriceVnd: 120_000,
  sellable: true
};

const added = addLine(cart, book, 2);
if (!added.ok) throw new Error("Adding item should succeed");

if (cart.lines.length !== 0 || cart.version !== 3) {
  throw new Error("Function mutated input state");
}

if (added.value.version !== 4 ||
    added.value.lines.length !== 1 ||
    added.value.lines[0].quantity !== 2) {
  throw new Error("Incorrect next state");
}

const quote = calculateQuote(added.value);
if (!quote.ok || quote.value.subtotalVnd !== 240_000) {
  throw new Error("Incorrect subtotal calculation");
}
```

For the use case layer, mocks/stubs or fake repositories can verify meaningful behaviors:

| Test | What to verify |
|---|---|
| Negative quantity or empty SKU input | Rejected before business processing |
| User does not own cart | Returns `FORBIDDEN`, does not write |
| Product missing from catalog | Returns `PRODUCT_NOT_FOUND`, does not write |
| Cart is closed | Returns `CART_CLOSED` |
| Write version mismatch | Returns `VERSION_CONFLICT` and does not report success |
| Quote query use case | Only reads cart, returns accurate subtotal, never calls save |
| SQL adapter | Version check and write are atomic |
| Duplicate request | Follows idempotency policy if the API promises support |

Do not write tests that merely assert "called these three internal functions" without checking **the result, invariants, or actual effects that must hold**. For database adapters, integration tests against real storage technology are necessary to verify the atomicity of conditional updates.

### Reasoning with a Decision Table

Example for `AddItemToCart`:

| Cart exists | Authorized | Cart open | Product sellable | Result |
|---|---|---|---|---|
| No | — | — | — | `NOT_FOUND` |
| Yes | No | — | — | `FORBIDDEN` |
| Yes | Yes | No | — | `CART_CLOSED` |
| Yes | Yes | Yes | No | `PRODUCT_UNAVAILABLE` or `PRODUCT_NOT_FOUND` |
| Yes | Yes | Yes | Yes | Can produce next state; still must handle write conflicts |

Check ordering affects both **responses and security**: an API might intentionally return `NOT_FOUND` instead of `FORBIDDEN` to avoid leaking whether a resource exists. In that case, the response contract must be decided consistently at the application boundary.

## 12. Performance and Data Access Patterns per Use Case

Separating commands and queries allows each flow to read **only the data it actually needs**:

- `AddItemToCart` needs the cart with its lines and version, plus the product's price and sellable flag.
- `GetCartQuote` needs the fields required to calculate the subtotal; it may not need product display metadata.
- `ListMyCarts` typically only needs IDs, statuses, totals, and update timestamps. A projection/paginated query may fit far better than loading every line item.
- A job aggregating millions of orders may need columnar data or batch processing to avoid loading unused fields.

This is the intersection between **use-case organization** and **performance-oriented Data-Oriented Design**: each operation has its own access pattern and data volume.

### When Do Batching, Locality, ECS, and SIMD Matter?

| Technique | Suitable scenario | Limitation |
|---|---|---|
| **Batch** | Aggregating/reconciling many records in one pass | Do not bundle independent business requests into one giant transaction |
| **Data locality** | Algorithms scanning large volumes of numeric data with repetitive access patterns | Business queries are often dominated by I/O rather than CPU cache |
| **SoA** | Iterating over a few attributes across huge numbers of elements | Must keep columns synchronized; can be awkward for single-entity logic |
| **ECS** | Games/simulations with many components and systems applying operations to entity groups | Not a default fit for cart CRUD or checkout flows |
| **SIMD** | Independent, repetitive numerical operations on large arrays; platform supports vectorization | Does not appear automatically just by reorganizing folders/use cases |

For instance, `GetCartQuote` over a few line items mainly needs **correct contracts and currency rules**, not ECS. Conversely, a system simulating millions of particles can organize an "update motion" use case as a system batch-processing positions and velocities; there, memory layout and SIMD are worth considering after measurement.

**Not every transformation has to be immutable.** At business boundaries, returning new state aids traceability; in hot loops, in-place updates inside clearly owned memory can save allocations. Whichever approach is chosen, the requirement is **knowing which data is modified, where, and by whom**.

### Do Not Prematurely Optimize Based on Technique Names

If `ListMyCarts` is slow because it queries the database per cart (N+1 queries), rewriting the code into ECS will not fix the root cause. First inspect queries, round-trip counts, response sizes, indexes, caching, and projection accuracy. If `GetCartQuote` performs a handful of multiplications and additions, vectorization will rarely yield noticeable gains compared to reducing I/O.

## 13. Common Design Mistakes

### Mistake 1: Splitting Use Cases by Screen Name or Endpoint

A screen might display "view cart," "add item," and "checkout." Merging all of them into `CartPageUseCase` makes the processing boundary too wide.

**How to improve:** split by actions that have distinct consequences and contracts; the UI adapter coordinates calling the right ones.

### Mistake 2: Using a Generic Updater for Every Business Action

`updateCart({ ...patch })` letting clients freely overwrite `status`, `ownerId`, or `price` bypasses domain meaning.

**How to improve:** use operations like `AddItemToCart`, `RemoveItemToCart`, and `CheckoutCart` with concrete rules. Generic field updates are only reasonable when permission boundaries and invariants are sufficiently explicit.

### Mistake 3: Every Use Case Duplicates All Shared Rules

If each use case reimplements subtotal calculation or open-status checks on its own, logic easily diverges.

**How to improve:** put the shared invariant into a domain function with a stable contract; use cases only orchestrate.

### Mistake 4: Calling One Use Case from Another Just to Reuse a Few Lines

`CheckoutCart` calling `GetCartQuote` can accidentally pull in display logic, caching, or query-specific authorization.

**How to improve:** reuse `calculateQuote`, or extract a focused domain service. Only orchestrate multiple use cases when it is a genuine **business workflow** with explicit decisions about transactions, ordering, and failure handling.

### Mistake 5: Hiding I/O Inside Functions Treated as Pure

A `calculateTotal()` function that secretly calls `Date.now()`, reads the catalog over the network, and mutates a cache makes results hard to reproduce.

**How to improve:** fetch external dependencies in the orchestration layer and pass snapshots into the calculation. If outputs depend on timestamps or policy versions, include them in the input/output contract.

### Mistake 6: Using the Use Case as a Dumping Ground for All Rules

A handler hundreds of lines long mixing pricing branches, inventory checks, state transitions, and SQL obscures the boundary between domain and I/O.

**How to improve:** keep the handler showing the step sequence; extract calculations and domain invariants into functions with clear inputs/outputs, leaving integration details to adapters.

### Mistake 7: Treating Pure Function Tests as Proof of the Whole System

`addLine` passing its tests does not guarantee `saveIfVersionMatches` is atomic, users are properly authorized, or retries avoid duplicate records.

**How to improve:** test domain, use case, and adapters at their appropriate levels; each level verifies its own responsibility.

## 14. Practical Workflow for Organizing a New Use Case

When receiving a feature requirement, follow this sequence:

1. **Name the goal:** "What does the user want to do?" — use a business verb.
2. **Write the contract table:** inputs, actor, preconditions, invariants, outputs, errors, and effects.
3. **Trace the data flow:** data source → validation → transformation → result → storage/dispatch target.
4. **Distinguish command/query:** does it mutate state; how should versioning, transactions, and idempotency be controlled?
5. **Design data types:** use explicit units, valid statuses, required fields, and structured errors.
6. **Write business calculations:** prefer reproducible functions where appropriate; avoid embedding I/O if separable.
7. **Define minimal ports:** each use case receives only the dependencies it truly needs.
8. **Implement orchestration:** invoke in order, handle errors, check permissions, and write safely.
9. **Test critical paths:** success, rejections, concurrent conflicts, retried requests, integration failures.
10. **Observe before optimizing:** measure latency, I/O round-trips, payload sizes, allocations, and CPU to choose batch/SoA/SIMD when justified.

## 15. Exercises and Solution Hints

### Exercise 1 — Splitting a Large Function into Use Cases

A system has `manageOrder(orderId, action, payload)` with three actions: `"view"`, `"cancel"`, and `"refund"`. The function shares a repository, payment gateway, and email service.

**Task:** name separate use cases, list inputs/outputs, dependencies, and effect types for each use case.

**Hint:**

| Use case | Primary dependencies | Illustrative outcome |
|---|---|---|
| `GetOrderDetails` | OrderRepository (read) | Viewable order data |
| `CancelOrder` | OrderRepository (read/write), cancellation policy | Cancelled status or error |
| `RequestRefund` | OrderRepository, PaymentPort, workflow manager | Refund request/status or error |

`RequestRefund` should not treat "refunded" as guaranteed immediately upon sending the request to the payment gateway; model pending states and external callbacks.

### Exercise 2 — Conditional Data Modification

A user updates the quantity of an item in the cart. Design `ChangeItemQuantity` with:

- Input: `cartId`, `sku`, `newQuantity`;
- Preconditions: cart belongs to user, is open, SKU already exists;
- Invariant: `newQuantity` is a positive integer;
- Output: new version or error;
- Effect: update cart if current version still matches.

**Hint:** write a pure function `changeQuantity(cart, sku, quantity)` returning `Result<Cart>`, then let the handler run parse → read → authorize → transition → CAS save.

### Exercise 3 — Distinguishing Use Cases and Domain Functions

`CheckoutCart` needs to compute a subtotal. Both `handleGetCartQuote` and `calculateQuote` exist. Which component should you reuse? Why?

**Hint:** `calculateQuote` expresses the calculation over defined inputs; `handleGetCartQuote` is a read use case flow that may carry query-specific authorization, formatting, or output fields. Checkout can reuse the domain function while adding its own price-locking and payment rules.

### Exercise 4 — Locating the Performance Bottleneck

An endpoint listing 10,000 orders takes 3 seconds, of which querying data takes 2.8 seconds and summing totals takes 0.2 seconds. Propose an investigation order.

**Hint:** start with the query plan, query count, returned payload size, indexes, and batch loading/projections. Consider memory optimization, vectorization, or summation algorithms only if measurements prove the CPU portion is significant.

### Exercise 5 — Analyzing a Race Condition

Two add-item requests both read cart version 9; request A successfully writes version 10, while request B also tries to write based on version 9. What must happen if the repository performs atomic version checking?

**Hint:** B receives `VERSION_CONFLICT`; the use case must not report success. If retrying automatically, re-read the cart and re-evaluate rules while ensuring repeated requests are not unintentionally applied twice.

## 16. Key Takeaways

- **A use case is a goal with a contract**, not merely an endpoint name or CRUD action.
- **Each use case has its own flow:** input data → validation → processing → output → required effects.
- **Domain functions hold shared rules**, application handlers orchestrate, and adapters perform I/O.
- **Commands and queries have different responsibilities**; read-only queries do not need write or payment dependencies.
- **Access control, concurrency, and idempotency** are integral parts of designing state-changing use cases.
- **Organizing by data needs** also reveals when projections, batching, or memory optimization are warranted, without defaulting to ECS, SoA, or SIMD.

When facing a new feature, start by asking: **"What is the goal of this operation, what data is needed to decide, which rules must hold, and which state is allowed to change?"** From there, code can be divided into processing flows that readers can understand and verify independently.
