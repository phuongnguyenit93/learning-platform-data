# Higher-Order Functions in Filtering, Sorting, Validation, and Error Handling

## Learning Objectives

In a program handling products, accounts, or transactions, we regularly need to **filter items matching a condition**, **sort by multiple criteria**, **verify whether all or at least one item is valid**, and **handle errors without losing context**. These needs appear in every programming style. Functional Programming provides a clean way to express them: passing **behavior** into a general operation via **higher-order functions**.

A higher-order function is a function that **accepts one or more functions as arguments, or returns a function**. For example, `filter` accepts a *predicate* to select elements, `sort` accepts a *comparator* to define ordering, `every` accepts a condition to check the entire set, and `mapResult`/`flatMapResult` accept transformations to compose computations that can fail.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module, aiming to build thinking around pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation; reasoning about side effects, Functor/Monad ideas, and software design trade-offs. The focus here is not memorizing method names, but **understanding callback contracts, error semantics, and effect boundaries** so these operations can be used safely.

After this lesson, you can:

1. Identify *predicates*, *comparators*, *validators*, *mappers*, and *error handlers* as functions passed into other functions.
2. Use `filter`, `some`, `every`, `find`, and `findIndex` and explain **short-circuiting** along with empty-collection behavior.
3. Compose predicates using `and`, `or`, and `not` without rewriting list-traversal logic.
4. Sort by multiple keys using comparators satisfying **consistency, sign antisymmetry, and transitivity**, without mutating the original array.
5. Distinguish validation errors, not-found results, and infrastructure exceptions.
6. Choose between **fail-fast validation** and **accumulating all errors** based on UI and business needs.
7. Use `Result<T,E>` and `mapResult`, `flatMapResult`, `mapError` to propagate successes/failures through pipelines.
8. Spot bugs caused by passing async callbacks into synchronous traversal APIs.
9. Analyze purity, aliasing, allocation costs, callback call counts, and debuggability.
10. Write a standalone TypeScript program combining filtering, sorting, validation, and error handling, with tests verifying inputs remain unmutated.

> Examples use **TypeScript** with `strict: true` and modern JavaScript. The complete program in the practice section runs after compiling TypeScript targeting ES2020 or higher. `Readonly<T>`/`readonly T[]` are **static type constraints** only; they do not deep-freeze data at runtime. No external FP libraries are required to understand this lesson.

## 1. From Manual Loops to Passing Behavior as Data

Suppose we need to filter non-negative product prices:

```ts
const prices = [12_000, -1, 6_000, 0];

const valid: number[] = [];

for (const price of prices) {
  if (price >= 0) {
    valid.push(price);
  }
}
```

There are two parts to this logic:

- **Traversal and building the result list:** identical across many filtering tasks.
- **Selection condition:** varies by business rule.

Higher-order functions separate traversal from the condition:

```ts
const valid = prices.filter(price => price >= 0);
```

Here `filter` is a higher-order function, and `price => price >= 0` is the passed function. We can swap predicates without rewriting the loop.

### 1.1. General Model

If `T` is the element type:

\[
Predicate<T> : T \rightarrow Boolean
\]

\[
filter : (List<T>, Predicate<T>) \rightarrow List<T>
\]

Corresponding TypeScript types:

```ts
type Predicate<T> = (value: T) => boolean;

function filterValues<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const output: T[] = [];

  for (const value of values) {
    if (predicate(value)) {
      output.push(value);
    }
  }

  return output;
}
```

`filterValues` creates a new array using mutation **only on a local builder**. It does not mutate the input array itself. However, if `predicate` writes to a global variable or mutates element objects, the overall call still has **side effects**.

### 1.2. A Function Can Return Another Function

```ts
function atLeast(minimum: number): Predicate<number> {
  return value => value >= minimum;
}

const atLeastTen = atLeast(10);

console.log([4, 10, 16].filter(atLeastTen)); // [10, 16]
```

`atLeast` is a higher-order function **returning a function**. The callback closes over `minimum` to create a specialized condition. If `minimum` stays a stable value and the callback neither reads nor writes external state, the check can remain pure.

## 2. Callback Contracts Determine the Correctness of the Whole Pipeline

A callback is not merely "a snippet of code executed for you." It has **input, output, invocation-count, and timing contracts** defined by the host API.

| Role | General type | Example |
| --- | --- | --- |
| Predicate | `T → boolean` | "Is this available for sale?" |
| Comparator | `(T,T) → number` | "Does A come before B?" |
| Mapper | `T → U` | "Convert product to price" |
| Validator | `T → Result<T,E>` | "Is data valid or which error occurred?" |
| Error mapper | `E → F` | "Translate low-level error to domain error" |
| Error recoverer | `E → Result<T,F>` | "Is there a fallback recovery option?" |
| Reducer | `(A,T) → A` | "Fold item into accumulator" |

These types describe only **parameter and return shapes**; they do not prove a callback is pure.

### 2.1. Practical Rules

When passing a callback to a higher-order function, check:

1. Does it depend on values outside its inputs, such as `Date.now()` or a mutable cache?
2. Does it mutate arguments, nested objects, closed-over variables, or global state?
3. Can it throw exceptions or return a `Promise` unexpectedly for the API?
4. Must it be called **exactly once**, or can it tolerate re-invocation / out-of-order execution?
5. Does it handle edge values like `NaN`, `null`, or missing elements?
6. Does its result carry **domain meaning**, or is it merely a technical detail?

### 2.2. "A Callback Is a Function" Does Not Guarantee Purity

```ts
let inspected = 0;

const selected = [3, 5, 7].filter(value => {
  inspected++;              // Mutates external state.
  return value > 4;
});
```

The new array `selected` leaves the input untouched, yet `inspected` changes. This is a **side-effecting filter**; do not reason about it as a pure pipeline or freely alter traversal mechanics.

## 3. `filter`: Selecting Elements, Not Transforming Elements

`Array.prototype.filter` traverses the elements actually present in the array at traversal time under JavaScript semantics, invokes the predicate, and builds a new array from selected items.

```ts
type Product = Readonly<{
  sku: string;
  category: "BOOK" | "TOOL";
  priceCents: number;
  available: boolean;
}>;

const catalog: readonly Product[] = [
  { sku: "BOOK-A", category: "BOOK", priceCents: 12_000,
    available: true },
  { sku: "BOOK-B", category: "BOOK", priceCents: 9_000,
    available: false },
  { sku: "TOOL-A", category: "TOOL", priceCents: 20_000,
    available: true }
];

const availableBooks = catalog.filter(
  product => product.category === "BOOK" && product.available
);

// [{ sku: "BOOK-A", ... }]
```

### 3.1. The Result Is a New Array, Yet Elements Are Shared by Reference

```ts
const selected = catalog.filter(product => product.available);

console.log(selected !== catalog);        // true
console.log(selected[0] === catalog[0]);  // true
```

`filter` **does not deep-copy element objects**. If elements contain mutable fields and an external alias mutates them, both arrays observe the change. `Readonly<Product>` is only a static constraint and still depends on runtime data ownership.

### 3.2. When to Use `filter` vs. `map`?

- `filter`: decides **keep or drop**; output type typically stays `T[]`.
- `map`: transforms each element into a `U`; traversed/output positions depend on `map`'s contract.
- `flatMap`: turns one element into **0, 1, or many** results and flattens one level.
- `reduce`: folds multiple elements into a single result via an accumulator.

```ts
const prices = catalog
  .filter(product => product.available)
  .map(product => product.priceCents);

// [12000, 20000]
```

Splitting the two steps clarifies **selection criteria** vs. **computed values**.

### 3.3. `filter` Callbacks Receive Extra Parameters

Per JavaScript's array API, the predicate can receive:

```ts
array.filter((value, index, arrayReference) => {
  // ...
  return true;
});
```

However, depending on `index` or `arrayReference` can change results when the source is sorted or reused in another pipeline. For business rules depending only on `value`, write predicates taking only `value` for easier reuse and testing.

## 4. `some`, `every`, `find`, and `findIndex`: Four Different Questions

Not every question needs to allocate a filtered array.

| Method | Meaning | Result | Short-circuits? |
| --- | --- | --- | --- |
| `some(predicate)` | Does **at least one** element match? | `boolean` | Yes, on `true` |
| `every(predicate)` | Do **all** elements match? | `boolean` | Yes, on `false` |
| `find(predicate)` | What is the first matching element? | `T \| undefined` | Yes, once found |
| `findIndex(predicate)` | What is the index of the first match? | `number`, `-1` if none | Yes, once found |
| `filter(predicate)` | Which elements match? | `T[]` | Typically scans whole source |

