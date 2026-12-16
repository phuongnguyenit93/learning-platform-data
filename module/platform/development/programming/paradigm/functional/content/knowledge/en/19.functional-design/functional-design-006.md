# Composing Multi-Step Pipelines with Meaningful Intermediate Types

In a real-world application, data rarely goes straight from input to final result. An order may pass through stages: **receive raw input → validate → price → build preview → save or dispatch**. If every step accepts and returns a generic object like `Data`, `object`, or `any`, readers struggle to tell what state the data is in, which steps have run, and which steps remain.

**Function composition** connects small transformations into a larger workflow. **Meaningful intermediate types** state precisely **which step's output is valid input for which next step**. Combining both yields a pipeline where the type system and names together tell the business story: freshly parsed data is not yet validated; a valid order is not yet priced; a preview is not yet a persisted transaction.

This lesson belongs to the **Functional Design** chapter of the **FUNCTIONAL_PROGRAMMING** module, focusing on pure functions, immutable data, higher-order functions, composition, `Result`-based error handling, side-effect boundaries, and trade-offs when applying functional thinking to software.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Express a workflow as a sequence of functions with **compatible input/output types**.
2. Distinguish **data representation types** from **types expressing business states or guarantees**.
3. Use `Raw`, `Validated`, `Priced`, and `Preview` types to prevent chaining steps out of order.
4. Decide when to use `type alias`, named objects, **branded types**, or **discriminated unions**.
5. Compose pure functions with `compose`/`pipe` and compose fallible computations using `Result`'s `map`/`flatMap`.
6. Explain why types cannot replace **runtime input validation**, especially when receiving JSON or network payloads.
7. Keep I/O at boundaries instead of hiding persistence, network calls, or emails inside steps presumed pure.
8. Design tests per state transition, test end-to-end pipelines, and evaluate the complexity of intermediate types.

## 2. Composition Is Connecting Function Contracts

Given two functions:

\[
f: A \rightarrow B
\qquad\text{and}\qquad
g: B \rightarrow C
\]

We can form a new function:

\[
g\circ f: A \rightarrow C
\]

defined by:

\[
(g\circ f)(a)=g(f(a)).
\]

TypeScript example:

```ts
const trim = (input: string): string => input.trim();
const toUpperCase = (input: string): string => input.toUpperCase();
const addPrefix = (input: string): string => "Code: " + input;

function formatCode(raw: string): string {
  return addPrefix(toUpperCase(trim(raw)));
}

console.log(formatCode("  fp-001 ")); // "Code: FP-001"
```

Here each step accepts `string` and returns `string`. Because types match, chaining steps is straightforward.

However, when a workflow has steps with different semantics, using plain `string` or `number` for every state can **hide bugs**:

```ts
function parsePrice(raw: string): number {
  return Number(raw);
}

function applyDiscount(price: number): number {
  return price * 0.9;
}

// TypeScript allows this, yet the data was never validated.
const suspicious = applyDiscount(parsePrice("not-a-number"));
// NaN
```

The issue is not composition syntax; the issue is that **the contract between the two steps is too weak**. `parsePrice` returns `number`, which can be `NaN`, infinite, or negative, whereas `applyDiscount` may expect a valid monetary amount.

### Core Requirements of a Pipeline

For a chain:

\[
A\xrightarrow{f}B\xrightarrow{g}C\xrightarrow{h}D
\]

each step needs:

- An **input type** stating the step's requirements.
- An **output type** reflecting what the step has actually guaranteed.
- Clear rules for **failure** when a valid result cannot be produced.
- A distinction between **value transformations** and **side-effecting operations**.

The type system checks static compatibility, while business conditions must be implemented and tested properly.

## 3. What Should an Intermediate Type Communicate?

Naming an intermediate type is not just about reducing inline annotations. A type name should answer: **"At this point, what does the data mean and which conditions has it satisfied?"**

Example order pipeline:

| Stage | Illustrative Type | Intended Guarantee |
| --- | --- | --- |
| Receive input | `RawOrder` | Newly received data, untrusted |
| Validate | `ValidatedOrder` | Has order ID, positive integer quantity, non-negative unit price |
| Price | `PricedOrder` | Has calculated total and verified limits |
| Present | `OrderPreview` | Has display content and formatted amount |
| Persist data | `PersistedOrder` or save outcome | Confirmed by storage layer |

Different types are useful because they represent **different guarantees**. An `OrderPreview` must not be interpreted as proof of payment; a `ValidatedOrder` must not be treated as a priced invoice.

```mermaid
flowchart LR
  A["RawOrder"] -->|"validate"| B["ValidatedOrder"]
  B -->|"price"| C["PricedOrder"]
  C -->|"render"| D["OrderPreview"]
  C -->|"I/O command at boundary"| E["Save outcome"]
```

This diagram shows **semantic state transitions**. Each arrow needs a clear contract; not every arrow is a pure computation. Persistence and notifications are side effects requiring dedicated error-handling boundaries.

