# Encapsulated Local Mutation Inside a Pure Interface

## 1. The Problem: Can Mutable Variables Be Used in Functional Programming?

When learning Functional Programming, we are often advised to use **pure functions** and immutable data. This can easily lead to an overly strict conclusion: "Whenever there is `let`, `push`, `set`, or a loop mutating an accumulator, it is no longer functional programming." In practice, we must distinguish **state changes internal to a single computation** from **externally observable side effects**.

Consider two ways to sum a list:

```ts
function sumWithReduce(xs: ReadonlyArray<number>): number {
  return xs.reduce((sum, x) => sum + x, 0);
}

function sumWithLoop(xs: ReadonlyArray<number>): number {
  let sum = 0;

  for (const x of xs) {
    sum += x;
  }

  return sum;
}
```

The second function mutates a local variable `sum`. Yet if `xs` is stable input data, all elements are valid numbers, and there is no observation of local state, both functions produce the same sum in the same evaluation order, neither mutates `xs`, and neither writes any external state.

**Core message:** A function can use **encapsulated local mutation** as an implementation detail, while its interface still expresses a data transformation that can be reasoned about like a pure function.

This does not mean every local mutation is harmless. A leaked reference, a logging callback, an input source with effectful getters, or state surviving across multiple calls can all make a function's behavior depend on things outside its parameters.

This lesson belongs to the **State and Side Effects** chapter, connecting the topics of the **FUNCTIONAL_PROGRAMMING** module: pure functions, immutable data, higher-order functions, composition, folds, lazy evaluation, and effect management. We use TypeScript for examples while explaining the guarantee limits of `Readonly` types.

### Learning Objectives

After this lesson, you should be able to:

- Identify state mutations that **exist solely within a single call** and never escape outside.
- Distinguish purity of **interface and observable behavior** from a style completely free of mutation.
- Write algorithms using `Map`, `Set`, local arrays, or counter variables without mutating inputs or shared state.
- Detect risks of **aliasing** (multiple references pointing to the same object), **escape** (references to local state leaking outside), and stateful caches.
- Compare the cost of step-by-step immutability versus local updates.
- Place clear side-effect boundaries in application architecture and test contracts properly.

## 2. By What Criteria Is a "Pure Function" Judged?

In the basic model, a pure function is expected to satisfy two properties:

1. **Output determined by inputs**: given the same input values under the same semantic assumptions, it returns the same result value.
2. **No observable side effects**: it does not mutate global variables, caller-owned objects, databases, files, the clock, the network, or other shared state.

A common way of reasoning is **referential transparency**: we can replace an expression with its value without changing the program's meaning within the observational model under consideration.

Example:

```ts
function addTax(amountVnd: number): number {
  // Illustrative arithmetic rate; currency rounding policy not yet considered.
  return amountVnd * 1.1;
}

addTax(100_000); // 110000
addTax(100_000); // 110000
```

The function takes a value and returns a result, without reading system time or mutating external state. Yet a function using an internal `let` can still satisfy those properties:

```ts
function countPositive(xs: ReadonlyArray<number>): number {
  let count = 0;

  for (const x of xs) {
    if (x > 0) count += 1;
  }

  return count;
}
```

`count` is **temporary state of the computation**. Nothing else holds a direct reference to that variable, and after the function returns, the caller sees only a number.

### 2.1. Background Condition: Defining "Same Input"

In TypeScript, `ReadonlyArray<T>` does not make an array immutable at runtime. If the caller keeps a mutable reference to the array and mutates it between two calls, the two calls have received **two different data states**, even though the reference is the same:

```ts
const mutable = [1, 2, 3];

countPositive(mutable); // 3
mutable.push(-10);
countPositive(mutable); // Still 3 because the new element is non-positive.

mutable.push(7);
countPositive(mutable); // 4
```

To reason by values, treat inputs as **stable snapshots**, or use immutable data structures with clear ownership. Read-only types restrict mutation through one reference, not across other references.

### 2.2. Objects and Reference Identity

A subtle point: a function returning a new object can produce **equivalent content** on two calls, yet differ in JavaScript identity:

```ts
function makePoint(x: number, y: number) {
  return { x, y };
}

const a = makePoint(1, 2);
const b = makePoint(1, 2);

// a and b have the same contents.
// Object.is(a, b) === false, because they are two distinct objects.
```

Because JavaScript allows observing **reference identity**, statements about "equivalence" for a pure interface normally examine **data values** and the API contract, rather than guaranteeing two calls return the exact same object instance. If a program depends on `Object.is`, mutable aliases, or callback identity, the exact observational context must be analyzed. Full referential transparency across every JavaScript context cannot be concluded merely from "makes no I/O calls."

## 3. Distinguishing Four Forms of State

| Form of state | Example | Key property |
| --- | --- | --- |
| **Non-escaping local variable** | `let sum = 0` inside a summing function | Can usually be encapsulated so callers see only the result |
| **Locally mutated object converted to a snapshot** | Temporary `Map` for grouping, returning new result records | Useful for performance, though reference leaks must be avoided |
| **Caller-owned input** | `rows.sort(...)`, `row.tags.push(...)` | Direct mutation is a side effect visible to the caller |
| **State persisting across multiple calls** | Module cache, global variable, closure holding a counter | Can make results depend on execution history |

