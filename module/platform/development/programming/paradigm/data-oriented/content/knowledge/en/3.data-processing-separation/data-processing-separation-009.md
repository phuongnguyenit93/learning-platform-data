# Designing Modules Around Transformations and Data Contracts

In **DATA_ORIENTED_PROGRAMMING**, a module should make **incoming data**, **the transformation performed**, and **outgoing data** explicit. This organization lets readers see business rules without tracing methods that simultaneously mutate objects, query databases, and send notifications. It aligns with the goals of data-oriented programming: expressing clear contracts, reducing mutable state, and separating processing from data models. As processing volume grows, clear boundaries also enable evaluating batch processing, memory layout, and data locality based on real measurements.

This lesson belongs to the **Separating Data and Processing** chapter. Its focus is designing module boundaries around *transformations and data contracts*; it is not a mandate that every function live in its own file or that all software be purely functional.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify when a module mixes business data, calculation rules, and side effects (I/O, storage, time, logging).
- Describe a transformation using concrete inputs, outputs, invariants, error conditions, and numeric policies.
- Separate boundary validation, data transformations, and side-effect orchestration; organize modules by actual responsibilities.
- Test transformations independently of the network, database, and system clock; evaluate when to add batching or memory optimizations.

## 2. From Objects with Hidden Behavior to Visible Data Flows

Suppose a sales system has an `Order` object with a `calculateAndSave()` method. This method reads the current price list itself, sums amounts, mutates `order.total`, writes to the database, and emits events. To understand the billing result, a reader must know `Order`'s internal state, when the price list was read, how the repository behaves, and how mid-flight failures are handled.

We can replace that split with three responsibilities:

1. **Ingest and normalize data:** receive untrusted requests, validate structure, and fetch a specific price-list snapshot.
2. **Transform:** take a valid order together with the price-list snapshot and compute an invoice draft; never mutate the input order or access external systems.
3. **Orchestrate and persist results:** decide when to invoke the transformation, save the computed draft, map errors to API responses, or execute other side effects.

```mermaid
flowchart LR
    A["HTTP / CSV / events<br/>untrusted data"] --> B["Adapter: validate and normalize"]
    B --> C["OrderInput"]
    D["Price catalog store"] --> E["Adapter: fetch CatalogSnapshot"]
    C --> F["priceOrder(order, catalog)<br/>pure transformation"]
    E --> F
    F --> G{"Result"}
    G -->|Success| H["Orchestrator: save invoice"]
    G -->|Business error| I["Orchestrator: return error"]
```

Arrows depict **data dependency flow**, without requiring each box to be a separate process or service. The calculation in the middle depends solely on values passed into it; I/O is placed at observable, controllable boundaries.

### When Is Something Called a Pure Transformation?

Given the same inputs and rules, a pure function returns the same output and mutates no data outside its scope. A function that reads the current time, uses mutable global variables, or calls an API itself for exchange rates is **no longer** a pure transformation. For reproducible tests, pass timestamps, exchange rates, or price lists as **input values**. You do not need to turn the entire application into pure functions: persisting data, sending notifications, and accepting requests are still necessary, just behind clear boundaries.

## 3. What Must a Data Contract State Clearly?

Data types are the first part of a contract, yet **static types do not replace runtime checks**. For example, `quantity: number` does not guarantee a positive integer; `totalVnd: number` does not assert the unit is Vietnamese Dong or specify overflow handling.

| Contract element | Question to answer | Example in invoice system |
| --- | --- | --- |
| Structure and meaning | What fields exist, and what does each represent? | `sku`, `quantity`, `unitPriceVnd`, `catalogVersion` |
| Preconditions | How must inputs be valid before processing? | Valid customer and order IDs; each quantity is a positive integer |
| Invariants and postconditions | What must the output always satisfy? | `totalVnd` equals the sum of each line's `amountVnd`; line order is preserved |
| Units and precision | Under what policy are addition, multiplication, and rounding done? | Money counted in **integer VND**, avoiding floating-point for fractional currency |
| Expected errors | What happens when data is missing or overflows bounds? | Return deterministic error codes for unknown SKU, bad quantity, or overflow |
| Version and data source | From which data was the output generated? | Record `catalogVersion` so totals can be explained |
| Data ownership | Who may modify values, and during which timeframe? | Price list is a fixed snapshot for one calculation; transformation does not mutate it |