### How Do Good Intermediate Types Differ from Arbitrary Objects?

A good type:

- Has a **name tied to a business concept**.
- Holds only the data relevant to the current stage.
- Serves as the **concrete output** of one step and **concrete input** of the next.
- Reduces the need to repeatedly re-check conditions already guaranteed.
- Does not over-promise: `PaidOrder` is accurate only when the real system has confirmed payment.

Names like `Step2Data` or `ProcessedThing` are weaker than `ValidatedOrder` because they convey no semantic difference.

## 4. From `unknown` to `RawOrder`: Defining Trust Boundaries

External data—JSON, forms, APIs, or files—does not become trustworthy simply because we declare a TypeScript type.

```ts
type RawOrder = Readonly<{
  orderId: unknown;
  quantity: unknown;
  unitPriceVnd: unknown;
}>;

// Illustration of raw data from an external source.
const raw: RawOrder = {
  orderId: " A-001 ",
  quantity: 2,
  unitPriceVnd: 125_000,
};
```

`unknown` forces code to **inspect types before use**. This is a good choice at untrusted boundaries; unlike `any`, `unknown` forbids adding, multiplying, or accessing properties without narrowing types.

If data starts as a JSON string:

```ts
const requestBody: unknown = JSON.parse(
  '{"orderId":"A-001","quantity":2,"unitPriceVnd":125000}',
);
```

`JSON.parse` can fail on malformed strings, and afterward we still must check the **shape** of the data. Never claim `JSON.parse(...) as ValidatedOrder` counts as "validation"; a type cast performs zero runtime checks.

### Why Not Use `ValidatedOrder` Right Away?

If a function accepts `ValidatedOrder` directly at the network boundary, the system risks **trusting an unenforced static promise**. Better to put a dedicated validation function that turns untrusted data into a shape certified by business rules.

In practice, separate:

1. **Structural checks:** right fields, right primitive types, handling missing/extra fields.
2. **Semantic checks:** positive quantity, non-negative unit price, valid order ID, value bounds.
3. **Context-dependent rule checks:** item in stock, user authorized, promotion still active—these may need I/O and cannot always be pure.

Different guarantees can justify **different intermediate types** if consumed by multiple downstream steps.

## 5. Branded Types: Distinguishing Numbers with Different Meanings

In TypeScript, `number` can represent many concepts: quantity, unit price, rate, distance, or identifier. Yet two values sharing the same primitive type are not interchangeable.

We can use **branded types** to mark distinctions at type-checking time:

```ts
type Quantity = number & { readonly __brand: "Quantity" };
type Vnd = number & { readonly __brand: "Vnd" };
type OrderId = string & { readonly __brand: "OrderId" };

type ValidatedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  unitPriceVnd: Vnd;
}>;
```

If a function expects `Quantity`, TypeScript rejects a plain `number` unless intentionally converted. This reduces mixing up **quantity** with **unit price** as variable names or APIs grow complex.

**Important limitation:** Brands do not exist at runtime. A cast `as Quantity` can be abused to bypass checks; a brand is trustworthy only if constructed exclusively by functions that **verified the necessary conditions** and other code does not forge it.

### When Are Brands Worth Using?

Consider them when:

- Two values share a primitive type yet have **different units or rules**.
- Mixing them up has caused bugs or carries severe consequences.
- There is a **centralized validation/conversion path**.
- Multiple functions consume those value types.

In a small app with two simple variables, clear naming like `quantity` and `unitPriceVnd` may suffice. Not every number or string needs a brand.

## 6. End-to-End Example: Input, Error, and Result Types

Let's build an order pipeline with three main state types and structured errors. The snippets below form one example **that can be combined sequentially in the same TypeScript file**.

