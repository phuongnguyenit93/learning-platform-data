# Mapping Each Element to a New Representation

> **Chapter:** Data Transformation  
> **Module:** DATA_ORIENTED_PROGRAMMING — representing data through explicit contracts, reducing mutable state, and separating processing from the data model. Decisions about memory layout, locality, ECS, batch processing, and SIMD are weighed based on workload and measurements.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain **element-wise mapping** (*mapping*) as a transformation from an input set/sequence to an output set/sequence in which each element is processed by the same rule.
2. Distinguish **transformation function**, **result structure**, and **side effects**, and thereby design mappings that can be tested independently.
3. Write TypeScript mappings using `Array.map`, loops, and generators; recognize when `filter`, `flatMap`, or `reduce` is needed instead of `map`.
4. Construct new outputs with explicit contracts from validated data, rather than casting or treating everything as `unknown`.
5. Analyze immutability, reference sharing, memory cost, and the impact of mapping on order, element count, and identity.
6. Design error-handling policies per element or for the entire batch without silently dropping records.
7. Evaluate mapping strategies for large datasets, streaming data, and performance-oriented representations such as SoA.

## 2. What Is Data Mapping?

Suppose we have an input sequence:

\[
X = [x_1, x_2, \ldots, x_n]
\]

And a transformation function for each element:

\[
f: A \rightarrow B
\]

The mapping produces:

\[
\operatorname{map}(f, X) =
[f(x_1), f(x_2), \ldots, f(x_n)]
\]

**Core idea:** each element of the input is converted into an output element according to the same rule. The output data type **can differ** from the input data type. For ordinary lists, the element count and positional order are preserved.

Example:

```ts
const pricesVnd = [10000, 20000, 30000];

const labels = pricesVnd.map(
  (price) => price.toLocaleString("vi-VN") + " VND"
);

// labels is an array of strings, for example:
// ["10.000 VND", "20.000 VND", "30.000 VND"]
```

Here `pricesVnd` contains numbers, while `labels` contains strings. The transformation rule operates on **one price at a time**; `Array.map` handles applying it across the entire list.

### 2.1. Distinguishing `map` from Related Operations

| Operation | Meaning | Typical Result |
| --- | --- | --- |
| **map** | One element in → one element out | Element count is preserved |
| **filter** | Keep or drop elements based on a condition | Element count may decrease |
| **flatMap** | One element in → zero, one, or many elements out, then flattened one level | Count may increase or decrease |
| **reduce** | Combine multiple elements into a single accumulated value | A sum, Map, object, or list depending on implementation |
| **forEach** | Execute a callback for elements without automatically creating a result list | Return value is `undefined` |
| **sort** | Reorder by criteria | Order changes; `Array.sort` mutates the array in place |

If the requirement is "filter paid transactions," use `filter`. If the requirement is "create a DTO for each transaction," use `map`. If the requirement is "compute total revenue," use `reduce` or an accumulation loop. Calling all of these operations "map" obscures the transformation contract.

### 2.2. Two Different Meanings of "Map"

In TypeScript/JavaScript:

- `Array.prototype.map` is an **element-wise transformation**.
- `new Map<K,V>()` is a **key → value data structure**.

```ts
const numbers = [1, 2, 3];
const squares = numbers.map((n) => n * n);

const byId = new Map<string, number>();
byId.set("item-1", 100);
```

The names are similar, but their roles are different. This lesson focuses on **data mapping**.

## 3. Before Mapping: Define Inputs, Outputs, and Boundaries

A useful mapping in a software system is usually more than "renaming fields." We need to know:

1. **Is the input already valid?** If read directly from an API, JSON, or a file, it must be parsed and validated before being used in domain functions.
2. **Who is the output for?** A UI, a report, a computation algorithm, or a storage layer may require different shapes.
3. **What semantics must be preserved?** Identifiers, units, monetary amounts, timestamps, ordering, and relationships between fields.
4. **Is data loss acceptable?** Omitting a field in a DTO does not mean deleting the field at the source.
5. **Are there side effects?** Does the function only produce new values, or does it also write files, log, update caches, or call APIs?
6. **Are there failure conditions?** Numeric conversion, reference lookup, or rounding may fail.

A basic design pattern:

```mermaid
flowchart LR
    A["External data / JSON"] --> B["Parse and validate"]
    B --> C["List of valid domain objects"]
    C --> D["map: A → B"]
    D --> E["List of new representations"]
    E --> F["API / UI / analytics"]
    B --> G["Contract error"]
```

Unchecked external values should not be type-cast just to be able to call `map`. Treat validation as the step that transitions from **untrusted** data to data with a contract; mapping then focuses on the rule for changing representation.

## 4. Basic Syntax in TypeScript

```ts
const output = input.map((element, index, array) => {
  return transform(element);
});
```

The callback of `Array.map` can receive three parameters:

- `element`: the current value.
- `index`: the position of the element in the original array.
- `array`: a reference to the array being iterated.

In most domain mappings, only `element` is needed. Use `index` when position has a clear meaning such as generating a display ordinal, not as a substitute for a stable identifier.

Example:

```ts
type Product = Readonly<{
  id: string;
  name: string;
}>;

type ProductRow = Readonly<{
  productId: string;
  displayName: string;
  ordinal: number;
}>;

function toRows(products: readonly Product[]): ProductRow[] {
  return products.map((product, index) => ({
    productId: product.id,
    displayName: product.name,
    ordinal: index + 1
  }));
}
```

When sorting or filtering the input, `ordinal` can change. Therefore, it is only suitable as a **display sequence number for a single rendering**, not a permanent identifier.

### 4.1. Shape Can Change Completely

```ts
type Temperature = Readonly<{
  sensorId: string;
  celsius: number;
}>;

type MetricPoint = readonly [string, number];

function toMetricPoints(
  readings: readonly Temperature[]
): MetricPoint[] {
  return readings.map(
    (reading) => [reading.sensorId, reading.celsius]
  );
}
```

The input is a record, and the output is a tuple. Mapping does not require the output to have the same number of fields or the same type as the input, as long as the transformation has a published contract.

