# Explicit Inputs, Return Values, and External Dependencies

When looking at a program through the lens of **Functional Programming**, the most important question about a function is: **"To know the result of this function, what data do I need to know?"** A function is easy to reason about when the data that determines its result is expressed through its **inputs**, and the computed outcome is expressed through its **return value**. Conversely, if a function silently reads the system clock, global variables, mutable configuration, or a database, looking at its parameter list alone is not enough to understand its behavior.

This lesson belongs to the *Functions and Expressions* section and focuses on how to identify and design a function's input/output contract. From there, we connect to functional programming principles such as **pure functions**, **immutable data**, **function composition**, and managing **side effects** when interacting with the outside environment.

After this lesson, you should be able to:

- Distinguish explicit parameters from hidden dependencies and identify the impact of each.
- Design functions so that business outcomes are returned directly rather than hidden in mutable state.
- Move values obtained from clocks, configuration, sessions, or external services to appropriate boundaries.
- Explain why "passing a dependency into a function" is **not enough** to assert that the function is pure.
- Choose return types that clearly express success, missing data, and invalid data cases.

## 1. Viewing a Function as a Contract Between Inputs and Outputs

At an abstract level, a function transforms a value from domain `A` into a value in domain `B`:

\[
f : A \rightarrow B
\]

For instance, a function calculating the amount due after a discount may take two integers representing cents:

~~~ts
function amountAfterDiscount(
  subtotalCents: number,
  discountCents: number
): number {
  return subtotalCents - discountCents;
}

amountAfterDiscount(12_000, 2_500); // 9500
~~~

The function's contract consists of more than the `number → number` types. It also includes the **meaning and constraints** of each value:

- `subtotalCents` is the initial subtotal in cents, a non-negative integer.
- `discountCents` is the discount amount, an integer from `0` to `subtotalCents`.
- The return value is also in cents and is non-negative when the inputs satisfy the conditions above.

TypeScript checks the `number` type but does not automatically enforce those business constraints. Input validation is needed at an appropriate place if the data comes from outside or is not yet guaranteed valid.

A function with multiple parameters can also be viewed as taking a single structured value. This representation is especially useful when each parameter carries a distinct meaning:

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  discountCents: number;
}>;

function calculateNetCents(input: DiscountInput): number {
  return input.subtotalCents - input.discountCents;
}

calculateNetCents({
  subtotalCents: 12_000,
  discountCents: 2_500,
}); // 9500
~~~

An input object makes field names visible right at the call site. This helps when a function takes several values of the same `number` type, since passing arguments in the wrong order may not trigger a compiler error.

**Key takeaway:** a good function signature helps readers recognize *what data is required* and *what the result means*. There is no need to force every function to have only one parameter; choose the parameter form that accurately reflects the contract.

## 2. What Are External Dependencies?

A **dependency** is any piece of information or capability a function needs in order to compute its result or complete its work. A dependency can be passed via parameters, or it can be hidden inside the function body or another function it calls.

The following example does not depend solely on `subtotalCents`:

~~~ts
let activeTaxRateBps = 800; // 800 basis points = 8%

function totalWithCurrentTax(subtotalCents: number): number {
  const taxCents = Math.round(
    (subtotalCents * activeTaxRateBps) / 10_000
  );
  return subtotalCents + taxCents;
}

totalWithCurrentTax(25_000); // 27000 when activeTaxRateBps = 800

activeTaxRateBps = 1_000;
totalWithCurrentTax(25_000); // 27500 with the same argument
~~~

The parameter list has only one value, yet the result also depends on the variable `activeTaxRateBps`. Two calls with the same argument can yield two different results. That is a **hidden dependency** on mutable state.

| Dependency Source | Common Examples | Consequence When Hidden Inside a Function |
| --- | --- | --- |
| Shared state | Global variables, `this` fields, mutable caches | Results depend on previous calls |
| Time | `Date.now()`, default time zone | Tests depend on when they run |
| Randomness | `Math.random()`, transaction ID generators | Results cannot be reproduced from inputs alone |
| Configuration | Environment variables, feature flags, tax rates | Same arguments may follow different rules |
| External data | HTTP, database, files, shared memory | May lag, fail, or change data between calls |
| Runtime environment | Locale, time zone, library or runtime version | Formatting or interpretation of results changes |