```ts
type Quantity = number & { readonly __brand: "Quantity" };
type Vnd = number & { readonly __brand: "Vnd" };
type OrderId = string & { readonly __brand: "OrderId" };

type RawOrder = Readonly<{
  orderId: unknown;
  quantity: unknown;
  unitPriceVnd: unknown;
}>;

type ValidatedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  unitPriceVnd: Vnd;
}>;

type PricedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  subtotalVnd: Vnd;
  shippingVnd: Vnd;
  totalVnd: Vnd;
}>;

type OrderPreview = Readonly<{
  title: string;
  totalLabel: string;
  totalVnd: Vnd;
}>;

type DomainError =
  | Readonly<{
      type: "INVALID_INPUT";
      field: "orderId" | "quantity" | "unitPriceVnd";
      reason: string;
    }>
  | Readonly<{
      type: "AMOUNT_OVERFLOW";
      operation: "subtotal" | "total";
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Key design choices:

- `RawOrder` uses `unknown` because fields are unvalidated.
- `ValidatedOrder` exists only after input validation succeeds.
- `PricedOrder` adds computed monetary fields.
- `OrderPreview` is display data, not a payment record.
- `DomainError` has discriminant tags allowing callers to classify causes.

`Vnd` here represents **integer VND units** in a simplified example. Real financial applications must specify value ranges, rounding modes, currencies, and potentially use arbitrary-precision integers or decimal types. Brands do not solve arithmetic precision by themselves.

## 7. Stage 1 — Validate and Produce `ValidatedOrder`

A pure validation function accepts raw data and returns `Result<ValidatedOrder, DomainError>`. It touches no network, database, or clock.

```ts
function validateOrder(
  raw: RawOrder,
): Result<ValidatedOrder, DomainError> {
  if (typeof raw.orderId !== "string") {
    return err({
      type: "INVALID_INPUT",
      field: "orderId",
      reason: "Order ID must be a string",
    });
  }

  const orderId = raw.orderId.trim();

  if (orderId.length === 0 || orderId.length > 64) {
    return err({
      type: "INVALID_INPUT",
      field: "orderId",
      reason: "Order ID is empty or too long",
    });
  }

  if (
    typeof raw.quantity !== "number"
    || !Number.isSafeInteger(raw.quantity)
    || raw.quantity <= 0
  ) {
    return err({
      type: "INVALID_INPUT",
      field: "quantity",
      reason: "Quantity must be a positive safe integer",
    });
  }

  if (
    typeof raw.unitPriceVnd !== "number"
    || !Number.isSafeInteger(raw.unitPriceVnd)
    || raw.unitPriceVnd < 0
  ) {
    return err({
      type: "INVALID_INPUT",
      field: "unitPriceVnd",
      reason: "Unit price must be a non-negative safe integer",
    });
  }

  return ok({
    orderId: orderId as OrderId,
    quantity: raw.quantity as Quantity,
    unitPriceVnd: raw.unitPriceVnd as Vnd,
  });
}
```

It returns one of two forms:

```ts
const good = validateOrder({
  orderId: " A-001 ",
  quantity: 2,
  unitPriceVnd: 125_000,
});
// Ok({ orderId: "A-001", quantity: 2, unitPriceVnd: 125000 })

const bad = validateOrder({
  orderId: "A-002",
  quantity: -3,
  unitPriceVnd: 125_000,
});
// Err({ type: "INVALID_INPUT", field: "quantity", ... })
```

**Why is this a meaningful intermediate type?** `ValidatedOrder` shows that structural and domain bounds were checked. Downstream steps need not repeat `typeof` and `Number.isSafeInteger` checks on every field.

Still, this guarantee holds only **if values are created through the trusted path**. TypeScript can be bypassed with casts, `any`, or mutable data. To preserve the contract, restrict where brands are constructed, use immutable data, and control input sources.

## 8. Stage 2 — Price and Produce `PricedOrder`

The pricing step accepts only `ValidatedOrder`, never `RawOrder`. We add a pricing policy supplied externally:

```ts
type PricingPolicy = Readonly<{
  freeShippingThresholdVnd: Vnd;
  standardShippingFeeVnd: Vnd;
}>;

function priceOrder(
  order: ValidatedOrder,
  policy: PricingPolicy,
): Result<PricedOrder, DomainError> {
  const subtotal = order.quantity * order.unitPriceVnd;

  if (!Number.isSafeInteger(subtotal) || subtotal < 0) {
    return err({
      type: "AMOUNT_OVERFLOW",
      operation: "subtotal",
    });
  }

  const shipping = subtotal >= policy.freeShippingThresholdVnd
    ? 0
    : policy.standardShippingFeeVnd;

  const total = subtotal + shipping;

  if (!Number.isSafeInteger(total) || total < 0) {
    return err({
      type: "AMOUNT_OVERFLOW",
      operation: "total",
    });
  }

  return ok({
    orderId: order.orderId,
    quantity: order.quantity,
    subtotalVnd: subtotal as Vnd,
    shippingVnd: shipping as Vnd,
    totalVnd: total as Vnd,
  });
}
```

Here there are **two sets of guarantees**:

1. `ValidatedOrder` guarantees quantity and unit price hold valid values.
2. `PricedOrder` guarantees totals have been computed and results stay within the model's safe integer range.

`priceOrder` still returns `Result` because even when individual inputs are safe integers, **multiplication or addition** can still exceed safe integer bounds.

`PricingPolicy` must also be validated where constructed; the example assumes both policy fields are valid `Vnd`. If config arrives from unvalidated JSON or environment variables, add a dedicated `validatePricingPolicy` at the boundary.

### Why Not Turn `ValidatedOrder` into `PricedOrder` by Mutating Fields in Place?

In `priceOrder` above, the success branch uses `return ok({ ... })` to create a **new object** from validated fields and computed values. The function does not mutate `order`, attach properties to the caller's object, or surprise other references with mutated state.

Returning a fresh `PricedOrder` clarifies data provenance and type boundaries. TypeScript-level immutability still needs backing from controlling mutable references or freezing/copying when runtime guarantees are truly needed.

## 9. Stage 3 — Build Preview from Priced Data

A presentation step need not know how inputs were parsed or priced. It needs only `PricedOrder`:

```ts
function renderPreview(order: PricedOrder): OrderPreview {
  return {
    title: "Order " + order.orderId,
    totalLabel: order.totalVnd.toLocaleString("vi-VN") + " đ",
    totalVnd: order.totalVnd,
  };
}
```

Function signature:

\[
\operatorname{renderPreview}:
PricedOrder \rightarrow OrderPreview
\]

This step can be treated as a **pure function under presentation contracts** if locale, formatting rules, and runtime environment are controlled properly. In the example, the locale is explicit, though production internationalized systems may need injected formatters or explicit display policies.

Note the distinction:

- `PricedOrder`: **computed** pricing data, usable by subsequent business workflows.
- `OrderPreview`: **display** data for users; does not prove an invoice was saved or paid.

Intermediate types stop code from "persisting a preview as a paid invoice" merely because both contain `totalVnd`.

## 10. Chaining Fallible Steps with `Result`

One piece remains: `validateOrder` and `priceOrder` can return errors, while `renderPreview` only transforms a success value.

We define two operations:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) return result;
  return ok(transform(result.value));
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  if (result.ok === false) return result;
  return next(result.value);
}
```

