# Balancing Generality with Readability and Current Needs

## 1. The Design Question: How General Is Enough?

In Functional Programming, ideas like **pure functions**, immutable data, higher-order functions, composition, and context-describing data types help us reuse logic. Once comfortable with `map`, `filter`, `reduce`, Functor, or Monad, learners easily drift from "a small function solving a concrete problem" to "a generic library handling every scenario".

However, **a more general function is not automatically a better design**. Every layer of abstraction carries cost: types to understand, configuration parameters, error messages, execution rules, debugging traces, and test scope. In a project, generality is useful only when it addresses **real variation or solidly grounded variation**, rather than obscuring the current business domain.

Compare two approaches:

```ts
// Approach 1: expresses current need directly.
function activeCustomerEmails(
  customers: ReadonlyArray<Customer>,
): string[] {
  return customers
    .filter((customer) => customer.active)
    .map((customer) => customer.email);
}
```

```ts
// Approach 2: builds a generic engine for every kind of pipeline.
function runPipeline<A, B, C>(
  input: ReadonlyArray<A>,
  predicate: (value: A) => boolean,
  select: (value: A) => B,
  transform: (value: B) => C,
): C[] {
  return input.filter(predicate).map(select).map(transform);
}
```

The two snippets have **different contracts**: approach 2 always forces an extra `transform` step and strips "active customer" and "email" out of the function name. If there is currently only one customer query, approach 2 can make code **harder to read** without addressing any clear need.

Furthermore, the first example assumes `Customer` has validated `active: boolean` and `email: string`. If emails can be missing or customers may not be opted into notifications, both approaches still lack business rules. Making a function generic does not replace **clarifying data contracts**.

This lesson belongs to the **Functional Design** chapter in the **FUNCTIONAL_PROGRAMMING** module: learning to reason about pure functions, immutability, composition, recursion, lazy evaluation, Functor/Monad, and the trade-offs of applying functional style to software design. The goal is choosing a **useful level of abstraction**, not proving that every problem needs an FP framework.

### Desired Outcomes

After this lesson, you will be able to:

1. Distinguish **genuine reuse** from **speculative generalization**.
2. Decide when to keep a domain-specific function, extract a helper, write a higher-order function, or use an existing abstraction.
3. Build APIs that preserve purity and clear data types while staying easy to read at call sites.
4. Spot signs of premature abstraction: excessive configuration, hard-to-infer generics, erased errors, and lost domain naming.
5. Refactor based on **observed variation**, backed by behavior-preserving tests.
6. Weigh performance, side effects, data lifecycles, and team learning costs.

## 2. Both Extremes Have a Price

### 2.1. Writing Everything from Scratch Everywhere

Suppose three parts of an application each sum a numeric field. Repeating nearly identical loops across them leads to:

- Multiple places to patch when a bug is found.
- Unintentionally diverging rules for empty inputs or invalid values.
- Each spot deciding separately how to handle machine numbers, rounding, and overflow.
- Difficulty telling shared rules apart from domain-specific logic.

Extracting a summation operation with a **stable contract** can reduce bugs and centralize testing.

### 2.2. Forcing Everything into One Generic "Engine"

An overly broad abstraction often shows these signs:

```ts
type PipelineConfig<T> = Readonly<{
  enabled?: boolean;
  sort?: boolean;
  reverse?: boolean;
  skipEmpty?: boolean;
  ignoreErrors?: boolean;
  before?: (value: T) => T;
  after?: (value: T) => T;
  custom?: (value: T) => unknown;
}>;

// Anti-pattern example: configuration keeps growing; meanings of flag
// combinations and result types are no longer clear from the signature.
```

When each new requirement is solved by adding a flag, the API quickly accumulates dozens of combinations. Some combinations conflict or exist for just one caller. Readers must decode **how flags interact** before knowing what the program actually does.

The sweet spot lies between the two extremes:

> **Generalize what has proven to be shared; keep domain meaning and unstable policies separate.**

Good design does not aim to maximize reuse. It aims to minimize the total cost of **reading, changing, testing, and operating** in the current product context.

## 3. Four Common Levels of Abstraction

Generality can be viewed in levels, each suited to a different class of problems.

| Level | Form | When Usually Appropriate | Risks |
| --- | --- | --- | --- |
| **1. Concrete business function** | `calculateInvoice(lines)` | Clear domain rules, used in only a few places | Simple technical mechanics may repeat |
| **2. Narrowly contracted helper** | `sumBy(items, select)` | Multiple places genuinely perform the same operation | Applying helper to wrong numeric domain or preconditions |
| **3. Higher-order function configuring behavior** | `filter(predicate)`, `map(f)` | Shared control structure, variation lives in callbacks | Too many callback layers, harder debugging |
| **4. Library-level polymorphic abstraction** | Functor, Monad, Traversable, effect system | Many structures share laws, team knows the model | Complex types, learning and integration cost |

Do not treat this as a mandatory ladder from 1 to 4. For a SKU validation rule used only during order creation, a **concrete business function** may be the final destination. For array mapping, built-in **`Array.map`** beats a custom re-implementation.

### 3.1. "Abstract" and "General" Are Related Yet Distinct Concepts

A function can **abstract intent** behind a domain name without accepting more input types:

```ts
function eligibleForFreeShipping(
  totalVnd: number,
): boolean {
  return totalVnd >= 500_000;
}
```

