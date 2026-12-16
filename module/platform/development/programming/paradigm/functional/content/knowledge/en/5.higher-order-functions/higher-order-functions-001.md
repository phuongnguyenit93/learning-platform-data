# What Does "First-Class Function" Mean?

In many programming languages, we are used to treating numbers, strings, or objects as **values**: they can be stored in variables, passed into a function, returned from another function, and held inside lists. When **functions can also be used as values**, the language supports the concept of *first-class functions*.

For example, a store needs to calculate totals according to different rules. Instead of writing a long function with many `if` branches for each rule, the program can **pass a function describing the calculation** into another function responsible for traversing the data. This style paves the way for *higher-order functions*, composing transformations, event handling, and many important techniques in functional programming.

However, **functions as values** does not mean **pure functions**. A callback stored in a variable can still read the clock, write to a file, or mutate external state. The goal of this lesson is to understand precisely what the first-class function model enables, distinguish it from related concepts, and apply it without confusing **syntax, data, behavior, and side effects**.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module, focusing on language-model thinking: pure functions, immutability, composition, evaluation, and side effects. The primary examples use **TypeScript/JavaScript** because functions appear directly as values there; later sections compare **Java 8+** with functional interfaces and a brief **Python** example. Each code block states its language; complete examples have their own run instructions.

## Learning Objectives

After this lesson, you can:

1. Express the meaning of **first-class function** through the ability to store, pass, return, and use functions as values.
2. Distinguish **function definition**, **function reference**, and **function invocation**.
3. Explain the relationship—without conflating them—between **first-class function**, **higher-order function**, **lambda**, **anonymous function**, and **closure**.
4. Write TypeScript examples that assign functions to variables, store functions in collections, pass functions into other functions, and return functions from a factory.
5. Use function types and generic higher-order functions to build APIs with clear contracts.
6. Understand how closures stay connected to their lexical environment, including the risks of capturing mutable variables.
7. Recognize common functional interfaces in Java such as `Function`, `Predicate`, `Consumer`, `Supplier`, and `IntUnaryOperator`.
8. Compose small transformations in the right order, with inspectable results and errors.
9. Distinguish a function passed as **deferred behavior** from the **result of a single function call**.
10. Evaluate side effects, performance, callback lifecycles, and situations where a concrete function should be chosen over over-abstraction.

## 1. Intuition: Functions Treated as Values

### 1.1. Comparison with Ordinary Data

With integers, we can do the following:

~~~typescript
const number = 10;           // Assign a value to a variable.
const numbers = [10, 20];    // Store in an array.

function identity(x: number): number {
  return x;                  // Return a value from a function.
}

console.log(identity(number)); // 10
~~~

If a language lets us do the same kinds of things with **a function**, we are using functions as values:

~~~typescript
type NumberTransform = (x: number) => number;

const double: NumberTransform = x => x * 2;
const transformations: NumberTransform[] = [
  double,
  x => x + 3
];

function identityFunction(
  operation: NumberTransform
): NumberTransform {
  return operation;
}

const again = identityFunction(double);
console.log(again(5));                // 10
console.log(transformations[1](5));   // 8
~~~

The function `double` **does not execute** merely by being placed in `transformations` or passed into `identityFunction`. It is **moved across value-holding locations**. Only when an appropriate call expression appears, such as **again(5)**, is the function's behavior executed.

### 1.2. Four Basic Operations

| Operation on a function | TypeScript example | Meaning |
| --- | --- | --- |
| **Assign** | `const f = x => x + 1` | A variable holds a callable value |
| **Pass** | `apply(f, 5)` | Another function receives behavior as an argument |
| **Return** | `makeAdder(3) → function` | A call creates/returns a new function |
| **Store in a structure** | `[f, g]` or `{ calculate: f }` | Select or combine behavior based on data |

In languages supporting first-class functions, these operations can be combined. A function can be assigned to another variable, held in a closure, forwarded across multiple layers, and finally invoked somewhere different from where it was defined.

### 1.3. "First-Class" Is Not a Quality Ranking

*First-class* is a term about **how values can be represented and used** in a language; it does not mean functions are "more important than objects," "faster," or "more powerful" than other abstractions. It also **does not guarantee** that every function can be compared for equality, serialized to JSON, or safely transferred across processes.

### 1.4. Flow Diagram of a Function

~~~mermaid
flowchart LR
    A["Define function double"] --> B["Function value"]
    B --> C["Assign to variable"]
    B --> D["Store in list"]
    B --> E["Pass as argument"]
    E --> F["Higher-order function"]
    F --> G["Invoke callback during processing"]
    G --> H["Result"]
~~~

The diagram emphasizes that **passing a function** and **executing a function** are two steps that can happen at different points in time.

## 2. Functions, Function References, and Function Call Results

This is the most important distinction when starting to use callbacks.

### 2.1. Function Name Without Parentheses

~~~typescript
function square(x: number): number {
  return x * x;
}

const operation = square;     // Holds the function itself.
const value = square(4);      // Runs the function, receives the number 16.

console.log(typeof operation); // "function"
console.log(typeof value);     // "number"
console.log(operation(5));     // 25
~~~

In this example, **square** is a function value; **square(4)** is an *invoke/call* expression that returns a number. Passing `square` to an API expecting a callback is right; passing `square(4)` to that API is usually a type error.

### 2.2. Passing a Function vs. Calling It Too Early

~~~typescript
function runCalculation(
  calculate: () => number
): number {
  return calculate();
}

const correct = runCalculation(() => square(4));
// const wrong = runCalculation(square(4));
//                                  ^^^^^^^^
// square(4) is number, not () => number.
console.log(correct); // 16
~~~

**() => square(4)** is a zero-argument function that computes `square(4)` only when invoked. It introduces a layer of **deferred computation**. This is useful when you want the recipient to decide *when*, *how many times*, and *under what conditions* the behavior runs.

### 2.3. A Callback May Run Zero Times, Once, or Many Times

~~~typescript
function repeat(
  count: number,
  task: () => void
): void {
  for (let i = 0; i < count; i++) {
    task();
  }
}

repeat(3, () => console.log("Running"));
// Prints three times.
repeat(0, () => console.log("Not printed"));
// Does not print at all.
~~~

If the callback has side effects, the contract regarding call count and order becomes critical. **First-class functions do not automatically guarantee that a callback runs exactly once.**

### 2.4. A Function Value Is Not Identical to Its Result

~~~text
calculate = function (callable object/behavior)
calculate() = function call expression
calculate() returns Result = a result value from an invocation
~~~

An API typed **() => Result** asks for *a unit of work callable later*. An API typed **Result** asks for *an already computed result*. Confusing the two often leads to running I/O too early, missing lazy evaluation, or type errors.

## 3. Related but Distinct Concepts

### 3.1. First-Class Function vs. Higher-Order Function

**First-class function** refers to **a function being usable as a value**.

**Higher-order function (HOF)** refers to **a function that accepts a function as a parameter or returns a function as a result**.

~~~typescript
const addOne = (x: number): number => x + 1;
// addOne is a function value.

function applyTwice(
  operation: (x: number) => number,
  x: number
): number {
  return operation(operation(x));
}
// applyTwice is a higher-order function.

console.log(applyTwice(addOne, 5)); // 7
~~~

The two concepts are closely related: having functions as values makes it natural to write APIs that accept/return functions. Yet they are **not two names for the same feature**. `addOne` is an ordinary function value; by itself it is not a HOF because it only takes and returns `number`.

### 3.2. Lambda and Anonymous Function

A *lambda expression* or *anonymous function* is **an expression syntax for creating a function**. It is not the full definition of *first-class*.

~~~typescript
const named = function multiply(x: number): number {
  return x * 3;
};

const anonymous = (x: number): number => x * 3;
~~~

Both can be used as function values. A function declared with a name, **function multiply**, can also be passed into a HOF. Thus **you do not have to write arrow functions to use first-class functions**.

### 3.3. Closure

A *closure* is a function paired with its ability to reference the **lexical environment** where it was created.

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => value * factor;
}

const triple = makeMultiplier(3);
console.log(triple(7)); // 21
~~~

Once `makeMultiplier` returns, the `factor` parameter of that call can still be used by the closure **triple**. Closures are the key mechanism that makes **returning a function from another function** practical. However, first-class functions and closures are not synonymous: a function value does not have to capture any outer values.

### 3.4. Pure Function

A pure function's output is determined solely by its inputs and produces no observable side effects. A first-class function can be **pure** or **side-effecting**:

~~~typescript
const pure = (x: number) => x * 2;

let calls = 0;
const impure = (x: number) => {
  calls += 1;             // Mutates external state.
  return x * 2;
};
~~~

Both `pure` and `impure` are function values. Storing `impure` in a variable does not make it pure. When passing a callback to `map`/`filter`/`reduce` or a scheduler, you must know the **side-effect contract**.

### 3.5. Quick Comparison Table

| Term | Question answered | Example |
| --- | --- | --- |
| First-class function | Can functions be used as values? | `const f = square` |
| Higher-order function | Does the function accept/return another function? | `applyTwice(f, x)` |
| Lambda / anonymous function | Which syntax expresses the function? | `x => x + 1` |
| Closure | Does the function retain a link to its creation environment? | `makeAdder(3)` |
| Pure function | Does the same input yield stable output/observable effects? | `x => x * 2` |
| Callback | Is the function supplied for another component to invoke when appropriate? | `values.map(transform)` |
| Currying | Turns multiple arguments into a chain of single-argument functions | `a => b => a + b` |
| Partial application | Fixes some arguments to create a specialized function | `makeDiscount(10)` |

Do not conflate these terms during code reviews. One function can simultaneously be a **lambda, closure, callback, and pure function** in appropriate contexts; each term describes a different aspect.

## 4. Storing Functions in Variables, Collections, and Data Structures

### 4.1. Functions Can Be Moved Around Without Changing Behavior

~~~typescript
type Transformer = (x: number) => number;

function increase(x: number): number {
  return x + 1;
}

const first: Transformer = increase;
const second: Transformer = first;
console.log(first(9));   // 10
console.log(second(9));  // 10
~~~

`first` and `second` hold references to the **same function object** in this example. Copying a reference neither invokes the function nor duplicates the algorithm. Distinguish a **function's reference** from the **result value when the function runs**.

### 4.2. Array of Transformations

~~~typescript
type Step = (n: number) => number;

const steps: ReadonlyArray<Step> = [
  n => n + 3,
  n => n * 2,
  n => n - 1
];

let current = 5;
for (const step of steps) {
  current = step(current);
}

console.log(current); // ((5 + 3) * 2) - 1 = 15
~~~

The array **steps** stores functions in sequence. The `for` loop uses those function values as data to drive a processing chain. This example combines **storing functions in a collection** with **composing transformations in order**.

### 4.3. Mapping Operation Names to Functions

~~~typescript
type Calculator = (value: number) => number;

const operations = new Map<string, Calculator>([
  ["double", value => value * 2],
  ["square", value => value * value],
  ["negate", value => -value]
]);