- `mapResult`: callback `A → B` **cannot return a new Result error by contract**; it transforms only when `Ok`.
- `flatMapResult`: callback `A → Result<B,E>` can return **the next step's error** without nesting another Result layer.
- Both preserve any prior `Err` and skip calling the callback upon failure.

Complete pipeline:

```ts
function makePreview(
  raw: RawOrder,
  policy: PricingPolicy,
): Result<OrderPreview, DomainError> {
  const validated = validateOrder(raw);

  const priced = flatMapResult(
    validated,
    (order) => priceOrder(order, policy),
  );

  return mapResult(priced, renderPreview);
}
```

Each step connects with matching types:

\[
RawOrder
\xrightarrow{\text{validate}}
Result<ValidatedOrder, Error>
\xrightarrow{\text{flatMap price}}
Result<PricedOrder, Error>
\xrightarrow{\text{map render}}
Result<OrderPreview, Error>
\]

Here `Error` in the diagram is shorthand for `DomainError`.

When validation fails, `priceOrder` and `renderPreview` do not run. When pricing reports overflow, `renderPreview` does not run. If all steps succeed, we receive `OrderPreview`.

### Complete Invocation Example

```ts
const policy: PricingPolicy = {
  freeShippingThresholdVnd: 500_000 as Vnd,
  standardShippingFeeVnd: 30_000 as Vnd,
};

const success = makePreview(
  { orderId: "A-001", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);
// Ok({
//   title: "Order A-001",
//   totalLabel: "280.000 đ",
//   totalVnd: 280000
// })

const invalid = makePreview(
  { orderId: "", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);
// Err({ type: "INVALID_INPUT", field: "orderId", ... })
```

The `2 × 125,000 = 250,000` subtotal is below the free-shipping threshold, so the total is `250,000 + 30,000 = 280,000`.

The two `as Vnd` casts above assume the policy **has already been validated**. In production code, avoid granting brands via ad-hoc casts everywhere; construct policies through a validating factory and allow downstream steps to accept values only from there.

## 11. Why Are `map` and `flatMap` Different Operations?

Consider `validateOrder(raw)` returning `Result<ValidatedOrder, DomainError>`. Calling:

```ts
const nested = mapResult(
  validateOrder(raw),
  (order) => priceOrder(order, policy),
);
// Result<Result<PricedOrder, DomainError>, DomainError>
```

From the outer `Result`, the callback created **another Result**, nesting the types. When the next step can also fail, use `flatMapResult` so the output flattens to:

```ts
const flat = flatMapResult(
  validateOrder(raw),
  (order) => priceOrder(order, policy),
);
// Result<PricedOrder, DomainError>
```

Summary table:

| Callback | Operation | Output Type |
| --- | --- | --- |
| `A → B` | `map` on `Result<A,E>` | `Result<B,E>` |
| `A → Result<B,E>` | `map` | `Result<Result<B,E>,E>` |
| `A → Result<B,E>` | `flatMap` | `Result<B,E>` |

This is the practical relationship between **Functor** (transforming inside a context) and **Monad** (chaining computations sharing a context type). You do not need a heavy typeclass system to apply this to a concrete pipeline.

## 12. Using `pipe` When Every Step Returns a Pure Value

Not every pipeline needs `Result`. When each step is a pure function guaranteed to return a value, a small `pipe` helper clarifies data flow:

```ts
function pipe2<A, B, C>(
  first: (a: A) => B,
  second: (b: B) => C,
): (a: A) => C {
  return (a) => second(first(a));
}

function pipe3<A, B, C, D>(
  first: (a: A) => B,
  second: (b: B) => C,
  third: (c: C) => D,
): (a: A) => D {
  return (a) => third(second(first(a)));
}

const normalizeCode = pipe3(
  (value: string) => value.trim(),
  (value: string) => value.toUpperCase(),
  (value: string) => "ORDER-" + value,
);

console.log(normalizeCode(" a001 ")); // "ORDER-A001"
```

One benefit of `pipe3<A,B,C,D>` is that TypeScript type-checks **each connecting joint**. If step one returns `number` while step two accepts `User`, standard type-checked code reports a mismatch.

Still, generic helpers are not always better than an ordinary function:

```ts
function normalizeCodeSimple(value: string): string {
  return "ORDER-" + value.trim().toUpperCase();
}
```

Both solve the same problem; the shorter version can be easier to read. Use `pipe` when it genuinely makes **transformation order and inter-step contracts** clearer.

### Distinguishing `compose` and `pipe`

In many libraries:

- `compose(f, g)(x)` usually runs `g` first, then `f`: right-to-left reading.
- `pipe(x, f, g)` or `pipe(f, g)(x)` depending on API runs `f` then `g`: left-to-right reading.

Function names and signatures vary by library. Never guess from habit; check concrete types and examples, especially with multi-argument functions.

## 13. When an Intermediate Type Carries a Business Guarantee

Not every transformation merely "adds a few fields". Sometimes an intermediate type carries a **business invariant**.

For example, an order with a valid address and shipping method:

```ts
type Address = Readonly<{
  street: string;
  city: string;
}>;

type ShippableOrder = Readonly<{
  orderId: OrderId;
  address: Address;
  shippingMethod: "standard" | "express";
}>;
```

The name `ShippableOrder` suggests the order **meets data requirements to start shipping**. Yet "eligible to ship" might also require warehouse stock, regional eligibility, payment status, or permissions.

Accordingly:

- If a type only guarantees **presence of an address and shipping method**, name or document that exact guarantee.
- If a type means **legally/operationally cleared to ship**, validate all relevant conditions before constructing it.
- If conditions depend on **mutable external data**, the guarantee may require a timestamp, version, or re-verification at execution time.

**Intermediate types do not replace checking time-varying conditions.** An order verified in stock at 10:00 does not guarantee inventory remains at 11:00 when dispatching.

## 14. Discriminated Unions for Mutually Exclusive States

If an object uses multiple boolean flags, it can represent nonsensical states:

```ts
type WeakJob = {
  isPending: boolean;
  isRunning: boolean;
  isDone: boolean;
  error?: string;
};

// Contradictory state can be constructed:
const impossible: WeakJob = {
  isPending: true,
  isRunning: true,
  isDone: true,
};
```

A **discriminated union** expresses **mutually exclusive** states:

```ts
type JobState<T, E> =
  | Readonly<{ status: "pending" }>
  | Readonly<{ status: "running"; startedAt: number }>
  | Readonly<{ status: "succeeded"; value: T }>
  | Readonly<{ status: "failed"; error: E }>;

function summarizeJob<T, E>(job: JobState<T, E>): string {
  switch (job.status) {
    case "pending":
      return "Not started";
    case "running":
      return "Running";
    case "succeeded":
      return "Succeeded";
    case "failed":
      return "Failed";
  }
}
```

Here, `succeeded` **requires** `value`; `failed` **requires** `error`. A valid union value cannot be both `pending` and `succeeded`.

### A State Is Not an Event

For example, `JobState.status === "succeeded"` is meaningful only when created **after the operation actually finishes**. Never mark `succeeded` merely when a dispatch plan is created.

Types express design intent; correctness still depends on the program's **construction and state-transition rules**.

## 15. When a New Type Name Is Only an Alias, Not a Distinct Type

TypeScript allows:

```ts
type Email = string;
type OrderId = string;

function sendOrderEmail(id: OrderId, email: Email): void {
  // Signature illustration; no I/O performed in body.
}
```

Here `Email` and `OrderId` are both aliases for `string`. The type system **does not distinguish** them:

```ts
const email: Email = "person@example.test";
const id: OrderId = "A001";

// TypeScript accepts swapped arguments because both are string:
sendOrderEmail(email, id);
```

If argument-swapping is a real risk, use branded types or wrap parameters in an object with named fields:

```ts
type SendOrderEmailInput = Readonly<{
  orderId: string;
  recipientEmail: string;
}>;

function sendOrderEmailClear(input: SendOrderEmailInput): void {
  // Accepting an object prevents swapping string positions.
}

sendOrderEmailClear({
  orderId: "A001",
  recipientEmail: "person@example.test",
});
```

**No single option fits every system.** Named-field objects are often enough to clarify APIs; brands help when multiple layers or APIs risk mixing values sharing a primitive type.

## 16. Error Types Are Also Meaningful Intermediate Types

