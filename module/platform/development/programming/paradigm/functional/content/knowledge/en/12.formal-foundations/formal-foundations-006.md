# Eta-Conversion and Applicability Conditions

## 1. What Question Does Eta-Conversion Answer?

In **Functional Programming**, we often encounter two ways to express a transformation:

```ts
const double = (n: number): number => n * 2;

// Defining an extra function that merely forwards the argument.
const doubleViaWrapper = (n: number): number => double(n);
```

From an **input → output** perspective, both functions compute the same value for a `number` argument. In lambda calculus, the idea of removing a parameter that is merely forwarded like this is called **eta-reduction** (η-reduction). The reverse transformation, adding a parameter and forwarding it, is called **eta-expansion** (η-expansion). Together, both belong to **eta-conversion**.

Yet are those two TypeScript definitions **completely equivalent in every program**? The answer is **no**: `Object.is(double, doubleViaWrapper)` returns `false` because they are two distinct function objects. Other differences can arise regarding `this`, argument count, when an expression is computed, side effects, and termination.

Therefore, this lesson clearly distinguishes:

1. **The formal η rule** in lambda calculus, along with free-variable and typing conditions.
2. **Equivalence by return value upon function application**.
3. **Observational equivalence in real-world languages**, which is further influenced by evaluation strategy, side effects, and properties of function objects.

This is part of the formal foundations of the functional programming paradigm: after mastering pure functions, data immutability, composition, and lazy evaluation, we use β/η transformations to reason about program structure and identify when a simplification is safe.

## 2. The η Rule in Lambda Calculus

### 2.1. Forms of Reduction and Expansion

In lambda calculus, the basic η forms are:

```text
η-reduction:
    λx. (M x)  →η  M

η-expansion:
    M  →η  λx. (M x)

Mandatory condition:
    x ∉ FV(M)
```

Notation:

- `λx. E` is a function taking parameter `x` and evaluating expression `E`.
- `M x` means applying `M` to argument `x`.
- `FV(M)` (*free variables*) is the set of **free** variables in `M`.
- `x ∉ FV(M)` means `x` does not occur free in `M`.

The form `λx. M x` may only be reduced to `M` when `x` is truly a parameter **passed intact into the argument position**, and `M` does not depend on `x` as a free variable.

Valid examples:

```text
λx. f x            →η  f
λn. square n       →η  square
λmessage. send message →η send
```

The examples above assume `f`, `square`, and `send` are well-typed functions, `x`/`n`/`message` are not free in the expression in the function position, and we are reasoning in a semantic system permitting the η rule.

Examples that are **not** in η form:

```text
λx. f (x + 1)      // Transforms the argument before forwarding.
λx. f x x          // Uses x twice, not simply "M x".
λx. x              // No M x application to reduce.
λx. g (f x)        // Composition; cannot drop x to get g or f.
```

One can express `λx. g (f x)` as `g ∘ f` in a system with an appropriate composition operator, but that is a **composition representation**, not a direct η step to `g` or `f`.

### 2.2. η-Expansion Is Not Always Adding an Arbitrary Callback

If `M` is a function of type `A → B`, we can write:

```text
M : A → B
x : A

M             : A → B
λx:A. (M x)   : A → B
```

Assuming `M` is a pure, fixed function value and the model only observes results upon function application, the two expressions yield the same result for every input of type `A`. Adding a wrapper function layer is **η-expansion**.

In TypeScript, an example close to this rule is:

```ts
type Formatter = (value: number) => string;

const format: Formatter = (value) => String(value);

const etaExpanded: Formatter = (value) => format(value);

// Same value for valid arguments:
format(123);       // "123"
etaExpanded(123);  // "123"
```

This is an **illustration of call results**, not a claim that the two function objects are identical under every JavaScript observation.

## 3. Why Is the Free Variable Condition Mandatory?

### 3.1. Distinguishing Bound and Free Variables

A variable is called **bound** if it lies in the scope of a `λ` defining that variable. A variable appearing without being bound by any `λ` in the expression is a **free** variable.

```text
Expression                 FV(expression)

x                          {x}
λx. x                      {}
λx. f x                    {f}
λx. (f x) y                {f, y}
λy. x + y                  {x}
```

Simple inductive definition:

```text
FV(x)       = {x}
FV(M N)     = FV(M) ∪ FV(N)
FV(λx. M)   = FV(M) \ {x}
```