function runNamed(
  name: string,
  input: number
): number {
  const selected = operations.get(name);
  if (selected === undefined) {
    throw new Error("Unsupported operation: " + name);
  }
  return selected(input);
}

console.log(runNamed("double", 6)); // 12
console.log(runNamed("square", 6)); // 36
~~~

The key point is not merely replacing an `if`/`switch` chain with a `Map`. **Operations are registered as callable values**, while the dispatcher only selects the right name and invokes the supplied behavior.

If the operation name comes from a user, you must **restrict to an allowlist** and validate inputs; never turn external data into permission to call arbitrary functions. Functions in a registry may have side effects or sensitive privileges, so a registry is also part of **capability/security** design.

### 4.4. Functions as Object Fields

~~~typescript
type Rule = Readonly<{
  id: string;
  accepts: (amountMinor: number) => boolean;
}>;

const minimumOrder: Rule = {
  id: "minimum-500",
  accepts: amount => amount >= 500
};

console.log(minimumOrder.accepts(700)); // true
~~~

This object holds **metadata** and a function value. It resembles the Strategy pattern without needing a new class for every small policy. When you want to **save policy configuration as JSON**, serialize only data such as `id` and `minimum`, then **reconstruct the function at runtime**. Ordinary JavaScript functions are **not preserved by `JSON.stringify` as executable code**.

### 4.5. Functions Are Not Serializable Data Like Numbers

~~~typescript
const rule = {
  id: "minimum",
  accepts: (n: number) => n >= 500
};

console.log(JSON.stringify(rule)); // {"id":"minimum"}
~~~

**Function-valued properties are omitted** when calling `JSON.stringify` on a plain object. Do not use `eval` or arbitrary code loading from JSON to "restore functions" without proper sandboxing and security design. A clearer approach is storing **policy-as-data** with a validated schema and then selecting a registered implementation inside the application.

### 4.6. Functions Have References and Identity, Not Mathematical Equality

~~~typescript
const a = (x: number) => x * 2;
const b = (x: number) => x * 2;
const c = a;

console.log(a === b); // false
console.log(a === c); // true
~~~

Functions `a` and `b` share the same formula over normal values, yet they are created as **two distinct function objects**. Comparing with `===` checks object identity; it **does not prove two functions are equivalent across all inputs and effects**.

For caching or memoization problems, do not use function reference equality as business proof that two policies match; if needed, use a **policy ID/version and immutable configuration data**.

## 5. Passing Functions as Parameters: The Foundation of Higher-Order Functions

### 5.1. Separating Traversal Algorithm from Selection Condition

~~~typescript
function countWhere<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => boolean
): number {
  let count = 0;
  for (const value of values) {
    if (accepted(value)) {
      count += 1;
    }
  }
  return count;
}

const numbers = [3, -1, 0, 8, 12];
const positiveCount = countWhere(
  numbers, n => n > 0
);
const evenCount = countWhere(
  numbers, n => n % 2 === 0
);

console.log(positiveCount); // 3
console.log(evenCount);     // 3
~~~

The function **countWhere** fixes the traversal and counting process. The **accepted** behavior is supplied separately. That is the core design benefit: avoiding duplicating the same loop just because the selection condition changes.

### 5.2. Generic Function Types

The notation **(value: T) => boolean** is the type of a function taking `T` and returning `boolean`. The type parameter **T** lets `countWhere` operate on numbers, strings, or objects while preserving type checking.

~~~typescript
type Product = Readonly<{
  sku: string;
  stock: number;
}>;

const products: ReadonlyArray<Product> = [
  { sku: "BOOK", stock: 4 },
  { sku: "PEN", stock: 0 },
  { sku: "BAG", stock: 2 }
];

const inStock = countWhere(
  products, p => p.stock > 0
);
console.log(inStock); // 2
~~~

If `T` is `Product`, the callback cannot arbitrarily ask for an unrelated parameter like `string`. The compiler catches many type errors before runtime. However, JSON data arriving over the network still requires **runtime validation** to ensure it actually contains the expected fields.

### 5.3. Generic Mapping Function

~~~typescript
function mapValues<T, U>(
  values: ReadonlyArray<T>,
  transform: (value: T) => U
): U[] {
  const result: U[] = [];
  for (const value of values) {
    result.push(transform(value));
  }
  return result;
}

const lengths = mapValues(
  ["cat", "house", "a"],
  word => word.length
);
console.log(lengths); // [3, 5, 1]
~~~

`mapValues` is a HOF because it **accepts `transform` as a parameter**; it also constructs a new list. You can use built-in `Array.map` in practice, but writing it yourself reveals that **`map` is not magic**—it is simply an algorithm that traverses and invokes function values.

### 5.4. Callbacks Do Not Have to Take One Argument

~~~typescript
function combine<T>(
  values: ReadonlyArray<T>,
  initial: T,
  merge: (accumulator: T, value: T) => T
): T {
  let result = initial;
  for (const value of values) {
    result = merge(result, value);
  }
  return result;
}

console.log(
  combine([1, 2, 3], 0, (a, b) => a + b)
); // 6
~~~

`merge` is a function value taking **two arguments**. It expresses the combination rule. If you want to use `combine` for parallel reduction, you will need additional contracts for **associativity and an identity element**; accepting a function does not automatically guarantee those laws.

### 5.5. Callbacks Can Be Invoked Multiple Times in a Defined Order

~~~typescript
function firstMatching<T>(
  values: ReadonlyArray<T>,
  predicate: (value: T) => boolean
): T | undefined {
  for (const value of values) {
    if (predicate(value)) {
      return value;
    }
  }
  return undefined;
}

const found = firstMatching(
  [5, 12, 7, 18], n => n % 2 === 0
);
console.log(found); // 12
~~~

This function **short-circuits** after finding `12`: `predicate` is never called for `7` and `18`. When passing a callback with side effects, early termination affects how many times the effect occurs. Therefore, in FP you should prefer **side-effect-free** callbacks for `filter`/`find`/`map` operations where call behavior can vary with the data.

### 5.6. Passing Behavior Does Not Mean Abstracting Every Calculation

~~~typescript
// When used only once and there is no real variation point:
function totalPositive(values: ReadonlyArray<number>): number {
  let total = 0;
  for (const n of values) {
    if (n > 0) total += n;
  }
  return total;
}
~~~

If there is no need to swap predicates, a concrete function **totalPositive** may still be the clearest design. First-class functions give you the **ability to abstract**; you are not forced to use it everywhere.

## 6. Returning a Function from Another Function

The ability to **return a function** allows creating partially configured behaviors. It commonly appears in **factory functions, closures, partial application, currying, dependency configuration**, and pipelines.

### 6.1. A Factory Returning a Threshold-Adding Function

~~~typescript
type NumberOperation = (value: number) => number;

function makeAdder(delta: number): NumberOperation {
  return value => value + delta;
}

const addFive = makeAdder(5);
const addTwenty = makeAdder(20);

console.log(addFive(3));   // 8
console.log(addTwenty(3)); // 23
~~~

`makeAdder` receives `delta` and **returns a function value**. When `makeAdder(5)` is called, the result is not the number 5, but a function **waiting for the `value` argument**. Only when `addFive(3)` is called does the returned function perform the addition.

### 6.2. Separating Two Points in Time

~~~text
Time 1 — Configuration:
  makeAdder(5)
       |
       v
  addFive: (number) -> number

Time 2 — Usage:
  addFive(3)
       |
       v
  8
~~~

Separating configuration time from invocation time lets you prepare behavior per request or environment. Avoid letting unexpectedly changing dependencies **be captured as mutable references**, which breaks consistency.

### 6.3. A Factory Returning a Predicate

~~~typescript
function atLeast(minimum: number): (value: number) => boolean {
  return value => value >= minimum;
}

const eligibleForStandard = atLeast(500);
const eligibleForPremium = atLeast(1000);

console.log(eligibleForStandard(700)); // true
console.log(eligibleForPremium(700));  // false
~~~

The `atLeast` function does not traverse a list itself; it **returns a condition**. The newly created function can then be passed into `countWhere`, `firstMatching`, or `Array.filter`.

### 6.4. Partial Application

*Partial application* fixes **some of the arguments** of a function to produce a new function waiting for the remaining arguments:

~~~typescript
function calculatePrice(
  base: number,
  tax: number,
  shipping: number
): number {
  return base + tax + shipping;
}

const withBasePrice = (
  tax: number,
  shipping: number
) => calculatePrice(1000, tax, shipping);

console.log(withBasePrice(100, 50)); // 1150
~~~

`withBasePrice` pins **base=1000**, while `tax` and `shipping` are provided later. In this example, simple arithmetic merely illustrates binding one argument; real monetary applications need a `Money` type, rounding rules, validation, and appropriate overflow handling.

### 6.5. Currying

*Currying* transforms a multi-argument function into a **chain of functions each taking a single argument**:

~~~typescript
const addCurried =
  (a: number) =>
  (b: number): number => a + b;

const addThree = addCurried(3);

console.log(addCurried(3)(4)); // 7
console.log(addThree(4));     // 7
~~~

Currying and partial application are related but not synonymous:

- Currying **changes the call shape**, from `add(a,b)` to `add(a)(b)`.
- Partial application **fixes some arguments** to produce a specialized function.

A curried function is very convenient to partially apply. However, creating a closure does not automatically mean an application is doing currying.

### 6.6. Returning a Function Does Not Make the Whole Program Automatically Lazy

~~~typescript
function prepare(): () => number {
  const prepared = 10 * 2;  // Computed immediately when prepare is called.
  return () => prepared + 5; // Computed when the callback is invoked.
}

const work = prepare();
console.log(work()); // 25
~~~

The **prepared** part is evaluated eagerly; the **prepared + 5** part is deferred until `work` runs. To defer the entire calculation, you must place it **inside the body of the returned function**. Do not label every closure as lazy evaluation without distinguishing which steps run before vs. after.

## 7. Closures: Functions Carrying Their Creation Environment

### 7.1. Lexical Scope

~~~typescript
function createGreeting(prefix: string): (name: string) => string {
  return name => prefix + ", " + name;
}

const hello = createGreeting("Hello");
const welcome = createGreeting("Welcome");

console.log(hello("Lan"));   // Hello, Lan
console.log(welcome("Lan")); // Welcome, Lan
~~~

Each time `createGreeting` is called, a **lexical environment** holding that call's `prefix` value is created. The returned function continues referencing `prefix` after the `createGreeting` call has completed.

**A closure is not a JSON data structure** that can be inspected directly via `JSON.stringify`. It is a runtime/language mechanism that preserves access to the needed bindings.

### 7.2. Capturing Variables with `let`: Not Always a Value Snapshot

~~~typescript
let threshold = 500;

const eligible = (amount: number): boolean =>
  amount >= threshold;

console.log(eligible(700)); // true
threshold = 1000;
console.log(eligible(700)); // false
~~~

In JavaScript/TypeScript, a closure typically **references the variable binding** in the outer scope. If that binding is reassigned, the function can observe the new value. Thus **the same `amount` and the same function object can return different results**, making the function no longer deterministic on the `amount` parameter alone.

