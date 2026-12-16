# Designing Functional APIs with Clear Names, Types, and Parameter Order

A good API does more than **work correctly**: readers need to anticipate what the function does, what data is allowed in, what the result represents, and which side effects to watch out for. This is especially important in **Functional Programming**, where programs are typically constructed by chaining small transformations via `map`, `filter`, `reduce`, function composition, and contexts such as `Option` or `Result`.

For example, `process(x, y)` and `discountBy(rate)(price)` may perform a similar calculation, yet the second communicates **intent**, **parameter units**, **scope of use**, and **how to specialize the computation**. When functions are used repeatedly in pipelines, decisions about **names, types, and parameter order** directly affect readability, testability, and the risk of misuse.

This lesson in the **Functional Design** chapter focuses on language-level API design: preferring pure functions, immutable data, types signatures that express contracts, higher-order functions where genuinely helpful, typed error handling, and isolating side effects. Examples use **TypeScript**, though the principles apply across many functional and multi-paradigm languages.

## Learning Objectives

After this lesson, you will be able to:

1. Name functions after **observable behavior**, distinguishing calculations, checks, lookups, transformations, and effects.
2. Design type signatures expressing **input domains, outputs, missing-data cases, and expected errors**.
3. Choose parameter ordering suited for **direct calls, partial application, currying, and pipelines**, without mechanically forcing one rule on every API.
4. Distinguish stable parameters (*configuration*) from varying data (*data*) and weigh `data-first` vs. `data-last`.
5. Separate **functional core** and **imperative shell**, keeping side effects and external dependencies explicit.
6. Evaluate an API through usage examples, basic laws, extensibility, and practical trade-offs.

## 1. An API Signature Is a Contract Between Author and Caller

Compare two styles:

```ts
function process(a: number, b: number): number {
  return a - a * b;
}
```

and:

```ts
function applyDiscount(
  originalPrice: number,
  discountRate: number
): number {
  return originalPrice * (1 - discountRate);
}
```

In the first form, it is hard to tell what `a` and `b` represent, which units are valid, or whether their order matters. The second is better: names and parameters express intent. Still, open questions remain:

- Is a 20% `discountRate` passed as `0.2` or `20`?
- How are negative numbers, values over `1`, or `NaN` handled?
- Can prices use floating-point numbers, or do they need the smallest currency unit?
- How are results rounded?
- May the function mutate an external price object?

**A clear API has three contract layers**:

| Layer | Question | How It Is Expressed |
|---|---|---|
| **Name** | What does the function intend to do? | Domain-meaningful name with consistent verbs |
| **Types** | What shape do valid inputs and outputs have? | Domain types, unions, generics, readonly |
| **Semantics** | What are preconditions, errors, order, and side effects? | Clear conventions, boundary checks, laws, examples, and tests |

No type signature alone proves a program's full meaning. TypeScript can verify argument count and types at compile time, yet **cannot automatically check that a rate lies in `[0,1]`** or whether a function secretly logs. Name, types, and implementation must stay aligned.

### 1.1. Design APIs from the Call Site

Instead of looking only inside the function body, sketch a few call sites:

```ts
const discounted = applyDiscount(1000, 0.2);
const highlighted = products.filter(isAvailable);
const names = users.map(toDisplayName);
```

Then read the calls aloud as meaningful sentences:

- "Apply a 20% discount to price 1000."
- "Filter products that are available."
- "Map users to display names."

If a reader has to open the definition just to understand **what a parameter is**, that is a signal to improve names, types, or parameter structure.

## 2. Name Functions After Behavior, Avoid Generic Verbs

### 2.1. Verbs Should Convey Behavior Kind

| Intent | Suggested Names | Confusing Names |
|---|---|---|
| Compute a new value | `calculateTotal`, `computeTax` | `handle`, `process` |
| Convert representation | `formatAmount`, `normalizeEmail` | `fix`, `updateData` |
| Check a condition | `isEligible`, `hasPermission` | `check`, `permission` |
| Look up an optional value | `findUserById` | `getUser` when missing behavior is unclear |
| Parse fallible input | `parsePositiveInt` | `convert` when failure is unclear |
| Build data value | `createOrder`, `buildSummary` | `doOrder` |
| Perform I/O or mutate environment | `saveOrder`, `sendEmail` | `makeOrder` when it actually persists data |

