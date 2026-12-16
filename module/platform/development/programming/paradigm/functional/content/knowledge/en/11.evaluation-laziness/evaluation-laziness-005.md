# Short-circuit evaluation and avoiding unnecessary computations

In many programs, arriving at the final answer **does not require performing every possible computation**. If the first condition is already false, we do not need to check the second condition in a logical “and.” If a matching product is already found, we do not need to traverse the rest of the list. If a current value is already valid, we do not need to call an expensive fallback-generating function.

Organizing code this way relies on **short-circuit evaluation**: the program stops evaluating the remainder of an operation or control construct once the outcome is already determined. This is a practical aspect of **evaluation and laziness** in the **FUNCTIONAL_PROGRAMMING** module. Understanding it helps build functions that are easy to reason about, avoid unnecessary side effects, and choose appropriate constructs when aggregating, searching, or combining computations.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the difference between **eager evaluation**, **short-circuit evaluation**, **deferral**, and **memoization of computed results**.
- Predict accurately which operand or branch executes with `&&`, `||`, `??`, `?.`, and `? :` in JavaScript/TypeScript.
- Distinguish *truthy/falsy* checks from *nullish* checks; avoid accidentally replacing valid values such as `0`, `false`, or `""`.
- Use `some`, `every`, `find`, early-exit loops, iterators, or generators to process only the needed data.
- Design fallback computations as deferred functions (*thunks*) and understand when memoization is needed.
- Recognize constraints imposed by side effects, exceptions, asynchrony, and evaluation order.

## 2. What is short-circuit evaluation?

Consider the requirement: allow applying a promotion only if the order is valid **and** the buyer is eligible for promotions.

```ts
type Order = { totalVnd: number; confirmed: boolean };

function isValidOrder(order: Order): boolean {
  return order.confirmed && order.totalVnd > 0;
}

function hasPromotionAccess(userId: string): boolean {
  // Illustrates a potentially expensive permission check.
  return userId.startsWith("vip-");
}

function canUsePromotion(order: Order, userId: string): boolean {
  return isValidOrder(order) && hasPromotionAccess(userId);
}
```

In the expression `a && b`, if `a` evaluates to **falsy**, the entire expression is already known not to satisfy the “and” condition; JavaScript **does not evaluate `b`**. Thus, when the order is invalid, `hasPromotionAccess` is not called.

An expression can produce a result from **a subset of the steps it could take**. This differs from running every step and then picking an answer.

```mermaid
flowchart TD
  A["Evaluate left condition of &&"] --> B{"Is left value truthy?"}
  B -->|No| C["Return left value; stop"]
  B -->|Yes| D["Evaluate right expression"]
  D --> E["Return right value"]
```

In JavaScript, the `&&` operator returns **an operand's value**, not necessarily `true` or `false`. The diagram shows the evaluation rule; understanding the return value type is important when using this operator outside conditional expressions.

### Verifying with an execution trace

```ts
const trace: string[] = [];

function left(): boolean {
  trace.push("left");
  return false;
}

function right(): boolean {
  trace.push("right");
  return true;
}

const result = left() && right();

console.log(result); // false
console.log(trace);  // ["left"]
```

`right()` does not run, so neither its value nor its side effects occur. This is also why you must be cautious about placing important operations inside branches that can be skipped.

## 3. Short-circuiting operators in JavaScript/TypeScript

### 3.1. The AND operator: `a && b`

First evaluates `a`. If `a` is *falsy*, returns `a` itself. If `a` is *truthy*, evaluates and returns `b`.

```ts
false && expensiveCheck(); // false; does not call expensiveCheck
0 && expensiveCheck();     // 0; does not call expensiveCheck
true && "Passed";          // "Passed"
"has data" && 42;          // 42
```

Common *falsy* values in JavaScript include `false`, `0`, `-0`, `0n`, `""`, `null`, `undefined`, and `NaN`. An empty array `[]` and an empty object `{}` are still *truthy*.