```ts
const nums = [2, 4, 7, 10];

const hasOdd = nums.some(n => n % 2 !== 0);      // true
const allPositive = nums.every(n => n > 0);      // true
const firstOdd = nums.find(n => n % 2 !== 0);    // 7
const firstOddIndex = nums.findIndex(n => n % 2 !== 0); // 2
const allOdds = nums.filter(n => n % 2 !== 0);   // [7]
```

### 4.1. Short-Circuiting Is Part of Semantics

`some` stops once it sees `true`, and `every` stops once it sees `false`. Callbacks **after the stopping point may not run**.

Therefore, code like the following must not be used to count processed elements:

```ts
let seen = 0;

const exists = [10, 20, 30].some(value => {
  seen++;
  return value === 10;
});

// seen may be only 1 under this traversal.
```

If you need both to check and to collect all errors, early-stopping `every`/`some` **are not the right APIs** for validating while mutating an external error list.

### 4.2. Empty Sets: `every([])` Returns `true`

Logically:

\[
\forall x \in \varnothing,\ P(x) = true
\]

and:

\[
\exists x \in \varnothing,\ P(x) = false
\]

```ts
console.log([].every(() => false)); // true
console.log([].some(() => true));   // false
console.log([].find(() => true));   // undefined
```

This is *vacuous truth* (true trivially because there is no counterexample), not a bug.

If requirements say "there is at least one line and every line is valid," check **both conditions**:

```ts
function nonEmptyAndAllValid<T>(
  values: readonly T[],
  predicate: (item: T) => boolean
): boolean {
  return values.length > 0 && values.every(predicate);
}
```

### 4.3. `find` Returning `undefined` Can Be Ambiguous

```ts
const values: Array<number | undefined> = [undefined, 1];

const found = values.find(value => value === undefined);

// found === undefined, even though a matching element was actually found.
```

When `undefined` can be a valid element value, to distinguish "not found" from "found `undefined`," use `findIndex` and check `index !== -1`, or use an `Option`/`Result` type with explicit branches.

## 5. Composing Predicates with `and`, `or`, `not`

Instead of repeating conditions everywhere, build higher-order functions that return new predicates.

```ts
type Predicate<T> = (value: T) => boolean;

function and<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value => predicates.every(predicate => predicate(value));
}

function or<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value => predicates.some(predicate => predicate(value));
}

function not<T>(predicate: Predicate<T>): Predicate<T> {
  return value => !predicate(value);
}

const positive: Predicate<number> = n => n > 0;
const even: Predicate<number> = n => n % 2 === 0;

const positiveAndEven = and(positive, even);

console.log([3, 4, -2, 6].filter(positiveAndEven)); // [4, 6]
console.log([3, 4, -2, 6].filter(not(even)));       // [3]
```

### 5.1. Value-Level Logic Laws

When predicates are pure and always return booleans:

\[
and(p,q)(x)=p(x)\land q(x)
\]

\[
or(p,q)(x)=p(x)\lor q(x)
\]

\[
not(not(p))(x)=p(x)
\]

And:

\[
and() = true,\qquad or() = false
\]

because `every` on an empty predicate list returns `true` and `some` returns `false`.

### 5.2. Short-Circuiting Still Happens Inside Combinators

In `and(p,q)`, if `p(x)` is false, `q(x)` may not be called. If `q` logs or emits events, changing predicate order alters observable behavior. Commutativity laws such as:

\[
and(p,q)\equiv and(q,p)
\]

are safe **by value** only when predicates have no order- or count-sensitive side effects.

### 5.3. Domain-Meaningful Naming

```ts
const isBook = (p: Product) => p.category === "BOOK";
const isAvailable = (p: Product) => p.available;
const affordable = (limitCents: number) =>
  (p: Product) => p.priceCents <= limitCents;

const sellableBook = and(
  isBook,
  isAvailable,
  affordable(15_000)
);
```

A named predicate `sellableBook` tells maintainers the **intent**; individual simple parts can still be tested independently. However, **validate prices first** before applying affordability checks so invalid data cannot slip through as valid goods.

## 6. A Proper Filtering Pipeline Separates Validation from Selection

Suppose product data from an API contains negative prices or `NaN`. If you write only:

```ts
const cheap = products.filter(p => p.priceCents <= 15_000);
```

a price of `-1` also satisfies "cheaper than 15,000." That is likely a business bug because **"valid price" and "within budget" are two distinct rules**.

A clean pipeline:

```text
Raw input
   ↓ parse / runtime validation
Valid products + validation errors
   ↓ filter by user criteria
Selected products
   ↓ sort by valid comparator
Sorted results
   ↓ format / paginate
Output
```

### 6.1. Do Not Arbitrarily Turn Errors into `false`

If a row lacks a price, "skipping that row" can make the UI look normal while **silently dropping data**. For data imports, report which rows failed. For temporary display filters, you might choose to drop invalid items—but only **explicitly per contract**, never swallowing errors unconditionally.

### 6.2. Step Order Must Match Requirements

If only a few products are needed from a huge list, usually:

```text
validate → filter → sort
```

makes more sense than:

```text
validate → sort all → filter
```

because sorting fewer items reduces cost. Yet if the algorithm uses complex ranking/windowing or filters depend on sorted position, changing order **can change semantics**.

## 7. `sort` Accepting a Comparator: A Higher-Order Function That Mutates Arrays

`Array.prototype.sort` accepts a comparator:

```ts
type Comparator<T> = (left: T, right: T) => number;
```

Convention:

- **Negative** result: `left` comes before `right`.
- **Positive** result: `left` comes after `right`.
- **Zero**: treat both elements as equal **for ordering comparison**.

Numeric sort example:

```ts
const nums = [20, 3, 100];

nums.sort((a, b) => a - b);

console.log(nums); // [3, 20, 100]
```

### 7.1. Without a Comparator, Numbers Can Be Sorted as Strings

```ts
const nums = [20, 3, 100];

nums.sort();

console.log(nums); // [100, 20, 3]
```

On a number array, the default comparator compares as **strings**, so this order is usually not the desired numeric ordering.

### 7.2. `sort` Mutates the Receiver Array

```ts
const input = [9, 2, 7];
const alias = input;

const sorted = input.sort((a, b) => a - b);

console.log(alias);          // [2, 7, 9]
console.log(sorted === input); // true
```

If `input` is shared state or owned by the caller, `sort` is a **side effect through aliasing**.

### 7.3. Value-Style Sorting

```ts
function sortedCopy<T>(
  values: readonly T[],
  compare: Comparator<T>
): T[] {
  const copy = [...values];
  copy.sort(compare);
  return copy;
}

const input = [9, 2, 7];
const output = sortedCopy(input, (a, b) => a - b);

// input  = [9, 2, 7]
// output = [2, 7, 9]
```

Here `sort`'s mutation occurs solely on a **private newly allocated array**. With a pure comparator and stable elements, this is a sound implementation for a value-pure transformation.

### 7.4. `toSorted` When Supported by the Environment

Modern JavaScript provides `toSorted`, returning a new array without mutating input:

```ts
const result = [9, 2, 7].toSorted((a, b) => a - b);
```

Check your **runtime**, TypeScript `target`/`lib`, and project compatibility requirements. If unavailable, `[...values].sort(compare)` is the standard idiom.

## 8. Comparators Must Obey Consistency Laws

A comparator is not an arbitrary number-returning function. Sorting algorithms require it to express a **consistent ordering relation**.

For comparator `cmp(a,b)`:

1. **Reflexivity:** `cmp(a,a) = 0`.
2. **Sign antisymmetry:** the sign of `cmp(a,b)` is opposite the sign of `cmp(b,a)`.
3. **Transitivity:** if `a` comes before `b` and `b` comes before `c`, then `a` must come before `c`.
4. **Consistency:** the same pair during a sort must give the same result; do not read clocks, RNG, or mutable globals.
5. **Equivalence classes:** returning `0` for multiple items must have clear meaning, especially for secondary keys.

### 8.1. Sign-Explicit Numeric Comparator

```ts
function compareNumbers(a: number, b: number): number {
  return a < b ? -1 : a > b ? 1 : 0;
}
```

This avoids relying directly on subtraction over huge numeric ranges, yet **is valid as a standard ordering only when data is validated as finite numbers without `NaN`**.

With `NaN`:

```ts
console.log(NaN < 10); // false
console.log(NaN > 10); // false
```

The function above returns `0` as if `NaN` equals `10`, which is unsuitable if a total order is needed. **Reject invalid data** or define a comparator with an explicit policy placing `NaN` first/last.

### 8.2. Never Use a Boolean-Returning Comparator

```ts
// Broken contract: returns boolean instead of negative/0/positive.
const badCompare = (a: number, b: number) => a > b;
```

JavaScript can coerce `true` to `1` and `false` to `0` in untyped contexts, losing the negative case and breaking antisymmetry. TypeScript with `Comparator<number>` catches this at compile time.

### 8.3. Comparators Relying on Hidden State