Verbs like `get`, `read`, `fetch`, and `find` carry different expectations across projects. For instance, `fetch` often suggests I/O or network calls, while `find` suggests absence is normal. There is no universal dictionary, yet **consistent conventions within an API** reduce ambiguity.

### 2.2. Predicate Names Are True/False Questions

```ts
type Product = Readonly<{
  name: string;
  stock: number;
}>;

const isAvailable = (product: Product): boolean =>
  product.stock > 0;

const products: readonly Product[] = [
  { name: "A", stock: 0 },
  { name: "B", stock: 3 }
];

const available = products.filter(isAvailable);
// Contains only product B.
```

`isAvailable` clearly indicates a **boolean predicate**, reading naturally in `filter(isAvailable)`. Avoid naming a boolean-returning function `available` if that name would normally be read as a value or list.

### 2.3. Do Not Promise More Than the Function Guarantees

The name `validateOrder` easily implies "guarantees the entire order is valid", when the function might check only one condition. When checking one rule, names like `hasValidQuantity` or `isShippingAddressPresent` are more accurate.

A function named `sortUsers` may leave callers wondering whether it **returns a new array or mutates the original**. If an environment mixes in-place and immutable styles, use an explicit convention:

```ts
function sortNamesCopy(names: readonly string[]): string[] {
  return [...names].sort((a, b) => a.localeCompare(b));
}
```

Though longer, `sortNamesCopy` makes copying explicit. If a library guarantees every function returns new values, shorter names work when immutability is stated as a **shared contract**.

## 3. Types Are Design Tools, Not Just Compiler Checks

### 3.1. Distinguish Concepts Sharing the Same Technical Representation

`number` can represent age, percentage, money, score, or duration. When values share a type yet **must not be swapped**, signatures should express the distinction clearly.

Simple example:

```ts
type Discount = Readonly<{
  rate: number; // Rate in 0..1 after validation.
}>;

type Price = Readonly<{
  cents: number; // Smallest currency unit, non-negative integer.
}>;

function applyDiscountToPrice(
  price: Price,
  discount: Discount
): Price {
  return {
    cents: Math.round(price.cents * (1 - discount.rate))
  };
}
```

Right in the signature it is clear `Price` and `Discount` **are not the same parameter kind**. Still, `Price` and `Discount` objects could be constructed invalidly without input checks. The function assumes **already valid** data and rounds to the smallest currency unit. Production applications must check safe integer limits, valid rates, and business rounding rules.

### 3.2. Put Boundary Validation in Typed Constructors

When data comes from outside, a constructor API can return `Result` instead of throwing exceptions for expected failures:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function ok<A>(value: A): Result<A, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

type PriceError =
  | "NEGATIVE_PRICE"
  | "UNSAFE_AMOUNT";

function makePrice(cents: number): Result<Price, PriceError> {
  if (!Number.isSafeInteger(cents)) {
    return err("UNSAFE_AMOUNT");
  }
  if (cents < 0) {
    return err("NEGATIVE_PRICE");
  }
  return ok({ cents });
}

type DiscountError = "INVALID_DISCOUNT";

function makeDiscount(rate: number): Result<Discount, DiscountError> {
  if (!Number.isFinite(rate) || rate < 0 || rate > 1) {
    return err("INVALID_DISCOUNT");
  }
  return ok({ rate });
}
```

Instead of `applyDiscountToPrice(1000, 20)` with two ambiguous numbers, the API encourages:

```ts
const maybePrice = makePrice(1000);
const maybeDiscount = makeDiscount(0.2);

