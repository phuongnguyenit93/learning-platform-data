# Function Values, Object Identity, and the Meaning of Function Comparison

In functional programming, **functions are values**: they can be assigned to variables, passed as arguments, stored in data structures, or returned from other functions. Yet "functions are values" does not mean two identically written functions are treated by the language as the same object, nor does comparing two functions with `===` tell us whether they compute the same thing.

In JavaScript/TypeScript, a function is also an **object with reference identity** (*object identity*). Two closures can return identical results for every input yet have different references; conversely, a single function keeping the same reference while reading mutable state can return different results at different times. Understanding both layers of meaning is essential for designing higher-order function APIs, memoization, callbacks, subscriptions, and safe algebraic transformations.

This lesson belongs to the **Functions and Expressions** chapter of the `FUNCTIONAL_PROGRAMMING` module. Its ideas connect to **pure functions**, immutable data, composition, side effects, and reasoning about Functor/Monad at the language-model level.

> **Convention:** TypeScript snippets are small, usually self-contained examples; when multiple snippets declare the same variable names, treat them as separate illustrative scopes. `===` comparisons in this lesson refer to JavaScript semantics, not mathematical equivalence proofs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **functions as first-class values** and distinguish function body, function object, and function call.
2. Predict the results of `===` and `Object.is` when comparing two function variables, two closure-creating expressions, `bind` functions, and methods.
3. Distinguish **referential identity**, **extensional equivalence**, and **observational equivalence**.
4. Understand why **same reference does not guarantee same result over time**, and **different references do not prove two functions differ in meaning**.
5. Leverage function identity to manage callbacks, unsubscribing, and `Map`/`WeakMap` caches, and recognize bugs caused by recreating functions.
6. Recognize the limits of comparing source-code strings and finite tests; interpret Functor/Monad laws properly when both sides return new functions or objects.

## 2. Functions Are Values: More Than Call Syntax

In imperative programming, we may be used to viewing a function as "a piece of code to execute." In functional programming, we add another perspective: **a function can be passed around like data**.

~~~ts
type Unary = (value: number) => number;

const double: Unary = n => n * 2;
const increment: Unary = n => n + 1;

// Assign a function value to another variable.
const operation: Unary = double;

// Pass a function as an argument.
function apply(value: number, f: Unary): number {
  return f(value);
}

apply(5, double);    // 10
apply(5, increment); // 6

// Store functions in a list.
const transformations: readonly Unary[] = [double, increment];
transformations.map(fn => fn(5)); // [10, 6]
~~~

`double` and `increment` are **function values**. The expression `double(5)` is a **function call** with argument `5` evaluating to `10`. Do not confuse the two operations:

~~~ts
const f = double;    // Reference to the function, not calling it.
const value = double(5); // Call the function, receive the number 10.
~~~

This is the foundation of **higher-order functions** — functions that accept functions or return functions. Operators like `map`, `filter`, `reduce`, and `flatMap` all rely on passing functions as values.

### Functions Can Also Be Returned

~~~ts
function makeAdder(offset: number): (value: number) => number {
  return value => value + offset;
}

const add3 = makeAdder(3);
const add10 = makeAdder(10);

add3(4);  // 7
add10(4); // 14
~~~

`makeAdder` does not return a number; it returns **an invocable value**. The returned function remembers the `offset` parameter via a **closure**, even after the `makeAdder` call has finished. The identity of these created functions is the focus of the following sections.

## 3. In JavaScript, Functions Are Objects with Identity

For primitive values such as numbers or strings, `===` compares according to primitive-value rules. For **objects**, including functions, `===` primarily asks: *do both variables point to the exact same object?*

~~~ts
const first = (n: number) => n + 1;
const alias = first;
const second = (n: number) => n + 1;

console.assert(first === alias);  // true: same function object.
console.assert(first !== second); // true: two distinct function objects.

console.assert(first(10) === second(10)); // true: same result 11.
~~~

**Key point:** Two expressions `n => n + 1` that look textually identical create **two separate function objects** when evaluated separately. `===` does not analyze function bodies, test inputs, or prove two computations share the same meaning.

### Aliases Do Not Create New Functions

~~~ts
function square(n: number): number {
  return n * n;
}

const refA = square;
const refB = square;
console.assert(refA === refB); // true
~~~

Both variables receive the **same existing function value**. The `function` keyword versus `=>` syntax is not what determines equality; what decides here is **whether a new object is created or an existing reference is copied**.

### Ordinary Objects Follow the Same Rule

~~~ts
const a = { value: 1 };
const b = { value: 1 };
const c = a;

console.assert(a !== b); // true: two objects.
console.assert(a === c); // true: same object.
~~~

Functions are an instance of this **object identity** principle, with the added ability to be called.

## 4. Evaluating the Same Function Expression Can Create Multiple Objects

Consider where a **function-creating expression** is evaluated:

~~~ts
function makeMultiplier(factor: number) {
  return (n: number): number => n * factor;
}

