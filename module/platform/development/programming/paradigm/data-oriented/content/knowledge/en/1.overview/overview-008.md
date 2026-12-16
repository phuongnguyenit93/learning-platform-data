# End-to-End Example: From a Single Order Record to Multi-Order Processing

## Goal and Scenario

We are building a feature to track the **total value of paid orders** for a store. Initially, the system only needs to calculate the amount for a single order; later, it must process tens of thousands or millions of orders, aggregate totals per customer, and consider performance.

This example bridges both perspectives of **Data Oriented Programming**:

- **Designing around data:** defining clear data contracts, keeping data separated from processing functions, limiting externally observable state mutation, and structuring transformations step by step.
- **Designing around data access patterns:** at large scale, inspecting which fields the program reads, in what order, and how they are arranged in memory—and from there evaluating memory locality, batch processing, ECS, or SIMD where appropriate.

We will progress from **one record → one calculation function → a collection of records → aggregation → columnar representation**. The same dataset is used throughout the lesson so results can be cross-checked.

> **Business conventions in this lesson:** `status = "paid"` means the order is included in the report; `pending` and `cancelled` are excluded. Order value equals quantity times unit price minus discount. Taxes, shipping fees, refunds, revenue recognition timing, and multi-line orders are omitted. These are illustrative conventions, not accounting rules for immediate production use.

## 1. Starting with a Single Order Record

An order can be represented as plain data without requiring an object that holds both data and processing methods:

```json
{
  "id": "O-101",
  "customerId": "C-01",
  "quantity": 2,
  "unitPriceVnd": 150000,
  "discountVnd": 20000,
  "status": "paid"
}
```

The key fields form a **data contract**:

| Field | Meaning | Constraints |
|---|---|---|
| `id` | Order ID | Non-empty string, unique within the order source |
| `customerId` | Customer ID | Non-empty string |
| `quantity` | Quantity of a single product type in this example | Positive integer |
| `unitPriceVnd` | Unit price, in Vietnamese dong | Non-negative integer |
| `discountVnd` | Total discount on the order | Integer from 0 up to the pre-discount value |
| `status` | Status at the time of reading | `pending`, `paid`, or `cancelled` |

Naming fields `unitPriceVnd` and `discountVnd` helps avoid unit confusion. Using integer dong instead of floating-point decimals makes the example easier to control; when calculating in JavaScript, you must still check safe integer bounds.

In TypeScript, define the **data shape** and write the calculation as a separate function:

```ts
type OrderStatus = "pending" | "paid" | "cancelled";

type Order = Readonly<{
  id: string;
  customerId: string;
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
  status: OrderStatus;
}>;

function netAmountVnd(order: Order): number {
  return order.quantity * order.unitPriceVnd - order.discountVnd;
}

const firstOrder: Order = {
  id: "O-101",
  customerId: "C-01",
  quantity: 2,
  unitPriceVnd: 150000,
  discountVnd: 20000,
  status: "paid",
};

console.log(netAmountVnd(firstOrder)); // 280000
```

`netAmountVnd` simply takes data and returns an amount. It makes no database calls, writes no logs, does not mutate `order`, and relies on no global state variables. Given the same input, it always returns the same result: `2 × 150000 − 20000 = 280000`.

`Readonly` helps the TypeScript compiler catch field reassignments in source code; by itself, it **does not lock objects at runtime**. The contract not to mutate inputs must be upheld at function boundaries, and copies or object-freezing mechanisms can be used when runtime protection is genuinely required.

## 2. Validating Data at the System Boundary

Data from an API, JSON file, or queue usually enters an application typed as `unknown`. TypeScript type declarations do not turn external data into valid data. Before running calculations, validate and normalize:

```ts
function isNonNegativeSafeInteger(value: unknown): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0
  );
}

function parseOrder(raw: unknown): Order {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Đơn hàng phải là một đối tượng");
  }

  const o = raw as Record<string, unknown>;

  if (
    typeof o.id !== "string" || o.id.trim() === "" ||
    typeof o.customerId !== "string" || o.customerId.trim() === "" ||
    !isNonNegativeSafeInteger(o.quantity) || o.quantity === 0 ||
    !isNonNegativeSafeInteger(o.unitPriceVnd) ||
    !isNonNegativeSafeInteger(o.discountVnd) ||
    (o.status !== "pending" &&
      o.status !== "paid" &&
      o.status !== "cancelled")
  ) {
    throw new Error("Các trường của đơn hàng không hợp lệ");
  }

  const grossVnd = o.quantity * o.unitPriceVnd;
  if (!Number.isSafeInteger(grossVnd) || o.discountVnd > grossVnd) {
    throw new Error("Số tiền của đơn hàng không hợp lệ");
  }

  return {
    id: o.id.trim(),
    customerId: o.customerId.trim(),
    quantity: o.quantity,
    unitPriceVnd: o.unitPriceVnd,
    discountVnd: o.discountVnd,
    status: o.status,
  };
}
```

After this step, calculations operate exclusively on validated `Order` values. If `id` must be unique, uniqueness must be checked at the **order collection** or storage level; validating a single record in isolation cannot prove uniqueness.

An easy-to-follow pipeline is:

```text
JSON/API → validate & normalize → Order[] → calculation functions → report result
```

Separating I/O boundaries from processing enables testing calculations with in-memory data without spinning up an API or database.

## 3. From One Order to Multiple Orders

Suppose the system receives the five orders below, all conforming to the defined contract:

```ts
const orders: readonly Order[] = [
  firstOrder,
  {
    id: "O-102", customerId: "C-02", quantity: 1,
    unitPriceVnd: 300000, discountVnd: 0, status: "pending",
  },
  {
    id: "O-103", customerId: "C-02", quantity: 3,
    unitPriceVnd: 100000, discountVnd: 50000, status: "paid",
  },
  {
    id: "O-104", customerId: "C-01", quantity: 1,
    unitPriceVnd: 120000, discountVnd: 0, status: "cancelled",
  },
  {
    id: "O-105", customerId: "C-01", quantity: 1,
    unitPriceVnd: 100000, discountVnd: 0, status: "paid",
  },
];
```

| Order ID | Customer | Status | Order Value Calculation (VND) | Included in Report? |
|---|---|---|---:|---|
| O-101 | C-01 | paid | 2 × 150,000 − 20,000 = **280,000** | Yes |
| O-102 | C-02 | pending | 1 × 300,000 = 300,000 | No |
| O-103 | C-02 | paid | 3 × 100,000 − 50,000 = **250,000** | Yes |
| O-104 | C-01 | cancelled | 1 × 120,000 = 120,000 | No |
| O-105 | C-01 | paid | 1 × 100,000 = **100,000** | Yes |

New requirement: count `paid` orders, sum total revenue, and aggregate totals by `customerId`. We still reuse `netAmountVnd` rather than embedding reporting logic inside each `Order` object.

```ts
type PaidSummary = Readonly<{
  paidOrderCount: number;
  revenueVnd: number;
  revenueByCustomerVnd: Readonly<Record<string, number>>;
}>;

function summarizePaid(orders: readonly Order[]): PaidSummary {
  const totalsByCustomer = new Map<string, number>();
  let paidOrderCount = 0;
  let revenueVnd = 0;

  for (const order of orders) {
    if (order.status !== "paid") continue;

    const amountVnd = netAmountVnd(order);
    paidOrderCount += 1;
    revenueVnd += amountVnd;
    totalsByCustomer.set(
      order.customerId,
      (totalsByCustomer.get(order.customerId) ?? 0) + amountVnd
    );
  }

  return {
    paidOrderCount,
    revenueVnd,
    revenueByCustomerVnd: Object.fromEntries(totalsByCustomer),
  };
}

console.log(summarizePaid(orders));
/*
{
  paidOrderCount: 3,
  revenueVnd: 630000,
  revenueByCustomerVnd: { "C-01": 380000, "C-02": 250000 }
}
*/
```

The loop uses **local** variables and a local `Map` to accumulate efficiently. It does not mutate the `orders` array or any order object owned by the caller. This distinction matters: reducing mutable state does not mean forbidding all local variables; what needs control is **shared mutable state and observable side effects**.

With `n` orders and `k` distinct customers, this aggregation takes **O(n)** expected time and **O(k)** extra memory for the per-customer map (assuming constant average-case `Map` operations). The function builds a new result on each call, so re-invoking it with valid inputs is unaffected by previous runs.