This function is completely concrete, yet its name expresses **a policy that can change**. Naming hides the threshold detail so call sites do not repeat a magic constant.

Conversely, a generic function like `<T>(value: T) => value` is maximally general in types, yet communicates nothing about **which business rule** is running. In software design, clarity of intent can matter more than how many types a function accepts.

## 4. Start from Observable Needs

Before creating a new helper, write a brief problem description:

- What are the actual inputs, and how strongly are they guaranteed?
- Which fields must the output contain, with what types and order?
- What are success and error conditions?
- Which policies are currently fixed: rounding, missing data, timezone, ordering, permissions?
- How many places truly share the exact same behavior?
- Would a likely near-term change affect all those places in **the exact same way**?

An abstraction should hide only **variation that does not matter to the caller**. If it hides a critical business invariant, the value of reuse may be less than the cost of comprehension.

### 4.1. An Example with Monetary Policies

Two tasks may both use addition yet have different contracts:

1. Summing product quantities: needs non-negative integers, safely handled with `number` within safe bounds.
2. Summing money: needs currency units, overflow limits, rounding, and discount policies.

Both may use `reduce((a,b) => a+b,0)` at the machine level, yet you should not assume they are **the same business operation**.

```ts
const quantities = [2, 1, 3];
const count = quantities.reduce((a, b) => a + b, 0);
// 6

const prices = [199_000, 50_000];
const totalVnd = prices.reduce((a, b) => a + b, 0);
// 249000
```

Structurally they look identical, yet creating a generic `moneySum` for all numbers easily conflates domain constraints. Conversely, if you need several sums **over already-validated data** with no extra monetary policies, a narrow `sumBy` makes sense.

## 5. Case Study: Designing Order Invoice Totals

Let's move from a concrete function to a reusable helper, then identify the boundary **beyond which we should not generalize**.

### 5.1. Data Model and Errors

```ts
type LineItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Invoice = Readonly<{
  lineCount: number;
  quantity: number;
  totalVnd: number;
}>;

type InvoiceError = Readonly<{
  code: "invalid_quantity" | "invalid_price" | "amount_overflow";
  lineIndex: number;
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

Here amounts are represented in **integer VND** to avoid per-step rounding. `number` represents integers accurately only within `Number.isSafeInteger`. If the business needs huge numbers or fractional currencies, change the model rather than merely adjusting a summation function's generics.

### 5.2. Concrete, Readable, Validated Version

```ts
function calculateInvoice(
  lines: ReadonlyArray<LineItem>,
): Result<Invoice, InvoiceError> {
  let quantity = 0;
  let totalVnd = 0;

  for (const [lineIndex, line] of lines.entries()) {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0
    ) {
      return err({ code: "invalid_quantity", lineIndex });
    }

    if (
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      return err({ code: "invalid_price", lineIndex });
    }

    const lineTotal = line.quantity * line.unitPriceVnd;

    if (
      !Number.isSafeInteger(lineTotal) ||
      !Number.isSafeInteger(totalVnd + lineTotal) ||
      !Number.isSafeInteger(quantity + line.quantity)
    ) {
      return err({ code: "amount_overflow", lineIndex });
    }

    quantity += line.quantity;
    totalVnd += lineTotal;
  }

  return ok({
    lineCount: lines.length,
    quantity,
    totalVnd,
  });
}
```

Sample inputs:

```ts
const items: ReadonlyArray<LineItem> = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 120_000 },
  { sku: "PEN", quantity: 3, unitPriceVnd: 15_000 },
];

calculateInvoice(items);
// ok({ lineCount: 2, quantity: 5, totalVnd: 285000 })

calculateInvoice([]);
// ok({ lineCount: 0, quantity: 0, totalVnd: 0 })
```

**Notable detail:** The loop uses a local `let` accumulator without mutating `lines` or shared data. Under input snapshot assumptions, the function is a deterministic value transformation with encapsulated temporary state. Purity does not mean an absolute ban on internal local assignment.

The name `calculateInvoice` conveys intent. `InvoiceError` records the error code and line index. An ultra-generic helper accepting only a numeric callback would struggle to preserve those invariants unless callers re-checked everything themselves.

### 5.3. Should `sumBy` Be Extracted Right Away?

Suppose another report needs totals of already-validated metrics. We can extract a helper **carrying no validation policy**:

```ts
function sumBy<T>(
  items: ReadonlyArray<T>,
  select: (item: T) => number,
): number {
  let total = 0;

  for (const item of items) {
    total += select(item);
  }

  return total;
}

