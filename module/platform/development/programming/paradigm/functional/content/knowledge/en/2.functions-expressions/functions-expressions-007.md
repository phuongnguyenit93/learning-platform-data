# Identity Functions, Constant Functions, and Their Role in Composition

## Learning Objectives

In **Functional Programming** thinking, functions can be passed into other functions, returned as values, and connected into transformation pipelines. Two very small functions — the **identity function** and the **constant function** — play a special role in those pipelines.

The identity function returns its own argument; the constant function ignores its argument and returns a fixed value. Though their definitions are just a single line, they help us understand **the neutral element of composition**, **transformations independent of input**, **higher-order functions**, `map` operations, and how to reason about programs using algebraic laws.

After this lesson, learners will be able to:

- Write and read `identity` and `constant` accurately in lambda form, TypeScript, and mathematical notation.
- Distinguish a **constant function** from a **constant value**, and recognize two function types with different signatures.
- Explain and apply `f ∘ id = f`, `id ∘ f = f`, `K_a ∘ g = K_a`, and `f ∘ K_a = K_{f(a)}` within matching type domains.
- Use `identity` and `constant` when passing callbacks, building pipelines, verifying `map` laws, and representing data branches.
- Understand how purity, immutable values, reference identity, evaluation context, and side effects affect applying these equations.
- Read the notation `I = λx.x` and `K = λa.λb.a` in lambda calculus, and solve basic composition and property-testing exercises.

## 1. Starting from Functions as Values

A function is commonly described as a mapping from an input domain `A` to an output domain `B`:

```text
f : A → B
```

Given `f: A → B` and `g: B → C`, we can **compose** them into a function `g ∘ f: A → C`, meaning apply `f` first and then apply `g`:

```text
(g ∘ f)(x) = g(f(x))
```

Example:

```ts
const trim = (text: string): string => text.trim();
const length = (text: string): number => text.length;

const cleanedLength = (text: string): number =>
  length(trim(text));

cleanedLength("  chào  "); // 4
```

In a larger program, a pipeline can have many steps:

```text
A --f--> B --g--> C --h--> D
```

When adding, removing, or regrouping steps, we need to know which transformations **leave values unchanged** and which transformations **do not care about the input**. This is where `identity` and `constant` come in.

> In this lesson, equations are explained first under the **pure function** model, with clear domains/codomains and comparison by **observable result**. Details about JavaScript state, exceptions, or function references will be analyzed separately.

## 2. The Identity Function: Returning the Argument Itself

The identity function, written `id` or `I`, is defined by:

```text
id_A : A → A

id_A(x) = x
```

The subscript `A` reminds us that we are speaking of an **identity function on type A**: input and output share the same type, and the value is unchanged.

In lambda calculus:

```text
I = λx.x

I a = (λx.x) a →β a
```

In TypeScript:

```ts
function identity<T>(value: T): T {
  return value;
}

// Arrow function form:
const id = <T>(value: T): T => value;

identity(10);                  // 10
identity("hàm");               // "hàm"
identity({ active: true });    // the passed-in object
```

The generic function `<T>` states that for any type `T`, `identity` takes a `T` and returns that `T` value. We do not have to write `identityNumber`, `identityString`, or `identityUser` for every type.

### 2.1. Not Modifying a Value Does Not Mean Making a Copy

```ts
const person = { name: "An" };
const same = identity(person);

person === same; // true: same object
```

`identity` returns the **exact same reference** it received. It does not clone objects, call `structuredClone`, make a deep copy, or make data immutable.

By contrast:

```ts
const copied = { ...person };

person === copied; // false: a new object
person.name === copied.name; // true
```

Shallow copying may preserve content yet **is not the identity function with respect to reference identity**. In immutable value models, structures are sometimes compared by content; in that case, copying may be value-equivalent yet still differ from `id` under certain runtime observations.

### 2.2. Identity Differs from "Functions That Almost Do Nothing"

Compare:

```ts
const idNumber = (n: number): number => n;
const round = (n: number): number => Math.round(n);
const absolute = (n: number): number => Math.abs(n);

idNumber(-2.5); // -2.5
round(-2.5);    // -2
absolute(-2.5); // 2.5
```