These two snippets illustrate the difference:

```ts
let sharedTotal = 0;

function unsafeSum(xs: ReadonlyArray<number>): number {
  for (const x of xs) {
    sharedTotal += x;
  }
  return sharedTotal;
}

unsafeSum([1, 2]); // 3
unsafeSum([1, 2]); // 6: same data, yet depends on previous call.
```

`unsafeSum` has a side effect because it mutates `sharedTotal` outside the call scope. Conversely:

```ts
function localSum(xs: ReadonlyArray<number>): number {
  let total = 0;

  for (const x of xs) {
    total += x;
  }
  return total;
}

localSum([1, 2]); // 3
localSum([1, 2]); // 3
```

`localSum` creates fresh state on each call and never exposes `total`.

## 4. Conditions for Safe Encapsulation of Local Mutation

Within a pure value transformation, verify all of the following conditions together:

1. **Exclusive ownership:** The mutated object is created during the call and no external mutable reference points to it.
2. **Do not mutate inputs:** Never call `sort`, `push`, `set`, or assign properties on caller-supplied objects, unless that is an explicitly declared effectful contract.
3. **Do not leak intermediate state:** Never return a closure, iterator, callback, or shared object that lets outsiders keep manipulating the internal accumulator, unless the interface intentionally represents stateful behavior.
4. **No I/O or hidden state:** Do not write logs, read the clock, call APIs, modify module variables, or use uninjected randomness.
5. **Explicit meaningful results:** For equivalent input data, results preserve invariants and equivalent business contents.
6. **Error bounds and evaluation semantics:** Exceptions, getters, proxies, callbacks, and processing order must not silently produce behavior outside the contract.

Visualize the boundary as follows:

```text
                OBSERVED INTERFACE
           ┌──────────────────────────────┐
Input ────>│ Function receives snapshot   │
           │                              │
           │  private Map / Array / Set   │
           │         ↑ local mutation     │
           │                              │
           │  Convert to new result       │
           └──────────────┬───────────────┘
                          │
                          ▼
                    Stable output

No external reference path into accumulator.
Does not mutate input or shared state.
```

This is a **pure interface with a locally mutating implementation**, not a claim that every statement inside is a pure function.

## 5. Main Example: Revenue Aggregation by Category Using a Local `Map`

Suppose a sales report needs to group transaction lines by `category` to compute line counts, item quantities, and total amounts.

### 5.1. Inputs and Contract

```ts
type SaleLine = Readonly<{
  orderId: string;
  category: string;
  quantity: number;
  amountVnd: number;
}>;

type CategorySummary = Readonly<{
  category: string;
  lineCount: number;
  quantity: number;
  amountVnd: number;
}>;

const lines: ReadonlyArray<SaleLine> = [
  { orderId: "O-01", category: "book", quantity: 2, amountVnd: 240_000 },
  { orderId: "O-02", category: "pen",  quantity: 3, amountVnd: 45_000 },
  { orderId: "O-03", category: "book", quantity: 1, amountVnd: 125_000 },
];
```

Assume input data was validated beforehand: `quantity` and `amountVnd` are safe non-negative integers; intermediate sums remain within `number`'s safe integer range. For real money, if totals can exceed this range, use `bigint` or an appropriate decimal type with overflow checks.

The reporting function must:

- Not mutate `lines` or any `SaleLine`.
- Not use an external total variable.
- Produce results independent of the internal accumulator.
- Sort results by `category` key so callers do not depend on the order groups first appear.
- Yield identical result contents for the same input snapshot.

### 5.2. Implementation Using Local Mutation

```ts
type MutableTotals = {
  lineCount: number;
  quantity: number;
  amountVnd: number;
};

function summarizeCategories(
  input: ReadonlyArray<SaleLine>,
): ReadonlyArray<CategorySummary> {
  // Only this function owns the Map and MutableTotals records.
  const byCategory = new Map<string, MutableTotals>();

  for (const line of input) {
    const current = byCategory.get(line.category);

    if (current === undefined) {
      byCategory.set(line.category, {
        lineCount: 1,
        quantity: line.quantity,
        amountVnd: line.amountVnd,
      });
    } else {
      current.lineCount += 1;
      current.quantity += line.quantity;
      current.amountVnd += line.amountVnd;
    }
  }

  // Convert temporary state into fresh result records.
  const snapshots: CategorySummary[] = Array.from(
    byCategory,
    ([category, totals]) => ({
      category,
      lineCount: totals.lineCount,
      quantity: totals.quantity,
      amountVnd: totals.amountVnd,
    }),
  );

  // Sort affects only the newly created snapshots array.
  snapshots.sort((a, b) =>
    a.category < b.category ? -1 : a.category > b.category ? 1 : 0,
  );

  // Result objects contain only primitive properties.
  // Object.freeze adds runtime protection at the return boundary.
  return Object.freeze(
    snapshots.map((item) => Object.freeze(item)),
  );
}
```

Example result:

```ts
const summary = summarizeCategories(lines);

// [
//   { category: "book", lineCount: 2, quantity: 3, amountVnd: 365000 },
//   { category: "pen",  lineCount: 1, quantity: 3, amountVnd: 45000 },
// ]
```

Although `byCategory.set` and `+=` mutate data, they act strictly on objects created inside the function. No reference to any `MutableTotals` record is returned. Each `CategorySummary` record is **newly created**, holds only strings/numbers, and is frozen at the output boundary.

**Critical encapsulation boundary:** `byCategory` is never returned, never stored in an outer variable, and never captured by a closure outliving the call.

### 5.3. Loop Invariant

For every category `c`, after processing the first `k` lines:

- `byCategory.get(c).lineCount` equals the number of lines in category `c` among those `k` lines.
- `quantity` equals the sum of quantities of those exact lines.
- `amountVnd` equals the sum of amounts of those exact lines.
- Any category not yet seen has no key in the `Map`.

Starting with an empty `Map`, the invariant holds at `k = 0`. On each new line, we create a group if absent or add those exact three amounts to the existing group. Thus the invariant continues to hold after every step; after the last line, every group contains the desired result.

This is the reasoning style of **fold**: even though state updates in place, we still define the transformation from **the state after `k` items** to **the state after `k+1` items**.

### 5.4. Why Is `Object.freeze` Sufficient Here for This Example?

Each `CategorySummary` contains only strings and numbers, meaning no nested arrays or objects. `Object.freeze(item)` prevents property mutation at runtime; `Object.freeze(array)` prevents structural array changes at runtime. Thus the returned snapshot aligns with the immutability intent of this example data type.

If `CategorySummary` contained `tags: string[]` or another nested object, single-level `Object.freeze` would **not suffice** to make them deeply immutable. Do not generalize from this simple example to arbitrary object graphs.

## 6. Comparison with Step-by-Step Immutable State Construction

One way to keep every intermediate state immutable is creating a new `Map` after each line:

```ts
type Totals = Readonly<{
  lineCount: number;
  quantity: number;
  amountVnd: number;
}>;

function summarizeByCopying(
  input: ReadonlyArray<SaleLine>,
): ReadonlyMap<string, Totals> {
  return input.reduce<ReadonlyMap<string, Totals>>(
    (previousGroups, line) => {
      const next = new Map(previousGroups);
      const before = previousGroups.get(line.category) ?? {
        lineCount: 0,
        quantity: 0,
        amountVnd: 0,
      };

      next.set(line.category, {
        lineCount: before.lineCount + 1,
        quantity: before.quantity + line.quantity,
        amountVnd: before.amountVnd + line.amountVnd,
      });

      return next;
    },
    new Map<string, Totals>(),
  );
}
```

In this version, the callback creates a new `Map` and a new totals record at each step. Prior `Map`s are untouched. That works well when **intermediate states need to be shared or retained**.

Yet when only the **final result** is needed, copying the entire `Map` after every line can cost substantial memory and time.

| Approach | State during computation | Complexity model |
| --- | --- | --- |
| Copy `Map` on every item | Creates a new `Map` at each step | Up to `O(nk)` copy work for `n` lines, `k` groups |
| Local `Map` with mutation | Single `Map` per call | Typically `O(n)` average to group, `O(k)` memory |
| Local `Map` then sort snapshots | Same as above plus one sort | `O(n + k log k)` average, `O(k)` extra memory |

Estimates are based on average expected `Map` costs; hash costs, key comparisons, allocation, and machine limits still matter in practice. With dedicated persistent data structures using **structural sharing**, costs differ from copying a whole `Map` as in this example.

**Design takeaway:** If you only need the final result and can enforce ownership, local mutation is often pragmatic. If you need multiple versions of state, persistent structures or step-by-step immutable updates fit better. Always measure under realistic workloads.

## 7. When Is a Local Variable No Longer "Local" to Observers?

Declaring a variable inside a function body does not guarantee encapsulation. What matters is **whether the object pointed to by that variable is shared outside**.

### 7.1. Leaking State via Closures

```ts
function makeCounter(): () => number {
  let counter = 0;

  return () => {
    counter += 1;
    return counter;
  };
}

const next = makeCounter();

next(); // 1
next(); // 2
next(); // 3
```

`counter` is declared locally, yet the returned closure **keeps it alive across calls**. Thus `next` is a stateful computation: with the same input (zero arguments), results vary with call history.

This is not a bug: a stateful counter can be an intentional interface design. However, `next` cannot be considered a **pure function from unit to number**.

### 7.2. Leaking References to a Mutable Object

```ts
function makeMutableStore() {
  const store = new Map<string, number>();
  store.set("book", 2);
  return store;
}

const store = makeMutableStore();
store.set("book", 99); // Caller can mutate the returned object.
```

`makeMutableStore` itself creates a fresh `Map` per call and holds no shared state, yet its interface returns a **mutable object**. Thus it **does not provide an immutable result contract**; external code can observe mutations on that result.

Distinguish two questions:

- Does it mutate **external state while computing the result**?
- Does it return **a value allowing outsiders to make or observe mutations later**?

A function can avoid side effects on inputs while still handing back a mutable stateful object. If the goal is a pure data interface with immutable results, return an independent snapshot, an immutable data type, or primitive values.