### 4.2. How `map` Works with Sparse JavaScript Arrays

`Array.map` **does not invoke the callback on empty slots** of a *sparse array*. It preserves the array length and leaves the corresponding empty slots intact:

```ts
const values = new Array<number>(3);
values[1] = 5;

const doubled = values.map((value) => value * 2);

// doubled.length === 3
// indices 0 and 2 remain empty slots;
// index 1 has value 10.
```

If a pipeline assumes "the callback runs exactly `n` times," require the input to be a **dense** list, or explicitly normalize empty slots before mapping. This is the difference between **array length** and **the number of elements actually present** in JavaScript.

## 5. End-to-End Example: From Domain Order Line to Display DTO

Suppose the system has a list of validated order lines:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderLineView = Readonly<{
  sku: string;
  quantityText: string;
  unitPriceText: string;
  lineTotalVnd: number;
  lineTotalText: string;
}>;
```

Illustrative contract of `OrderLine`:

- `sku` is a non-empty product code string.
- `quantity` is a safe integer from 1 to 1,000.
- `unitPriceVnd` is a non-negative safe integer, at most 1,000,000,000 VND.
- The line total must be a safe integer.
- The order line does not yet contain tax, shipping fee, or discount information.

The contract of `OrderLineView` is different: it has string fields for UI display. **Display strings should never become the data source for monetary calculations**.

### 5.1. Transformation Function for One Order Line

```ts
function formatVnd(amount: number): string {
  return amount.toLocaleString("vi-VN") + " VND";
}

function toOrderLineView(line: OrderLine): OrderLineView {
  const lineTotalVnd =
    line.quantity * line.unitPriceVnd;

  if (!Number.isSafeInteger(lineTotalVnd)) {
    throw new RangeError("Line total exceeds safe integer range");
  }

  return {
    sku: line.sku,
    quantityText: String(line.quantity),
    unitPriceText: formatVnd(line.unitPriceVnd),
    lineTotalVnd,
    lineTotalText: formatVnd(lineTotalVnd)
  };
}
```

The `toOrderLineView` function takes **one** order line and returns **one** new representation. It does not read or modify global variables, does not write results to a database, and does not mutate `line`.

Note: `toLocaleString` produces strings depending on locale rules and the internationalization environment. To ensure consistent display strings across environments, the application can explicitly configure the formatter/locale and test on the target runtime. The `lineTotalVnd` value is a domain integer, independent of presentation.

### 5.2. Applying to the Entire List

```ts
function toOrderLineViews(
  lines: readonly OrderLine[]
): OrderLineView[] {
  return lines.map(toOrderLineView);
}

const lines: readonly OrderLine[] = [
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
];

const views = toOrderLineViews(lines);
```

The result has **two** elements in the order `SP-01` then `SP-02`. The line totals are `30,000` and `20,000` VND, respectively.

| Property | Input | Output |
| --- | --- | --- |
| Shape | `OrderLine` | `OrderLineView` |
| Data type | Domain numeric and string fields | Domain field and display strings |
| Element count | 2 | 2 |
| Order | SP-01, SP-02 | SP-01, SP-02 |
| Computed value | `quantity`, `unitPriceVnd` | `lineTotalVnd` |
| Purpose | Business logic | Display / API |

### 5.3. Why Not Format Money Directly in the Source Model?

If unit price is stored as `"15.000 VND"` and that string is used to multiply by quantity, the processing function would have to reverse-parse the formatting, handle thousand separators, and strip units. That introduces extra opportunities for error and locale dependence.

Keep monetary amounts in a **domain representation with an explicit unit**; only map to strings at the display or communication boundary where formatting is needed.

## 6. Mapping with a Contract: Preconditions and Postconditions

For a mapping `f: A → B`, clearly state:

- **Precondition:** what invariants does input `A` have?
- **Transformation (rule):** which fields are changed, computed, kept, or dropped?
- **Postcondition:** what conditions must output `B` satisfy?
- **Failure policy:** if the transformation fails, what happens?
- **Side-effect policy:** is reading/writing external state forbidden or permitted?

Example for `toOrderLineView`:

| Component | Rule |
| --- | --- |
| Input | `quantity` and `unitPriceVnd` are safe integers within the defined domain |
| Unit | VND, no fractional part in this example |
| Output | `sku` is preserved, `lineTotalVnd` equals the product |
| Formatting | Display strings use the `vi-VN` locale |
| Errors | Throws `RangeError` if line total exceeds limits |
| Side effects | Does not mutate source data and performs no I/O |

When a mapping function **can fail**, it should not be called a total function `A → B` over the entire input type if type `A` does not guarantee the precondition. There are two reasonable approaches:

1. Check invariants during decoding, so that `A` already satisfies the conditions; the transformation function can then be considered total within that scope.
2. Represent the possibility of failure with a `Result<B>` return type or a contracted exception; the caller must handle it.

### 6.1. Do Not Confuse Static Types with Validated Data

```ts
const raw: unknown = JSON.parse(
  '{"sku":"SP-01","quantity":"2","unitPriceVnd":15000}'
);