There are many inputs where `round(n) === n` or `absolute(n) === n`. Yet those two functions **are not identity over the entire numeric domain**, because inputs exist that change the result.

A function is identity **on the stated domain** only if every element of that domain is preserved according to the model's equivalence criterion.

## 3. The Constant Function: Ignoring the Argument

For a fixed value `a: A`, the constant function `K_a` takes any argument in domain `B` and always returns `a`:

```text
K_a : B → A

K_a(x) = a      for all x in B
```

Note: the output does not depend on `x`. The function still **takes an argument**; the argument simply plays no part in determining the result.

In lambda calculus, the `K` combinator has the form:

```text
K = λa.λb.a

K x y
= ((λa.λb.a) x) y
→β (λb.x) y
→β x
```

`K` takes **the value to keep** first, then takes **the argument to ignore**. It is a two-parameter *curried* function.

In TypeScript:

```ts
const constant = <A>(value: A) =>
  <B>(_ignored: B): A => value;

const alwaysReady = constant("ready");

alwaysReady(1);             // "ready"
alwaysReady("any");         // "ready"
alwaysReady({ id: 123 });   // "ready"

const alwaysZero = constant(0);
alwaysZero(true);           // 0
```

The `_ignored` naming convention signals to readers that the parameter is accepted yet unused. That is a signal of intent, not a special JavaScript feature.

### 3.1. Constant Functions and Constant Values Differ

```ts
const status = "ready";               // A string value.
const getStatus = () => "ready";       // A zero-argument function.
const alwaysStatus = (_: number) => "ready"; // A one-argument function.
```

These three entities serve different roles:

| Expression | Conceptual Type | Meaning |
| --- | --- | --- |
| `"ready"` | `String` | A concrete value |
| `() => "ready"` | `Unit → String` | A function needing no useful input data |
| `(_: number) => "ready"` | `Number → String` | A function accepting a number without using it |
| `constant("ready")` | `B → String` | A constant function created by a higher-order function |

The notation `Unit` denotes a type with a single value (or a way to represent "no useful argument"); it is **not completely identical** to TypeScript's `void` in all cases.

In many APIs taking a single-argument callback, we need **a function** returning a constant rather than a standalone constant value.

### 3.2. Is a Constant Function Truly Immutable?

```ts
const settings = { mode: "basic" };
const alwaysSettings = constant(settings);

alwaysSettings(1) === alwaysSettings(2); // true

settings.mode = "advanced";

alwaysSettings(3).mode; // "advanced"
```

The function still returns the **same `settings` reference**, yet the object's contents can be mutated externally. Hence, when we say "constant," we mean **the call's argument does not affect the return value**; if the captured value is a mutable object or the function has side effects, do not conclude the whole system has immutable semantics.

If immutability is required, apply an explicit immutability policy (encapsulation, immutable structures, copying when appropriate, or reference ownership control).

## 4. Function Composition: Where Identity Becomes the Neutral Element

Recall the definition:

```text
(g ∘ f)(x) = g(f(x))
```

For `f: A → B`, we have **two identity laws**:

```text
id_B ∘ f = f          -- Left identity

f ∘ id_A = f          -- Right identity
```

The first equation holds because:

```text
(id_B ∘ f)(x)
= id_B(f(x))
= f(x)
```

The second equation holds because:

```text
(f ∘ id_A)(x)
= f(id_A(x))
= f(x)
```

Both sides produce the same result for every `x: A`. We say `id` is the **neutral (identity) element of function composition**.

### 4.1. Illustration in TypeScript

```ts
const compose = <A, B, C>(
  outer: (b: B) => C,
  inner: (a: A) => B,
) => (a: A): C => outer(inner(a));

const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

const leftIdentity = compose(identity, plusOne);
const rightIdentity = compose(plusOne, identity);

leftIdentity(5);   // 6
rightIdentity(5);  // 6
plusOne(5);        // 6

const composed = compose(square, plusOne);
composed(5);       // square(plusOne(5)) = 36
```

