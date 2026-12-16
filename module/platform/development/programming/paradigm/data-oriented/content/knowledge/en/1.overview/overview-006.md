# Relationship with Functional Programming, Object-Oriented Programming, and the Relational Model

In **Data Oriented Programming (DOP)**, we start from the question: *What shape does the data have, what constraints apply, what transformations does it go through, and how frequently is it accessed?* This framing shares much common ground with functional programming (FP), object-oriented programming (OOP), and the relational data model. However, each approach focuses on a different dimension; they can be combined within the same system.

> **Terminology distinction:** In this document, *data-oriented programming* emphasizes explicit data representation, clear data contracts, and separating processing logic from data storage structures. *Data-oriented design* additionally emphasizes how data is laid out, accessed, and processed in memory to optimize performance. The two viewpoints are closely related but not synonymous; DOP does not force every program to use ECS, SIMD, or low-level memory optimization.

## 1. A Shared Problem for Comparison

Suppose an order contains line items with a product code (`sku`), quantity (`quantity`), and unit price in Vietnamese dong (`unitPriceDong`). The pre-discount total amount is computed by:

\[
\text{totalDong} = \sum_{i=1}^{n} \text{quantity}_i \times \text{unitPriceDong}_i
\]

For example, order `OD-42` has two lines:

```json
{
  "orderId": "OD-42",
  "lines": [
    { "sku": "BOOK-1", "quantity": 2, "unitPriceDong": 150000 },
    { "sku": "PEN-2", "quantity": 3, "unitPriceDong": 20000 }
  ]
}
```

The result is `2 × 150,000 + 3 × 20,000 = 360,000 dong`. This simple calculation suffices to show how different paradigms organize code. In a production system, you must verify `quantity` is a positive integer, `unitPriceDong` is a non-negative integer, currency units are consistent, and the total stays within the safe numeric range of the chosen type.

## 2. DOP Meets Functional Programming: Explicit Data and Transformations

Functional programming typically favors **pure functions** (same input yields same output, no observable side effects), **immutable values**, and **function composition**. DOP shares the same benefits when modeling data as easy-to-pass, easy-to-verify values and placing logic in standalone functions.

TypeScript example:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceDong: number;
}>;

type OrderData = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

function totalDong(order: OrderData): number {
  return order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceDong,
    0
  );
}

const order: OrderData = {
  orderId: "OD-42",
  lines: [
    { sku: "BOOK-1", quantity: 2, unitPriceDong: 150000 },
    { sku: "PEN-2", quantity: 3, unitPriceDong: 20000 }
  ]
};

console.log(totalDong(order)); // 360000
```

In this snippet:

- **DOP mindset:** `OrderData` is explicitly structured data; `totalDong` is an independent operation without needing an object carrying behavior. The input/output contract can be shared across multiple processing steps.
- **FP mindset:** `totalDong` is a pure function; `reduce` expresses aggregation over values; `readonly` signals intent to avoid mutating data during calculation.
- **Boundary to remember:** TypeScript's `Readonly` checks at compile time; it does not validate JSON at runtime and does not freeze objects in memory. Data arriving via HTTP, queues, or databases still requires validation at system boundaries.

**Key difference:** FP places strong emphasis on purity and immutability; DOP asks broader questions about *data shape, data flow, and efficient processing*. A DOP program can use pure functions in business logic while deliberately writing into a managed buffer inside a loop over millions of elements to reduce allocations. Controlled mutation does not automatically stop a program from being DOP.

Combining DOP with FP is especially valuable for filtering, mapping, aggregation, business rule checks, and unit testing: pass a concrete input value into a function and assert against the expected output value.

## 3. DOP and Object-Oriented Programming: Boundary Between Data and Behavior

In OOP, state and behavior are typically **encapsulated within the same object**. The same problem can be written as follows:

```ts
class LineItem {
  constructor(
    readonly sku: string,
    readonly quantity: number,
    readonly unitPriceDong: number
  ) {}

  subtotalDong(): number {
    return this.quantity * this.unitPriceDong;
  }
}

class Order {
  constructor(private readonly items: readonly LineItem[]) {}

  totalDong(): number {
    return this.items.reduce(
      (sum, item) => sum + item.subtotalDong(),
      0
    );
  }
}

const oopOrder = new Order([
  new LineItem("BOOK-1", 2, 150000),
  new LineItem("PEN-2", 3, 20000)
]);