A pipeline does not follow only the happy path. When failing, **errors must also retain meaning** rather than collapsing into `"Error occurred"`.

In the order example, we used:

```ts
type DomainError =
  | { type: "INVALID_INPUT"; field: string; reason: string }
  | { type: "AMOUNT_OVERFLOW"; operation: "subtotal" | "total" };
```

At the API boundary, business errors can map to user messages or status codes:

```ts
type PublicError = Readonly<{
  code: "INVALID_ORDER" | "CALCULATION_FAILED";
  message: string;
}>;

function toPublicError(error: DomainError): PublicError {
  switch (error.type) {
    case "INVALID_INPUT":
      return {
        code: "INVALID_ORDER",
        message: "Order data is invalid",
      };

    case "AMOUNT_OVERFLOW":
      return {
        code: "CALCULATION_FAILED",
        message: "Unable to calculate order total",
      };
  }
}
```

`DomainError` is needed for reasoning or logging inside the core; `PublicError` controls what end users are shown. The two types differ because their **purposes differ**, not just to add extra names.

When translating error types, diagnostic details can be lost if the original error is discarded too early. Retain technical details at internal boundaries and emit sanitized messages externally. Never expose sensitive details such as tokens, stack traces, or internal query contents in public responses.

### When Steps Have Different Error Types

Suppose validation returns `Result<ValidatedOrder, ValidationError>`, while pricing returns `Result<PricedOrder, PricingError>`. To compose them, we can:

- Map both error types into a **tagged `DomainError`**.
- Use a `flatMapW` helper that widens the error type to the union `ValidationError | PricingError`.
- Handle or enrich error details at each module's boundary.

Never coerce everything to `any` or `unknown` and erase error classification. Translating error vocabularies should be a deliberate design step.

## 17. Where Do Side Effects Live in a Pipeline?

A pure data pipeline often looks like:

```text
RawOrder
  → validateOrder
  → priceOrder
  → renderPreview
  → OrderPreview
```

Yet actions like **saving an order**, **sending an email**, or **calling a payment API** affect the real world and must not be mixed into ordinary value-transformation steps.

One way to separate them is building a command plan from computed data:

```ts
type SaveOrderCommand = Readonly<{
  kind: "SaveOrder";
  orderId: OrderId;
  amountVnd: Vnd;
}>;

function makeSaveOrderCommand(
  priced: PricedOrder,
): SaveOrderCommand {
  return {
    kind: "SaveOrder",
    orderId: priced.orderId,
    amountVnd: priced.totalVnd,
  };
}
```

`makeSaveOrderCommand` **writes no data**; it only describes what needs to happen. A boundary interpreter decides when to invoke the real repository, record results, and handle failures.

Or use an explicitly injected dependency port:

```ts
type OrderRepository = Readonly<{
  save: (command: SaveOrderCommand) => Promise<void>;
}>;

async function persistOrder(
  command: SaveOrderCommand,
  repository: OrderRepository,
): Promise<void> {
  await repository.save(command);
}
```

Calling `persistOrder` causes side effects **at runtime**, while constructing `SaveOrderCommand` is a pure data transformation. The two parts can be tested differently.

**Warning:** `Promise<void>` from `save` can reject; the system must define error, retry, idempotency, and transaction-boundary contracts. A `SaveOrderCommand` type is not proof of successful persistence.

## 18. When Asynchronous Steps or Time-Varying Data Are Involved

Composing pure functions differs from composing **asynchronous tasks**. Suppose promotional pricing requires querying an external service before calculating totals:

```ts
type Discount = Readonly<{
  percent: number;
}>;

type DiscountPorts = Readonly<{
  fetchDiscount: (orderId: string) => Promise<Discount | undefined>;
}>;

async function fetchDiscountFor(
  order: ValidatedOrder,
  ports: DiscountPorts,
): Promise<Discount | undefined> {
  return ports.fetchDiscount(order.orderId);
}
```

A synchronous `Array.map` or `pipe3` does not await `Promise` values automatically. When async is needed, write explicit `async/await` orchestration or use `Task`/`ReaderTask` with matching combinators.

Distinguish:

1. **Data types at each step:** `ValidatedOrder`, `Discount`, `PricedOrder`.
2. **Computational context:** `Promise<...>`, `Result<...,E>`, or `Promise<Result<...,E>>`.
3. **Execution timing:** a call returning a Promise typically starts I/O immediately upon invocation.
4. **Data freshness:** a discount verified upfront may expire by the time payment confirms.

### Combining Async and Result

An async operation may return:

```ts
type LookupError = Readonly<{
  type: "DISCOUNT_SERVICE_UNAVAILABLE";
}>;

async function loadDiscount(
  orderId: string,
): Promise<Result<Discount | undefined, LookupError>> {
  // Illustrates data shape; performs no real network call.
  return ok(orderId === "A-001" ? { percent: 10 } : undefined);
}
```