The functions `compose(identity, plusOne)` and `plusOne` are **equivalent in output** for numeric inputs, yet they do not necessarily share the **same function reference**:

```ts
compose(identity, plusOne) === plusOne; // false: creates a new wrapper
```

Therefore, "equality" in composition laws does not mean JavaScript's `===`. If a system observes function identity, function names, stack traces, or properties attached to function objects, additional semantics must be considered.

### 4.2. Diagram of Two Equivalent Paths

```mermaid
flowchart LR
    A["A"] -->|"f"| B["B"]
    A -->|"id_A"| A2["A"]
    A2 -->|"f"| B
    B -->|"id_B"| B2["B"]
```

The direct path `A → B` via `f`, the path prepending `id_A`, and the path appending `id_B` all yield the same result under pure function semantics.

## 5. Constant Functions in Composition: Absorption and Constant Transformation

Let `K_a` be the function that always returns `a`. When composing, distinguish **putting the constant function on the outside** from **putting the constant function on the inside**.

### 5.1. Constant Function on the Outside

Given `g: C → B` and `K_a: B → A`, we have:

```text
K_a ∘ g : C → A

(K_a ∘ g)(x)
= K_a(g(x))
= a
```

Thus:

```text
K_a ∘ g = K_a    (on a matching domain C)
```

No matter how `g` transforms the value, the final result remains `a`. In function algebra, an appropriately typed constant function on the **left of composition** acts as an absorbing element with respect to the result.

```ts
const allNumbersToText = compose(
  constant("ignored"),
  (n: number) => n * n,
);

allNumbersToText(2);   // "ignored"
allNumbersToText(999); // "ignored"
```

**Caution:** In eager JavaScript, `n => n * n` is still called before `constant("ignored")` receives the result. Hence, "absorption" here is **absorption of the output value**, and does not automatically eliminate the computation or side effects of `g`.

### 5.2. Constant Function on the Inside

Given `K_a: C → A` and `f: A → B`, we have:

```text
f ∘ K_a : C → B

(f ∘ K_a)(x)
= f(K_a(x))
= f(a)
```

Because `f(a)` does not depend on `x`, we obtain:

```text
f ∘ K_a = K_{f(a)}
```

This is still **a constant function**, yet its constant value is `f(a)` rather than necessarily `a`.

```ts
const toLabel = (n: number): string => "Code " + n;
const alwaysSeven = constant(7);

const alwaysLabel = compose(toLabel, alwaysSeven);

alwaysLabel("input A"); // "Code 7"
alwaysLabel("input B"); // "Code 7"
```

### 5.3. The Two Composition Orders Are Not the Same

```text
K_a ∘ f      = K_a

f ∘ K_a      = K_{f(a)}
```

They coincide in meaning only in special cases, such as `f(a) = a` with matching types. **Composition is not commutative in general**: `f ∘ g` usually differs from `g ∘ f`.

For example, take `f(x) = x + 1` and `a = 3`:

```text
(K_3 ∘ f)(10) = K_3(11) = 3

(f ∘ K_3)(10) = f(3) = 4
```

This is a simple counterexample against swapping two steps merely because both are functions.

### 5.4. Quick Comparison Table

| Expression | Output on `x` | Property |
| --- | --- | --- |
| `id(x)` | `x` | Preserves the input |
| `(f ∘ id)(x)` | `f(x)` | Inner identity leaves `f` unchanged |
| `(id ∘ f)(x)` | `f(x)` | Outer identity leaves `f` unchanged |
| `(K_a ∘ f)(x)` | `a` | Ignores the result of `f` |
| `(f ∘ K_a)(x)` | `f(a)` | Always applies `f` to the fixed value `a` |

Equations must **type-check**. You cannot arbitrarily compose a function expecting a string with a function returning an incompatible object and draw conclusions from the mathematical formulas.

## 6. Identity and Constant from the Perspective of Lambda Calculus

In pure lambda calculus, two expressions are especially well-known:

```text
I = λx.x              -- Identity combinator
K = λa.λb.a           -- Constant combinator
```