const totalQuantities = sumBy(
  items,
  (item) => item.quantity,
);
// 5
```

`sumBy` takes a selector `T → number`, working across many `T` types. Yet it **does not automatically check integers, overflow, NaN, or selector side effects**. Do not replace `calculateInvoice` with multiple `sumBy` calls if doing so causes critical business checks to be forgotten.

Better decisions are:

- Keep `calculateInvoice` responsible for **invoicing rules**.
- Use `sumBy` only where **inputs are already validated** and plain addition is wanted.
- If multiple calculations truly need the same safe-integer policy, extract a **narrow safe-integer helper** with explicit error types rather than building an "all-purpose arithmetic engine".

### 5.4. Why `sumBy` Can Be Suboptimal When Aggregating Multiple Metrics

If you need `lineCount`, `quantity`, and `totalVnd` together, calling `sumBy` multiple times scans the array repeatedly, scatters validation, and constructs outputs in pieces. One clear loop is often better than three passes with different validation logic.

The goal of "functional design" is not maximizing `reduce` calls, but **expressing computations that are testable and maintainable**. A pure `reduce` or a locally scoped accumulator loop can both serve that goal.

## 6. Signs of a Genuine Shared Abstraction

Two syntactically similar code blocks **should not automatically** share one function. Check whether they share:

1. **The same reason to change:** if the shared rule changes, all call sites want to change together.
2. **The same invariants:** empty cases, errors, units, and ordering are handled identically.
3. **The same input/output data model** expressible cleanly with types.
4. **No need to pass lots of flags** to restore individual exceptions.
5. **A meaningful shared name** that explains itself at call sites.
6. **A shared test suite** verifying behavior across uses.

Sometimes two 10-line blocks look identical today by coincidence, yet evolve differently as business rules diverge. Extracting prematurely creates **change coupling** where none existed.

### 6.1. The Rule of Three Is a Guideline, Not a Law

A pragmatic approach:

- First time: implement the problem accurately and clearly.
- Second time: compare the two cases and note differences.
- Third time a **stable pattern** repeats: consider extracting an abstraction.

You do not have to wait for strictly three copies if two places share a complex algorithm that must stay in sync or obeys clear algebraic laws. Conversely, three similar blocks with **diverging policies** may belong apart.

A better question than repetition count is: *"Can I write one single contract that every caller genuinely wants to follow?"*

## 7. Name After the Domain Before Reaching for Generics

Names like `process`, `handle`, `transform`, and `execute` carry little information. When combined with multiple type parameters and nested callbacks, readers must reverse-engineer intent from implementation details.

Compare:

```ts
// Hard to read without context:
const total = process(lines, select, validate, combine, initial);

// Clearer intent:
const invoice = calculateInvoice(lines);
```

When business configurability is needed, prefer **clearly named configuration values** over inscrutable callback lists:

```ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

function shippingFee(
  orderTotalVnd: number,
  policy: ShippingPolicy,
): number {
  return orderTotalVnd >= policy.freeThresholdVnd
    ? 0
    : policy.standardFeeVnd;
}
```

This signature still needs boundary validation for `policy` and `orderTotalVnd` if they come from external sources. Yet it clarifies that **the real parameters are delivery rules**, rather than a callback framework trying to solve all pricing styles.

### 7.1. Domain Functions Can Call Narrow Generic Helpers Underneath

We do not have to pick strictly between "only domain functions" and "only generic libraries". We can layer them:

```text
Business orchestration code
        │
        ▼
calculateInvoice / shippingFee / validateCustomer
        │
        ▼
Narrow helpers such as sumBy, groupBy, mapResult
        │
        ▼
Array.map / reduce / Map / built-in language operations
```

At each layer, readers only need to understand the **contract of the layer below**, rather than tracing the entire mechanism just to read current logic.

## 8. Higher-Order Functions: Separate Iteration Structure from Varying Policy

**Higher-order functions** accept or return functions, sharing **control patterns** without hard-coding specific behaviors. `filter`, for instance, is a stable abstraction: list traversal is shared while the predicate varies.

```ts
type Customer = Readonly<{
  id: string;
  email: string;
  active: boolean;
  verified: boolean;
}>;

const customers: ReadonlyArray<Customer> = [
  { id: "C-1", email: "a@example.test", active: true, verified: true },
  { id: "C-2", email: "b@example.test", active: true, verified: false },
  { id: "C-3", email: "c@example.test", active: false, verified: true },
];

const canReceiveNotice = (c: Customer): boolean =>
  c.active && c.verified;

const recipients = customers
  .filter(canReceiveNotice)
  .map((c) => c.email);

// ["a@example.test"]
```

Here `filter` and `map` are **existing** general abstractions, while `canReceiveNotice` is a **named business rule**. This is usually better than writing a huge `selectAndNotifyEligibleCustomers` or inventing a new `generalFilteringEngine`.

### 8.1. Do Not Turn Every Condition into Dynamic Callback Configuration

Certain variations fit higher-order functions well:

- `predicate` varying per filtering site.
- `select` varying per mapping site.
- `combine` performing an aggregation with clear laws.
- `onError` as a callback only when **error policy genuinely varies**.

However, if the business requires enforcing the same security condition everywhere, turning that check into an optional callback allows callers to **accidentally or deliberately bypass** the invariant. Generalization must preserve mandatory rules, not make every rule optional.

## 9. Function Composition: Streamline Data Flow Without Hiding Order

Given `f: A → B` and `g: B → C`, composition `g ∘ f` applies `f` first, then `g`. A `pipe2` helper clarifies left-to-right flow:

```ts
function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C,
): (value: A) => C {
  return (value) => second(first(value));
}

const trim = (value: string) => value.trim();
const lower = (value: string) => value.toLowerCase();

const normalize = pipe2(trim, lower);

normalize("  HELLO "); // "hello"
```

This is just enough abstraction when composing two steps frequently. However, a `pipe` accepting **arbitrary step counts, arbitrary effects, and arbitrary types** can produce unreadable types or fall back to `any`.

Example of an overly loose implementation:

```ts
// Example to avoid when it erases all type relationships:
function unsafePipe(
  ...steps: Array<(value: any) => any>
): (input: any) => any {
  return (input) =>
    steps.reduce((value, step) => step(value), input);
}

