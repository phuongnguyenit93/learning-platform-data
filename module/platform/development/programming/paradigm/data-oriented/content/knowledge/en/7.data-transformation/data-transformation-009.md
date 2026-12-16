# Composing Small Transformations into a Processing Pipeline

## Learning Objectives

After this lesson, you will be able to:

1. Explain **function composition** (*function composition*) and why chaining small transformations creates readable, testable data pipelines.
2. Specify **input, output, invariant, and error** contracts for each stage, instead of writing one large function mixing validation, conversion, computation, and I/O.
3. Apply `map`, `filter`, `reduce`, `flatMap`, `pipe`, and `Result` appropriately; distinguish composing pure transformations from orchestration with external effects.
4. Build a TypeScript pipeline from raw order data to a quote: **structure check → conversion → business rules → calculation → formatting output**.
5. Design error-handling policies per stage, per record, and per batch; know when to fail fast versus when to collect errors.
6. Recognize the costs of intermediate arrays, copies, and repeated passes; know when streaming, batching, fusion, locality, SoA, or SIMD are worth considering.

## 1. From One Monolithic Function to Independently Understandable Steps

A system receives order data from an API. To return a quote, it must validate the payload, convert string quantities to integers, verify products are active, fetch trusted unit prices, calculate totals, and build a response.

If all of this lives in a single multi-hundred-line `processOrder` function, it becomes very hard to tell:

- Which values are already validated and which are still raw input?
- Is some step secretly reading globals or calling a database?
- When a line fails, which stage is responsible for returning the error code?
- Does changing response formatting require editing pricing logic?
- Does re-running the exact calculation in a test require spinning up external systems?

An approach aligned with **Data-Oriented Programming (DOP)** makes transformations **visible through the data flowing across each step**:

```mermaid
flowchart LR
    A["Raw input<br/>unknown"] --> B["Structure<br/>check"]
    B --> C["Conversion<br/>and normalization"]
    C --> D["Apply<br/>domain rules"]
    D --> E["Calculation"]
    E --> F["Format<br/>output"]
```

Each step accepts a clearly typed data structure and produces a contracted result type. The whole pipeline reads like a sentence: **"From a raw request, validate then convert, verify rules, calculate, and present."**

This lesson focuses on **composing small transformations**, which does not imply every system needs five layers or five services. A small codebase can keep these functions in the same module, provided data boundaries and responsibilities stay clear.

## 2. Core Concepts: Transformation Functions and Composition

A data transformation typically has the form:

\[
f: A \rightarrow B
\]

It takes a value of type \(A\) and returns a value of type \(B\). If there is a second function:

\[
g: B \rightarrow C
\]

then we can **compose** them to produce:

\[
g \circ f: A \rightarrow C,\qquad
(g\circ f)(x)=g(f(x))
\]

Crucial requirement: **the output type of the previous step must be compatible with the input type of the next step**. When incompatible, add an explicit conversion step rather than silently casting types.

### 2.1. Simple TypeScript Example

```typescript
function trimText(value: string): string {
  return value.trim();
}

function toUppercase(value: string): string {
  return value.toUpperCase();
}

function addSkuPrefix(value: string): string {
  return "SKU-" + value;
}

const rawSku = "  book-01  ";

const normalized = addSkuPrefix(
  toUppercase(trimText(rawSku))
);

console.log(normalized); // "SKU-BOOK-01"
```

Each of the three functions has one responsibility. Reading from inside out shows the order **trim → uppercase → add prefix**.

Note: normalizing a real SKU should not arbitrarily uppercase or prepend prefixes unless the identifier contract permits it. This is purely an example illustrating string composition.

### 2.2. Using `pipe` to Express Left-to-Right Order

A simple helper for three transformations:

```typescript
function pipe3<A, B, C, D>(
  input: A,
  first: (value: A) => B,
  second: (value: B) => C,
  third: (value: C) => D
): D {
  return third(second(first(input)));
}

const normalizedSku = pipe3(
  "  book-01  ",
  trimText,
  toUppercase,
  addSkuPrefix
);

console.log(normalizedSku); // "SKU-BOOK-01"
```

With `pipe`, code reads **input → step 1 → step 2 → step 3**, matching how we read data-flow diagrams. Many libraries provide `pipe` overloads or generics supporting arbitrary step counts; this helper intentionally fixes three steps to keep type checking straightforward.

### 2.3. Three Properties to Remember

- **Order can change the output.** `trimText(toUppercase(x))` yields the same output as `toUppercase(trimText(x))` here, whereas "round then multiply" and "multiply then round" can diverge.
- **Composition of pure functions is associative** without changing results: \((h\circ g)\circ f=h\circ(g\circ f)\), given deterministic functions with no unintended side effects.
- **Correctness of each individual function does not prove the pipeline is correct.** Step-to-step contracts, end-to-end invariants, and error handling must still be verified.

Splitting functions should not become an end in itself. A one-line helper is worth extracting only when it gives a meaningful name, enables reuse, isolates a rule, or clarifies a boundary.

## 3. Designing a Pipeline from Data Contracts

Before implementing, define the **data shape at every stage**. For an order-quoting API, we can draw up this table:

| Stage | Input | Output | Responsibility |
|---|---|---|---|
| 0. Ingestion | Untrusted JSON/file/message | `unknown` | Parsed at adapter, schema not yet guaranteed |
| 1. Structure check | `unknown` | `RawOrder` or error | Required fields exist with expected basic types |
| 2. Conversion | `RawOrder` | `NormalizedOrder` or error | Quantity strings converted to safe integers, normalization rules applied |
| 3. Domain checks | `NormalizedOrder` and catalog snapshot | `PricedOrder` or error | SKUs exist/active, valid quantities, trusted prices |
| 4. Calculation | `PricedOrder` | `Quote` or error | Compute line totals, order total, overflow checks |
| 5. Presentation | `Quote` | `QuoteDto` | Data formatted for client response, no I/O effects |

