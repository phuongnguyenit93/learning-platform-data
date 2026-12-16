# Identifying Input Data, Output Data, and Core Operations

In **Data-Oriented Programming (DOP)**, a problem should first be described in terms of **incoming data**, **outputs to produce**, and **data transformations**. This perspective helps designers establish clear contracts, limit mutable state, and separate computation from storage layout or the objects holding the data. When a problem involves large-scale processing, that same description also serves as the starting point for choosing memory layouts, batch processing, or data-access optimizations.

The goal of this lesson is to answer four questions:

1. **What data does the system receive?** Where does the data come from, and what are its structure and constraints?
2. **What must the system return?** How are successful results and errors represented?
3. **Through what steps does the data change?** Which steps validate, filter, compute, join, or aggregate?
4. **What are the volume and access patterns?** Which parts need clarity first, and which parts may need a more efficient memory organization?

## 1. Start with Data Flow, Not Object Classes

For example, a requirement to "calculate order total" easily leads to immediately creating `Order`, `Product`, and `PriceCalculator` classes with methods mutating their internal state. Before choosing code structure, rewrite it as a data problem:

> Given an order ID and a list of line items containing product SKU, quantity, unit price, and discount; validate the data, compute the amount for each line, sum the order total, and aggregate by product SKU. Return the result or a clear list of errors.

That is a **processing specification** that can be implemented with pure functions, record structures, arrays, or other solutions. It does not yet force the data to live inside a class hierarchy, a database, or an ECS (Entity Component System).

```mermaid
flowchart LR
    A[Raw Input] --> B[Decode and Validate]
    B -->|Valid| C[Normalize]
    C --> D[Transform Each Record]
    D --> E[Aggregate]
    E --> F[Structured Output]
    B -->|Invalid| G[Error List]
```

This flow helps catch commonly overlooked issues early: missing fields, inconsistent units, out-of-range values, duplicate record handling, and whether outputs depend on input order.

## 2. Defining Input Data

A field name and a data type alone do not form a complete contract. For every input, specify:

| Aspect | Question to Answer | Example |
| --- | --- | --- |
| Source and boundary | Who provides it, and how trustworthy is it? | JSON received from an API must be validated at runtime; database data may also be incomplete or stale. |
| Structure | Record, list, table, or event stream? | One order contains multiple line items. |
| Meaning and unit | What does the field represent? In what unit is it measured? | `unitPriceVnd` is an integer in Vietnamese Dong for **one** item. |
| Requiredness | Can it be missing, empty, or `null`? | `sku` is required and non-empty; do not assume a missing price means `0`. |
| Value domain | Minimum, maximum, and invariants? | `quantity` is a positive integer; `discountVnd` cannot exceed the pre-discount line amount. |
| Relationships | Are there keys, duplicates, ordering, or links? | Multiple lines are allowed with the same `sku`; aggregation must sum them. |
| Scale and timing | How many records, one-off or continuous? | A single order with a few lines differs from a batch of millions of records. |
| Ownership | Who is allowed to mutate the data after receiving it? | The processing function only reads input data and does not mutate arrays held by the caller. |

For the pricing example, the logical data looks like this:

```json
{
  "orderId": "DH-001",
  "lines": [
    { "sku": "A", "quantity": 2, "unitPriceVnd": 100000, "discountVnd": 20000 },
    { "sku": "B", "quantity": 1, "unitPriceVnd": 50000, "discountVnd": 0 }
  ]
}
```

**Rules that must be finalized before writing the function:**

- `orderId` and `sku` are non-empty strings; `lines` is a list with at least one element.
- `quantity` is an integer greater than `0`; `unitPriceVnd` and `discountVnd` are non-negative integers.
- `discountVnd` is the **discount for the entire line**, not a per-item discount; the pre-discount line total is `quantity × unitPriceVnd`.
- Money is represented as integer VND; do not use floating-point numbers to directly sum monetary values with fractional parts. When a product or sum exceeds the implementation's safe integer range, the system must report an error or switch to an appropriate numeric type.
- Multiple lines with the same product SKU are allowed and preserved individually in the line-level result; the `sku` aggregation will merge those lines.

If the business requirements do not mention taxes, shipping fees, or exchange rates, **do not add them to the formula on your own**. Document the finalized assumptions; if they change, the contract and test cases must change as well.

### Logical Input and Physical Representation Are Two Separate Decisions

Logical input answers *"what information is needed?"*. Physical representation answers *"where does the information live and how is it read?"*.