A **combinator** in this usage is a **closed** lambda expression, meaning it has no free variables.

### 6.1. I Is the Computation That Leaves Its Argument Unchanged

```text
I z
= (λx.x) z
→β z
```

**Beta reduction** `(λx.M) N →β M[x := N]` describes function application by substituting the argument into the function body, while avoiding accidental capture of free variables.

### 6.2. K Is the Computation That Picks the First Argument

```text
K a b
= ((λx.λy.x) a) b
→β (λy.a) b
→β a
```

The two arguments are supplied in **order**. `K` takes the first argument and returns it regardless of the second argument.

Placing them side by side:

```text
I a       →β a
K a b     →β a
K a       →β λb.a
```

After receiving `a`, `K a` is **the constant function returning `a`**. This explains why the `constant(value)` helper in TypeScript returns a function.

### 6.3. Free Variables and Shorthand Notation

```text
λx.x          -- Closed expression: x is bound by λx.
λx.a          -- If a is not bound externally, a is free.
λa.λx.a       -- Closed expression: both a and x are bound.
```

`K_a = λx.a` is often used as **shorthand notation in a context where a fixed value `a` is already present**. Standalone `λx.a` has free variable `a`; the combinator `K = λa.λx.a` is the closed expression.

### 6.4. Relationship to Data Selection

`K` can be viewed as the function that **selects the first element** of two parameters. The function selecting the second element can be defined as:

```text
K₂ = λa.λb.b
```

In TypeScript:

```ts
const first = <A>(a: A) => <B>(_b: B): A => a;
const second = <A>(_a: A) => <B>(b: B): B => b;

first("left")(99);  // "left"
second("left")(99); // 99
```

Small functions like these form a foundation for describing selection, *projection* from data pairs, and more complex combinators. They do not replace designing meaningful data types in real applications.

## 7. When Identity Serves as a Default Callback

A higher-order function can accept an **optional transformation**. If the caller does not pass a transformation, `identity` is a natural choice: keep the input as is.

```ts
function transformOrKeep<A>(
  input: A,
  transform: (value: A) => A = identity,
): A {
  return transform(input);
}

transformOrKeep(5);                        // 5
transformOrKeep(5, (n) => n + 2);         // 7
transformOrKeep(" an ", (s) => s.trim()); // "an"
```

The contract here is an **endomorphism**: the transforming function has type `A → A`. If the callback needs to map `A → B` where `B` differs from `A`, you cannot arbitrarily use identity as a default while keeping the same result signature.

### 7.1. Pipelines with Optional Steps

```ts
type TextTransform = (text: string) => string;

function buildFormatter(
  normalize: TextTransform = identity,
  decorate: TextTransform = identity,
): TextTransform {
  return (text) => decorate(normalize(text));
}

const basic = buildFormatter();
basic(" An "); // " An "

const tidy = buildFormatter((s) => s.trim());
tidy(" An ");  // "An"

const titled = buildFormatter(
  (s) => s.trim(),
  (s) => "[" + s + "]",
);
titled(" An "); // "[An]"
```

Because the default steps are identity, **no conditional branches are needed** inside the pipeline body. Skipping a step is represented by a neutral function under composition.

### 7.2. Do Not Use Identity to Hide Errors

If a step is required to decode invalid data or verify permissions, setting identity as the default can **accidentally bypass business safeguards**. Only use identity when "no transformation" is a **valid option under the contract**.

For example, skipping a formatting step to display raw text may be acceptable in an internal tool, whereas skipping digital signature verification is never a harmless fallback.

## 8. Constant in Callbacks and Structural Transformations

Constant functions are useful when an interface requires a function, yet your decision **does not depend on the value the callback receives**.

### 8.1. Mapping Every Element to the Same Label

```ts
const ids = [101, 102, 103];

const statuses = ids.map(constant("pending"));
// ["pending", "pending", "pending"]
```

Here, `map` **still traverses the elements** and produces a list of the same length, merely replacing each value with `"pending"`. Do not confuse this operation with `filter` or `reduce`:

```ts
ids.filter(() => true);         // [101, 102, 103]
ids.map(constant(0));           // [0, 0, 0]
ids.reduce((sum) => sum + 1, 0); // 3
```

Constant functions can be used as callbacks to `map`, `filter`, or other APIs, yet **the contextual meaning depends on the enclosing operation**. `map(constant(0))` preserves element count under the ordinary list model; `filter(constant(true))` keeps all elements.

### 8.2. Identity and Constant When Mapping Over Option

Consider `Option<A>` consisting of `some(value)` and `none`:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  input: Option<A>,
  f: (a: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(f(input.value))
    : none;
}
```

Example:

```ts
const present: Option<number> = some(42);
const absent: Option<number> = none;

mapOption(present, identity);          // some(42)
mapOption(absent, identity);           // none

mapOption(present, constant("ready")); // some("ready")
mapOption(absent, constant("ready"));  // none
```

**Key point:** passing a constant function to `mapOption` **does not turn `none` into `some("ready")`**. `map` preserves the context's meaning: it runs the callback only when a value is present. If business logic wants to supply a default value when data is absent, another operation such as `Option`'s `getOrElse` or `fold` is required.

### 8.3. Identity and the Functor Laws

The Functor **identity** law:

```text
map(id, fa) ≈ fa
```

The **composition** law:

```text
map(g, map(f, fa)) ≈ map(g ∘ f, fa)
```

These two laws state that a valid context's `map` must be compatible with identity and composition. They allow rewriting pipelines on a sound basis when callbacks are pure and equivalence is well defined.

Do not assume backward that every function named `map` automatically obeys these laws: an implementation that arbitrarily reverses a list after mapping violates the identity law with respect to element order.

## 9. Using Constant to Represent Branches Without Losing Data Meaning

A frequent task is **classifying inputs**. When multiple distinct inputs need the same result, a constant function expresses ignoring the value:

```ts
type Role = "guest" | "member" | "admin";
type Access = "none" | "read" | "all";

const guestAccess = constant<Access>("none");
const memberAccess = constant<Access>("read");

const accessForRole = (role: Role): Access => {
  if (role === "guest") return guestAccess(role);
  if (role === "member") return memberAccess(role);
  return "all";
};

accessForRole("guest"); // "none"
accessForRole("admin"); // "all"
```

In small examples, writing `return "none"` directly may be **simpler**. Constant functions shine most when a callback must be passed into a general structure: routers, parser combinators, pipelines, `map`, or rule configurations.

### 9.1. Branches Instead of Dummy Callbacks

Example of a strategy-selection interface:

```ts
type Decision<A> = (input: A) => boolean;

function choose<A, B>(
  predicate: Decision<A>,
  whenTrue: (input: A) => B,
  whenFalse: (input: A) => B,
): (input: A) => B {
  return (input) =>
    predicate(input) ? whenTrue(input) : whenFalse(input);
}

const labelAmount = choose<number, string>(
  (amount) => amount >= 100_000,
  constant("large order"),
  constant("standard order"),
);

labelAmount(120_000); // "large order"
labelAmount(30_000);  // "standard order"
```

`choose` is a higher-order function that selects a strategy based on input. Both branches here are **constant functions**, so the final decision depends solely on the predicate, without needing to inspect the amount again in each branch.

If a branch actually needs `amount` to compute its result, pass a function that uses the input instead of forcing `constant`.

### 9.2. Do Not Turn Constant Functions into a Way to Hide Dependencies

A constant function is only reliable when the wrapped value has clear semantics. For example:

```ts
let currentStatus = "pending";

const readCurrentStatus = (_: number): string => currentStatus;