```ts
let ascending = true;

const unstable = (a: number, b: number) =>
  ascending ? a - b : b - a;
```

If `ascending` flips while `sort` is invoking the comparator, the same `(a,b)` pair can return conflicting results. Capture the choice **before** sorting:

```ts
function numericComparator(
  ascending: boolean
): Comparator<number> {
  return ascending
    ? (a, b) => compareNumbers(a, b)
    : (a, b) => compareNumbers(b, a);
}
```

Order selection state is passed explicitly when constructing the comparator.

### 8.4. Testing Comparators Over Triples

For a sample set `[1,2,3,4]`, you can check all triples:

```ts
for (const a of values) {
  for (const b of values) {
    for (const c of values) {
      if (cmp(a, b) <= 0 && cmp(b, c) <= 0) {
        check(cmp(a, c) <= 0, "Comparator not transitive");
      }
    }
  }
}
```

This is an **illustrative test**, not a proof for every value in an infinite domain.

## 9. Multi-Key Sorting: Comparator Composition and Tie-Breaking

Suppose we want to sort products by:

1. Ascending price.
2. If prices tie, ascending SKU.

Two comparators:

```ts
type Comparator<T> = (left: T, right: T) => number;

const byPrice: Comparator<Product> = (a, b) =>
  a.priceCents < b.priceCents ? -1 :
  a.priceCents > b.priceCents ? 1 : 0;

const bySku: Comparator<Product> = (a, b) =>
  a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0;

function thenBy<T>(
  first: Comparator<T>,
  second: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const primary = first(a, b);
    return primary !== 0 ? primary : second(a, b);
  };
}

const byPriceThenSku = thenBy(byPrice, bySku);
```

`thenBy` is a higher-order function: **it accepts two comparators and returns a new comparator**.

### 9.1. Why Are Tie-Breakers Needed?

If two products share the same price, `byPrice` returns `0`. By standard JavaScript since ECMAScript 2019, `Array.prototype.sort` must be **stable**: elements comparing equal keep their original relative order.

That does not mean the output is independent of input order. If you need a deterministic display order across two inputs containing the same products in different initial orders, add a secondary key such as SKU.

### 9.2. String Comparators and Locales

`a.sku < b.sku` sorts using JavaScript's default string comparison (based on UTF-16 code units). When natural language ordering is needed for Vietnamese names, use `Intl.Collator` with explicit locale and options:

```ts
const collator = new Intl.Collator("vi", {
  sensitivity: "base",
  numeric: true
});

const byVietnameseName: Comparator<{ name: string }> =
  (a, b) => collator.compare(a.name, b.name);
```

Collation depends on locale/ICU; standardize environments if sort outputs must match identically across deployments. Never use locale-dependent ordering as a unique storage key when the system requires a canonical order.

### 9.3. Composing Comparators Does Not Mutate Inputs

`thenBy` does not traverse data; it only builds a comparator. `sort` or `sortedCopy` performs element comparisons later. Separating **order definition** from the **sorting operation** lets you test comparators without building large lists.

## 10. Filter Then Sort: A Complete Domain-Level Example

An e-commerce use case:

> Display available books priced at most 15,000 cents, sorted by price then SKU.

```ts
type Product = Readonly<{
  sku: string;
  category: "BOOK" | "TOOL";
  priceCents: number;
  available: boolean;
}>;

function catalogForDisplay(
  products: readonly Product[],
  maxPriceCents: number
): Product[] {
  const eligible = products.filter(product =>
    product.category === "BOOK"
    && product.available
    && product.priceCents <= maxPriceCents
  );

  // eligible is a fresh array, so sort mutates only a local builder.
  eligible.sort((a, b) =>
    a.priceCents < b.priceCents ? -1 :
    a.priceCents > b.priceCents ? 1 :
    a.sku < b.sku ? -1 :
    a.sku > b.sku ? 1 : 0
  );

  return eligible;
}
```

### 10.1. Why Is `eligible.sort` Acceptable Here?

`filter` allocates a fresh array owned by this call. No external reference points to `eligible` before the function returns, so sorting is a **controlled local mutation**. This differs from calling `products.sort` on the caller's array.

### 10.2. Preconditions to Treat the Transformation as Pure

- `products` and element objects are not mutated by callbacks.
- `maxPriceCents` is an input, not fetched from a hidden mutable singleton.
- Data has already passed appropriate numeric/shape validation.
- The comparator is deterministic and does not log or update external state.
- No reference to `eligible` leaks while it is being constructed.
- Output equality is evaluated by **value per contract**, without requiring identical array references across calls.

### 10.3. When Should You Extract Helpers?

If the filter has many independent rules or the comparator is reused across screens, extracting `isEligibleBook` and `byPriceThenSku` allows isolated testing. If it is a short one-off snippet, keeping it inside one well-named function can be just as maintainable.

## 11. Condition Checking: From Simple Booleans to Meaningful Validation

A predicate normally returns `boolean`:

```ts
const hasPositiveQuantity = (
  line: { quantity: number }
): boolean => line.quantity > 0;
```

Yet for input forms, `false` does not explain **why it failed**. Distinguish:

- **Selection:** should this item be included for display?
- **Validation:** does this data meet the contract, and if not, which error occurred?
- **Authorization:** does the user have permission to perform this action?
- **Consistency check:** do multiple related fields satisfy an invariant?

Using the same boolean predicate for everything loses error information.

### 11.1. Checking All Items with `every`

```ts
const allPositive = lines.every(
  line => line.quantity > 0
);
```

This is efficient when only a **boolean answer** is needed and per-line failure details are unnecessary.

### 11.2. Finding the First Error with `find`

```ts
const firstInvalid = lines.find(
  line => line.quantity <= 0
);

if (firstInvalid !== undefined) {
  // Can report details of the invalid line.
}
```

If element values can legitimately be `undefined`, use `findIndex` or an unambiguous result type.

### 11.3. Collecting All Errors Requires a Different Traversal

To display **every error** across multiple fields, `flatMap` works well:

```ts
type Issue = Readonly<{
  code: "INVALID_PRICE" | "INVALID_QUANTITY";
  index: number;
}>;

function issuesOfLine(
  line: { priceCents: number; quantity: number },
  index: number
): Issue[] {
  const issues: Issue[] = [];

  if (!Number.isSafeInteger(line.priceCents)
      || line.priceCents < 0) {
    issues.push({ code: "INVALID_PRICE", index });
  }

  if (!Number.isSafeInteger(line.quantity)
      || line.quantity <= 0) {
    issues.push({ code: "INVALID_QUANTITY", index });
  }

  return issues;
}

const issues = lines.flatMap(issuesOfLine);
```

Here mutation happens strictly on a **local `issues` array per call**. It only constructs error data and writes no external state.

## 12. Two Validation Strategies: Fail-Fast vs. Accumulate

Depending on the use case, either stop at the first error or collect all errors.

### 12.1. Fail-Fast

```text
validate A ── error ──> stop
           └─ valid ──> validate B ── error ──> stop
                                   └─ valid ──> continue
```

Useful when:

- Later steps depend on earlier results.
- Further checks cannot run safely on invalid data.
- A single error suffices to reject the request.
- Short-circuiting saves significant cost.

### 12.2. Accumulate

```text
validate A ──> issues A
validate B ──> issues B
validate C ──> issues C
                  ↓
            concat issues
```

Useful when:

- Forms need to highlight all invalid fields at once.
- CSV imports need to report multiple invalid rows.
- Checks are independent and do not require prior steps to succeed.

### 12.3. Do Not Accumulate Dependent Errors on Unsafe Inputs

If parsing a date fails, do not keep calling duration calculations on a non-existent date. Separate clearly:

- The parse/shape validation layer can **accumulate independent errors**.
- The business logic layer depending on validated values can **fail-fast** when a precondition is unmet.

### 12.4. Strategy Selection Examples

| Scenario | Usually sensible approach | Reason |
| --- | --- | --- |
| Registration form, independent fields | Accumulate | User fixes everything in one pass |
| Parsed JSON must be an object | Initial fail-fast | Cannot read fields when shape is wrong |
| Multi-step dependent payment pipeline | Fail-fast / `Result` | Do not compute over invalid data |
| Importing 10,000 independent rows | Accumulate per row | Complete error report |
| Checking permission to show a button | Boolean predicate | UI only needs yes/no; backend still enforces auth |
| Checking if an empty list is valid | Explicit nonempty check | `every([])` can mislead |

## 13. Runtime Checks Differ from Static Type Checks

In TypeScript, a signature:

```ts
function process(product: Product): number {
  return product.priceCents;
}
```

does not prove that data coming from JSON/HTTP **actually** conforms to `Product` at runtime. Type annotations are erased when compiled to JavaScript.

### 13.1. Type Guards Are Predicates with Type-Level Meaning