### 7.3. `ReadonlyMap` Does Not Freeze a `Map` at Runtime

```ts
function readOnlyView(): ReadonlyMap<string, number> {
  return new Map([["book", 2]]);
}

const view = readOnlyView();
// TypeScript blocks calling view.set(...) through ReadonlyMap,
// yet at runtime the object is still a Map with a set method.
```

Moreover, `Object.freeze(new Map())` **does not disable `Map.prototype.set`** because a `Map`'s internal backing storage is not protected by freezing ordinary object properties.

When runtime immutability of grouped results is required, return an array of frozen value records as in `summarizeCategories`, or use an abstraction with genuine data hiding. Never treat a type cast or `Readonly` annotation as a runtime security boundary.

## 8. Aliasing: Two Names, One Object

**Aliasing** occurs when multiple references point to the same object. When one side mutates that object, the other side observes the change.

```ts
const tags = ["new"];
const product = { id: "P-01", tags };
const copied = { ...product };

tags.push("sale");

// product.tags and copied.tags both point to the tags array.
// Both now contain ["new", "sale"].
```

The spread operator only makes a **shallow one-level copy** of an object. The `tags` field remains a reference to the same array. Thus a function returning "new" data via spread is not guaranteed to have severed all links to inputs.

### 8.1. Do Not Mutate Inputs with `sort`

`Array.sort` mutates the array it is called on:

```ts
function sortUnsafe(values: number[]): number[] {
  return values.sort((a, b) => a - b);
}

const original = [3, 1, 2];
sortUnsafe(original);

// original is now [1, 2, 3].
```

To express a pure value transformation, copy the array first:

```ts
function sortedCopy(
  values: ReadonlyArray<number>,
): ReadonlyArray<number> {
  return [...values].sort((a, b) => a - b);
}

const original2 = [3, 1, 2];
const sorted = sortedCopy(original2);

// original2 is still [3, 1, 2].
// sorted contains [1, 2, 3].
```

`sort` still mutates an array, yet it mutates only a **local copy**. That captures the exact spirit of "encapsulated local mutation."

**Note:** If elements are mutable objects, `[...values]` copies the array without deep-copying elements. Merely reordering references without mutating elements leaves the input's order untouched; however, if callbacks or downstream code mutate elements, that requires further analysis.

### 8.2. Read-Only Data Is Not Necessarily Pure Data

Objects with **getters**, `Proxy`, or custom methods can trigger effects simply when read:

```ts
let reads = 0;

const source = {
  get value(): number {
    reads += 1;
    return 10;
  },
};

function readValue(input: { readonly value: number }) {
  return input.value;
}

readValue(source); // 10, reads increments.
```

`readValue` looks read-only, yet property access triggered an effect inside the input object. Encapsulating writes **within the function itself** is insufficient for purity when inputs carry effectful behavior. Pure function models typically restrict inputs to **normalized plain data values**.

## 9. Using a Local `Set` for a Deduplication Algorithm

`Set` illustrates another case: local mutation helps remove duplicates, without exposing the `Set` in the returned result.

```ts
function uniqueInEncounterOrder<T>(
  input: ReadonlyArray<T>,
): ReadonlyArray<T> {
  const seen = new Set<T>();
  const output: T[] = [];

  for (const item of input) {
    if (seen.has(item)) continue;

    seen.add(item);
    output.push(item);
  }

  return output;
}

uniqueInEncounterOrder(["book", "pen", "book", "gift"]);
// ["book", "pen", "gift"]
```

The function uses `Set.add` and `Array.push`, yet both structures are created inside the function and are not the input. Given inputs of **strings or primitives** and no effectful callbacks, the result is deterministic and never mutates the source.

Conditions regarding `T`:

- `Set` compares using JavaScript's **SameValueZero** semantics; two objects with identical contents but distinct references remain distinct items.
- If `T` is a mutable object, the output array retains **references to input elements**, without a deep-immutability contract. Production code must decide explicitly whether to copy/freeze elements.
- If output ordering matters, here it is defined as **first-encounter order**. Do not sort unless business rules specify it.

A `Set`-based algorithm can be pure at the value-processing level, yet the name "unique" must come with a definition of **what makes two items equal**.

## 10. Local Mutation Inside a `reduce`

`Array.reduce` merely supplies **an iteration and accumulation mechanism**. Purity is determined not by the API name, but by reducer behavior and accumulator ownership.

First example: the reducer returns a new object each step:

```ts
type Summary = Readonly<{
  count: number;
  total: number;
}>;

const summary = [2, 3, 5].reduce<Summary>(
  (acc, n) => ({
    count: acc.count + 1,
    total: acc.total + n,
  }),
  { count: 0, total: 0 },
);
// { count: 3, total: 10 }
```

This reducer does not mutate `acc`. Second example: the reducer mutates a local accumulator created specifically for the call:

```ts
function countByKey(
  keys: ReadonlyArray<string>,
): ReadonlyArray<Readonly<{ key: string; count: number }>> {
  const counts = keys.reduce<Map<string, number>>(
    (acc, key) => {
      acc.set(key, (acc.get(key) ?? 0) + 1);
      return acc;
    },
    new Map<string, number>(),
  );

  return Array.from(counts, ([key, count]) => ({ key, count }));
}
```