readCurrentStatus(1);   // "pending"
currentStatus = "done";
readCurrentStatus(1);   // "done"
```

This function **ignores its argument**, yet is no longer a mathematical constant function in an environment with mutable state: its result depends on `currentStatus`. Do not equate "callback that ignores its parameter" with "pure constant function."

## 10. Types for Composition: Conditions for the Laws to Hold

One benefit of studying `identity` and `constant` is being able to **quickly check type correctness** of function expressions.

Given:

```text
f : A → B
g : B → C
id_A : A → A
id_B : B → B
id_C : C → C
```

The following expressions type-check:

```text
g ∘ f       : A → C
f ∘ id_A    : A → B
id_B ∘ f    : A → B
id_C ∘ g ∘ f : A → C
```

However, `id_A ∘ f` only makes sense when **the output of `f`** has a type compatible with `A`. For `f: A → B`, if `A` and `B` differ, `id_B` must be used on the outside.

### 10.1. Constant Function Types Must Pick the Right Domain

```text
a : A
K_a^B : B → A

f : C → B
K_a^B ∘ f : C → A

g : A → D
g ∘ K_a^B : B → D
```

The `B` in `K_a^B` indicates the type of the **ignored** argument. Languages with generics like TypeScript can build a constant function usable across many argument types, yet in any concrete composition, input and output types must still align.

### 10.2. Equivalence by Output vs. Across All Observations

In pure function theory, two functions are typically considered **extensionally equivalent** if they return the same result on every valid input.

In JavaScript, users can also observe:

- Whether two function objects share the same reference.
- Which callbacks were called, how many times, and in what order.
- Whether logs, network calls, exceptions, or state mutations occurred.
- Execution time, allocation counts, and runtime error details.

Therefore, laws about `id` and `K` should be understood within the **chosen semantic model**, not as a promise that every substitution preserves all runtime behaviors in effectful programs.

## 11. Purity and Evaluation Strategy: Where Transformations Can Mislead

### 11.1. Constant Functions Do Not Automatically Make Arguments Lazy

Consider:

```ts
const alwaysOk = constant("ok");

const fail = (): number => {
  throw new Error("Argument evaluated");
};

// alwaysOk(fail()); // Throws before entering alwaysOk's body.
```

JavaScript evaluates argument expressions **before calling** a normal function. Even though `alwaysOk` does not use the argument, `fail()` still executes first and throws an error.

If you genuinely need to **defer a computation**, change the interface:

```ts
const ignoreThunk = <A, B>(
  value: A,
  _deferred: () => B,
): A => value;

ignoreThunk("ok", () => fail()); // "ok": fail is not called
```

The thunk `() => B` is merely a **description of an unrun computation**; whether it gets evaluated depends on the consumer function. A thunk does not automatically memoize and does not turn internal side effects into pure computations.

### 11.2. Constant Absorption Law and Effects

Regarding results, `K_a ∘ f = K_a`. Yet suppose `f` logs:

```ts
const logs: string[] = [];

const noisy = (n: number): number => {
  logs.push("received " + n);
  return n * 2;
};

const withNoisy = compose(constant("ok"), noisy);

withNoisy(3);         // "ok"
logs;                 // ["received 3"]

const withoutNoisy = constant("ok");
withoutNoisy(3);      // "ok"
// No log added.
```

Both functions return the **same value**, yet they are not equivalent if logging is an important observation. The same holds for callbacks that throw exceptions or fail to terminate.

Therefore, when using a law to drop a step from a pipeline, confirm that the dropped step is **pure and terminating on the domain under consideration**, or that the system contract allows omitting the associated effects.

### 11.3. Identity Does Not Fix Hidden Parameters or Mutation

```ts
const state = { count: 0 };

const mutate = (s: typeof state): typeof state => {
  s.count += 1;
  return s;
};

const composed = compose(identity, mutate);

composed(state);
state.count; // 1: identity does not stop mutate from mutating the object.
```

`identity` adds no side effects, yet it does not "wash away" the side effects of `mutate` either. For easier reasoning, prefer **immutable transformations**:

```ts
type Counter = Readonly<{ count: number }>;

const nextCounter = (s: Counter): Counter =>
  ({ count: s.count + 1 });

const original: Counter = { count: 0 };
const updated = nextCounter(original);

original.count; // 0
updated.count;  // 1
```

## 12. Checking Laws with Examples and Tests

Small laws can be used to test the helpers `compose`, `identity`, and `constant`. In this example, we check **output values of pure functions**.

```ts
import assert from "node:assert/strict";

const samples = [-5, -1, 0, 2, 7];

