# Distinguishing controlled local changes from observable changes

## Learning objectives

When first learning **Functional Programming**, learners often adopt an absolute slogan: *"Pure functions must never mutate any variable."* That slogan is helpful as a warning against side effects, yet **inaccurate at the language-model level**. A function can use a local counter variable, allocate a temporary list, and append elements to that list, provided those changes do not affect any state observable outside the function and do not make results depend on hidden state sources.

What must be distinguished is:

- **Controlled local change:** updating a region of data belonging solely to the current call, never shared or leaked; the outside sees only the final result under a deterministic contract.
- **Observable change:** mutating an argument or object held by the caller, updating a global variable, modifying state of a closure reused across calls, writing a file, sending a request, logging, or changing anything other parts of the program can notice.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is reasoning about **pure functions, immutability, side effects, and data ownership boundaries**, building the foundation for higher-order functions, composition, recursion, lazy evaluation, and Functor/Monad structures later.

After this lesson, you will be able to:

1. Define purity in terms of **deterministic inputs** and **no observable effects**.
2. Recognize why a variable declared inside a function body can still point to a caller-owned object.
3. Distinguish **mutable local variables** from **mutable shared objects** and **mutation of newly allocated objects**.
4. Write **copy-on-write** transformations without mutating inputs, even when using a temporary builder.
5. Analyze aliasing, reference identity, closure capture, and reference leaks.
6. Understand the limits of `readonly`, `Object.freeze`, shallow copying, and deep immutability in TypeScript.
7. Identify indirect effects from callbacks, getters, logging, time, and random sources.
8. Design computations testable via input/output and **non-interference** checks.
9. Choose among local mutation, immutable structures, and effect boundaries based on performance and design responsibilities.

> Primary examples use **TypeScript** with `strict` typing and modern JavaScript. The same principles apply to Java, C#, Kotlin, and many other languages. `readonly` is a TypeScript type constraint, not a runtime memory-freezing tool. No external libraries are required to understand or run the examples.

## 1. "Having mutation" and "having side effects" are not synonymous

Consider summing numbers in a list:

```ts
function sum(values: readonly number[]): number {
  let total = 0;

  for (const value of values) {
    total += value; // Mutating a local variable.
  }

  return total;
}

console.log(sum([2, 4, 6])); // 12
```

The variable `total` is reassigned on every loop iteration. Yet:

- Each call to `sum` creates a fresh `total` variable.
- No external reference can access `total`.
- The input array is never modified.
- Within an input domain of defined numeric values, the result depends solely on the given elements.

Under a standard business model, `sum` is a **pure computation despite local reassignment**.

Conversely:

```ts
let globalTotal = 0;

function addToGlobal(values: readonly number[]): number {
  for (const value of values) {
    globalTotal += value;
  }
  return globalTotal;
}
```

The second function:

- Writes to `globalTotal`, a shared region of state.
- Its output depends on totals from prior calls.
- Two calls with identical input can return different results.

It is **impure**. The issue lies not in the `+=` syntax, but in **the scope of impact and history of the mutated data**.

### 1.1. Why does this distinction matter?

Banning every assignment can force unnecessary intermediate objects or harder-to-read code without gaining reasoning benefits. Conversely, allowing any mutation because "it's inside a method" invites aliasing and concurrency bugs.

The right approach is analyzing **what changes, who can hold a reference to it, and when they can observe it**.

## 2. A pure function needs two properties, not just "no global writes"

Conceptual model:

\[
f : A \rightarrow B
\]

A pure function is generally understood to have two properties:

**Input determinism:** for the same meaningful input values in the contract, the computation yields the same result under the chosen value-equivalence relation.

**No observable effects:** the computation does not mutate external state, output to I/O, or produce effects forcing surrounding code to change how it reasons.

Example:

```ts
function square(x: number): number {
  return x * x;
}
```

Compare with:

```ts
function squareAndLog(x: number): number {
  console.log("Computing", x);
  return x * x;
}
```

Both functions return `9` for input `3`, yet the second also **writes to the console**. Console output, monitoring hooks receiving data, or tests capturing logs are observable effects.

### 2.1. Correct output is not enough

A function can return deterministic results yet remain impure:

```ts
const events: string[] = [];

function doubleWithAudit(x: number): number {
  events.push("double:" + x);
  return 2 * x;
}
```

With `x = 4`, the result is always `8`. However, `events` changes on every call. **Deterministic output does not imply purity**.

### 2.2. Writing nothing while reading hidden state is also problematic

```ts
let discountRate = 0.1;

function afterDiscount(price: number): number {
  return price * (1 - discountRate);
}
```

The function writes no global variables itself, yet returns different results when `discountRate` is altered by another component. Replace with an explicit parameter:

```ts
function afterDiscountPure(
  price: number,
  discountRate: number
): number {
  return price * (1 - discountRate);
}
```

Note: for real money, use integer minor units or an appropriate decimal type; floating-point multiplication here merely illustrates data dependence.

## 3. Locality of a variable name differs from locality of an object

Consider:

```ts
function appendMessage(messages: string[]): number {
  const localName = messages;
  localName.push("DONE");
  return localName.length;
}

const outside = ["START"];

appendMessage(outside);

console.log(outside); // ["START", "DONE"]
```

`localName` is a **local variable**, yet its value is a **reference to the caller's array**. `messages`, `localName`, and `outside` all point to the same object.

Diagram:

```mermaid
flowchart LR
  C["Caller: outside"] --> A["Same Array"]
  P["Parameter: messages"] --> A
  L["Local: localName"] --> A
  A --> M["push('DONE')"]
```

`push` mutates the shared object, so the caller sees the change after the function finishes.

### 3.1. Rules for spotting aliases

*Aliasing* occurs when multiple references lead to the same mutable data region.

```ts
const a = { count: 1 };
const b = a; // b is an alias of a.

b.count += 1;

console.log(a.count); // 2
```

To know whether an assignment can be observed externally, ask:

- Was this object created **outside or inside** the call?
- Did any reference point to it prior to the mutation?
- Is it passed to callbacks, stored in globals, cached, or returned before mutation finishes?
- Are there indirect reference paths through other objects or nested properties?

**A local variable does not create private ownership of an object.**

### 3.2. Mutable parameter type does not require mutation

```ts
function countPositive(values: number[]): number {
  let count = 0;

  for (const n of values) {
    if (n > 0) count++;
  }

  return count;
}
```

Although TypeScript types the parameter as mutable `number[]`, this implementation **does not mutate the array**. Use `readonly number[]` in the signature to express the function's constraint:

```ts
function countPositiveSafe(
  values: readonly number[]
): number {
  let count = 0;

  for (const n of values) {
    if (n > 0) count++;
  }

  return count;
}
```

Still, `readonly` only blocks mutation **through that type at compile time**; it neither freezes the array at runtime nor prevents the caller from keeping another mutable reference.

## 4. Mutation inside a newly allocated data region can be controlled

Compare two methods that double a list of numbers.

**Side-effecting approach:**

```ts
function doubleInPlace(values: number[]): number[] {
  for (let i = 0; i < values.length; i++) {
    values[i] *= 2;
  }

  return values;
}

const input = [1, 2, 3];
doubleInPlace(input);

console.log(input); // [2, 4, 6]
```

**Approach creating an independent result:**

```ts
function doubled(
  values: readonly number[]
): number[] {
  const result: number[] = [];

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}

const input = [1, 2, 3];
const result = doubled(input);

// input  = [1, 2, 3]
// result = [2, 4, 6]
```

In the second version, `result` is an object **allocated within the current call**. Only the function body holds a reference to it during `push`. No caller observes intermediate states of `result`; once built, the function returns a new value.

Under a **content-observation model**, this implements a pure transformation using **controlled local mutation**.

### 4.1. True conditions for locality

A mutable builder can be used safely in a pure core if:

1. It is allocated fresh for the current call.
2. It does not alias an input or shared object.
3. It is not exposed externally while still being constructed.
4. It is not retained and unexpectedly mutated by callbacks or other tasks.
5. The final result is determined by inputs and relies on no hidden data sources.

Conditions 3 and 4 are crucial: a **new object** does not mean an **always-private object**.

### 4.2. Does returning a mutable array make the function impure?

`doubled(input)` returns a new array, and the caller can mutate that array **after receiving it**. The caller mutating its own output does not mean the function itself mutated external state during execution.

However, to maintain an **immutable-value** API and prevent callers from interfering with downstream logic, return `readonly number[]` or freeze the result as appropriate. `readonly` is a static guarantee; `Object.freeze` is a runtime mechanism, though usually **shallow**.

## 5. Copy-on-write implementation pattern: mutate a copy, not the source

A common transformation is appending an element:

```ts
function appendPure<T>(
  source: readonly T[],
  value: T
): T[] {
  const copy = [...source];
  copy.push(value); // Mutates only the new array.
  return copy;
}

const before = ["A", "B"];
const after = appendPure(before, "C");

// before = ["A", "B"]
// after  = ["A", "B", "C"]
```

**Copy-on-write** in a pragmatic sense: before making a change that should be visible in a new state, create an appropriate copy, mutate the copy, and keep the old version intact.

The same idea can be written with spread syntax:

```ts
function appended<T>(
  source: readonly T[],
  value: T
): T[] {
  return [...source, value];
}
```

Both approaches preserve the source array structurally. The first uses local builder mutation; the second uses an expression constructing a new value.

### 5.1. `sort()` and `reverse()` normally mutate the array

```ts
const scores = [8, 3, 5];

const sorted = scores.sort((a, b) => a - b);

// scores is now [3, 5, 8].
```

`Array.prototype.sort` and `reverse` mutate the array they are called on.

Copying before sorting:

```ts
function sortedNumbers(
  scores: readonly number[]
): number[] {
  const copy = [...scores];
  copy.sort((a, b) => a - b);
  return copy;
}
```

In modern JavaScript environments supporting `toSorted`:

```ts
const sorted = scores.toSorted((a, b) => a - b);
```

`toSorted` returns a new array, though project runtime support and TypeScript `target`/`lib` must be verified. Neither approach **deep-copies element objects**.

### 5.2. Comparators can also cause effects

```ts
let compareCount = 0;

const result = [...scores].sort((a, b) => {
  compareCount++; // External effect.
  return a - b;
});
```

The array was copied, yet the comparison callback mutates external state. Mutating a copy solves only **one effect path**; callbacks invoked during the transformation must also be inspected.

Never rely on how many times a comparator is invoked: sorting algorithms may perform different comparison counts depending on inputs and implementations.

## 6. Shallow copying: outer objects can still hold nested elements

Example:

```ts
type Item = {
  sku: string;
  quantity: number;
};

const original: Item[] = [
  { sku: "BOOK", quantity: 1 }
];

const copy = [...original];

copy[0].quantity = 5;

console.log(original[0].quantity); // 5
```

`copy` is a new array, yet `copy[0]` and `original[0]` point to the same **`Item` object**. Mutating `quantity` is still observed through the input.

### 6.1. Copying at the meaningful level

If only one element needs updating:

```ts
function changedQuantity(
  items: readonly Readonly<Item>[],
  sku: string,
  nextQuantity: number
): Item[] {
  return items.map(item =>
    item.sku === sku
      ? { ...item, quantity: nextQuantity }
      : { ...item }
  );
}
```

Here each `Item` is newly allocated to avoid aliasing with the input. However, if `Item` holds properties pointing to other mutable objects, `{ ...item }` remains a **shallow copy**.

### 6.2. Deeper nested fields

```ts
type Product = {
  sku: string;
  tags: string[];
};

const source: Product = {
  sku: "BOOK",
  tags: ["education"]
};

const next = { ...source };
next.tags.push("featured");

console.log(source.tags);
// ["education", "featured"]
```

Copy along the modified path:

```ts
const nextSafe: Product = {
  ...source,
  tags: [...source.tags, "featured"]
};
```

If elements of `tags` were mutable objects rather than strings, aliases of those elements would also need attention.

### 6.3. Do not deep-copy everything by default

Deep-copying an entire data graph can waste memory, break required identity relationships, or encounter objects that cannot be generically cloned (resource handles, class instances, functions, circular structures...).

Instead of unconditional deep-copying, identify **ownership, which layers actually update, and immutable data types**. For large datasets or multiple versions, *persistent data structures* and *structural sharing* can reduce copying overhead.

## 7. `readonly`, `Object.freeze`, and deep immutability are three distinct layers

In TypeScript:

```ts
type Configuration = Readonly<{
  retries: number;
  endpoints: string[];
}>;
```

`Readonly<...>` prevents property reassignment at the type level, yet **does not make `endpoints` a readonly array** if the property type remains `string[]`.

```ts
const config: Configuration = {
  retries: 3,
  endpoints: ["api-1"]
};

config.endpoints.push("api-2"); // Still valid under this type.
```

A deeper declaration on the array branch:

```ts
type SafeConfiguration = Readonly<{
  retries: number;
  endpoints: readonly string[];
}>;
```

Now `config.endpoints.push` is invalid **in the static type system** when using a variable typed `SafeConfiguration`.

### 7.1. Runtime can still mutate through another alias

```ts
const mutableEndpoints = ["api-1"];

const safe: SafeConfiguration = {
  retries: 3,
  endpoints: mutableEndpoints
};

mutableEndpoints.push("api-2");

// safe.endpoints observes the added element.
```

That means **a `readonly` signature does not replace data ownership boundaries**.

### 7.2. `Object.freeze` is shallow

```ts
const frozen = Object.freeze({
  retries: 3,
  endpoints: ["api-1"]
});

// frozen.retries = 4; // TypeScript reports an error.
// At runtime in strict mode, writing a frozen property throws TypeError.

frozen.endpoints.push("api-2"); // Nested array remains mutable.
```

If a deep snapshot is desired, copy and/or freeze enough levels per the **data domain**. A generic deep-freeze utility must handle cycles, special object types, and references potentially outside its ownership; it cannot be assumed safe for every JavaScript object.

### 7.3. Reasoning about purity from value contracts

A pure core should be called on **values stable during the computation**. If a caller intentionally mutates data concurrently or a callback modifies nested objects, TypeScript will not prevent results from depending on state history.

Immutability enforces this assumption, not a keyword replacing full ownership analysis.

## 8. Reference leaks turn local mutation into an observable effect

Example starting with a fresh array:

```ts
const leaked: number[][] = [];

function buildBroken(values: readonly number[]): number[] {
  const result: number[] = [];

  leaked.push(result); // Publishes result before completion.

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}
```

`result` was created inside the function, yet after `leaked.push(result)`, it became **an object observable via an external variable**. Subsequent `result.push` calls mutate a memory region accessible to other components.

### 8.1. Passing an object to a callback can also leak it

```ts
function buildAndNotify(
  values: readonly number[],
  notify: (draft: number[]) => void
): number[] {
  const result: number[] = [];

  notify(result); // Callback can retain the reference.

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}
```

If `notify` logs, adds to a cache, or keeps a reference, construction is no longer sealed behind a pure boundary. Even when the callback is caller-provided, **its contract determines whether it causes effects or leaks**.

### 8.2. "Nobody sees the intermediate steps" is a contract question

In a simple synchronous JavaScript call, external code typically does not interleave arbitrarily line by line. Yet callbacks, getters, proxies, retained closures, or state-inspection tools can open observation paths. In multithreaded languages with true shared objects, the risk is even sharper.

Thus the right criterion is not "the function runs fast so nobody notices", but **never publishing mutable references before completion and having no external aliases**.

## 9. Closures: variables inside a function whose effects live across calls

Example:

```ts
function makeCounter(): () => number {
  let count = 0;

  return () => {
    count += 1;
    return count;
  };
}

const counter = makeCounter();

console.log(counter()); // 1
console.log(counter()); // 2
console.log(counter()); // 3
```

`count` is declared inside `makeCounter`, yet the returned closure **retains access to that variable after the factory finishes**. Calling `counter()` has internal state, and the second call returns a different value from the first despite having no new parameters.

**You cannot call `counter()` a pure function merely because `count` is not in global scope.**

### 9.1. A factory can return a stateful function value

`makeCounter()` itself creates a new closure on each call; creating the closure need not modify external state. Yet the returned closure **is stateful when invoked**.

Distinguish:

- **Purity of the factory creation call** under chosen observations.
- **Purity of the callback returned by the factory** across repeated uses.

### 9.2. Turning state into explicit data

```ts
type CounterState = Readonly<{ count: number }>;

function increment(
  state: CounterState
): CounterState {
  return { count: state.count + 1 };
}

const s0: CounterState = { count: 0 };
const s1 = increment(s0);
const s2 = increment(s1);

// s0.count = 0
// s1.count = 1
// s2.count = 2
```

Now the transformation is:

\[
\operatorname{increment}: State \rightarrow State
\]

No mutable closed-over variable is updated across calls. This is the foundation for modeling **pure state transitions**, extendable to:

\[
\operatorname{step}: (State, Command)\rightarrow(NewState, Result)
\]

### 9.3. When mutable closures still make sense

A stateful counter, internal cache, or iterator can fit cleanly inside the **execution layer** or an object with clear ownership. What matters is **recognizing its true nature** so pure-function laws are not misapplied to it.

## 10. Higher-order functions can carry effects from callbacks

A function taking a callback:

```ts
function transformAll<T, U>(
  values: readonly T[],
  mapper: (value: T) => U
): U[] {
  const output: U[] = [];

  for (const value of values) {
    output.push(mapper(value));
  }

  return output;
}
```

Structurally, `transformAll` allocates a new output array and mutates it locally. Yet if the callback has a side effect:

```ts
const audit: number[] = [];

const result = transformAll([1, 2, 3], value => {
  audit.push(value);
  return value * 2;
});
```

then the entire call **causes an effect** via `audit.push`.

### 10.1. A higher-order function cannot guarantee a pure mapper

The type `(value: T) => U` in TypeScript **does not encode purity**. A contract on callbacks is needed: depend only on inputs, do not mutate external state, do not depend on clock/random/I/O, and do not mutate arguments via aliases.

### 10.2. Getters and Proxies can cause effects on property reads

```ts
let reads = 0;

const source = {
  get value(): number {
    reads += 1;  // Side effect inside getter.
    return 5;
  }
};

function readValue(
  input: { readonly value: number }
): number {
  return input.value * 2;
}

readValue(source); // reads changes.
```

Even **simply reading a property** can execute effectful code. Thus concluding a transformation is pure requires understanding the actual nature of the input data, not just its static object type.

### 10.3. Lazy execution and contextual computations

In lazy pipelines, callbacks may run **after pipeline construction**, or never run if results are unconsumed. When callbacks have side effects, changing composition, short-circuiting, or parallelizing can alter **effect timing and counts**.

That is one reason using pure callbacks in `map`, `filter`, and Functor-like structures makes reasoning much simpler.

## 11. Reference identity and referential transparency: limits to state explicitly

**Referential transparency** is often described as: replacing an expression with its value without altering observable program behavior.

With numbers:

```ts
const a = square(3) + square(3);
const b = 9 + 9;

// a and b are both 18.
```

With newly allocated objects:

```ts
function doubleValues(
  values: readonly number[]
): number[] {
  return values.map(x => x * 2);
}

const first = doubleValues([1, 2]);
const second = doubleValues([1, 2]);

console.log(first);            // [2, 4]
console.log(second);           // [2, 4]
console.log(first === second); // false
```