`Promise<Result<...>>` means once the task finishes, we receive a typed success or failure outcome. Yet the outer Promise **can still reject** from unhandled exceptions; do not assume Result captures every possible runtime error.

If the promo lookup error type differs from the pricing error type, specify how to convert or unify them. "Making a pretty single pipeline" matters less than **accurately identifying states and error paths**.

## 19. Testing by Intermediate Type, Not Only the Final Output

A multi-step pipeline should be tested **per state transition**.

### Testing the Validation Stage

Inputs should include:

- Missing, non-string, empty, or oversized order IDs.
- Quantities `0`, negative, decimal, `NaN`, infinity, or exceeding safe integers.
- Negative or non-numeric unit prices.
- Valid inputs after normalizing order IDs.

Verify not just `ok === true/false`, but also the reported **error kind** and **field**.

### Testing the Pricing Stage

Given validly constructed `ValidatedOrder` values:

- Orders below the free-shipping threshold.
- Orders at the exact threshold qualifying for free shipping per rule.
- Exact monetary totals in the chosen unit.
- Multiplication exceeding `Number.MAX_SAFE_INTEGER` returning `AMOUNT_OVERFLOW`.
- Validly supplied policy; policy validation itself needs dedicated boundary tests.

### Testing the Render Stage

`renderPreview` should accept `PricedOrder` built from accurate calculations and return the right labels, units, and locale formatting. It needs no mock repositories or API calls.

### Testing the Full Pipeline

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const policy: PricingPolicy = {
  freeShippingThresholdVnd: 500_000 as Vnd,
  standardShippingFeeVnd: 30_000 as Vnd,
};