const increment = (n: number): number => n + 1;
const double = (n: number): number => n * 2;

for (const x of samples) {
  // Two identity laws.
  assert.equal(compose(identity, increment)(x), increment(x));
  assert.equal(compose(increment, identity)(x), increment(x));

  // Constant on the outside: result is always 99.
  assert.equal(
    compose(constant(99), increment)(x),
    99,
  );

  // Constant on the inside: result is always increment(3) = 4.
  assert.equal(
    compose(increment, constant(3))(x),
    4,
  );

  // Standard composition.
  assert.equal(
    compose(double, increment)(x),
    double(increment(x)),
  );
}
```

The tests above show the laws hold on the **selected sample set**, not a proof for all values/functions. A general way to reason is to use definitions and substitute into equations:

```text
(id ∘ f)(x)     = id(f(x)) = f(x)
(f ∘ id)(x)     = f(id(x)) = f(x)

(K_a ∘ f)(x)    = K_a(f(x)) = a
(f ∘ K_a)(x)    = f(K_a(x)) = f(a)
```

Because these transformations hold by definition for all `x` in the valid domain, the equations are established in the pure function model.

### 12.1. Counterexample to a Wrong "Identity" Definition

```ts
const almostIdentity = (n: number): number =>
  Math.max(0, n);

almostIdentity(2);  // 2
almostIdentity(-2); // 0
```

If you only test non-negative numbers, it is easy to mistake it for `id`. Yet across the entire `number` domain, `almostIdentity` does not preserve negative numbers. Thus, you must **define the domain and preserved properties**, then test boundary cases and counterexamples.

### 12.2. Watch Out for Special JavaScript Values

`NaN`, `-0`, `undefined`, objects with getters, or Proxies can make `===` comparisons and runtime observations behave differently from mathematical equality. For example:

```ts
NaN === NaN;     // false
Object.is(NaN, NaN); // true

0 === -0;        // true
Object.is(0, -0); // false
```

`identity` still returns the exact value passed in; only the **measure of "equality"** in tests needs to match the data type and API requirements.

## 13. Common Misconceptions

1. **"Identity always creates a copy with the same content."** False. `identity(x)` returns `x` itself, including objects and references.
2. **"A constant function is a constant string or number."** False. `K_a` is a **function** that takes an argument and always returns `a`; the value `a` is just data.
3. **"A function with no parameters is definitely pure."** False. It can read global variables, time, random numbers, or perform I/O.
4. **"`f ∘ id` and `id ∘ f` always have the same function object as `f`."** False in JavaScript if `compose` creates a new wrapper; the laws describe function semantics.
5. **"`K_a ∘ f` can skip calling `f` in every program."** Not true if `f` has effects, throws errors, or fails to terminate.
6. **"`f ∘ K_a = K_a`."** False in general. The result is `K_{f(a)}` when types match.
7. **"Function composition can reorder functions arbitrarily."** False. Composition is generally associative yet **not commutative**.
8. **"`map(constant(v))` turns an empty context into one containing `v`."** False. `map` must preserve context semantics per its laws; on `Option.none`, the result remains `none`.
9. **"Using identity as a default callback is always safe."** False if the step must enforce validation or business safeguards.
10. **"Constant functions make all inputs lazy."** False. JavaScript evaluates function arguments before calling, unless you actively pass a thunk or use an appropriate deferral mechanism.
11. **"The additive identity and the identity function are the same value."** Incorrect. `0` is the identity element of numeric addition, whereas `id` is the identity function of function composition.
12. **"Two functions producing the same results on a few runs are equivalent."** Insufficient. You must consider the entire input domain and relevant observations per the contract.

## 14. Practice Exercises

**Exercise 1 — Definitions.** Write `identity` and the `constant` builder using TypeScript generics. State the types of `identity("hi")` and `constant(10)("ignore")`.

**Exercise 2 — Simplify by laws.** Suppose `f: A → B` and `g: B → C` are pure functions. Simplify:

```text
a) id_B ∘ f ∘ id_A
b) id_C ∘ g ∘ f
c) K_0 ∘ f
d) g ∘ K_b        with b : B
```

Remember to check types for each expression.

**Exercise 3 — Order difference.** Given `f(n) = n * 2` and `K_3(n) = 3`, compute `(K_3 ∘ f)(10)` and `(f ∘ K_3)(10)`. Why do the two results differ?

**Exercise 4 — Lambda calculus.** Perform beta reduction:

```text
a) (λx.x) 42