console.log(oopOrder.totalDong()); // 360000
```

Here, calling `oopOrder.totalDong()` asks the object to perform its own behavior. In the DOP/FP example, we call `totalDong(order)` on an explicit data structure. Both can be accurate, testable, and preserve immutability if designed carefully.

### When Is OOP's Organization Advantageous?

- An object represents an **entity with a clear identity and lifecycle**, such as an order moving through states "created → paid → shipped."
- Operations must enforce **domain invariants**: preventing shipping confirmation before payment, preventing adding line items to a locked order.
- Encapsulation hides implementation details and provides a stable operational interface to other components.

### When Is DOP's Organization Advantageous?

- Data needs to be easily serialized, stored, sent over APIs, logged, or passed between processes.
- Multiple operations scan a large set of records; separating functions from individual objects helps organize processing into batch passes.
- The system needs multiple views or operations over the same data, such as validation, summation, statistics, and report export.

**DOP should not be understood as rejecting OOP.** An `OrderService` class can coordinate transactions and order lifecycles while internal calculation functions accept simple data structures. Conversely, not every OOP object wastes memory or performs poorly; cost depends on actual structure and access patterns. Design differences typically lie in **where responsibilities live**: in object methods, in data-transformation functions, or in a combination of both.

## 4. DOP and the Relational Model: Structure, Constraints, and Queries

The relational model organizes data into **relations** with attributes and constraints, while providing operations such as selection, projection, join, and aggregation. Conceptually, the relational model describes *what the data is and what conditions query results must satisfy*, without forcing programmers to specify row-by-row memory iteration steps.

We can store order lines in a relational database as follows (illustrative SQL; exact syntax varies by RDBMS):

```sql
CREATE TABLE order_lines (
    order_id       VARCHAR(32) NOT NULL,
    sku            VARCHAR(64) NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_dong BIGINT NOT NULL CHECK (unit_price_dong >= 0),
    PRIMARY KEY (order_id, sku)
);

SELECT order_id,
       SUM(quantity * unit_price_dong) AS total_dong
FROM order_lines
WHERE order_id = 'OD-42'
GROUP BY order_id;
```

With the two sample rows, the query returns a total of `360000`. The primary key `(order_id, sku)` assumes a product code appears at most once per order; if one product can appear on multiple lines with different prices/promotions, a different key model such as `line_id` is needed.

There are noteworthy similarities:

- **Data contracts:** SQL column types, keys, and constraints correspond to DOP's formatting, validity, and consistency requirements. TypeScript types check only at compile time; `CHECK`, `NOT NULL`, and keys are enforced by the database on write.
- **Set-based processing:** `SUM`, `GROUP BY`, `WHERE`, and `JOIN` express operations over whole sets of records instead of issuing separate requests per row. This aligns with DOP's batch-processing mindset.
- **Separating data and operations:** SQL queries operate on relations; data rows do not need a `totalDong()` method attached to each record.

However, **the relational model is not synonymous with DOP memory layout**. Relations are a logical model; the database engine chooses execution plans, indexes, and physical storage. An SQL table is not automatically a contiguous array in RAM. Similarly, a database *column store* and an application-level *Structure of Arrays* (SoA) both favor columnar access, yet differ in scope, execution engine, and design goals.

Practical SQL also uses **multiset (bag) semantics** in many queries: duplicate rows can appear unless `DISTINCT` is specified. This detail distinguishes practical SQL from the pure set-based relational model when analyzing aggregation and join results.

## 5. From Data Representation to Memory Layout: AoS, SoA, ECS, and SIMD

In earlier sections, a list of record objects/line items suited business logic and API exchange. When summing very large record counts, DOP pairs with data-oriented design thinking to inspect **which columns are actually read** and **how the processor accesses them**.

Suppose a summation loop needs only `quantity` and `unitPriceDong`, not `sku`:

```text
Array of Structures (AoS) — convenient for per-row operations:
[
  { sku: "BOOK-1", quantity: 2, unitPriceDong: 150000 },
  { sku: "PEN-2",  quantity: 3, unitPriceDong: 20000  }
]

Structure of Arrays (SoA) — convenient for scanning needed attributes:
quantities:     [2, 3]
unitPricesDong: [150000, 20000]
```

A minimal SoA representation can use dedicated numeric arrays:

```ts
type OrderColumns = Readonly<{
  quantities: Int32Array;
  unitPricesDong: Float64Array;
}>;

function totalColumnarDong(columns: OrderColumns): number {
  const { quantities, unitPricesDong } = columns;
  if (quantities.length !== unitPricesDong.length) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  let sum = 0;
  for (let i = 0; i < quantities.length; i++) {
    sum += quantities[i] * unitPricesDong[i];
  }
  return sum;
}

const columns: OrderColumns = {
  quantities: new Int32Array([2, 3]),
  unitPricesDong: new Float64Array([150000, 20000])
};