In the example `λx. f x`, `x` is bound on the outside and `f` is a free variable. Since `x ∉ FV(f)`, it can reduce to `f` in a system allowing η.

### 3.2. What Happens If the Condition Is Ignored?

Consider the following **open** expression, where `x` is a free variable:

```text
M = λy. x + y

// x is a value from the outer environment.
// Applying M to 3, when x = 10, yields 13.
```

If we η-expand using the exact name `x`, we would write:

```text
λx. ((λy. x + y) x)
```

This is **wrong** because the new `λx` has **captured** the `x` that was free in `M`. Instead of referencing `x` from the outer environment, `x` inside the inner function now references the new parameter. The new expression, when applied to argument `3`, returns `6` instead of `13`.

A valid expansion picks a **fresh** variable name, such as `z`:

```text
M = λy. x + y

λz. ((λy. x + y) z)
              ↑    ↑
             x is free in M
                   z is the new parameter

With x = 10 and z = 3, the result is still 13.
```

When renaming a bound variable to avoid collisions, we use **alpha-conversion** (α-renaming):

```text
λx. x     ≡α     λz. z
```

α-renaming does not alter expression meaning provided free variable capture is avoided. The safe procedure is to **pick a new variable that does not occur free in M**, or rename necessary bindings before performing η-conversion.

**Conclusion at this step:** The condition `x ∉ FV(M)` is a condition about **scope and substitution correctness**, not an optional optimization trick.

## 4. Typing Conditions in Typed Lambda Calculus

In **simply typed lambda calculus**, every function and argument must have compatible types. The η rule can be presented as follows:

```text
Premises:
    Γ ⊢ M : A → B
    x : A
    x ∉ FV(M)

Then:
    Γ ⊢ λx:A. (M x) : A → B

With the η principle for functions:
    λx:A. (M x) ≡η M
```

Here `Γ` is the typing context of free variables. Typing conditions ensure we do not “reduce” a non-function expression or pass an argument of an incompatible type into `M`.

Example:

```text
f : Int → Bool

λx:Int. f x    ≡η    f

k : Int
λx:Int. k x    // Ill-typed: k is not a function.
```

If `M` is a **curried** multi-parameter function, one can expand multiple layers:

```text
f : A → B → C

f
≡η λx:A. f x
≡η λx:A. λy:B. f x y
```

Fresh variables must be chosen to avoid capture and types must match. For an **uncurried** two-argument function like `(a, b) => ...` in JavaScript, one cannot mechanically equate it with `A → B → C`: parameter reception and intermediate results differ.

### 4.1. η for Non-Function Data Types

In richly typed language systems, there are **η-like principles** for certain other constructs. For instance, for a product `A × B` in some formal systems:

```text
p : A × B
(π₁(p), π₂(p)) ≡η p
```

The idea is that a pair is identified by its two components. However, **this lesson focuses on η for functions**; η principles for pairs, records, or other data types depend on the type system and defined equivalence relation. One should not extrapolate rules for all data types directly from the function rule.

## 5. Distinguishing Eta-Conversion and Beta-Reduction

**Beta-reduction** (β-reduction) is **function application**: replacing a parameter with an argument via capture-avoiding substitution. **Eta-reduction** is removing a parameter-forwarding wrapper layer.

```text
β-reduction:
    (λx. M) N    →β    M[x := N]

η-reduction:
    λx. (M x)    →η    M
    with x ∉ FV(M)
```

Example with `f` as a suitable function:

```text
(λx. f x) 5
      |
      +--- β ---> f 5

λx. f x
      |
      +--- η ---> f
```

The two transformations answer different questions:

| Concept | Target being reduced | Notable condition |
| --- | --- | --- |
| α | Name of a bound variable | Renaming must not capture free variables |
| β | Application `(λx.M) N` | Capture-avoiding substitution; mind evaluation strategy when implementing |
| η | Wrapper function `λx. M x` | `x` is not free in `M`; requires appropriate equivalence |
| Composition | Combining two or more transformations | Output/input types must match |

For pure lambda calculus, the α, β, and η rules form a language for reasoning about expressions. Yet **equality in a formal theory** and **a behavior-preserving optimization of a concrete program** are not automatically identical. Hence we must ask how the program is evaluated and what can be observed.

## 6. Output Equivalence vs. Contextual Equivalence

There are at least two levels of “sameness” worth distinguishing:

**Extensional equivalence**: two functions yield the same result when applied to every corresponding input in the domain under consideration.

```text
f ≈ext g  if  for all x, f x and g x have the same appropriate result.
```

**Contextual equivalence**: no valid program context can distinguish the two expressions through observations permitted by the language, such as values, termination, exceptions, I/O, or reference identity.

In a **pure, total** function system where observation is based solely on application results, the η rule reflects the idea that a function is determined by its behavior on each input. The *total* condition means the relevant computations always produce a result per contract, rather than potentially diverging or failing with errors.

In a real-world language, we must also consider:

- **Partiality:** an expression may not terminate, may throw errors, or may only be defined on certain inputs.
- **Effects:** an expression may log, read time, mutate state, or perform I/O.
- **Evaluation strategy:** building a wrapper function can defer evaluating the expression in the function position.
- **Intensional observations:** a program may compare function references, read `name`, `length`, or observe other traits.
- **Calling convention:** `this`, actual parameter count, default arguments, rest parameters, overloads, `new`, async/generator.

Therefore, **η is not an unconditional textual transformation applicable to every piece of code containing a wrapper**.

## 7. Evaluation Strategy Conditions: Strict and Lazy Can Differ

### 7.1. Call by Value May Evaluate Function Expressions Earlier

In a strict language like JavaScript, consider `M` as an **expression producing a function**, rather than a variable already bound to a stable function:

```ts
function makeFunction(): (n: number) => number {
  console.log("creating");
  return (n) => n * 2;
}

// makeFunction() computation happens immediately:
const direct = makeFunction();

// makeFunction() computation is deferred until the wrapper is called:
const etaExpanded = (n: number) => makeFunction()(n);
```

If we only observe the results of calling `direct(3)` and `etaExpanded(3)` in a side-effect-free context, both can return `6`. However, these examples differ in **when** the log occurs and **how many times** `makeFunction` is called if the wrapper is called multiple times. If `makeFunction` throws an error or fails to terminate, a program that never calls the wrapper may keep running, whereas the direct expression cannot proceed.

The difference still matters even without logging:

```text
M = an expression taking infinite time before returning a function

Call by value:
    M                      // Does not terminate.

Eta-expanded:
    λx. M x                 // The function value can be created immediately.
                            // Only fails to terminate when it needs to be called.
```

With **call by value** and potential non-termination, η-expanding an arbitrary expression can alter behavior. A sufficient condition commonly used in local reasoning is that `M` **is already a function value** and we only observe call results on valid inputs, ignoring function identity or reflective metadata. This is an additional semantic condition beyond `x ∉ FV(M)`.

### 7.2. Call by Name and Call by Need Also Require Examining Context

Under **call by name**, an expression may be re-evaluated whenever it is used. Under **call by need**, an expression can be deferred and memoized after the first forced evaluation. Both change **when** an expression is demanded, yet neither implies η-conversion is automatically safe in every lazy language.

In Haskell, a classic example is `seq`, an operation that can observe whether its first argument has been evaluated to **weak head normal form (WHNF)**:

```haskell
f :: Int -> Int
f = undefined

g :: Int -> Int
g x = f x

a = seq f "ready"   -- Does not produce "ready": f is bottom.
b = seq g "ready"   -- Produces "ready": g is a lambda, already in WHNF.
```

If we only apply the functions to an integer, neither `f 3` nor `g 3` has a defined result. However, `seq` distinguishes the function value `f` itself from the wrapper function `g`. Thus, η can alter observable behavior even in a **pure language with lazy evaluation** when the language provides an observation primitive for definedness like `seq`.

Distinguish two statements:

1. **The η law** belongs to a predetermined equational theory with a specific notion of equivalence.
2. **A semantics-preserving program rewrite** must respect every observation permitted by the language and execution context.

Do not infer from “Haskell is pure” or “JavaScript has thunks” that every eta-reduction preserves behavior in all contexts.

## 8. Side Effects, Mutable Data, and Value Read Timing

Even when `M` is already a function variable, in a language with **mutable bindings**, reading the variable when creating the wrapper versus when running the wrapper can differ:

```ts
let transform = (n: number) => n + 1;

const snapshot = transform;
const etaWrapper = (n: number) => transform(n);

transform = (n: number) => n + 100;

snapshot(1);   // 2: uses the function captured before reassignment.
etaWrapper(1); // 101: reads the transform variable at call time.
```