const broken = unsafePipe(
  (n: number) => n + 1,
  (s: string) => s.toUpperCase(),
);

// TypeScript cannot catch type mismatches at this boundary.
```

Using `any` makes every callback appear type-compatible. Yet at runtime, `broken(3)` throws when calling `toUpperCase` on a number. Generics help only when they **preserve type relationships**, not merely make signatures look polymorphic.

### 9.1. Point-Free Style Is Just One Expressive Choice

Compare two styles:

```ts
const codes = customers.map((customer) => customer.id);

const selectId = (customer: Customer): string => customer.id;
const codesWithNamedFunction = customers.map(selectId);
```

Both are clear. `selectId` is worth extracting only if the name adds meaning, is reused, or improves readability.

Conversely, collapsing `array.map((text) => parseInt(text, 10))` into `array.map(parseInt)` is **broken**: `map` passes `index` as the second argument to `parseInt`, which `parseInt` treats as the radix. Thus refactoring to point-free is not a purely syntactic change; check **arity**, `this`, extra arguments, and side effects.

## 10. Generic Types: Preserve Type Relationships Instead of Erasing Meaning

Good generics express invariant relationships between input types and output types.

```ts
function firstOrNone<T>(
  items: ReadonlyArray<T>,
): T | undefined {
  return items[0];
}

const firstNumber = firstOrNone([10, 20]);
// number | undefined

const firstLabel = firstOrNone(["A", "B"]);
// string | undefined
```

The function does not care whether `T` is a number or string; retrieving the first item behaves identically. The generic captures precisely that **the output shares the input's element type**.

A sign of poor abstraction is replacing every type with `unknown` and casting at call sites:

```ts
function firstUnknown(
  items: ReadonlyArray<unknown>,
): unknown {
  return items[0];
}

// Callers must inspect/cast to learn what the result means.
```

`unknown` is not always bad: it fits **untrusted data boundaries** well. Yet when a function already knows the `T → T` relationship and uses `unknown`, the API discards information needlessly.

### 10.1. Generics Do Not Replace Business Unions

A validation result might be:

```ts
type ValidationError = Readonly<{
  code: "missing_sku" | "invalid_quantity";
  field: "sku" | "quantity";
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: ReadonlyArray<ValidationError> }>;
```

Here generic `T` holds the success value type, while **error codes** remain a specialized union. Defining `UniversalResponse<T, E, Context, Meta, Flags>` is unnecessary when there is currently only one validation policy.

## 11. When `Option` and `Result` Improve Readability

Plain data types are not the only readable choice. Abstractions like `Option` or `Result` can **simplify** code when they express a genuinely recurring state.

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return input.ok
    ? { ok: true, value: f(input.value) }
    : input;
}
```

`mapResult`'s contract is transforming **only the success branch**. This helper earns reuse when many screens/workflows use `Result`.

Yet if only one spot has a single `if (!result.ok) return result`, writing it out directly can be clearer than creating a new helper just to save one line. Do not force Monads onto every conditional sequence.

### 11.1. Pick the Right Context Layer, Do Not Erase Errors

For a data-loading operation:

- `Option<Customer>` means customer present or absent.
- `Result<Customer, LookupError>` means query succeeded or failed with a cause.
- `Result<Option<Customer>, LookupError>` means query may fail; even if it succeeds, the record might not be found.

If you "simplify" by turning every error into `none` to reduce branches, callers cannot distinguish "not found" from "access denied". Aim for **readable APIs that preserve business information**.

### 11.2. When Are Functor/Monad the Right Abstraction?

When multiple transformations share a context with stable laws and conventions, `map` and `flatMap` eliminate repetitive error-checking boilerplate. When there is just one `Result`-returning function with no dependent chain, explicit data types may suffice.

Do not build a polymorphic framework supporting **every structure `F<A>`** merely because the project uses Arrays and Results. TypeScript lacks native higher-kinded types found in some FP languages; generic typeclass encodings often require complex type machinery. Accept that cost only with real reuse demand and team fluency.

## 12. Error Contracts: What Belongs to Helpers vs. Business Logic?

The same parsing operation may be reused across places, while **error handling** differs:

```ts
function parsePositiveInteger(
  text: string,
): number | undefined {
  if (!/^[1-9][0-9]*$/.test(text)) return undefined;

  const value = Number(text);
  return Number.isSafeInteger(value)
    ? value
    : undefined;
}
```

This helper does one thing well: parse a positive integer string per character rules and safe bounds. It does not decide:

- Which language displays the error to users.
- Whether to abort the whole batch or collect all errors.
- Which CSV row failed.
- Which HTTP status code to return.
- Whether to retry.

Those belong to the business layer or application boundaries. Stuffing `onInvalid`, `retry`, `httpCode`, `rowIndex`, and `localize` into the helper mixes **parsing** with **orchestration and error presentation**.

### 12.1. Keep Errors Structured

```ts
type FieldError = Readonly<{
  field: "quantity";
  code: "invalid_positive_integer";
}>;

function validateQuantity(
  text: string,
): Result<number, FieldError> {
  const parsed = parsePositiveInteger(text);

  return parsed === undefined
    ? { ok: false, error: {
        field: "quantity",
        code: "invalid_positive_integer",
      } }
    : { ok: true, value: parsed };
}
```