Contracts exist at multiple layers. At the HTTP/CSV boundary, validate incoming `unknown` data with a runtime validator, then map it to domain types. Inside the module, types express shape while domain checks enforce constraints such as positive integers and safe multiplication. At the storage boundary, database constraints and transaction policies protect long-term consistency.

**Errors are also data.** For expected business errors, a result type distinguishing `ok` and `error` forces callers to inspect both branches. Exceptions remain appropriate for unexpected or infrastructure errors in the orchestration layer; never hide a missing-SKU error by silently defaulting the price to `0`.

## 4. TypeScript Example: Invoice Pricing Module

We design the `priceOrder` transformation: accept a minimally validated order and a price-list snapshot, returning an invoice draft or a business error. Here, a product may have a price of `0` (such as a free gift), repeated SKUs remain separate lines, and input line order is preserved. Both `orderId` and `customerId` must be validated by the adapter before calling the function.

### 4.1. Defining the Contract Before Writing the Algorithm

```ts
type OrderItem = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderInput = Readonly<{
  orderId: string;
  customerId: string;
  items: readonly OrderItem[];
}>;

type CatalogSnapshot = Readonly<{
  version: string;
  prices: ReadonlyMap<string, number>; // integer VND unit price
}>;

type InvoiceLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;

type InvoiceDraft = Readonly<{
  orderId: string;
  customerId: string;
  catalogVersion: string;
  lines: readonly InvoiceLine[];
  totalVnd: number;
}>;

type PricingError = Readonly<{
  code:
    | "EMPTY_ITEMS"
    | "INVALID_QUANTITY"
    | "UNKNOWN_SKU"
    | "INVALID_PRICE"
    | "AMOUNT_OVERFLOW";
  sku?: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: PricingError }>;
```

`readonly` and `ReadonlyMap` express the intent of **no mutation across the interface** at the TypeScript level. They do not automatically freeze every object at runtime. The adapter must build an independent price snapshot, ensuring no other actor mutates it mid-calculation (for instance, by not sharing a mutable `Map` reference).

### 4.2. Implementing an Independently Testable Transformation

```ts
function priceOrder(
  order: OrderInput,
  catalog: CatalogSnapshot
): Result<InvoiceDraft> {
  if (order.items.length === 0) {
    return { ok: false, error: { code: "EMPTY_ITEMS" } };
  }

  const lines: InvoiceLine[] = [];
  let totalVnd = 0;

  for (const item of order.items) {
    if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
      return {
        ok: false,
        error: { code: "INVALID_QUANTITY", sku: item.sku },
      };
    }

    const unitPriceVnd = catalog.prices.get(item.sku);
    if (unitPriceVnd === undefined) {
      return {
        ok: false,
        error: { code: "UNKNOWN_SKU", sku: item.sku },
      };
    }
    if (!Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return {
        ok: false,
        error: { code: "INVALID_PRICE", sku: item.sku },
      };
    }

    const amountVnd = item.quantity * unitPriceVnd;
    if (
      !Number.isSafeInteger(amountVnd) ||
      !Number.isSafeInteger(totalVnd + amountVnd)
    ) {
      return {
        ok: false,
        error: { code: "AMOUNT_OVERFLOW", sku: item.sku },
      };
    }

    lines.push({
      sku: item.sku,
      quantity: item.quantity,
      unitPriceVnd,
      amountVnd,
    });
    totalVnd += amountVnd;
  }

  return {
    ok: true,
    value: {
      orderId: order.orderId,
      customerId: order.customerId,
      catalogVersion: catalog.version,
      lines,
      totalVnd,
    },
  };
}
```