In `countByKey`, the callback is **impure if viewed in isolation on each callback invocation** because it mutates `acc`. Yet the accumulator is allocated internally, never leaks across the interface, and the result is converted into fresh records. For a stable string array input, the entire function can be treated as **a value transformation with no externally observable effects**.

Do not conflate the two levels of analysis:

- **Does the reducer mutate its accumulator?** Yes.
- **Does calling `countByKey` mutate inputs or shared state?** No, under the stated assumptions.

### 10.1. Pitfall: Using a Shared Seed

```ts
const sharedMap = new Map<string, number>();

function brokenCount(keys: ReadonlyArray<string>) {
  return keys.reduce((acc, key) => {
    acc.set(key, (acc.get(key) ?? 0) + 1);
    return acc;
  }, sharedMap);
}

brokenCount(["book"]); // book = 1
brokenCount(["book"]); // book = 2: same input, yet reuses the Map.
```

A tiny change—passing `sharedMap` as the seed instead of `new Map()` inside each call—exposes execution history. To encapsulate, **each call must own its own accumulator**, unless the system has a well-defined cache/state model that preserves its contract.

## 11. How to Protect Results from Future Mutation?

A transformation function can return:

- Primitive values like `number`, `boolean`, `string`.
- New **mutable** objects or arrays.
- Immutable structures or frozen snapshots.
- A read-only view over an underlying mutable object.

These options differ in **the recipient's contract**.

### 11.1. `Readonly` Types Are Compile-Time Limits

```ts
type UserView = Readonly<{
  id: string;
  roles: ReadonlyArray<string>;
}>;

const user: UserView = {
  id: "U-01",
  roles: ["reader"],
};

// user.id = "U-02";    // TypeScript reports an error.
// user.roles.push(...); // TypeScript reports an error via type.
```

Yet `Readonly` does not run `Object.freeze`. If another mutable reference still exists, the nested object or array can still change.

### 11.2. Single-Level `Object.freeze`

```ts
const metadata = { category: "book" };
const product = Object.freeze({
  id: "P-01",
  metadata,
});

metadata.category = "gift";

// product.metadata.category is now "gift".
// Object.freeze(product) did not freeze metadata.
```

For deeply nested data, choose an explicit strategy: persistent structures, contract-based snapshot clones, or recursive freezing **that handles cycles and special object types**. Do not write a naive `deepFreeze` and assume it safely handles every `Map`, `Set`, `Date`, typed array, or exotic object.

### 11.3. Separating Input, Accumulator, and Output

A principle that helps prove safety:

```text
INPUT:       read-only, with snapshots and trust boundaries
ACCUMULATOR: mutable, yet privately owned and never leaked
OUTPUT:      new values, pointing to no mutable temporary state
```

If output contains input objects, consider whether they are genuinely immutable. If output holds references to temporary accumulators, callers may observe or mutate that state later.

That is why `summarizeCategories` copies numbers from `MutableTotals` into fresh `CategorySummary` records instead of returning the `Map` or temporary records.

## 12. Caching, Memoization, and Optimization vs. Hidden State

Caching often uses mutation to remember computed results. Yet caches can exist at **three scopes**:

1. **Within a single call:** A lookup table created, used, and discarded within one computation; does not affect subsequent calls.
2. **Inside a long-lived object/closure:** Calls share the cache; output equivalence, lifetime, and invalidation must be analyzed.
3. **Application-wide or shared across processes:** The cache becomes an explicit infrastructure state component.

Example of a cache living across multiple calls:

```ts
function memoizeSquare() {
  const cache = new Map<number, number>();

  return (n: number): number => {
    if (cache.has(n)) return cache.get(n)!;

    const result = n * n;
    cache.set(n, result);
    return result;
  };
}

const square = memoizeSquare();

square(4); // 16, computed and cached.
square(4); // 16, read from cache.
```

For pure `n * n`, observable values stay the same, even though internal computation counts differ. Still, this is **state persisting across multiple calls**, unlike a temporary accumulator within a single call. If the memoized function depends on time, randomness, I/O, or mutable objects, reusing results can alter business semantics.

Even for pure functions, caching can alter **memory usage**, returned object identity, error caching, or race conditions under concurrency. Therefore, do not assume every memoization is trivially equivalent in every JavaScript context.

### 12.1. Example of a Broken Cache Reading Mutable Data

```ts
let currentRate = 1.1;

const cachedRate = (() => {
  let cached: number | undefined;

  return () => {
    if (cached === undefined) cached = currentRate;
    return cached;
  };
})();

cachedRate(); // 1.1
currentRate = 1.2;
cachedRate(); // Still 1.1.
```

If business logic wants the **current rate**, the cache kept the stale value too long. Pass the rate as an **explicit input** or manage versions/TTLs per contract. State inside a closure does not turn an environment-dependent read into a pure function.

## 13. Side Effects Cannot Be Hidden Under the Name "Local"

A computation can declare local variables while still performing I/O or reading external state:

```ts
function notPure(amount: number): number {
  let result = amount * 2;
  console.log("calculated", result);
  return result;
}

function notPureEither(): number {
  const time = Date.now();
  return time % 10;
}
```