### 7.3. Pinning a Snapshot for Deterministic Decisions

~~~typescript
let currentThreshold = 500;

const thresholdSnapshot = currentThreshold;
const eligibleForThisRequest =
  (amount: number): boolean =>
    amount >= thresholdSnapshot;

currentThreshold = 1000;

console.log(eligibleForThisRequest(700)); // true
~~~

The function holds a **`const` binding containing the pinned `number` value**. Changing `currentThreshold` does not alter the callback's result. With a **mutable object**, `const` only prevents reassigning the reference, not mutating fields: an immutable snapshot or clear ownership is required if stable results are desired.

### 7.4. Closures Can Hold Private State

~~~typescript
function createCounter(): () => number {
  let count = 0;
  return () => {
    count += 1;
    return count;
  };
}

const counterA = createCounter();
const counterB = createCounter();

console.log(counterA()); // 1
console.log(counterA()); // 2
console.log(counterB()); // 1
~~~

Each counter holds its **own `count` variable**. This is a useful example of a closure encapsulating state, yet **counterA is not a pure function**: given the same empty argument list, the first and subsequent calls return different results.

A closure with internal state is not necessarily wrong. The point is to recognize **this is a stateful API**, document its lifecycle, and avoid using it as a pure computation in caches or parallel execution without proper control.

### 7.5. Closures and Memory Lifetimes

If a callback is retained long-term in a registry/listener/scheduler, the values it captures **can continue to be held in memory**:

~~~typescript
function registerLargeState(
  attach: (listener: () => void) => void
): void {
  const largeData = new Array<number>(100_000).fill(1);
  attach(() => {
    console.log(largeData.length);
  });
}
~~~

If `attach` registers the callback long-term, it may keep `largeData` alive until the callback is no longer reachable. That is a **retention** cost, not merely the cost of creating one function. In GUI/Node/browser applications, an **unsubscribe/dispose** mechanism is needed when listeners are no longer required.

### 7.6. Closures Do Not Automatically Provide Thread Safety

A callback capturing a mutable `Map` and called concurrently by multiple tasks can create races if the map is modified without coordination. JavaScript often relies on an event loop in many scenarios, yet **async interleaving, worker threads, and external resources** still face consistency issues.

In Java, a lambda can capture a reference to a shared mutable object; local variables must be **final or effectively final**, yet the referenced object can still be mutated. That is illustrated separately in the Java section.

### 7.7. Closures Help Separate Policy from I/O

~~~typescript
type DiscountPolicy = Readonly<{ minimumMinor: number }>;

function makeEligibility(policy: DiscountPolicy) {
  const minimum = policy.minimumMinor;
  return (amountMinor: number): boolean =>
    amountMinor >= minimum;
}
~~~

If `policy` is validated and has a fixed `minimum`, the returned function **can be pure**. The shell can load a `PolicySnapshot` once, while the core uses callbacks based on the pinned values. Avoid letting a callback secretly make network calls on every check if consistent, reproducible processing is the goal.

## 8. Function Composition: Building Larger Pipelines from Small Function Values

When functions are values, we can **connect the output of one function as the input to another**. This is the idea behind *function composition*.

### 8.1. Composition Formula

Given:

\[
f: B \rightarrow C,\quad g: A \rightarrow B
\]

then:

\[
(f \circ g)(x)=f(g(x)),\qquad f\circ g:A\rightarrow C
\]

The output of `g` must be compatible with the input of `f`. In the notation above, **`g` runs first and `f` runs second**, even though `f` is written on the left in `f ∘ g`.

### 8.2. Generic `compose` in TypeScript

~~~typescript
function compose<A, B, C>(
  after: (value: B) => C,
  before: (value: A) => B
): (value: A) => C {
  return input => after(before(input));
}

const trimText = (text: string) => text.trim();
const upper = (text: string) => text.toUpperCase();
const decorate = (text: string) => "[" + text + "]";

const normalize = compose(upper, trimText);
const format = compose(decorate, normalize);

console.log(format("  hello  ")); // [HELLO]
~~~

In this example, `format` is **a new function value** that can be assigned, stored in an array, or passed into another HOF. It runs the sequence **trim → uppercase → decorate** when invoked.

### 8.3. `pipe` for Left-to-Right Reading

Some APIs prefer a *pipe* style: executing left-to-right in the order arguments are passed.

~~~typescript
function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): (value: A) => C {
  return value => second(first(value));
}

const parseLength = pipe2(
  (word: string) => word.trim(),
  (word: string) => word.length
);

console.log(parseLength("  sea ")); // 3
~~~

`compose` and `pipe2` both use **function values**, but their ordering conventions differ. During code reviews, explicitly state *before/after* to prevent order-reversal bugs in monetary calculations, normalization, or validation.

### 8.4. A Variable-Length Pipeline

~~~typescript
type Unary = (value: number) => number;

function pipeline(
  initial: number,
  steps: ReadonlyArray<Unary>
): number {
  return steps.reduce(
    (current, operation) => operation(current),
    initial
  );
}

const answer = pipeline(5, [
  n => n + 3,
  n => n * 2,
  n => n - 1
]);

console.log(answer); // 15
~~~

The result matches the `for` loop in Section 4. When given an empty collection, **`reduce` with an explicit `initial`** returns `initial`. Consider this semantics when designing APIs: an empty pipeline might act as an identity operation, whereas a workflow requiring at least one step may need explicit validation.

### 8.5. Composition Does Not Imply Commutativity

~~~typescript
const plusTwo = (n: number) => n + 2;
const timesThree = (n: number) => n * 3;

console.log(timesThree(plusTwo(4))); // 18
console.log(plusTwo(timesThree(4))); // 14
~~~

In general, **f ∘ g does not equal g ∘ f**. In pricing policies, the order of applying tax and discounts can change the final amount. Using HOFs does not allow arbitrarily reordering business steps.

### 8.6. Associativity and Identity

For **type-compatible pure functions**, composition is semantically associative:

\[
h \circ (g \circ f)=(h \circ g)\circ f
\]

And an identity function exists:

\[
\operatorname{id}(x)=x,\quad f\circ\operatorname{id}
=\operatorname{id}\circ f=f
\]

These laws help structure and refactor transformation chains. When callbacks perform I/O, mutate state, or throw exceptions depending on call timing, check **evaluation semantics** and side effects rather than blindly applying mathematical intuition.

### 8.7. Composing Functions That Can Fail

If `g` sometimes returns an error, the return type is no longer a plain value `B`. For instance, parsing a number can fail:

~~~typescript
type ParseResult =
  | Readonly<{ ok: true; value: number }>
  | Readonly<{ ok: false; error: string }>;

function parsePositiveInt(raw: string): ParseResult {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value <= 0 ||
      !/^[0-9]+$/.test(raw)) {
    return { ok: false, error: "Not a positive integer" };
  }
  return { ok: true, value };
}

function doubleParsed(raw: string): ParseResult {
  const result = parsePositiveInt(raw);
  if (!result.ok) return result;
  const doubled = result.value * 2;
  if (!Number.isSafeInteger(doubled)) {
    return { ok: false, error: "Overflow" };
  }
  return { ok: true, value: doubled };
}
~~~

Here, the `Result` branch must be handled before running the next step. Concepts such as **`map`/`flatMap` on `Result`**, Applicative, or Monad can help abstract composing computations with context, but **they are not mandatory** to understand first-class functions.

### 8.8. Composition Does Not Automatically Guarantee Algorithmic Efficiency

A chain like **Array.map(...).filter(...).map(...)** in JavaScript creates intermediate arrays under Array method semantics, whereas a single `for` loop can execute in one pass. In Java, Streams with stateless intermediate operations are typically lazy and can fuse. Design decisions should be based on **runtime, data types, and representative benchmarks**, not solely on the conciseness of function expressions.

## 9. Standalone TypeScript Example: Storing, Passing, Returning, and Composing Functions

The program below brings together all four operations of first-class functions in a single file. It can be saved separately as **FirstClassFunctionsDemo.ts** in a TypeScript environment targeting ES2015 or later, compiled, and executed as JavaScript. It **requires no external libraries** and performs no I/O beyond demo console output.

~~~typescript
type Transform = (value: number) => number;
type Condition = (value: number) => boolean;

function assertEqual(
  label: string,
  actual: number,
  expected: number
): void {
  if (actual !== expected) {
    throw new Error(
      label + ": expected " + expected + ", got " + actual
    );
  }
}

function makeAdder(delta: number): Transform {
  if (!Number.isSafeInteger(delta)) {
    throw new Error("delta is not a safe integer");
  }
  return value => {
    const result = value + delta;
    if (!Number.isSafeInteger(value) ||
        !Number.isSafeInteger(result)) {
      throw new Error("Addition exceeds safe integer range");
    }
    return result;
  };
}

function applyTwice(
  operation: Transform,
  initial: number
): number {
  return operation(operation(initial));
}

function runSteps(
  initial: number,
  steps: ReadonlyArray<Transform>
): number {
  let current = initial;
  for (const step of steps) {
    current = step(current);
  }
  return current;
}

function countWhere(
  values: ReadonlyArray<number>,
  accepted: Condition
): number {
  let total = 0;
  for (const value of values) {
    if (accepted(value)) total += 1;
  }
  return total;
}

function compose(
  after: Transform,
  before: Transform
): Transform {
  return input => after(before(input));
}

function main(): void {
  // 1. Assign functions to variables.
  const addThree = makeAdder(3);
  const twice = (n: number) => n * 2;
  assertEqual("Assign", addThree(4), 7);

  // 2. Pass a function into another function.
  assertEqual("Pass", applyTwice(addThree, 4), 10);

  // 3. Return a function from a factory.
  const addFive = makeAdder(5);
  assertEqual("Return", addFive(4), 9);

  // 4. Store functions in a list and execute in order.
  const steps: ReadonlyArray<Transform> = [
    addThree,
    twice,
    n => n - 1
  ];
  assertEqual("List", runSteps(5, steps), 15);

  // 5. Store functions in a registry.
  const registry = new Map<string, Transform>([
    ["add3", addThree],
    ["double", twice]
  ]);
  const selected = registry.get("double");
  if (selected === undefined) {
    throw new Error("Missing operation double");
  }
  assertEqual("Registry", selected(6), 12);

  // 6. HOF taking a predicate.
  assertEqual(
    "Count",
    countWhere([1, 0, -2, 4, 6], n => n > 0),
    3
  );

  // 7. Function composition.
  const composed = compose(twice, addThree);
  assertEqual("Compose", composed(5), 16);

  // 8. Function identity vs. computational equivalence.
  const anotherTwice = (n: number) => n * 2;
  if (anotherTwice === twice) {
    throw new Error("Two function objects should not be identical");
  }

  console.log("PASS: first-class functions");
}

main();
~~~

### 9.1. What Does the Program Above Show?

1. **makeAdder** returns a function and retains `delta` in a closure.
2. **applyTwice** receives a function value and invokes it twice.
3. **runSteps** holds functions in a list and uses a `for` loop to execute them sequentially.
4. **registry** uses a `Map` to look up a function value by name.
5. **countWhere** accepts a predicate without needing to know its inner formula.
6. **compose** returns a function connecting two behaviors.
7. **anotherTwice !== twice** even though both functions share the same mathematical expression.