The function uses `lines` and `totalVnd` as **local variables** to construct the result. This is tightly scoped mutable state that never escapes and creates no side effects. Demanding zero variable assignments at all often makes code harder to read; the goal is avoiding shared state that is hard to trace.

Usage example:

```ts
const catalog: CatalogSnapshot = {
  version: "price-list-v3",
  prices: new Map([
    ["A", 15_000],
    ["B", 40_000],
  ]),
};

const result = priceOrder(
  {
    orderId: "O-17",
    customerId: "C-5",
    items: [
      { sku: "A", quantity: 2 },
      { sku: "B", quantity: 1 },
    ],
  },
  catalog
);

if (result.ok) {
  console.log(result.value.totalVnd); // 70000
  console.log(result.value.catalogVersion); // "price-list-v3"
}
```

Each line records unit price and line amount, so the output can be audited even if the live price list changes later. The function handles amounts within `Number.isSafeInteger`; if a system needs amounts larger than JavaScript's safe integer limit, change types and arithmetic rules consistently (such as `bigint` in the calculation layer and serialization conventions at boundaries). If adding taxes, discounts, or currency conversion, the contract must specify application order and rounding rules **before** writing the transformation.

### 4.3. Placing I/O in the Orchestration Layer

The TypeScript pseudocode below shows where components connect; `parseOrderRequest`, `catalogRepository`, `invoiceRepository`, and response helpers are application ports/adapters, outside `priceOrder`:

```ts
async function submitOrder(rawBody: unknown, deps: Dependencies) {
  const parsed = parseOrderRequest(rawBody); // validate external data
  if (!parsed.ok) return badRequest(parsed.error);

  const snapshot = await deps.catalogRepository.loadSnapshot(); // I/O
  const priced = priceOrder(parsed.value, snapshot); // data transformation
  if (!priced.ok) return pricingFailure(priced.error);

  await deps.invoiceRepository.save(priced.value); // I/O
  return created(priced.value);
}
```

The orchestrator must separately handle infrastructure errors (failing to load the catalog, failing to save the invoice), authentication/authorization, and atomicity or idempotency on save. If inventory, prices, and orders must be consistent within one transaction, passing a snapshot into the calculation function is **not enough**: appropriate version checking, locking, or transaction protocols are needed in storage. The transformation module is responsible for computing accurately **over the snapshot it received**, not guaranteeing that snapshot remains valid at write time.

## 5. Dividing Modules by Responsibility and Change Drivers

There is no rule requiring every function to be split into its own module. Group transformations that share the same concepts, contracts, and reasons to change; separate infrastructure interaction ports so API, database, or calculation-algorithm edits do not cascade into one another.

| Component | Responsible for | Should not take on |
| --- | --- | --- |
| `order-contracts` | Domain types, field meanings, invariants, error codes | Making HTTP calls, reading databases |
| `order-pricing` | `priceOrder` and pricing-related transformations | Connection config, sending emails, saving invoices |
| `order-input-adapter` | Decoding, validating untrusted data, mapping to `OrderInput` | Line-amount calculation rules |
| `catalog-repository` | Creating versioned price snapshots, managing data lifecycle | Editing invoice totals |
| `submit-order` | Step ordering, transactions, infrastructure errors, responses | Multiplying quantity by unit price directly inside controller |

Two modules communicate through data and results with clear meanings. For instance, `order-pricing` can be invoked from HTTP, batch jobs, or audit tools without starting a web server. Storage can switch from SQL to another engine without forcing the pricing algorithm to understand table queries.

To pick good boundaries, ask:

1. **Can inputs and outputs be described independently?** If you have to read dozens of globals to know what a function needs, the contract is incomplete.
2. **What causes this component to change?** Pricing-policy updates should stay localized in pricing; HTTP schema changes should mainly affect adapters.
3. **Who owns each error?** Expected errors belong to the transformation contract; network or transaction errors belong to the corresponding interaction layer.
4. **Is a new abstraction layer truly needed?** A small pipeline might need only a few functions in one file. Adding interfaces, factories, and forwarding layers before they are needed only adds code-reading overhead.