For pure Boolean conditions, `&&` is well suited for putting **fast, cheap, and decisive** checks upfront:

```ts
function canShip(order: Order, isWarehouseOpen: () => boolean): boolean {
  return order.confirmed
    && order.totalVnd > 0
    && isWarehouseOpen();
}
```

When an earlier condition fails, subsequent checks do not run. If checks have side effects, changing the condition order can alter program behavior.

### 3.2. The OR operator: `a || b`

If `a` is *truthy*, `||` returns `a` and **skips `b`**; if `a` is *falsy*, it evaluates and returns `b`.

```ts
const title = userTitle || "Untitled";
const displayName = preferredName || accountName || "Guest";
```

This pattern fits when you want a fallback value for all *falsy* values. However, it can cause business logic bugs if `0`, `false`, or an empty string are valid values:

```ts
const selectedPageSize = 0;

const withOr = selectedPageSize || 20; // 20
// 0 is treated as missing a value.
```

Clarify the exact meaning of “missing value” before picking an operator.

### 3.3. The nullish coalescing operator: `a ?? b`

`??` only evaluates its right-hand side when its left-hand side is **`null` or `undefined`**.

```ts
const count = 0;
const enabled = false;
const nickname = "";

console.log(count ?? 10);          // 0
console.log(enabled ?? true);      // false
console.log(nickname ?? "Guest");  // ""
console.log(null ?? "Fallback");   // "Fallback"
```

Direct comparison:

| Left value | `left || fallback` | `left ?? fallback` |
| --- | --- | --- |
| `0` | `fallback` | `0` |
| `false` | `fallback` | `false` |
| `""` | `fallback` | `""` |
| `null` | `fallback` | `fallback` |
| `undefined` | `fallback` | `fallback` |
| `"An"` | `"An"` | `"An"` |

**Rule of thumb:** use `??` when fallback means “no value present”; use `||` when the requirement is genuinely “the current value is not truthy.”

JavaScript requires **parentheses when combining `??` directly with `&&` or `||`**:

```ts
const result = (storedName ?? fallbackName) || "Guest";
```

Writing these operators adjacent without parentheses causes a syntax error; parentheses also help readers understand selection precedence.

### 3.4. Conditional expression: `condition ? a : b`

Evaluates `condition` first, then **evaluates only one branch**.

```ts
function calculateStandardShippingFee(_totalVnd: number): number {
  return 30_000;
}

function calculateShippingFee(totalVnd: number): number {
  return totalVnd >= 500_000
    ? 0
    : calculateStandardShippingFee(totalVnd);
}

// calculateStandardShippingFee only runs if the order is below the threshold.
```

This is an appropriate expression when each branch **produces a value**. If branches contain multiple steps, multiple side effects, or nested conditions, an `if` statement can be easier to follow.

### 3.5. Optional chaining: `?.`

Optional chaining **stops evaluating the rest of a continuous access chain** if the received value is `null` or `undefined`:

```ts
type Customer = {
  profile?: { city?: string };
};

function getCity(customer: Customer | null): string | undefined {
  return customer?.profile?.city;
}

const city = getCity(null);
// undefined; does not attempt to access properties on null.
```

Specifically, only operations **inside the guarded chain segment** are skipped.

```ts
let index = 0;
function readNext(items: readonly string[] | null): string | undefined {
  return items?.[index++];
}

const entry = readNext(null);
// entry === undefined; index remains 0.
```

With optional calls:

```ts
type Handler = ((message: string) => void) | undefined;

function buildMessage(): string {
  return "New notification";
}

function invoke(handler: Handler): void {
  handler?.(buildMessage());
}

// buildMessage() is not called if handler is undefined.
```

However, `handler?.(...)` only skips the call when `handler` is *nullish*; if it holds a non-function value, the call still throws a runtime error. Optional chaining does not replace type validation on untrusted data.

Another note about parentheses:

```ts
const city1 = getCity(null); // undefined; safely accessed via getCity

// If only writing customer?.profile.city, the city property can still
// throw an error when customer exists but profile is undefined.
```