- An API may send JSON containing an array of records; that is a human-readable interchange format.
- An analytics program may place quantity, unit price, and discount columns into separate arrays for contiguous processing.
- An ECS system may store position and velocity components in separate data regions so it only processes entities that have all required components.

These three approaches do not change the definitions of "quantity", "unit price", or the business calculation. Therefore, define **data semantics first**, and only then optimize storage and access.

## 3. Defining Output Data and the Error Contract

Outputs must be designed as concretely as inputs. Do not simply write "returns total price"; specify the result shape, meaning, ordering, and cases that cannot be computed.

| Output | Meaning | Convention |
| --- | --- | --- |
| `orderId` | Identifier of the processed order | Preserves the value from valid input. |
| `lines` | Discounted amount of **each line** | Preserves the input line order. |
| `totalVnd` | Sum of discounted amounts across all lines | Integer VND, excluding out-of-scope taxes/fees. |
| `bySku` | Total quantity and amount per product SKU | Each `sku` appears once; sorted by `sku` for deterministic output order. |
| `errors` | Location and reason for invalid data | Returned on processing failure without emitting partial calculation results. |

Successful result for the example above:

```json
{
  "ok": true,
  "data": {
    "orderId": "DH-001",
    "lines": [
      { "sku": "A", "quantity": 2, "amountVnd": 180000 },
      { "sku": "B", "quantity": 1, "amountVnd": 50000 }
    ],
    "totalVnd": 230000,
    "bySku": [
      { "sku": "A", "quantity": 2, "amountVnd": 180000 },
      { "sku": "B", "quantity": 1, "amountVnd": 50000 }
    ]
  }
}
```

Error example:

```json
{
  "ok": false,
  "errors": ["lines[0].quantity must be a positive integer"]
}
```

A result interface that clearly distinguishes `ok: true` and `ok: false` prevents callers from confusing error data with valid data. Do not return a provisional `totalVnd` while hiding invalid lines if the business requirement is to compute the entire order or report an error.

## 4. Listing Core Operations in Dependency Order

Once inputs and outputs are finalized, break the problem into small operations. For an order:

| Stage | Operation | Input Data → Produced Data | Principle |
| --- | --- | --- | --- |
| 1. Ingestion | Decode, validate structure | Raw JSON → typed record | Do not trust TypeScript types when data actually comes over the network. |
| 2. Validation | Check fields and relationships | Record → valid data **or** errors | Discount value cannot exceed the pre-discount line amount. |
| 3. Normalization | Convert units, codes, formats if specified | Valid data → uniform data | Do not trim, round, or alter `sku` without an explicit rule. |
| 4. Transformation | `map` / per-line calculation | Line item → line with `amountVnd` | `amountVnd = quantity × unitPriceVnd − discountVnd`. |
| 5. Aggregation | `reduce`, `group by` | Calculated lines → order total and totals by `sku` | Check for numeric overflow and duplicate-merging rules. |
| 6. Output Formatting | Sort, structure result | Aggregated data → public output | Stable ordering and field names according to the contract. |

Common operation names encountered when analyzing a data problem:

- **`filter`:** selects records matching a condition, such as events within an analysis time window.
- **`map`:** computes new data for each record, such as calculating the amount of each line.
- **`reduce`:** sums totals, counts items, or finds extrema.
- **`group by`:** groups records sharing a key, such as summing revenue by `sku`.
- **`join`:** combines data from two sets by key; must define how missing or duplicate keys are handled.
- **`sort`, `deduplicate`, windowing:** orders records, removes duplicates, or computes statistics over data windows; these steps appear only when genuinely required.

Not every program needs all steps. Our running example already has data in VND, so the normalization stage needs no additional transformation. In another system, ingestion may also need to check event freshness, access permissions, late-arriving data, or reference keys.

## 5. Illustrative Implementation in TypeScript

To express the contract directly in code, we use explicit data records and a processing function that does not depend on a database or global state. At the HTTP/JSON boundary, the application **must decode and validate `unknown` data structures** before passing them to the function below; TypeScript type annotations do not automatically validate external data at runtime.