```ts
function isString(value: unknown): value is string {
  return typeof value === "string";
}

const values: readonly (string | number)[] = [
  "A", 10, "B", 20
];

const names: string[] = values.filter(
  (value): value is string => typeof value === "string"
);

// names = ["A", "B"]
```

The return type `value is string` allows TypeScript to **narrow types** after `filter`. Still, a type guard can be buggy; the compiler trusts your declaration rather than proving your logic.

### 13.2. Decode `unknown` Before Running Domain Logic

```ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}
```

Then validate each field individually. Never cast `JSON.parse(raw) as Product` and treat it as validated. Type assertions can hide missing fields, `NaN`, or negative prices.

### 13.3. Type Guards Can Also Have Side Effects

```ts
let calls = 0;

function questionableGuard(
  value: unknown
): value is string {
  calls++;
  return typeof value === "string";
}
```

The function satisfies the type-guard signature yet mutates external state. **Type shape** and **purity** are separate concerns.

## 14. Error-Carrying Outcomes as Data: `Result<T,E>`

A computation can fail for **expected reasons**. Instead of returning `null` or throwing exceptions for every failure, represent it as:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Example parsing quantity:

```ts
function parseQuantity(
  value: number
): Result<number, "INVALID_QUANTITY"> {
  if (!Number.isSafeInteger(value) || value <= 0) {
    return failure("INVALID_QUANTITY");
  }

  return success(value);
}
```

In TypeScript, `Result` is a **discriminated union**. Checking `result.ok` narrows to the branch holding `value` or `error`.

### 14.1. `Result` Makes Errors Explicit

```ts
const quantity = parseQuantity(0);

if (!quantity.ok) {
  console.log(quantity.error); // "INVALID_QUANTITY"
}
```

Note that this log is an effect in the **presentation/execution layer**, not inside `parseQuantity`.

### 14.2. `Result` Differs from `Option`

- `Option<T>`/`Maybe<T>` expresses **presence or absence of a value**, without necessarily carrying an error cause.
- `Result<T,E>`/`Either<E,T>` expresses **success or failure with error data**.

Use `Option` for a lookup finding nothing when "not found" is normal. Use `Result` when callers need to know **the error type and how to recover**.

### 14.3. Error Types Should Carry Actionable Information

```ts
type QuantityError = Readonly<{
  code: "INVALID_QUANTITY";
  field: "quantity";
  supplied: number;
}>;
```

For sensitive data, do not always include `supplied` in errors/logs. Choose the detail level matching security and API requirements.

## 15. `mapResult`: Transforming the Success Branch, Preserving Errors

Higher-order function:

\[
mapResult : (Result<A,E>,\ A\rightarrow B)\rightarrow Result<B,E>
\]

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? success(transform(result.value))
    : result;
}
```

Example:

```ts
const quantity: Result<number, string> = success(3);

const label = mapResult(
  quantity,
  value => "Quantity: " + value
);

// Success("Quantity: 3")
```

When the input is `Failure`, `transform` **is not called**. This behaves like short-circuiting for a computation with an error channel.

### 15.1. Do Not Confuse with `Array.map`

- `Array.map` transforms **every element** of a collection.
- `mapResult` transforms **only the success value**, leaving error data untouched.

Both illustrate **Functor**: preserving structure/context while mapping values at valid positions.

### 15.2. Laws Understood by Value

For pure functions `f` and `g`:

\[
mapResult(r,\ identity) \equiv r
\]

\[
mapResult(mapResult(r,f),g)
\equiv mapResult(r,g\circ f)
\]

Here `≡` denotes **equivalence of value and error branch per contract**, not requiring both expressions to return the same object reference. If callbacks log, throw, or read hidden state, whole-program observable laws must be re-examined.

## 16. `flatMapResult`: Composing Computations That Can Fail

If a callback returns **another `Result`**, plain `mapResult` produces nested contexts:

```text
Result<A,E>
  --mapResult(A -> Result<B,E>)-->
Result<Result<B,E>,E>
```

We usually want a flattened result:

```text
Result<A,E>
  --flatMapResult(A -> Result<B,E>)-->
Result<B,E>
```

Implementation:

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? transform(result.value)
    : result;
}
```

Pricing flow example:

```ts
function validatedPrice(
  cents: number
): Result<number, string> {
  return Number.isSafeInteger(cents) && cents >= 0
    ? success(cents)
    : failure("INVALID_PRICE");
}

function discountedPrice(
  cents: number,
  percent: number
): Result<number, string> {
  if (!Number.isSafeInteger(cents) || cents < 0
      || !Number.isInteger(percent)
      || percent < 0 || percent > 100) {
    return failure("INVALID_INPUT");
  }

  const scaled = cents * percent;

  if (!Number.isSafeInteger(scaled)) {
    return failure("OVERFLOW");
  }

  const reduction = Math.floor(scaled / 100);
  return success(cents - reduction);
}

const checked: Result<number, string> = validatedPrice(12_000);

const finalPrice = flatMapResult(
  checked,
  cents => discountedPrice(cents, 10)
);

// Success(10800)
```

### 16.1. Fail-Fast Mechanism

If `validatedPrice` returns `Failure("INVALID_PRICE")`, `discountedPrice` does not run. Errors are **propagated explicitly**, preventing further calculation on invalid data.

### 16.2. Connection to Monads

`flatMap`/`bind` composes computations **returning the same context type**, here `Result<_,E>` with fixed error type `E`. Monad laws—left identity, right identity, and associativity—help reason about composition order **when callbacks are pure** and outcomes are compared by value.

Beginners do not need to implement a general typeclass hierarchy to benefit from the simple rule: *"On success, run the next step; on error, keep the error."*

### 16.3. Do Not Force Every Check into `flatMap`

For two very short validation branches, `if (!result.ok) return result` can be easier for the current team to read and debug. Use combinators when they **meaningfully cut duplication** and their contract is familiar.

## 17. `mapError` and Error Recovery: Handling the Failure Channel Responsibly

A `Result` has two channels: **value** and **error**. `mapResult` transforms the value; `mapError` transforms the error.

```ts
function mapError<A, E, F>(
  result: Result<A, E>,
  transformError: (error: E) => F
): Result<A, F> {
  return result.ok
    ? result
    : failure(transformError(result.error));
}
```

Example:

```ts
type DomainError =
  | Readonly<{ code: "INVALID_PRICE" }>
  | Readonly<{ code: "OVERFLOW" }>;

function toDomainError(message: string): DomainError {
  return message === "OVERFLOW"
    ? { code: "OVERFLOW" }
    : { code: "INVALID_PRICE" };
}

const checked: Result<number, string> =
  failure("INVALID_PRICE");

const domainResult = mapError(
  checked,
  toDomainError
);
```

### 17.1. Do Not Collapse All Errors into One Generic Code

```ts
mapError(result, () => ({ code: "UNKNOWN" }));
```

can obscure the root cause. Masking details may be necessary at an **API boundary to protect internals**, yet the system should still preserve correlation IDs / secure logs for investigation.

### 17.2. Recovery Is a Business Decision

A recovery function has the shape:

\[
recover : (Result<T,E>,\ E\rightarrow Result<T,F>)
\rightarrow Result<T,F>
\]

```ts
function recover<A, E, F>(
  result: Result<A, E>,
  handler: (error: E) => Result<A, F>
): Result<A, F> {
  return result.ok ? result : handler(result.error);
}
```

If a product lacks a valid price, **return an error** rather than defaulting its price to `0`. Using defaults requires an explicit contract:

```text
"No promo code" → can default to 0% discount
"Negative product price" → must never silently become 0
"Lost connection to price store" → must never assume last cached price is still valid
```

### 17.3. Expected Errors Differ from Programming/Infrastructure Exceptions

`Result` typically models **expected domain failures**. Do not catch every exception and label it `"INVALID_USER_INPUT"`; that can hide bugs, infrastructure failures, cancellation, or resource exhaustion.

## 18. Exceptions, Parsing, and Sync/Async Boundaries

Sometimes APIs like `JSON.parse` **throw exceptions** on malformed input. Expected parse failures can be turned into a `Result` at the boundary:

```ts
function tryCatch<T, E>(
  action: () => T,
  onError: (error: unknown) => E
): Result<T, E> {
  try {
    return success(action());
  } catch (error: unknown) {
    return failure(onError(error));
  }
}

function parseJson(text: string): Result<unknown, string> {
  return tryCatch<unknown, string>(
    () => JSON.parse(text) as unknown,
    () => "INVALID_JSON"
  );
}
```

### 18.1. Watch the Catch Scope

`tryCatch` above catches **any** synchronous exception thrown by `action`; use it around operations with clear throw contracts like `JSON.parse`, not wrapped around entire services to declare all crashes as bad user input.

### 18.2. `tryCatch` Does Not Catch Promise Rejections