// Design flaw:
// const line = raw as OrderLine;
// const view = toOrderLineView(line);
```

Casting `as OrderLine` does not convert the string `"2"` to a number and does not check invariants. To map untrusted data, an actual validation step is required.

## 7. From Untrusted Input to a List Eligible for Mapping

A small decoder can construct `OrderLine` from `unknown`. The following example validates the required fields and disallows an empty array in the context of an order with order lines.

### 7.1. Result Type with Issues

```ts
type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}
```

### 7.2. Decoding One Line

```ts
function decodeOrderLine(
  input: unknown,
  path: string
): Result<OrderLine> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [
        { path, code: "TYPE", message: "Object required" }
      ]
    };
  }

  const rawSku = input.sku;
  const rawQuantity = input.quantity;
  const rawPrice = input.unitPriceVnd;

  const sku =
    typeof rawSku === "string" ? rawSku.trim() : "";

  const skuValid =
    /^[A-Z0-9-]{1,32}$/.test(sku);

  const quantityValid =
    typeof rawQuantity === "number" &&
    Number.isSafeInteger(rawQuantity) &&
    rawQuantity >= 1 &&
    rawQuantity <= 1000;

  const priceValid =
    typeof rawPrice === "number" &&
    Number.isSafeInteger(rawPrice) &&
    rawPrice >= 0 &&
    rawPrice <= 1_000_000_000;

  if (!skuValid) {
    issues.push({
      path: path + ".sku",
      code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
      message: "SKU requires 1–32 characters A-Z, 0-9, or -"
    });
  }
  if (!quantityValid) {
    issues.push({
      path: path + ".quantity",
      code: typeof rawQuantity === "number" ? "RANGE" : "TYPE",
      message: "quantity must be an integer from 1 to 1000"
    });
  }
  if (!priceValid) {
    issues.push({
      path: path + ".unitPriceVnd",
      code: typeof rawPrice === "number" ? "RANGE" : "TYPE",
      message: "unitPriceVnd must be an integer from 0 to 1 billion"
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Values have just been verified at runtime.
  return {
    ok: true,
    value: {
      sku,
      quantity: rawQuantity as number,
      unitPriceVnd: rawPrice as number
    }
  };
}
```

The two `as number` assertions at the end of the function appear only **after** runtime checks have verified the numeric type and range of each field; they are not a trick to bypass validation. The code can be reorganized with dedicated guards to avoid even these assertions.

### 7.3. Decoding the Entire List with an Atomic Policy

```ts
function decodeOrderLines(input: unknown): Result<OrderLine[]> {
  if (!Array.isArray(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Array required"
      }]
    };
  }

  if (input.length < 1 || input.length > 1000) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "RANGE",
        message: "Line count must be from 1 to 1000"
      }]
    };
  }

  const lines: OrderLine[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < input.length; i++) {
    if (!(i in input)) {
      issues.push({
        path: "$[" + i + "]",
        code: "REQUIRED",
        message: "Element at this position is missing"
      });
      continue;
    }

    const decoded = decodeOrderLine(input[i], "$[" + i + "]");
    if (decoded.ok) {
      lines.push(decoded.value);
    } else {
      issues.push(...decoded.issues);
    }
  }

  return issues.length === 0
    ? { ok: true, value: lines }
    : { ok: false, issues };
}
```

Here, **a single invalid element prevents the entire batch from being emitted**. Even though the `lines` array collected valid elements during validation, it is not returned on the error branch.

For systems that allow processing each element independently, a partial acceptance policy can be chosen; in that case, the result must preserve indices and identifiers so that data positions are not lost or mixed up.

### 7.4. Safe Processing Pipeline

```ts
const rawJson = JSON.stringify([
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
]);

const parsed: unknown = JSON.parse(rawJson);
const decoded = decodeOrderLines(parsed);

if (decoded.ok) {
  const views = decoded.value.map(toOrderLineView);
  console.log(views.length); // 2
} else {
  console.log(decoded.issues);
}
```

**Important:** this example only illustrates runtime structure and domain checks. In a real application, you must limit byte size **before parsing**, check access permissions, and verify business conditions such as whether the SKU exists. Sensitive information from the payload should not be sent to error logs.

## 8. Purity and Reducing Mutable State

A **pure** transformation (*pure transformation*) produces the same output for the same input according to its published contract, while causing no externally observable side effects.

Comparison:

### 8.1. Mapping Without Mutating the Source

```ts
type User = Readonly<{
  id: string;
  firstName: string;
  lastName: string;
}>;

type UserLabel = Readonly<{
  id: string;
  fullName: string;
}>;

function toLabel(user: User): UserLabel {
  return {
    id: user.id,
    fullName: user.firstName + " " + user.lastName
  };
}

const users: readonly User[] = [
  { id: "U1", firstName: "An", lastName: "Nguyen" }
];

const labels = users.map(toLabel);
```

`toLabel` does not modify `User`. This makes testing simple: construct deterministic inputs, call the function, and compare outputs.

### 8.2. Mapping with Side Effects

```ts
let processed = 0;

const labelsWithSideEffect = users.map((user) => {
  processed++;
  return toLabel(user);
});
```

The current output may match `users.map(toLabel)`, but the callback also mutates `processed`. In concurrent code or code that may retry, counting this way easily produces inaccurate numbers if a batch is re-executed.

It is better to separate the result data from **processing metrics**:

```ts
const labels2 = users.map(toLabel);
const processedCount = labels2.length;
```

In a real pipeline, metrics can be emitted from the orchestration layer once a batch is confirmed complete, rather than letting transformation callbacks directly trigger side effects.

### 8.3. `map` Does Not Automatically Guarantee a Pure Callback

`Array.map` is an array manipulation API; its callback can:

- Mutate input elements.
- Mutate a shared object.
- Write logs or call APIs.
- Throw errors.
- Depend on the current time or random numbers.

Therefore, purity is a **property of the transformation rule and the data it accesses**, not an automatic guarantee merely from using the `map` method.

## 9. Mapping Creates a New Array, Not Necessarily a Deep Copy

Consider:

```ts
type Profile = {
  id: string;
  address: {
    city: string;
  };
};

const profiles: Profile[] = [
  { id: "U1", address: { city: "Hue" } }
];

const copies = profiles.map((p) => ({ ...p }));

copies[0].address.city = "Da Nang";