### Trying a State Change Without Mutating Old Data

Suppose we receive verified payment confirmation for order `O-102`. We can create a new record and a new list:

```ts
const paidSecondOrder: Order = {
  ...orders[1]!,
  status: "paid",
};

const updatedOrders: readonly Order[] = orders.map((order) =>
  order.id === paidSecondOrder.id ? paidSecondOrder : order
);

console.log(summarizePaid(orders).revenueVnd);        // 630000
console.log(summarizePaid(updatedOrders).revenueVnd); // 930000
```

The difference is `300000` dong, matching the newly paid order's value. Because the original array is untouched, it can be used for before/after comparisons, testing, or event logging in a separate layer. In a real system, payment verification must happen in the integration layer before constructing the new status record.

## 4. As Order Volume Grows: Observing How the Program Reads Data

The `Order[]` array above is an **Array of Structures (AoS)** representation: each element holds all fields of a single order. It is very convenient for APIs, detail views, single-order validation, and operations requiring many fields of the same record.

However, the **total paid order value** computation actually reads only four fields: `status`, `quantity`, `unitPriceVnd`, and `discountVnd`. When scanning millions of orders, string fields like `id` and `customerId` play no role in computing the sum. One option is laying out data as **Structure of Arrays (SoA)**: each scanned field resides in a contiguous column.

| Aspect | AoS: Array of `Order`s | SoA: Columnar Arrays |
|---|---|---|
| Logical layout | `[{id, quantity, price, ...}, ...]` | `{quantity: [...], price: [...], ...}` |
| Strengths | Reading/editing a full record, per-order business logic | Scanning the same fields across very many orders |
| Costs to watch | Accessing many objects, unused fields remain in the model | Must keep columns aligned, conversion overhead, updating one row is more complex |
| Consider when | Moderate volume or prioritizing code clarity | Profiling confirms data scanning is a major bottleneck |

Below are the **exact same five orders** projected into the four columns required for revenue summation. Index `i` across every column must refer to the same order:

```ts
type OrderColumns = Readonly<{
  quantity: Uint32Array;
  unitPriceVnd: Float64Array;
  discountVnd: Float64Array;
  isPaid: Uint8Array; // 1 = paid; 0 = not paid
}>;

const columns: OrderColumns = {
  quantity: new Uint32Array([2, 1, 3, 1, 1]),
  unitPriceVnd: new Float64Array([150000, 300000, 100000, 120000, 100000]),
  discountVnd: new Float64Array([20000, 0, 50000, 0, 0]),
  isPaid: new Uint8Array([1, 0, 1, 0, 1]),
};

function sumPaidRevenueColumns(data: OrderColumns): number {
  const n = data.quantity.length;
  if (
    data.unitPriceVnd.length !== n ||
    data.discountVnd.length !== n ||
    data.isPaid.length !== n
  ) {
    throw new Error("Các cột đơn hàng phải có cùng số phần tử");
  }

  let totalVnd = 0;
  for (let i = 0; i < n; i++) {
    if (data.isPaid[i] !== 1) continue;
    totalVnd +=
      data.quantity[i]! * data.unitPriceVnd[i]! - data.discountVnd[i]!;
  }
  return totalVnd;
}

console.log(sumPaidRevenueColumns(columns)); // 630000
```

`TypedArray` instances store numeric values in contiguous memory regions, giving sequential access strong locality and reducing overhead associated with many JavaScript objects in certain workloads. `Float64Array` is used for prices to avoid the 32-bit integer range limit of `Int32Array`; monetary totals must still remain within `Number.isSafeInteger`.

At this stage we **only compute the grand total**, because `customerId` has not been included in columnar form. To aggregate per customer, you would need an additional customer ID column or dictionary-encoded integer IDs; never assume a four-column projection can answer every report. Moreover, `Readonly` on `OrderColumns` does not make `TypedArray` elements immutable: code holding a reference can still mutate them. When sharing buffers, define clear ownership or create copies.

### Why Can Memory Locality Matter?