**Naming types by trust level** reduces the risk of calling the wrong function: a `RawOrder` does not yet hold usable integers; a `PricedOrder` carries prices from a trusted source; a `QuoteDto` is the output for consumers.

In data-oriented design, data types usually do not need to own all behavior. Standalone functions express processing steps while modules and factories enforce invariants.

### 3.1. Contracts Are Stronger Than "Just Types"

For example, `quantity: number` does not say whether it is an integer, negative, bounded, or in what unit. `unitPriceVnd: number` says nothing about precision or price origin.

The contract should state:

- `quantityText` at the boundary is a decimal digit string, allowing outer whitespace trimming but rejecting exponents or decimals.
- `quantity` after conversion is a non-negative safe integer; domain rules require 1 to 100 per line.
- SKU is a non-empty string after trimming, never duplicated within the same order.
- Unit price is a non-negative VND integer from a validated catalog, never a client-supplied price.
- Total amount must stay within the safe integer range. Production payment systems may require `bigint` or decimal libraries plus explicit tax/rounding rules.

**Every stage must honor its promise to the next stage.** If a converter returns `quantity = NaN` and casts it as `number`, downstream stages still fail silently even though the compiler stays silent.

## 4. Handling Errors When Composing: From `A → B` to `A → Result<B>`

Functions do not always succeed. Parsing can reject payloads; the catalog may lack a SKU; totals can overflow limits. Rather than throwing exceptions for every expected failure, represent outcomes explicitly:

\[
f: A \rightarrow \operatorname{Result}(B, E)
\]

Where the outcome is either **success containing \(B\)** or **failure containing \(E\)**.

If the second step takes `B` and returns `Result<C>`, composition must:

- When step 1 succeeds: pass `B` to step 2.
- When step 1 fails: **skip** step 2 and preserve the error details.

This operation is commonly called **`flatMap`**, **`bind`**, or **`andThen`** on a `Result` type.

### 4.1. Difference Between `map` and `andThen`

| Combinator | Passed Function | Result | When to Use |
|---|---|---|---|
| `mapResult(result, f)` | `f: A → B` | `Result<B>` | Transform the success value when `f` cannot fail |
| `andThen(result, f)` | `f: A → Result<B>` | `Result<B>` | Next step can fail and should short-circuit the pipeline |
| `mapError(result, f)` | `f: E → E2` | `Result<A, E2>` | Change error representation without losing root cause |
| Collect multiple errors | Multiple independent validations | List of errors | Forms or batch imports needing to report all invalid fields at once |

**Do not use `map` with a function returning `Result`** unless you want nested `Result<Result<T>>`. Likewise, do not use `andThen` to forge ahead after a failure when the next step requires valid data.

### 4.2. Using Stable Error Types

An error should identify **stage**, **error code**, and **location** without forcing clients to parse message prose:

```typescript
type ErrorStage =
  | "STRUCTURE"
  | "CONVERSION"
  | "BUSINESS"
  | "CALCULATION";

type PipelineError = Readonly<{
  stage: ErrorStage;
  code: string;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: PipelineError }>;

function ok<T>(value: T): Result<T> {
  return { ok: true, value };
}

function fail<T = never>(
  stage: ErrorStage,
  code: string,
  path: string,
  message: string
): Result<T> {
  return {
    ok: false,
    error: { stage, code, path, message }
  };
}
```

Codes such as `INVALID_INTEGER_TEXT`, `PRODUCT_UNAVAILABLE`, or `TOTAL_OVERFLOW` are far easier to handle programmatically than matching literal human-language strings.

In real applications, database timeouts, network errors, bugs, or corrupted internal data may require **a separate operational error channel**. Do not automatically translate them into user-input errors.

### 4.3. Two Result Composition Helpers

The snippets below continue using the `Result<T>` defined above:

```typescript
function andThen<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }
  return next(result.value);
}

function mapResult<A, B>(
  result: Result<A>,
  transform: (value: A) => B
): Result<B> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }
  return ok(transform(result.value));
}
```

Simple conversion example:

```typescript
function parseNonNegativeInteger(text: string): Result<number> {
  const normalized = text.trim();

  if (!/^(0|[1-9][0-9]*)$/.test(normalized)) {
    return fail(
      "CONVERSION",
      "INVALID_INTEGER_TEXT",
      "$.quantityText",
      "Value must be a non-negative integer string."
    );
  }

  const number = Number(normalized);
  if (!Number.isSafeInteger(number)) {
    return fail(
      "CONVERSION",
      "INTEGER_OUT_OF_RANGE",
      "$.quantityText",
      "Number exceeds safe integer limit."
    );
  }

  return ok(number);
}

function requirePositiveQuantity(value: number): Result<number> {
  return value > 0 && value <= 100
    ? ok(value)
    : fail(
        "BUSINESS",
        "INVALID_QUANTITY",
        "$.quantityText",
        "Quantity must be between 1 and 100."
      );
}

const quantityResult = andThen(
  parseNonNegativeInteger(" 2 "),
  requirePositiveQuantity
);
// { ok: true, value: 2 }

const invalidResult = andThen(
  parseNonNegativeInteger("2.5"),
  requirePositiveQuantity
);
// { ok: false, error: { stage: "CONVERSION", ... } }
```

`requirePositiveQuantity` **never runs** when the parser rejects `"2.5"`. The pipeline avoids substituting fake defaults like `0` and continuing computation when the input's true meaning is unknown.

## 5. End-to-End Example: From Raw Payload to Order Quote

Let's build a pure pipeline testable without initializing a database:

```text
unknown
  -> checkOrderShape       -> RawOrder
  -> convertOrder          -> NormalizedOrder
  -> validateAndPrice      -> PricedOrder
  -> calculateQuote        -> Quote
  -> toQuoteDto            -> QuoteDto
```