These two snippets represent two different contracts:

- `snapshot` holds a reference to a specific function value.
- `etaWrapper` holds a closure that can read the latest `transform` binding.

In pure lambda calculus, free variables are not cells that can be arbitrarily reassigned during execution. Therefore, if applying the η law from a pure system to code with mutable state, we must analyze **when variables are read**, not just whether the syntax looks like `(x) => f(x)`.

Similarly, if `M` performs I/O or reads time when evaluated, eta-expansion can defer or repeat side effects. If `M` itself is pure and constant, yet **the function returned by `M`** has side effects when called, both expressions may trigger the same effects **within the scope of a single-argument application**; one must still verify identity, ordering, call count, and evaluation scope. Function purity cannot be concluded solely from η form.

## 9. Things That Make a Wrapper and Original Function Differ in JavaScript/TypeScript

### 9.1. Function Identity and Callback Registration

```ts
const handle = (value: number): void => {
  console.log(value);
};

const wrapper = (value: number): void => handle(value);

Object.is(handle, wrapper); // false

const listeners = new Set<(value: number) => void>();
listeners.add(handle);

listeners.delete(wrapper); // false, does not remove handle.
listeners.delete(handle);  // true
```

If using a wrapper with an API requiring **the exact same callback** to unsubscribe, adding or removing a wrapper changes behavior. Beyond references, some programs observe function properties, stack traces, or reflection mechanisms.

**Practical condition:** If an API uses callback identity for subscribe/unsubscribe, keep the same function reference; do not arbitrarily apply η-expansion “for clarity” and thereby alter the passed reference.

### 9.2. `this` and Object Methods

A JavaScript method often receives `this` from **how it is called**. Adding a wrapper can change the receiver:

```ts
const printer = {
  prefix: "ORDER",
  format(id: string): string {
    return this.prefix + "-" + id;
  },
};

const direct = printer.format;
const wrapped = (id: string) => printer.format(id);

wrapped("7"); // "ORDER-7"

// In strict mode, calling direct("7") makes this undefined,
// so accessing this.prefix can throw a TypeError.
```

`wrapped` invokes `printer.format` as a method call; `direct` is a function detached from its receiver. Conversely, another wrapper like `(id) => direct(id)` still fails to restore `this`. Thus, the formal η rule for a unary function **does not automatically cover JavaScript's receiver mechanism**.

When needing to freeze the receiver, one can use `printer.format.bind(printer)`, though `bind` also creates a new function object with its own characteristics.

### 9.3. Callbacks Can Receive More Arguments Than Expected

In mathematics, `λx. f x` describes **one** argument. Yet a JavaScript callback can receive an extra index, source array, or other additional arguments:

```ts
const inputs = ["10", "10", "10"];

inputs.map(parseInt);                 // [10, NaN, 2]
inputs.map((text) => parseInt(text)); // [10, 10, 10]
```

`Array.prototype.map` passes `(element, index, array)`. `parseInt` accepts a second parameter `radix`, so `index` is misinterpreted as the base: `0` typically defaults, `1` is invalid, `2` parses `"10"` as `2`. The single-parameter wrapper only forwards `text`, so the result differs.

This is a key example: **calling a function with one argument** and **passing that function into every context that might call it with multiple arguments** are not the same observation condition.

Another example is actual argument count:

```ts
function countArgs(...args: unknown[]): number {
  return args.length;
}

const wrapper = (x?: unknown) => countArgs(x);

countArgs(); // 0
wrapper();   // 1: x is undefined yet still passed.
```

In contexts allowing zero-argument or multi-argument calls, a unary wrapper is not necessarily equivalent to the original function.

### 9.4. Constructors, Async, Generators, Overloads, and Generics

When considering eta-conversion in the TypeScript/JavaScript ecosystem, also check:

- **Constructor / `new`:** A regular function or class can be used with `new`; an arrow wrapper cannot be used as a constructor the same way.
- **`async`:** `async (x) => f(x)` always involves a Promise; it can alter Promise identity, error-handling timing, and stack traces compared to returning `f(x)` directly.
- **Generator:** Replacing a generator function with an ordinary wrapper can change when the generator body begins executing, return value type, and iterator properties.
- **Overload:** An overloaded function can have multiple call signatures; a wrapper declaring a single signature can lose type-checking capability at call sites.
- **Generic:** A polymorphic function can preserve type relationships between input and output; a wrapper using `unknown` or overly wide casts can lose those relationships.
- **Default / rest parameters:** Adding or removing a function layer can change argument-presence details; do not assume type `(x: A) => B` captures all runtime calling rules.