Both outputs have **equal contents** yet are not the same reference. If clients observe `===`, the identity of a new object is distinguishable.

### 11.1. Do not equate value equality with identity

In a value-based FP model, we care about **contents and contracts**; allocating a new object is usually treated as an implementation detail that leaves transformation meaning unchanged.

Yet JavaScript permits observing:

- `===` between two objects,
- Using objects as keys in `Map` or `WeakMap`,
- Object references retained across calls.

Therefore, saying "every function allocating a new object is completely substitutable with one physical object" is **inaccurate in arbitrary JavaScript contexts**.

### 11.2. At what level do laws hold?

If an API models lists as **values**, we can check:

```ts
const sameContents =
  JSON.stringify(first) === JSON.stringify(second);

// true in this simple example with ordered number arrays.
```

`JSON.stringify` is not a general equality function for all objects (property order, `undefined`, cycles, Map/Set, special values...). The example merely illustrates **content-based equality** on finite numeric sequences.

A serious FP library must define **what equality means**, rather than relying on every identity detail of the host language.

### 11.3. Memory allocation also has resource impact

Allocating new arrays affects memory, GC, and timing. At the performance level, these are measurable differences. Yet they are not typically treated as **business-domain side effects** when calling a transformation value-pure.

Distinguishing **value semantics** from **runtime resource/identity behavior** prevents false absolute claims.

## 12. Exceptions, logging, time, and randomness: analyzing by observation kind

Some situations cannot be judged merely by asking "is there an assignment?".

| Behavior | Property to examine |
| --- | --- |
| Incrementing a local counter | Can be purely an internal calculation detail |
| Writing a global variable | Observable effect |
| Mutating an input array | Effect via alias |
| `console.log` | I/O effect |
| `Date.now()` | Reading an external time source |
| `Math.random()` | Reading/advancing implicit RNG state |
| `throw new RangeError(...)` | Terminates via exception; check error model and totality |
| Allocating a new array | Observable via identity/resources, yet usually valid in value models |
| `Object.freeze` on a fresh private object | Local mutation while constructing a value |
| `Object.freeze` on a caller's object | Alters mutability of external data; side effect |

### 12.1. A validation check can raise a deterministic error

```ts
function reciprocal(x: number): number {
  if (x === 0) {
    throw new RangeError("Cannot divide by 0");
  }

  return 1 / x;
}
```

For the same input `0`, the function always enters the error branch per contract. That differs from reading a clock or mutating shared state.

However, exceptions affect **control flow** and show the function does not return a successful numeric value across the entire `number` domain. When algebraic reasoning or data-driven error handling is needed, switch to a result type.

### 12.2. Representing errors as data

```ts
type Result<T, E> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: E };

function reciprocalResult(
  x: number
): Result<number, "ZERO"> {
  if (x === 0) {
    return { ok: false, error: "ZERO" };
  }

  return { ok: true, value: 1 / x };
}
```

The `Result` type lets callers handle both branches **with data transformations**. Policies for `NaN`, infinity, and non-finite numbers are still needed if the business domain disallows them.

### 12.3. Time and random sources should be passed as inputs

```ts
function expiresAt(
  expirationMillis: number,
  nowMillis: number
): boolean {
  return nowMillis > expirationMillis;
}
```

`nowMillis` is fetched in the outer layer via `Date.now()`. The decision function above takes only known values.

Similarly, decisions depending on randomness can receive **an already-generated value** or an explicitly threaded generator state, instead of calling `Math.random()` inside the core.

## 13. Ownership thinking: who is allowed to mutate data?

A helpful mental model divides objects into three groups:

1. **Owned local:** a fresh object belonging solely to the current call, not yet shared.
2. **Borrowed input:** an object passed by the caller; the function should read without mutating under a pure contract.
3. **Shared/external:** globals, caches, files, databases, UI, or resources held by multiple parts of the program.

We can structure it as:

```text
Immutable / borrowed input
        ↓ read-only
  Function body
        ↓
 Fresh local builder (owned)
        ↓ mutation only here
 Complete snapshot / result
        ↓
      Caller
```

### 13.1. Ownership is a contract, not just a keyword

Some languages have stronger type-level ownership/borrowing systems than TypeScript. In TypeScript, the type system cannot always prove absence of aliasing/mutation, so API design, review, and tests must reinforce those assumptions together.

### 13.2. A local variable holding a global is still shared

```ts
const shared: number[] = [];

function addOne(): void {
  const local = shared;
  local.push(1);
}
```

`local` does not make `shared` private data. Locality **must apply to the object/memory region**, not merely the variable name.

### 13.3. Mutation with clear ownership is not always bad

A builder in an outer layer, an orchestrating state machine, or a repository updating a database may legitimately mutate. What matters is:

- Who is allowed to write?
- When is the object published?
- What synchronization protocol applies?
- Can write results be tested or rolled back?
- Can business cores be isolated as pure transitions?

Purity is a **design tool to shrink hard-to-reason-about regions**, not a ban on every necessary mutation in a system.

## 14. Practical example: building a quote with a local mutable builder

Suppose an application calculates a quote for a list of line items. Requirements:

- Do not mutate the caller's list or individual line items.
- Unit prices and quantities must be safe integers within valid domains.
- Discount is computed on gross total and rounded down to cents.
- Output rows are sorted by SKU **without sorting the input**.
- Every call produces a deterministic quote content for the same input.
- No database, clock, logging, or external API calls inside the core.