A dependency is not automatically "bad." Applications must read information and interact with the real world. The design question is **where readers can see that dependency, how it is controlled, and what the function guarantees**.

### Indirect Dependencies Are Still Dependencies

Suppose `calculate` only calls `loadPreferences`, but `loadPreferences` reads local storage. `calculate` still depends on local storage even though it contains no direct call. When evaluating a function's purity or reproducibility, you must inspect **all functions called**, not just the first few lines.

Conversely, using local constant variables or calling other pure functions does not make a function impure. The difference lies in observable behavior and the mutability of the information used.

## 3. Turning Hidden Dependencies into Explicit Inputs

In the tax example, we can pass the **tax rate value itself** into the function:

~~~ts
type TaxPolicy = Readonly<{
  rateBps: number; // 10000 basis points = 100%
}>;

function addTaxCents(
  subtotalCents: number,
  policy: TaxPolicy
): number {
  const taxCents = Math.round(
    (subtotalCents * policy.rateBps) / 10_000
  );
  return subtotalCents + taxCents;
}

const policyAtCheckout: TaxPolicy = { rateBps: 800 };

console.assert(addTaxCents(25_000, policyAtCheckout) === 27_000);
console.assert(addTaxCents(25_000, { rateBps: 1_000 }) === 27_500);
~~~

When `subtotalCents` and `policy.rateBps` are valid, stable values, `addTaxCents` can be understood and tested purely through its inputs. The rounding policy is also expressed in code via `Math.round`. In a real system, the rounding policy, tax calculation rules, negative amounts, safe integer bounds, and valid tax rates must be defined according to business requirements.

If the tax rate comes from service configuration, read the configuration **before** calling the computation function:

~~~ts
// Application boundary: read a dependency from the environment.
const configuredRateBps = Number(process.env.TAX_RATE_BPS);

// Only pass into logic after validating the value.
if (!Number.isSafeInteger(configuredRateBps) ||
    configuredRateBps < 0) {
  throw new Error("Invalid TAX_RATE_BPS");
}

const finalCents = addTaxCents(25_000, {
  rateBps: configuredRateBps,
});
~~~

The `process.env` snippet illustrates a Node.js environment; in a browser, configuration may come from another source. Note: `Number("")` evaluates to `0`, so if a configuration value is required, also check whether the raw value is empty. Such validation belongs to the configuration-reading step, before constructing `TaxPolicy`.

### "Explicit" Does Not Mean "Immutable"

An object passed via a parameter can still be mutated from outside if other code holds the same reference:

~~~ts
const mutablePolicy = { rateBps: 800 };
const readRate = () => mutablePolicy.rateBps;

readRate(); // 800
mutablePolicy.rateBps = 1_000;
readRate(); // 1000
~~~

TypeScript's `Readonly<T>` primarily protects at the **type-checking level** and does not freeze data at runtime; for nested objects, it only applies to the described property level. For reliable reasoning, establish clear data ownership or create a **stable snapshot** before computing. With nested data, pay attention to inner references.

## 4. Return Results as Data Instead of Hiding Them in State

A function can take explicit inputs and still be hard to understand if its result is expressed by mutating a shared object:

~~~ts
type MutableAccount = {
  balanceCents: number;
};

function applyFeeInPlace(account: MutableAccount, feeCents: number): void {
  account.balanceCents -= feeCents;
}

const account = { balanceCents: 10_000 };
applyFeeInPlace(account, 500);

// To know the result, we must read the new state of account.
console.assert(account.balanceCents === 9_500);
~~~

The `void` return signature indicates the function provides no result value; its primary behavior is mutating state held by the caller. We can express the same rule as a transformation:

~~~ts
type Account = Readonly<{
  id: string;
  balanceCents: number;
}>;

function withFeeApplied(account: Account, feeCents: number): Account {
  return {
    ...account,
    balanceCents: account.balanceCents - feeCents,
  };
}

const original: Account = { id: "A1", balanceCents: 10_000 };
const updated = withFeeApplied(original, 500);

console.assert(original.balanceCents === 10_000);
console.assert(updated.balanceCents === 9_500);
~~~

Conceptually, `withFeeApplied` has the shape `Account × number → Account`: take the old state and the fee, and return the new state. Keeping both values makes before/after comparisons, test writing, and undo or change-history features straightforward. Business rules such as "cannot deduct beyond balance" or "fee must be non-negative" should be validated separately; the example above merely illustrates placing the result in the return value.