console.log(totalColumnarDong(columns)); // 360000
```

Both arrays must stay aligned by **the exact same row index**; the data source must validate positive quantities, non-negative integer prices, and results within safe numeric bounds. `Float64Array` does not enforce integer elements on its own. The example favors simplicity; for very large monetary values or strict accounting requirements, choose appropriate integer/decimal types and rounding rules right in the data contract.

SoA can improve **memory locality** and avoid loading unused fields. Sequential batch scans can also create favorable conditions for compilers to emit **SIMD** (one instruction operating on multiple elements), depending on the language, compiler, CPU, and operations. Do not assume switching from AoS to SoA will always be faster: conversion carries overhead, per-record access can be simpler with AoS, and effectiveness must be measured via benchmarks on realistic loads.

**Entity Component System (ECS)** in games or simulations illustrates a similar idea: an entity is identified by `entityId`, data is split into components like `Position` or `Velocity`, and a *system* updates entities matching its criteria. Separating component data and processing systems resembles DOP/FP; if components are stored contiguously by access pattern, ECS also exploits locality. Despite joining data by `entityId`, ECS is neither the relational model nor an SQL engine.

## 6. Combining Perspectives in a Single Architecture

An ordering application can use all four ideas together:

```mermaid
flowchart LR
    DB[(Relational Table)] -->|Read line items| V[Validate Data Contract]
    V --> D[Well-Structured OrderData]
    D --> F[Pure Business Functions]
    D --> C[Convert to SoA Columns When Needed]
    C --> B[Batch Processing]
    F --> R[Result / API]
    B --> R
    DB -->|SUM / GROUP BY Directly in DB| R
    O[Order Lifecycle Coordinator Object] --> V
    O --> R
```

The flows in this diagram represent **selectable options**: if the database already computes the sum accurately via `SUM`, there is no need to load every row into the application just to add them up; if business rules need line-by-line processing, a pure function taking `OrderData` fits well; only when computation over large sets becomes a performance hot spot should you consider converting to SoA/batch processing.

Responsibilities can be assigned by boundary:

1. **Relational database:** manages durable data, keys, transactions, and appropriate queries/aggregations.
2. **Adapter and validation layer:** converts external data into verified `OrderData` structures; avoids assuming JSON is valid merely from static type declarations.
3. **DOP/FP business functions:** compute and transform data explicitly, easy to test, minimally coupled to frameworks or storage.
4. **OOP coordination objects (if needed):** orchestrate state, permissions, transactions, and lifecycle rules.
5. **High-performance path (when backed by evidence):** organize data for scanning, process in batches, consider SIMD, and measure before/after optimizing.

## 7. Comparison Table for Choosing a Design

| Perspective | Functional Programming (FP) | Object-Oriented (OOP) | Relational Model | Data Oriented Programming (DOP) |
|---|---|---|---|---|
| Core question | How are transformations and side effects controlled? | Which object owns state and behavior? | How are data, constraints, and queries described? | What are data shapes, flows, and operations? |
| Common units | Functions, immutable values | Objects, methods | Relations, attributes, queries | Records, columns, data batches, handler functions/systems |
| State | Favors immutability, isolates side effects | Encapsulates and protects state | Controlled via constraints, transactions | Makes where data changes explicit; allows controlled local mutation |
| Typical strengths | Easy to test and compose transformations | Expresses object identity, lifecycle, and invariants | Data integrity, set-based queries, durability | Clear data flow; conducive to batching and access optimization |
| Considerations | Copying data can be costly without suitable structures | Complex object graphs can hinder large scans | Every query has cost; depends on execution plan and I/O | Must manage data contracts, column alignment, and mutation boundaries carefully |

This table describes **tendencies**, not mutually exclusive rules. OOP can still use pure functions; FP still needs data and I/O; SQL queries can be used inside an OOP app; DOP can build on all three styles of organization.

## 8. Common Confusions

- **"DOP = FP."** Not quite. Both favor explicit data and separated processing, but FP emphasizes purity and immutability while DOP also concerns itself with structure and data-access costs.
- **"DOP opposes OOP."** Not necessarily. Classes can manage lifecycles/transactions while DOP functions process data; the choice depends on the specific task.
- **"An SQL table is an SoA array."** Wrong abstraction layer. SQL describes logical relations and queries; SoA describes how memory buffers are arranged in an algorithm.
- **"Using ECS or SIMD automatically makes a program fast."** Performance depends on data, access contiguity, conversion overhead, actual vectorization, and measurement.
- **"Static types are enough to ensure valid data."** Type contracts do not replace runtime validation at HTTP/JSON/DB boundaries or domain business rules.

## 9. Self-Check Questions

1. Why does `totalDong(order)` illustrate both DOP thinking and FP properties? When is runtime validation still required?
2. If orders have complex state transition rules while reporting needs to scan millions of lines, which responsibilities would you place in objects and which in batch-processing functions?
3. If data already resides in a relational database, when should you use `SUM`/`GROUP BY` directly in SQL instead of loading all data into the application?
4. What conditions make switching from AoS to SoA beneficial, and what would you measure to prove that benefit?

**Key takeaway:** FP helps express transformations clearly; OOP helps organize behavior and lifecycles; the relational model helps manage, query, and protect durable data; DOP connects these perspectives by treating data structure, contracts, and data flow as primary design decisions. Choose representations suited to the task, and optimize memory layout only when real load demonstrates the need and measurements confirm the result.