const times2a = makeMultiplier(2);
const times2b = makeMultiplier(2);
const times3 = makeMultiplier(3);

console.assert(times2a !== times2b);
console.assert(times2a(5) === times2b(5)); // 10
console.assert(times2a(5) !== times3(5));  // 10 differs from 15
~~~

Each call to `makeMultiplier` evaluates `n => n * factor` in a fresh lexical environment and creates a new function value. Two closures can hold the same `factor = 2` yet still **differ in identity**.

~~~ts
const callbacks = [1, 2, 3].map(
  number => () => number
);

callbacks[0](); // 1
callbacks[1](); // 2
callbacks[2](); // 3

console.assert(callbacks[0] !== callbacks[1]);
~~~

Each element holds a new function capturing `number` from its corresponding callback execution. This is a useful way to represent deferred computations, while also explaining why repeatedly rebuilding callbacks can alter reference-comparison outcomes.

**Distinction:**

| Expression | Meaning | Creates a New Function? |
|---|---|---|
| `const g = f` | Copies the reference to function value `f` | No |
| `const g = (x) => f(x)` | Creates a wrapper function calling `f` | Yes |
| `const g = makeAdder(3)` | Calls a factory returning a closure | Usually yes in this example |
| `const g = f.bind(obj)` | Creates a function with bound receiver/arguments | Yes |
| `const g = obj.method` | Reads a property holding a function value | No, unless a getter creates a new function |

A **function declaration** at a scope's level also creates a stable binding to a function value within that scope. However, if that declaration sits **inside a factory function call**, each call to the factory can have its own environment and function value. Do not conclude "named functions are always program-wide singletons."

## 5. What Do Function Comparison Operators Actually Check?

In JavaScript, common options are `===`, `!==`, `Object.is`, and `==`.

~~~ts
const f = (x: number) => x * 2;
const same = f;
const g = (x: number) => x * 2;

console.assert(f === same);
console.assert(Object.is(f, same));

console.assert(f !== g);
console.assert(!Object.is(f, g));
~~~

For **two values that are genuinely function objects**, `===` and `Object.is` check the exact same identity relation. The famous difference between `Object.is` and `===` involves numeric values like `NaN` and `+0`/`-0`, not an ability to compare the contents of two functions:

~~~ts
console.assert(NaN !== NaN);
console.assert(Object.is(NaN, NaN));

console.assert(+0 === -0);
console.assert(!Object.is(+0, -0));
~~~

`==` does not help compare the meaning of two functions. When both sides are objects, it also checks identity; across different types, it introduces hard-to-read coercion rules. **Use `===`** when the real goal is checking reference identity.

### Questions Not Answered by ===

`f === g` **does not** answer:

- Do `f(x)` and `g(x)` equal each other for all `x`?
- Do both functions have the same side effects?
- Do both calls throw the same errors or terminate identically?
- Do both functions have the same runtime cost, I/O call count, or log order?
- Is the source code of both functions identical?

It only tells you whether the two compared values have the **same function object identity**.

## 6. Three Levels of "Equality" to Distinguish

When saying "two functions are equal," specify the criterion first.

### Level 1 — Referential Identity

\[
f \equiv_{\mathrm{ref}} g
\quad\Longleftrightarrow\quad
\text{f and g reference the same function object}.
\]

Checked with `f === g` in JavaScript. This relation is **directly computable at runtime**, useful for managing callbacks, `Map` keys, or reference-based memoization.

### Level 2 — Extensional Equivalence

For two pure, total functions \(f,g:A\to B\) and a chosen equality relation on \(B\):

\[
f \equiv_{\mathrm{ext}} g
\quad\Longleftrightarrow\quad
\forall x\in A,\ f(x)=g(x).
\]

Two distinct function objects can be extensionally equivalent:

~~~ts
const plusOne = (x: number) => x + 1;
const successor = (x: number) => 1 + x;

console.assert(plusOne !== successor);
console.assert(plusOne(5) === successor(5));
~~~

**Warning:** One example `x = 5` does not prove both functions yield the same result for **every** JavaScript input. Over exact mathematical integers, addition's commutativity gives us a proof; when moving to IEEE 754 `number`, examine cases like `NaN`, infinities, `-0`, and the desired equality relation. State equivalence only over a **defined domain**.

### Level 3 — Observational Equivalence

Two computations are considered observationally equivalent if within a **specified context and observation model**, replacing one computation with the other produces no difference observable by users or the system.

Observations can include results, exceptions, logs, mutated state, I/O, event order, or termination:

~~~ts
const quiet = (n: number): number => n * 2;
const noisy = (n: number): number => {
  console.log("Doubling");
  return n * 2;
};

quiet(4); // 8, no log.
noisy(4); // 8, with log.
~~~

With respect to the **returned numeric value**, both functions match for appropriate numeric inputs. However, if console logs are included in observable behavior, they are **not equivalent**.

### Summary Table