if (maybePrice.ok && maybeDiscount.ok) {
  const finalPrice = applyDiscountToPrice(
    maybePrice.value,
    maybeDiscount.value
  );
  // finalPrice.cents === 800
}
```

**Precision note:** this is a teaching model using `number` with integers in the smallest unit. Multiplying by a rate still uses floating-point math and rounding; financial applications must select more exact arithmetic, tax, and rounding policies per requirements. Also, `Readonly` does not freeze objects at runtime.

### 3.3. Avoid Turning Everything into `string` or `boolean`

An API with several uninformative booleans:

```ts
function renderReport(
  text: string,
  compact: boolean,
  includeTitle: boolean
): string {
  return (includeTitle ? "Report: " : "") +
    (compact ? text.trim() : text);
}

renderReport("  Revenue  ", true, false);
// What do true and false mean when reading only the call site?
```

Put intent into field names:

```ts
type ReportOptions = Readonly<{
  layout: "compact" | "normal";
  includeTitle: boolean;
}>;

function renderReportWithOptions(
  text: string,
  options: ReportOptions
): string {
  const body = options.layout === "compact" ? text.trim() : text;
  return (options.includeTitle ? "Report: " : "") + body;
}

renderReportWithOptions("  Revenue  ", {
  layout: "compact",
  includeTitle: false
});
```

As argument counts grow or independent options appear, **named-field options objects** are usually clearer than three or four positional values. Yet for short math functions like `add(a, b)`, wrapping every argument into an object would be unnecessarily verbose.

## 4. Choosing Parameter Order: `data-first` vs. `data-last`

A key design decision in functional APIs is **putting data before or after control parameters**.

### 4.1. `Data-first`: Convenient for Direct Calls

```ts
function filterByMinScore(
  scores: readonly number[],
  minimum: number
): number[] {
  return scores.filter(score => score >= minimum);
}

const passed = filterByMinScore([40, 60, 90], 60);
// [60, 90]
```

Advantages of **data-first**:

- Easy to recognize **the subject being processed** right in the first argument.
- Natural alongside many data-oriented APIs and object methods like `array.map(f)`.
- Convenient for standalone calls where data is already at hand.

Drawback: to reuse "filter by minimum score 60" as a unary function, you need a wrapper or partial application helper.

### 4.2. `Data-last`: Convenient for Creating Specialized Functions

```ts
function filterAtLeast(minimum: number) {
  return (scores: readonly number[]): number[] =>
    scores.filter(score => score >= minimum);
}

const passed60 = filterAtLeast(60);

const a = passed60([40, 60, 90]); // [60, 90]
const b = passed60([70, 30, 80]); // [70, 80]
```

Here `minimum` is **stable configuration**, while `scores` is **per-call varying data**. Ordering `configuration → data` makes creating `passed60` easy via **partial application**: fixing some arguments to get a reusable function.

This is not a mandatory rule of Functional Programming. What matters is **how the API is actually used**. If a function is used mostly in pipelines and configuration is fixed ahead of time, data-last helps. If called mostly directly with data at hand, data-first can be clearer.

### 4.3. Comparing the Two Options

| Criterion | Data-first | Data-last |
|---|---|---|
| Standalone calls | `filter(data, predicate)` | `filter(predicate)(data)` |
| Reusing configuration | Needs wrapper or partial helper | Natural when returning a function |
| Standard JS API alignment | Close to methods like `array.filter` | Needs custom utility functions |
| Reading data pipelines | May require wrapping lambdas | Easy to pass unary functions into `pipe` |
| Risks | Verbose when fixing config repeatedly | Extra parentheses; higher-order functions can be harder to read |

**Practical recommendation:** pick a consistent convention within an API group, document it clearly, and avoid mixing styles arbitrarily if users struggle to tell them apart.

## 5. Currying and Partial Application Are Not Always the Same

**Currying** turns a multi-parameter function into a chain of single-parameter functions:

\[
f:(A,B)\rightarrow C
\quad\Rightarrow\quad
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

Example:

```ts
const multiply = (a: number, b: number): number => a * b;

const multiplyCurried = (a: number) =>
  (b: number): number => a * b;

const triple = multiplyCurried(3);

triple(5);               // 15
multiplyCurried(3)(5);   // 15
multiply(3, 5);          // 15
```

**Partial application** means fixing some parameters to produce a new function. Currying makes partial application natural, yet you can fix arguments with a closure without currying the whole function:

```ts
const tripleDirect = (value: number): number =>
  multiply(3, value);