console.log(profiles[0].address.city);
// "Da Nang" because address is still the same reference.
```

The `copies` array is a new array; the outer objects are also new due to spreading. However, `address` still references the nested object of the source data. This is a **shallow copy**.

If complete independence is required for a nested field:

```ts
const independent = profiles.map((p) => ({
  ...p,
  address: { ...p.address }
}));
```

Copying only the necessary branches can be more appropriate than deep-copying the entire structure, but you must understand **data ownership** and where updates can occur.

### 9.1. What Are the Limits of the `readonly` Type?

`Readonly<T>` in TypeScript restricts property assignment at the type-checking level; it does not freeze objects at runtime. `ReadonlyArray<T>` also does not make contents deeply immutable. If modules share mutable objects, mapping results can be affected unintentionally.

A useful DOP strategy is:

- Establish boundaries for where mutation is allowed.
- Pass unmodified models/DTOs through transformations.
- Use private mutable buffers for high-performance sections if needed.
- Create copies or snapshots when crossing between regions with different ownership.

## 10. Invariants to Preserve During Mapping

For a dense input sequence and a one-to-one transformation rule, common invariants include:

| Invariant | Explanation |
| --- | --- |
| **Cardinality** | If there are `n` input elements, there are `n` output elements |
| **Order** | Positional order is preserved, unless a sorting step is present |
| **Identity mapping** | If reconciliation is needed, preserve or explicitly map identifiers |
| **Domain semantics** | Units and business rules do not silently change |
| **Type correctness** | Every result element satisfies the output type contract |
| **No unintended mutation** | Source data is not modified unintentionally |
| **Failure behavior** | Transformation errors are reported explicitly without silently dropping elements |
| **Determinism** | When required, the same data and parameters produce the same output |

**Note:** `Array.map` preserves `length` and positions on ordinary arrays, but sparse arrays still retain holes. If a callback throws an exception, the call is aborted and does not return a complete result array.

### 10.1. `map` Does Not Guarantee Uniqueness

```ts
const skuIds = ["A", "A", "B"];
const normalized = skuIds.map((id) => id.toLowerCase());
// ["a", "a", "b"]
```

Mapping preserves duplicate elements. If the problem requires each SKU to be unique, an **invariant check** or a deduplication step with an explicit contract is needed; `map` cannot be expected to deduplicate automatically.

### 10.2. `map` Is Not Reversible by Default

Mapping can discard information:

```ts
const customers = [
  { id: "C1", name: "Lan", phone: "090..." }
];

const names = customers.map((c) => c.name);
```

From the `names` array, you cannot recover `id` or `phone` simply by inverting. If traceability is required, retain an identifying key or keep the source data where appropriate access exists.

## 11. When an Element Cannot Be Transformed: Three Error Policies

A real transformation can fail due to out-of-range values, unsupported units, missing reference data, or invalid rounding.

Decide up front:

1. **Fail fast / atomic:** if one element fails, the entire mapping fails.
2. **Per-item result:** each element yields a success or error result, preserving its corresponding position.
3. **Partition / partial acceptance:** separate valid results and errors; proceed only when elements are business-independent.

Do not write `try/catch` and silently drop failed elements if requirements demand preserving the full count.

### 11.1. Producing One-to-One Results That Can Fail

```ts
type ElementResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

function toNonNegativeInteger(
  value: unknown
): ElementResult<number> {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    return {
      ok: false,
      error: "Value must be a non-negative safe integer"
    };
  }
  return { ok: true, value };
}

const rawValues: unknown[] = [2, "3", 5, -1];

const checked = rawValues.map((value, index) => ({
  index,
  result: toNonNegativeInteger(value)
}));
```

`checked` has **four elements**, including the error results. Keeping `index` enables tracing back to the original data.

### 11.2. Partitioning Successes and Errors After Mapping

```ts
type Checked<T> = Readonly<{
  index: number;
  result: ElementResult<T>;
}>;

type Partition<T> = Readonly<{
  accepted: ReadonlyArray<{ index: number; value: T }>;
  rejected: ReadonlyArray<{ index: number; error: string }>;
}>;

function partitionChecked<T>(
  values: readonly Checked<T>[]
): Partition<T> {
  const accepted: { index: number; value: T }[] = [];
  const rejected: { index: number; error: string }[] = [];

  for (const item of values) {
    if (item.result.ok) {
      accepted.push({
        index: item.index,
        value: item.result.value
      });
    } else {
      rejected.push({
        index: item.index,
        error: item.result.error
      });
    }
  }

  return { accepted, rejected };
}
```

After partitioning, the `accepted` list may have fewer elements. If business rules require an input record or batch to succeed completely or be rejected **as a whole**, you must not treat `accepted` as full success. A partial acceptance policy is safe only when elements are truly independent, tracking/retry mechanisms exist, and overall invariants are not broken.

### 11.3. Error Handling in Event Pipelines

For payment, inventory, or state-transition streams:

- Preserve `eventId` and schema version in the result.
- Distinguish invalid-data errors from transient external service errors.
- Quarantine invalid records rather than retrying infinitely.
- If ordering per entity matters, do not drop an event mid-stream and continue applying subsequent events without considering consistency.
- Side effects must be handled in the orchestration/transaction layer, not scattered inside `map` callbacks.

## 12. Distinguishing `map`, `filter`, `flatMap`, and `reduce` on the Same Example

Suppose we have these order lines:

```ts
const items: readonly OrderLine[] = [
  { sku: "A", quantity: 2, unitPriceVnd: 10000 },
  { sku: "B", quantity: 1, unitPriceVnd: 0 },
  { sku: "C", quantity: 3, unitPriceVnd: 5000 }
];
```

### 12.1. `map`: Produce One Value per Line

```ts
const lineTotals = items.map(
  (item) => item.quantity * item.unitPriceVnd
);
// [20000, 0, 15000]
```

### 12.2. `filter`: Select Lines Satisfying a Condition

```ts
const positivePriceLines = items.filter(
  (item) => item.unitPriceVnd > 0
);
// Only lines A and C remain.
```

### 12.3. `flatMap`: Each Line Produces Zero or More Elements

```ts
const unitSkus = items.flatMap(
  (item) => Array(item.quantity).fill(item.sku)
);
// ["A", "A", "B", "C", "C", "C"]
```

In this example, `flatMap` creates a list containing one entry per product unit. However, if `quantity` is very large, allocating repeated arrays like this can consume substantial memory. You should not use element replication just to compute a total quantity.

### 12.4. `reduce`: Combine Multiple Lines into One Total

```ts
const subtotalVnd = items.reduce(
  (sum, item) =>
    sum + item.quantity * item.unitPriceVnd,
  0
);
// 35000
```

In a monetary system, ensure the calculation does not exceed the safe integer range; this concise snippet assumes the input contract has already been validated and limits total amounts within range.

### 12.5. When Should They Be Combined?

To display **lines with quantity greater than 1**, use:

```ts
const selectedViews = items
  .filter((item) => item.quantity > 1)
  .map(toOrderLineView);