Model:

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CartInput = Readonly<{
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type QuotedLine = Readonly<{
  sku: string;
  totalCents: number;
}>;

type Quote = Readonly<{
  rows: readonly QuotedLine[];
  grossCents: number;
  discountCents: number;
  netCents: number;
}>;
```

### 14.1. Core using a loop and local push

```ts
function checkedAdd(a: number, b: number): number {
  const sum = a + b;

  if (!Number.isSafeInteger(sum)) {
    throw new RangeError("Sum exceeds safe integer range");
  }

  return sum;
}

function quoteCart(input: CartInput): Quote {
  const percent = input.discountPercent;

  if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
    throw new RangeError("Percent must be between 0 and 100");
  }

  const rows: QuotedLine[] = [];
  let gross = 0;

  for (const line of input.lines) {
    if (line.sku.trim().length === 0) {
      throw new RangeError("Empty SKU");
    }

    if (!Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new RangeError("Invalid unit price or quantity");
    }

    const lineTotal = line.unitPriceCents * line.quantity;

    if (!Number.isSafeInteger(lineTotal)) {
      throw new RangeError("Line item arithmetic overflow");
    }

    gross = checkedAdd(gross, lineTotal);

    // Row object is created and retained solely within this call.
    rows.push({
      sku: line.sku,
      totalCents: lineTotal
    });
  }

  // sort() mutates rows, yet rows is newly created and un-leaked.
  rows.sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );

  const scaledDiscount = gross * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    throw new RangeError("Discount arithmetic overflow");
  }

  const discount = Math.floor(scaledDiscount / 100);

  // Output carries only primitive values in this example.
  return Object.freeze({
    rows: Object.freeze(rows.map(row => Object.freeze(row))),
    grossCents: gross,
    discountCents: discount,
    netCents: gross - discount
  });
}
```

Here there are **three forms of local mutation**:

- `gross = checkedAdd(...)` reassigns a call-local variable.
- `rows.push(...)` appends elements to a new array.
- `rows.sort(...)` sorts the new array.

Those mutations do not alter `input.lines` or any `line` objects. The function builds a new output value from input data while enforcing the stated invariants.

### 14.2. Why is the output frozen?

`rows` is privately allocated and contains `QuotedLine` items with only `sku: string` and `totalCents: number`. Freezing each row, the array, and the `Quote` object restricts callers from mutating **the result after publication**.

Do not generalize `Object.freeze` above as a universal deep-freeze utility: it works here because **this specific output structure is shallow and holds only primitive fields**.

### 14.3. Hand-checked business result

Input:

```text
BOOK: 2 × 12,000 = 24,000 cents
PEN:  1 ×  6,000 =  6,000 cents
discountPercent = 10

gross = 30,000 cents
discount = floor(30,000 × 10 / 100) = 3,000 cents
net = 27,000 cents
```

A correct quote must have `grossCents=30000`, `discountCents=3000`, and `netCents=27000`. Rows are sorted by SKU so output order is deterministic regardless of input order.

### 14.4. Limitations of the monetary example

- Bounds values via `Number.isSafeInteger` and intermediate products.
- Carries no currency unit; multi-currency systems need a `Money` value object.
- Excludes taxes, fees, or complex rounding policies.
- Excludes infrastructure errors; all errors in the example are input or arithmetic errors.
- Callers must supply **data stable during execution**. `readonly` does not prevent mutable aliases or side-effecting getters violating the contract.

## 15. Complete TypeScript program to run and verify

Below is a self-contained `local-mutation-demo.ts`. It compiles under TypeScript with `strict: true` and a modern JavaScript library supporting `Object.freeze` and `Number.isSafeInteger`. It includes both the implementation and checks for input non-mutation, expected outputs, empty carts, invalid inputs, and identity independence.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CartInput = Readonly<{
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type QuotedLine = Readonly<{
  sku: string;
  totalCents: number;
}>;

type Quote = Readonly<{
  rows: readonly QuotedLine[];
  grossCents: number;
  discountCents: number;
  netCents: number;
}>;

function checkedAdd(a: number, b: number): number {
  const result = a + b;
  if (!Number.isSafeInteger(result)) {
    throw new RangeError("Unsafe sum");
  }
  return result;
}

function quoteCart(input: CartInput): Quote {
  const percent = input.discountPercent;

  if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
    throw new RangeError("Invalid percent");
  }

  const rows: QuotedLine[] = [];
  let gross = 0;

  for (const line of input.lines) {
    if (!line.sku.trim()) {
      throw new RangeError("Empty SKU");
    }

    if (!Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new RangeError("Invalid price or quantity");
    }

    const rowTotal = line.unitPriceCents * line.quantity;

    if (!Number.isSafeInteger(rowTotal)) {
      throw new RangeError("Line item overflow");
    }

    gross = checkedAdd(gross, rowTotal);
    rows.push({ sku: line.sku, totalCents: rowTotal });
  }

  rows.sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );

  const scaledDiscount = gross * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    throw new RangeError("Discount overflow");
  }

  const discount = Math.floor(scaledDiscount / 100);

  return Object.freeze({
    rows: Object.freeze(rows.map(row => Object.freeze(row))),
    grossCents: gross,
    discountCents: discount,
    netCents: gross - discount
  });
}

function check(value: unknown, message: string): asserts value {
  if (!value) throw new Error(message);
}

function expectRangeError(action: () => unknown): void {
  let observed = false;

  try {
    action();
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    observed = true;
  }

  check(observed, "Expected RangeError");
}

function runDemo(): void {
  const book = {
    sku: "BOOK",
    unitPriceCents: 12_000,
    quantity: 2
  };

  const pen = {
    sku: "PEN",
    unitPriceCents: 6_000,
    quantity: 1
  };

  const lines = [pen, book];
  const cart: CartInput = {
    lines,
    discountPercent: 10
  };

  const first = quoteCart(cart);
  const second = quoteCart(cart);

  check(first.grossCents === 30_000, "Wrong gross");
  check(first.discountCents === 3_000, "Wrong discount");
  check(first.netCents === 27_000, "Wrong net");
  check(first.rows[0]?.sku === "BOOK", "Wrong row order");
  check(first.rows[1]?.sku === "PEN", "Wrong row order");

  // Caller array order was not mutated.
  check(lines[0] === pen, "Mutated input order");
  check(lines[1] === book, "Mutated input order");
  check(book.quantity === 2, "Mutated input element");

  // Result contents have equivalent meaning;
  // do not require identical reference identity.
  check(first !== second, "Expect each call creates a new Quote");
  check(
    first.netCents === second.netCents,
    "Same input must yield same net"
  );

  // Mutate caller data ONLY AFTER the call completed.
  // Old result keeps snapshot of computed scalars.
  book.quantity = 10;

  check(first.netCents === 27_000, "Old output changed");

  const afterChange = quoteCart(cart);
  check(afterChange.netCents === 113_400, "Wrong for updated input");

  const empty = quoteCart({
    lines: [],
    discountPercent: 10
  });

  check(empty.grossCents === 0, "Empty cart must have gross=0");
  check(empty.netCents === 0, "Empty cart must have net=0");

  expectRangeError(() =>
    quoteCart({
      lines: [{ sku: "BAD", unitPriceCents: -1, quantity: 1 }],
      discountPercent: 10
    })
  );

  expectRangeError(() =>
    quoteCart({
      lines: [{ sku: "MAX", unitPriceCents: Number.MAX_SAFE_INTEGER,
                quantity: 2 }],
      discountPercent: 10
    })
  );

  console.log("PASS: local mutation and input non-interference");
  console.log(first);
}

runDemo();
```