## 6. Designing Tests from the Contract

Test cases should come from invariants and data boundaries, not merely from every `if` branch in the implementation.

| Case | Expected outcome |
| --- | --- |
| `A × 2` at `15,000 VND`, `B × 1` at `40,000 VND` | `ok`, two lines in order, `totalVnd = 70,000`, matching catalog version |
| No line items | `EMPTY_ITEMS` |
| Quantity `0`, negative, fractional, or exceeding safe integer | `INVALID_QUANTITY` |
| SKU missing from snapshot | `UNKNOWN_SKU`, never silently defaulting price to `0` |
| Negative, fractional, `NaN`, or overflowing price | `INVALID_PRICE` |
| Product `quantity × unitPriceVnd` or running total exceeds safe integer | `AMOUNT_OVERFLOW` |
| Calling twice with identical order and unmutated snapshot | Equivalent outputs; inputs unmutated |

Beyond those examples, you can test properties: when successful, `totalVnd === sum(lines.map(line => line.amountVnd))`, total is non-negative, every `amountVnd === quantity * unitPriceVnd`, line count is unchanged, and SKU order is preserved. Because `priceOrder` performs no I/O, these tests run directly on small test-constructed inputs. Separate integration tests verify adapters, catalog snapshots, and storage transactions.

## 7. Relationship to Batch Processing, Memory Layout, and Performance

Splitting by data and transformations opens optimization opportunities **when backed by measurements**. If we need to price one million order lines, we can group them into a batch, avoid per-line catalog queries, and measure allocation, memory traversal, or cache access costs. An *array of structures* (array of records) naturally represents individual invoice lines; if an algorithm mainly scans `quantity` and `unitPriceVnd` columns, a *structure of arrays* (each field as a contiguous array) can sometimes improve locality and vectorization/SIMD potential.

However, **a business contract is not the same as physical data layout**. You can keep the `OrderInput → InvoiceDraft` API while selecting columnar buffers for an internal calculation step when measurements show a gain. Applying ECS, SIMD, or columnar layouts does not automatically make a module more correct; those changes can increase data-conversion cost and complexity, especially for small record counts. Prove correctness first, then measure real workloads, latency, and memory before deciding.

## 8. Common Pitfalls

- **Adding types without documenting invariants:** `number` does not express positive integer quantities, currencies, or arithmetic bounds. State contracts in prose, and validate at boundaries and inside transformations where appropriate.
- **Hiding I/O inside a function named `calculate`:** outputs vary with time or external systems absent from the signature. Turn needed data into input parameters.
- **Passing a shared object and mutating it across steps:** hard to tell which step modified a value. Prefer producing new outputs; confine local mutations and use structures with clear ownership.
- **Confusing `readonly` with runtime immutability:** shared snapshots can still be mutated elsewhere. Define ownership and snapshot creation in adapters.
- **Caring only about calculation and ignoring write consistency:** an accurate result on a stale snapshot can still conflict with current stock or prices. Design version checks/transactions in the orchestration and storage layers.
- **Over-splitting modules or premature optimization:** dozens of thin layers and specialized data layouts can be harder to understand than a short pipeline. Pick boundaries by responsibility, and measure before optimizing.

## 9. Applied Exercise

A shipping fee service receives a delivery address, package weight, and a zone-based rate table. Sketch the contract for `calculateShippingFee(request, rateSnapshot)` including: weight units, how zones are resolved, rate-table version, rounding rules, invalid address/zone errors, and the calculated fee result. Next, separate which steps only transform data and which must call a routing service or persist the order. If the system processes 100,000 packages per batch, name **one measurement** to collect before switching to batch processing or columnar layout.

**Key takeaway:** an understandable module tells you what it receives, what it guarantees, and what it returns. When transformations stand apart from I/O, rules can be verified with concrete data, reused across multiple flows, and deliberately evaluated for where performance optimization is worthwhile.