```

Here `filter` **intentionally** reduces the number of lines, and then `map` builds the display representation. Separating the two steps makes intent clear, though it allocates an intermediate array; if measurements show this is a bottleneck, consider a fused loop combining the condition and transformation.

## 13. Passing External Parameters to a Mapping Rule

Not every transformation is completely independent of configuration. For example, taxes, locale, exchange rates, or time zones may be required parameters.

Instead of reading a global variable:

```ts
let displayCurrency = "VND";

function formatWithGlobal(value: number): string {
  return String(value) + " " + displayCurrency;
}
```

Pass configuration explicitly:

```ts
type DisplayOptions = Readonly<{
  locale: string;
  suffix: string;
}>;

function formatAmount(
  amount: number,
  options: DisplayOptions
): string {
  return amount.toLocaleString(options.locale) +
    " " + options.suffix;
}

const options: DisplayOptions = {
  locale: "vi-VN",
  suffix: "VND"
};

const formatted = [10000, 20000].map(
  (amount) => formatAmount(amount, options)
);
```

The same input and the same `options` yield the same semantic result, without depending on a configuration variable that might change elsewhere during processing. Across different locales and runtimes, formatted strings may differ in separator characters; define the scope of reproducible results when testing.

### 13.1. Avoid Reading External Data That Changes Between Elements

A callback that queries the system clock per element:

```ts
const stamped = items.map((item) => ({
  ...item,
  generatedAt: Date.now()
}));
```

Elements may receive slightly different timestamps, and the transformation is no longer pure with respect to `items`. If the requirement is for the whole batch to share one snapshot generation timestamp, compute it once outside the callback:

```ts
const generatedAt = Date.now();

const stampedConsistently = items.map((item) => ({
  ...item,
  generatedAt
}));
```

The transformation now depends explicitly on a chosen batch parameter; still distinguish this from original event data that carries its own occurrence timestamp.

## 14. Mapping That Involves Reference Data

An order line only has `sku`, while the UI needs the product name. The mapping rule must then reference another data table.

```ts
type CatalogItem = Readonly<{
  sku: string;
  displayName: string;
}>;

const catalog = new Map<string, CatalogItem>([
  ["SP-01", {
    sku: "SP-01",
    displayName: "Ballpoint pen"
  }],
  ["SP-02", {
    sku: "SP-02",
    displayName: "Notebook"
  }]
]);

type NamedLine = Readonly<{
  sku: string;
  name: string;
  quantity: number;
}>;

function toNamedLine(
  item: OrderLine,
  bySku: ReadonlyMap<string, CatalogItem>
): ElementResult<NamedLine> {
  const product = bySku.get(item.sku);

  if (product === undefined) {
    return {
      ok: false,
      error: "SKU not found in catalog"
    };
  }

  return {
    ok: true,
    value: {
      sku: item.sku,
      name: product.displayName,
      quantity: item.quantity
    }
  };
}

const namedResults = lines.map(
  (item) => toNamedLine(item, catalog)
);
```

The catalog table is passed into the function rather than accessing a mutable global. However, **stability** still depends on whether that table is mutated during mapping. If a consistent snapshot is needed, provide a fixed catalog version or a snapshot with clear ownership.

### 14.1. Avoid N+1 API Calls per Element

A common performance mistake is calling HTTP/database per order line to look up the SKU name:

```ts
// Illustrating an idea not to overuse:
// await Promise.all(lines.map(async line =>
//   ({ ...line, product: await fetchProduct(line.sku) })
// ));
```

With 100,000 elements, this can generate 100,000 requests to another service. In many workloads, it is better to:

1. Collect the distinct SKUs.
2. Query the catalog in batch if the API supports it.
3. Build an in-memory lookup `Map`.
4. Map each element using the obtained snapshot.
5. Handle non-existent SKUs according to an explicit policy.

This turns many individual requests into one or a few batch requests, while keeping in mind rate limits, batch sizes, partial failures, and catalog freshness.

## 15. Synchronous vs. Asynchronous Mapping

`Array.map` **does not wait** for an `async` callback to complete. Example:

```ts
async function enrichSku(sku: string): Promise<string> {
  return sku + "-OK";
}

const pending = ["A", "B"].map(async (sku) => {
  return enrichSku(sku);
});

// pending has type Promise<string>[], not string[].
```

If you need the collection of results after all promises finish:

```ts
const enriched: string[] = await Promise.all(
  ["A", "B"].map((sku) => enrichSku(sku))
);
```

`Promise.all` returns results in positions corresponding to the input iterable once all complete. If one promise rejects, the combined promise rejects; this **does not mean** other already-running requests are automatically canceled.

### 15.1. Watch Out for Concurrency

Running `Promise.all` over one million I/O tasks can overload external services, connection limits, or RAM. You need to:

- Limit the number of concurrent tasks.
- Batch or paginate requests if the API supports it.
- Set timeouts, bounded retries, and idempotency policies.
- Distinguish transient errors from data errors.
- Monitor throughput, latency, and the number of pending tasks.

Asynchronous mapping does not eliminate the need to manage backpressure and resource ownership.

### 15.2. Preserve Order or Process Upon Completion?

With `Promise.all`, the final results are arranged in input order, not completion order. If the requirement is to process immediately in completion order to reduce latency, that is a different orchestration strategy; check whether business ordering relationships are affected.

## 16. For Large Data: Eager, Lazy, and Streaming Map

`Array.map` normally creates a new array holding the results, so enough memory is needed to retain both input and output during transformation. For small or medium datasets, this is readable and very useful.

When there are millions of elements or an unbounded stream, consider **lazy mapping**, chunked processing, or streaming.

### 16.1. Mapping with a Generator

```ts
function* mapIterable<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B
): IterableIterator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