This is an example of a **language mechanism**, not a recommendation to store dynamic JavaScript code in a database. If you want user-configurable pipelines, build an allowed set of operations, a clear schema, and a validation step.

### 9.2. Which Operations Execute When?

In `main`, **makeAdder(3)** runs to create a closure; the closure body only runs when `addThree` is called. When creating the `steps` array, none of its elements run automatically; **runSteps** invokes them one by one. Likewise, the `Map` only stores functions, while **selected(6)** invokes it.

### 9.3. Purity of the Computation Layer

Functions such as `makeAdder`, `applyTwice`, `runSteps`, `countWhere`, and `compose` require no I/O and can be pure when the passed function values are **pure**, the data is stable, and all calculations stay within the defined domain. **main** calls `console.log`, so `main` itself has side effects. Separating computation from display lets you test outputs without inspecting the console.

### 9.4. A Note on JavaScript Numeric Arithmetic

TypeScript `number` uses IEEE 754 floating-point and has a **safe integer** limit. `makeAdder` checks values within the safe integer range; however, the `twice` example only illustrates callbacks and **does not check for overflow**. If you need monetary or precision-critical business calculations, all callbacks must share a consistent validation/overflow policy, or use an appropriate data type.

## 10. Java 8+: Function Values Through Functional Interfaces

### 10.1. Java Can Also Pass Behavior

Java introduced **lambda expressions** and **method references** in Java 8. Unlike JavaScript, where any function object can be held directly in a variable of a function type, a Java lambda typically requires a **target type that is a functional interface**.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator doubleIt = n -> n * 2;
int result = doubleIt.applyAsInt(4); // 8
~~~

**IntUnaryOperator** is an interface with a single abstract method taking an `int` and returning an `int`. When assigning `n -> n * 2`, Java converts the lambda according to that target type. The variable **doubleIt** holds a behavior object callable through `applyAsInt`.

Do not say Java 8 is completely identical to JavaScript's function-object model: Java uses **functional interfaces and target typing**, and has different capture rules and type system semantics. From an API design perspective, however, we can still **assign, pass, return, and store behavioral values**.

### 10.2. Some Important Functional Interfaces

| Interface | Primary method | Role |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | Transforms `T` into `R` |
| `UnaryOperator<T>` | `T apply(T value)` | Transforms `T` into the same type `T` |
| `Predicate<T>` | `boolean test(T value)` | Checks a condition |
| `Consumer<T>` | `void accept(T value)` | Executes an action on `T`, often with side effects |
| `Supplier<T>` | `T get()` | Supplies a `T` when invoked |
| `BiFunction<T,U,R>` | `R apply(T t, U u)` | Takes two inputs, returns `R` |
| `BinaryOperator<T>` | `T apply(T a, T b)` | Combines two values of the same type |
| `IntUnaryOperator` | `int applyAsInt(int value)` | Transforms `int` without boxing |
| `IntPredicate` | `boolean test(int value)` | Condition on primitive `int` |
| `ToLongFunction<T>` | `long applyAsLong(T value)` | Converts `T` into primitive `long` |

**Consumer** typically represents an I/O action or mutation, while **Function/Predicate** are commonly used for computations. Still, an interface cannot **automatically guarantee purity**; a `Function<T,R>` can still make network calls or mutate static state.

### 10.3. Method References Create Behavior from Existing Methods

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> nonEmpty = text -> !text.isEmpty();

System.out.println(length.apply("functional")); // 10
System.out.println(nonEmpty.test("abc"));       // true
~~~

**String::length** does not call `length` immediately. It creates a method reference expression matching the target type **Function<String,Integer>**. The actual invocation happens at **length.apply(...)**. Null strings still need checks per contract; a method reference does not handle `null` automatically.

### 10.4. Java and the Effectively Final Capture Rule

~~~java
int offset = 5;
IntUnaryOperator addOffset = value -> value + offset;

System.out.println(addOffset.applyAsInt(3)); // 8

// Invalid if uncommented because offset is no longer
// effectively final:
// offset = 10;
~~~

Java requires **local variables captured by a lambda to be `final` or `effectively final`**. That prevents reassigning a local binding like in the JavaScript example in Section 7, yet **it does not prevent mutating the state of a captured object**:

~~~java
final int[] counter = {0};
IntUnaryOperator countCalls = value -> {
    counter[0]++;
    return value;
};

countCalls.applyAsInt(5);
countCalls.applyAsInt(5);
System.out.println(counter[0]); // 2
~~~

This is a side-effecting, impure callback, and unsafe if multiple threads mutate `counter[0]` concurrently without synchronization. The `final` keyword on the reference **does not make the array deeply immutable**.

### 10.5. A Function Returning a Lambda

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator makeAdder(int delta) {
    return value -> Math.addExact(value, delta);
}

IntUnaryOperator addFive = makeAdder(5);
System.out.println(addFive.applyAsInt(3)); // 8
~~~

This is the Java equivalent of the TypeScript factory. `delta` is an effectively final local value used by the lambda when `applyAsInt` is called later.

### 10.6. Java `Function.compose` and `andThen`

~~~java
import java.util.function.Function;

Function<String, String> trim =
    text -> text.trim();
Function<String, Integer> length =
    String::length;

Function<String, Integer> countTrimmed =
    trim.andThen(length);

System.out.println(
    countTrimmed.apply("  cat  ")
); // 3
~~~

**trim.andThen(length)** means `trim` runs first and `length` runs second. With `compose`, the order follows mathematical notation in reverse:

~~~java
Function<String, Integer> alsoCountTrimmed =
    length.compose(trim);
~~~

Both work only when output and input types are compatible. This is one reason to use **explicit function types** in APIs.

## 11. Standalone Java 8 Program: Storing, Passing, and Returning Function Values

Place the source code below in a file named **FirstClassFunctionsJavaDemo.java** inside a Java 8+ project if you want to run it. The program uses only the standard JDK library. It demonstrates all operations: **assigning**, **passing**, **returning**, **storing in List/Map**, **composing**, and **verifying results**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

public final class FirstClassFunctionsJavaDemo {
    private FirstClassFunctionsJavaDemo() {}

    static IntUnaryOperator makeAdder(int delta) {
        return value -> Math.addExact(value, delta);
    }

    static int applyTwice(
            IntUnaryOperator operation, int input) {
        Objects.requireNonNull(operation, "operation");
        return operation.applyAsInt(
            operation.applyAsInt(input)
        );
    }

    static int runSteps(
            int initial,
            List<IntUnaryOperator> operations) {
        Objects.requireNonNull(operations, "operations");
        int result = initial;
        for (IntUnaryOperator operation : operations) {
            result = Objects.requireNonNull(
                operation, "operation"
            ).applyAsInt(result);
        }
        return result;
    }

    static int countWhere(
            int[] values,
            IntPredicate accepted) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(accepted, "accepted");
        int count = 0;
        for (int value : values) {
            if (accepted.test(value)) {
                count = Math.addExact(count, 1);
            }
        }
        return count;
    }

    static void check(
            String label, int actual, int expected) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        // 1. Assign a function value to a functional interface variable.
        IntUnaryOperator addThree = makeAdder(3);
        IntUnaryOperator doubleIt =
            n -> Math.multiplyExact(n, 2);
        check("Assign", addThree.applyAsInt(4), 7);

        // 2. Pass behavior as a parameter.
        check("Pass", applyTwice(addThree, 4), 10);

        // 3. Return a lambda from a function factory.
        IntUnaryOperator addFive = makeAdder(5);
        check("Return", addFive.applyAsInt(4), 9);

        // 4. Store functions in a List and traverse in order.
        List<IntUnaryOperator> steps = Arrays.asList(
            addThree,
            doubleIt,
            n -> Math.subtractExact(n, 1)
        );
        check("List", runSteps(5, steps), 15);

        // 5. Store functions in a Map keyed by action name.
        Map<String, IntUnaryOperator> catalog =
            new HashMap<String, IntUnaryOperator>();
        catalog.put("add3", addThree);
        catalog.put("double", doubleIt);
        IntUnaryOperator selected = catalog.get("double");
        if (selected == null) {
            throw new AssertionError("Missing double");
        }
        check("Map", selected.applyAsInt(6), 12);

        // 6. HOF accepting a predicate.
        check("Predicate",
            countWhere(
                new int[] {1, 0, -2, 4, 6},
                n -> n > 0
            ),
            3
        );

        // 7. Compose two function values.
        IntUnaryOperator combined =
            addThree.andThen(doubleIt);
        check("Composition", combined.applyAsInt(5), 16);

        // 8. Method reference and generic interface.
        Function<String, Integer> length = String::length;
        check("Method reference", length.apply("house"), 5);

        // 9. Do not store a numeric result in a function-typed variable.
        // IntUnaryOperator wrong = addThree.applyAsInt(5);

        System.out.println(
            "PASS: first-class behavior via Java interfaces"
        );
    }
}
~~~

### 11.1. Role of Target Typing

In Java, the expression **n -> n + 1** needs a type context for the compiler to determine the lambda's method signature. Therefore:

~~~java
IntUnaryOperator inc = n -> n + 1;  // Valid.

// Invalid without providing a target functional interface:
// Object unknown = n -> n + 1;
~~~

This differs from TypeScript/JavaScript. A Java lambda is not just a "bare function" assignable directly to any `Object` without a compatible target type.

### 11.2. Primitive Specializations Avoid Unnecessary Boxing

In the example, `IntUnaryOperator` and `IntPredicate` handle **primitive `int`**, avoiding turning every value into an `Integer` just to pass a callback. A **`Function<Integer,Integer>`** may fit when a generic API needs it, but introduces potential boxing/unboxing paths.

Actual performance depends on the JIT, data, and call frequency; do not assume every lambda is always inlined or always allocates a new object on every call.

### 11.3. Method References Do Not Automatically Create Pure Functions

~~~java
java.util.function.Consumer<String> print =
    System.out::println;

print.accept("hello"); // Writes to console: has side effects.
~~~

A method reference represents **a callable behavior**, yet the behavior itself can perform I/O. In the functional core / imperative shell model, `Consumer` instances like `print` typically belong to the **effect-executing layer**.

### 11.4. Do Not Compare or Serialize Lambdas as Domain Data by Default

Java lambdas have runtime-managed identity and object representations. Do not rely on **`toString`, implementation class name, identity hash, or serialized lambdas** as a stable business identifier. To persist a reproducible policy, store a **policy ID/version and immutable configuration**, then select the implementation from a controlled registry.

## 12. Brief Cross-Language Comparison

### 12.1. Python: Functions Are Also Objects

Python lets you assign, pass, return, and store function objects directly:

~~~python
def multiply(value, factor):
    return value * factor

def make_multiplier(factor):
    def operation(value):
        return multiply(value, factor)
    return operation

triple = make_multiplier(3)
operations = [triple, lambda x: x + 5]