`parsePositiveInteger` can be a shared helper, while `validateQuantity` carries a business name and field-level error. Separating the two tiers prevents UI changes from altering parsing algorithms.

## 13. Configuration Helps When Variants Are Truly Independent

Configuration fits when multiple products share one algorithm yet vary in a few clearly defined parameters.

Shipping policy example:

```ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

const standardPolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

const promotionPolicy: ShippingPolicy = {
  freeThresholdVnd: 250_000,
  standardFeeVnd: 20_000,
};

shippingFee(300_000, standardPolicy);  // 30000
shippingFee(300_000, promotionPolicy); // 0
```

This configuration has **two clear variants**, needing no scattered callbacks or `if` statements. Still, ensure `policy` is validated and passed as a **stable snapshot**. Reading policy from mutable global config could cause a quote calculation to shift mid-flight.

### 13.1. When Flags Weaken Abstractions

If you see:

```ts
type ShippingOptions = Readonly<{
  allowFree?: boolean;
  forceStandard?: boolean;
  ignoreThreshold?: boolean;
  specialCustomer?: boolean;
  legacyMode?: boolean;
}>;
```

before adding another flag, ask:

- Are any flag combinations nonsensical or contradictory?
- How many combinations are actually used?
- Is precedence among flags expressed in types?
- Should these variants be **distinct named policies**?

Multiple boolean options create a large state space that is hard to test. When there are only two or three real behavior modes, a **discriminated union** is clearer:

```ts
type ShippingMethod =
  | Readonly<{ kind: "standard"; feeVnd: number }>
  | Readonly<{ kind: "free" }>;

function feeByMethod(method: ShippingMethod): number {
  return method.kind === "free" ? 0 : method.feeVnd;
}
```

This makes invalid states harder to represent. Conversely, it does not automatically anticipate every future extension; choose unions based on actual known options.

## 14. Design Around Axes of Change, Not Syntactic Shape

Two functions both using `reduce` should not necessarily merge if their **reasons to change** differ.

Example:

```ts
const countProducts = (products: ReadonlyArray<unknown>) =>
  products.length;

const totalStock = (
  products: ReadonlyArray<{ stock: number }>,
): number =>
  products.reduce((acc, product) => acc + product.stock, 0);
```

Both could be written with `reduce`, yet `countProducts` only needs `length`. Creating an `aggregateProducts` function with custom callbacks and seed values for both forces readers through an unnecessary abstraction just to count items.

Conversely, three functions repeating the exact **postal-code validation and normalization** rule—duplicating regexes, parsing, and errors—are strong candidates for a shared helper: all three change together when validation rules change.

### 14.1. Avoid Abstractions Based on "A Few Duplicated Lines"

The design question is not "can I extract identical code?" but:

> "If this behavior changes, will all callers want to change **according to the exact same decision**?"

If the answer is no, keeping two short, distinctly named functions can reduce coupling.

## 15. Just Enough Abstraction in Asynchronous Handling

Real applications perform I/O: HTTP calls, DB reads, event writes. An abstraction generalizing all effectful tasks often creates trouble if it hides **ordering, errors, retries, and cancellation**.

### 15.1. Keep the Calculation Core Independent of Repositories

```ts
type Repository = Readonly<{
  loadItems: (orderId: string) =>
    Promise<ReadonlyArray<LineItem>>;
}>;

async function createInvoiceFromRepository(
  orderId: string,
  repository: Repository,
): Promise<Result<Invoice, InvoiceError>> {
  const lines = await repository.loadItems(orderId);
  return calculateInvoice(lines);
}
```

`calculateInvoice` transforms a snapshot. `createInvoiceFromRepository` has side effects because it calls the repository and **can reject its Promise** if loading fails. That is **not** modeled in `InvoiceError`. A real app must choose whether to normalize infrastructure errors into `Result` or let exceptions bubble to a dedicated error-catching layer.

Instead of immediately building a `UniversalEffectRunner`, specify actual requirements:

- Which network errors need retries?
- Are timeouts needed?
- Is per-order sequencing mandatory?
- Is idempotency required on writes?
- Do business errors and infrastructure errors use separate channels?

Only when multiple flows share one stable policy is extracting a shared orchestrator worthwhile.

### 15.2. `Promise.all` Does Not Replace Every Loop

When tasks are **independent**, `Promise.all` can reduce latency by running concurrently. Yet it starts already-created tasks, does not cancel sibling tasks on error, and can cause load spikes.

When later steps depend on earlier results, sequential `await` may be the right contract. If concurrency limits are needed, a bounded scheduler or helper may be necessary—yet do not build a parallel engine when you only have three small requests and no proven need.

**Generality cannot compensate for choosing the wrong execution semantics.**

## 16. Reuse Across Modules: Prefer Stable Contracts

A helper inside one file can be edited easily alongside its callers. Once moved into a shared library consumed by many teams, **the cost of changing the API rises**.

Before making a function a public API, examine:

- Are the name and description independent of any single screen?
- Are edge cases clearly defined?
- Are error policies, empty values, and output ordering clear?
- Do generics preserve types, or must callers cast everywhere?
- How will versioning compatibility be handled?
- Will new requirements break old callers?
- Are there law/contract tests protecting invariants?

An **unstable** abstraction should usually remain near its call sites first so the team can observe how it evolves.

### 16.1. Public Layer vs. Internal Layer