| Criterion | What Does It Ask? | Can It Be Concluded from `===`? |
|---|---|---|
| Referential identity | Do both variables point to the same function object? | **Yes** |
| Same output for all inputs | Do both computations produce the same output across the domain? | **No** |
| Same observable behavior | Are results, errors, and effects equivalent under the model? | **No** |
| Same TypeScript type | Do both functions have compatible signatures? | **No**; types are a separate question |

Therefore, in design and testing discussions, avoid saying "two functions are equal" without specifying **equal in what sense**.

## 7. Closures Preserve Environments, Not Immutability

A closure carries not only a function body, but also a link to the **lexical environment** where it was created. That environment can contain immutable values **or mutable state**.

~~~ts
function makeFixedAdder(offset: number) {
  return (n: number) => n + offset;
}

const add7 = makeFixedAdder(7);
console.assert(add7(3) === 10);
console.assert(add7(3) === 10);
~~~

If `offset` is not mutated and the computation has no effects, the returned function yields the same result for the same input. Yet the following closure is also syntactically valid:

~~~ts
function makeCounter() {
  let count = 0;
  return () => {
    count += 1;
    return count;
  };
}

const counter = makeCounter();
const alias = counter;

console.assert(counter === alias); // true
console.assert(counter() === 1);
console.assert(alias() === 2);
console.assert(counter() === 3);
~~~

**Same function object**, yet results change because it holds **hidden state**. Referential identity does not imply *purity* or stability of results.

### Closures Capture Bindings, Not Value Snapshots

~~~ts
let multiplier = 2;
const multiply = (n: number) => n * multiplier;
const sameMultiply = multiply;

console.assert(multiply === sameMultiply);
console.assert(multiply(5) === 10);

multiplier = 4;
console.assert(sameMultiply(5) === 20);
~~~

The function value's reference did not change, yet the contents of the variable read inside changed. For objects, `const` also only prevents **reassigning the binding**, not mutating the object:

~~~ts
const config = { multiplier: 2 };
const calculate = (n: number) => n * config.multiplier;

config.multiplier = 4;
console.assert(calculate(5) === 20);
~~~

**Functional-style design:** if you want a pure closure, keep captured values effectively immutable or pass dependent values as explicit parameters. That matters far more than whether the function reference changes.

## 8. Functions Can Carry Mutable Properties Like Objects

JavaScript allows attaching properties to a function object:

~~~ts
type TaggedFunction = ((n: number) => number) & {
  label: string;
};

const fn = ((n: number) => n + 1) as TaggedFunction;
fn.label = "increment";

const alias = fn;
console.assert(alias === fn);
console.assert(alias.label === "increment");

fn.label = "successor";
console.assert(alias.label === "successor");
~~~

Thus, **functions are values**, yet not every function object is immutable. Properties on a function object can be mutated without changing its identity; those properties can also be observed by other code.

In functional design, it is usually better to **separate metadata from behavior**:

~~~ts
type Rule = Readonly<{
  id: string;
  run: (value: number) => number;
}>;

const rule: Rule = {
  id: "increment",
  run: n => n + 1
};
~~~

When you need to know *which business rule* is being used, comparing `rule.id` (under an identifier contract) is usually clearer than comparing two callback references. Still, `id` must be governed by the system, not assigned arbitrarily or assumed to prove two implementations behave identically merely because their IDs match.

## 9. `bind` Creates a New Function Even with the Same Source and Arguments

`Function.prototype.bind` creates a **new bound function object**, fixing the `this` receiver and optionally pre-fixing arguments:

~~~ts
const counter = {
  base: 10,
  add(this: { base: number }, n: number): number {
    return this.base + n;
  }
};

const bound1 = counter.add.bind(counter);
const bound2 = counter.add.bind(counter);

console.assert(bound1(5) === 15);
console.assert(bound2(5) === 15);
console.assert(bound1 !== bound2);       // Two new bound functions.
console.assert(counter.add === counter.add); // Same method object.
~~~

Each call to `bind` returns a different function object, even with the same receiver and pre-bound arguments. Therefore, `===` cannot tell whether two bound functions mean the same thing.

~~~ts
function add(a: number, b: number): number {
  return a + b;
}

const add5a = add.bind(null, 5);
const add5b = add.bind(null, 5);

console.assert(add5a(2) === add5b(2)); // Both 7.
console.assert(add5a !== add5b);       // Different objects.
~~~

**Practical consequence:** if you registered `obj.handler.bind(obj)` as a callback, calling `obj.handler.bind(obj)` again to unregister will not supply the same reference. Store the `bind` result in a stable variable.

## 10. Object Methods: Function and Receiver Are Two Separate Things

When a method lives on a class prototype, multiple instances usually share the **same function object**, yet when invoked via each instance, `this` can differ.

~~~ts
class Counter {
  constructor(readonly base: number) {}

  add(n: number): number {
    return this.base + n;
  }
}

const a = new Counter(10);
const b = new Counter(20);

console.assert(a.add === b.add); // true: same method on prototype.
console.assert(a.add(5) === 15);
console.assert(b.add(5) === 25);
~~~