Not every internal mutation violates purity. A function may use temporary variables or an array created and used strictly **within the function's scope**, provided it does not mutate shared data and does not expose references that later calls could alter to affect earlier results. Purity is judged by **observable behavior**, not merely by the presence or absence of the `let` keyword.

## 5. Passing Values vs. Passing Side-Effect Capabilities

There are two common ways to make a dependency explicit:

1. Pass **already-fetched values**, such as the order, current timestamp, or fee policy.
2. Pass **capabilities to perform work**, such as functions to load an order, query a database, or write logs.

The second approach is often called *dependency injection*. It makes it clear where data comes from, lets implementations be swapped, and makes side effects easy to mock in tests. However, **a function that calls an I/O dependency is still a side-effecting function**, even when that dependency appears in its parameters.

The following example cleanly separates a **pure business function** from an **I/O orchestration function**:

~~~ts
type Order = Readonly<{
  id: string;
  subtotalCents: number;
}>;

type ShippingPolicy = Readonly<{
  freeFromCents: number;
  standardFeeCents: number;
}>;

type Quote = Readonly<{
  orderId: string;
  shippingCents: number;
  amountDueCents: number;
}>;

// Core: only transforms values already provided.
function quoteOrder(order: Order, policy: ShippingPolicy): Quote {
  const shippingCents =
    order.subtotalCents >= policy.freeFromCents
      ? 0
      : policy.standardFeeCents;

  return {
    orderId: order.id,
    shippingCents,
    amountDueCents: order.subtotalCents + shippingCents,
  };
}

type PricingPorts = Readonly<{
  loadOrder: (id: string) => Promise<Order | null>;
  loadShippingPolicy: () => Promise<ShippingPolicy>;
  saveQuote: (quote: Quote) => Promise<void>;
}>;

// Outer shell: reads, writes, and orchestrates side effects.
async function createQuote(
  orderId: string,
  ports: PricingPorts
): Promise<Quote | null> {
  const order = await ports.loadOrder(orderId);
  if (order === null) return null;

  const policy = await ports.loadShippingPolicy();
  const quote = quoteOrder(order, policy);
  await ports.saveQuote(quote);
  return quote;
}
~~~

The execution flow of `createQuote` can be visualized as follows:

~~~mermaid
flowchart LR
    A["Order ID"] --> B["loadOrder: I/O"]
    B --> C["loadShippingPolicy: I/O"]
    C --> D["quoteOrder: pure function"]
    D --> E["saveQuote: I/O"]
    D --> F["Return Quote"]
~~~

Given an order `{ id: "O1", subtotalCents: 8_000 }`, a free-shipping threshold of `10_000` cents, and a standard shipping fee of `1_200` cents, the pure transformation produces:

~~~ts
const preview = quoteOrder(
  { id: "O1", subtotalCents: 8_000 },
  { freeFromCents: 10_000, standardFeeCents: 1_200 }
);

console.assert(preview.shippingCents === 1_200);
console.assert(preview.amountDueCents === 9_200);
~~~

No database or network is needed to test this rule. Meanwhile, `createQuote` can fail while loading or saving, can incur latency, and depends on external state. That is normal for an orchestration function.

In a real system, loaded data must be validated before being passed to `quoteOrder`. If shipping policy can change between reading and saving, the application also needs rules for **policy versioning or transactional consistency**; an isolated pure function alone does not solve database concurrency issues.

## 6. Time, Randomness, and Execution Context

Certain dependencies are frequently overlooked because they are so convenient to use directly inside a function body.

### System Clock

~~~ts
// Hidden dependency: actual time at the call site.
const isExpiredNow = (expiresAtMs: number): boolean =>
  Date.now() >= expiresAtMs;

// Explicit input: timestamp at which to check.
const isExpiredAt = (
  expiresAtMs: number,
  nowMs: number
): boolean => nowMs >= expiresAtMs;

console.assert(isExpiredAt(1_800_000, 1_700_000) === false);
console.assert(isExpiredAt(1_800_000, 1_800_000) === true);
~~~