b) ((λa.λb.a) "left") "right"

c) (λf.λx.f x) (λy.y)
```

**Exercise 5 — Map and context.** Given `mapOption`, `some(7)`, and `none` as in section 8, predict the results when `mapOption` receives `identity` or `constant("x")`. Explain why `none` does not become `some("x")`.

**Exercise 6 — Pure or not?** Consider the functions:

```ts
const a = (x: number) => x;
const b = (_: number) => Math.random();
const c = (_: number) => "ok";

let count = 0;
const d = (_: number) => ++count;
```

Which function is identity and which is constant under the pure model? Which have implicit inputs or side effects?

**Exercise 7 — Callback design.** Build a `choose<A,B>` function taking a predicate and two callbacks. Use `constant` to classify a number as `"even"` or `"odd"`, without writing two manual functions.

**Exercise 8 — Observable behavior.** Given `noisy` that logs and returns `n * 2`, why do `compose(constant("ok"), noisy)` and `constant("ok")` return the same string yet cannot be freely substituted when logging is a business requirement?

**Exercise 9 — Identity and clone.** With `const x = { id: 1 }`, compare `identity(x) === x` with `({ ...x }) === x`. State a situation where replacing a clone with `identity` changes behavior.

**Exercise 10 — Function types.** Given `parse: string → number` and `format: number → string`, state the type of `format ∘ parse`. Which identity can be placed before `parse` and which after `format` while keeping the meaning of the whole expression unchanged?

### Answer Hints

- **Exercise 1:** `const identity = <T>(x:T):T => x`; `const constant = <A>(a:A) => <B>(_b:B):A => a`. The two results are `string` with value `"hi"` and `number` with value `10`, respectively.
- **Exercise 2:** a) `f`; b) `g ∘ f`; c) `K_0` with its domain specialized to match types; d) `K_{g(b)}`.
- **Exercise 3:** `K_3(f(10)) = 3` and `f(K_3(10)) = 6`. Composition is not commutative.
- **Exercise 4:** a) `42`; b) `"left"`; c) `λx.(λy.y) x →β λx.x` (same meaning as identity).
- **Exercise 5:** `some(7)`, `none`, `some("x")`, `none` respectively. `mapOption` does not invoke the callback in the `none` branch.
- **Exercise 6:** `a` is identity; `c` is pure constant; `b` is not constant in the fixed-result sense because it reads an RNG; `d` increments external state and is therefore impure.
- **Exercise 7:** Use `choose((n:number)=>n%2===0, constant("even"), constant("odd"))`.
- **Exercise 8:** The version with `noisy` still logs; if logs are observed, the two programs are not behaviorally equivalent.
- **Exercise 9:** `identity(x) === x` is `true`, whereas `({ ...x }) === x` is `false`. If callers rely on reference equality to detect changes or later mutate the object, the two approaches can behave differently.
- **Exercise 10:** `format ∘ parse : string → string`; `id_string` can be added before `parse` or after `format` without changing the result in the pure function model.

## Conclusion

The **identity function** `id(x) = x` is the neutral element of composition: placing it before or after a pure function does not change its meaning. The **constant function** `K_a(x) = a` is a transformation that ignores its argument; under composition, `K_a ∘ f` always returns `a`, while `f ∘ K_a` always returns `f(a)`. These two short functions illuminate the nature of higher-order functions, currying, default callbacks, and applying algebraic laws in pipelines.

When bringing them into real software, distinguish **equivalence of results** from **identical references or identical side effects**, and never use `identity` to omit mandatory validation steps. Reasoning from these fundamental functions builds a solid foundation for deeper concepts such as Functor, Monad, pure transformation composition, and designing programs that are easy to reason about.