`notPure` returns a deterministic number yet **writes logs**. `notPureEither` writes no state yet **reads system time**, so the same call can return different values.

Similarly, accessing databases, sending emails, reading files, calling APIs, drawing random numbers from a global source, or mutating the DOM can all be observable effects. Putting them inside a helper named `pureTransform` does not make the behavior pure.

### 13.1. Exceptions and Failures Also Need a Contract

When an algorithm can encounter invalid data, it can:

- **Precondition:** require inputs to always satisfy type/domain constraints.
- **Return `Result`:** represent errors as values with codes and details.
- **Throw exceptions:** for unexpected defects or an established API contract.

A function throwing a deterministic error for the same inputs can still be **behaviorally deterministic** in some models, yet cannot unconditionally undergo arbitrary algebraic rewrites when exceptions and evaluation order are observable. For business logic expected to fail, `Result` usually yields an easier-to-test contract.

### 13.2. Example Accumulating Errors Locally and Returning `Result`

```ts
type Row = Readonly<{
  sku: string;
  quantity: number;
}>;

type ValidationError =
  | "empty_sku"
  | "invalid_quantity";

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function validateRow(
  row: Row,
): Result<Row, ReadonlyArray<ValidationError>> {
  const errors: ValidationError[] = [];

  if (row.sku.trim() === "") errors.push("empty_sku");
  if (!Number.isSafeInteger(row.quantity) || row.quantity <= 0) {
    errors.push("invalid_quantity");
  }

  return errors.length === 0
    ? { ok: true, value: row }
    : { ok: false, error: errors };
}
```

`errors.push` is local mutation, and a fresh error array is created on each call. The function never mutates `row` and reports **all independent validation errors** checked. However, the success value `value: row` still holds a reference to the input; if runtime snapshot immutability is required, copy/freeze it or ensure `row` is already immutable data.

Distinguish **accumulating errors** during one validation pass from **fallible I/O**: persisting data after validation belongs to another layer.

## 14. Placing Local Mutation Within "Functional Core, Imperative Shell"

A pragmatic architecture does not ban all state mutation. It separates:

- **Functional core:** Functions taking snapshots, computing, possibly using local state without external interactions. Returns clear data or `Result`.
- **Imperative shell:** Reads requests, queries DBs, samples time, logs, makes network calls, coordinates transactions, and applies results to the system.

Example revenue-reporting flow:

```text
Load data from repository        (I/O, can fail)
                 │
                 ▼
Validate and normalize snapshot  (trust boundary)
                 │
                 ▼
summarizeCategories(snapshot)    (computation core)
   ├─ create new Map
   ├─ update local Map
   ├─ build and sort result snapshots
   └─ never mutate input / shared state
                 │
                 ▼
Send JSON or render UI           (I/O)
```

Example orchestration interface:

```ts
type Repository = Readonly<{
  loadSales: () => Promise<ReadonlyArray<SaleLine>>;
}>;

async function buildReport(
  repository: Repository,
): Promise<ReadonlyArray<CategorySummary>> {
  const rows = await repository.loadSales();

  // Must validate snapshot at the boundary if data is untrusted.
  const report = summarizeCategories(rows);

  return report;
}
```

`buildReport` **is not a pure function** because it depends on repository/I/O. `summarizeCategories` is the **computation core**; techniques like `Map.set` stay inside its scope and never cross the interface.

In real environments, data from APIs/DBs must be checked for types and bounds, and load failures must be handled via `Result` or exceptions. `await` calls and sequencing external actions must never be hidden behind claims that "everything is pure."

## 15. Connections to State, Functors, Monads, and Lazy Evaluation

### 15.1. State Can Be Passed Explicitly Without Global Variables

Pure state models typically use a transition function:

```text
transition : (State, Action) → State
```

Example:

```ts
type CounterState = Readonly<{ count: number }>;
type CounterAction = Readonly<{ delta: number }>;

function transition(
  state: CounterState,
  action: CounterAction,
): CounterState {
  return { count: state.count + action.delta };
}
```

Each step returns a new state. When folding many actions into one result, we can use `reduce` with immutable updates. If **only the final state is needed**, an internal implementation may accumulate using a local variable without exposing intermediate states, as long as invariants and contracts hold.

### 15.2. State Monad Models State Threading, Not a Ban on Updates

Conceptually, a stateful computation can be represented as:

```text
State<S, A> ≈ S → (A, S)
```

A function of this type takes an initial state and returns a value `A` and the next state `S`. This representation lets us **chain stateful steps** through a pure functional interface without relying on global variables. It differs from encapsulating a local mutable `Map` inside an algorithm: one **represents state explicitly in the types**, while the other treats state purely as an **implementation detail**.

### 15.3. Functor/Monad Laws Do Not Legitimize Mutating Inputs

Functor and Monad laws help reason about mapping and composition under defined semantics. If a `map` callback mutates a shared object, an optimization like fusing two `map`s can alter effect order. Conversely, if a reducer mutates only hidden private state, we can verify the behavior of **the entire transformation** without assuming each individual callback is pure.