def apply(operation, value):
    return operation(value)

print(apply(triple, 4))  # 12
print(operations[1](4))  # 9
~~~

This example is solely to **compare language models**; the lesson does not require installing a Python environment and workers do not run Python.

### 12.2. Closure Capture Differs Across Languages

In Python, a closure created inside a loop can run into **late binding**:

~~~python
operations = [lambda x: x + i for i in range(3)]
print([f(10) for f in operations])  # [12, 12, 12]

fixed = [lambda x, i=i: x + i for i in range(3)]
print([f(10) for f in fixed])       # [10, 11, 12]
~~~

In the first example, the closures share the same binding `i` from the comprehension scope; when called later, `i` already holds its final value `2`. In the second example, the **default argument `i=i`** captures each corresponding value when each lambda is created.

In JavaScript, **`let`** and **`var`** differ in how bindings are created per loop iteration. In Java, captured local variables must be effectively final. These differences show why you must read a language's **lexical scoping/capture semantics**, not just learn lambda syntax.

### 12.3. Quick Comparison Table

| Aspect | JavaScript/TypeScript | Java 8+ | Python |
| --- | --- | --- | --- |
| Behavior representation | Function object | Functional interface instance | Function object/callable |
| Variable assignment | `const f = x => ...` | `Function<T,R> f = x -> ...` | `f = lambda x: ...` |
| Passing as parameter | Function type | Target interface | Callable or function |
| Returning a function | Directly | Returns functional interface | Directly |
| Closure | Lexical binding, can capture mutable `let` | Local capture `final`/`effectively final` | Lexical scope, late binding can occur |
| Type checking | TS mostly compile-time, JS dynamic runtime | Static typing, generics, and SAM | Dynamic runtime, optional annotations |
| Side effects | Possible | Possible | Possible |
| JSON serialization of behavior | Does not preserve functions automatically | Do not use lambda policies as JSON | Does not preserve callables as JSON |

**SAM** (*single abstract method*) is a way to describe a functional interface in Java. Despite differing representations, the shared design goal remains **bringing behavior to places where it can be assigned, passed, and used according to a contract**.

### 12.4. Function Pointers Do Not Always Have Equivalent Closure Capability

In lower-level languages like C, a **function pointer** can be stored and passed to invoke a function; however, **a standalone function pointer does not automatically hold captured variables** like a JavaScript closure. To carry environment state, C APIs typically require a **(function pointer + context pointer)** pair with programmer-managed lifetimes.

Thus, "a language lets you pass functions" and "a language provides convenient lexical closures" are two related capabilities that should be distinguished.

## 13. Deferred Callbacks, Asynchrony, and Side Effects

### 13.1. Passing a Function Does Not Mean It Runs Immediately

An API taking a callback may **call it immediately**, **call it later**, **call it multiple times**, or **never call it**:

~~~typescript
function executeIf(
  enabled: boolean,
  work: () => void
): void {
  if (enabled) {
    work();
  }
}

executeIf(false, () => {
  console.log("Does not run");
});
~~~

This matters when `work` performs I/O: if the condition is not yet met, you should not execute I/O up front and pass the result. The signature **() => void** expresses a **callable action**.

### 13.2. Thunks and Deferred Computation

A **thunk** is typically a zero-argument function representing an unexecuted computation:

~~~typescript
type Thunk<T> = () => T;

function withFallback<T>(
  value: T | undefined,
  fallback: Thunk<T>
): T {
  return value === undefined ? fallback() : value;
}

const value = withFallback(
  42,
  () => {
    throw new Error("Fallback not needed");
  }
);
console.log(value); // 42
~~~

The `fallback` function only runs if `value` is `undefined`. Laziness is **created by the contract and how the callback is used**, not an inherent property of every function value.

### 13.3. Caching a Computation with a Closure

~~~typescript
function once<T>(work: () => T): () => T {
  let completed = false;
  let cached!: T;
  return () => {
    if (!completed) {
      cached = work();
      completed = true;
    }
    return cached;
  };
}

let performed = 0;
const readOnce = once(() => {
  performed++;
  return "ready";
});

console.log(readOnce());  // ready
console.log(readOnce());  // ready
console.log(performed);   // 1
~~~

**once** returns a closure with private state. It can reduce how many times `work` executes, yet it **is not a pure function** because it writes `completed`/`cached`; two calls with empty arguments can behave differently if `work` has side effects.

This example is synchronous. When using Promises or concurrent tasks, you must also design **in-flight caching, errors, timeouts, and retry timing**. Do not copy `once` verbatim for all async needs.

### 13.4. Async Functions Are Also Function Values

~~~typescript
type User = Readonly<{ id: string; points: number }>;
type UserLoader = (id: string) => Promise<User>;

async function loadAll(
  ids: ReadonlyArray<string>,
  loadUser: UserLoader
): Promise<User[]> {
  return Promise.all(
    ids.map(id => loadUser(id))
  );
}
~~~

**loadAll** is a HOF because it accepts `loadUser`. `loadUser` may hit a database or network, so even though it is passed as a function value, **loadAll remains an effectful operation** depending on its implementation environment. Async does not imply pure, and function values do not make Promises resolve errors automatically.

### 13.5. `Promise.all` Is Not Sequential Processing

~~~typescript
async function loadSequentially(
  ids: ReadonlyArray<string>,
  loadUser: UserLoader
): Promise<User[]> {
  const users: User[] = [];
  for (const id of ids) {
    users.push(await loadUser(id));
  }
  return users;
}
~~~

**loadAll** initiates calls for multiple IDs without waiting for each one to finish before starting the next; `Promise.all` returns fulfilled results in **input order**, not necessarily completion order. **loadSequentially** waits for each call before moving to the next ID.

If one Promise in `Promise.all` rejects, `Promise.all` rejects, yet it **does not automatically cancel other already-started work**. Therefore, when callbacks perform I/O, add **max concurrency, timeouts, cancellation, rate limits, and idempotency** if the environment requires them.

### 13.6. Do Not Confuse `Array.map(async ...)` with Already-Resolved Data

~~~typescript
const ids = ["u1", "u2"];

// Result is Promise<User>[], not User[]:
const pending: Promise<User>[] =
  ids.map(id => loadUserExample(id));

// loadUserExample is an illustrative function provided by the app.
const users: User[] = await Promise.all(pending);
~~~

This snippet is **illustrative inside an `async` function**, not standalone code since `loadUserExample` must be defined by the application and `await` needs a valid context. It demonstrates that **a callback can return a Promise**, yielding a list of Promises as the result type.

### 13.7. Callbacks and Resource Lifetimes

A listener holding a long-lived reference to a callback can extend the lifetime of objects captured by the closure. A clear **unsubscribe/dispose** contract is required:

~~~typescript
type Unsubscribe = () => void;

interface EventSource {
  subscribe(
    callback: (message: string) => void
  ): Unsubscribe;
}

// Example usage of a hypothetical API:
// const unsubscribe = source.subscribe(handleMessage);
// ... when no longer needed ...
// unsubscribe();
~~~

`Unsubscribe` itself is **a function value**—a returned function used to perform unsubscription. This is a common API pattern, though the `unsubscribe` function has side effects on the listener registry.

### 13.8. Avoid Treating Callbacks as Harmless Execution Capabilities

If a core function accepts a callback allowing data writes or network requests, the core can **exercise effectful capabilities** through that callback. A function value is a form of **capability** when tied to resource access. To preserve a pure core, pass **fetched and validated values** instead of unrestricted I/O privileges; use effectful callbacks at the orchestrator boundary when needed.

## 14. Applied Scenarios: When Are Functions as Values Truly Useful?

### 14.1. Reusing an Algorithm with Varying Conditions

A shared filter can accept a Predicate or function callback:

~~~typescript
type Order = Readonly<{
  id: string;
  amountMinor: number;
  paid: boolean;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", amountMinor: 200, paid: false },
  { id: "B", amountMinor: 800, paid: true },
  { id: "C", amountMinor: 1200, paid: true }
];

const largeOrders = orders.filter(
  order => order.amountMinor >= 1000
);
const paidOrders = orders.filter(
  order => order.paid
);

console.log(largeOrders.map(o => o.id)); // ["C"]
console.log(paidOrders.map(o => o.id));  // ["B", "C"]
~~~

`Array.filter` is a **HOF** because it takes a predicate. It does not require a separate class for each small condition. When a new requirement asks to filter by group, callers can supply a different callback without modifying `Array.filter`'s traversal.

### 14.2. Creating a Policy with Pinned Data

~~~typescript
type TaxPolicy = Readonly<{
  version: string;
  basisPoints: number;
}>;

function taxCalculator(policy: TaxPolicy) {
  const rate = policy.basisPoints;
  if (!Number.isSafeInteger(rate) || rate < 0) {
    throw new Error("Invalid policy");
  }
  return (baseMinor: number): number => {
    const result = Math.floor(baseMinor * rate / 10_000);
    if (!Number.isSafeInteger(baseMinor) ||
        baseMinor < 0 ||
        !Number.isSafeInteger(result)) {
      throw new Error("Invalid amount or result");
    }
    return result;
  };
}
~~~

The returned function **captures a `rate` number**. If the tax policy is fetched and validated at the request boundary, the callback can compute repeatedly without querying remote config itself. This is an example of a **data-driven closure**. In real financial systems, multiplying `number` before rounding can lose precision at large ranges: you need a `Money` type and appropriate rounding policy, possibly using `bigint` or decimal.

### 14.3. Registry of Allowed Operations

An import system can select operations based on validated configuration:

~~~typescript
type Formatter = (raw: string) => string;

const formatters = new Map<string, Formatter>([
  ["trim", text => text.trim()],
  ["upper", text => text.toUpperCase()],
  ["lower", text => text.toLowerCase()]
]);

function formatByName(
  name: string,
  raw: string
): string {
  const formatter = formatters.get(name);
  if (formatter === undefined) {
    throw new Error("Unsupported formatter");
  }
  return formatter(raw);
}
~~~

This is **using function values as a behavior-selection map**, but user-entered names must never be treated as freeform commands. Run only permitted operations; when new requirements involve locale, timezone, or policy version, pass them as explicit inputs.

### 14.4. Comparing and Sorting with Functions

~~~typescript
type Person = Readonly<{ name: string; age: number }>;
const people: Person[] = [
  { name: "A", age: 30 },
  { name: "B", age: 20 }
];

const compareByAge = (a: Person, b: Person) => a.age - b.age;
const sorted = [...people].sort(compareByAge);

console.log(sorted.map(p => p.name)); // ["B", "A"]
~~~

A comparator is a **function value** passed to `Array.sort`. Using a copy **[...people]** avoids mutating the `people` array because `Array.sort` **mutates the receiver array** by default.

A good comparator must satisfy consistency and ordering properties; arbitrary or side-effecting callbacks can make sort output unpredictable. With very large numbers or tie-breaker policies, review comparison logic and stability guarantees in the environment.

### 14.5. Dispatching Errors via a Callback

~~~typescript
type ErrorHandler = (message: string) => void;