Here, `a.add === b.add` only states that both property accesses return the **same function object**. It does not state that **two calls with different receivers** must yield the same result.

Detaching a method from its object:

~~~ts
const standalone = a.add;
// standalone(5) may throw TypeError or lack a valid receiver
// when the method body tries to access this.base.

const bound = a.add.bind(a);
console.assert(bound(5) === 15);
~~~

A method call involves both **the invoked function and the receiver bound by the call**. That is why comparing the function object alone is sometimes insufficient to determine an operation's behavior.

### Exception: Getters Creating a New Function on Every Read

~~~ts
const service = {
  get handler() {
    return (n: number) => n + 1;
  }
};

console.assert(service.handler !== service.handler);
~~~

The `handler` property is a **getter**; every access evaluates a fresh function expression. Therefore, claiming "`obj.method === obj.method` is always true" is an overgeneralization — check whether the property actually returns a stored function value or creates a new one.

## 11. Comparing Functions as `Map` Keys and `Set` Elements

`Map` and `Set` in JavaScript can use function objects as keys or elements. When a function is used as a key, lookup uses **object identity**, not output equivalence.

~~~ts
type Transform = (n: number) => number;

const first: Transform = n => n + 1;
const second: Transform = n => n + 1;
const alias = first;

const registry = new Map<Transform, string>();
registry.set(first, "first");
registry.set(second, "second");

console.assert(registry.size === 2);
console.assert(registry.get(alias) === "first");
console.assert(registry.get(second) === "second");
~~~

The same holds for `Set`:

~~~ts
const actions = new Set<Transform>();
actions.add(first);
actions.add(alias);
actions.add(second);

console.assert(actions.size === 2);
~~~

For primitives, `Map`/`Set` use **SameValueZero** (for example, `NaN` counts as the same key); for objects and functions, they still distinguish **by reference**.

`WeakMap` can also use function objects as keys, useful when metadata must track an object's lifetime without keeping the key alive solely because of the map. Yet that convenience does not create an automatic check for mathematical equivalence between functions.

### When to Use a Different Identity Key?

If an application wants to store a *business rule* with stable identity across callback recreations, define a domain-controlled ID:

~~~ts
type Check = Readonly<{
  id: "min-age" | "verified";
  test: (age: number) => boolean;
}>;

const minAge: Check = {
  id: "min-age",
  test: age => age >= 18
};

const activeRules = new Map<Check["id"], Check>();
activeRules.set(minAge.id, minAge);
~~~

Here, the key `"min-age"` represents **domain rule identity**, not function object identity. Contracts are still needed for uniqueness, versioning, and handling rule-content updates.

## 12. Common Bug: Unsubscribing with a Different Function

Many listener APIs require passing the **exact callback reference that was registered** to remove it. Minimal model:

~~~ts
const listeners = new Set<() => void>();

function makeListener(): () => void {
  return () => console.log("changed");
}

listeners.add(makeListener());
const removedWrong = listeners.delete(makeListener());

console.assert(removedWrong === false);
console.assert(listeners.size === 1);
~~~

Two calls to `makeListener()` return two distinct function objects, so `delete` does not match the registered listener.

The right way is to keep the reference:

~~~ts
const listeners = new Set<() => void>();
const handler = () => console.log("changed");

listeners.add(handler);
const removed = listeners.delete(handler);

console.assert(removed === true);
console.assert(listeners.size === 0);
~~~

In browser APIs like `addEventListener`/`removeEventListener`, besides keeping the exact callback reference, you must also match the listener-identifying parameters per the API contract (notably event type and capture options). If using `AbortSignal` to manage subscriptions, ensure the signal's lifetime matches the listening scope.

### Organizing with a Factory

~~~ts
function makeSubscription(onUpdate: () => void) {
  const callbacks = new Set<() => void>();

  return {
    subscribe(): () => void {
      callbacks.add(onUpdate);
      return () => {
        callbacks.delete(onUpdate);
      };
    },
    emit(): void {
      callbacks.forEach(callback => callback());
    }
  };
}

const subscription = makeSubscription(() => console.log("update"));
const unsubscribe = subscription.subscribe();
subscription.emit();
unsubscribe();
~~~

An API returning an `unsubscribe` function frees users from **having to keep or reconstruct the callback** to unregister. Still, if calling `unsubscribe` multiple times is expected, clearly define its idempotence contract; in this example, `Set.delete` after the first call merely returns `false` without throwing.

## 13. Function Identity in Memoization and Caching

A cache keyed by function object can work when storing results **separately per function**:

~~~ts
type NumericFn = (n: number) => number;

const cache = new WeakMap<NumericFn, Map<number, number>>();

function evaluateCached(fn: NumericFn, input: number): number {
  let values = cache.get(fn);
  if (values === undefined) {
    values = new Map<number, number>();
    cache.set(fn, values);
  }

  if (values.has(input)) {
    return values.get(input)!;
  }

  const output = fn(input);
  values.set(input, output);
  return output;
}