```text
Sales Application
   ├── calculateInvoice()       [business logic, exposed to module]
   ├── validateQuantity()       [business logic, exposed as needed]
   └── sumBy()                  [internal helper, share only if needed]

Shared Utility Library
   ├── map / filter              [use standard APIs]
   └── stabilized helpers        [with contracts & tests]
```

Moving a helper into a shared library too early creates bidirectional change coupling: editing one place forces adjustments across modules. **Not every helper needs its own package.**

## 17. Readability: Can Callers See the Data Flow?

One way to evaluate an abstraction is looking at **call sites**, not just definitions.

Review questions:

1. Reading one statement, can you tell inputs and outputs accurately?
2. Must you open five files to find the real logic?
3. Do names express **business intent**?
4. Which errors can occur and where do they surface?
5. Do types help the IDE catch mismatched connections between steps?
6. When debugging, can you tell which callback runs first?
7. Can tests run core calculations without network or DB?

### 17.1. Sometimes Two Explicit Lines Beat a Mysterious Helper

```ts
const eligible = customers.filter(canReceiveNotice);
const emails = eligible.map((customer) => customer.email);
```

This can be clearer than:

```ts
const emails = selectRecipients(customers, strategy);
```

if `strategy` hides many behaviors and readers cannot tell the default policy. Conversely, if `selectRecipients` is **a stable business rule** reused in many places, that name can be clearer than duplicating filter-and-map steps everywhere.

Readability cannot be judged by **line count** alone.

### 17.2. Do Not Drop Types at API Boundaries

When a generic helper returns `unknown` or `any`, callers must re-check or cast results. This shifts burden from definition to every call site. A helper is truly ergonomic only when **its return type preserves its relationship to input types**.

## 18. Purity Is a Design Constraint, Not a Reason to Build a Framework

Pure functions isolate external dependencies, enable deterministic data tests, and support compositional reasoning. Yet developers can **preserve a pure interface** while using loops and local mutation.

```ts
function uniqueStrings(
  input: ReadonlyArray<string>,
): ReadonlyArray<string> {
  const seen = new Set<string>();
  const output: string[] = [];

  for (const value of input) {
    if (seen.has(value)) continue;

    seen.add(value);
    output.push(value);
  }

  return output;
}
```

`Set` and the output array are local state owned by the function, never mutating `input`. For a stable string array, the output is a deterministic value transformation preserving first-appearance order. You do not need a `StateMonadSetTransformer` just to prove the algorithm is FP.

Conversely, if the function stores `seen` in a module-scoped `Set` across calls, it alters the contract: results now depend on call history.

### 18.1. Put Effect Limits at the Boundaries

A multi-layered design is often clean:

```text
API / UI / Repository (I/O, time, network)
                 │
                 ▼
Convert untrusted data into valid types
                 │
                 ▼
Clearly named pure business functions
                 │
                 ▼
Appropriate helpers, if genuinely needed
                 │
                 ▼
Structured result or error
                 │
                 ▼
Application effect orchestration
```

This is **functional core, imperative shell** thinking. It focuses on **boundaries** rather than forcing all project code to look like combinator chains.

## 19. Evaluation Timing and Practical Optimization Needs

Lazy evaluation can save work when only part of a result is needed; yet do not introduce generators or lazy sequences merely to make an abstraction feel more flexible.

### 19.1. Eager Clarity on Small Datasets

```ts
const firstThreeActive = customers
  .filter((customer) => customer.active)
  .slice(0, 3);
```

`filter` scans the entire array and allocates an intermediate array before `slice` takes three items. For small lists, this code is simple and readable.

If input holds millions of records and users only want the first three matches, write an early-exit loop:

```ts
function takeFirstActive(
  input: ReadonlyArray<Customer>,
  limit: number,
): ReadonlyArray<Customer> {
  if (!Number.isSafeInteger(limit) || limit <= 0) return [];

  const result: Customer[] = [];

  for (const customer of input) {
    if (!customer.active) continue;

    result.push(customer);
    if (result.length === limit) break;
  }

  return result;
}
```

Both produce identical contents when `limit = 3` on normal arrays with pure callbacks, yet perform different amounts of work. Extract `takeFirstActive` only when early exit matters; no need to build a `LazyTransducerEngine` supporting every operator upfront.

### 19.2. Performance Trade-offs Must Preserve Semantics

Optimizing a pipeline can alter:

- Traversal counts and intermediate arrays.
- When callbacks are invoked.
- Side-effect ordering if callbacks are impure.
- Where exceptions occur.
- How many elements are processed before halting.

For terminating pure functions, transformations can fuse safely. With getters, I/O, randomness, or shared mutation, rewriting can alter behavior. **Algebraic laws apply only within the matching observational model.**

## 20. Refactoring Workflow from Concrete to General

A pragmatic refactoring cycle:

### Step 1 — Write a Concrete, Domain-Accurate Function

Name from the actual action and expected output type. Specify empty cases, errors, units, and ordering.

### Step 2 — Move Side Effects to the Boundary

Pass validated data or repositories as parameters. Separate independently testable decision steps.

### Step 3 — Identify Genuine Duplication

Compare **invariants**, types, errors, and reasons to change—not merely syntactic structure.

### Step 4 — Extract the Minimal Helper

Extract shared logic **without adding extra flags** just to keep existing behavior working. If a helper needs many arguments to work right, consider keeping two concrete functions.

### Step 5 — Keep Business Wrappers Outside

Even after extracting a general helper, domain-named functions should remain if their names reveal intent at call sites.