```

Do not curry every API just to "look functional". If calls routinely pass all arguments at once, a direct multi-parameter function can be easier to read. If a function is repeatedly specialized by configuration parameters, currying or higher-order functions are useful.

### 5.1. Parameter Order Shapes the Resulting Function Name

```ts
const divideBy = (denominator: number) =>
  (numerator: number): number =>
    numerator / denominator;

const half = divideBy(2);

half(10); // 5
```

The name `divideBy` clarifies that the first parameter is the **denominator**, avoiding ambiguity with a generic `divide(a)(b)` that might mean `a/b` or `b/a`. For **non-commutative** operations like subtraction and division, explicit names and order are essential.

If the denominator is zero, this example yields JavaScript arithmetic results (`Infinity` or `NaN` respectively). A strict business API should validate and return a typed error rather than silently accepting special values.

## 6. Designing Functions for Pipelines: One Responsibility Per Step

A clear pipeline is often a chain of **unary functions** where one step's output matches the next step's input:

\[
A \xrightarrow{f} B \xrightarrow{g} C.
\]

You can write it directly:

```ts
const normalizeName = (name: string): string =>
  name.trim().toLowerCase();

const hasText = (name: string): boolean =>
  name.length > 0;

const inputName = "  LAN  ";

const normalized = normalizeName(inputName);
const valid = hasText(normalized);
// normalized === "lan"; valid === true
```

For two steps, nested calls or intermediate variables suffice:

```ts
const validAgain = hasText(normalizeName(inputName));
```

For longer pipelines, a `pipe` helper supporting a sequence of functions can improve readability. Minimal example with **three explicitly typed steps**:

```ts
function pipe3<A, B, C, D>(
  input: A,
  first: (value: A) => B,
  second: (value: B) => C,
  third: (value: C) => D
): D {
  return third(second(first(input)));
}

const result = pipe3(
  "  Lan  ",
  (s: string) => s.trim(),
  (s: string) => s.toLowerCase(),
  (s: string) => s.length
);

// result === 3
```

`pipe3` illustrates how **each prior step's output type must align with the next step's input type**. Production libraries may provide `pipe` with many overloads or different syntax, yet per-step type alignment remains key.

### 6.1. Avoid Point-Free Style That Obscures Business Meaning

*Point-free style* composes functions without naming the final argument directly:

```ts
const isNonEmpty = (value: string): boolean =>
  value.length > 0;

const normalize = (value: string): string =>
  value.trim();

const isMeaningful = (value: string): boolean =>
  isNonEmpty(normalize(value));
```

We could write this with general composition combinators, yet the name `isMeaningful` and short body are already clear. Never sacrifice variable names or business context solely to avoid writing a lambda.

## 7. Designing `map`, `filter`, and `reduce` Without Surprises

### 7.1. Functions Passed to `map` Should Name the Output

```ts
type User = Readonly<{
  firstName: string;
  lastName: string;
}>;

function toDisplayName(user: User): string {
  return [user.firstName, user.lastName]
    .map(part => part.trim())
    .filter(part => part.length > 0)
    .join(" ");
}

const users: readonly User[] = [
  { firstName: "Lan", lastName: "Nguyễn" },
  { firstName: "An", lastName: "Trần" }
];

const displayNames = users.map(toDisplayName);
// ["Lan Nguyễn", "An Trần"]
```

The name `toDisplayName` signals converting **User → string**. Naming it `handleUser` might mislead readers into thinking it persists data or performs another action.

### 7.2. Predicates Should Be Reusable

```ts
function hasLastName(user: User): boolean {
  return user.lastName.trim().length > 0;
}

const validUsers = users.filter(hasLastName);
```

A pure predicate can be reused in `filter`, tests, or pre-creation checks. `hasLastName` should not log, mutate objects, or throw over a property already guaranteed by types.

### 7.3. `reduce` Should Make Accumulator and Units Clear

```ts
type LineItem = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function lineTotalCents(item: LineItem): number {
  return item.unitPriceCents * item.quantity;
}