const f = (n: number) => n * n;
const g = (n: number) => n * n;

evaluateCached(f, 3); // Cached specifically for f.
evaluateCached(g, 3); // Does not hit f's entry because g !== f.
~~~

Partitioning caches by **function reference** is not wrong: different functions may need separate cache spaces. However, if code continually recreates equivalent functions, the cache becomes **fragmented**, lowering hit rates.

### A More Dangerous Bug: Function Keeps Identity Yet Changes Behavior

~~~ts
let factor = 2;
const multiply = (n: number) => n * factor;

evaluateCached(multiply, 5); // 10 is cached.
factor = 3;
evaluateCached(multiply, 5); // Still 10 in cache in the example above.
// Yet calling multiply(5) directly yields 15.
~~~

Memoization assumes the same key yields sufficiently stable results. When a function reads mutable state, caching by `(function identity, input)` fails to capture all dependencies and can return stale data.

**Design solution:** prefer pure functions; if results genuinely depend on configuration or version, include them in the **cache key** or pass them as **explicit parameters**. Never treat function identity as a certificate of purity.

## 14. Stable Callback Identity Does Not Mean the Closure Has Fresh Data

UI frameworks, subscriptions, or schedulers sometimes compare callbacks by reference to decide whether to re-subscribe or recompute. A stable reference can avoid redundant work, yet if the closure captured an outdated snapshot, it may act on stale data.

~~~ts
function makeMessageHandler(message: string) {
  return () => console.log(message);
}

const oldHandler = makeMessageHandler("old version");
const newHandler = makeMessageHandler("new version");

console.assert(oldHandler !== newHandler);
~~~

If `oldHandler` is kept indefinitely, it continues observing `message` from the earlier call because that parameter belongs to the old closure. If a new handler is created and passed into a reference-based mechanism, that mechanism may need to unsubscribe/resubscribe or recompute.

**Trade-off:** Some frameworks offer hooks or mechanisms to keep callback references stable based on dependency lists. Whichever framework you use, ensure **captured data updates when needed** or move needed values into **call-time parameters**. Optimizing reference identity should never break behavioral meaning.

~~~ts
// Push changing data into parameters:
const showMessage = (message: string) => console.log(message);

showMessage("old version");
showMessage("new version");
~~~

This reduces the risk of a callback outliving the data it captured, whenever the calling contract allows passing data explicitly.

## 15. Comparing Function Outputs Also Requires the Right Equality Relation

Another mistake is saying "two functions are equivalent if they return `===` results." That holds only when the output type and desired equality relation support `===`.

~~~ts
const f = (n: number) => ({ doubled: n * 2 });
const g = (n: number) => ({ doubled: 2 * n });

console.assert(f(3) !== g(3)); // Two result objects have different references.
~~~

To compare **object contents**, you need structural comparison (*deep equality*) or an appropriate observer:

~~~ts
const left = f(3);
const right = g(3);

console.assert(left.doubled === right.doubled); // true
~~~

For arrays, check length, order, and each element. For `Option` or `Result`, compare branches and payloads. For functions returning functions, keep comparing by **behavior on inputs**; comparing references of two fresh closures is usually insufficient.

### NaN, Negative Zero, and Floating-Point Numbers

~~~ts
const sameNaN = (n: number) => Number.NaN;
const anotherNaN = (n: number) => Number.NaN;

console.assert(sameNaN(1) !== anotherNaN(1));
console.assert(Object.is(sameNaN(1), anotherNaN(1)));
~~~

If a contract considers two `NaN` results the same observable value, `Object.is` fits better than `===` here. Yet `Object.is(+0, -0)` is `false`, while `+0 === -0` is `true`. **No single comparison operator is automatically right for every data model.**

## 16. General Equivalence Cannot Be Proven by a Few Tests

Suppose:

~~~ts
const f = (n: number) => Math.abs(n);
const g = (n: number) => n;

for (const n of [0, 1, 2, 10, 100]) {
  console.assert(f(n) === g(n)); // All pass.
}

console.assert(f(-3) !== g(-3)); // Counterexample.
~~~

Five non-negative cases only show both functions **agree on the test set**; they do not prove equality across the whole numeric domain.

We can distinguish three levels of evidence:

1. **Concrete example:** shows an expression holds on one input.
2. **Property-based testing:** generates many inputs to hunt for counterexamples, though usually cannot cover infinite values.
3. **Structural/law-based proof:** reasons for every value in the defined domain, under explicitly stated assumptions.

For very small finite domains, we can test **every** input. For instance, two Boolean functions:

~~~ts
type BoolFn = (a: boolean, b: boolean) => boolean;

const impl1: BoolFn = (a, b) => !(a && b);
const impl2: BoolFn = (a, b) => !a || !b;

const bools = [false, true] as const;

for (const a of bools) {
  for (const b of bools) {
    console.assert(impl1(a, b) === impl2(a, b));
  }
}
~~~