Here `nowMs` is a timestamp supplied from outside. We can test both the instant just before and the exact instant of expiration without waiting on a real clock. In systems with time zones, clarify whether data represents an **absolute instant** or **local time**; simply passing a number does not automatically resolve discrepancies caused by time zone rules.

### Randomness and Identifier Generation

~~~ts
// Choice based on a value already generated at the boundary.
function chooseVariant(bucket: number): "A" | "B" {
  return bucket < 50 ? "A" : "B";
}

// Assumes bucket is an integer in [0, 99].
const bucket = Math.floor(Math.random() * 100);
const variant = chooseVariant(bucket);
~~~

`chooseVariant` can be tested deterministically using `49` and `50`; the `Math.random()` call stays outside. When a complex randomized workflow must be replayed, a pseudo-random generator with an explicit *seed* and explicitly passed/returned state can be used. For identifiers requiring uniqueness or high security, the generator must meet dedicated requirements; do not replace it with a simple generator just to appear "pure."

### User Context or Locale

Rules such as "does the user have permission to edit the document?" or "in which format should currency be displayed?" also require context. If the result depends on roles, permissions, locale, or currency unit, consider passing **the exact slice of context needed** rather than reading a global session object inside the processing function.

## 7. Explicit Outputs Also Include Missing Data and Errors

The signature `string → number` does not express the case where a user enters an invalid string. In business logic, returning a sentinel value such as `-1` or `NaN` easily lets errors propagate further down the processing pipeline. One design approach is to represent these cases directly in the return type:

~~~ts
type ParseError = "NOT_A_NONNEGATIVE_INTEGER";

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseAmountCents(
  raw: string
): Result<number, ParseError> {
  // Only accept decimal digits; reject empty strings.
  if (!/^\d+$/.test(raw)) {
    return { ok: false, error: "NOT_A_NONNEGATIVE_INTEGER" };
  }

  const amountCents = Number(raw);
  if (!Number.isSafeInteger(amountCents)) {
    return { ok: false, error: "NOT_A_NONNEGATIVE_INTEGER" };
  }

  return { ok: true, value: amountCents };
}

const parsed = parseAmountCents("1250");

if (parsed.ok) {
  console.assert(parsed.value === 1250);
} else {
  console.error(parsed.error);
}
~~~

`Result` holds both the value on success and the reason on failure. The `console.error` where the result is consumed is a side effect; `parseAmountCents` itself still only transforms a string into a return value. The regular expression here specifies the exact input format; internationalized systems may require different rules.

If data **may be absent without being an error**, `T | null` or an `Option<T>` type can be used. For instance, `loadOrder` returns `Promise<Order | null>` to represent an order not found. Distinguish between "does not exist," "invalid format," and "system error," as they lead to different handling.

Throwing exceptions (`throw`) can sometimes still be anticipated from inputs, yet for **expected** business failure branches, typed results generally help callers see clearly which branches require handling. Exceptions can be appropriate for programming bugs or unrecoverable conditions; this is a design choice, not an absolute ban.

## 8. Function Composition Is Reliable Only When Dependencies Are Known

In functional style, we often feed the output of one function into the input of another:

\[
A \xrightarrow{f} B \xrightarrow{g} C
\]

For example, `parseAmountCents` returns a `Result`. To continue computing a fee, the next step must know how to handle the `ok: false` case. This is where types like `Result` and `Option` along with `map`/`flatMap` operations help organize composition: they allow transforming a value inside a context or chaining steps that also return that context. The immediate goal remains **making each step's contract visible**, rather than forcing complex abstractions onto every call.

Higher-order functions can accept another function as an argument. Even so, you must inspect the function being passed:

~~~ts
const sourceAmounts = [800, 1_200, 2_000];

function atLeast(minCents: number): (amountCents: number) => boolean {
  return (amountCents) => amountCents >= minCents;
}

const filtered = sourceAmounts.filter(atLeast(1_000));
// [1200, 2000]
~~~

`atLeast` creates a *closure* holding the `minCents` parameter. It can still be pure because `minCents` does not change after the function is created, and calling it causes no side effects. **A closure is not automatically a harmful hidden dependency**: what matters is whether it captures a stable value or reads mutable state.

~~~ts
let currentMinimumCents = 1_000;

const meetsCurrentMinimum = (amountCents: number): boolean =>
  amountCents >= currentMinimumCents;