const generated = mapIterable(
  [1, 2, 3],
  (n) => n * n
);

for (const square of generated) {
  console.log(square); // 1, 4, 9
}
```

When iterating a generator, each new value is produced as requested by the consumer. There is no need to build the entire result array if the consumer processes and discards each element. However:

- If `Array.from(generated)` is called, the results are still materialized into an array.
- If the source is already in RAM, the source itself does not disappear.
- Generators can hold traversal state; do not assume every source/generator is re-iterable.
- When data arrives from asynchronous I/O, an async iterable or appropriate stream mechanism is required.

### 16.2. Memory-Bounded Batch Transformation

```ts
function processInChunks<A, B>(
  source: readonly A[],
  chunkSize: number,
  transform: (value: A) => B,
  consume: (chunk: readonly B[]) => void
): void {
  if (!Number.isSafeInteger(chunkSize) ||
      chunkSize < 1) {
    throw new RangeError("Invalid chunkSize");
  }

  for (let start = 0; start < source.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, source.length);
    const chunk: B[] = [];

    for (let i = start; i < end; i++) {
      chunk.push(transform(source[i]));
    }

    consume(chunk);
  }
}
```

The function allocates at most one output chunk of size `chunkSize` per call to `consume`, **provided** the consumer does not retain previous chunks. It does not reduce the memory of an already-loaded source array. If `consume` is asynchronous, design and `await` the consumption flow rather than using this synchronous function, otherwise backpressure is easily broken.

### 16.3. How to Choose Chunk/Batch Size?

Batch size is a trade-off:

| Small Batch | Large Batch |
| --- | --- |
| Less buffer memory | More buffer memory may be needed |
| First results may appear sooner | May have to wait for a full batch before sending |
| Orchestration overhead may be higher | Reduces per-element overhead in some pipelines |
| Easy to cancel or retry per chunk | Must consider batch-level retries and error isolation |

Aim to measure both **throughput** and **end-to-end latency**, not just the execution time of a single callback.

## 17. Mapping and Data Layout in Memory

In Data Oriented Programming, mapping is also a way to **convert from a business-friendly representation** to a representation convenient for a computational workload.

### 17.1. Array of Structures (AoS) vs. Structure of Arrays (SoA)

Example particle state:

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: readonly Particle[] = [
  { x: 1, y: 2, vx: 3, vy: 4 },
  { x: 5, y: 6, vx: 7, vy: 8 }
];
```

This is a **logical list of records**. In JavaScript, each object can be an engine-managed object; do not assume `Particle[]` has contiguous physical layout like a `struct` array in systems languages.

If a workload only scans `x` and `vx` to update the X position, it can be converted into columns:

```ts
type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function toParticleColumns(
  source: readonly Particle[]
): ParticleColumns {
  const n = source.length;
  const x = new Float64Array(n);
  const y = new Float64Array(n);
  const vx = new Float64Array(n);
  const vy = new Float64Array(n);

  for (let i = 0; i < n; i++) {
    const p = source[i];
    x[i] = p.x;
    y[i] = p.y;
    vx[i] = p.vx;
    vy[i] = p.vy;
  }

  return { x, y, vx, vy };
}
```

This is a whole-collection transformation from records into field arrays, closely related to mapping thinking. It is not simply `source.map(...)` creating one object per element, because the output is **a single structure containing columns**.

### 17.2. Why Use a Loop Instead of Four `map` Calls?

One could write:

```ts
const xs = particles.map((p) => p.x);
const ys = particles.map((p) => p.y);
```

However, if `Float64Array` is needed, additional construction or conversion is required; if reading four fields, four `map` calls create multiple passes and intermediate arrays. A single-pass loop can populate the pre-allocated typed arrays directly.

This is an example where **logical expression** and **physical implementation** do not necessarily match. What matters is that the output is correct and the cost is measured under a real workload.

### 17.3. Notes on Units and Precision

`Float64Array` uses double-precision floats, close to JavaScript's `number` representation. Switching to `Float32Array` can lose precision. For simulation coordinates, rounding error may be acceptable if thresholds are defined; for money or large identifiers, do not reduce precision to save memory without an explicit contract.

Assigning into a typed array can also coerce input values according to runtime rules. Therefore, validate data before changing layout.

### 17.4. ECS, Locality, and SIMD

- **ECS:** systems can iterate over homogeneous component sets. The mapping step from loaded data or configuration into components must preserve types and invariants before storing in the ECS store.
- **Locality:** contiguous data and fields accessed together can help the CPU use cache more effectively.
- **SIMD:** uniform operations across multiple elements may be amenable to vectorization, but using typed arrays or SoA **does not by itself prove** the runtime is using SIMD.
- **Batching:** can reduce data transfer or coordination overhead, though it also incurs buffer memory and latency costs.

If mappings only run once and the data is discarded, layout conversion cost may outweigh loop benefits. If data is reused hundreds of times, that cost may be amortized.

## 18. Time and Memory Complexity

For a dense array of `n` elements, with a callback running in `O(1)` time and producing a fixed-size result, `Array.map` typically has:

\[
T(n) = O(n),\quad S_{\text{output}}(n) = O(n)
\]

This is algorithmic-level analysis. Actual cost depends on:

- Whether the callback performs map lookups, reads nested data, allocates objects, or formats strings.
- Element size and runtime management overhead.
- Whether data resides in cache or requires RAM access.
- Whether GC or continuous allocations occur.
- Whether conversions happen between API representations and computational representations.
- Whether asynchronous I/O or concurrency is involved.
- Whether multiple transformations can be fused in a single pass.

A callback with `O(m)` cost makes the entire mapping approximately `O(nm)`. For example, if each element looks up a SKU name by scanning a catalog of `m` items, cost can approach `O(nm)`; building a lookup `Map` beforehand can substantially change total cost, though Map construction time must also be accounted for.

### 18.1. Do Not Claim `map` Is Always Faster Than `for`