```ts
const wrong = tryCatch(
  () => fetch("/products"), // Returns a Promise, not awaited.
  () => "NETWORK_FAILED"
);
```

For `Promise`s, async failures occur after `action` has returned. Use an `async` function with `await` and explicit retry/cancellation policies, or abstractions like `TaskEither` if your team already uses such a library.

### 18.3. UI Error Boundaries Do Not Replace Validation

An error boundary can keep the UI from crashing, yet must not replace validation rules for prices, quantities, or permissions. **System fault tolerance and business data correctness** are two distinct concerns.

## 19. Separating Valid Data from Errors: Do Not Confuse "Filtered Out" with "Invalid"

Suppose 1,000 product rows are imported. There are three distinct states:

- Rows **valid and selected** by the filter.
- Rows **valid yet unselected** (for instance, out of stock).
- Rows **invalid** due to missing SKU or negative price.

If you use a combined predicate:

```ts
const output = rows.filter(
  row => row.priceCents >= 0 && row.available
);
```

dropped rows could be **out of stock** or **invalid data**; the information to distinguish them is lost.

### 19.1. A Two-Bucket Pipeline

```ts
type ValidationIssue = Readonly<{
  code: "INVALID_PRICE" | "INVALID_SKU";
  index: number;
}>;

type Validated<T> = Readonly<{
  valid: readonly T[];
  issues: readonly ValidationIssue[];
}>;
```

While validating each row, push valid rows into `valid` and errors into `issues`. Then filter and sort `valid`.

### 19.2. Partitioning with `reduce`/`fold`

```ts
function partitionResults<T, E>(
  outcomes: readonly Result<T, E>[]
): Readonly<{ values: readonly T[]; errors: readonly E[] }> {
  const values: T[] = [];
  const errors: E[] = [];

  for (const result of outcomes) {
    if (result.ok) values.push(result.value);
    else errors.push(result.error);
  }

  return { values, errors };
}
```

Even though implemented with a loop and local mutable builders, the function **does not mutate inputs** or external state when input values are stable. It could be written with `reduce` though not required; this shows why functional style is about **semantics and effect boundaries**, not merely syntax.

### 19.3. When Is Fail-Fast Still Right?

If a transaction requires **all** rows to be valid before committing, you can accumulate errors for display while ensuring the final business outcome **rejects the entire batch** whenever `issues` is non-empty. "Being able to accumulate errors" does not mean "allowing partial processing of valid rows."

## 20. `async` Callbacks in Filtering and Sorting: A Major Trap

JavaScript's array `filter`, `some`, `every`, `find`, and `sort` expect **synchronous** callbacks under their standard contracts. Returning `Promise<boolean>` does not make them `await` automatically.

### 20.1. Wrong: `filter(async predicate)`

```ts
async function isEligibleFromServer(
  id: string
): Promise<boolean> {
  // Hypothetical external API call.
  return id.length > 0;
}

const ids = ["A", "", "B"];

const wrong = ids.filter(async id =>
  await isEligibleFromServer(id)
);
```

The callback returns a **Promise**, which is a truthy object. `filter` does not wait for the Promise to resolve to a boolean; the result can keep even failing items. TypeScript may not catch every instance of this, because the callback returns a value checked for truthiness.

### 20.2. Right: Resolve Promises First, Then Filter

```ts
async function filterAsync<T>(
  values: readonly T[],
  predicate: (value: T) => Promise<boolean>
): Promise<T[]> {
  const decisions = await Promise.all(values.map(predicate));

  return values.filter((_, index) => decisions[index]);
}

const chosen = await filterAsync(
  ids,
  isEligibleFromServer
);

// ["A", "B"]
```

`Promise.all` returns `decisions` in **input order**, even when individual calls settle in a different order.

### 20.3. Yet `Promise.all` Is Not the Answer for Every Workload

- It can launch **many concurrent requests**, overwhelming providers.
- One rejected Promise rejects `Promise.all`; already-started tasks are not automatically canceled.
- To bound concurrency, use a semaphore, worker pool, or suitable library.
- To **collect all errors**, consider `Promise.allSettled` and an error-classification policy.
- I/O callbacks are **impure**; manage retries, idempotency, and logging at effect boundaries.

### 20.4. `sort(async comparator)` Is Also Wrong

`sort` requires the comparator to return an **immediate `number`**. A `Promise<number>` has no ordering meaning to the sort engine. If ordering depends on fetched data, **fetch/cache the sort keys first**, then sort synchronously over a value-stable snapshot.

## 21. Side Effects, Short-Circuiting, Lazy Evaluation, and Composability

A synchronous pipeline can look very concise:

```ts
const result = products
  .filter(isAvailable)
  .map(toDisplayProduct)
  .sort(compareDisplayProducts);
```

Yet distinguish **declarative code** from **execution behavior**:

- Array `filter`/`map` usually run **eagerly**, right when invoked.
- `sort` mutates the array it is called on.
- `some`/`every`/`find` short-circuit per semantics.
- Lazy iterators/generators/streams may defer callbacks until a consumer pulls data.
- Promises/Tasks have their own execution timing; never assume from the name `map` that a callback is synchronous.

### 21.1. Side Effects in Predicates Cause Order Dependence

```ts
const audit: string[] = [];

const selected = products.filter(product => {
  audit.push(product.sku);
  return product.available;
});
```

If a refactor later switches to a lazy sequence or adds an earlier short-circuit, how many times `audit.push` runs can change. As a result, code **depends on callback invocation order** rather than solely on input contents.

### 21.2. Callbacks with Access to Mutable Objects

Even if an array is typed `readonly Product[]`, if elements contain `tags: string[]`, a callback can mutate them through another alias. Enforce **deep immutability/ownership** matching the contract, not just a type wrapper.

### 21.3. Referential Transparency Uses Value Equality

With pure callbacks, transformations can be composed or replaced by equivalent versions **by result**. Because JavaScript lets code compare `===` reference identity and observe allocations, do not claim different ways of building a new array share **the same reference**.

### 21.4. Do Not Put I/O Inside Comparators

A comparator can be called many times in an implementation-defined order. Sending requests, writing to a DB, or mutating a cache during comparison can fail and violate comparator laws. Compute **pure sort keys from snapshots** before sorting.

## 22. Performance and Trade-Offs When Using Many Higher-Order Functions

Filtering `n` elements usually takes $O(n)$ time, finding takes $O(n)$ worst-case, and general sorting usually takes $O(n \log n)$ with a valid comparator; engine details vary.

| Operation | Cost profile | Risks to evaluate |
| --- | --- | --- |
| `filter` | $O(n)$ scan, allocates result array | Allocation, shallow sharing |
| `some`/`every` | Early exit or $O(n)$ | Callbacks after stopping point do not run |
| `find` | $O(n)$ worst-case | Not found vs. `undefined` |
| `map` | $O(n)$ scan, allocates array | Effectful callbacks, overhead |
| `sort` | Typically $O(n \log n)$ | Mutates input, comparator can be expensive |
| `filter().map().sort()` | Multiple passes and allocations | Clear pipeline but creates intermediate arrays |
| `reduce` | $O(n)$ if callback is $O(1)$ | Accumulator, associativity, errors |
| `Promise.all(map(async))` | Depends on I/O and concurrency | Overload, rejections, cancellation |

### 22.1. Do Not Treat Big-O as an Absolute Measurement

For 10 elements, a `for` loop can be simpler than a multi-function pipeline, yet you cannot assume it is always faster across every JIT/runtime. On large datasets, intermediate array allocations, comparators, and memory locality can become significant.

### 22.2. Avoid Quadratic Algorithms from Nested HOFs

```ts
const result = items.filter(item =>
  allowedIds.some(id => id === item.id)
);
```

With `n` items and `m` allowed IDs, cost can be $O(nm)$. For large ID sets, building a `Set` beforehand and looking up typically performs better under good hashing:

```ts
const allowed = new Set(allowedIds);

const result = items.filter(item =>
  allowed.has(item.id)
);
```

Trade-off: allocating the `Set` and matching key equality semantics. Do not optimize prematurely when inputs are tiny and no real bottleneck exists.

### 22.3. Avoid Expensive Comparators

If a comparator repeatedly runs text processing, date parsing, or nested object lookups, call counts add up. You can use **decorate–sort–undecorate**: compute keys once, sort by keys, then extract values. Still evaluate memory overhead and tie-breaking.

### 22.4. Validate Before Benchmarking

Never compare a version skipping validation against one performing full error checks. Two solutions are comparable in performance only when sharing the **same contract, same inputs, and same scope of work**.

### 22.5. Measure Against Real Targets

Microbenchmarking a `filter` call does not replace API p95 latency when DB/network dominates total time. In real systems, evaluate throughput, allocation/GC, CPU, and concurrent load while maintaining correctness unit/integration tests.