Processors typically load data from memory in blocks (cache lines). If a loop repeatedly reads elements of the same numeric array, subsequent accesses have a chance to hit data already loaded in cache. By contrast, an array of JavaScript objects may involve following pointers to scattered memory locations; the real impact depends on the runtime and how objects are physically stored.

SoA is often worth trying for workloads repeatedly scanning a small subset of fields, yet it is **not inherently faster**. Conversion cost from JSON/AoS to SoA, scan count, conditional branches, extra memory, JIT behavior, and actual data structures all affect the outcome.

## 5. Where Do Batch Processing, SIMD, and ECS Fit?

**Batch processing** groups multiple orders to run through a unified pipeline: validate → filter `paid` orders → compute value → aggregate. When reading from storage, you can split data into memory-sized batches, accumulate totals, and return the final result. Be careful to preserve calculation semantics, prevent double counting if a batch retries, and respect source consistency requirements.

**SIMD (Single Instruction, Multiple Data)** is the ability to perform the same operation across multiple data elements using vector lanes. Uniform numeric columns are generally friendlier to vectorization than object graphs with complex branching. However, the TypeScript `TypedArray` snippet above **does not guarantee** the compiler or JavaScript engine will emit SIMD instructions. Confirming speedups requires appropriate tools/runtimes and measurements in the target environment.

**ECS (Entity–Component–System)** is commonly useful in games or simulations with many entities sharing data components. You can picture `orderId` as an entity ID, while status/price/quantity are components read by an aggregation system. This ordering problem does not require an ECS architecture; the useful idea is **organizing data according to processing needs**, rather than attaching every behavior to each object by default.

Those three techniques focus on performance, whereas data contracts, standalone functions, and explicit transformation flows directly serve understandability, testability, and maintainability. A program can apply data-oriented thinking effectively without needing to adopt SoA, SIMD, or ECS yet.

## 6. Verifying Correctness Before Optimizing

The following inputs belong in automated tests:

| Test Case | Expected Outcome |
|---|---|
| Sample list of five orders | Three `paid` orders; total `630000` VND |
| Per-customer totals on sample data | `C-01 = 380000`; `C-02 = 250000` VND |
| Empty list or no `paid` orders | Order count 0, total 0, empty per-customer map |
| `discountVnd > quantity × unitPriceVnd` | Rejected at validation boundary |
| Negative quantity, non-integer money, unknown status | Rejected at validation boundary |
| AoS and SoA representing the same dataset | Must both return `630000` VND |
| Changing status in a copied order | New result updates accurately; original list stays unchanged |

To evaluate performance, generate **validated** data with status distributions, customer counts, and sizes close to production needs; measure time after JIT warm-up, run multiple iterations, and observe memory usage. If data starts in AoS form, include **conversion cost to SoA** when comparing total time. Keep an optimization only when the improvement is meaningful and code remains verified against the exact same expected results.

Two notes when expanding to production:

- **Monetary precision:** both single-order values and multi-order totals must fit within JavaScript's safe integer range. For large sums or complex rounding rules, choose suitable integer/decimal types—potentially `BigInt` under a unified contract; never mix `BigInt` and `number` carelessly.
- **Business semantics:** refunds, taxes, fees, multiple line items, exchange rates, status changes over time, and revenue recognition require dedicated rules. Never use `status === "paid"` directly to produce official financial statements.

## 7. Self-Practice

1. Add a paid order `O-106` for `C-02` with quantity 2, unit price 80000 VND, discount 10000 VND. Predict the new total, then verify with `summarizePaid` (**check answer:** new total `780000` VND; `C-02 = 400000` VND).
2. Write a function returning only `paidOrderCount` from `readonly Order[]`. Compare readability between `filter` and a single loop. For large datasets, measure instead of assuming which is faster.
3. Write a function converting `Order[]` to `OrderColumns` and verifying all columns have the same length. Use generated data to compare AoS and SoA results across thousands of orders.
4. If a new report requires totals by `customerId`, identify what extra column is needed and how customer strings can be encoded so indices stay aligned.

## Key Takeaways

From a single order record to millions of orders, the consistent line of thinking is: **define the data contract → validate inputs → write standalone operations → aggregate over collections → measure access patterns before changing storage layout**. Clean data and testable functions are the foundation; columnar layout, locality, batching, SIMD, and ECS are conditional options when real performance requirements arise.