function validateName(
  raw: string,
  onError: ErrorHandler
): boolean {
  if (raw.trim().length === 0) {
    onError("Empty name");
    return false;
  }
  return true;
}

validateName("  ", message => console.error(message));
~~~

`validateName` has side effects **indirectly through `onError`**. If the goal is a pure core, replace the action callback with a result value:

~~~typescript
type Validation =
  | Readonly<{ ok: true; value: string }>
  | Readonly<{ ok: false; error: string }>;

function validateNamePure(raw: string): Validation {
  const name = raw.trim();
  return name
    ? { ok: true, value: name }
    : { ok: false, error: "Empty name" };
}
~~~

The two APIs have different contracts: one **invokes an error-handling action**, and the other **returns error data**. When using callbacks, know whether you are modeling a pure calculation or granting effect execution capability.

### 14.6. A Function Returning an Unsubscribe Function

~~~typescript
type Listener = (value: number) => void;

function createEmitter() {
  const listeners = new Set<Listener>();

  return {
    subscribe(listener: Listener): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    emit(value: number): void {
      for (const listener of listeners) {
        listener(value);
      }
    }
  };
}

const emitter = createEmitter();
const unsubscribe = emitter.subscribe(n => {
  console.log("Received:", n);
});
emitter.emit(1); // Received: 1
unsubscribe();
emitter.emit(2); // Listener above is gone.
~~~

This example illustrates **callbacks stored in a `Set`**, `emit` executing the functions, and `subscribe` **returning an `unsubscribe` function**. This is a stateful, side-effecting API (console printing), not a pure function. In production you also need to consider listeners throwing errors, calling `unsubscribe` during `emit`, and lifecycle management to prevent resource retention.

### 14.7. Test Doubles: Fake Functions Replacing External Systems

~~~typescript
type RateReader = (pair: string) => Promise<number>;

async function fetchConvertedRate(
  pair: string,
  reader: RateReader
): Promise<number> {
  return reader(pair);
}

const fakeReader: RateReader = async pair => {
  if (pair !== "USD/VND") {
    throw new Error("No mock rate available");
  }
  return 25_000;
};
~~~

Injecting `reader` makes the **I/O dependency explicit and mockable**. However, a real reader still involves network/timeouts; the API does not automatically become pure. For deterministic computation, the shell fetches rates once and passes a **`RateSnapshot`** into the pure core.

### 14.8. HOFs and Strategy Objects Can Work Together

A strategy can hold one or more function values alongside metadata:

~~~typescript
type PricingStrategy = Readonly<{
  id: string;
  version: string;
  calculate: (amountMinor: number) => number;
  explain: (amountMinor: number) => string;
}>;
~~~

If only a small predicate is needed, passing a function directly is usually simpler. If a rule has **identity, multiple related operations, configuration, auditability, and lifecycle**, a strategy object may fit better. **First-class functions allow** both designs; neither pattern is mandatory everywhere.

## 15. Common Confusions and Design Mistakes

### 15.1. Confusing a Reference with an Invocation

~~~typescript
function getNumber(): number {
  return 7;
}

function execute(work: () => number): number {
  return work();
}

console.log(execute(getNumber)); // 7
// execute(getNumber());         // Type error: number is not a callback.
~~~

Distinguish **handing over behavior for another component to call** from **handing over an already computed result**.

### 15.2. Believing Functions in Variables Are Always Pure

~~~typescript
let attempts = 0;
const check = (n: number) => {
  attempts++;
  return n > 0;
};
~~~

The callback `check` has side effects and its results depend on external behavior if `attempts` influences logic; it is not pure just because it uses arrow syntax.

### 15.3. Capturing a Mutable Variable and Thinking the Policy Is Pinned

~~~typescript
let minimum = 500;
const accepts = (x: number) => x >= minimum;
minimum = 1000;
~~~

This is a closure reading the `minimum` binding, not a snapshot of `500`. If an entire batch needs a consistent policy, pin **`const minimumSnapshot = minimum`** and create the callback using `minimumSnapshot`.

### 15.4. Using Callbacks Without Documenting Invocation Count

A HOF that calls a callback twice to re-verify, or short-circuits when a condition is met, can cause I/O inside the callback to run an unexpected number of times. Document **when the callback is called**, and avoid effectful callbacks in pipelines where invocation count/order is not part of the contract.

### 15.5. Passing a Function While Hiding a Global Data Source

~~~typescript
// Does not truly turn the time dependency into a value:
const expired = (deadline: number) =>
  Date.now() >= deadline;
~~~

For a pure core, a clearer function is **`expired(deadline, now)`**, with `now` pinned at the application boundary. Injecting a `Clock` function helps test the orchestrator, but does not turn a time-reading call into a pure function.

### 15.6. Overusing Long Anonymous Functions

~~~typescript
// General anti-pattern:
// items.map(item => {
//   // Dozens of lines, HTTP calls, logging,
//   // mutating state, catching errors, handling retries...
// });
~~~

If a callback carries multiple responsibilities, extract it into **named functions, `Result`/`Command`/`Decision` types, or a Strategy with a clear contract**, and move I/O out of pure transformations where appropriate.

### 15.7. Storing Functions in JSON as If They Were Data

Function objects cannot be safely JSON-serialized into restorable executable code. Store **operation name, policy ID/version, and parameters**, and pick an approved implementation at runtime. Never use `eval` on untrusted configuration data.

### 15.8. Comparing Two Functions by Source Text or Equality Operators

Two distinct function objects can compute the same formula, while the same function object can read changing state and return different results. Comparing references or `toString` contents **does not prove semantic equivalence**. Use contract tests and policy metadata when needed.

### 15.9. Using Callbacks with Shared State in Parallel Processing

In Java, a `Predicate` capturing an `ArrayList` while multiple threads call `add` can cause data races or corrupted data. Functional interfaces are not automatically thread-safe. Prefer **stateless** functions, reductions with isolated accumulators and proper combiners; audit shared resources.

### 15.10. Using Closures That Retain Oversized Objects

A long-lived listener capturing a large request context, buffer, or model unnecessarily can keep those objects alive. Capture only **necessary data**, use unsubscribe/dispose at end of lifecycle, and inspect heap retention with a profiler when resource leaks are suspected.

### 15.11. Forgetting Async Failures

~~~typescript
// Async functions return Promises, not Users directly:
// const users = ids.map(async id => await loadUser(id));
// users is Promise<User>[], not User[].
~~~

If you need to await them, use `Promise.all` or sequential processing as required; when invoking concurrently, bound concurrency and handle timeouts/cancellation.

### 15.12. Applying Composition While Ignoring Business Order

**applyTax(applyDiscount(total))** can differ from **applyDiscount(applyTax(total))**. Never swap the order of function values merely because an expression looks more symmetric.

### 15.13. Assuming Every Callback Is a Single-Argument Function

False. Callbacks can receive 0, 1, 2, or more arguments; some APIs also pass `index`/`array`/`context`. When passing a multi-parameter function directly into `Array.map`, understand `Array.map`'s callback signature.

~~~typescript
// Can cause surprises:
// ["1", "2", "3"].map(parseInt)
//
// Array.map passes (value, index, array);
// parseInt(value, radix) interprets the second argument as the radix.

const parsed = ["1", "2", "3"].map(
  text => Number.parseInt(text, 10)
);
console.log(parsed); // [1, 2, 3]
~~~

When passing a function directly, the **number and meaning of arguments supplied by the HOF** must match the receiving function; sometimes a wrapper lambda is needed to pin semantics.

### 15.14. Using Function Values Instead of Typed State Structures

A ten-stage state machine should not necessarily be modeled as an unchecked `Map<string, () => void>`. When there are **states, commands, and valid transition rules**, a **sum type + pure reducer** protects invariants better than arbitrary callback calls.

### 15.15. Overusing HOFs Where There Is No Variation Point

A short, pure, readable `for` loop still has value. If a single rule never needs to be passed around, creating three layers of function factories can make debugging harder. **Abstract at real points of variation**, not to maximize callback count.

### 15.16. Forgetting Registry Security Boundaries

A registry capable of deleting data, transferring money, or running system commands is not a harmless collection. **Never let an arbitrary string from a client select privileged capabilities** without proper authentication, authorization, validation, and auditing.

## 16. Testing an API That Uses Function Values

### 16.1. Testing Results of Passed Functions

~~~typescript
function apply(
  operation: (n: number) => number,
  value: number
): number {
  return operation(value);
}

if (apply(n => n + 3, 4) !== 7) {
  throw new Error("Apply failed");
}
if (apply(n => n * 2, 4) !== 8) {
  throw new Error("Apply failed");
}
~~~

`apply` fixes the **callback invocation** mechanism. Two tests show that callers can swap behaviors and obtain corresponding results without modifying `apply`.

### 16.2. Testing Factories Creating Independent Closures

~~~typescript
function makePrefix(prefix: string): (s: string) => string {
  return text => prefix + text;
}

const first = makePrefix("A:");
const second = makePrefix("B:");

if (first("x") !== "A:x" ||
    second("x") !== "B:x") {
  throw new Error("Incorrect closure capture");
}
~~~

This checks that **each factory call pins its own input**. The test needs no I/O mocking.

### 16.3. Testing That a HOF Short-Circuits per Contract

~~~typescript
let visited: number[] = [];

const result = firstMatching(
  [1, 4, 8, 9],
  n => {
    visited.push(n);
    return n % 2 === 0;
  }
);

if (result !== 4 ||
    visited.join(",") !== "1,4") {
  throw new Error("Incorrect short-circuit");
}
~~~

This snippet uses `firstMatching` from Section 5 and a **test-only side-effecting callback** to observe invocation count and order. In production, unless business logic requires an effect, use pure predicates.

### 16.4. Property-Based Thinking

For pure function values operating on integers within the safe range, you can check:

- **P1 — Identity:** `pipe2(identity, f)(x)` and `f(x)` return the same value.
- **P2 — Composition:** `compose(f,g)(x) = f(g(x))`.
- **P3 — Associativity:** `compose(h,compose(g,f))(x)` and `compose(compose(h,g),f)(x)` return the same result.
- **P4 — Factory:** `makeAdder(delta)(x) = x + delta`.
- **P5 — Input non-mutation:** a filter HOF accepting `ReadonlyArray` does not mutate the source data.
- **P6 — Determinism:** a pure callback given the same input returns the same result.
- **P7 — No redundant work per contract:** the HOF `firstMatching` does not invoke the predicate after the first matching element.

State the preconditions clearly: callbacks must satisfy their contracts, data must not be mutated concurrently, and arithmetic must stay within the exact range. With side-effecting callbacks, algebraic transformations can change the observable effect trace at runtime.

### 16.5. Testing Errors and Invalid Inputs

A higher-order function can receive a `null` callback in Java or an untrusted function value elsewhere. APIs must:

- Validate callback existence and types at appropriate boundaries.
- Never swallow unexpected exceptions to return a fake valid value.
- Document whether callbacks may throw/reject and how callers handle them.
- If a callback performs I/O, separate HOF unit tests from adapter integration tests.
- With Promises, test resolution, rejection, timeouts, and cancellation policies as needed.