### Step 6 — Test Contract Preservation

Check results, errors, ordering, input immutability, element counts, determinism, and edge cases. Never treat clean compilation alone as proof of a safe refactor.

### Step 7 — Measure Value and Be Willing to Roll Back

If an API grows awkward, demands more casts, or adds a flag per requirement, **dial back the abstraction level**. Abstraction is a reversible choice, not an achievement to defend at all costs.

## 21. What to Test When Moving Logic into Shared Abstractions?

A bug in a general helper affects every caller, requiring **contract tests** and representative examples.

### 21.1. Testing Business Function Behavior

For `calculateInvoice`, test at minimum:

| Case | Expected Outcome |
| --- | --- |
| Two valid sample lines | `ok({ lineCount: 2, quantity: 5, totalVnd: 285000 })` |
| Empty list | `ok({ lineCount: 0, quantity: 0, totalVnd: 0 })` |
| Zero or negative quantity | `err` with `invalid_quantity` and exact line index |
| Negative or non-safe-integer price | `err` with `invalid_price` |
| Product or sum exceeding safe integer | `err` with `amount_overflow` |
| Input readable afterward | Unmutated by the function |

Use content comparison (**deep equality**) for `Result` objects. Two objects with matching fields/values can differ in `Object.is` identity.

### 21.2. Testing `sumBy` as a Bounded Helper

For valid elements, test:

```ts
sumBy([], (n: number) => n); // 0
sumBy([1, 2, 3], (n) => n);  // 6

sumBy(
  [{ score: 2 }, { score: 5 }],
  (item) => item.score,
); // 7
```

Do not write a misleading test like "`sumBy` always returns a safe integer", since the helper **made no such promise**. If that invariant is needed, add the policy to the API before testing it.

### 21.3. Testing Abstraction-Level Laws

For Functor or Monad helpers, laws like identity, composition, left/right identity, and associativity are valuable test anchors. For `sumBy`, you can test batch splitting where numeric conditions allow:

```text
sumBy(A ++ B, f)
    =
sumBy(A, f) + sumBy(B, f)
```

This mathematical equality holds when addition is associative in the chosen domain; with floating-point `number` values it can fail due to rounding, `NaN`, or `Infinity`. Therefore, when writing property-based tests, specify the **input domain** and allowed equivalence tolerance.

Laws are not decorations: they hold meaning only when **upheld by implementation and input preconditions**.

## 22. Decision Table: Extract Now or Wait?

| Question | Signal to Extract | Signal to Keep Concrete |
| --- | --- | --- |
| Reuse demand? | Multiple places genuinely share one contract | Single call site; other variants are speculative |
| Business policy? | Identical and change together | Errors, rounding, security, or ordering differ |
| Call-site clarity? | Helper name communicates shared intent | Must open implementation to understand |
| Data types? | Generics preserve type relationships | Requires `any`, casts, or unwieldy unions |
| Side effects? | Cleanly separated boundary | Callbacks hide I/O, retries, or time |
| Testing? | Shared contract tests apply | Each site needs distinct test rules |
| Performance? | Measurable meaningful gain | Merely "might optimize later" |
| Maintenance cost? | Reduces places needing edits | Adds flags, layers, and dependencies |

This is a reasoning aid, not a mechanical scorecard. For example, a helper solving a tricky security check can be worth extracting even for two callers. A short, safe general utility can pay off immediately if it represents a **natural language-level idiom** readers already know.

## 23. Common Warning Signs

### 23.1. "We Might Need It Later" Is the Only Reason

Future requirements are uncertain; every new configuration layer must be maintained today. Note potential extensibility, yet prioritize one clear, well-tested path that can be extended safely later.

### 23.2. Generic Names Hide Business Rules

`execute`, `handle`, and `process` fail to tell what inputs must satisfy. If callers cannot understand effects from the contract alone, restore business naming.

### 23.3. Generics Erase Type Checking

`any` lets many things compile while forfeiting TypeScript's core benefit. Preserve type relationships if using generics; otherwise, lower the level of generality.

### 23.4. One New Flag Per New Variant

Multiple booleans multiply combined states, breeding nested conditionals and test explosions. Use specialized functions, discriminated unions, or small validated configs instead.

### 23.5. Shared Libraries Holding App-Specific Dependencies

A generic helper knowing about HTTP statuses, UI components, repositories, timezones, logging, and custom policies becomes nearly impossible to reuse. Separate algorithmic cores from orchestration layers.

### 23.6. Law-Breaking Optimizations Without Tests

Fusing `map` stages or reordering callbacks that contain side effects can change call counts. When side effects must stay, specify ordering and test before refactoring.

### 23.7. Trying to Eliminate Every Concrete Expression

`orders.filter(isPaid)` is usually far easier to read than a multi-layer policy engine. Clear, small expressions are not "technical debt" needing immediate abstraction.

## 24. Scenario Exercises

### Exercise 1 — Domain Name or Generic?

An application calculates `eligibleForFreeShipping(totalVnd)` in only one place. A colleague suggests creating `createThresholdPredicate<T>` taking conversion, comparison, and error callbacks. Evaluate:

- What actual variation currently exists?
- Could it be expressed simply with a `thresholdVnd` parameter?
- What causes the generic abstraction to hurt readability?
- When would extracting a threshold helper genuinely make sense?

### Exercise 2 — Find What Is Truly Shared