**Example assumptions:**

- External data has already been parsed from JSON into an `unknown` value; syntax parsing lives in the adapter.
- `customerId`, `sku`, and `quantityText` in the request are strings; `lines` is an array.
- The converter accepts non-negative integers as decimal digit strings with outer whitespace trimmed; it rejects `"02"`, `"2.5"`, or `"2e3"`.
- Business rules require at least one line, no duplicate SKUs, quantity between 1 and 100, and products that are active with sufficient stock **in the snapshot**.
- VND unit prices come from a trusted catalog passed in. The function does not charge payment, reserve inventory, or persist orders.
- The exercise uses `number` within the safe integer range for illustration; complex monetary systems must use appropriate numeric types and rounding rules.

### 5.1. Stage-by-Stage Models

```typescript
type RawLine = Readonly<{
  sku: string;
  quantityText: string;
}>;

type RawOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<RawLine>;
}>;

type NormalizedLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type NormalizedOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<NormalizedLine>;
}>;

type CatalogProduct = Readonly<{
  sku: string;
  unitPriceVnd: number;
  inStock: number;
  active: boolean;
}>;

type CatalogSnapshot = ReadonlyMap<string, CatalogProduct>;

type PricedLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type PricedOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<PricedLine>;
}>;

type QuoteLine = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type Quote = Readonly<{
  customerId: string;
  lines: ReadonlyArray<QuoteLine>;
  totalVnd: number;
}>;

type QuoteDto = Readonly<{
  customerId: string;
  currency: "VND";
  totalVnd: number;
  items: ReadonlyArray<QuoteLine>;
}>;
```

The types show **what information has been added** after each stage: `NormalizedLine` has `quantity` instead of `quantityText`; `PricedLine` adds catalog unit price; `QuoteLine` adds the computed line total.

`Readonly` helps prevent accidental assignments at the TypeScript level, not runtime freezing of objects or `Map`s. Here, the catalog must be treated as an owned internal snapshot that remains unmodified during the calculation.