### 15.1. Note that mutating inputs after the call does not make the prior computation impure

In the program, `book.quantity = 10` happens **after** `first` and `second` were already created. That is mutation **performed by the caller**, not by `quoteCart`. The earlier result retains the scalar values computed when the function ran.

A new call `quoteCart(cart)` has **inputs with different contents**, so a different output does not violate determinism.

Specifically, with `book` changed from 2 to 10:

```text
BOOK: 10 × 12,000 = 120,000
PEN:   1 ×  6,000 =   6,000

gross = 126,000
discount 10% = 12,600
net = 113,400
```

### 15.2. Why does the program check more than just output?

Assertions on `lines[0]`, `lines[1]`, and `book.quantity` detect **side effects on inputs**—a bug that a test checking only `netCents` could miss.

### 15.3. Why not log inside `quoteCart`?

`console.log` belongs to the **observation/execution layer** of `runDemo`, outside the core. This separation keeps `quoteCart` purely expressive of the calculation and easy to use in pure pipelines, tests, or parallel runs when inputs are stable.

### 15.4. A testing limitation to remember

The example test suite does not universally prove purity. A function could still write external state that tests did not observe. Combine **contracts, reference-path reviews, and non-interference checks**.

## 16. Testing: right values and un-interfered inputs

A dedicated test plan for this topic should cover two axes.

**Axis A — computational correctness:**

- Normal inputs → hand-computed expected values.
- Empty inputs → contracted result.
- Boundary points → value-validation policies.
- Invalid inputs/overflow → expected error types.
- Same stable inputs → value-equivalent outputs.

**Axis B — no observable effects:**

- Source arrays preserve order, length, and elements.
- Nested objects are not mutated.
- No writes to caches/globals inside the core.
- Builders do not leak via callbacks or external properties.
- Post-call mutations by the caller do not alter already-received output snapshots.

### 16.1. Test catching `sort` mutation

```ts
function sortedCopy(input: readonly number[]): number[] {
  const result = [...input];
  result.sort((a, b) => a - b);
  return result;
}

const source = [8, 2, 5];
const before = [...source];
const sorted = sortedCopy(source);

check(sorted.join(",") === "2,5,8", "Wrong result");
check(source.join(",") === before.join(","), "Mutated input");
```

If an author accidentally changes `result.sort` to `input.sort` (by loosening types), the non-interference test catches it.

### 16.2. Testing nested aliases

```ts
const items = [{ sku: "A", quantity: 1 }];

const changed = items.map(item => ({
  ...item,
  quantity: item.quantity + 1
}));

check(items[0].quantity === 1, "Mutated nested input");
check(changed[0].quantity === 2, "Wrong output");
```

When objects nest deeper, write tests targeting the exact reference paths at risk of mutation.

### 16.3. Do not overuse `Object.freeze` in tests

Inputs can be frozen to expose certain wrong mutations:

```ts
const frozen = Object.freeze([1, 2, 3]);

// frozen.push(4); // Type error;
// at runtime in strict mode, mutating a frozen array usually throws.
```

Yet `Object.freeze` is shallow. If elements are mutable objects, freezing the array does not forbid mutating element properties. Tests must not treat one `freeze` call as proof against side effects at every depth.

### 16.4. Property testing: output structure determined by inputs

For `doubled`:

```ts
const values = [1, -2, 0, 5];
const result = doubled(values);

check(result.length === values.length, "Wrong length");

for (let i = 0; i < values.length; i++) {
  check(result[i] === 2 * values[i], "Wrong mapping");
}
```

Property-based generators can test many input sequences in domains free of unintended arithmetic errors. Still, properties do not replace specific expected examples and input non-mutation checks.

## 17. Relation to composition, Functor, Monad, and immutability

Pure transformations can be **composed**:

```ts
const trim = (text: string): string => text.trim();
const upper = (text: string): string => text.toUpperCase();

const normalized = (text: string): string =>
  upper(trim(text));
```

With no external effects, we can reason about results directly from the chain of calculations without tracking state-write histories.

### 17.1. Functor laws stated by value

For `Array.map` and two pure functions `f`, `g`:

\[
map(g, map(f, xs)) \equiv map(g\circ f, xs)
\]

where `≡` means **result contents are equivalent under the contract**. Avoid interpreting it as every object in both pipelines having identical **reference identity**.

If callbacks write logs or mutate external objects, different compositions can behave differently, especially with lazy evaluation, short-circuiting, or parallelization.

### 17.2. State transitions as values, instead of hidden state

A transition:

```ts
type State = Readonly<{ balanceCents: number }>;

function deposit(
  state: State,
  amountCents: number
): State {
  if (!Number.isSafeInteger(amountCents) || amountCents < 0) {
    throw new RangeError("Invalid deposit amount");
  }

  const newBalance = state.balanceCents + amountCents;

  if (!Number.isSafeInteger(newBalance)) {
    throw new RangeError("Balance out of range");
  }

  return { balanceCents: newBalance };
}
```

keeps the old state and returns a new state. This model supports reasoning about stateful computations through data types like `State<S,A>` in FP libraries, without requiring beginners to implement Monads right away.

### 17.3. Conditions for algebraic laws to hold meaningfully

- Functions receive values in valid domains.
- Equality relation is clearly defined.
- Callbacks produce no effects that alter context.
- No hidden data sources alter outcomes.
- Errors/exceptions follow the same model.

A library having a `map` method does not automatically prove every user-supplied callback is pure.

## 18. Functional core – imperative shell and effect boundaries

Real applications always need effects: persisting data, sending emails, updating UI, reading the clock, or calling gateways. Functional style does not deny I/O; it **keeps those effects at clear boundaries**.

Diagram:

```mermaid
flowchart TD
  R["Request / External input"] --> V["Validate & snapshot"]
  V --> P["Functional core: pure decisions"]
  P --> Q["Value / New state / Command data"]
  Q --> X["Imperative shell: execute I/O"]
  X --> O["DB / Network / UI / Log"]
```

### 18.1. Separating calculation from sending email

Avoid mixing:

```ts
async function calculateAndSend(
  cart: CartInput,
  email: string
): Promise<Quote> {
  const quote = quoteCart(cart);

  // Assumption: sendEmail is an effectful network operation.
  await sendEmail(email, quote);

  return quote;
}
```

This is an **effectful** orchestration function, even though `quoteCart` inside remains a pure core. Never call `calculateAndSend` as a whole pure.

