# Processing Functions Taking Explicit Data and Returning Explicit Results

In the **Separating Data and Processing** chapter of **Data-Oriented Programming (DOP)**, one of the most important habits is designing functions so readers can immediately answer two questions: **what data does the function need to run?** and **after running, what result does the caller receive?**

Instead of letting logic depend on global variables, hidden object state, system time, or I/O operations interleaved within calculations, we pass required inputs as parameters and represent outputs via return values with clear contracts. Doing so helps **trace data flow, test, control state changes, and reuse code**. When processing large datasets, the same mindset also helps identify which parts should run in batches, on contiguous buffers, or be handed to a system in **ECS**. However, choosing data representations and memory optimizations must still be grounded in the actual workload.

## 1. What Does "Explicit" Mean in a Function Contract?

A processing function with explicit inputs and outputs typically exhibits the following characteristics:

- **Declared inputs:** parameters specify the data to read, applicable policies, and required context. Callers do not have to know about a secret variable elsewhere.
- **Described outputs:** the return type conveys the result, not-found status, or expected errors. When there are multiple results, a structure with named fields is usually easier to understand than a positional array.
- **Clear contracts and invariants:** data types, measurement units, validity conditions, edge cases, and error handling can all be inspected.
- **Identified side effects:** if a function must write data, emit events, or mutate a buffer, the documentation and API make that behavior explicit.
- **Traceable data ownership:** it is clear which parameters are read-only, which data is newly created, and which parts may be mutated in place.

This is a **design guideline**, not a rule that "every function must be pure" or "every function must return an object." Functions that coordinate I/O are still necessary; the goal is to place them at clearly recognizable boundaries.

### Data Flow Illustration

```mermaid
flowchart LR
    A["Input data with contract"] --> B["Validate / normalize"]
    P["Injected policy, context"] --> C["Processing function"]
    B --> C
    C --> D["Explicit result"]
    D --> E["Storage / HTTP / UI<br/>at side-effect boundary"]
```

The flow above fits DOP because data can be represented as records, collections, or domain types, while processing code resides in separate functions. Data contracts help callers know **which inputs are valid** and **which outputs may appear**.

## 2. Identifying Hidden Dependencies and Outputs

Consider two ways of describing a function:

```ts
// Design that is hard to reason about: dependencies and outputs sit outside parameters/return value.
let currentTaxRate = 0.08;
let latestTotal = 0;

function calculateTotalHidden(subtotal: number): void {
  latestTotal = Math.round(subtotal * (1 + currentTaxRate));
}

calculateTotalHidden(100_000);
console.log(latestTotal); // 108_000, if currentTaxRate is still 0.08
```

Here, the function name sounds like it performs a calculation, yet its contract hides that:

1. The function **reads** `currentTaxRate`, which can change elsewhere.
2. The function **writes** to the shared variable `latestTotal`.
3. The `void` return type tells the caller nothing about the calculation result.
4. Two calls with the same `subtotal` may produce different values if the tax rate changes; concurrent calls can also interfere with shared state.

The first refactoring is to bring dependencies and outputs onto the function interface:

```ts
function calculateTotal(
  subtotalCents: number,
  taxRate: number
): number {
  return Math.round(subtotalCents * (1 + taxRate));
}

const totalCents = calculateTotal(100_000, 0.08); // 108_000
```

The second function neither reads nor writes global variables; the tax policy is passed as a parameter and the result is returned directly. This simple example **does not yet include full data validation and rounding rules**; the next section builds a contract suited to a realistic problem.

### Common Forms of Hidden Dependencies

| Hidden dependency or output | Manifestation in code | How to handle |
|---|---|---|
| Global configuration | Function reads mutable config variables | Pass policy/config snapshot into the function |
| Current time | Calling `Date.now()` inside business calculations | Pass `nowMs` or a timestamp obtained externally |
| Random number generation | Calling `Math.random()` mid-rule | Pass generated values or a generator with an explicit contract |
| Internal object state | Function reads/writes mutable fields absent from signature | Pass state data in and return new state/results |
| I/O | Function directly calls database, HTTP, email, or files | Separate data retrieval/persistence from core computation |
| Logging/metrics | Calculation writes logs in many places | Move logging to the orchestrator or declare dependencies explicitly |
| Mutating input data | Calling `sort()`, `push()` on caller-supplied arrays | Return copies or state an explicit mutation contract |
| Masked expected errors | Returning `undefined` or throwing arbitrary exceptions | Use result union types or consistent error conventions |