```ts
type LineInput = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
}>;

type OrderInput = Readonly<{
  orderId: string;
  lines: readonly LineInput[];
}>;

type PricedLine = Readonly<{
  sku: string;
  quantity: number;
  amountVnd: number;
}>;

type OrderOutput = {
  orderId: string;
  lines: PricedLine[];
  totalVnd: number;
  bySku: PricedLine[];
};

type Result =
  | { ok: true; data: OrderOutput }
  | { ok: false; errors: string[] };

function processOrder(input: OrderInput): Result {
  const errors: string[] = [];
  if (!input.orderId.trim()) errors.push("orderId must not be empty");
  if (input.lines.length === 0) errors.push("lines must contain at least one line");

  // Each valid line is transformed into a new priced line record.
  const pricedLines: PricedLine[] = [];
  input.lines.forEach((line, index) => {
    const path = `lines[${index}]`;
    if (!line.sku.trim()) {
      errors.push(`${path}.sku must not be empty`);
      return;
    }

    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      errors.push(`${path}.quantity must be a positive integer`);
      return;
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      errors.push(`${path}.unitPriceVnd must be a non-negative integer`);
      return;
    }
    if (!Number.isSafeInteger(line.discountVnd) || line.discountVnd < 0) {
      errors.push(`${path}.discountVnd must be a non-negative integer`);
      return;
    }

    const subtotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(subtotal) || line.discountVnd > subtotal) {
      errors.push(`${path}: subtotal exceeds safe range or discount is too large`);
      return;
    }
    pricedLines.push({
      sku: line.sku,
      quantity: line.quantity,
      amountVnd: subtotal - line.discountVnd,
    });
  });
  if (errors.length > 0) return { ok: false, errors };

  // Aggregate from priced lines; only local variables are mutated.
  const totalsBySku = new Map<string, { quantity: number; amountVnd: number }>();
  let totalVnd = 0;
  for (const line of pricedLines) {
    const previous = totalsBySku.get(line.sku) ?? { quantity: 0, amountVnd: 0 };
    const nextTotal = totalVnd + line.amountVnd;
    const nextQuantity = previous.quantity + line.quantity;
    const nextAmount = previous.amountVnd + line.amountVnd;
    if (![nextTotal, nextQuantity, nextAmount].every(Number.isSafeInteger)) {
      return { ok: false, errors: ["Total exceeds safe integer limit"] };
    }
    totalVnd = nextTotal;
    totalsBySku.set(line.sku, { quantity: nextQuantity, amountVnd: nextAmount });
  }

  const bySku = [...totalsBySku].map(([sku, value]) => ({ sku, ...value }));
  bySku.sort((a, b) => a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0);

  return {
    ok: true,
    data: { orderId: input.orderId, lines: pricedLines, totalVnd, bySku },
  };
}
```

With the two line items in the example, the calculation is:

\[
\begin{aligned}
\text{Line A} &= 2 \times 100000 - 20000 = 180000,\\
\text{Line B} &= 1 \times 50000 - 0 = 50000,\\
\text{Order Total} &= 180000 + 50000 = 230000\ \text{VND}.
\end{aligned}
\]

Key observations about the code:

1. **The contract lives in the types and validation rules.** The function knows exactly which fields it requires and what results it produces.
2. **The computation causes no external side effects.** Given the same valid input, the function returns the same result; the mutated array and `Map` exist only within the function call. DOP does not forbid all mutable local variables.
3. **Transformation and aggregation have a clear boundary.** Line amounts are computed first, then grouped by `sku`.
4. **Errors are structured data.** If invalid input or an integer overflow is detected, the function returns the error branch rather than silently accepting an incorrect result.
5. **Complexity is analyzable.** For `n` lines and `k` distinct product SKUs, iterating and aggregating take `O(n)` average time, sorting `bySku` takes `O(k log k)`, and auxiliary memory uses `O(n + k)` for intermediate results; actual performance also depends on allocation and `Map` lookup costs.

## 6. From Operations to Efficient Data Organization

Describing the data flow helps identify **which accesses repeat the most**. This is the bridge between contract-level data-oriented programming and performance-level data-oriented design.

Suppose a simulation system updates positions for millions of entities using `xNew[i] = x[i] + vx[i] × dt`. Different data organizations have different trade-offs:

| Representation | Illustration | Suitable When | Considerations |
| --- | --- | --- | --- |
| **Array of Structures (AoS)** | `[{ x, y, vx, vy }, ...]` | Reading many properties of each entity together; small datasets or when convenient representation matters | When only `x` and `vx` are needed, the CPU may have to load unused fields as well. |
| **Structure of Arrays (SoA)** | `{ x: Float32Array, vx: Float32Array, ... }` | Scanning a few properties across many entities, batch processing | Array indices must be kept consistent; adding/removing elements and converting data require careful design. |
| **ECS / Component Groups** | Systems iterate only over entities having `Position` and `Velocity` | Games, simulations, tasks operating on specific combinations of components | Archetype/chunk organization affects query and component-mutation costs. |