Because `boolean × boolean` has only four input pairs, checking the entire truth table is complete evidence for the **Boolean output value** when both callbacks are pure and always terminate. You still must examine side effects if callbacks are impure.

### Theoretical Limits

For general programs that can contain loops, recursion, exceptions, or non-termination, the problem of deciding whether **two functions behave identically on all inputs** has no general algorithm that always gives the right answer. This is a form of undecidability in computability theory, related to the halting problem.

Therefore, JavaScript **cannot** provide an operator `functionDeepEquals(f,g)` that accurately decides semantic equality for arbitrary functions. This does not prevent proving **specific cases** or designing a finite-domain expression language that can be exhaustively checked.

## 17. Do Not Use `toString` to Conclude Two Functions Are Equivalent

A seemingly plausible idea is comparing source code:

~~~ts
const f = (x: number) => x + 1;
const g = (x: number) => x + 1;

const sourceLooksSame =
  f.toString() === g.toString();
~~~

Even when the resulting strings match, you still have not proven both functions share the same **captured environment**:

~~~ts
function makeAdder(offset: number) {
  return (x: number) => x + offset;
}

const add1 = makeAdder(1);
const add2 = makeAdder(2);

// Both closures come from the exact same source expression,
// yet compute differently due to different offsets.
console.assert(add1(5) === 6);
console.assert(add2(5) === 7);
~~~

`Function.prototype.toString` only provides a runtime-defined source representation; it **does not serialize closure contents**, excludes external state, and can vary when code is transpiled, minified, or uses native/bound functions. Identical behavior can also be written in two different source forms.

**Never use `toString()` or source-code hashing as a semantic equality check** in business logic or security.

## 18. TypeScript: Compatible Signatures Are Neither Identity Nor Equivalence

A type system states how a function **can be called**:

~~~ts
type NumberTransform = (n: number) => number;

const increment: NumberTransform = n => n + 1;
const double: NumberTransform = n => n * 2;

function applyTransform(
  value: number,
  transform: NumberTransform
): number {
  return transform(value);
}

applyTransform(3, increment); // 4
applyTransform(3, double);    // 6
~~~

Both have type `NumberTransform`, yet they **have different formulas** and **different object identities**. TypeScript checks signatures at compile time; `type`/`interface` declarations are normally erased when compiling to JavaScript, so there is no runtime function-content comparison just because two functions share a type.

For generic functions:

~~~ts
type Endomorphism<A> = (value: A) => A;

const idNumber: Endomorphism<number> = n => n;
const plusOne: Endomorphism<number> = n => n + 1;
~~~

Sharing type \(A\to A\) does not guarantee a function is the **identity function**. In algebra, `id` has the **semantic law** \(id(x)=x\), not merely a signature `A -> A`.

**Takeaway:** types help catch invalid usages, whereas equality of two computations requires appropriate **laws, assumptions, and behavioral comparisons**.

## 19. Functor and Monad Laws Speak of Semantic Equivalence

In functional programming, we often encounter algebraic laws such as:

\[
\operatorname{map}(id,fa)\equiv fa
\]

and

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv \operatorname{map}(g\circ f,fa).
\]

The symbol \(\equiv\) here denotes **equivalence according to the structure's semantics**, not JavaScript's `===`.

~~~ts
const xs = [1, 2, 3];
const id = <T>(value: T): T => value;

const mapped = xs.map(id);

console.assert(mapped !== xs); // New result array.
console.assert(mapped.join(",") === xs.join(",")); // "1,2,3"
~~~

In the value-list model, both arrays have identical contents in identical order, so the example fits the List Functor identity law **by value**. For complex element types, `join` is not a strong enough structural comparison; this is merely a simple numeric illustration.

Similarly, the Reader Functor transforms a **function reading an environment**:

~~~ts
type Reader<R, A> = (env: R) => A;

function mapReader<R, A, B>(
  reader: Reader<R, A>,
  f: (a: A) => B
): Reader<R, B> {
  return env => f(reader(env));
}

const readBase: Reader<{ base: number }, number> =
  env => env.base;

const identity = (n: number) => n;
const mappedReader = mapReader(readBase, identity);

console.assert(mappedReader !== readBase);
console.assert(mappedReader({ base: 8 }) === readBase({ base: 8 }));
~~~

In the pure model, the law states `mappedReader` and `readBase` produce the same result for **every valid environment**, without requiring them to be the same function object. A single test with `{ base: 8 }` is only an illustration.

### Same Idea in Monads

Left identity law:

\[
\operatorname{flatMap}(\operatorname{pure}(a),f)\equiv f(a)
\]

and associativity law:

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\equiv
\operatorname{flatMap}(m,\lambda x.\operatorname{flatMap}(f(x),g)).
\]

When the result is `Option`, `List`, `Reader`, or an effectful task, **the equivalence relation must be defined per structure**. With unmodeled side effects, both sides might produce the same final value yet differ in execution order, logs, or exceptions. Never use `===` as a Monad law verifier.

## 20. Designing APIs When You Truly Need to Recognize "The Same Rule"