const good = makePreview(
  { orderId: "A-001", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);

assert(good.ok === true, "Valid order must produce preview");

if (good.ok === true) {
  assert(good.value.totalVnd === 280_000, "Incorrect total");
}

const bad = makePreview(
  { orderId: "A-002", quantity: -1, unitPriceVnd: 100_000 },
  policy,
);

assert(bad.ok === false, "Negative quantity must fail");

if (bad.ok === false) {
  assert(bad.error.type === "INVALID_INPUT", "Wrong error type");
}
```

These examples are **illustrative checks**, not a full Content QA suite or comprehensive test suite. Production systems can add property-based tests covering limits, invariants, and step composition.

## 20. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Every step takes and returns `any` or `object` | Contracts and processing state invisible | Use explicit types per stage |
| Every step returns `Order` while quietly adding fields | Easy to confuse "validated" with "priced" | Create clear `ValidatedOrder`, `PricedOrder` types |
| Casting `RawOrder as ValidatedOrder` | Skips real data validation | Create validated types only through validation functions |
| Using `number` indiscriminately for quantities and money | Easy to pass wrong units | Clear field names, object params, or brands when needed |
| Over-branding every tiny variable | Verbose code, fake casts everywhere | Brand only where real business guarantees apply |
| Calling `map` when callback returns Result | Nested `Result<Result<...>>` | Use `flatMap`/`bind` to merge error channels |
| Turning every error into `"Error occurred"` | Diagnostic context lost | Use tagged error unions, translate at boundaries |
| Treating `Promise` as an immediate value | Wrong I/O ordering or missing awaits | Use clearly typed async orchestration |
| Mixing data persistence into pricing | Hard to test and reuse | Separate pure core and effect boundaries |
| Creating a dozen types just to rename one field | Cognitive overhead exceeds benefit | Add types only when marking useful guarantees |
| Setting `PaidOrder` before payment completes | Invalid business state | Create state only after real confirmation |
| Trusting brands or `Readonly` as runtime checks | Data can still be invalid/mutable | Validate at runtime and enforce immutability properly |

## 21. Criteria for Choosing the Number of Intermediate Types

There is no formula demanding "every function must have its own output type". The right number of intermediate types is the count that makes the system **easy to understand, hard to misuse, and straightforward to maintain**.

An intermediate type is usually worth creating when at least one holds:

1. A step has completed a **significant check or business state transition**.
2. Multiple functions consume data in that state.
3. The same primitive type currently stands for **two easily confused meanings**.
4. There is risk of calling an operation before preconditions are met, e.g., pricing before validation.
5. The type separates **pure rules** from **boundary/I/O data**.
6. The type provides a central place to define and test **invariants**.

Conversely, no separate type is needed if a tiny one-off `trim` introduces no new guarantee and extra steps cause readers to lose the workflow thread.

### Naming Guidelines

Prefer names that tell **meaning**:

- `RawUserInput`, `ParsedRequest`, `ValidatedOrder`.
- `PricedOrder`, `ShippingQuote`, `OrderPreview`.
- `PaymentAuthorized` only when authorization evidence is confirmed.

Avoid names describing only pipeline position such as `Data2`, `StepBOutput`, or `NextInput`, because inserting a step breaks the names and explains nothing about the business.

## 22. Practice Exercises

### Exercise 1 — Choose the Right Type

A `calculateInvoice` function must accept only validated orders. Should it be declared as `(raw: RawOrder) => Invoice` or `(order: ValidatedOrder) => Result<PricedOrder, PricingError>`?

**Suggested Answer:** The second signature expresses **preconditions** and the possibility of pricing failure. Whether to return `Result` depends on actual numeric ranges and pricing rules; if failure is guaranteed impossible, returning `PricedOrder` directly is fine.

### Exercise 2 — Spot the Type Error

Given:

```ts
function validate(raw: RawOrder): Result<ValidatedOrder, DomainError> {
  return validateOrder(raw);
}

function price(
  order: ValidatedOrder,
  policy: PricingPolicy,
): Result<PricedOrder, DomainError> {
  return priceOrder(order, policy);
}

// Why can't this be called directly?
// price(validate(raw), policy);
```

**Answer:** `validate(raw)` has type `Result<ValidatedOrder,DomainError>`, not `ValidatedOrder`. Unwrap the Result context via `flatMapResult(validate(raw), valid => price(valid, policy))` so pricing runs only on the success branch.

### Exercise 3 — Naming Types by State

An address-entry flow has three states: raw form data, validated address data, and shipping quote output. Name three meaningful types.

**Suggested Answer:** `RawAddressInput`, `ValidatedAddress`, and `ShippingQuote`. These names state clearly what has been checked or computed.

### Exercise 4 — Missing Validation via Type Cast

Given:

```ts
const raw: unknown = { quantity: -5 };

// Does this actually validate?
// const order = raw as ValidatedOrder;
```

**Answer:** No. `as` is a directive to the type checker and runs no business checks. Validate shape and value ranges before constructing `ValidatedOrder` via a trusted function.

### Exercise 5 — `map` and `flatMap`

Given:

```ts
declare const parsed: Result<ValidatedOrder, DomainError>;
declare const policy: PricingPolicy;

const nested = mapResult(parsed, (x) => priceOrder(x, policy));
```

What type does `nested` have? How do you obtain `Result<PricedOrder, DomainError>`?

**Answer:** `Result<Result<PricedOrder,DomainError>,DomainError>`. Use `flatMapResult(parsed, x => priceOrder(x, policy))` to combine error channels and flatten one Result layer.

### Exercise 6 — Avoiding Mixing Two Numbers

A system has `quantity: number` and `priceVnd: number`. Are clear field names sufficient, or when should `Quantity` and `Vnd` be used?

**Suggested Answer:** For small APIs, named-field parameter objects can suffice. Brands help when many modules/arguments share the same primitive type and could be swapped, or when domain bounds must be enforced via validation. Brands do not replace runtime checks.

### Exercise 7 — Stateful Values

A job must represent `pending`, `running`, `succeeded`, and `failed`. Why is a union with a `status` field and branch-specific data usually better than four boolean flags?

**Answer:** A union makes states mutually exclusive and requires success to carry a value and failure to carry error details. Boolean flags allow contradictory combinations like both running and finished.

### Exercise 8 — Types Before and After I/O

A function builds `SaveOrderCommand` and an interpreter persists the order later. Can `SavedOrder` be used as the return type of the command-builder function?

**Answer:** No, because building the command only describes intent. `SavedOrder` or `PersistedOrder` is meaningful only after storage confirms persistence succeeds under its contract.

### Exercise 9 — Refactoring a Pipeline

Given three pure steps: `trim: string → string`, `parse: string → Result<number,E>`, `format: number → string`. Organize the pipeline so parse errors are preserved.

**Reference Answer:**

```ts
type E = Readonly<{ code: "INVALID_NUMBER" }>;
type R<T> = Result<T, E>;

function parseNumber(text: string): R<number> {
  const n = Number(text);
  return Number.isFinite(n)
    ? ok(n)
    : err({ code: "INVALID_NUMBER" });
}

function makeLabel(input: string): R<string> {
  const parsed = parseNumber(input.trim());
  return mapResult(parsed, (n) => "Value: " + n);
}
```

`trim` is a pure step guaranteed to return a string; `parseNumber` produces a Result; `mapResult` formats only when parsing succeeds and preserves the error on failure.

## 23. Key Takeaways

**Composing multi-step pipelines with meaningful intermediate types** is not about inventing types for every variable. It is about **naming and verifying significant state transitions** in processing: from untrusted data to validated data, from validated data to computed results, from business results to display models or I/O actions.

Each function should declare **which state of data it needs** and **which guarantees it produces**. `map` chains pure value transforms inside a context; `flatMap` chains steps that can also fail; `Result` preserves error paths; tagged unions and brands reduce confusion in complex contracts. Still, type systems cannot replace runtime validation, purity does not come from function names alone, and I/O operations need dedicated boundaries and error rules. The ultimate goal is **a pipeline that is readable, independently testable, and harder to misuse**, not the highest possible level of abstraction.