## 23. Complete TypeScript Program: Filtering, Sorting, Validation, and Error Handling

This example brings the concepts together in a concrete scenario:

- Catalog contains valid products and several broken lines.
- Validate **all independent errors on every row**.
- Partition into valid products and an issues list.
- Filter available books within budget.
- Sort by ascending price, breaking ties by ascending SKU.
- Use `some`/`every` to inspect the catalog.
- Use `Result`, `flatMapResult`, `mapResult`, and `mapError` for fallible calculations.
- Decode JSON at the boundary from `unknown` with runtime checks.
- Verify that the input is neither sorted nor mutated by the pipeline.

Save everything into `HigherOrderCatalogDemo.ts`. Use TypeScript with `strict: true`, `target`/`lib` ES2020 or later. No external dependencies required:

```ts
type Category = "BOOK" | "TOOL";

type Product = Readonly<{
  sku: string;
  category: Category;
  priceCents: number;
  available: boolean;
  score: number;
}>;

type IssueCode =
  | "SKU_REQUIRED"
  | "INVALID_PRICE"
  | "INVALID_SCORE";

type ValidationIssue = Readonly<{
  code: IssueCode;
  index: number;
  sku: string;
}>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? success(transform(result.value))
    : result;
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? transform(result.value)
    : result;
}

function mapError<A, E, F>(
  result: Result<A, E>,
  transform: (error: E) => F
): Result<A, F> {
  return result.ok
    ? result
    : failure(transform(result.error));
}

type Predicate<T> = (value: T) => boolean;
type Comparator<T> = (a: T, b: T) => number;

function and<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value =>
    predicates.every(predicate => predicate(value));
}

function compareNumber(a: number, b: number): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareSku(a: Product, b: Product): number {
  return a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0;
}

function thenBy<T>(
  primary: Comparator<T>,
  secondary: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const first = primary(a, b);
    return first === 0 ? secondary(a, b) : first;
  };
}

const byPrice: Comparator<Product> = (a, b) =>
  compareNumber(a.priceCents, b.priceCents);

const byPriceThenSku = thenBy(byPrice, compareSku);

function validateProduct(
  product: Product,
  index: number
): Result<Product, readonly ValidationIssue[]> {
  const issues: ValidationIssue[] = [];

  if (product.sku.trim().length === 0) {
    issues.push({
      code: "SKU_REQUIRED",
      index,
      sku: product.sku
    });
  }

  if (!Number.isSafeInteger(product.priceCents)
      || product.priceCents < 0) {
    issues.push({
      code: "INVALID_PRICE",
      index,
      sku: product.sku
    });
  }

  if (!Number.isInteger(product.score)
      || product.score < 0
      || product.score > 10) {
    issues.push({
      code: "INVALID_SCORE",
      index,
      sku: product.sku
    });
  }

  return issues.length > 0
    ? failure(issues)
    : success(product);
}

function validateCatalog(
  input: readonly Product[]
): Readonly<{
  valid: readonly Product[];
  issues: readonly ValidationIssue[];
}> {
  const valid: Product[] = [];
  const issues: ValidationIssue[] = [];

  input.forEach((product, index) => {
    const result = validateProduct(product, index);

    if (result.ok) {
      valid.push(result.value);
    } else {
      issues.push(...result.error);
    }
  });

  return { valid, issues };
}

function inCategory(category: Category): Predicate<Product> {
  return product => product.category === category;
}

function priceAtMost(cents: number): Predicate<Product> {
  return product => product.priceCents <= cents;
}

const available: Predicate<Product> =
  product => product.available;

function displayBooks(
  validated: readonly Product[],
  maxPriceCents: number
): Product[] {
  const eligible = validated.filter(
    and(
      inCategory("BOOK"),
      available,
      priceAtMost(maxPriceCents)
    )
  );

  // eligible is a newly filtered array owned by this call.
  eligible.sort(byPriceThenSku);
  return eligible;
}

function discountedPrice(
  cents: number,
  percent: number
): Result<number, string> {
  if (!Number.isSafeInteger(cents) || cents < 0
      || !Number.isInteger(percent)
      || percent < 0 || percent > 100) {
    return failure("INVALID_INPUT");
  }

  const scaled = cents * percent;

  if (!Number.isSafeInteger(scaled)) {
    return failure("OVERFLOW");
  }

  const reduction = Math.floor(scaled / 100);
  return success(cents - reduction);
}

function tryCatch<T, E>(
  action: () => T,
  onError: (error: unknown) => E
): Result<T, E> {
  try {
    return success(action());
  } catch (error: unknown) {
    return failure(onError(error));
  }
}

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object"
    && input !== null
    && !Array.isArray(input);
}

function decodeProduct(input: unknown): Result<Product, string> {
  if (!isRecord(input)) {
    return failure("NOT_OBJECT");
  }

  const {
    sku,
    category,
    priceCents,
    available,
    score
  } = input;

  if (
    typeof sku !== "string" ||
    (category !== "BOOK" && category !== "TOOL") ||
    typeof priceCents !== "number" ||
    typeof available !== "boolean" ||
    typeof score !== "number"
  ) {
    return failure("INVALID_SHAPE");
  }

  // TypeScript has narrowed the types after runtime checks.
  return success({
    sku,
    category,
    priceCents,
    available,
    score
  });
}

function check(value: unknown, message: string): asserts value {
  if (!value) throw new Error(message);
}

function runDemo(): void {
  const input: readonly Product[] = [
    {
      sku: "BOOK-B",
      category: "BOOK",
      priceCents: 12_000,
      available: true,
      score: 9
    },
    {
      sku: "BOOK-A",
      category: "BOOK",
      priceCents: 12_000,
      available: true,
      score: 8
    },
    {
      sku: "TOOL-A",
      category: "TOOL",
      priceCents: 20_000,
      available: true,
      score: 10
    },
    {
      sku: "BOOK-OOS",
      category: "BOOK",
      priceCents: 9_000,
      available: false,
      score: 7
    },
    {
      sku: "BROKEN",
      category: "BOOK",
      priceCents: -1,
      available: true,
      score: 7
    },
    {
      sku: "",
      category: "TOOL",
      priceCents: 1_000,
      available: true,
      score: 11
    }
  ];

  const firstSku = input[0].sku;
  const originalOrder = input.map(p => p.sku).join("|");
  const checked = validateCatalog(input);

  check(checked.valid.length === 4,
    "Must have four valid products");
  check(checked.issues.length === 3,
    "Must have three validation issues");
  check(
    checked.issues.some(
      issue => issue.code === "INVALID_PRICE"
    ),
    "Must detect negative price"
  );

  const books = displayBooks(checked.valid, 15_000);

  check(books.length === 2, "Must select two books");
  check(books.map(p => p.sku).join(",") === "BOOK-A,BOOK-B",
    "Incorrect price/SKU order");

  // some/every and empty-set properties.
  check(checked.valid.some(available),
    "Must have at least one available product");
  check(
    checked.valid.every(p => p.priceCents >= 0),
    "Valid catalog must not have negative prices"
  );
  check([].every(() => false),
    "every on empty array must be true");
  check(![].some(() => true),
    "some on empty array must be false");

  const firstBook = books.find(p => p.sku === "BOOK-A");
  check(firstBook !== undefined, "Must find BOOK-A");

  // Do not mutate input or the order of the validated collection.
  check(input[0].sku === firstSku, "Mutated first line");
  check(input.map(p => p.sku).join("|") === originalOrder,
    "Sorted input");
  check(checked.valid[0].sku === "BOOK-B",
    "Sorted shared valid list");

  // Result: validate and calculate discount.
  const base: Result<number, string> = success(12_000);
  const discounted = flatMapResult(
    base,
    cents => discountedPrice(cents, 10)
  );
  check(discounted.ok && discounted.value === 10_800,
    "Wrong discounted price");

  const labelled: Result<string, string> = mapResult(
    discounted,
    cents => cents + " cents"
  );
  check(labelled.ok && labelled.value === "10800 cents",
    "Wrong mapResult");

  const invalidDiscount = discountedPrice(12_000, 150);
  const annotated = mapError(
    invalidDiscount,
    message => "DISCOUNT_" + message
  );
  check(!annotated.ok
    && annotated.error === "DISCOUNT_INVALID_INPUT",
    "Wrong mapError");

  // Parse JSON: from unknown through runtime decoder.
  const json =
    '{"sku":"BOOK-Z","category":"BOOK",'
    + '"priceCents":8000,"available":true,"score":5}';

  const parsed: Result<unknown, string> =
    tryCatch(
      (): unknown => JSON.parse(json),
      () => "INVALID_JSON"
    );

  const decoded = flatMapResult(parsed, decodeProduct);

  check(decoded.ok && decoded.value.sku === "BOOK-Z",
    "Failed to decode valid JSON");

  const badJson: Result<unknown, string> = tryCatch(
    (): unknown => JSON.parse("{not json"),
    () => "INVALID_JSON"
  );

  check(!badJson.ok && badJson.error === "INVALID_JSON",
    "Invalid JSON must report error");

  console.log("PASS: filter, sort, validation, Result and errors");
  console.log("Selected: " + books.map(p => p.sku).join(", "));
  console.log("Issues: " + checked.issues.length);
}

runDemo();
```