Breaking the chain with parentheses or another operation can end optional chaining's protection scope. Guard every level that can actually be absent.

## 4. Short-circuit evaluation is not full lazy evaluation

**Eager evaluation** performs computations when encountering expressions per language rules. **Short-circuit evaluation** is an intentional exception: branches determined to be unnecessary are skipped. **Lazy evaluation** speaks more broadly about deferring computation until there is demand for the result.

JavaScript predominantly evaluates function arguments **before calling the function**:

```ts
function getDefaultName(): string {
  console.log("Creating fallback name");
  return "Guest";
}

function preferExisting(existing: string | null, fallback: string): string {
  return existing ?? fallback;
}

preferExisting("An", getDefaultName());
// Still prints "Creating fallback name" even though the result is "An".
```

Reason: `getDefaultName()` is an **argument**, so it is evaluated before `preferExisting` starts. Using `??` inside the function cannot undo a computation that already happened.

Conversely:

```ts
const existing = "An";
const name = existing ?? getDefaultName();
// Prints nothing: the ?? operator skips the right-hand side.
```

This difference shows that **where a computation is placed** determines whether it can be skipped.

### Rules for common expression forms

| Construct | What is evaluated | Can unneeded parts be skipped? |
| --- | --- | --- |
| `f(a(), b())` | Evaluates arguments in order then calls `f`, unless an earlier error occurs | Not automatically |
| `a && b` | `a` first; `b` only if `a` is truthy | Yes |
| `a || b` | `a` first; `b` only if `a` is falsy | Yes |
| `a ?? b` | `a` first; `b` only if `a` is nullish | Yes |
| `condition ? a : b` | Condition then exactly one branch | Yes |
| `value?.property` | Checks left-hand value before accessing | Yes, within the guarded chain |
| `if/else` | Condition then the corresponding branch | Yes |
| `array.map(fn)` | Runs callback immediately for elements `map` visits | Does not defer building the whole array |
| `array.reduce(fn, initial)` | Traverses elements per `reduce` mechanism | No built-in early stop |

JavaScript array methods only invoke callbacks on positions permitted by the specification (for instance, skipping *holes* in sparse arrays). What matters here is that they **do not become lazy automatically** just because the callback is a function.

## 5. Deferring with a thunk: passing a computation instead of a result

A **thunk** is typically a zero-parameter function representing a computation that can be invoked later:

```ts
type Thunk<T> = () => T;

function getOrElse<T>(
  value: T | null | undefined,
  fallback: Thunk<T>,
): T {
  return value ?? fallback();
}

function expensiveFallback(): string {
  console.log("Computing fallback");
  return "Guest";
}

getOrElse("An", expensiveFallback); // "An"; prints nothing
getOrElse(null, expensiveFallback); // "Guest"; prints log here
```

Here, parameter `fallback` holds a **function** rather than the result of calling that function. Therefore, `fallback()` only runs when needed.

Compare:

```ts
getOrElse("An", expensiveFallback);          // Deferred.
getOrElse("An", () => expensiveFallback());  // Also deferred.

// getOrElse("An", expensiveFallback()); // Type error: passes string instead of () => string.
```

Thunks can be used in APIs such as:

- Fallback values computed only when primary data is absent.
- Detailed error messages constructed only when throwing an error.
- Expensive computations executed only when a branch genuinely needs the result.
- Asynchronous tasks launched after an authorization check.

### Deferring does not mean computing only once

An ordinary thunk is **recomputed on every call**:

```ts
let calls = 0;

const compute: Thunk<number> = () => {
  calls += 1;
  return calls * 10;
};

console.log(compute()); // 10
console.log(compute()); // 20
```

To retain the first result for later reuse, **memoization** is needed — close to the *call-by-need* idea in lazy language semantics:

```ts
function once<T>(calculate: () => T): () => T {
  let cache: { value: T } | undefined;

  return () => {
    if (cache === undefined) {
      cache = { value: calculate() };
    }
    return cache.value;
  };
}

let executions = 0;
const getValue = once(() => {
  executions += 1;
  return 42;
});

getValue(); // 42
getValue(); // 42
// executions === 1
```

This simple implementation is for **synchronous** computations. If `calculate` throws an error, `cache` remains `undefined`, so the next call retries. It does not handle *reentrancy* into the same thunk while computing or error-caching policies. Memoization also alters memory models, data lifecycles, and how side effects are observed; use it only when appropriate.

## 6. Stopping searches and existential/universal quantifiers

For list-like data, there are several ways to determine whether **at least one** element satisfies a condition, or **all** elements satisfy a condition.

### `some`: only one matching element needed

```ts
const scores = [30, 41, 95, 12, 77];
let checked = 0;

const hasExcellentScore = scores.some((score) => {
  checked += 1;
  return score >= 90;
});

console.log(hasExcellentScore); // true
console.log(checked);           // 3
```

`some` stops when the callback returns a truthy value. In the example, the last two elements do not need to be checked.

### `every`: stops immediately when one element fails

```ts
const orderAmounts = [150_000, 200_000, -1, 400_000];

const allPositive = orderAmounts.every((amount) => amount > 0);
// false; no need to check 400_000.
```

For empty arrays, both methods yield results matching logical semantics:

```ts
[].some(() => true);  // false: no satisfying element exists
[].every(() => false); // true: no counterexample exists
```

The result `every([]) === true` is sometimes surprising, yet matches the logical definition “every element of the empty set satisfies the condition.”

### `find`: returns the first matching element

```ts
type Product = { id: string; inStock: boolean };

const products: readonly Product[] = [
  { id: "p1", inStock: false },
  { id: "p2", inStock: true },
  { id: "p3", inStock: true },
];

const firstAvailable = products.find((product) => product.inStock);
// { id: "p2", inStock: true }
```

If you only want to know **yes or no**, `some` is more fitting. If you need the **matched element itself**, `find` is more fitting. Both methods can stop traversing early.

### Method selection table

| Question to answer | Method | Stopping condition |
| --- | --- | --- |
| Is at least one element valid? | `some` | Encountering the first element where callback is truthy |
| Is every element valid? | `every` | Encountering the first element where callback is falsy |
| What is the first matching element? | `find` | Encountering the first matching element |
| Index of first match? | `findIndex` | Encountering the first matching element |
| Want all transformed results? | `map` | Usually must inspect the entire array |
| Want a sum/accumulator? | `reduce` | Provides no built-in `break` mechanism |

When the problem only needs a single first answer, running `map` then `find` usually does redundant work:

```ts
function expensiveScore(product: Product): number {
  // Example standing in for a complex calculation.
  return product.inStock ? 100 : 0;
}

// Computes scores for every element before find:
const eager = products
  .map(expensiveScore)
  .find((score) => score >= 90);

// Computes scores up to the first matching element:
const lazyEnough = products.find(
  (product) => expensiveScore(product) >= 90,
);
```

`eager` and `lazyEnough` have **different result types**: the first returns a score, the second returns a product. If you genuinely need the *score* of the matching element, use a loop with `break` or compute both score and product cleanly. The key is **placing the expensive computation inside an operation capable of stopping early**.

## 7. Why doesn't `reduce` stop early automatically?

`reduce` follows the *fold* mindset: sequentially advancing an accumulated state across elements. Returning a state meaning “result already found” **does not make `reduce` stop invoking the callback**.

```ts
const values = [2, 4, 7, 9, 10];
let visits = 0;

const foundOdd = values.reduce((found, value) => {
  visits += 1;
  return found || value % 2 !== 0;
}, false);

console.log(foundOdd); // true
console.log(visits);   // 5, even though an odd number was found at the 3rd element
```

Because `||` inside the callback short-circuits, the check `value % 2 !== 0` is skipped once `found === true`. However, **the callback itself is still invoked** for the remaining elements. If the goal is to halt all work, use:

```ts
const foundOddFaster = values.some((value) => value % 2 !== 0);
// Stops after value 7.
```

This distinguishes between:

1. **Skipping a sub-computation inside the callback**; and
2. **Completely stopping traversal of remaining elements**.

In functional libraries, some *fold* or *transducer* forms support early termination, but standard `Array.prototype.reduce` does not provide a `break` sentinel value. Throwing an exception to exit `reduce` muddies error-handling semantics; pick an API that clearly expresses stopping intent.

## 8. Generators and iterators: processing on demand

For multi-step pipelines, you may want to **produce the next element only when the consumer requests it**. Generators in JavaScript let you express such a sequence:

```ts
function* squares(
  values: Iterable<number>,
): Generator<number> {
  for (const value of values) {
    console.log("Computing square", value);
    yield value * value;
  }
}

const stream = squares([1, 2, 3, 4, 5]);
// No log yet: only created the generator.

for (const square of stream) {
  if (square >= 9) {
    console.log("Found:", square); // 9
    break;
  }
}

// Only computed squares of 1, 2, and 3.
```

Calling `squares(...)` creates a generator object; the generator body begins running when the iterator is asked for the first element. `yield` pauses the function body until the next request. A `for...of` loop with `break` never requests elements 4 and 5.

A lazy transformation function can be generalized:

```ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  convert: (value: A) => B,
): Generator<B> {
  for (const value of source) {
    yield convert(value);
  }
}

const doubled = mapLazy([1, 2, 3, 4], (x) => x * 2);
const first = doubled.next().value; // 2

// The remaining values have not been converted yet.
```

Keep in mind that **the input array may already exist in memory**; what is lazy here is the **transformation and consumption**. Calling `Array.from(mapLazy(...))` consumes the whole iterator to build an array, so the benefit of skipping unneeded elements can vanish.

Search time when a matching element appears at position `k` is typically proportional to the inspected elements `O(k)` rather than scanning all `n` elements `O(n)`. If no element matches, full traversal is still required. With generators, we trade some iterator-management overhead for deferral and avoiding large intermediate arrays.

## 9. Side effects and evaluation order

In **Functional Programming**, short-circuiting is easiest to reason about when checks are **pure functions**: identical inputs give identical outputs and produce no observable side effects.

```ts
function isPositive(value: number): boolean {
  return value > 0;
}

function isSmall(value: number): boolean {
  return value < 100;
}

const acceptable = isPositive(42) && isSmall(42);
// Two pure checks; the outcome can be analyzed logically.
```

Conversely, an expression with side effects may get skipped:

```ts
const events: string[] = [];

function audit(): boolean {
  events.push("checked");
  return true;
}

const allowed = false && audit();

console.log(allowed); // false
console.log(events);  // []
```

If business rules require writing an audit log **even when the condition is false**, placing `audit()` after `&&` is a logic bug. Write the audit step separately with a clear execution position.

```ts
audit();
const allowedAfterAudit = false && isSmall(42);
// Audit always executes before the conditional expression.
```

### Reordering conditions can alter behavior

In pure Boolean logic, `a ∧ b = b ∧ a`. Yet considering **expression evaluation in a program**, `a() && b()` can differ from `b() && a()` due to logs, network calls, exceptions, or mutable state.

```ts
const events: string[] = [];

const a = () => {
  events.push("A");
  return false;
};

const b = () => {
  events.push("B");
  return true;
};

a() && b(); // events: ["A"]
```

If changed to `b() && a()`, both `"B"` and `"A"` are recorded. Ordering can change side effects even if the final Boolean value remains `false`.

**Do not put mandatory operations in branches that might be skipped.** When I/O or error handling is required, separate them into explicit steps, keeping condition checks pure whenever possible.

## 10. Short-circuit evaluation in asynchronous flows

A Promise in JavaScript usually represents work already started when its creator function was called. Therefore, to **avoid starting work**, you must defer **the call that creates the Promise**, not merely defer `await`.