Example preserving polymorphism when writing a wrapper:

```ts
function identity<T>(value: T): T {
  return value;
}

// Input and output preserve the same type T:
const genericWrapper = <T>(value: T): T => identity(value);

const result = genericWrapper({ id: 1 });
// TypeScript infers { id: number }.

const widenedWrapper = (value: unknown): unknown => identity(value);
// Output type has been widened to unknown.
```

Both wrappers can still return the same **runtime value** in appropriate calls, yet their **type APIs** are not equivalent. In a TypeScript project, preserving type contracts is also a condition when refactoring.

## 10. When Is Eta-Reduction Truly Useful?

Once conditions are verified, η-reduction removes redundant forwarding layers and clarifies intent:

```ts
type Item = Readonly<{ priceVnd: number }>;

const getPrice = (item: Item): number => item.priceVnd;

const items: ReadonlyArray<Item> = [
  { priceVnd: 10_000 },
  { priceVnd: 20_000 },
];

// Version with wrapper:
const pricesA = items.map((item) => getPrice(item));

// Direct version:
const pricesB = items.map(getPrice);

// Both produce [10000, 20000] for the defined getPrice.
```

Why is this example a reasonable refactor?

1. `getPrice` is a pure, stable function accepting exactly the one needed parameter.
2. `map` passes extra `index` and `array`, but `getPrice` does not use them.
3. Nothing relies on the identity of the created wrapper.
4. There are no `this` receiver, constructor, or effect-ordering requirements here.
5. Removing the wrapper preserves the input/output type contract.

Conversely, replacing `getPrice` with `parseInt` invalidates the second condition.

### 10.1. Eta-Expansion Also Has Practical Uses

Adding a wrapper `(x) => f(x)` is a good choice when needing to:

- **Restrict arguments** forwarded to an API like `map`.
- **Pin how an object method's receiver** is invoked.
- **Pass extra context** intentionally, e.g., `(x) => f(x, options)`; at that point the expression is no longer a pure η-expansion of `f`.
- **Place a boundary** to adjust call timing, instrument metrics, or catch errors; if the wrapper adds logic, that is an intentional behavioral change.
- **Match a callback type contract** in a library or application.

Therefore, “point-free style” is not inherently easier to read. Higher-order functions, composition, and η-conversion should serve clarity of reasoning and maintainability, not character-count golf.

## 11. Checklist for Verifying an Eta-Conversion

Before automatically or manually converting `(x) => f(x)` to `f`, walk through these questions:

| Check | Question to answer | If failed |
| --- | --- | --- |
| **Syntactic form** | Is the parameter forwarded intact, exactly once, as the argument to `M`? | This may be a different transformation, not basic η |
| **Free variables** | Is `x ∉ FV(M)`? Does the fresh variable avoid capture? | Formal η is invalid |
| **Types** | Do `M : A → B` and the wrapper share the appropriate type? | Cannot guarantee type contract |
| **Evaluation** | Is `M` already a stable value or computed at a different time? | May change termination, errors, and cost |
| **Side effects** | Are there logs, I/O, randomness, state reads/writes, time? | Must verify effect count, timing, and ordering |
| **Function observation** | Does anything rely on identity, `new`, `name`, `length`, stack traces? | Wrapper may be observably different |
| **Calling rules** | Are there `this`, overloads, generics, extra args, rest/defaults? | Direct function and wrapper may not be interchangeable |
| **Evidence** | Are there value tests, edge cases, and relevant API behavior checks? | Insufficient basis to refactor |

Pick the **equivalence level** to preserve before deciding. If a task only requires a unary pure function returning the same result, a brief check may suffice. If the function is an event callback, a method using `this`, or an async job with I/O, specific runtime traits must be checked.

### 11.1. A Controlled Refactoring Example

Suppose a cart-analytics app needs to extract `sku`s from immutable data:

```ts
type Product = Readonly<{
  sku: string;
  quantity: number;
}>;

const selectSku = (p: Product): string => p.sku;

function skus(products: ReadonlyArray<Product>): string[] {
  return products.map(selectSku);
}
```

We can justify reducing `(p) => selectSku(p)` to `selectSku` because:

- The parameter is merely forwarded.
- `p` is not free in `selectSku`.
- Both expressions have type `Product → string`.
- `selectSku` is an invariant function value with no external state dependencies.
- The function ignores extra arguments that `map` might pass.
- The resulting array is unchanged and no wrapper identity needs to be preserved.

This is a case where η-reduction is useful at the design level: producing a concise pipeline without **obscuring semantic conditions**.

## 12. True/False and Reasoning Exercises

### Exercise 1 — Identifying the Formal Rule

Given these lambda expressions, decide which can be η-reduced:

```text
a) λx. f x
b) λx. f (g x)
c) λx. (λy. x y) x
d) λz. h z
e) λx. (k x) + 1
```

Suggested answers:

- **a:** Yes, provided `x ∉ FV(f)` and types match.
- **b:** Not directly to `f` or `g`; requires composition analysis.
- **c:** Cannot be reduced in the form `λx. M x` with `M = λy. x y`, because `x` is a free variable of `M`.
- **d:** Yes, provided `z ∉ FV(h)` and `h` has an appropriate function type.
- **e:** No, because the whole body is an addition; `x` is not simply the outermost argument of an application `M x`.

### Exercise 2 — Picking a Fresh Variable to Avoid Capture

Given `M = λy. x + y` where `x` is free. Write a valid η-expansion of `M` and an invalid version caused by variable capture.

Answer:

```text
Valid:   λz. ((λy. x + y) z)
Invalid: λx. ((λy. x + y) x)
```

Explain why with outer value `x = 10` and argument `3`, the valid expression yields `13` while the invalid expression yields `6`.

### Exercise 3 — Distinguishing β and η

```text
(λx. increment x) 5
```

One can:

- **β**-reduce the entire application to get `increment 5`.
- **η**-reduce the inner function, under condition `x ∉ FV(increment)`, to get the same expression `increment 5`.

Point out which part of the expression is transformed in each approach.

### Exercise 4 — Runtime Context Causing Different Outcomes

Predict the output and explain:

```ts
let f = (n: number) => n + 1;

const a = f;
const b = (n: number) => f(n);

f = (n: number) => n * 10;

console.log(a(2));            // ?
console.log(b(2));            // ?
console.log(Object.is(a, b)); // ?
```

Answer: `3`, `20`, `false`. This is not a counterexample to pure lambda calculus equality; it illustrates the difference when **mutable variables** and closure identity observations are present.

### Exercise 5 — Checking Callbacks

Why is `["10", "10", "10"].map(parseInt)` not equivalent to `["10", "10", "10"].map(x => parseInt(x))` in JavaScript? State **all arguments passed by the API to the callback**, then propose a safe version with base 10:

```ts
const result = ["10", "10", "10"].map((x) => parseInt(x, 10));
// [10, 10, 10]
```

### Exercise 6 — η and Lazy Evaluation

Explain why `f = undefined` and `g x = f x` in Haskell can yield two different outcomes when passed to `seq`. Distinguish **a function value already in WHNF** from **an unevaluated function body**.

### Exercise 7 — Choosing a Transformation in Real Applications

Given the code:

```ts
const ids = orders.map((order) => extractId(order));
```

Should it be changed to `orders.map(extractId)`? Before changing, we need to know: `extractId`'s type, whether it takes extra parameters, whether it uses `this`, whether it reads mutable state, whether it produces effects, and whether callback identity is relied upon anywhere. If `extractId` is a pure unary function ignoring extra arguments, this is a reasonable refactor.

## 13. Summary of Sufficient Conditions and Applicability Boundaries

**Formal eta-conversion** for functions states that:

```text
λx. M x  ≡η  M
```

provided `x` is not free in `M` and types are compatible. The core idea is: if a function simply takes an argument and forwards it intact to another function, the forwarding layer adds nothing **within the chosen equivalence model**.

To apply this safely in software design, we must also verify **observable properties** permitted by the language and API. In pure programs with invariant functions considering only application results on valid arguments, eta-reduction is often a good simplification. In programs with I/O, function references, `this`, overloads, async, lazy/strict evaluation, or non-termination, a wrapper can alter semantics significantly.

Mastering η helps you read and write **higher-order functions**, **composition**, **point-free style**, and lambda-calculus-based program transformations on solid footing. The target competency is not eliminating every wrapper, but **proving which wrapper layer is genuinely redundant, under which specific conditions**.