### 5.2. Stage 1 — Structure Check

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function checkOrderShape(raw: unknown): Result<RawOrder> {
  if (!isRecord(raw) ||
      typeof raw.customerId !== "string" ||
      !Array.isArray(raw.lines)) {
    return fail(
      "STRUCTURE",
      "INVALID_ORDER_SHAPE",
      "$",
      "Order must have customerId and a lines array."
    );
  }

  const lines: RawLine[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const line: unknown = raw.lines[i];

    if (!isRecord(line) ||
        typeof line.sku !== "string" ||
        typeof line.quantityText !== "string") {
      return fail(
        "STRUCTURE",
        "INVALID_LINE_SHAPE",
        "$.lines[" + i + "]",
        "Each line must have string sku and quantityText."
      );
    }

    lines.push({
      sku: line.sku,
      quantityText: line.quantityText
    });
  }

  return ok({ customerId: raw.customerId, lines });
}
```

`checkOrderShape` does not attempt to check stock or compute totals. If `lines` is missing or a line has numeric `quantityText`, it immediately returns a **STRUCTURE** error at the boundary.

Selecting only contracted properties also avoids passing raw untrusted objects deep into the domain. In production APIs, specify whether extra fields are allowed, and cap request byte size and array lengths to prevent overload.

### 5.3. Stage 2 — Conversion and Normalization

```typescript
function convertOrder(raw: RawOrder): Result<NormalizedOrder> {
  const lines: NormalizedLine[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const line = raw.lines[i];
    const text = line.quantityText.trim();

    if (!/^(0|[1-9][0-9]*)$/.test(text)) {
      return fail(
        "CONVERSION",
        "INVALID_INTEGER_TEXT",
        "$.lines[" + i + "].quantityText",
        "Quantity must be a non-negative integer string."
      );
    }

    const quantity = Number(text);
    if (!Number.isSafeInteger(quantity)) {
      return fail(
        "CONVERSION",
        "INTEGER_OUT_OF_RANGE",
        "$.lines[" + i + "].quantityText",
        "Quantity exceeds safe representation range."
      );
    }

    lines.push({
      sku: line.sku.trim(),
      quantity
    });
  }

  return ok({
    customerId: raw.customerId.trim(),
    lines
  });
}
```

This is a **representation conversion rule**: `"2"` becomes `2`. `"0"` still converts to `0`; enforcing positive quantities belongs to the business stage.

Avoid `parseInt("12abc", 10)` or `Number("")` as input converters unless the contract allows those forms. Validate format before converting so data semantics are never silently lost.

### 5.4. Stage 3 — Business Rules and Reference Data

```typescript
function validateAndPrice(
  order: NormalizedOrder,
  catalog: CatalogSnapshot
): Result<PricedOrder> {
  if (order.customerId === "") {
    return fail(
      "BUSINESS", "EMPTY_CUSTOMER",
      "$.customerId", "Customer ID cannot be empty."
    );
  }
  if (order.lines.length === 0) {
    return fail(
      "BUSINESS", "EMPTY_ORDER",
      "$.lines", "Order requires at least one line."
    );
  }

  const seen = new Set<string>();
  const priced: PricedLine[] = [];

  for (let i = 0; i < order.lines.length; i++) {
    const line = order.lines[i];
    const path = "$.lines[" + i + "]";

    if (line.sku === "") {
      return fail(
        "BUSINESS", "EMPTY_SKU",
        path + ".sku", "SKU cannot be empty."
      );
    }

    if (seen.has(line.sku)) {
      return fail(
        "BUSINESS", "DUPLICATE_SKU",
        path + ".sku", "A SKU cannot appear twice."
      );
    }
    seen.add(line.sku);

    if (line.quantity < 1 || line.quantity > 100) {
      return fail(
        "BUSINESS", "INVALID_QUANTITY",
        path + ".quantityText",
        "Quantity per line must be from 1 to 100."
      );
    }

    const product = catalog.get(line.sku);
    if (product === undefined) {
      return fail(
        "BUSINESS", "UNKNOWN_PRODUCT",
        path + ".sku", "Product not found."
      );
    }

    if (product.sku !== line.sku ||
        !Number.isSafeInteger(product.unitPriceVnd) ||
        product.unitPriceVnd < 0 ||
        !Number.isSafeInteger(product.inStock) ||
        product.inStock < 0) {
      return fail(
        "BUSINESS", "INVALID_CATALOG",
        path + ".sku", "Invalid product catalog data."
      );
    }

    if (!product.active) {
      return fail(
        "BUSINESS", "PRODUCT_UNAVAILABLE",
        path + ".sku", "Product is not available for sale."
      );
    }

    if (line.quantity > product.inStock) {
      return fail(
        "BUSINESS", "INSUFFICIENT_STOCK",
        path + ".quantityText", "Insufficient stock."
      );
    }

    priced.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: product.unitPriceVnd
    });
  }

  return ok({ customerId: order.customerId, lines: priced });
}
```

This stage does not query a database directly. The catalog is an **explicit input value**, which can be replaced by a fixed `Map` in tests.

**Boundary note:** `INVALID_CATALOG` caused by corrupted internal data should typically alert operations and return a generic API error rather than telling the user their input was wrong. The error group in this example centers on the business pipeline; the application layer must still distinguish user errors from data-source failures.

**Inventory note:** sufficient stock in a snapshot does not guarantee stock remains available when saving the order. Real order-placement use cases must protect stock via transactions, conditional updates, or reservation holds.

### 5.5. Stage 4 — Bounded Calculation

```typescript
function calculateQuote(order: PricedOrder): Result<Quote> {
  let totalVnd = 0;
  const lines: QuoteLine[] = [];

  for (const line of order.lines) {
    const lineTotalVnd = line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(totalVnd + lineTotalVnd)) {
      return fail(
        "CALCULATION",
        "TOTAL_OVERFLOW",
        "$.lines",
        "Total amount exceeds safe integer limit."
      );
    }

    totalVnd += lineTotalVnd;
    lines.push({
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    });
  }

  return ok({
    customerId: order.customerId,
    lines,
    totalVnd
  });
}
```

This function receives data already verified by `validateAndPrice`. It does not read the catalog again, read the clock, make network calls, or mutate source records.

### 5.6. Stage 5 — Formatting Output Data

```typescript
function toQuoteDto(quote: Quote): QuoteDto {
  return {
    customerId: quote.customerId,
    currency: "VND",
    totalVnd: quote.totalVnd,
    items: quote.lines
  };
}
```

This formatting function cannot fail under the stated contract conditions, so its signature is `Quote → QuoteDto` rather than `Quote → Result<QuoteDto>`.

If output formatting genuinely needs fallible operations (such as digital signing or size-bounded serialization), represent that failure at the appropriate boundary; never hide side effects inside a function named `toQuoteDto`.

### 5.7. Composing Everything with `andThen` and `mapResult`

```typescript
function buildQuote(
  raw: unknown,
  catalog: CatalogSnapshot
): Result<QuoteDto> {
  const structured = checkOrderShape(raw);

  const normalized = andThen(
    structured,
    convertOrder
  );

  const priced = andThen(
    normalized,
    order => validateAndPrice(order, catalog)
  );

  const quoted = andThen(
    priced,
    calculateQuote
  );

  return mapResult(quoted, toQuoteDto);
}
```

Reading the flow:

- `checkOrderShape` fails → converter is skipped.
- `convertOrder` fails → catalog lookup and summing are skipped.
- `validateAndPrice` fails → quote calculation is skipped.
- `calculateQuote` fails → DTO creation is skipped.
- Every step succeeds → returns `Result<QuoteDto>`.

Notice `catalog` is passed via the closure `order => validateAndPrice(order, catalog)`, **not read from a global variable**. If catalog state could change mid-run through a mutable alias, purity is no longer guaranteed. Therefore pass the catalog as a stable snapshot.

### 5.8. Testing the Pipeline Run

```typescript
const catalog: CatalogSnapshot = new Map([
  ["BOOK-7", {
    sku: "BOOK-7", unitPriceVnd: 50_000,
    inStock: 10, active: true
  }],
  ["PEN-1", {
    sku: "PEN-1", unitPriceVnd: 5_000,
    inStock: 100, active: true
  }]
]);

const input: unknown = {
  customerId: " C-77 ",
  lines: [
    { sku: "BOOK-7", quantityText: "2" },
    { sku: "PEN-1", quantityText: "3" }
  ]
};

const output = buildQuote(input, catalog);