```ts
type User = { id: string; active: boolean };

async function fetchEligibility(userId: string): Promise<boolean> {
  // Illustrates an asynchronous call that may incur I/O.
  return userId.startsWith("vip-");
}

async function canRedeem(user: User): Promise<boolean> {
  if (!user.active) {
    return false;
  }

  // Only starts work when the user is active.
  return await fetchEligibility(user.id);
}
```

A common pitfall:

```ts
const eligibilityPromise = fetchEligibility("vip-42");
// fetchEligibility's work has already started.

if (false) {
  await eligibilityPromise;
}
// Not awaiting does not mean the work never ran.
```

Similarly, `Promise.all([taskA(), taskB()])` **calls both Promise-creating functions before `Promise.all` receives the array**. That is a good choice when you truly want to start both concurrently, not a mechanism for skipping unneeded work.

To start conditionally, pass a **task-creating function**:

```ts
type AsyncThunk<T> = () => Promise<T>;

async function useIfEnabled<T>(
  enabled: boolean,
  task: AsyncThunk<T>,
): Promise<T | null> {
  return enabled ? await task() : null;
}

const result = await useIfEnabled(
  false,
  () => fetchEligibility("vip-42"),
);
// Does not call fetchEligibility.
```

Concurrency and early stopping must be designed separately. `Promise.race` only tells which Promise settles first; it **does not automatically cancel** remaining tasks. To stop an in-flight network request, use an appropriate cancellation mechanism such as `AbortController` when supported by the API.

Additionally, running multiple async checks sequentially enables early stopping but can increase latency compared to running them concurrently. Choose ordering based on cost, early-stop probability, and actual business constraints.

## 11. Practical example: selecting the appropriate price

Suppose a product may have a promotional price; if absent, use the regular price. Shipping fee only needs to be calculated when the subtotal is below the free-shipping threshold.

```ts
type CheckoutInput = {
  promotionalPriceVnd?: number | null;
  regularPriceVnd: number;
  quantity: number;
};

function shippingFeeVnd(subtotalVnd: number): number {
  console.log("Calculating shipping fee");
  return subtotalVnd < 500_000 ? 30_000 : 0;
}

function calculateTotal(input: CheckoutInput): number {
  const unitPrice = input.promotionalPriceVnd
    ?? input.regularPriceVnd;

  const subtotal = unitPrice * input.quantity;

  const shipping = subtotal >= 500_000
    ? 0
    : shippingFeeVnd(subtotal);

  return subtotal + shipping;
}

calculateTotal({
  promotionalPriceVnd: 0,
  regularPriceVnd: 100_000,
  quantity: 1,
}); // 30_000: 0 VND promo price is preserved

calculateTotal({
  promotionalPriceVnd: null,
  regularPriceVnd: 300_000,
  quantity: 2,
}); // 600_000: shippingFeeVnd is not called
```

In this example:

1. `??` preserves `0` as a valid price, choosing the regular price only when the promotional price is missing.
2. The conditional expression skips computing shipping when the order meets the threshold.
3. `calculateTotal` has clear inputs and outputs; `shippingFeeVnd` currently logs so it is not yet pure. Removing logging and avoiding external state reads makes the calculation rule pure and easier to test.

Note: the example focuses on evaluation semantics; real monetary systems must specify numeric bounds, rounding units, input validation, and potentially use an appropriate exact integer representation.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `||` for fallback when `0` or `false` are valid | `||` checks *truthiness*, dropping valid values | Use `??` when only `null`/`undefined` means missing |
| Passing `expensive()` to a fallback-accepting function | Argument is evaluated before calling the function | Pass `() => expensive()` and accept a thunk |
| Expecting `reduce` to stop after finding an answer | `reduce` keeps traversing | Use `some`, `every`, `find`, or a loop with `break` |
| Using `map().find()` thinking it computes only up to the first match | `map` builds the entire intermediate array upfront | Search directly or use a lazy pipeline |
| Writing `a && doImportantSideEffect()` | Side effect may never execute | Place mandatory side effects in explicit steps |
| Assuming `?.` guards all properties at all depths | Only the guarded chain segment skips access | Use `?.` at every level that can be nullish |
| Assuming an un-`await`ed Promise has not run | Many tasks start immediately upon creation | Defer invocation with a thunk |
| Assuming memoization has zero cost | Caches retain memory and change execution counts | Only cache when values are stable and reuse is needed |
| Arbitrarily reordering conditions with I/O | Ordering and skipped branches affect behavior | Separate I/O from logic; define order explicitly |