### 18.2. Representing intent as data

```ts
type EmailCommand = Readonly<{
  to: string;
  subject: string;
  amountCents: number;
}>;

function buildReceipt(
  email: string,
  quote: Quote
): EmailCommand {
  return {
    to: email,
    subject: "Order confirmation",
    amountCents: quote.netCents
  };
}
```

`buildReceipt` only creates **a description of the action**, without sending it. An adapter executes `EmailCommand` after business decisions finish.

Never confuse **creating command/event data** with **executing commands/events**. External execution still needs retry, idempotency, and infrastructure error handling.

### 18.3. Local mutation in the shell can be appropriate

An HTTP handler, repository, or caching layer may need to mutate state. Define their ownership and responsibilities clearly. What matters is that **core calculation rules** need no knowledge of those effects during testing and reuse.

## 19. Performance, memory, and concurrency trade-offs

Choosing local mutation is often a balanced trade-off:

| Approach | Benefit | What to watch |
| --- | --- | --- |
| No mutation, always build via spread/map | Readable declarative style | Can allocate many temporary objects |
| Private per-call mutable builder | Reduces intermediate allocations, loop-friendly | Must guarantee no aliasing/leaks |
| Mutate input directly | Can save a copy | Breaks pure contract, error-prone when shared |
| Persistent data structures | Share versions via structural sharing | Complexity and different access traits |
| Internal memoization | Avoids recomputation on certain workloads | Must handle hidden state and concurrency |
| Controlled mutation in shell | Fits I/O-heavy systems | Needs proper transactions/locking/ownership |

### 19.1. Local builders can help CPU and GC

```ts
function squares(values: readonly number[]): number[] {
  const out: number[] = [];

  for (const value of values) {
    out.push(value * value);
  }

  return out;
}
```

This can avoid creating multiple intermediate arrays like `values.map(...).filter(...).map(...)` across multi-step pipelines. Yet **never claim it is always faster**: JITs, libraries, input sizes, and runtime optimizations can shift results.

Benchmark realistic workloads before picking an approach for performance reasons.

### 19.2. Never leak builders across tasks

If two tasks write to a global array or static builder, locality is lost. In Java or JavaScript environments using workers/shared memory, races and synchronization become real problems.

If each task operates on its own snapshot and returns its own result, no locks are needed to guard **its private builder**. Combining results still must obey the right laws, especially when parallel reductions split work in multiple ways.

### 19.3. Immutability does not automatically guarantee transactions

Two requests can both compute pure decisions from the same inventory snapshot and both return "in stock". If both commit without atomic checks/versioning, overselling can occur.

**Pure decisions** make logic testable; **transaction / concurrency control** remains necessary at execution boundaries.

### 19.4. Do not optimize before locating side effects

Clarify aliasing and ownership first, test correctness and non-interference, and only then measure allocations, CPU, GC, and contention. A transformation that corrupts input data even while running faster is not an acceptable optimization if the contract requires purity.

## 20. Common misconceptions

1. **"Pure functions cannot use `let`."** False: reassigning a private local variable need not be an observable effect.
2. **"Seeing `push` means the function is impure."** Not necessarily: `push` on a fresh private array can be an internal detail of building a result.
3. **"Local variable names guarantee the object belongs solely to the function."** False: a variable can hold an alias to a parameter or global.
4. **"No setters means an object is immutable."** Not guaranteed: nested references or accessors can still change state.
5. **"`readonly` freezes JavaScript objects at runtime."** False: it is primarily a TypeScript type constraint.
6. **"`Object.freeze` deep-freezes by default."** False: it acts shallowly on the passed object itself.
7. **"Spread `{...obj}` deep-copies every property."** False: nested references remain shared.
8. **"Array `sort()` returns a new array without modifying input."** False: `sort` mutates the array it is called on.
9. **"A callback typed `(x)=>y` is definitely pure."** False: function types do not encode side effects.
10. **"Reading a property is always pure."** False: getters and Proxies can execute effectful logic.
11. **"Variables closed over in a closure are local, so they cause no state."** False: closures retain state across multiple calls.
12. **"Two arrays with identical contents must satisfy `===`."** False: reference identity differs from value equality.
13. **"If a function always returns the same number, it is definitely pure."** False: it can still log, cache, or mutate globals.
14. **"If a function writes no external state, it is definitely pure."** Insufficient: it may read clocks, random sources, or mutable globals.
15. **"Exceptions are always identical to a data write."** No: exceptions are control/error effects; error models and totality need separate specification.
16. **"Creating new objects is always unobservable."** Not strictly true in JavaScript, because identity and resources can be observed.
17. **"One test with right output proves no side effects."** No: inspect aliases, external state, and callbacks.
18. **"Mutating input after the function returns proves the function is impure."** False: that is caller mutation; the earlier output may remain stable.
19. **"Copying the outer array is enough to protect all nested objects."** False: shallow copies leave nested aliases unprotected.
20. **"Local mutation breaks composability of every function."** Not when mutation is encapsulated without leaking, under appropriate value relations.
21. **"Using `map` or `reduce` automatically guarantees purity."** False: callbacks can still cause effects.
22. **"Immutability makes every parallel execution automatically safe."** False: safe publication, lawful combination, and transactions/I/O still matter.
23. **"Banning all mutation is always resource-optimal."** No: it can create extra copies and increase memory pressure.
24. **"Functional Programming cannot use builders."** False: private builders are a practical implementation strategy in many systems.
25. **"Freezing a caller's object is local mutation."** False: altering an already-existing external object is an observable effect.
26. **"A global cache can be called inside a pure method if it only speeds things up."** Not automatically; global caches hold state, and one must check whether results or effects depend on them.
27. **"Wrapping I/O in a function named `compute` makes it pure."** False: function names do not alter behavioral nature.
28. **"Purity requires every output to have the same reference."** False: reasoning is typically by value, not physical identity.
29. **"A synchronous callback cannot leak a builder."** False: a callback can store the reference externally.
30. **"Ownership only matters in C++/Rust."** False: even without strong ownership types, TypeScript and Java face real aliasing bugs.

## 21. Practice exercises

**Exercise 1 — Local variables.** Analyze a sum function using `let sum` and a `for` loop. Why is `sum += value` not enough to call the function impure?

**Exercise 2 — Aliasing.** Given `function f(xs: number[]) { const ys = xs; ys.push(1); }`, why does `f` mutate caller data even though `ys` is a local variable?

**Exercise 3 — Copy-on-write.** Write two versions of appending to an array: one mutating input, one not mutating input. Propose a test distinguishing them.