// On success:
// {
//   ok: true,
//   value: {
//     customerId: "C-77",
//     currency: "VND",
//     totalVnd: 115000,
//     items: [
//       { sku: "BOOK-7", quantity: 2, lineTotalVnd: 100000 },
//       { sku: "PEN-1", quantity: 3, lineTotalVnd: 15000 }
//     ]
//   }
// }
```

Here, processing does not mutate `input` or attach computed properties onto input objects. The exact same inputs can be reused in unit tests, to replay decisions, or to compare results before and after swapping algorithms.

## 6. Compose by Data Flow, Not Merely Function Calls

A good pipeline lets readers tell **which value exists at each point**. Two styles are reasonable.

### 6.1. Named Intermediate Variables

```typescript
const structured = checkOrderShape(input);
if (!structured.ok) {
  // Handle structure error.
} else {
  const normalized = convertOrder(structured.value);
  // Continue on success...
}
```

Advantages:

- Easy to place breakpoints at individual steps.
- Easy to record per-stage metrics.
- Easy to inspect step inputs/outputs without tracing nested expressions.

Drawback: more conditional boilerplate for long pipelines. Use `andThen` helpers or a team-agreed result wrapper to reduce repetition when needed.

### 6.2. Chained Transformations

```typescript
const quoted = andThen(
  andThen(
    andThen(
      checkOrderShape(input),
      convertOrder
    ),
    order => validateAndPrice(order, catalog)
  ),
  calculateQuote
);
```

Advantage: expresses composition compactly. Drawback: nested parentheses can become hard to read; for multi-step pipelines, named intermediates or a clean `pipe` helper are often easier to maintain.

**Rule of thumb:** pick the style that makes data and errors clearest, rather than forcing every flow into a "one-liner."

### 6.3. Avoid Mixing I/O Orchestration with Pure Expressions

A common anti-pattern:

```typescript
// Anti-pattern illustration; loadCatalog and saveQuote perform I/O.
async function processQuoteTooImplicit(raw: unknown) {
  const catalog = await loadCatalog();
  const result = buildQuote(raw, catalog);
  await saveQuote(result); // Might even persist the error branch!
  return result;
}
```

The issue is not just syntax, but **unexpressed preconditions for performing I/O**. The orchestration layer should:

1. Authenticate and authorize.
2. Fetch the required catalog/policy version.
3. Invoke the pure pipeline.
4. Persist results only on success and when business logic requires saving.
5. Handle transactions, version conflicts, timeouts, and idempotency per contract.

Illustrative orchestration example:

```typescript
interface CatalogPort {
  getSnapshot(): Promise<CatalogSnapshot>;
}

interface QuoteRepository {
  save(quote: QuoteDto): Promise<void>;
}

async function handleQuoteRequest(
  raw: unknown,
  catalogPort: CatalogPort,
  repository: QuoteRepository
): Promise<Result<QuoteDto>> {
  const catalog = await catalogPort.getSnapshot();
  const result = buildQuote(raw, catalog);

  if (!result.ok) return result;

  await repository.save(result.value);
  return result;
}
```

This snippet **omits authorization, transactions, retries, I/O error handling, and price contracts**. It simply illustrates where side effects belong relative to transformations. A **quote preview** use case may not even need `repository.save`.

## 7. `map`, `filter`, `reduce`, and `flatMap` in Data Pipelines

Array operations express intent clearly over collections, though their semantics differ.

| Operation | Input | Output | Question Answered |
|---|---|---|---|
| `map` | Array \(A\), function \(A\to B\) | Array \(B\) of same length | What does each element transform into? |
| `filter` | Array \(A\), predicate \(A\to boolean\) | Sub-array of \(A\) | Which elements are kept? |
| `reduce` | Array \(A\), accumulator and reducer | Single aggregated value | How are elements combined? |
| `flatMap` | Array \(A\), function \(A\to B[]\) | One-level flattened array \(B\) | Can one element yield zero or many outputs? |
| `andThen` for Result | `Result<A>`, function \(A\to Result<B>\) | `Result<B>` | How to chain steps that can fail? |

### 7.1. Visually Verifiable Example

```typescript
type PurchaseLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

const lines: ReadonlyArray<PurchaseLine> = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000, active: true },
  { sku: "PEN", quantity: 3, unitPriceVnd: 5_000, active: true },
  { sku: "OLD", quantity: 1, unitPriceVnd: 90_000, active: false }
];

const activeTotals = lines
  .filter(line => line.active)
  .map(line => line.quantity * line.unitPriceVnd);

const totalVnd = activeTotals.reduce(
  (sum, lineTotal) => sum + lineTotal,
  0
);

console.log(totalVnd); // 115000
```

The code states intent directly: **select active lines → compute line totals → sum**.

**Caution:** skipping inactive items fits only specific tasks. In an ordering workflow, an inactive product might need to return an error rather than being silently filtered out. Business semantics dictate `filter` vs. validation.

### 7.2. Why Does `reduce` Need an Initial Value?

Omitting the initial value fails on empty arrays. For addition, `0` is the right identity:

```typescript
const empty: number[] = [];
const total = empty.reduce((sum, n) => sum + n, 0);
console.log(total); // 0
```

For string concatenation, the identity is `""`; for multiplication, `1`; for list concatenation, `[]`. When composing transformations, initial values and reducers must match mathematical and domain semantics.

### 7.3. Array `flatMap` Is Not `Result`'s `andThen`

```typescript
const groups = [
  { id: "A", values: [1, 2] },
  { id: "B", values: [3] }
];

const allValues = groups.flatMap(group => group.values);
// [1, 2, 3]
```

Here array `flatMap` handles **multiple outputs per input**. `Result`'s `andThen` handles **success/failure branching**. Both share structural composition patterns, yet serve distinct roles.

## 8. When Pipelines Encounter Errors: Fail Fast or Collect Issues?

In `buildQuote`, the pipeline **stops when the current stage fails**. That makes sense because later stages must not run on uncontracted data.

However, a spreadsheet importer with 10,000 rows may want to return all invalid rows so the user can fix them in one pass. Two levels of error handling exist:

### 8.1. Stop Within One Record, Continue Across Other Records

```typescript
type IndexedResult<T> = Readonly<{
  index: number;
  result: Result<T>;
}>;

function quoteBatch(
  inputs: ReadonlyArray<unknown>,
  catalog: CatalogSnapshot
): ReadonlyArray<IndexedResult<QuoteDto>> {
  return inputs.map((input, index) => ({
    index,
    result: buildQuote(input, catalog)
  }));
}
```

Each record is processed independently. If row 3 has bad data, other rows can still be quoted. Outputs keep `index` to report errors against the right row. This is **partial success in in-memory results**, not an implication that valid rows were persisted to a database.

### 8.2. Collecting Multiple Errors Within a Single Record

To return all independent errors on one object, use an accumulating `issues: Issue[]` collector. Keep in mind:

- Independent structural errors can be collected together: missing name and missing email.
- Do not multiply quantity when quantity is still an unparsed invalid string.
- Errors across multiple validly converted lines can be collected, without mistaking "partial result" for "valid whole record."
- Cap collected errors, retained payload data, and exposed messages to prevent memory bloat or data leaks.

An import result structure:

```typescript
type ImportSummary<T> = Readonly<{
  accepted: ReadonlyArray<{ index: number; value: T }>;
  rejected: ReadonlyArray<{
    index: number;
    error: PipelineError;
  }>;
}>;