### 16.6. Benchmarking the Right Target

To measure the cost of passing a function value, keep **the same algorithm, data types, and callback invocation count**. If one version uses a `for` loop on `int[]` while the other uses `Array.map`/`Stream` on boxed objects, the results reflect many differences rather than just *function value overhead*.

On the JVM, the JIT can inline callbacks and optimize some allocations; however, there is no guarantee every callback is free. For Java use **JMH** for microbenchmarks; for JavaScript/TypeScript use runtime-appropriate harnesses, warm-up, and representative workloads. Do not trade away clarity based on an uncontrolled measurement.

## 17. Practice Exercises

Each exercise should answer **inputs, outputs, where the function value is, when the callback runs, and possible side effects**. Exercises with short code should also include boundary-case tests rather than only a single happy-path example.

### Exercise 1 — Defining First-Class Functions

Explain in your own words what "functions are first-class values" means and list four typical operations you can perform on a function value. Does this mean functions are automatically pure?

### Exercise 2 — Distinguishing Function and Result

Given:

~~~typescript
function price(): number { return 500; }
const a = price;
const b = price();
~~~

How do the types of `a` and `b` differ? Which expression executed the body of `price`?

### Exercise 3 — Writing a Higher-Order Function

Write **applyTwice(operation, value)** where `operation` takes a number and returns a number. Compute `applyTwice(x => x + 2, 3)`. Why is `applyTwice` a HOF while the callback `x => x + 2` is not a HOF?

### Exercise 4 — Three Distinct Concepts

Distinguish **lambda**, **closure**, and **first-class function** with a TypeScript example. Must a lambda that captures no outer variables be considered a closure in the usual design sense?

### Exercise 5 — Storing Functions in an Array

Create an array containing three functions: **x+3, x×2, x−1**. Use a `for` loop to invoke each function left-to-right starting with input `5`. What is the result?

### Exercise 6 — Storing Functions in a Map

Create a `Map<string,(n:number)=>number>` with two actions `"square"` and `"double"`. Write `function run(name,n)` handling unsupported names. If the name comes from a client, what additional checks are needed?

### Exercise 7 — Factory Returning a Function

Write `makeMultiplier(factor)` returning a function taking `value`. Create `triple` and `quadruple`, then test them on input `7`. Is this an example of a HOF?

### Exercise 8 — Partial Application and Currying

Write `add(a,b)` and show how to create `addFive` via partial application. Then write the curried version `addCurried(a)(b)`. Distinguish the two techniques.

### Exercise 9 — Mutable Closure

~~~typescript
let minimum = 500;
const accepted = (n: number) => n >= minimum;
minimum = 1000;
console.log(accepted(700));
~~~

What does the program print? Why does a closure not automatically guarantee a snapshot? Fix it to preserve the threshold `500`.

### Exercise 10 — Stateful Closure

Write `createCounter()` returning a zero-argument function that increments `count` and returns `count`. Do two independent counters share `count`? Is the counter function pure?

### Exercise 11 — Composition and Order

Given `plusTwo(x)=x+2`, `timesThree(x)=3x`. Compute **compose(timesThree,plusTwo)(4)** and **compose(plusTwo,timesThree)(4)**. Can you swap their order merely because both are functions?

### Exercise 12 — Identity

Write `identity<T>(value:T):T` and show for a pure function `f` that `compose(f,identity)` and `compose(identity,f)` yield equivalent results when types match.

### Exercise 13 — Java Functional Interfaces

In Java 8, what are **Function<String,Integer>**, **Predicate<Integer>**, **Consumer<String>**, and **Supplier<Long>** used for? Why do `Consumer` instances often have side effects?

### Exercise 14 — Java Target Typing

Why is **IntUnaryOperator inc = n -> n + 1** valid, whereas assigning a lambda directly to `Object` without a cast is generally invalid? What information does a lambda's target type provide?

### Exercise 15 — Java Effectively Final

A Java lambda captures `int offset` and later tries to assign `offset=10`. What happens at compile time? If it captures a `final ArrayList` and calls `add`, does that make the callback pure?

### Exercise 16 — Java Method Reference

Write a `Function<String,Integer>` using **String::length**. Compare passing the method reference with calling `"abc".length()` and passing the number `3`.

### Exercise 17 — Python Late Binding

Explain the result when creating **[lambda x: x+i for i in range(3)]** in Python and calling each function with input `10` after the loop. Give one way to create three functions adding `0`, `1`, and `2` respectively.

### Exercise 18 — `Array.map(parseInt)`

Why can **["1","2","3"].map(parseInt)** produce unexpected results? Fix it with a callback specifying explicit parameter and radix.

### Exercise 19 — Comparing Functions

Two separately created **x => x*2** functions can return the same results. Why can **a === b** be `false`? In policy design, what data should serve as stable identity?

### Exercise 20 — JSON and Function Values

If an object has field `id` and field `calculate` holding a function, what happens with `JSON.stringify` in JavaScript? How would you design a storable and reloadable configuration format?

### Exercise 21 — Thunks and Lazy Evaluation

Write `withFallback(value, fallback)` accepting a zero-argument callback. Prove that `fallback` **does not run** when `value` already exists. Is a passed callback guaranteed to run exactly once by default?

### Exercise 22 — Async Callbacks

A function accepts `UserLoader(id)` returning `Promise<User>`. Why does `ids.map(loadUser)` not directly produce `User[]`? Distinguish `Promise.all` from a sequential `for` loop with `await` regarding start order and error handling.

### Exercise 23 — Listener Lifetimes

An event listener captures a huge array and stays in a registry for the application's lifetime. What risk arises? What problem does a returned `unsubscribe` function solve?

### Exercise 24 — HOFs and Purity

A Java `Predicate<Line>` queries a database and returns `true`/`false`; another `Strategy` object holds an immutable threshold. Are both pure? Why does passing behavior not automatically ensure purity?

### Exercise 25 — Property-Based Tests

Provide at least four testable properties for `makeAdder`, `compose`, `countWhere`, and `firstMatching` when callbacks are pure and data is valid.

### Exercise 26 — Designing a Mini Pipeline

An API receives a list of integers, needs to **filter positive numbers**, **double them**, and **sum them**. Design one pipeline using function values and one version using a `for` loop. Identify where the HOFs are, where function values are used, edge cases, and risks of overflow/side effects.

## 18. Reference Answers and Self-Assessment Criteria

### Exercise 1 — Functions as Values

First-class functions mean the language allows functions to be used in roles normally reserved for values: **assigning to variables**, **passing as arguments**, **returning from functions**, and **storing in objects/collections**. There is no requirement that a function value be pure: a function can log, read the clock, or mutate shared state.

### Exercise 2 — Function vs. Result

- **a** has type **() => number**: it references the function `price`.
- **b** has type **number** and value `500`: the call `price()` executed the function body.
- Calling **a()** later also returns `500` in this example.

Passing `a` to an API accepting a callback is valid; passing `b` to the same API is a type error.

### Exercise 3 — Higher-Order Function

~~~typescript
function applyTwice(
  operation: (value: number) => number,
  initial: number
): number {
  return operation(operation(initial));
}

const answer = applyTwice(n => n + 2, 3);
console.log(answer); // 7
~~~

`applyTwice` is a HOF because it **accepts the function `operation`**. The callback `n => n + 2` takes `number` and returns `number`, so it is not a HOF under the take/return-function definition, even though it is a **function value**.

### Exercise 4 — Lambda and Closure

**Lambda** is an expression syntax for writing functions; **first-class function** is the ability to treat functions as values; **closure** pertains to the lexical environment a function references:

~~~typescript
const double = (n: number) => n * 2; // Lambda without capture.

function makeAdder(delta: number) {
  return (n: number) => n + delta; // Captures delta.
}

const addFive = makeAdder(5); // Function value.
~~~

Under many runtime descriptions, even a non-capturing function is created in a lexical environment; however, in design discussions we usually emphasize **closures capturing needed outer bindings**. Do not equate lambda syntax with having shared mutable state.

### Exercise 5 — Array of Functions

~~~typescript
const steps = [
  (n: number) => n + 3,
  (n: number) => n * 2,
  (n: number) => n - 1
];

let value = 5;
for (const step of steps) {
  value = step(value);
}
console.log(value); // 15
~~~

The sequence is **5 → 8 → 16 → 15**. While creating the array, the functions do not execute yet.

### Exercise 6 — Map Registry

~~~typescript
const registry = new Map<string, (n: number) => number>([
  ["square", n => n * n],
  ["double", n => n * 2]
]);

function run(name: string, value: number): number {
  const action = registry.get(name);
  if (!action) throw new Error("Unsupported operation");
  return action(value);
}

console.log(run("square", 4)); // 16
~~~

This is a **two-operation allowlist**. If names come from a client, the shell must check authentication/authorization when needed, validate names and inputs, and keep privileged capabilities out of the registry unless required.

### Exercise 7 — Factory and HOF

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => value * factor;
}

const triple = makeMultiplier(3);
const quadruple = makeMultiplier(4);
console.log(triple(7));    // 21
console.log(quadruple(7)); // 28
~~~

`makeMultiplier` is a HOF because it **returns a function**. `triple` and `quadruple` only take/return `number` and are not HOFs. They are function values created via closures.

### Exercise 8 — Currying and Partial Application

~~~typescript
function add(a: number, b: number): number {
  return a + b;
}

const addFive = (b: number) => add(5, b);
const addCurried =
  (a: number) => (b: number) => a + b;

console.log(addFive(4));       // 9
console.log(addCurried(5)(4)); // 9
~~~

Partial application fixes one or more parameters. Currying converts a multi-parameter signature into calls taking one parameter at a time. A curried function is easy to partially apply, though the two terms are not completely interchangeable.

### Exercise 9 — Closure with Mutable Binding

The program prints **false**, because `minimum` is already `1000` when the callback runs. The closure references the binding rather than pinning the initial value. Fix:

~~~typescript
let minimum = 500;
const snapshot = minimum;
const accepted = (n: number) => n >= snapshot;

minimum = 1000;
console.log(accepted(700)); // true
~~~

With a mutable object instead of a number, proper copying/ownership is needed rather than merely declaring a `const` variable holding the reference.

### Exercise 10 — Stateful Counter

~~~typescript
function createCounter(): () => number {
  let count = 0;
  return () => ++count;
}

const a = createCounter();
const b = createCounter();
console.log(a(), a(), b()); // 1 2 1
~~~

Each call to `createCounter` creates a new lexical environment, so **`a` and `b` keep separate `count` variables**. The counter is not pure because with the same empty arguments its return value changes across calls.

### Exercise 11 — Composition Order

- `compose(timesThree,plusTwo)(4) = timesThree(6) =` **18**.
- `compose(plusTwo,timesThree)(4) = plusTwo(12) =` **14**.

They cannot be swapped because **composition is not commutative in general**.

### Exercise 12 — Identity Function

~~~typescript
function identity<T>(value: T): T {
  return value;
}
~~~