meetsCurrentMinimum(1_500); // true
currentMinimumCents = 2_000;
meetsCurrentMinimum(1_500); // false
~~~

In the second example, the result changes because the variable outside the closure changes. Passing such a predicate to `filter` affects the computation of the entire pipeline. A function written with higher-order syntax is not pure by default.

## 9. Choosing the Right Level of Explicitness

Bringing dependencies into the open is valuable, yet over-engineering also carries costs:

| Design Approach | Strengths | Trade-offs |
| --- | --- | --- |
| Pass individual values into the function | Clear contract; easy to test and compose | Many parameters if the function takes on too many responsibilities |
| Group related values in a named object | Readable at call sites; easy to extend with new rules | Can turn into a "context bag" carrying many unused fields |
| Pass I/O functions via interfaces/ports | Swappable implementations; testable orchestration | Functions calling I/O still have side effects; adds an abstraction layer |
| Read global/config directly inside business functions | Less code at call sites | Dependencies are hard to see; results are hard to reproduce |
| Return new data instead of mutating inputs | Easy before/after comparison; reduces hidden interactions | May cost memory if large data is copied unnecessarily |

There is no need to pass obvious constants such as `2` in a doubling calculation as a dependency. By contrast, values that vary by time, region, policy, or user usually deserve to appear in the input contract.

In large applications, validated configuration can be packaged into an immutable object and shared across relevant functions. Avoid passing an entire `AppContext` containing the database, logger, user, feature flags, and all settings into a function that only needs `taxRateBps`; doing so obscures the business contract and increases coupling between components.

Similarly, there is no need to create a `Service` class and interface just to add two numbers. Use a level of abstraction **commensurate with real dependencies and testing needs**, and profile performance if data copies or transformation chains become a bottleneck.

## 10. Process for Turning a Hard-to-Reason-About Function into One with a Clear Contract

When encountering a large function with unclear inputs and outputs, follow this sequence:

1. **List all data read:** parameters, external variables, `this` fields, clocks, configuration, API responses, and callees that perform I/O.
2. **List all write behaviors:** mutating parameters, mutating shared state, persisting data, making network calls, sending notifications, or writing logs.
3. **Identify business outputs:** monetary amounts, new states, decisions, error lists, or data to be persisted. Represent these outputs with concrete types.
4. **Move required facts into parameters:** for example `nowMs`, `policy`, `permissions`, `order`; validate them at a trusted boundary.
5. **Separate computation functions from orchestration functions:** the core takes and returns values; the outer shell decides when to read and write.
6. **Test behavior with fixed values:** typical values, boundary thresholds, missing data, errors, and cases prone to unit mismatches.
7. **Review trade-offs:** is the signature too long, does an input object carry unnecessary information, or are there expensive data copies?

### Self-Practice Exercise: Checking Coupon Expiration

Suppose you start with the following function:

~~~ts
const CURRENT_REGION = "VN";

function canUseCoupon(coupon: {
  enabled: boolean;
  validRegions: string[];
  expiresAtMs: number;
}): boolean {
  return coupon.enabled &&
    coupon.validRegions.includes(CURRENT_REGION) &&
    Date.now() < coupon.expiresAtMs;
}
~~~

Write a new version named `canUseCouponAt` that receives all required information via parameters—**coupon**, **region**, and **nowMs**—and returns a `boolean`. Do not mutate the coupon. Test at least four cases yourself: disabled coupon, unsupported region, still valid, and at the exact expiration timestamp. With the comparison `nowMs < expiresAtMs`, the coupon **expires at the exact instant** `expiresAtMs`.

Then answer two questions: "If `region` comes from the login session, who should read that value?" and "If an event needs to be recorded whenever a coupon is used, does that event belong in the condition-checking function or in the orchestration layer?" Explain using the distinction between **computing a result** and **performing a side effect**.

## Takeaways

A function is easy to reason about when the information determining its outcome **is visible in its inputs**, and its business outcome **is expressed in its return value**. Pure functions enable testing and composition with fixed values; immutability prevents unexpected mutations; higher-order functions expand how transformations can be connected. Reading clocks, configuration, services, logging, and storage remain essential tasks, yet they should be organized at clear boundaries. Passing an I/O function as a dependency makes the dependency easier to observe and replace; that I/O operation still has side effects and must be handled and tested separately.