function sumLineTotalsCents(items: readonly LineItem[]): number {
  return items
    .map(lineTotalCents)
    .reduce((sum, cents) => sum + cents, 0);
}
```

`sumLineTotalsCents` clearly states **units** and **aggregation rule**; the initial value `0` is the additive identity. This example assumes prices and quantities are valid non-negative integers not overflowing safe integer bounds. A production API should enforce these constraints at the boundary.

For non-associative reductions (or floating-point math), changing grouping in `reduce` can alter results. An API can state explicitly whether order matters and whether parallel execution is allowed.

## 8. Optional Parameters, Configuration, and Default Values

An ergonomic API should not force callers to repeat identical default choices:

```ts
type NormalizeOptions = Readonly<{
  trim: boolean;
  lowercase: boolean;
}>;

const defaultNormalizeOptions: NormalizeOptions = {
  trim: true,
  lowercase: false
};

function normalizeLabel(
  input: string,
  options: NormalizeOptions = defaultNormalizeOptions
): string {
  const trimmed = options.trim ? input.trim() : input;
  return options.lowercase ? trimmed.toLowerCase() : trimmed;
}

normalizeLabel("  Hello  "); // "Hello"
normalizeLabel("  Hello  ", {
  trim: true,
  lowercase: true
}); // "hello"
```

Here a named-field options object avoids ambiguous boolean pairs. Defaults are centralized in one place, though **not every configuration option should have a default**. If omitting configuration could cause wrong business decisions, requiring callers to pass it explicitly is safer.

### 8.1. Stable Configuration and Varying Data

If many labels must be normalized under the same policy, offer a **factory** API:

```ts
function createNormalizer(options: NormalizeOptions) {
  return (input: string): string =>
    normalizeLabel(input, options);
}

const normalizeForSearch = createNormalizer({
  trim: true,
  lowercase: true
});

const searchKeys = ["  Lan ", "AN "].map(normalizeForSearch);
// ["lan", "an"]
```

This captures a **stable policy** in a closure. Unlike a mutable global variable, each created function carries an explicitly supplied configuration. Still, `Readonly` does not freeze configuration objects at runtime; if the external reference is mutated, behavior can change. When strict guarantees are required, copy configuration data or use appropriate immutability mechanisms.

## 9. Return Types for Errors and Missing Values

An API should not use the same return type for distinct situations callers need to differentiate.

### 9.1. `Option` for Normal "Not Found" Cases

```ts
type Option<A> =
  | Readonly<{ kind: "some"; value: A }>
  | Readonly<{ kind: "none" }>;

function findUserByName(
  users: readonly User[],
  firstName: string
): Option<User> {
  const found = users.find(user => user.firstName === firstName);
  return found === undefined
    ? { kind: "none" }
    : { kind: "some", value: found };
}
```

Here "no matching user" is a **valid expected case**. The signature `Option<User>` compels callers to handle both `some` and `none`.

### 9.2. `Result` for Invalid Data with Reasons

```ts
type ParseError = Readonly<{
  kind: "invalid_integer";
  input: string;
}>;

function parseNonNegativeInt(
  input: string
): Result<number, ParseError> {
  if (input.trim() === "") {
    return err({ kind: "invalid_integer", input });
  }

  const value = Number(input);
  if (!Number.isSafeInteger(value) || value < 0) {
    return err({ kind: "invalid_integer", input });
  }

  return ok(value);
}
```

`parseNonNegativeInt` clearly communicates that it accepts a string and **can fail**. Never name it `toNumber` and silently fall back to `0` on invalid input, as that hides a business policy.

### 9.3. Side Effects and Asynchrony Should Appear in Contracts

If a function reads from a network, users need to know it is asynchronous and can fail. Example API:

```ts
type LoadError =
  | Readonly<{ kind: "network" }>
  | Readonly<{ kind: "not_found" }>;