Example at the SoA data level:

```ts
function advanceX(
  x: Float32Array,
  vx: Float32Array,
  dt: number,
): Float32Array {
  if (x.length !== vx.length) throw new Error("Arrays must have the same length");
  const nextX = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) {
    nextX[i] = x[i] + vx[i] * dt;
  }
  return nextX;
}
```

Here, the **inputs** are two arrays of equal length and the time step `dt`; the **output** is a new position array; the **core operation** is a formula applied independently to each element. Reading contiguous numeric arrays often benefits cache locality and can enable vector/SIMD optimization on suitable platforms. However, **you cannot conclude that the TypeScript loop above will definitely be SIMD-vectorized**; that depends on the runtime, execution environment, and profiling tools. Furthermore, `Float32Array` has precision limits and should only be used when the problem tolerates floating-point error; do not use it to replace integer currency values in the order example.

Principles when considering performance:

- Specify **volume**, access pattern (row-wise or column-wise), mutation frequency, and latency requirements before changing representations.
- If the same calculation applies independently to many elements, consider **batch processing**; if dependencies exist between elements, describe those dependencies before parallelizing.
- Only choose SoA, ECS, SIMD, or specialized buffers when access profiles and benchmarks prove that the gains outweigh conversion, allocation, maintenance, and structural change costs.
- Preserve problem invariants during optimization: inputs, outputs, and result semantics must remain consistent with the finalized contract. With floating-point numbers, addition order can change rounding error; tests need an appropriate tolerance.

Thus, **identifying inputs, outputs, and operations** is necessary even before memory optimization is needed. That analysis clarifies the work to be performed and reveals where measurement will be worthwhile later.

## 7. Verifying the Analysis with Edge Cases

Before considering the analysis complete, try building the following scenario table:

| Scenario | Expected Result | What Is Verified |
| --- | --- | --- |
| Two lines A and B as in the example | Total `230000` VND; two output lines | Correct formula and units. |
| Same `sku` appears in two lines | `lines` has two entries, `bySku` merges quantity and amount | Clear duplicate-key rules. |
| Empty `lines` | Returns error | Element count constraint. |
| `quantity = 0` or `-1` | Returns error | Input value domain. |
| `discountVnd` greater than `quantity × unitPriceVnd` | Returns error | Cross-field invariant. |
| Non-integer monetary value, `NaN`, or exceeds safe integer | Returns error at the appropriate layer | Prevents unreliable numeric results. |
| Reordering input lines | `lines` changes order accordingly; `totalVnd` and `bySku` keep identical values | Distinguishes order-dependent and order-independent outputs. |
| Wrong-type JSON or missing fields | Decoding/validation layer rejects before the calculation function | Do not treat TypeScript types as runtime validation. |

If the computation involves dates/times, time zones, unit conversions, late-arriving data, or pagination, add those specific edge cases. For event streams, also define policies for duplicate events, out-of-order events, and result finalization timing. These requirements belong to the **data contract**, not minor details to guess while coding.

## 8. Analysis Template Reusable for Other Problems

Before implementing, briefly record the following items:

```text
Problem name / goal:
Data source and trust level:
Inputs: field name, type, unit, required/optional, constraints:
Invariants and cross-field relationships:
Success output: structure, meaning, ordering, precision:
Failure output: error codes, error paths, are partial results allowed?:
Operation pipeline: validate -> normalize -> filter/transform -> aggregate -> format output:
Allowed side effects: read/write where, at which step?:
Scale: record count, frequency, access pattern, processing deadline:
Test cases: normal, empty, duplicate, wrong type, out-of-bounds, out-of-order:
```

**Applied exercise.** Extend the order problem with a `shippingFeeVnd` field. Decide whether shipping fee belongs to the whole order or individual lines, how to validate its domain, how to compute the new `totalVnd`, and whether to allocate the fee into `bySku`. Write the new contract and three test cases **before modifying the function**. Unless allocation is requested, keep the shipping fee separate from product totals to avoid silently changing the meaning of `bySku`.

A good analysis does not start with the question "how many classes do we need?", but with agreement on **what data is present, what data must be produced, and what rules the transformations must preserve**. When these three elements are clear, both testable functional designs and batch, columnar, or ECS optimizations share a common baseline for verifying correctness.