Many systems want to answer "is the selected rule the same rule used before?" This is usually a question of **business identity**, not computational equivalence across all inputs.

Instead of:

~~~ts
const checkAdult = (age: number) => age >= 18;
const anotherCheckAdult = (age: number) => age >= 18;

// Not a meaningful way to identify rules.
console.assert(checkAdult !== anotherCheckAdult);
~~~

model the rule as **named data**:

~~~ts
type AgeRule = Readonly<{
  kind: "minimum-age";
  minimum: number;
}>;

function evaluateRule(rule: AgeRule, age: number): boolean {
  switch (rule.kind) {
    case "minimum-age":
      return age >= rule.minimum;
  }
}

const adultA: AgeRule = {
  kind: "minimum-age",
  minimum: 18
};
const adultB: AgeRule = {
  kind: "minimum-age",
  minimum: 18
};

const sameRuleData =
  adultA.kind === adultB.kind &&
  adultA.minimum === adultB.minimum;

console.assert(sameRuleData); // true
console.assert(evaluateRule(adultA, 20) === true);
~~~

Here, the definition of **"same rule"** is explicitly chosen: identical `kind` and `minimum`. We can store, serialize, compare, version, and test this data. `evaluateRule` is a **pure interpreter** over rule data.

With multiple rule types:

~~~ts
type AccessRule =
  | Readonly<{ kind: "minimum-age"; minimum: number }>
  | Readonly<{ kind: "verified" }>;

function canAccess(rule: AccessRule, user: {
  readonly age: number;
  readonly verified: boolean;
}): boolean {
  switch (rule.kind) {
    case "minimum-age":
      return user.age >= rule.minimum;
    case "verified":
      return user.verified;
  }
}
~~~

This is a **data-oriented/functional** pattern: rather than comparing two uninspectable callbacks, we compare **immutable descriptions** of the behavior the application domain cares about.

**Limitation:** Two different rule data values can sometimes yield the same result across the entire domain (e.g., a redundant condition); structural comparison still does not solve general logical equivalence. It simply provides a **useful and controllable definition of identity**.

## 21. Performance and Lifetime of Function Values

Creating new closures is normal and not inherently wrong. However, function identity can affect performance when an application:

- Uses callbacks as cache keys or subscription keys.
- Retains callbacks long-term that capture large objects in closures.
- Unnecessarily allocates thousands of fresh callbacks on hot paths.
- Relies on stable references to decide whether to recompute or re-send data.

Example of a closure retaining an object no longer used directly:

~~~ts
function makeReporter(records: readonly string[]) {
  return () => console.log("Record count:", records.length);
}

const records = Array.from({ length: 100_000 }, (_, i) => String(i));
const reporter = makeReporter(records);
// As long as reporter is retained, the closure may keep a reference
// to records, depending on runtime optimizations.
~~~

In design, avoid keeping callbacks longer than needed or capturing an entire object when only a small value is required:

~~~ts
function makeCountReporter(count: number) {
  return () => console.log("Record count:", count);
}

const smallReporter = makeCountReporter(records.length);
~~~

**Trade-off:** do not optimize by forcing every callback to share one reference if doing so captures stale data or makes control flow obscure. Measure actual performance and clarify **which unit of identity is meaningful** before introducing caches or reference-retention mechanisms.

## 22. Common Misconceptions

| Claim | Accurate Understanding |
|---|---|
| "Two identically written functions are `===`" | `===` on functions checks same object, without reading function bodies |
| "Two variables with the same TypeScript signature are the same function" | Signatures describe how to call, not identity or results |
| "`f !== g` proves two functions compute differently" | Two closures with different references can still be behaviorally equivalent |
| "`f === g` proves a function is pure" | A single function object can read mutable state and return different results over time |
| "`Object.is` deeply compares functions" | For function objects, it also relies on identity |
| "`bind` creates no new function if arguments are the same" | Every `bind` call creates a new bound function |
| "`obj.method === obj.method` is always true" | A getter can return a new function on every read |
| "You can remove a listener by recreating an identical arrow function" | You must retain the exact callback reference that was registered |
| "Caching by function identity is always right" | Functions with hidden state can cause caches to return stale results |
| "Two functions passing the same few tests are equal" | Finite tests usually prove equality only on the tested set |
| "Comparing `toString()` checks semantic equivalence" | Source strings omit captured environments and effects |
| "Functor laws require resulting arrays/functions to be `===`" | Laws are stated in terms of value/semantic equivalence |

## 23. Applied Exercises

**Exercise 1 — Reference or Result?**

~~~ts
const f = (x: number) => x + 2;
const g = f;
const h = (x: number) => x + 2;
~~~

Predict `f === g`, `f === h`, `f(3) === h(3)`, and explain.

**Exercise 2 — Recreated Closures.** Calling `makeAdder(5)` twice, do the two returned functions share the same reference? Can they return identical results on safe integers?

**Exercise 3 — Function Changing Output.** Write a `makeCounter` closure, then assign two variables to reference that same closure. Why can calls through the two variables return different numbers even though `===` is `true`?