In particular, distinguish **skipping computation** from **skipping errors**. If a computation does not run, an exception it would have thrown does not appear either. This is part of program semantics: changing evaluation order can change which exception gets thrown.

## 13. Self-check exercises

### Exercise 1 — Predict the trace

```ts
const calls: string[] = [];

const yes = () => { calls.push("yes"); return true; };
const no = () => { calls.push("no"); return false; };

const result = no() && yes() || yes();
```

What is `result`, and what does `calls` contain?

**Answer hint:** `result === true` and `calls` is `["no", "yes"]`. Because `no()` is false, `yes()` on the right of `&&` is skipped; the whole expression `no() && yes()` is false, so the right side of `||` is invoked.

### Exercise 2 — Value 0 and defaults

```ts
const discountPercent = 0;

const a = discountPercent || 10;
const b = discountPercent ?? 10;
```

**Answer:** `a === 10` and `b === 0`. If `0` means no discount, `b` preserves the data more accurately.

### Exercise 3 — Why does the callback keep running?

```ts
let count = 0;

[1, 2, 3, 4].reduce((found, item) => {
  count += 1;
  return found || item === 2;
}, false);
```

**Answer:** `count === 4`. The expression `found || item === 2` skips the comparison after finding `2`, but `reduce` does not stop callback invocations. Use `some((item) => item === 2)` to stop when the second element is found.

### Exercise 4 — Designing a thunk

Write a function `getDisplayName(name, fallback)` such that `fallback` is an expensive computation that runs only when `name` is `null` or `undefined`.

**Reference answer:**

```ts
function getDisplayName(
  name: string | null | undefined,
  fallback: () => string,
): string {
  return name ?? fallback();
}

const name = getDisplayName("An", () => {
  throw new Error("No need to compute fallback");
});

// name === "An"; does not throw.
```

### Exercise 5 — Is it really lazy?

```ts
const values = [1, 2, 3, 4, 5];

const firstBigSquare = values
  .map((x) => x * x)
  .find((x) => x > 10);
```

**Answer:** The result is `16`, yet `map` already computed all five squares before `find` started. If the goal is only to find the first square exceeding the threshold, use an early-stopping loop or a generator deferring `map`.

### Exercise 6 — Asynchronous

A page only needs to call `fetchRecommendations()` if the user is logged in. Explain why the snippet below may still run I/O when not logged in:

```ts
const promise = fetchRecommendations();

const recommendations = isLoggedIn
  ? await promise
  : [];
```

**Answer:** `fetchRecommendations()` was already called to create the Promise before evaluating the condition. To avoid starting it, write `const recommendations = isLoggedIn ? await fetchRecommendations() : [];`. If the task supports cancellation, handle cancellation separately once started and no longer needed.

## 14. Key takeaways

**Short-circuit evaluation allows avoiding branches no longer needed to produce a result.** In JavaScript/TypeScript, `&&`, `||`, `??`, `?.`, and `? :` have distinct skipping rules. For lists, `some`, `every`, `find`, and generators help stop or defer work; standard `reduce` and `map` do not provide equivalent mechanisms out of the box.

When designing in a functional programming style, identify **sufficient conditions to know the result**, keep check steps pure where possible, defer expensive computations with thunks when appropriate, and separate mandatory side effects from branches that can be skipped. The goal is to preserve program meaning while avoiding unnecessary processing time, I/O, and memory.