Explicit dependencies **do not mean** every function takes a huge list of loose parameters. When values form a single concept, group them into a record with clear field names.

## 3. Defining Meaningful Input and Output Data

For an order-pricing example, at least three data groups should be distinguished:

1. **Order data:** list of items, quantities, unit prices.
2. **Pricing policy:** discount, tax, shipping fee.
3. **Result:** subtotal, discount amount, tax, shipping fee, final total.

To illustrate the principle of **no ambiguity in units**, use integers of the smallest currency unit (`cents`) and percentage rates in **basis points** (bps), where 10,000 bps equals 100%. For example, a 10% discount is 1,000 bps.

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;        // positive integer
  unitPriceCents: number;  // non-negative integer
}>;

type PricingPolicy = Readonly<{
  discountBps: number;      // 0..10_000
  taxBps: number;           // 0..10_000 in this illustrative example
  shippingCents: number;   // non-negative integer
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxableCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

type PricingErrorCode =
  | "EMPTY_ORDER"
  | "INVALID_LINE"
  | "INVALID_POLICY"
  | "AMOUNT_OVERFLOW";

type PricingResult =
  | Readonly<{ ok: true; value: Quote }>
  | Readonly<{ ok: false; code: PricingErrorCode; message: string }>;
```

At the API level, this structure shows:

- Every monetary amount has an **explicit unit**, reducing the risk of mixing amounts and rates.
- All values controlling the calculation live in `PricingPolicy`.
- The success result has **specific field names** and does not require callers to read global variables.
- Errors are represented as **a typed branch**; callers must check `ok` before accessing `value`.

**Note:** TypeScript's `Readonly` only protects at the type-checking level and does not automatically deep-freeze nested structures. Execution code must still validate data at the boundary if inputs come from the network, files, or untrusted code.

## 4. Complete Example: Calculating a Quote from Explicit Inputs

The function below takes **order lines** and a **policy**. It checks expected errors, computes the result, and returns a `PricingResult`. Illustrative business rules: compute subtotal, subtract discount rounded to cents, calculate tax on the post-discount amount, and finally add **non-taxable** shipping.

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type PricingPolicy = Readonly<{
  discountBps: number;
  taxBps: number;
  shippingCents: number;
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxableCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

type PricingErrorCode =
  | "EMPTY_ORDER"
  | "INVALID_LINE"
  | "INVALID_POLICY"
  | "AMOUNT_OVERFLOW";

type PricingResult =
  | Readonly<{ ok: true; value: Quote }>
  | Readonly<{ ok: false; code: PricingErrorCode; message: string }>;

function calculateQuote(
  lines: ReadonlyArray<OrderLine>,
  policy: PricingPolicy
): PricingResult {
  if (lines.length === 0) {
    return { ok: false, code: "EMPTY_ORDER",
      message: "Order has no items" };
  }

  if (
    !Number.isInteger(policy.discountBps) ||
    policy.discountBps < 0 || policy.discountBps > 10_000 ||
    !Number.isInteger(policy.taxBps) ||
    policy.taxBps < 0 || policy.taxBps > 10_000 ||
    !Number.isSafeInteger(policy.shippingCents) ||
    policy.shippingCents < 0
  ) {
    return { ok: false, code: "INVALID_POLICY",
      message: "Invalid pricing policy" };
  }

  let subtotalCents = 0;
  for (const line of lines) {
    if (
      line.sku.trim().length === 0 ||
      !Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      return { ok: false, code: "INVALID_LINE",
        message: "An order line is invalid" };
    }

    const lineTotal = line.quantity * line.unitPriceCents;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalCents + lineTotal)) {
      return { ok: false, code: "AMOUNT_OVERFLOW",
        message: "Total amount exceeds safe integer limit" };
    }
    subtotalCents += lineTotal;
  }

  const discountCents =
    Math.round(subtotalCents * policy.discountBps / 10_000);
  const taxableCents = subtotalCents - discountCents;
  const taxCents = Math.round(taxableCents * policy.taxBps / 10_000);
  const totalCents = taxableCents + taxCents + policy.shippingCents;

  if (
    !Number.isSafeInteger(discountCents) ||
    !Number.isSafeInteger(taxCents) ||
    !Number.isSafeInteger(totalCents)
  ) {
    return { ok: false, code: "AMOUNT_OVERFLOW",
      message: "Result exceeds safe integer limit" };
  }

  return {
    ok: true,
    value: {
      subtotalCents,
      discountCents,
      taxableCents,
      taxCents,
      shippingCents: policy.shippingCents,
      totalCents,
    },
  };
}

const lines: OrderLine[] = [
  { sku: "BOOK-A", quantity: 2, unitPriceCents: 120_000 },
  { sku: "BOOK-B", quantity: 1, unitPriceCents: 50_000 },
];

const policy: PricingPolicy = {
  discountBps: 1_000, // 10%
  taxBps: 800,        // 8%
  shippingCents: 15_000,
};

const result = calculateQuote(lines, policy);
if (result.ok) {
  console.log(result.value);
  // subtotalCents: 290000
  // discountCents: 29000
  // taxableCents: 261000
  // taxCents: 20880
  // shippingCents: 15000
  // totalCents: 296880
} else {
  console.error(result.code, result.message);
}
```

The function can be called in a test with fixed data. Two calls with **the same input values** produce the same output, provided nothing else mutates the inputs while the function executes. It does not need a global tax variable, system clock, database, or shared memory to make a decision.

The code above illustrates an explicit contract, **not a production-ready pricing library**. At large monetary scales, intermediate floating-point multiplications can hit IEEE 754 precision limits even when the final result fits within safe integers; legal rounding rules and real-world taxes are also more complex. Financial systems should consider exact integer arithmetic (such as `bigint` or decimal libraries), maximum value domains, and step-by-step rounding rules.

### Why Also Separate Errors into Contracted Outputs?

Functions frequently encounter **expected** errors caused by input data: empty orders, negative quantities, invalid policies, or overflow values. A discriminated result shape using the `ok` field allows callers to handle errors as data:

```ts
const invalid = calculateQuote([], policy);

if (!invalid.ok) {
  // Can map code to an API response code or UI message.
  console.log(invalid.code); // "EMPTY_ORDER"
}
```

This **does not mean prohibiting exceptions**. Unexpected programming, resource, or infrastructure errors can be handled with appropriate exception/monitoring mechanisms. Consistently define which error types belong to the result contract and which belong to operational failures.

## 5. Separating Computation from External Communication

Computation and I/O have different responsibilities. A real ordering system must accept HTTP requests, authenticate, read price tables, calculate quotes, persist state, and send responses. **There is no need to cram all of that into the quote calculation function**.

We can divide it into:

| Processing layer | Role | Example |
|---|---|---|
| **Ingestion** | Decode, authenticate caller, normalize external data | Receive JSON, validate required fields |
| **Transformation logic** | Receive explicit data, apply business rules, produce results | `calculateQuote(lines, policy)` |
| **Orchestration** | Call components in order; decide whether to persist or return errors | Load policy, calculate quote, call storage |
| **Side effects** | Interact with databases, network, logs, email, files | Save quote, emit events, return HTTP response |

```mermaid
flowchart TD
    A["HTTP / Queue / CLI"] --> B["Parse and validate"]
    B --> C["Load required data/policy<br/>I/O"]
    C --> D["calculateQuote<br/>Data-driven logic"]
    D --> E{"Valid result?"}
    E -->|"No"| F["Map error and return response"]
    E -->|"Yes"| G["Persist and emit result<br/>I/O"]
```

Example of orchestrating a pure calculation function with an external save operation:

```ts
type QuoteStore = {
  save(quote: Quote): Promise<void>;
};

async function createAndSaveQuote(
  lines: ReadonlyArray<OrderLine>,
  policy: PricingPolicy,
  store: QuoteStore
): Promise<PricingResult> {
  const result = calculateQuote(lines, policy);
  if (!result.ok) return result;

  await store.save(result.value); // Side effect is visible in orchestration code.
  return result;
}
```

This example assumes `QuoteStore` and the types were defined earlier. The orchestration function is **no longer pure** because it writes data, yet the write operation is **explicit in the API via a dependency** and placed after the calculation succeeds. I/O errors from `save` may reject the Promise; production systems need additional contracts for storage errors, idempotency, and transaction state.

**A common misconception:** "passing the database as a parameter" does not make a function pure. It only makes **the dependency visible**. To keep calculations easy to reason about, pass already-read data into the calculation function and keep the database in the orchestration layer.

## 6. Time, Randomness, and Configuration Are Also Input Data

Many calculations look like they have complete parameters yet still read dependencies outside their signature:

```ts
// Result varies with the system clock; dependency is hidden.
function isExpiredHidden(expireAtMs: number): boolean {
  return Date.now() >= expireAtMs;
}

// Comparison timestamp is passed in, easy to re-test past scenarios.
function isExpired(expireAtMs: number, nowMs: number): boolean {
  return nowMs >= expireAtMs;
}

console.log(isExpired(2_000, 1_999)); // false
console.log(isExpired(2_000, 2_000)); // true
```

If rules depend on holidays, time zones, policy versions, or random choices, pass the **required values or policies** into the function. For instance, the orchestrator reads the clock once and passes it down to all steps, ensuring every step evaluates against **the same point in time**.

For random data, depending on the goal, you can either pass pre-generated values or pass a stateful generator. The second approach makes the dependency visible but **does not create purity**; to reproduce results, you must manage the seed/generator state and call order.

## 7. Do Not Mutate Inputs Arbitrarily: Distinguish "Read" and "Write"

An understandable function must clarify write permissions on data. For example:

```ts
// Has side effect: sort() mutates the caller's array directly.
function sortScoresInPlace(scores: number[]): void {
  scores.sort((a, b) => a - b);
}

// Returns new result: does not mutate original array.
function sortedScores(scores: ReadonlyArray<number>): number[] {
  return [...scores].sort((a, b) => a - b);
}

const original = [9, 3, 5];
const ordered = sortedScores(original); // [3, 5, 9]
console.log(original);                  // [9, 3, 5]
```

In the version that returns a new array, the caller knows the result is in `ordered` and the input was not modified. This approach can cost extra copying and allocation. When processing large data, in-place mutation can still be reasonable if the function **explicitly declares ownership and side effects**, such as via the name `sortScoresInPlace` or a dedicated output buffer type.

Note that `ReadonlyArray<T>` in TypeScript restricts write operations via **static typing**, not absolute runtime protection. If `T` is an object with mutable fields, `ReadonlyArray<T>` does not automatically lock the inner objects either.

### Non-Mutating Inputs vs. Pure Functions: Related but Not Identical

- **Not mutating inputs** is a specific property.
- **A pure function** additionally requires that its output and behavior depend solely on its inputs, with no observable side effects. A function that does not mutate an array but reads the clock or calls an API is still impure.
- **Explicit dependencies** help manage side effects, but do not automatically guarantee the absence of side effects.
- **Explicit outputs** do not necessarily require allocating new objects; an output can be a number, string, union, record, or a clearly declared output buffer.

## 8. Combining with Batch Processing, SoA, ECS, and SIMD

DOP aims for **clear data meaning and explicit transformations**; DOD further examines **where data lives and how the CPU accesses it**. In a task updating hundreds of thousands of entities, we can still maintain clear processing boundaries even when using high-performance buffers.

Suppose movement only requires coordinates and velocity. A columnar data contract:

```ts
type MotionInput = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

type PositionOutput = Readonly<{
  x: Float32Array;
  y: Float32Array;
}>;

function advanceBatch(
  input: MotionInput,
  deltaSeconds: number
): PositionOutput {
  const { x, y, vx, vy } = input;
  const count = x.length;
  if (
    y.length !== count || vx.length !== count || vy.length !== count ||
    !Number.isFinite(deltaSeconds) || deltaSeconds < 0
  ) {
    throw new Error("Invalid sizes or time step");
  }

  const nextX = new Float32Array(count);
  const nextY = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    nextX[i] = x[i] + vx[i] * deltaSeconds;
    nextY[i] = y[i] + vy[i] * deltaSeconds;
  }
  return { x: nextX, y: nextY };
}

const positions = advanceBatch({
  x: Float32Array.from([10, 20]),
  y: Float32Array.from([5, 8]),
  vx: Float32Array.from([2, -1]),
  vy: Float32Array.from([0, 3]),
}, 0.5);

console.log([...positions.x]); // [11, 19.5]
console.log([...positions.y]); // [5, 9.5]
```

The function's contract **takes component arrays as input** and outputs new coordinates. It does not modify input data, and index-based processing corresponds to matching elements of the same entity. The **SoA** layout can improve locality when scanning the same fields across a large number of entities, while batching helps reduce repeated function-call overhead. However, each call still **allocates two result arrays**, which can be expensive if done every frame. Moreover, typed arrays remain externally mutable memory regions, so ownership and concurrent access must be controlled.

### When Updating Reusable Buffers Is Needed

If profiling shows output allocation is a major cost, you can provide an explicit caller-owned **output buffer**:

```ts
function advanceInto(
  input: MotionInput,
  deltaSeconds: number,
  output: PositionOutput
): PositionOutput {
  const count = input.x.length;
  if (
    input.y.length !== count ||
    input.vx.length !== count ||
    input.vy.length !== count ||
    output.x.length !== count ||
    output.y.length !== count ||
    !Number.isFinite(deltaSeconds) ||
    deltaSeconds < 0
  ) {
    throw new Error("Invalid motion data");
  }

  // Contract: output must not alias memory with input.
  // Caller must guarantee this constraint.
  for (let i = 0; i < count; i++) {
    output.x[i] = input.x[i] + input.vx[i] * deltaSeconds;
    output.y[i] = input.y[i] + input.vy[i] * deltaSeconds;
  }
  return output;
}
```

`advanceInto` **has an intentional side effect**: writing into `output.x` and `output.y`. Explicitness lies in **the function signature and ownership contract**, not in claiming it is a pure function. If the typed arrays are views over the same `ArrayBuffer` or modified concurrently by multiple tasks, dedicated aliasing checks or partitioning rules are needed; the example only documents the contract condition without verifying non-overlap at runtime.

In **ECS**, a system can take `Position` and `Velocity` components (plus time-step state) as inputs, then write position buffers according to ownership rules. **Batching** and **SIMD** can be considered when access patterns and operations fit; typed arrays/SoA **do not automatically prove JavaScript code uses SIMD**. Benchmark on real data while accounting for numeric precision, memory, and data-reorganization costs.

## 9. Designing Function APIs for Readability and Pipeline Composition

Several decisions are often helpful:

| Decision | Suggestion | Reason |
|---|---|---|
| Multiple semantically grouped parameters | Use a record type with named fields | Harder to mix up units or parameter order |
| Multi-field outputs | Return a concrete record | Callers pick the exact fields needed |
| Potentially absent results | Choose union, `null`, or `Option` by convention | Avoids ambiguous missing states |
| Expected data errors | Return a `Result` distinguishing success/failure | Easy to map errors and write tests |
| Reading external data | Separate in I/O layer, pass validated data to logic | Easy to swap data sources and test |
| In-place updates | Name clearly, state writable regions and ownership | Prevents unexpected mutation |
| Function doing too much | Split into normalization, computation, and orchestration steps | Each step has a small contract, easy to change |

Example of three small functions composable into a pipeline:

```ts
type Measurement = Readonly<{ value: number; valid: boolean }>;
type Summary = Readonly<{ count: number; mean: number | null }>;

function selectValid(
  samples: ReadonlyArray<Measurement>
): Measurement[] {
  return samples.filter((sample) =>
    sample.valid && Number.isFinite(sample.value)
  );
}

function summarize(samples: ReadonlyArray<Measurement>): Summary {
  const sum = samples.reduce((total, sample) => total + sample.value, 0);
  return {
    count: samples.length,
    mean: samples.length === 0 ? null : sum / samples.length,
  };
}

function summarizeValid(
  samples: ReadonlyArray<Measurement>
): Summary {
  return summarize(selectValid(samples));
}

const summary = summarizeValid([
  { value: 10, valid: true },
  { value: 100, valid: false },
  { value: 20, valid: true },
]);
console.log(summary); // { count: 2, mean: 15 }
```

This flow is easy to explain: `selectValid` takes a list and returns a filtered list; `summarize` takes a list and returns an aggregated summary; `summarizeValid` coordinates the two transformations. **The precondition of `summarize`** is that the input list already contains values ready to aggregate; in the example, the previous step is responsible for filtering invalid entries. If processing millions of elements, filtering and accumulation can be fused into **a single loop** to avoid allocating temporary arrays. The input/output contract stays preserved even if the implementation changes.

## 10. Contract-Based Testing: Same Inputs, Verifiable Outputs

For calculation functions with explicit inputs, tests do not need to boot a database, attach complex mocks, or tweak global variables:

```ts
// Definitions for calculateQuote, lines, and policy are from section 4.
const validResult = calculateQuote(lines, policy);
if (!validResult.ok || validResult.value.totalCents !== 296_880) {
  throw new Error("Incorrect quote value");
}

const emptyResult = calculateQuote([], policy);
if (emptyResult.ok || emptyResult.code !== "EMPTY_ORDER") {
  throw new Error("Empty order must return defined error");
}
```

Test groups typically include:

1. **Typical valid cases:** correct output for a specific policy.
2. **Boundaries:** empty list, zero quantity, 0% and 100% discounts, timestamps right at boundaries.
3. **Invalid data:** `NaN`, `Infinity`, negative values, wrong units, missing fields after parsing.
4. **Rounding and precision rules:** fractional cents cases, numeric representation limits.
5. **Input immutability:** verify original data after the call if the contract promises no mutation.
6. **Side effects at boundaries:** test orchestrators with a fake store, verifying persistence only happens when calculation succeeds; handle I/O errors separately.

Pure functions enable input–output testing, but **do not guarantee the code is bug-free**. Contracts must still be clear, and tests must reflect real rules rather than merely mirroring the implementation.

## 11. Pitfalls to Avoid

**"Putting everything into a `context` parameter is explicit."** Not necessarily. An object holding dozens of services and mutable state can mask real dependencies. Prefer passing only the data/capabilities the function actually needs.

**"A function that returns data is automatically pure."** False. A function that returns an object while writing to a database or mutating a global variable still has side effects. Explicit output and purity are two distinct properties.

**"DOP cannot be used when performance is needed."** False. You can express contracts at boundaries, separate processing logic, and then use clearly owned buffers and batch transformations in hot paths. Profiling determines where trading copies for speed is worthwhile.

**"The more small functions, the better."** Not entirely. Splitting functions clarifies responsibilities, but too many wrapper layers that add no value can obscure the control flow and increase intermediate allocations. Split by **contract and purpose**, not by a fixed line count.

**"Static types already guarantee valid data."** Not true for external data and many runtime limits. Validate schemas, invariants, value ranges, and data coming from I/O before passing them to domain functions.

**"Every error must be a Result."** Not an absolute requirement. Distinguish expected data errors from programming or infrastructure failures, and pick a consistent convention so callers know how to handle them.

## 12. Applied Exercises

### Scenario A — Expiration Rules

A discount-code validation function currently calls `Date.now()` and reads a `currentCampaign` variable. Propose a testable function signature.

> **Hint:** Take the code data, validated campaign policy, and `nowMs` passed from the orchestration layer; return a result type explicitly stating valid, expired, or invalid. Test right at boundary timestamps without manipulating the system clock.

### Scenario B — Sensor Processing

A function receives 1 million measurements yet filters, computes the average, writes logs, and sends alert emails all at once. What should be separated?

> **Hint:** Separate data validation/normalization, aggregation, and alert decisions into data-processing logic. Move logging and email sending to the orchestration layer. If `filter().map().reduce()` creates too many temporary arrays, use a single aggregation loop over contiguous buffers while still returning explicit results.

### Scenario C — Updating Positions in ECS

A system updates coordinates in place to reduce allocations. Does this violate "processing functions taking explicit data and returning explicit results"?

> **Hint:** Not necessarily. Declare the input components/buffers, outputs permitted to mutate, time step, ownership, and synchronization requirements. Output state can be passed via caller-managed output buffers; document side effects explicitly even though the function is not pure.

## Conclusion

**Processing functions taking explicit data and returning explicit results** turn processing flows from hidden dependencies into readable, testable, and verifiable contracts. DOP encourages clear data representations, separating processing from data models, and limiting shared mutation; when DOD optimizations are needed, the same explicit-contract principle applies to **columnar arrays, batch processing, ECS, and controlled output buffers**, enabling locality or SIMD where tools fit. The core idea is **knowing exactly which data enters, which results leave, and which state regions may change**, then using proper tests alongside benchmarks to choose the implementation.