**Exercise 4 — `bind` and Unsubscribe.** A listener is registered using `obj.handle.bind(obj)`. Why does `remove(obj.handle.bind(obj))` fail to find the old listener? Fix the design.

**Exercise 5 — Methods with Receivers.** Two instances `Counter(10)` and `Counter(20)` share a method declared on the prototype. Why is `a.add === b.add` true yet `a.add(5) !== b.add(5)`?

**Exercise 6 — Broken Cache.** A function reads a mutable `factor` variable. When can caching results by `(function reference, input)` fail? Propose how to include dependencies in the key.

**Exercise 7 — Output Comparison.** Two functions both return a fresh `{ value: 1 }` object. Is `f() === g()` a reasonable way to compare values? Write a proper comparison for this simple structure.

**Exercise 8 — Testing Counterexample.** For which inputs do `abs(n)` and `n => n` agree? Find a counterexample proving they are not equivalent over all real numbers.

**Exercise 9 — Functions as Values.** Write `compose(f,g)` returning a function corresponding to \(f(g(x))\). Why can `compose(f,g) !== compose(f,g)` hold even though both created functions return identical results when `f,g` are pure?

**Exercise 10 — Functor Law.** Is `xs.map(x => x) === xs` usually true in JavaScript? How should the law `map(id,xs) ≡ xs` be understood?

**Exercise 11 — Business Identity.** A system has two different callback functions that both check a minimum age of 18. If we need to persist "rule 18+ is enabled," should we use a function reference or what data structure?

**Exercise 12 — Observational Equality.** Two functions return the same Boolean value, yet one writes a log and the other does not. Can they be freely substituted in every context? State the needed assumption.

### Suggested Answers

1. `f === g` is `true` (same reference); `f === h` is `false` (two distinct objects); `f(3) === h(3)` is `true` (both equal `5`).
2. Two `makeAdder(5)` calls create two closures with different references. On integers where addition has identical deterministic semantics and no effects, they yield equivalent results.
3. `makeCounter` captures mutable `count`. Same function object, yet state mutates after each call.
4. `bind` creates a new function value. Store `const handler = obj.handle.bind(obj)`, and use that exact `handler` for both registration and removal.
5. The method object usually lives on the prototype and is shared; when calling `a.add(5)` and `b.add(5)`, `this` receivers are `a` and `b` respectively, so `base` differs.
6. When `factor` changes, the stale cache does not know the dependency changed. Pass `factor` as a parameter and include it in the key, or design pure functions for immutable configurations.
7. `===` compares objects by reference, so it is usually `false`. For a structure with only `value`, compare `f().value === g().value`; complex objects require deep equality per the data model.
8. They agree for `n >= 0` over real numbers. Counterexample `n = -3`: `abs(-3) = 3` while identity returns `-3`.
9. Each call to a factory `compose` implemented as `return x => f(g(x))` allocates a new closure. While both closures can be behaviorally equivalent, they do not share the same reference.
10. Usually `false` because `map` returns a new array. The Functor law states both lists are **equivalent in contents and order**, not same reference.
11. Use an ID or rule data such as `{ kind: "minimum-age", minimum: 18 }`, with comparison and versioning rules defined by the business domain.
12. Not if logging is an observed behavior. They can be treated as equivalent only in a model ignoring logs and other effects; it is safer to use pure functions when relying on substitution laws.

## 24. Checklist for Reasoning About Function Comparison

1. **What is being compared?** Two object references, outputs on a few inputs, or full behavior?
2. **Where was the function created?** Was an existing value passed along, or was a fresh closure expression evaluated?
3. **Is there a receiver?** Does calling a method on an object differ from calling a bare function or bound function?
4. **What does the closure capture?** Are there variables, mutable objects, or external resources making results vary over time?
5. **What type is the output?** Reference comparison or structural comparison, `===` or domain equality?
6. **Do TypeScript types say enough?** Compatible signatures do not substitute for proving laws.
7. **What does observable behavior include?** Do exceptions, logs, timing, I/O, mutations, or non-termination matter?
8. **Which identity does the cache/subscription need?** Callback reference, rule ID, or versioned configuration data?
9. **Have edge cases been tested?** Negative, empty, `NaN`, new objects, state mutations, and unsubscribe events?
10. **Are algebraic laws being used?** If so, define the equivalence relation and assumptions about purity/totality.
11. **Is true semantic comparison really needed?** If you only need to identify a rule or strategy, use explicit descriptive data instead of trying to compare code.

**In summary:** In JavaScript/TypeScript, functions are both **values passed as data** and **objects with reference identity**. The `===` operator only identifies the same object; it **does not prove two functions have the same results or behavior**. To reason in functional programming style, define input domains, keep data and closures immutable where appropriate, state equivalence relations by value, and manage callbacks/caches by the right identity. Distinguishing the three layers — **reference, output, and observable behavior** — helps design clearer higher-order APIs and apply algebraic laws accurately.