Expected output:

```text
PASS: filter, sort, validation, Result and errors
Selected: BOOK-A, BOOK-B
Issues: 3
```

### 23.1. What the Program Demonstrates

- **Callbacks as behavioral data:** `and` takes predicates; `thenBy` takes comparators.
- **Filtering differs from validation:** two invalid products are recorded separately in `issues`; the out-of-stock book is merely excluded from display results.
- **Comparator with tie-breaking:** two books of equal price get a deterministic SKU order.
- **Controlled mutation:** `sort` mutates only the fresh array created by `filter`, leaving `input` and `checked.valid` untouched.
- **Short-circuiting and empty sets:** `some`/`every` obey their contracts.
- **Error-as-data:** `flatMapResult` propagates failures; `mapError` transforms error presentation.
- **Boundary decoding:** `unknown` values undergo shape checks before use as `Product`.

### 23.2. Intentional Limitations

- `Product` uses primitive fields; the example does not handle nested mutable objects.
- `decodeProduct` validates **shape**, while domain rules like non-negative price / valid score live in `validateProduct`. For real JSON, follow decoding with domain validation.
- `Readonly` does not freeze arrays/objects at runtime; caller data must stay stable during computation.
- No real I/O occurs. `console.log` lives solely in `runDemo`, outside pure transformations.
- No benchmarks are run; performance claims must rely on proper measurement.
- `tryCatch` here catches only synchronous exceptions and does not handle Promise rejections or cancellation.
- The program shows both fail-fast via `Result` and error accumulation via a local builder; they have **different contracts** and must not be mixed carelessly.

## 24. Testing Laws and Common Edge Cases

A solid testing strategy checks both **outputs** and **callback contracts**.

### 24.1. Testing Predicates and Filtering

```ts
const positive = (x: number) => x > 0;
const even = (x: number) => x % 2 === 0;

check(
  [1, 2, 3, 4].filter(and(positive, even)).join(",") === "2,4",
  "Incorrect and"
);

check(
  [1, 2, 3].filter(not(positive)).length === 0,
  "Incorrect not"
);
```

### 24.2. Testing Empty Sets and Short-Circuiting

```ts
check([].every(() => false) === true, "every([])");
check([].some(() => true) === false, "some([])");
check([].find(() => true) === undefined, "find([])");

let calls = 0;
const found = [1, 2, 3].some(value => {
  calls++;
  return value === 1;
});

check(found && calls === 1, "some must short-circuit");
```

The counter inside the callback is a side effect in **test code**, not an example of a pure predicate. It verifies API semantics, yet should never become business logic relying on invocation counts.

### 24.3. Testing Comparators

Over a small set of elements, verify:

- `cmp(a,a) === 0`.
- Sign of `cmp(a,b)` opposes sign of `cmp(b,a)`.
- If `cmp(a,b) <= 0` and `cmp(b,c) <= 0`, then `cmp(a,c) <= 0`.
- Items with equal prices sort by SKU.
- Sorting leaves the input array unchanged.
- All compared prices are validated, with no `NaN`.

### 24.4. Testing Filter Laws by Value

For pure predicates:

\[
filter(true, xs)\equiv xs
\]

\[
filter(false, xs)\equiv []
\]

\[
filter(p, filter(q, xs))
\equiv filter(x\mapsto p(x)\land q(x), xs)
\]

The left side applies `q` first and then `p`; if callbacks have side effects, observable counts and order can differ from the single-pass expression.

### 24.5. Testing `Result` Laws

For pure functions and `Result` compared by value:

```text
mapResult(success(x), identity) == success(x)
mapResult(failure(e), f)         == failure(e)
flatMapResult(success(x), f)     == f(x)
flatMapResult(failure(e), f)     == failure(e)
```

Write unit tests confirming **callbacks are not invoked on error branches**, especially when callbacks are expensive or can throw.

### 24.6. Testing That Error Data Is Not Dropped

When validating multiple rows:

```text
[valid, invalidPrice, valid, invalidSku]
      ↓
valid.length = 2
issues contains the exact errors of the 2 invalid rows
```

Do not assume `issues.length` equals the invalid row count if one row can carry **multiple independent errors**.

## 25. Common Confusions

1. **"A higher-order function is just a function with many parameters."** False: it takes/returns **functions**.
2. **"Using `filter` makes code automatically pure."** No: predicates can have side effects.
3. **"`filter` deep-copies every element."** False: the new array usually shares element references.
4. **"`map` always mutates input data."** No: `Array.map` itself builds a new array; callbacks might cause their own side effects.
5. **"`some` checks every element."** No: it stops on the first matching element.
6. **"`every([])` must be false because there are no valid elements."** False: `every` on an empty array is `true`; nonempty must be checked separately.
7. **"`find` returning `undefined` always means not found."** Ambiguous if valid elements can be `undefined`.
8. **"`filter` is good for accumulating all errors via side effects."** Discouraged: use `validate`/`partition` with explicit contracts.
9. **"Negative prices are cheap so budget filters should include them."** Wrong when negative prices are domain-invalid.
10. **"`sort` automatically creates a new array."** False: it mutates the receiver array.
11. **"`toSorted` exists in every JavaScript runtime."** No: check runtime and TypeScript `lib`.
12. **"`sort` without a comparator still sorts numbers ascending."** False: default compares as strings.
13. **"A comparator can return a boolean."** Violates the negative/0/positive contract.
14. **"An arbitrary comparator is allowed to read random values."** No: ordering becomes inconsistent.
15. **"`NaN` acts like an ordinary number in `<`/`>` comparators."** No: comparing with `NaN` lacks standard numeric ordering.
16. **"Stable sort means output is independent of input order."** False: items comparing equal keep input relative order.
17. **"With `byPrice`, no tie-breaker is needed for consistent output."** Insufficient when multiple items tie in price and fixed order is required.
18. **"Filter and sort can swap order freely."** Not if selection depends on rank/position or semantics differ.
19. **"Every validator only needs to return true/false."** Not when error codes or per-field messages are required.
20. **"Each invalid row has only one error."** False: a row can miss SKU and have an invalid score simultaneously.
21. **"Accumulating errors is always better than fail-fast."** Not when steps depend on prior results.
22. **"TypeScript types guarantee JSON is a `Product`."** No: runtime decoders are required for `unknown` data.
23. **"Type guards cannot lie."** False: the compiler relies on the guard author's assertion.
24. **"`Result` is a wrapped exception so you don't need to handle it."** No: callers must handle error branches explicitly.
25. **"`mapResult` calls the mapper even on `Failure`."** No: the error branch is preserved.
26. **"`mapResult` and `flatMapResult` are the same."** No: `flatMap` flattens callbacks that themselves return `Result`.
27. **"Monads are required to use filter/sort."** No: they are HOFs understandable directly.
28. **"`mapError` should convert every error to `UNKNOWN`."** No: that drops operational diagnostic context.
29. **"Whenever an error happens, recover with a default value."** Dangerous for prices, permissions, or payments.
30. **"`try/catch` around any callback is complete error handling."** No: distinguish expected/infrastructure errors and async rejections.
31. **"`filter(async predicate)` waits for the Promise."** False: Promises are truthy objects and `filter` is synchronous.
32. **"`sort(async comparator)` sorts by resolved Promise values."** False: comparators must return a number synchronously.
33. **"`Promise.all` automatically limits concurrent requests."** No: add concurrency controls for large sources.
34. **"`Promise.all` rejecting automatically cancels remaining Promises."** Not by default.
35. **"Array pipelines are lazy like all Streams."** No: `Array.map`/`filter` execute eagerly.
36. **"Results with equal content must share reference `===`."** False: value equality differs from identity.
37. **"Chained HOF methods are always faster than loops."** No: consider intermediate arrays, callbacks, and JIT.
38. **"Filtering with nested `some` is always cheap."** Can be $O(nm)$; consider `Set` for large workloads.
39. **"Comparators run once per pair of elements."** No such guarantee exists; never put side effects in comparators.
40. **"A pure core needs no logging in real systems."** False: logging/tracing still belongs in the imperative shell with proper security boundaries.

## 26. Practice Exercises

**Exercise 1 — Identifying HOFs.** Why is `filter` a higher-order function? Is `atLeast(min)` a higher-order function, and why?