In JavaScript, the speed of `Array.map` versus a `for` loop depends on the engine, data types, callbacks, allocation method, JIT, and load level. `map` often clarifies intent and reduces loop-writing bugs; manual loops can be convenient when:

- Combining multiple steps in a single pass.
- Filling a pre-allocated buffer.
- Stopping early on error.
- Controlling processing order and intermediate value creation.

Benchmark **with identical semantics and identical output** before drawing performance conclusions.

### 18.2. Measure Conversion Cost Too

Suppose we want to optimize W1 = summing over 1 million rows:

| Component | Object Array | SoA After Conversion |
| --- | --- | --- |
| Parse and validate | Must measure | Must measure |
| Layout conversion | May not be needed | Has its own cost |
| Computation loop | Must measure | Must measure |
| Access or update by ID | Must measure | May require an additional index |
| Peak memory | Must measure | Must measure while both representations exist |
| Readability | Evaluate | Evaluate |

If SoA is faster in the computation loop but must be converted on every incoming request, net benefit may be low or negative. Conversely, if built once and scanned many times, columnar layout can pay off. This is why structural decisions must be based on the **lifecycle and access patterns** of the data.

## 19. Designing Testable Mappings

Tests should verify **results**, **invariants**, and **no unintended mutations**, not merely that code runs without crashing.

### 19.1. Essential Test Cases

| Case | Data | Expected |
| --- | --- | --- |
| Two valid lines | SP-01, SP-02 | Two DTOs, in exact order |
| Single-line total | `2 × 15000` | `lineTotalVnd=30000` |
| Empty list | `[]` | If standalone map function, returns `[]`; if order contract forbids empty, decoder rejects |
| Wrong type | `quantity="2"` | Decoder rejects before mapping |
| Out of range | `quantity=-1` | Decoder rejects |
| Zero price | `unitPriceVnd=0` | Line total is 0 if contract allows |
| Upper-bound integer | Per published domain | No loss of precision |
| Identity | Two lines with same SKU | Does not automatically deduplicate |
| Source data | Snapshot before/after map | Unmodified |
| Sparse array | Missing element at a position | Handled or rejected per contract |
| Single-element error | Transform function returns error | Does not silently drop element |
| Nested records | Contains child objects | Do not assume deep copy |

### 19.2. Direct Test Example

```ts
const testLines: readonly OrderLine[] = [
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
];

const before = JSON.stringify(testLines);
const testViews = testLines.map(toOrderLineView);

if (testViews.length !== testLines.length) {
  throw new Error("Map changed element count");
}

if (testViews[0].sku !== "SP-01" ||
    testViews[1].sku !== "SP-02") {
  throw new Error("Map corrupted order");
}

if (testViews[0].lineTotalVnd !== 30000 ||
    testViews[1].lineTotalVnd !== 20000) {
  throw new Error("Incorrect line total calculation");
}

if (JSON.stringify(testLines) !== before) {
  throw new Error("Source data was mutated");
}
```

Comparison via `JSON.stringify` is only appropriate for small examples with simple JSON data and stable field ordering; it is not a general deep-equality check for `Map`, `Set`, circular references, `undefined`, or other runtime types. In real tests, use appropriate assertions/deep-equality helpers.

### 19.3. Property-Based Testing

With automatically generated datasets in valid ranges, you can check:

1. `views.length === lines.length` for dense lists.
2. For every `i`: `views[i].sku === lines[i].sku`.
3. For every `i`: `views[i].lineTotalVnd === lines[i].quantity * lines[i].unitPriceVnd`.
4. Mapping does not mutate source data.
5. Calling the transformation again with the same input and same configuration produces the same output per the contract.
6. Validated data maps into data satisfying the output schema.
7. When errors occur, the error policy is enforced consistently across positions.

If using seeded generated data, record the seed and configuration to reproduce failures. Numeric boundary cases should have dedicated tests because random generation rarely hits exact edges.

## 20. Common Mistakes When Mapping Data

| Mistake | Why It Causes Problems | Remedy |
| --- | --- | --- |
| Casting `unknown as Type` then mapping | Unvalidated data may still be wrong | Parse/validate, construct valid domain models |
| Confusing `map` with `filter` | Element count or result semantics mismatch | Clarify one-to-one transformation vs. selection |
| Using array index as permanent ID | ID changes upon sorting/filtering | Preserve domain identifiers |
| Mutating source objects in callback | Hard to test and creates shared state | Create new results; manage ownership |
| Assuming `{...item}` is a deep copy | Nested objects remain shared | Copy required branches or snapshot |
| Dropping records on transform error silently | Data loss and wrong counts | Per-element `Result` or batch failure |
| Formatting money then using string to compute | Unit errors, parsing and rounding bugs | Compute with domain values, format at boundary |
| `map(async ...)` used directly as values | Output is actually `Promise[]` | `await Promise.all` or concurrency-bounded orchestration |
| One API lookup per element | N+1 requests, high load | Query reference data in batch, build a `Map` |
| Creating many intermediate arrays in hot workloads | Allocation/GC and memory access overhead | Measure, then consider fusion/streaming/buffers |
| Converting numbers to typed arrays before validation | May truncate or misround numbers | Validate range before changing layout |
| Assuming JavaScript arrays are always dense | `map` skips empty slots | Define contract and check for holes |
| Concluding SIMD from using SoA | Lacks execution evidence | Profile/measure on target runtime and hardware |
| Optimizing only the `map` loop, ignoring parse/serialize | Results do not reflect real pipeline | Measure core and end-to-end |

## 21. Practice Exercises

### Exercise 1 — Write a Simple Mapping

Given:

```ts
const celsius = [0, 20, 37];
```

Write a `map` producing Fahrenheit numbers using the formula:

\[
F = \frac{9}{5} C + 32
\]

State the checks required if the data comes from untrusted JSON.

### Exercise 2 — Transform Product Representation

Given the input type:

```ts
type RawProduct = {
  productId: string;
  title: string;
  priceVnd: number;
};
```

Build `ProductCard` with `id`, `label`, and `priceText`; write a function to convert one element, then use `map` on a list. Distinguish data used for monetary calculation from display strings.