Therefore, identify **the level at which laws are applied**: individual callbacks, the enclosing function, or effect structures.

### 15.4. Lazy Evaluation Changes When State Is Created and Used

Replacing an eager array with an iterator/generator allows computation to occur **on demand**. Local state inside a generator typically lives across **multiple `next()` calls**; if the iterator is returned outside, that state has escaped the scope of the generator-creating call.

```ts
function* counterGenerator() {
  let current = 0;

  while (true) {
    current += 1;
    yield current;
  }
}

const iterator = counterGenerator();
iterator.next().value; // 1
iterator.next().value; // 2
```

This is an **intentionally stateful iterator** interface, not a function taking a snapshot and returning a complete immutable result. Do not confuse "state declared inside a generator body" with "state that is no longer observable."

## 16. Connections to Languages with Effect Control

Some languages and libraries support stronger mechanisms to prove **mutation does not escape**. For instance, in Haskell, `ST` and `runST` allow computations with locally mutable references, while the type system prevents those references from leaking outside the computation scope.

General idea:

```text
Computation with local state, allowed to create and mutate references
               │
               ▼
Bound reference scope / access rights via the type system
               │
               ▼
Return result value without exposing mutation rights to internal state
```

This is a stronger formal mechanism than TypeScript's `private Map` convention. In TypeScript, we rely primarily on **lexical scope, APIs, ownership discipline, tests, and data structures**, without a built-in effect system or linear types to prove automatically that no mutable reference can escape.

Note that `ST`, `IO`, and the State Monad are distinct concepts: `ST` scopes local mutable-state effects by type; `IO` describes external actions; the State Monad models state transitions as function values. Do not treat them as the same mechanism just because they all involve the word "state."

## 17. When to Choose Step-by-Step Immutability vs. Local Mutation?

Not every algorithm should use a mutable builder. The trade-off depends on requirements:

| Scenario | Suitable approach | Reason |
| --- | --- | --- |
| Transforming a few simple numbers | Pure `map`, `reduce` | Concise, easy to verify |
| Scanning millions of rows for a final sum | Local accumulator | Avoids intermediate allocations |
| Grouping into a large summary table | Local `Map`, returning snapshot | Often efficient for large datasets |
| Needing undo, time-travel, multiple versions | Persistent data structure | Retains historical states efficiently |
| Multiple branches reading state concurrently | Immutability / structural sharing | Reduces risk of shared mutation |
| Needing a long-lived iterator/generator | Declare explicit stateful interface | State persists across consumption steps |
| Caching results | Policy-governed cache | Lifetime, invalidation, and errors must be explicit |
| Updating DB or sending network requests | Dedicated effect layer | Real side effects cannot be hidden in local variables |

**Selection principle:** Before optimizing, write down input types, output types, ownership, and invariants clearly. Introduce local mutation only when simpler or measurably beneficial, ensuring observable interface semantics stay unchanged.

## 18. Testing an Interface with Local Mutation

Tests should not ask only "does the function return the right result for one example?" We must verify **no input mutation**, **determinism for a snapshot**, and **no state leaking across calls**.

### 18.1. Checking Outputs and Input Immutability

```ts
const input: SaleLine[] = [
  { orderId: "A", category: "book", quantity: 2, amountVnd: 100_000 },
  { orderId: "B", category: "pen", quantity: 1, amountVnd: 10_000 },
];

const before = input.map((row) => ({ ...row }));
const report = summarizeCategories(input);

// Compare via deep equality (in a test runner).
// input has the same contents as before the call.
// report has the right categories and totals.
// Do not use Object.is on two independent result arrays.
```

To catch input mutation early in development, test with inputs passed through `Object.freeze` matching their structure; for nested data, freeze all protected parts.

### 18.2. Checking No Accumulation Across Multiple Calls

```ts
const firstReport = summarizeCategories(input);
const secondReport = summarizeCategories(input);

// Both calls produce the same summary contents.
// No count increases due to reusing state from the previous call.
```

If someone replaces the local `Map` with a module-scoped `Map`, this test will catch the bug. Compare deep values per contract; new objects need not share identity.

### 18.3. Edge Cases to Test

- **Empty input:** `summarizeCategories([])` returns an empty array.
- **Single category:** Exactly one summary record.
- **Interleaved multiple categories:** Per-category totals are accurate; output order is sorted by key.
- **Zero values:** Rows with `quantity` or `amountVnd` equal to `0` are not dropped when rules allow them.
- **Invalid data:** Validate at the boundary; never let negative sums, `NaN`, or numeric overflow slip through silently.
- **Frozen inputs:** Function still works when only reading data.
- **Inputs with external aliases:** Does not mutate caller-owned objects; if caller mutates mid-run, manage snapshot contracts.
- **Returned output:** No references to `MutableTotals`; external mutations cannot alter generated reports.
- **Repeated calls:** No shared state across invocations.

### 18.4. Property-Based Testing: Per-Group Conservation

For valid inputs, each group's totals must equal the sum of lines belonging to that group. Total `amountVnd` across all groups must equal total `amountVnd` across the entire source (within the assumed exact numeric domain).

```text
sum(summary.amountVnd)
    =
sum(input.amountVnd)

sum(summary.lineCount)
    =
input.length

sum(summary.quantity)
    =
sum(input.quantity)
```