For pure `f`, `f(identity(x)) = f(x)` and `identity(f(x)) = f(x)` within the valid domain. Hence the identity function does not alter the result of a composition chain. Pay attention to type compatibility when `f` maps `A` to `B`: `identity` must match the type at the position where it is used.

### Exercise 13 — Java Functional Interfaces

- **Function<String,Integer>** takes a `String` and returns an `Integer`, e.g., length.
- **Predicate<Integer>** takes an `Integer` and returns `boolean`.
- **Consumer<String>** takes a `String` and returns no useful value (`void`), e.g., logging.
- **Supplier<Long>** takes no arguments and provides a `Long` when invoked.

`Consumer` is commonly used for actions like printing, sending notifications, or mutating state, yet **the interface does not require side effects**. Distinguish *typical usage* from type guarantees.

### Exercise 14 — Java Target Typing

The expression **n -> n + 1** does not independently specify the type of `n` or the interface method. When assigned to `IntUnaryOperator`, the compiler knows **`n` is `int`**, the function returns `int`, and it must match **`applyAsInt(int)`**. Thus:

~~~java
java.util.function.IntUnaryOperator inc =
    n -> n + 1;

// Cannot directly assign a lambda without an appropriate
// target functional interface to Object:
// Object wrong = n -> n + 1;
~~~

You can cast a lambda to a functional interface when an API truly requires `Object`, but that **loses callable contract information at the `Object` level**. In Java design, declaring parameters with the right interface is clearer.

### Exercise 15 — Java Effectively Final

If a local variable `offset` is captured by a lambda and then reassigned, the compiler reports an error because `offset` is no longer **effectively final**. Capturing an `ArrayList` via a `final` reference still allows mutating the List contents if the object is mutable, so a callback calling `list.add(...)` **has side effects** and may need concurrency control.

### Exercise 16 — Java Method Reference

~~~java
java.util.function.Function<String, Integer> length =
    String::length;

int a = length.apply("abc"); // 3
int b = "abc".length();      // 3
~~~

**String::length** in a target-typed context creates callable behavior for later. **"abc".length()** is an already-evaluated expression returning `int` `3`. Both may yield the same concrete number, yet they differ in type and role.

### Exercise 17 — Python Late Binding

The three closures created in the list comprehension share the same binding `i`, so calling them later with `10` yields **[12, 12, 12]**. You can pin `i` using a default argument:

~~~python
operations = [
    lambda x, i=i: x + i
    for i in range(3)
]
print([f(10) for f in operations])  # [10, 11, 12]
~~~

This example shows that lexical binding/capture semantics can vary across languages. Do not assume every lambda copies variable values upon creation.

### Exercise 18 — `parseInt` in `Array.map`

~~~typescript
const unexpected = ["1", "2", "3"].map(parseInt);
// [1, NaN, NaN]

const expected = ["1", "2", "3"].map(
  text => Number.parseInt(text, 10)
);
// [1, 2, 3]
~~~

`Array.map` passes **(value, index, array)**, whereas `parseInt` treats its second argument as the **radix**. Indices `0, 1, 2` get passed into the radix slot. Wrapping in a lambda ensures only the string and explicit base `10` are passed.

### Exercise 19 — Function Identity

**a === b** tests whether both refer to the same object, not mathematical equivalence of two functions. Two arrow expressions create two separate function objects that typically have distinct identities even with the same formula. When policies need to be stored or traced, use **policy ID, version, immutable configuration, and contract tests**, not source-text comparisons.

### Exercise 20 — Serializing Functions

`JSON.stringify` skips function-valued properties on objects. Example:

~~~typescript
const config = {
  id: "double",
  calculate: (n: number) => n * 2
};
console.log(JSON.stringify(config)); // {"id":"double"}
~~~

Better design:

~~~json
{
  "operation": "multiply",
  "factor": 2,
  "schemaVersion": 1
}
~~~

When loading it back, **validate the schema**, choose an implementation from an allowed registry, and pass `factor` as data. Never reconstruct functions using `eval` on untrusted config contents.

### Exercise 21 — Thunk

~~~typescript
function withFallback<T>(
  value: T | undefined,
  fallback: () => T
): T {
  return value === undefined ? fallback() : value;
}

const result = withFallback(
  5,
  () => {
    throw new Error("Fallback must not run");
  }
);
console.log(result); // 5
~~~

The callback does not run when `value` is already present. **There is no guarantee that a passed callback always runs exactly once**: the HOF controls invocation count and may skip calling it. Read the API contract.

### Exercise 22 — Async Callbacks

A callback `loadUser` returns **Promise<User>**, so `Array.map` produces **Promise<User>[]**. `Promise.all` accepts a list of Promises and returns a Promise of results once all succeed, preserving **result order corresponding to input order**. Calls are initiated without waiting for each one to finish first; an error in one Promise rejects `Promise.all` without automatically canceling the other requests.

A `for` loop with `await` processes **sequentially**; it suits cases needing execution order or rate limiting, though it can increase total latency. Neither choice fits every API: consider **max concurrency, retries, timeouts, and idempotency**.

### Exercise 23 — Listeners and Memory

A callback can hold a reference to a large array, keeping the array alive even after the request that created it finishes, causing **memory retention/leaks** if unsubscription is forgotten. A returned `unsubscribe` function lets the caller **remove the listener from the registry** when no longer needed. It is a function value, though it typically **has side effects** on the registry.

### Exercise 24 — HOF, Strategy, and Purity

A `Predicate` querying a database is **impure** even with a functional interface type, because its results and errors depend on external data/connections. A `Strategy` holding only an immutable threshold and a pure numeric comparison method **can be pure** if no other side effects exist. Both OO objects and function values can be pure or impure; the mechanism for passing behavior **does not determine purity on its own**.

### Exercise 25 — Property-Based Tests

Testable properties:

1. `makeAdder(delta)(x) = x+delta` for valid arithmetic.
2. `compose(f,g)(x) = f(g(x))`.
3. `compose(identity,f)(x) = f(x)` and `compose(f,identity)(x) = f(x)` when types match.
4. `countWhere(values, alwaysFalse) = 0`.
5. `countWhere(values, alwaysTrue) = values.length`.
6. `firstMatching` returns the **first** element satisfying the predicate or `undefined` when none matches.
7. `firstMatching` does not call the predicate after the chosen element per the implementation in this lesson.
8. Pure functions do not mutate inputs and yield equivalent outputs for the same inputs.

Tests must handle numeric bounds, immutable data, and `null`/`undefined` cases according to each API's contract.

### Exercise 26 — A Mini Pipeline

One way using function values:

~~~typescript
const positive = (n: number) => n > 0;
const double = (n: number) => n * 2;
const add = (sum: number, n: number) => sum + n;

function viaPipeline(
  values: ReadonlyArray<number>
): number {
  return values
    .filter(positive)
    .map(double)
    .reduce(add, 0);
}
~~~

Single `for`-loop version:

~~~typescript
function viaLoop(
  values: ReadonlyArray<number>
): number {
  let total = 0;
  for (const n of values) {
    if (n > 0) {
      total += n * 2;
    }
  }
  return total;
}

console.log(viaPipeline([-1, 2, 3])); // 10
console.log(viaLoop([-1, 2, 3]));     // 10
console.log(viaPipeline([]));         // 0
~~~

**Array.filter/map/reduce** are HOFs because they accept function values as parameters. **positive/double/add** are callbacks. **viaLoop** neither accepts nor returns functions, yet it can still be observably pure given valid, stable data.

Both versions must share the same policies on **`NaN`, `Infinity`, non-integers, overflow, rounding, and not mutating input**. For numbers exceeding the `Number` safe integer range, results may be financially inaccurate; validate data and use suitable numeric types. With large datasets, the `Array.filter`/`map` version may allocate intermediate arrays; do not draw performance conclusions without measuring.

## 19. Summary: Functions Can Be Moved and Composed Like Data

### 19.1. Mind Map

~~~mermaid
flowchart TD
    A["Functions as first-class values"] --> B["Assign to variables"]
    A --> C["Pass as parameters"]
    A --> D["Return from other functions"]
    A --> E["Store in List / Map / Object"]
    C --> F["Higher-order function"]
    D --> G["Closure / Factory / Partial application"]
    F --> H["map / filter / reduce / callback"]
    G --> I["Configure behavior from data"]
    B --> J["Function composition"]
    E --> J
    H --> K["Pure functions when free of effects"]
    I --> K
    K --> L["Easier to test, reuse, and reason about"]
~~~

The diagram highlights **design possibilities**, without claiming every function in these four roles is pure. When a callback reads the clock or calls the network, isolate effects and manage lifecycles.

### 19.2. Code Reading and Review Checklist

| Question | Why check it? |
| --- | --- |
| Is this a function value or a function call result? | Avoid calling too early or passing the wrong type |
| When and how many times will the HOF invoke the callback? | Determines correctness and side effects |
| Does the callback capture mutable variables? | Avoid unexpected result changes |
| Should an immutable snapshot be pinned? | Keeps a request consistent |
| Does the API have explicit function types? | Verify input/output compatibility |
| Can the behavior be named for readability? | Avoid long, hard-to-maintain lambdas |
| Is a policy object needed instead of multiple callbacks? | Useful when metadata, version, and multiple operations exist |
| Is composition in the right order? | Order changes business results |
| Are there errors/Promises to handle? | Avoid dropping async errors or assuming data is ready |
| Does the callback retain resources too long? | Prevent memory retention and listener leaks |
| Does the registry hold privileged actions? | Protect authentication/authorization |
| Are functions being serialized/cached improperly? | Distinguish function identity from domain data |
| Is function syntax being confused with purity? | Inspect I/O, shared state, and mutation |

### 19.3. Summary of Core Concepts

1. **First-class function**: functions can be used as values—assigned, passed, returned, stored, and invoked later.
2. **Higher-order function**: a function that takes or returns a function; it leverages passing behavior.
3. **Lambda/anonymous function**: syntax for expressing a function; not the sole way to use first-class functions.
4. **Closure**: a function retaining access to its lexical environment, holding either immutable values or mutable state.
5. **Composition**: connecting type-compatible function values; must preserve ordering and error contracts.
6. **Purity**: a property of observable behavior, not of arrow syntax, `for` loops, or interfaces.
7. **Java functional interface**: Java 8+ API model for passing behavior via objects with a single abstract method.
8. **Effectful callbacks**: passed functions can still perform I/O, throw errors, run asynchronously, or retain resources; boundaries are required.

### 19.4. Conclusion

**Functions as first-class values** means a program can **carry behavior across locations** just like any other value: naming it, holding it in data structures, passing it to generic algorithms, returning it from a factory, and invoking it when needed. This is the direct foundation for building **higher-order functions, callbacks, closures, currying, partial application, and function composition**.

The key takeaway is not to write everything with lambdas, but to understand **which behavior needs to be swapped or composed**, **when it is invoked**, **which values it depends on**, and **whether it has side effects**. When these boundaries are clear, function values become a pragmatic tool that makes software easier to test, reuse, and reason about—while still integrating cleanly with loops, strategy objects, and I/O-bearing application layers.