### Exercise 3 — `map` or `filter`?

An event list has `status` equal to `"success"` or `"failed"`. The requirement is to produce the name and ID of **only successful events**. Which operations should be used? Why is `map` alone insufficient if the output list must be smaller?

### Exercise 4 — Nested Objects and Shallow Copy

A list of users has `profile.address.city`. Write a mapping creating a new list that changes the city in the output records without mutating the original records. Explain why spreading only the outer object is insufficient.

### Exercise 5 — Per-Element Error Handling

A batch has four strings representing quantities: `["2", "0", "abc", "5"]`. The decoder contract allows positive integer strings written in ASCII decimal digits, rejecting `0`. Design a `map` returning `Result<number>` for each element while preserving positions. Which results are accepted and which are rejected?

### Exercise 6 — Async Map and Concurrency Limits

An array of 50,000 product IDs needs names fetched from an API. Why can `Promise.all(ids.map(fetchProduct))` cause problems? Propose a strategy using batching, concurrency limits, and preserving the link between input IDs and results/errors.

### Exercise 7 — Performance Analysis

Solution A uses `Array.map` to create DTOs and then scans to compute a sum. Solution B converts to typed arrays first and uses a loop. List the costs that must be measured for a fair comparison, and state the conditions under which B could be beneficial.

### Exercise 8 — Pipeline Correctness

You have an event stream that must preserve ordering per `cartId`. One event cannot be transformed into the new model. May you drop that event and map subsequent events? Propose a way to preserve consistency and an error-tracking mechanism.

<details>
<summary>Answer Hints</summary>

**Exercise 1.**

```ts
const fahrenheit = celsius.map((c) => c * 9 / 5 + 32);
// [32, 68, 98.6]
```

If data comes from JSON, verify it is an array and each element is a finite number within the expected range before transforming.

**Exercise 2.** Define `toCard(product)` returning `{id: product.productId, label: product.title, priceText: ...}`, then `products.map(toCard)`. Keep `priceVnd` as a number in the domain model whenever monetary calculations are still needed.

**Exercise 3.** Use `events.filter(e => e.status === "success").map(e => ({id:e.id,name:e.name}))`. `filter` changes the element count; `map` changes the shape of the kept elements.

**Exercise 4.** Copy both the `profile` and `address` branches, e.g. `{...u, profile:{...u.profile,address:{...u.profile.address,city:"Da Nang"}}}`. Spreading only `u` still shares references to nested objects.

**Exercise 5.** `"2"` and `"5"` are valid; `"0"` is out of range; `"abc"` has an invalid format. Use `/^[0-9]+$/` combined with conversion, `Number.isSafeInteger` check, `> 0` check, and preserve `index` in the result.

**Exercise 6.** 50,000 concurrent promises can overload the API and RAM. Batch IDs if the API supports it, bound in-flight requests, add timeouts and bounded retries, record results by `id` or index, and distinguish transient errors from invalid data errors.

**Exercise 7.** Measure parse, validate, DTO allocation cost, conversion cost, core scan, allocations/GC, peak memory, updates, numeric precision, and end-to-end latency. B can help when scanned multiple times or on large datasets where contiguous layout matches access patterns.

**Exercise 8.** Do not arbitrarily drop an event when subsequent state depends on it. Pause the partition by `cartId`, quarantine the failing message, replay after fixing/deploying the decoder, and use event IDs to avoid duplicating side effects.

</details>

## 22. Pre-Production Checklist for Mapping

- [ ] I have described the **input** types and invariants.
- [ ] I know where external data is parsed/validated.
- [ ] I have defined the **output** types, semantics, and units.
- [ ] I know whether `map` preserves count and order as required.
- [ ] I do not use indices as business identifiers when order can change.
- [ ] I have specified per-element vs. whole-batch error handling.
- [ ] I know whether callbacks have side effects or mutate source objects.
- [ ] I have reviewed reference sharing when outputs contain nested objects.
- [ ] I have controlled integer bounds, precision, and formatting rules.
- [ ] I have accounted for reference-data lookup and I/O costs.
- [ ] For large datasets, I have considered streaming, batching, or concurrency limits.
- [ ] If optimizing with SoA/ECS/SIMD, I have measured the workload and preserved semantics.

## 23. Glossary and Conclusion

- **Mapping:** applying a transformation rule to each element and producing a corresponding result representation.
- **Element transform:** a function that accepts one element and returns a new element representation.
- **DTO (*Data Transfer Object*):** a data structure used to transfer data across layers/services, often differing from the domain model.
- **Pure function:** produces the same result for the same input within a defined scope, causing no observable side effects.
- **Immutability:** not mutating created values; distinct from having only TypeScript `readonly` declarations.
- **Shallow copy:** copies the outer layer while potentially sharing nested objects.
- **Cardinality:** the number of elements in the input/output sets of the operation under consideration.
- **Filter / FlatMap / Reduce:** respectively filtering, mapping that can produce zero or more elements then flattening, and accumulating.
- **Result:** a return type that explicitly represents success or failure.
- **Eager / Lazy:** producing the entire result immediately or producing values on demand.
- **Streaming map:** transforming data incrementally over a stream without necessarily retaining the full output.
- **Backpressure:** regulating data production rate when the consumer cannot keep up.
- **AoS / SoA:** organizing data by records or by individual field columns.
- **ECS:** the Entity–Component–System model for entity data and processing systems.
- **Locality:** how closely accessed data resides in memory, affecting CPU cache usage.
- **SIMD:** a mechanism where one instruction processes multiple elements, requiring specific conditions and execution evidence.

**Conclusion:** Element-wise mapping is a foundational tool for separating **source representations** from **representations serving a new purpose**. A reliable mapping starts from contracted inputs, explicitly states the transformation rule, preserves required invariants, and reports errors under a transparent policy. When datasets grow large, you can transition from `Array.map` to batch processing, streaming, or specialized memory layouts, while verifying that both business semantics and correctness remain intact before evaluating performance gains.