These are useful **global invariants** for testing with randomized inputs, though they apply only to reporting contracts that do not filter rows and stay within safe numeric bounds.

## 19. Practice Exercises

### Exercise 1 — Classifying State Changes

Given four functions, identify which use only local state and which cause external side effects:

```ts
let globalCount = 0;

function a(xs: ReadonlyArray<number>): number {
  let total = 0;
  for (const x of xs) total += x;
  return total;
}

function b(xs: ReadonlyArray<number>): number {
  for (const x of xs) globalCount += x;
  return globalCount;
}

function c(xs: number[]): number[] {
  xs.sort((x, y) => x - y);
  return xs;
}

function d(xs: ReadonlyArray<number>): number[] {
  return [...xs].sort((x, y) => x - y);
}
```

Hint: `a` and `d` mutate no external state for ordinary numeric inputs; `b` mutates a shared variable; `c` mutates the input array.

### Exercise 2 — Fixing a Leaked Accumulator

Given:

```ts
const totals = new Map<string, number>();

function countCategories(categories: ReadonlyArray<string>) {
  for (const category of categories) {
    totals.set(category, (totals.get(category) ?? 0) + 1);
  }
  return totals;
}
```

Rewrite it so that:

- Each call uses its own `Map`.
- The `Map` of one call cannot be mutated through the return value of a previous call.
- It returns an independent array of `{ category, count }` records.
- Results do not depend on call history.

### Exercise 3 — Catching `sort` Mutating Input

A function receives `ReadonlyArray<Order>` and must return orders sorted by price. Write it by copying the array before sorting. Explain why writing `const sorted = orders` **does not** create a copy.

### Exercise 4 — Shallow Clone and Aliasing

For an object containing `tags: string[]`, use spread to create a new object and prove the `tags` array is still shared. Propose a suitable copying contract if the caller is allowed to mutate `tags` after the function returns.

### Exercise 5 — When Do Closures Let State Escape?

Analyze `makeCounter`. Why does `counter` remain alive after `makeCounter` returns? When is a stateful counter a good interface, and when should it be replaced by a state transition function `(state, action) → state`?

### Exercise 6 — Designing a Revenue Report

Extend `summarizeCategories` to also return the number of distinct orders by `orderId` in each group. You may use a local `Set` per category, provided you:

- Account for a single order having multiple lines in the same category.
- Do not directly return the accumulator's mutable `Set`.
- Convert the distinct order count into a primitive `orderCount`.
- Note memory costs and ensure input is never mutated.

### Exercise 7 — Memoization and Stale State

A function memoizes foreign exchange rates without a TTL and without taking a data version. Explain what happens when the rate changes, and why "caching inside a closure" does not suffice to make the function pure.

### Exercise 8 — Proving a Loop Invariant

For `summarizeCategories`, state the invariant after `k` processed lines and prove three steps: initialization, maintenance, and termination. Compare with proving a pure `reduce` whose callback creates a new accumulator on every step.

### Self-Assessment Questions

1. Does "no side effects" mean "never use `let` or `push`"? Why?
2. Under what conditions can a `Map` updated inside a function be completely hidden from callers?
3. Why does using a module-scoped `Map` differ from `new Map()` inside each call?
4. Do `ReadonlyMap` and `Object.freeze(new Map())` guarantee nobody can call `set` at runtime?
5. Distinguish mutating a caller-supplied array from mutating a fresh local array copy inside a function.
6. Why is object spread insufficient to deep-copy a `tags` field?
7. Why can a returned closure keep a "local" `let` variable alive after the closure-creating function returns?
8. If output returns references to input objects, what immutability assumptions remain necessary?
9. When is keeping intermediate states needed, and when does local mutation save allocations?
10. Why can caching a `Date.now()` read or dynamic exchange rate change semantics?
11. How does the distinction between **value equivalence** and **same object identity** in JavaScript affect the notion of a pure interface?
12. How do we separate validation, computation, and I/O when building a data-reporting system?
13. How do the State Monad and a local mutable `Map` solve state problems in two different ways?
14. Which edge cases should be tested before replacing an immutable fold with an in-place updating accumulator?

## 20. Conclusion: Immutable at the Boundary, Owned on the Inside

A practical mindset for Functional Programming is:

```text
Interface:
    Stable input data
        ↓
    Function with deterministic results
        ↓
    Independent output values, leaking no temporary state

Implementation:
    May use let, Map, Set, Array.push, Array.sort
    if they mutate only data owned exclusively by this computation.
```

**A pure interface does not necessarily require avoiding every update internally.** What must be protected is **never mutating inputs or shared state**, **never leaking mutable references**, **never secretly performing I/O**, and **never letting results depend on call history**. In JavaScript/TypeScript, `Readonly` constraints express intent, yet do not replace runtime checks and ownership discipline.

When these conditions are clearly stated, we can combine the strengths of both approaches: **pure-function thinking at the boundary** for easy reasoning and testing; **controlled local mutation inside** to reduce allocations or simplify algorithms. That combination is particularly effective for data aggregation, statistics, building intermediate structures, and large transformations in real software architectures.