type UserRepository = Readonly<{
  findById(
    id: string,
    signal: AbortSignal
  ): Promise<Result<User, LoadError>>;
}>;
```

Here `Promise` represents a deferred outcome, `Result` represents success/failure branches, and `AbortSignal` represents cancellation capability. The signature **does not guarantee** every operation cancels immediately; implementations must honor the specific data source's contract.

**Never hide I/O inside functions named `normalizeUser` or `calculateTotal`.** Errors and side effects should stay separate from pure calculations for observability, testability, and reuse.

## 10. Explicit Dependency Injection Instead of Hidden Environment Reads

A hard-to-test design:

```ts
// Counter-example: function depends on global environment.
function createGreetingHidden(name: string): string {
  return name + " - " + new Date().toISOString();
}
```

The function takes `name` yet also depends on **the current time**. Two calls with the same name at different times yield different results. To bring the dependency into the contract, pass time as data:

```ts
function createGreeting(
  name: string,
  timestamp: string
): string {
  return name.trim() + " - " + timestamp;
}

const timestamp = "2026-01-01T00:00:00.000Z";
const message = createGreeting("Lan", timestamp);
```

At the I/O boundary, another function reads the clock and calls `createGreeting`. The calculation part becomes easy to test without mocking the global runtime environment.

### 10.1. Inject Data Readers Instead of Hard-Coding `fetch`

A business function accepting a repository explicitly:

```ts
async function displayUserName(
  repository: UserRepository,
  userId: string,
  signal: AbortSignal
): Promise<Result<string, LoadError>> {
  const result = await repository.findById(userId, signal);

  return result.ok
    ? ok(toDisplayName(result.value))
    : result;
}
```

`repository` is a **dependency needed for side effects**, `userId` is query data, and `signal` controls task lifecycle. When repeatedly calling with the same repository, you can specialize a function:

```ts
function createDisplayUserName(repository: UserRepository) {
  return (userId: string, signal: AbortSignal) =>
    displayUserName(repository, userId, signal);
}
```

This avoids repeating dependency arguments everywhere, without hiding dependencies so much that callers forget the function performs I/O. Naming, return types, and documentation must still reflect asynchronous work.

## 11. Step-by-Step API Redesign Case Study

Suppose we need to calculate a cart's total after discount. An initial design:

```ts
function calc(
  items: { p: number; q: number }[],
  x: number,
  y: boolean
): number {
  const total = items.reduce((s, item) => s + item.p * item.q, 0);
  return y ? total * (1 - x) : total;
}
```

This snippet has several issues:

- Names `calc`, `p`, `q`, `x`, and `y` do not describe the domain.
- `y` is an ambiguous boolean, hard to read at call sites.
- `x` could be a `0..1` rate or `0..100` percentage.
- The signature accepts a mutable array even though it only reads.
- Monetary units and rounding responsibility are unclear.

### 11.1. Step 1 — Name Data and Policy

```ts
type CartLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type CheckoutPolicy = Readonly<{
  discountRate: number;
  applyDiscount: boolean;
}>;
```

Although clearer, using the boolean `applyDiscount` permits an inconsistent state: "no discount, yet carrying a non-zero rate". If the logic has strictly two cases—**no discount** or **rate-based discount**—a tagged union expresses it more tightly.

### 11.2. Step 2 — Use Union Types for Business Choices

```ts
type DiscountPolicy =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "rate"; rate: number }>;

function applyDiscountPolicy(
  subtotalCents: number,
  policy: DiscountPolicy
): number {
  switch (policy.kind) {
    case "none":
      return subtotalCents;
    case "rate":
      return Math.round(subtotalCents * (1 - policy.rate));
  }
}
```

The union forces callers to pick one case. When `none`, no stray `rate` field causes confusion.

### 11.3. Step 3 — Break into Small Pure Functions

```ts
function calculateLineTotalCents(line: CartLine): number {
  return line.unitPriceCents * line.quantity;
}

function calculateSubtotalCents(
  lines: readonly CartLine[]
): number {
  return lines
    .map(calculateLineTotalCents)
    .reduce((sum, value) => sum + value, 0);
}

function calculateCheckoutTotalCents(
  lines: readonly CartLine[],
  policy: DiscountPolicy
): number {
  const subtotal = calculateSubtotalCents(lines);
  return applyDiscountPolicy(subtotal, policy);
}