**Exercise 4 — sort.** Write `sortedAsc(values: readonly number[]): number[]` using `slice().sort(...)`. Verify both result and input afterward.

**Exercise 5 — Shallow copy.** Why can `const copy=[...objects]; copy[0].count++` mutate an object in the original array? Fix the transformation by creating fresh element objects.

**Exercise 6 — readonly.** Compare `Readonly<{ items: string[] }>` and `Readonly<{ items: readonly string[] }>`. What differs when calling `push`? What can still happen via a mutable alias held by the caller?

**Exercise 7 — Object.freeze.** Freeze `{ nested: { value: 1 } }`. Can `nested.value` still be mutated? How do you restrict nested mutations for a concrete structure?

**Exercise 8 — Closures.** Write `makeCounter` using `let count` and an increment callback. Why is the returned callback impure? Write a `step(state) → new state` version.

**Exercise 9 — Callbacks.** `mapValues(xs, fn)` allocates its own array and calls `fn`. If `fn` mutates a global `audit` array, is the call to `mapValues` pure?

**Exercise 10 — Getters.** An object has a `value` getter incrementing a global variable on every read. Does a function simply reading `input.value` cause an effect?

**Exercise 11 — Reference identity.** Two calls to `doubleValues([1,2])` return two new arrays with equal contents. Distinguish `===` from value checks, and explain the equivalence model when applying Functor laws.

**Exercise 12 — Errors.** `parsePositive(text)` can encounter invalid input. Compare throwing `RangeError` vs. returning `Result<number, ParseError>` when composing multiple operations.

**Exercise 13 — Time.** Refactor `isExpired(deadline)` calling `Date.now()` internally into a pure computation with an explicit time parameter. Write tests before, at, and after deadline.

**Exercise 14 — Hidden effects.** Is `const result=[...input].sort((a,b)=>{log.push(a);return a-b;})` a pure transformation? Why is copying the input alone insufficient?

**Exercise 15 — Leaking a builder.** Write an example creating a fresh array yet storing it in a global before appending elements. Pinpoint when the reference is published.

**Exercise 16 — Quoting.** With a cart of two BOOK items at 12,000 and one PEN at 6,000, 10% discount, compute expected `Quote`. List the three local mutations in section 14's code.

**Exercise 17 — Non-interference.** Outline a short test suite proving `quoteCart` does not mutate input order, item quantities, or change previously returned outputs when the caller mutates data afterward.

**Exercise 18 — Performance.** Why can a local builder reduce intermediate arrays yet never be assumed universally faster than `map/filter/reduce`? Propose a fair benchmark setup.

**Exercise 19 — Concurrency.** Two requests share an input snapshot yet each creates its own output builder. Which part needs no lock? Which part still needs a transaction if both decide to deduct from the same balance?

**Exercise 20 — Architectural design.** A function computes prices, writes logs, and sends emails. Split it into a pure function constructing `Quote`/`EmailCommand` and an imperative shell executing I/O. Why is this a good boundary?

### Suggested answers

- **Exercise 1:** `sum` belongs to the current call with no external aliases; addition solely builds the result value.
- **Exercise 2:** `ys` and `xs` reference the same caller array; `push` mutates the shared object.
- **Exercise 3:** In-place uses `xs.push(x)`; copy-on-write uses `const next=[...xs]; next.push(x); return next`. Tests assert input contents remain unchanged.
- **Exercise 4:** `const out=values.slice(); out.sort((a,b)=>a-b); return out;`. Test `[8,3,5]→[3,5,8]` while input stays `[8,3,5]`.
- **Exercise 5:** `copy[0]` aliases the original object; fix with `objects.map(o=>({...o,count:o.count+1}))` if relevant fields are scalars.
- **Exercise 6:** The second forbids `push` through the readonly-typed variable; both still require managing runtime mutable aliases.
- **Exercise 7:** `Object.freeze` is shallow so nested objects remain mutable; copy/freeze along nested paths or use immutable value objects.
- **Exercise 8:** The callback writes `count` retained in the closure and returns different values per call; `step(state)` returns a new state without mutating old state.
- **Exercise 9:** No, the overall call mutates `audit` through the callback; a pure-mapper contract is a prerequisite.
- **Exercise 10:** Yes, the getter executes code on every access; reading a property is not pure data access by default.
- **Exercise 11:** `===` is false for two newly allocated arrays; values match element-by-element. Functor laws generally consider value equivalence rather than identity.
- **Exercise 12:** Exceptions represent errors while affecting control flow; `Result` turns errors into typed data suited for pipeline composition.
- **Exercise 13:** `isExpiredAt(deadline,now) {return now > deadline;}`; test before/at → false, after → true if the contract uses `>`.
- **Exercise 14:** Impure because the comparator appends to global `log`, even though the array was copied.
- **Exercise 15:** `const out=[]; shared.push(out); out.push(x)`; the reference is published at `shared.push(out)`.
- **Exercise 16:** `gross=30_000`, `discount=3_000`, `net=27_000`; local mutations: `gross`, `rows.push`, and `rows.sort`.
- **Exercise 17:** Snapshot input beforehand, call `quoteCart`, assert array and items unchanged; afterward caller mutates item, prior output keeps computed primitive scalars.
- **Exercise 18:** It can avoid allocating intermediate collections, yet runtime/JIT/GC affect outcomes; benchmark with identical inputs, warmup, and terminal output consumption.
- **Exercise 19:** Each request's private builder needs no lock to guard the builder itself; updating a shared balance still requires atomic checks/transactions/versioning.
- **Exercise 20:** Core builds pure `Quote` and `EmailCommand` data; adapters call logger/email/DB and handle timeouts, retries, and idempotency.

## Conclusion

**Controlled local changes differ from observable changes in ownership boundaries and aliasing possibilities, not merely where a variable is declared.** A `let` changing in a loop or a freshly allocated builder array receiving `push`/`sort` before returning can be an implementation detail of a pure transformation. Yet if the same operations mutate inputs, global state, leaked objects, or reused closures, they create side effects observable by callers.

To design in Functional Programming style, **explicitly define input data, control ownership of mutable regions, avoid leaking builders, understand the limits of shallow copies and `readonly`, and test both outputs and non-interference**. When I/O, clocks, randomness, or commits are needed, place them at the imperative shell boundary and let decision cores work on deterministic values.

This perspective avoids dogmatically banning every assignment while preserving the core benefits of pure functions: **predictable results, composable transformations, meaningful tests, and reduced dependence on shared state**.