**Exercise 2 — Predicates.** Write `isPositive` and `isEven`, and filter `[-2, -1, 0, 1, 2, 3, 4]` to keep positive even integers.

**Exercise 3 — Composition.** Write `and`/`not` and use them to filter products not in category `TOOL` that are currently available.

**Exercise 4 — Short-circuiting.** Given `[2, 4, 5, 8]`, how many times does `some(n=>n%2!==0)` call the predicate before stopping? What about `every(n=>n%2===0)`?

**Exercise 5 — Empty sets.** Predict `[].every(isValid)`, `[].some(isValid)`, and `[].find(isValid)`. If an order must have at least one line and every line valid, what is the right condition?

**Exercise 6 — `find` and `undefined`.** If an array holds valid `undefined` elements, why is `find` returning `undefined` insufficient to conclude "not found"? Propose a solution.

**Exercise 7 — Copy-on-write.** Write `sortedCopy(values)` sorting numbers ascending without mutating the input array. Write a non-interference test.

**Exercise 8 — Comparator.** Given three products `A(12000)`, `B(12000)`, `C(9000)`. Write a comparator by ascending price then ascending SKU, and compute the expected order.

**Exercise 9 — Comparator laws.** State the three core laws and write a triple check for transitivity.

**Exercise 10 — `NaN`.** Why does `a<b?-1:a>b?1:0` treat `NaN` as equal to other numbers? Propose a validation or ordering policy for `NaN`.

**Exercise 11 — Stable sort.** If sorting only by price where A and B have the same price, what does a stable sort preserve? Does it guarantee a fixed order across two inputs with A/B swapped?

**Exercise 12 — Filtering and sorting.** Design a pipeline displaying available books costing at most 15,000 cents; explain why validate runs before filter and filter runs before sort.

**Exercise 13 — Boolean validation.** Write `allValid(lines)` using `every`; compare with using `find` for the first error when displaying user feedback.

**Exercise 14 — Accumulating errors.** A row has an empty SKU, price `-1`, and score `11`. Represent its `issues` list and explain why `every` is inconvenient for collecting all errors.

**Exercise 15 — Type guard.** Write `isString(value:unknown):value is string` and use `filter` to extract strings from a mixed array.

**Exercise 16 — `Result`.** Write `Result<T,E>` as a discriminated union and `validatedPrice` returning an error when price is negative or unsafe.

**Exercise 17 — `mapResult`.** Given `Success(3)`, what does mapping a doubling function produce? Given `Failure("X")`, does the callback run?

**Exercise 18 — `flatMapResult`.** Compose price validation followed by 10% discount. Why would using `mapResult` with a `Result`-returning callback create two nested `Result` layers?

**Exercise 19 — `mapError`.** Transform string error `"OVERFLOW"` into `{code:"OVERFLOW"}`. Why should not all errors be mapped to `UNKNOWN` when diagnostics are needed?

**Exercise 20 — Recover.** Give a valid case for using a default value and an invalid case. Why must negative prices never silently turn into `0`?

**Exercise 21 — Parsing.** Use `tryCatch` to turn `JSON.parse("{broken")` into `Failure("INVALID_JSON")`. Which operation will synchronous `tryCatch` fail to catch if it returns a Promise?

**Exercise 22 — Async filter.** Explain why `ids.filter(async id=>await check(id))` is wrong. Write a version using `Promise.all` and filtering by decisions, noting one concurrency risk.

**Exercise 23 — Complexity.** With `n` products and `m` allowed IDs, what is the worst-case complexity of `filter` with nested `some`? What can using `Set` change?

**Exercise 24 — Law testing.** Propose tests for `filter(true)`, `filter(false)`, `not(not(p))`, `mapResult(identity)`, and `flatMapResult(Failure, f)`.

**Exercise 25 — Tracing side effects.** A comparator queries a database for ratings and a predicate writes logs. Classify the effects, design a boundary taking a snapshot, and keep filtering/sorting pure.

**Exercise 26 — Synthesis.** For a catalog with 4 valid rows, one row with negative price, and one row with both empty SKU and invalid score, write a test plan for: validation issues, category filtering, comparator tie-breaking, `Result` discount, unmutated input, and JSON errors.

### Suggested Answers

- **Exercise 1:** `filter` accepts a predicate; `atLeast` returns a predicate, so both satisfy the HOF definition.
- **Exercise 2:** `const isPositive=n=>n>0` and `const isEven=n=>n%2===0`; result `[2,4]`.
- **Exercise 3:** `and(not((p)=>p.category==="TOOL"),(p)=>p.available)`; use with `products.filter`.
- **Exercise 4:** Both typically invoke on 2, 4, 5—so **3 times**—and then stop.
- **Exercise 5:** `true`, `false`, `undefined`; condition `lines.length>0 && lines.every(isValid)`.
- **Exercise 6:** Because finding an element whose value is `undefined` also returns `undefined`; use `findIndex` and compare against `-1`, or a distinct `Option`.
- **Exercise 7:** `const output=[...values]; output.sort((a,b)=>a-b); return output;`. Test that `input` keeps its original order.
- **Exercise 8:** Order `C, A, B` with price-then-SKU comparator.
- **Exercise 9:** Reflexivity (`0`), sign antisymmetry, transitivity; test triples like `1,2,3` along with reversed permutations.
- **Exercise 10:** Both `<` and `>` with `NaN` return `false`; reject `NaN` before sorting or define an explicit `NaN`-first/last policy.
- **Exercise 11:** Stable sort preserves the relative A/B order **from the input** when the comparator returns `0`; it does not impose an SKU order on its own.
- **Exercise 12:** Parse/validate → filter category/available/price → sort price/SKU; validation keeps invalid prices out of "cheap," and filtering before sorting shrinks the items to sort.
- **Exercise 13:** `lines.every(line=>line.quantity>0)` returns only a boolean; `find` identifies the first failing row when error info is needed.
- **Exercise 14:** Three issues `SKU_REQUIRED`, `INVALID_PRICE`, `INVALID_SCORE` with the same index; use `flatMap` or a local builder to collect all of them.
- **Exercise 15:** `return typeof value==="string";` as a type predicate; `values.filter(isString)` returns a string array.
- **Exercise 16:** Union `{ok:true,value:T} | {ok:false,error:E}`; price is a non-negative safe integer or `Failure` with error code.
- **Exercise 17:** `Success(6)`; on `Failure`, the callback does not run and `"X"` is preserved.
- **Exercise 18:** `flatMapResult(checked, price=>discountedPrice(price,10))`; `mapResult` with a `Result`-returning callback creates `Result<Result<...>,E>`.
- **Exercise 19:** `mapError(r,e=>({code:e==="OVERFLOW"?"OVERFLOW":"OTHER"}))`; keep enough detail for operations and recovery.
- **Exercise 20:** Missing promo code can default to `0` discount if specified; negative price is invalid data and must never silently become `0`.
- **Exercise 21:** `tryCatch(() => JSON.parse(text), () => "INVALID_JSON")`; async Promise rejections require `await`/`catch` in an async layer.
- **Exercise 22:** Promises are truthy so synchronous `filter` keeps failing items; `const flags=await Promise.all(ids.map(check)); ids.filter((_,i)=>flags[i])`; bound concurrency for large workloads.
- **Exercise 23:** Can be $O(nm)$; building a `Set` takes $O(m)$ and membership checks average near $O(1)$ for good keys, totaling near $O(n+m)$ at the cost of `Set` memory.
- **Exercise 24:** Compare result contents, not array references; callbacks on `Failure` branches must never be invoked.
- **Exercise 25:** DB queries and logging are effects; fetch rating data up front in the shell into a snapshot, then filter/sort with pure predicates/comparators.
- **Exercise 26:** Expect 4 valid rows and 3 issues from 2 invalid rows; test filtered list, tie-break of equally priced items, discounting 12,000 to 10,800, untouched input, and right JSON error codes.

## Conclusion

**Higher-order functions turn traversal, sorting, and error composition into reusable operations, while business behavior is passed via named callbacks with clear contracts.** `filter` expresses selection; `some`/`every`/`find` express distinct checks; `sort` requires consistent comparators and must be wrapped at a non-mutating boundary to preserve value semantics. Validation should separate **invalid data** from **valid data excluded by a filter**.

For error handling, `Result` alongside `mapResult`/`flatMapResult`/`mapError` helps **propagate success or failure as data**, cutting duplicated error branches when applied in the right domain. Even so, a callback with side effects still has side effects when passed to a functional API; `filter(async ...)` does not `await` automatically; and syntactically valid `sort` calls do not ensure valid comparator laws.

In real-world design, **validate data first, name predicates/comparators after the domain, decide between fail-fast and accumulation, keep side effects at execution boundaries, test edge cases, and measure performance on representative workloads**. That is how higher-order functions improve reasoning and maintainability rather than merely shortening code.