const cart: readonly CartLine[] = [
  { unitPriceCents: 2000, quantity: 2 },
  { unitPriceCents: 1000, quantity: 1 }
];

const totalCents = calculateCheckoutTotalCents(cart, {
  kind: "rate",
  rate: 0.1
});
// Subtotal = 5000; discounted total = 4500.
```

In this example, the functions **only take data and return data**. They do not read clocks, make network requests, or mutate the external cart. Saving invoices, recording payments, or sending emails should occur in an **I/O orchestration layer** with its own contracts.

**Boundary conditions:** these functions assume data is already validated: `unitPriceCents` and `quantity` are valid non-negative integers, `rate` lies in `0..1`, and calculations do not exceed safe integer bounds. In real systems, build `Result`-returning constructors/validators, explicit rounding policies, and currency rules before computing. Purity alone does not guarantee domain validity.

### 11.4. Step 4 — Choose the API for Multiple Call Sites

If most call sites have **both cart and policy ready**, data-first `calculateCheckoutTotalCents(lines, policy)` is straightforward.

If the application frequently applies **one fixed policy** across many carts, add a helper:

```ts
function checkoutWith(policy: DiscountPolicy) {
  return (lines: readonly CartLine[]): number =>
    calculateCheckoutTotalCents(lines, policy);
}

const tenPercentOff = checkoutWith({
  kind: "rate",
  rate: 0.1
});

const totals = [
  [{ unitPriceCents: 1000, quantity: 1 }],
  [{ unitPriceCents: 2000, quantity: 1 }]
].map(tenPercentOff);