function partitionResults<T>(
  values: ReadonlyArray<IndexedResult<T>>
): ImportSummary<T> {
  const accepted: Array<{ index: number; value: T }> = [];
  const rejected: Array<{ index: number; error: PipelineError }> = [];

  for (const { index, result } of values) {
    if (result.ok) {
      accepted.push({ index, value: result.value });
    } else {
      rejected.push({ index, error: result.error });
    }
  }

  return { accepted, rejected };
}
```

For very large batches, retaining all results in RAM may not scale; consider chunking, streaming, or writing reports to controlled storage.

### 8.3. Stopping on Error Is Not "Atomicity"

Stopping a pipeline at a failed step ensures **later steps are not called with invalid data**. It does not roll back external side effects already executed earlier.

If a workflow both charges payment and updates inventory, stopping on an email failure does not undo the payment. Implement transactions, outboxes, sagas, compensations, and idempotency in the orchestration layer—do not expect `andThen` to manage distributed side effects.

## 9. How Purity Helps Retries, Logging, and Testing

A **pure function** has two traits:

1. Same inputs produce the same output.
2. No observable side effects, such as mutating inputs, writing files, making network calls, or reading undeclared state.

`checkOrderShape`, `convertOrder`, `validateAndPrice`, and `calculateQuote` can be considered pure **within the stated snapshot contract**. `handleQuoteRequest` is impure because it reads and writes external data.

### 9.1. Testing Individual Stages

The examples below reuse functions, types, and `catalog` from sections 4–5:

```typescript
const brokenShape: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: 2 }]
};

const shapeCheck = checkOrderShape(brokenShape);
if (shapeCheck.ok ||
    shapeCheck.error.stage !== "STRUCTURE") {
  throw new Error("Must report structure error");
}

const brokenConversion: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "2.5" }]
};

const conversionCheck = buildQuote(brokenConversion, catalog);
if (conversionCheck.ok ||
    conversionCheck.error.code !== "INVALID_INTEGER_TEXT") {
  throw new Error("Must report conversion error");
}

const emptyQuantity: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "0" }]
};

const businessCheck = buildQuote(emptyQuantity, catalog);
if (businessCheck.ok ||
    businessCheck.error.code !== "INVALID_QUANTITY") {
  throw new Error("Must report business error");
}

const validQuote = buildQuote(input, catalog);
if (!validQuote.ok || validQuote.value.totalVnd !== 115_000) {
  throw new Error("Incorrect quote total");
}
```

These tests require no mocked HTTP server. When something fails, you can pinpoint **which stage broke its contract**.

### 9.2. Test Composition, Not Just Individual Functions

A pipeline can consist of individually valid functions wired in the wrong order. Verify:

- Subsequent stages are not invoked when an earlier stage fails.
- Final totals match validated line items.
- SKUs that become empty after trimming are rejected at the business stage.
- Two lines sharing a SKU after normalization are rejected.
- Inputs and catalog snapshots remain unmutated.
- Error `path` points to the exact position in the raw payload.
- Calculations guard safe-integer bounds.

Where suitable, run **property-based testing**: every successful quote has a non-negative safe-integer `totalVnd`; identical snapshot pairs yield identical outputs; structural failures never trigger catalog lookups.

### 9.3. Logging and Tracing: Observing Without Breaking Purity

You do not need `console.log` inside every domain function. The application can time each stage from the orchestration layer:

```text
trace request
  shape-check: 0.3 ms
  conversion: 0.2 ms
  domain-check: 1.4 ms
  quote: 0.1 ms
  response: 0.2 ms
```

These numbers are illustrative, not benchmark results. When logging, include correlation IDs and stable error codes; avoid logging raw payloads containing personal info or sensitive prices unnecessarily.

This also reveals **whether computation is actually the bottleneck**, instead of optimizing on guesswork.

## 10. Asynchronous Composition and Effect Boundaries

In real applications, not all data is already in memory. Fetching catalogs, pricing policies, or delivery state may be required. Separate:

- **Data transformations:** operating strictly on supplied values.
- **I/O orchestration layer:** loading inputs, pinning snapshot versions, handling timeouts/authorization, and invoking transformations.
- **Persistence / effect layer:** saving valid results, emitting events, or sending notifications.

An explicit sequence:

```mermaid
sequenceDiagram
    participant A as API adapter
    participant U as Use case
    participant R as Catalog repository
    participant P as Pure pipeline
    A->>U: Request data + actor
    U->>U: Check permissions and input size
    U->>R: Read catalog snapshot / version
    R-->>U: Validated catalog
    U->>P: buildQuote(raw, catalog)
    P-->>U: Result<QuoteDto>
    U-->>A: Quote or error
```

To compose async functions returning results, you can define `AsyncResult<T> = Promise<Result<T>>` and `andThenAsync`, provided infrastructure errors (rejected promises) have clear handling rules.

Conceptual example:

```typescript
type AsyncResult<T> = Promise<Result<T>>;