Three screens sum numbers: one sums quantities, one sums validated VND, and one sums decimal measurements. Identify what can go into `sumBy`, what needs separate validation/rounding, and why one monetary type should not serve as the default for every sum.

### Exercise 3 — Refactor Without Dropping Errors

Write a version of `calculateInvoice` using `reduce` with a `Result` accumulator. Compare with the `for...of` loop in this lesson:

- Which version is easier to read?
- Does an error on the first line stop `reduce` from calling the callback on later elements?
- Are arithmetic invariants preserved?
- Does it mutate the source array or global state?

Hint: `Array.reduce` keeps iterating over the array even when the reducer just forwards `Result.err`. A `for...of` loop can `return` immediately on error, skipping subsequent items.

### Exercise 4 — Errors from Type Casting

`unsafePipe` allowed connecting a number-returning callback to a string-expecting callback. Write a generic `pipe2<A,B,C>` and show how TypeScript rejects mismatched composition.

### Exercise 5 — Should `map(parseInt)` Be Used?

Compare `["10", "10"].map(parseInt)` with `["10", "10"].map(x => parseInt(x, 10))`. Explain why collapsing a wrapper breaks behavior because `map` passes `index`.

### Exercise 6 — One Universal Tool for Validation and Error Messages?

A team wants to turn `parsePositiveInteger` into a helper taking callbacks for UI, HTTP, and logging. Separate it into:

1. Pure parsing function.
2. Domain validation function with error codes.
3. Presentation or effect-orchestration layer.

State the testing benefits of this separation.

### Exercise 7 — Laziness or Early-Exit Loop?

You need the first three active customers from one million records. Compare `filter(...).slice(0,3)` with `takeFirstActive`. Which measurements should you collect before building a lazy streaming framework?

### Exercise 8 — Choosing Error Structures

A customer lookup endpoint can find no record, hit an authorization denial, or suffer a network error. Design a return type using `Option` and `Result`. Why should you avoid simplifying the API by collapsing all cases to `undefined`?

### Exercise 9 — Testing a `groupBy` Abstraction

The team extracts `groupBy<T,K>` using `Map`. Clarify:

- Equality semantics for keys `K`.
- Whether element order within each group is preserved.
- How duplicate keys are handled.
- Whether it returns a mutable `Map` or a data snapshot.
- Whether callbacks with I/O are allowed.

Only after the contract is clear, decide whether the helper fits all callers.

### Exercise 10 — Public API Decision

A `sumBy` helper is currently used in two files. Should it move immediately into a company-wide shared package? List the evidence needed regarding stability, reuse demand, numeric domain limits, type preservation, and versioning responsibility before deciding.

## 25. Self-Assessment Questions

1. Do "general" and "readable" always increase together?
2. Why are two similar-looking code snippets insufficient reason to extract a helper?
3. When is a concrete business function a good abstraction on its own?
4. Should `sumBy` enforce all monetary rules automatically? Why or why not?
5. What type relationship should a good generic preserve between input and output?
6. When is `unknown` appropriate, and when does it discard information needlessly?
7. Why can many boolean flags inflate an API's complexity?
8. How does extracting helpers by syntactic shape differ from extracting by reason to change?
9. Why are `map` and `filter` usually good reusable abstractions?
10. How can hidden side effects inside callbacks break pipeline fusion?
11. When should you pick an early-exit loop over building a lazy abstraction?
12. Why can `Result<Option<A>,E>` express semantics more clearly than `A | undefined`?
13. What must be tested when promoting a concrete function to a shared helper?
14. When should an internal helper not be moved into a shared library?
15. Why can a computation using local variables still expose a pure interface?
16. What are the two most important conditions for keeping the I/O boundary separate from the functional core?
17. Why does Monad associativity not permit reordering business steps?
18. What should you do if an abstraction gains a new parameter every month?
19. When can accepting a few duplicated lines beat a generic structure?
20. What metrics show an abstraction actually improved maintenance rather than merely reducing line count?

## 26. Summary: Just-Enough Design, Evidence-Based Extension

The abstraction selection process can be summarized:

```text
Concrete need, clear types and errors
                 │
                 ▼
Pure business function with meaningful name
                 │
                 ▼
Observed repetition of the contract?
       ┌─────────┴─────────┐
      No                  Yes
       │                   │
       ▼                   ▼
 Keep concrete       Extract narrow helper
                           │
                           ▼
                Do many structures share
                laws and truly need it?
                   ┌───────┴───────┐
                  No              Yes
                   │               │
                   ▼               ▼
              Keep readable   Consider generics,
                 helper       HOFs, or FP libraries
```

**Generality is valuable when it lets genuinely distinct needs share a simpler common contract.** If it forces readers to learn a mini-framework, cast at call sites, or trace layers of configuration to grasp a small rule, the abstraction level has likely exceeded the need.

In Functional Programming, tools such as `map`, `reduce`, `compose`, `Option`, `Result`, Functor, and Monad help us **reason about transformations, ordering, and effects**. They do not replace understanding the business, defining data, and checking preconditions. A sound design can combine **concrete domain functions**, **narrow generic helpers**, **immutable data**, and **encapsulated local mutation**, while side effects are managed at boundaries.

The essential skill is knowing **when to extract, when to keep separate, and when to dial back generality**. Start with code that is readable and correct today; let real variation and tests guide tomorrow's abstractions.