// totals = [900, 1800]
```

The two APIs **are not mutually exclusive**. A library can expose a clear base function alongside a specialization helper, provided names and roles do not confuse callers.

## 12. Names, Types, and Parameter Order Affect API Evolution

Good API design accounts for future change:

**Adding configuration options.** If today there are two formatting choices, tomorrow there may be five. A named-field `options` object scales more cleanly than a string of booleans. Still, changing defaults can also change behavior for existing callers, requiring versioning or compatibility policies.

**Adding error variants.** If a function returns `Result<A, E>`, adding a new error code forces callers doing exhaustive matching to update handling. That can be a breaking contract change, not merely an implementation detail.

**Changing parameter order.** With two `number` parameters, TypeScript **cannot catch** callers swapping `rate` and `price`. Therefore, order and naming decisions should be made early, consistently, and verified with call-site examples.

**Turning a pure function into I/O.** Changing `A → B` to `A → Promise<B>` is a major shift for downstream pipelines. Never sneak I/O into the body while keeping a name that sounds like pure data transformation.

### 12.1. Contract Testing Principles

| Contract Aspect | Useful Testing Approach |
|---|---|
| Names and order | Write realistic call-site examples; test parameter swaps |
| Domain types | Test boundary values and reject invalid inputs |
| Pure functions | Same input yields same output; parameters unmutated |
| Immutability | Inputs remain unchanged after function calls |
| Missing/error cases | Every `Option`/`Result` branch has test coverage |
| Higher-order functions | Specialized functions behave correctly across datasets |
| Pipelines | Adjacent step types align and transform order is clear |
| I/O and cancellation | Fake repositories, expected errors, abort signals, and cleanup |

For APIs obeying algebraic laws, **property-based testing** can test generated datasets. For example, an idempotent `normalize` should satisfy `normalize(normalize(x)) = normalize(x)`; yet never assume that law applies automatically to every function named "normalize".

## 13. Short Pre-Release API Checklist

Before publishing a function to a shared library or wide internal use, review these questions:

1. Does the **name** describe actual observable behavior? Does it avoid vague verbs like `process`, `handle`, `doSomething`?
2. Do **parameters** have names and types conveying units, roles, and constraints? Are there multiple booleans or numbers easily transposed?
3. Does **parameter order** match primary usage? Is partial application needed for specializing configuration?
4. Does the **return type** make missing data, business errors, and asynchronous I/O explicit?
5. Are **side effects** stated in the contract? Does any function named like a pure transform secretly read or mutate the environment?
6. Is **immutability** honored behaviorally, not merely via `readonly` in the type system?
7. Is **composition** readable? Are `data-first`/`data-last` conventions consistent without unnecessary abstraction?
8. Is **future evolution** considered? Are defaults, error variants, and rounding rules documented clearly?

No API is perfect for every project. The goal is reducing **comprehension cost and misuse cost**, while maintaining clear boundaries between domain data, transformations, and side effects.

## 14. Self-Check Exercises

**Question 1.** Why is `process(a: number, b: number): number` an unclear signature? Propose better function and parameter names for calculating a discounted price.

**Question 2.** Compare `filterByMinimum(values, minimum)` and `filterAtLeast(minimum)(values)`. Which fits better when repeatedly creating a filter for minimum `60`? Why?

**Question 3.** Distinguish **currying** and **partial application**. Show how to build a doubling function without currying a two-argument multiply function.

**Question 4.** Why is `renderReport("text", true, false)` hard to read? Propose a better representation when there are multiple independent options.

**Question 5.** A `findUserById` function may not find a user, which is a normal occurrence. Should it return `User`, `Option<User>`, or throw an exception? Explain per business contract.

**Question 6.** A `loadUser(id)` function calls the network and can fail. Which signature clarifies asynchronous side effects better: `User`, `Promise<User>`, or `Promise<Result<User, LoadError>>`? What does the choice depend on?

**Question 7.** Consider `items.sort(compare)` in JavaScript. Why be careful if the function is advertised as an immutable transformation? State a way to preserve the input array.

**Question 8.** In the shopping cart example, why is a `DiscountPolicy` union with `none` and `rate` variants clearer than `(rate, applyDiscount: boolean)`?

**Question 9.** A `normalize` function reads `Date.now()` to attach a timestamp to its output. Is it still a pure function? How should the signature change so formatting can be tested purely?

<details>
<summary>Suggested Answers</summary>

1. Because the name and parameters do not state intent, units, or order. For example, `applyDiscount(originalPrice, discountRate)`, or even better using validated `Price` and `Discount` types.
2. `filterAtLeast(60)` lets you create a reusable `passed60` function. That is a **data-last** design convenient for partial application.
3. Currying converts a multi-argument function into a chain of unary functions. Partial application fixes some arguments to produce a new function. You can write `const double = (x: number) => multiply(2, x)` using ordinary `multiply(a,b)`.
4. Positional booleans reveal no meaning at the call site. Use a named-field options object such as `{ layout: "compact", includeTitle: false }`.
5. `Option<User>` is clearer when absence is normal. If absence is a business violation requiring a specific reason, `Result<User, NotFoundError>` may fit better.
6. `Promise<Result<User,LoadError>>` explicitly shows both deferred timing and expected errors. `Promise<User>` can still be valid if the project standardizes on Promise rejections and callers handle exceptions consistently; consistency of contract is what matters.
7. `Array.prototype.sort` **mutates the array in place**. Use `[...items].sort(compare)`, or a copy-returning method if the runtime supports it, instead of mutating the input.
8. A union eliminates contradictory states like "no discount yet still holds a rate", compelling callers to choose one explicit business policy.
9. No, because identical inputs can yield different results over time. Read the clock in the I/O layer and pass `timestamp` as a parameter to the pure formatting function.

</details>

## Key Takeaways

- **Function names** should reflect observable behavior; avoid generic verbs and distinguish calculations, checks, lookups, and I/O.
- **Types** should distinguish business concepts, missing values, and expected errors; TypeScript does not automatically enforce all runtime invariants.
- **Parameter order** is an API ergonomics decision: `data-first` suits direct calls, `data-last` suits fixing config to create unary functions for pipelines.
- **Currying and partial application** are tools, not goals; apply them only when they make code easier to use and understand.
- **Pure functions, immutable data, and explicit I/O boundaries** make APIs easier to compose, test, and evolve.
- API design should be evaluated from **call sites, edge cases, and misuse potential**, not just the implementation body.