async function andThenAsync<A, B>(
  result: AsyncResult<A>,
  next: (value: A) => AsyncResult<B>
): AsyncResult<B> {
  const resolved = await result;
  if (!resolved.ok) {
    return { ok: false, error: resolved.error };
  }
  return next(resolved.value);
}
```

This helper propagates only **errors represented as `Result`**. It does not catch network rejections or bugs. If `result` rejects, the exception bubbles out for orchestration or middleware to classify and handle.

### 10.1. Should Steps Run in Parallel?

Run steps in parallel **only when they are independent in data and effects**. For instance, fetching a catalog and a fee policy from two independent sources can use `Promise.all`; computing totals must wait until all required inputs arrive.

Do not try to parallelize `convertOrder` and `validateAndPrice`, because the latter depends on the former's output. Never reorder effectful operations when business semantics depend on their order.

### 10.2. Deadlines, Retries, and Idempotency

When orchestration waits too long:

- Propagate deadlines/cancellation wherever supported.
- Never retry `INVALID_QUANTITY` or `UNKNOWN_PRODUCT` when input data has not changed.
- Transient-error retries must use backoff and bounded attempts.
- Write commands require idempotency so retries never duplicate effects.
- If reference data changes over time, re-running calculations may yield different outputs; persist catalog/policy versions when reproducibility is required.

Function composition expresses **transition conditions**, not distributed-systems operational resilience on its own.

## 11. Optimizing Pipeline Performance: Readable vs. Costly

A pipeline chaining `map`, `filter`, and `reduce` reads cleanly, yet in JavaScript each `map`/`filter` on ordinary arrays allocates a new array. For small datasets, this overhead is negligible. For millions of elements, measure.

### 11.1. Intermediate Arrays

```typescript
type MetricRow = Readonly<{
  active: boolean;
  count: number;
  weight: number;
}>;

function totalWeightedActive(rows: ReadonlyArray<MetricRow>): number {
  return rows
    .filter(row => row.active)
    .map(row => row.count * row.weight)
    .reduce((sum, value) => sum + value, 0);
}
```

For \(N\) rows, this traverses multiple times: `filter` allocates a subset array, `map` allocates a number array, and `reduce` iterates it. Asymptotic time remains \(O(N)\) for a fixed stage count, yet **pass counts and intermediate allocations** can become significant.

### 11.2. Fusion: Combining Stages into One Loop

```typescript
function totalWeightedActiveFused(
  rows: ReadonlyArray<MetricRow>
): number {
  let total = 0;

  for (const row of rows) {
    if (!row.active) continue;
    total += row.count * row.weight;
  }

  return total;
}
```

The fused version avoids intermediate array allocations; however, isolating errors and testing individual rules becomes harder when logic is complex. Verify both correctness and benchmarks on representative data.

**Note:** this is a general arithmetic example without overflow or precision guards. For monetary or exact metrics, add identical checks or use appropriate representations in both versions before comparing equivalence.

### 11.3. Streaming for Large Data

With millions of events, you do not need to load everything into an array before processing. An `AsyncIterable` can yield records one by one while the pipeline transforms incrementally with bounded buffers.

```typescript
async function* convertIncomingOrders(
  source: AsyncIterable<unknown>
): AsyncGenerator<Result<NormalizedOrder>> {
  for await (const raw of source) {
    yield andThen(
      checkOrderShape(raw),
      convertOrder
    );
  }
}
```

This generator handles **asynchronous** ingestion, so it is not pure like the inner converter. Still, it applies the exact same pure transformations per element without holding the entire source in RAM.

In production, define queue bounds, concurrency, checkpoints, cancellation conditions, and per-row/per-batch error policies. Streaming does not automatically provide transactions or exactly-once guarantees.

### 11.4. Batching and Memory Ownership

When many elements share one reference source (catalog, policy), reading it once per batch reduces I/O. Independent computations over uniform data can be batched to amortize overhead.

Inside hot loops, **local mutation** is completely reasonable when memory has a single owner and results are published only upon completion. For example, `lines.push(...)` inside `calculateQuote` mutates a **fresh, unshared array**; it leaves inputs untouched and preserves zero observable side effects.

Never interpret "pure function" as "no local variable assignments." What matters is that inputs are unmutated and external state remains untouched.

### 11.5. Locality, SoA, ECS, and SIMD

Performance-oriented techniques address different workload patterns than a small quote API:

| Technique | When Worth Considering | What to Measure |
|---|---|---|
| **Projection** | Pipeline only needs a few columns from wide records | Bytes loaded, I/O and deserialization time |
| **Structure of Arrays (SoA)** | Scanning a few numeric fields across millions of records | Cache behavior, memory bandwidth, scan time |
| **Data locality** | CPU accesses data sequentially/repeatedly | Cache misses, memory stall time |
| **Batch processing** | Many elements undergo the same algorithm | Throughput, batching latency, peak memory |
| **SIMD** | Uniform vectorizable arithmetic operations | Actual throughput, platform/runtime support |
| **ECS** | Many entities/components processed in groups by systems | Component iteration efficiency, entity management cost |

SoA and ECS are not automatically fast; SIMD does not activate merely by renaming functions. If an API spends 95% of its time waiting on a database, fusing two small arrays barely moves end-to-end latency. Start with tracing, profiling, and load tests before selecting optimizations.

## 12. Avoiding Common Pipeline Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Each stage reads global variables | Hard to reproduce, hard to test | Pass inputs, snapshots, and policies explicitly |
| Type casting instead of runtime checks | Invalid data leaks deep into pipeline | Accept `unknown` at boundaries, use parsers/validators |
| Converter silently "fixes" business violations | Loses caller intent | Separate representation conversion from domain decisions |
| Using `map` on a `Result`-returning function | Creates `Result<Result<T>>` or drops errors | Use `andThen`/`flatMap` for fallible steps |
| Continuing after errors with dummy defaults | Masks bugs, produces wrong quotes | Short-circuit or use contracted error accumulators |
| Performing I/O inside pricing functions | Results depend on environment | Separate application orchestration from transformations |
| Over-splitting tiny functions with vague names | More layers with worse readability | Split by contracts, invariants, or reuse boundaries |
| Reusing a whole use case just to share math | Pulls in unrelated auth, I/O, DTOs | Reuse domain functions with clean input/output types |
| Reordering `filter` and `map` arbitrarily | Wrong results or leaks rejected rows | Check data dependencies and business rules |
| Too many intermediate arrays on huge datasets | Allocation, GC, and memory bandwidth spike | Measure, then try fusion/streaming/chunking |
| Returning one generic error for everything | Client cannot tell what to fix | Use stable error codes, stages, and paths |
| Assuming pure pipelines ensure safe writes | Lost updates, partial state persisted | Use transactions/CAS/idempotency at persistence boundaries |

## 13. Workflow for Designing a New Pipeline

When building a new data-processing task, follow these steps:

1. **Set clear goals:** from which source to which output, who consumes it, and is it persisted or only displayed?
2. **List trust boundaries:** raw data, parsed data, domain data, reference data, and output data.
3. **Diagram the stages:** each stage answers one question; what contract do later stages need from earlier ones?
4. **Define input/output types:** separate representations and measurement units; avoid one catch-all object across every step.
5. **Attach an error strategy:** which failures stop execution, should multiple errors be collected, and what codes/paths are needed?
6. **Isolate I/O:** read catalogs, databases, and policies in orchestration; pass snapshots into transformations.
7. **Implement and test each function:** cover happy paths, boundary values, errors, and invariants.
8. **Compose with clear variables or combinators:** favor traceability over brevity.
9. **Test contracts end-to-end:** verify order, values, errors, permissions, state, and side effects.
10. **Measure then optimize:** apply fusion, batching, streaming, SoA, or SIMD only when profiling shows real cost and output equivalence can be proven.

## 14. Practice Exercises

### Exercise 1 — Function Composition

Given three functions:

```typescript
const trim = (s: string) => s.trim();
const lower = (s: string) => s.toLowerCase();
const wrap = (s: string) => "[" + s + "]";
```

Use `pipe3` to transform `"  HELLO  "` into `"[hello]"`. Does swapping the order of `wrap` and `trim` change the result for all inputs? Give a counterexample if so.

**Hint:** `pipe3("  HELLO  ", trim, lower, wrap)` yields `"[hello]"`. `wrap(trim(" x "))` is `"[x]"`, whereas `trim(wrap(" x "))` is `"[ x ]"`; therefore order matters.

### Exercise 2 — Adding a Discount Stage

A quote currently has `totalVnd`. The system wants a 10% discount for customers with a valid promo code, with a rule forbidding discounts exceeding the payable amount.

**Requirement:** specify **inputs**, **policy**, **transformation**, and **rounding rule** before adding the step to the pipeline. Write the signature of `applyDiscount(quote, policy): Result<Quote>`. Why should you avoid blindly writing `quote.totalVnd * 0.9` in all monetary contexts?

**Hint:** percentage, currency unit, rounding mode, maximum cap, and tax-application order must be defined explicitly. Prefer integers or decimals per policy and enforce non-negativity.

### Exercise 3 — Classifying Errors

Three requests:

- `lines` is a string instead of an array;
- `quantityText` is `"1.5"`;
- `quantityText` is `"101"` under a max-quantity rule of 100.

**Requirement:** state which stage produces each error and whether subsequent stages run.

**Hint:** `STRUCTURE`, `CONVERSION`, and `BUSINESS`, respectively. The pipeline halts at the stage detecting the error; downstream stages never see invalid data.

### Exercise 4 — Collecting Per-Record Errors

A file contains 10,000 orders; about 50 have invalid quantity formats. Users want to know every invalid row without rejecting the whole file.

**Requirement:** design a result type holding `rowIndex`, accepted rows, and rejected rows. Propose how to bound memory if row count grows to millions.

**Hint:** process each record as in `quoteBatch` and split via `partitionResults`; at large scale, use streaming/chunking, cap in-memory error lists, and write remaining records to suitable storage.

### Exercise 5 — Optimizing an Array Pipeline

A pipeline executes `filter → map → reduce` over two million rows, each with just a few numeric fields. A profiler shows allocations and GC consume 35% of runtime.

**Requirement:** write a fused loop preserving the filter condition and addition. What benchmarks and tests confirm the change is actually better?

**Hint:** verify empty arrays, boundary cases, and identical numeric precision; measure throughput, allocations, peak memory, and latency distributions, not a single run.

### Exercise 6 — Avoiding Side Effects in the Domain

`calculateQuote` currently calls `Date.now()` for promo timing and `fetch(...)` for prices.

**Requirement:** redesign the contract so calculation can be tested with fixed data.

**Hint:** have the application service fetch time and policy snapshots once and pass `nowMs` and `policy` into the function; if they change over time, record the applied version or timestamp in the output for reproducibility.

### Exercise 7 — Testing Order and Write Authority

A profile-update pipeline has two stages: normalizing names and writing to the database. One component mistakenly calls `save` before data passes business validation.

**Requirement:** redraw the valid sequence, indicating which steps are pure functions, which perform I/O, and how to prevent saving partial state.

**Hint:** parse → normalize → validate → build next state → save with transaction or version check. On any pure-stage failure, no write occurs.

## 15. Summary

**Composing small transformations into a processing pipeline** builds data flows that can be understood stage by stage. Each function accepts contracted data, performs one meaningful step, and returns new data or a structured error; functions are composed according to data dependencies.

In Data-Oriented Programming, this method clarifies what is being validated, converted, and calculated, while **reducing hidden mutable state** and isolating processing from data reading/writing. Helpers like `pipe`, `mapResult`, and `andThen` express success/error flows cleanly, yet **do not replace business invariants, authorization, consistency, or infrastructure handling**.

For large datasets, readability and performance must be balanced: reduce intermediate arrays, batch, stream, or improve locality/SoA/SIMD when measurements prove gains. The ultimate goal is not the most stages or the fewest lines of code, but **a pipeline that is correct, observable, testable, and suited to real data scale**.
