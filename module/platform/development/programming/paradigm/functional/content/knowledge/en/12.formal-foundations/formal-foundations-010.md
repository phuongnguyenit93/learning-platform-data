# Connecting Lambda Calculus to Typed Lambdas in Practical Languages

**Lambda calculus** describes computation using three constructs: **variables**, **function definitions**, and **function application**. When we add **data types** to variables and expressions, we gain a basis for checking whether a function is applied to an appropriate input, and what type the application's result has. This idea lives inside lambda syntax, anonymous functions, closures, higher-order functions, and the type systems of many modern programming languages.

This lesson belongs to the **Formal Foundations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is **connecting the formal model to real-world code**, within the mindset of functional programming: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, handling side effects, Functor/Monad, and software design trade-offs. The main examples use TypeScript; Kotlin and Haskell appear to contrast a few syntactic and semantic differences.

After this lesson, learners will be able to:

- Read a type-annotated lambda expression and translate its meaning into a typed function in a practical language.
- Use three basic typing rules to infer types of applications and higher-order functions.
- Distinguish **untyped lambda systems**, **simply typed lambda calculus**, **type inference**, and **generics/polymorphism**.
- Explain why mathematical expression substitution rules require caution when applied to code with state, I/O, exceptions, or eager evaluation.
- Build a typed functional pipeline, manage error cases using explicit result types, and recognize the limits of type guarantees in running programs.

## 1. Bridging Lambda Expressions and Programming Language Functions

In untyped lambda calculus, an expression takes the form:

```text
M ::= x           -- variable
    | λx. M       -- function definition with parameter x, body M
    | M N         -- apply expression M to argument N
```

Simply typed lambda calculus (abbreviated **STLC**) attaches a type to the parameter of an abstraction:

```text
λx:A. M
```

Read as: “A function taking a value `x` of type `A`, then evaluating expression `M`”. If `M` has type `B` in an environment knowing `x:A`, the entire function has type **`A → B`**.

These three concepts have very close representations in TypeScript:

| Lambda calculus | TypeScript syntax | Meaning |
| --- | --- | --- |
| `x` | `x` | Access a variable within valid scope. |
| `λx:A. M` | `(x: A): B => M` | Create a function taking `A`, returning `B`; the return type can often be inferred. |
| `M N` | `m(n)` | Call function `m` with argument `n`. |
| `λx:A. λy:B. M` | `(x: A) => (y: B) => M` | Function taking `x`, then returning a function taking `y`. |
| `λf:(A→B). λx:A. f x` | `(f: (x: A) => B) => (x: A) => f(x)` | A function taking another function as an argument. |

Simple example:

```ts
const increment = (x: number): number => x + 1;

const result = increment(5);
// result === 6
```

We can read it similarly to the formal expression:

```text
(λx:Number. x + 1) 5
→β 5 + 1
→ 6
```

Here `Number`, constant `5`, and addition `+` are **illustrative extensions**. Minimal STLC only needs assumed base types, function types, and application rules; it does not inherently contain all of JavaScript's arithmetic.

**Key point:** arrow syntax `=>` evokes lambda abstraction, yet **JavaScript functions carry additional runtime semantics** such as mutable state, exceptions, objects, `this`, asynchrony, and I/O. One cannot completely equate a JavaScript arrow function with a pure lambda expression.

## 2. What Does a Function Type `A → B` Describe?

If a function has type `A → B`, we understand it as designed to accept an input of type `A` and return a value of type `B`, subject to the operational rules and assumptions of the language.

Example in TypeScript:

```ts
type Predicate<T> = (value: T) => boolean;

type TextLength = (text: string) => number;

const isLong: Predicate<string> = text => text.length > 10;
const length: TextLength = text => text.length;
```

Function types allow us to deduce valid applications:

```ts
length("lambda");  // 6
// length(123);   // Type error: 123 is not a string.
```

A function returning a function also has a function type as its output:

```ts
const add = (a: number) =>
  (b: number): number => a + b;

const addFive = add(5);  // addFive: (b: number) => number
addFive(7);              // 12
```

The corresponding type is:

```text
add : Number → (Number → Number)
```

By convention, the type arrow **associates to the right**:

```text
A → B → C  ≡  A → (B → C)
```

Therefore, `A → B → C` is a function taking `A` and returning a **function from `B` to `C`**. It does not mean `((A → B) → C)` and is not identical to a function taking a tuple `(A, B)`.

```ts
const curried = (a: number) => (b: number) => a + b;
const tupled = ([a, b]: readonly [number, number]) => a + b;
const multiArg = (a: number, b: number) => a + b;

curried(2)(3);    // 5
tupled([2, 3]);   // 5
multiArg(2, 3);   // 5
```

These functions all compute addition yet have **different interface types and calling styles**. Currying is especially useful when fixing part of the parameters and passing the resulting function into `map`, `filter`, or `compose`.

## 3. Three Core Type-Inference Rules

STLC uses a **typing context** denoted `Γ` (*Gamma*), holding type information for variables currently in scope. The judgment:

\[
\Gamma \vdash M : A
\]

reads: “In typing context `Γ`, expression `M` has type `A`”.

### Variable Rule (T-Var)

If the context records that `x` has type `A`, we can use `x` as an expression of type `A`:

\[
\frac{x:A \in \Gamma}{\Gamma \vdash x : A}
\]

### Abstraction Rule (T-Abs)

If assuming `x:A` checks out body `M` as having type `B`, then the function taking `x` has type `A → B`:

\[
\frac{\Gamma,x:A \vdash M:B}
     {\Gamma \vdash (\lambda x:A.M):A\to B}
\]

### Application Rule (T-App)

If `M` is a function from `A` to `B` and argument `N` has type `A`, then `M N` has type `B`:

\[
\frac{\Gamma \vdash M:A\to B \qquad \Gamma \vdash N:A}
     {\Gamma \vdash M\,N:B}
\]

Three rules suffice to read the core of typed lambda examples. Practical languages also include numbers, strings, tuples, records, unions, generics, type casts, exceptions, and other rules.

### Step-by-Step Typing: Identity Function

Consider the expression:

\[
id_A=\lambda x:A.x
\]

1. Assume parameter `x` has type `A`.
2. By T-Var, in this context expression `x` has type `A`.
3. By T-Abs, `λx:A.x` has type **`A → A`**.

Given `v:A`, T-App yields:

```text
(λx:A. x) v : A
```

### Step-by-Step Typing: Function Taking a Function

Consider:

```text
λf:(A → B). λx:A. f x
```

- In a context containing `f : A → B` and `x : A`, application `f x` has type `B`.
- Thus `λx:A. f x` has type `A → B`.
- Hence the entire expression has type **`(A → B) → (A → B)`**.

This is the formal intuition behind a higher-order function:

```ts
const applyWith = <A, B>(f: (value: A) => B) =>
  (value: A): B => f(value);

const toLabel = applyWith((value: number) => `#${value}`);
toLabel(12); // "#12"
```

Note: symbols `A`, `B` in the formal example can be viewed as **chosen fixed types**. Allowing a single definition to be shared across **all types `A`, `B`** is the topic of polymorphism, clarified in the next section.

## 4. How Untyped, Typed, Type Inference, and Generics Differ

### Untyped Lambda Calculus

In untyped lambda calculus, no typing constraint forbids writing a self-application expression:

```text
λx. x x
```

We can place it inside a self-looping expression such as:

```text
Ω = (λx. x x) (λx. x x)
```

β-reduction of `Ω` produces `Ω` again; this is the familiar example of a non-terminating computation.

### Simply Typed Lambda Calculus

STLC restricts application. For `x x` to be typed, `x` would have to simultaneously have a function's input type and a function type accepting that exact type. In standard finite simple type systems, this requirement leads to a type equation like `A = A → B`, which has no solution as a finite simple type. Therefore, **`λx. x x` cannot be typed in pure STLC**.

In pure STLC without general recursion, every well-typed expression is **strongly normalizing**: every β-reduction sequence terminates. That is a notable guarantee of **this specific formal system**, not a guarantee for every language with lambda syntax.

### Type Inference Does Not Mean Untyped

Programmers often omit type annotations when the compiler can infer them:

```ts
const twice = (n: number) => n * 2;
// TypeScript infers the type (n: number) => number.

const values = [1, 2, 3];
const doubled = values.map(n => n * 2);
// Callback receives n's type via contextual typing.
```

The functions are still type-checked. **Inference** is a method for discovering types, not a mechanism for bypassing type checking.

### Generics/Polymorphism Expand Reusability

An identity function can work across many types:

```ts
const identity = <T,>(value: T): T => value;

const a = identity(42);       // number
const b = identity("lambda"); // string
```

This is a **generic function** in TypeScript. In formal notation akin to **System F** (polymorphic lambda calculus), we can express the idea with a type quantifier:

\[
\forall A.\; A \to A
\]

Do not confuse `∀A. A → A` with **a single fixed `A → A` type** in basic STLC. System F adds abstraction/application **over types**, going beyond basic STLC.

A comparison table:

| Concept | Question | Practical meaning |
| --- | --- | --- |
| Untyped lambda calculus | From what constructs are expressions built and how do they reduce? | Studying computation without relying on a type checker. |
| STLC | What types do functions accept and return? | Explains T-Var, T-Abs, T-App and guarantees of the pure model. |
| Type inference | Can the compiler deduce types without writing all of them? | Reduces redundant annotations while keeping type checking. |
| Generics/polymorphism | Can one function work over many types? | Reusing identity, `map`, `compose` across many types. |
| Runtime validation | Does actual external data match the contract? | Validating JSON, APIs, user input; static type systems do not replace it automatically. |

## 5. Typed Lambdas in TypeScript, Kotlin, and Haskell

The same idea “increment an integer by one” has different syntax.

### TypeScript

```ts
const increment = (x: number): number => x + 1;
```

`number` in JavaScript is a runtime numeric type with values like `NaN` and `Infinity`, not the mathematical set of integers. TypeScript type annotations are erased during compilation to JavaScript and do not automatically add runtime data validation.

### Kotlin

```kotlin
val increment: (Int) -> Int = { x -> x + 1 }
```

The function type `(Int) -> Int` expresses taking `Int` and returning `Int`. Kotlin is strict in standard evaluation and supports lambdas with closures; runtime `Int` overflow behavior must be considered when reasoning about arithmetic.

### Haskell

```haskell
increment :: Int -> Int
increment = \x -> x + 1
```

The `\x -> ...` notation corresponds to a lambda expression. Haskell is known for default **non-strict** evaluation; its type system and evaluation semantics differ substantially from JavaScript/Kotlin. Haskell also has recursion, non-terminating values (*bottom*), and mechanisms for effects, so having a function type **does not mean** every function always returns a finite result.

**Having the same function type does not mean having the same execution behavior.** To compare behavior, one must know each language's arithmetic rules, evaluation strategy, exception handling, effects, and contracts.

## 6. Variable Scope, Closures, and α-Renaming

In lambda calculus, a lambda binds a variable within its body. Example:

```text
λx:A. λy:B. x
```

The function takes `x`, then `y`, then returns `x`. The names `x` and `y` do not matter as long as renaming is **safe**:

```text
λa:A. λb:B. a
```

The two expressions above are **α-equivalent**.

Yet arbitrary renaming can cause a free variable to be captured by another lambda (*variable capture*). With:

```text
(λx. λy. x) y
```

If we mechanically replace `x` with `y`, we obtain `λy. y`, where `y` just got bound improperly. The inner bound variable must be renamed first:

```text
(λx. λy. x) y
≡α (λx. λz. x) y
→β λz. y
```

`y` in the result remains **free**, preserving the original argument's meaning.

### How Real Closures Retain Environments

```ts
const makeAdder = (offset: number) =>
  (value: number): number => value + offset;

const addTen = makeAdder(10);
addTen(5); // 15
```

The returned function uses `offset` from its outer scope. This is a **closure**: a function bundled with access to variable bindings in its lexical environment.

In JavaScript, closures can also observe **mutable variables**:

```ts
let rate = 0.1;
const total = (price: number) => price * (1 + rate);

total(100); // 110
rate = 0.2;
total(100); // 120
```

The same argument `100` gives different results because the environment mutated. This function is **impure** in the sense of not depending solely on explicit inputs. Pure lambda calculus has no variable assignment like `rate = 0.2`; when moving to real languages, environments and effects must also be considered.

A design with a clearer contract:

```ts
const calculateTotal = (
  price: number,
  rate: number
): number => price * (1 + rate);

calculateTotal(100, 0.1); // 110
calculateTotal(100, 0.2); // 120
```

Here what determines the result is passed as a parameter. This supports **referential transparency** when the operations involved have no other side effects.

## 7. Mathematical β and Runtime Side Effects

The central computation rule of pure lambda calculus:

\[
(\lambda x.M)\;N \longrightarrow_{\beta} M[x := N]
\]

`M[x := N]` is **capture-avoiding substitution**, not arbitrary string find-and-replace. In a pure system, β is the basic tool for reasoning about expression meaning.

Examples:

```text
(λx. x) a
→β a
```

And:

```text
(λx. x x) v
→β v v
```

However, formal substitution **cannot be applied indiscriminately as a source-code optimization** in an eager language with effects.

Consider TypeScript:

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

const twice = (x: number): number => x + x;

const first = twice(next());
// next() runs exactly once: counter = 1, first = 2.

counter = 0;
const second = next() + next();
// next() runs twice: 1 + 2 = 3.
```

In a naive syntactic substitution model, `twice(next())` might look like `next() + next()`. Yet in JavaScript, which **evaluates arguments before calling the function**, the original version calls `next()` once; the substituted version runs it twice. Because `next()` has side effects, the two programs are **not observationally equivalent**.

Even when computation is pure, changing evaluation strategy can alter **cost**, and in systems with non-terminating expressions can also alter **termination**.

**Design principle:** lambda calculus substitutability is a powerful reasoning tool once **semantics and applicability conditions** are clearly established. In languages with state, exceptions, I/O, and eager evaluation, compilers and programmers must preserve relevant observations, rather than reasoning from a single pure β step alone.

## 8. η-Equivalence and Limits of “Two Functions Being Identical”

Intuitively, if `f` is a function and `x` is not free in `f`, then:

\[
\lambda x. f\,x \equiv_{\eta} f
\]

This is called **η-equivalence**: a function that simply takes a parameter and forwards it straight to another function generally has the same **input–output behavior** as the original function, in an appropriate model.

However, in JavaScript:

```ts
const f = (x: number): number => x + 1;
const wrapped = (x: number): number => f(x);

f(2) === wrapped(2); // true
f === wrapped;       // false: these are two distinct function objects.
```

If observing **function object identity**, the two expressions are not interchangeable. A wrapper can also affect `this`, observable parameter count, stack traces, metadata, or behavior of a specific API. For functions with effects, equivalence conditions are even stricter.

Thus, η-equivalence is a conclusion within a **chosen semantic model**; do not infer that two JavaScript function values are completely identical under every runtime observation.

## 9. Typed Function Composition: An Important Example

Composing two functions can be written in lambda calculus:

\[
compose = \lambda f:(B\to C).\lambda g:(A\to B).\lambda x:A.f(g\,x)
\]

For chosen types `A`, `B`, `C`, we derive:

\[
compose : (B \to C) \to (A \to B) \to A \to C
\]

Explanation:

1. `x` has type `A`, and `g` has type `A → B`, so `g x` has type `B`.
2. `f` has type `B → C`, so `f (g x)` has type `C`.
3. Therefore `λx:A. f(g x)` has type `A → C`.
4. Abstracting `g` and then `f` yields the type of `compose`.

A generic TypeScript version:

```ts
function compose<A, B, C>(
  outer: (value: B) => C,
  inner: (value: A) => B
): (value: A) => C {
  return value => outer(inner(value));
}

const trim = (value: string): string => value.trim();
const length = (value: string): number => value.length;

const trimmedLength = compose(length, trim);

trimmedLength("  lambda  "); // 6
```

In this call:
- `A = string` is the input domain of `trim`.
- `B = string` is the output of `trim` and input of `length`.
- `C = number` is the final result.

The essence of typing here does not lie in the name `compose`, but in **matching the inner function's output type with the outer function's input type**.

```ts
const isPositive = (n: number): boolean => n > 0;

// compose(trim, isPositive);
// Type error: isPositive returns boolean, but trim expects string.
```

Limitation: type checking can catch **static type** mismatches, yet does not prove business correctness. For instance, `(n: number) => n / 0` still has type `number => number` in TypeScript; the signature says nothing about finite values or `NaN` cases.

## 10. Typed Functions, Immutable Data, and Extended Data Types

Basic STLC has only variables, lambdas, and application; practical languages need additional data types to build applications: numbers, strings, records, tuples, lists, **sum types**, and many other constructs.

### Encoding Contracts with Records and Readonly Parameters

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
}>;

const amount = (line: InvoiceLine): number =>
  line.unitPrice * line.quantity;

const total = (lines: readonly InvoiceLine[]): number =>
  lines.map(amount).reduce((sum, value) => sum + value, 0);
```

`amount` has function type:

```text
InvoiceLine → number
```

`total` has type:

```text
ReadonlyArray<InvoiceLine> → number
```

Signatures and `readonly` help describe **static data-mutation permissions**. Yet `readonly` in TypeScript does not freeze data at runtime; moreover, other functions could still retain references to the original object and mutate it. Purity is a **behavioral** property requiring inspection of all dependencies and effects, not merely reading signatures.

### Sum Types for Computations That Can Fail

A real-world computation may not apply to every input. If empty arrays are accepted, a “get first element” function cannot promise always returning `T`. The result can be expressed with two branches:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

function first<T>(items: readonly T[]): Option<T> {
  for (const item of items) {
    return { tag: "some", value: item };
  }

  return { tag: "none" };
}

first([5, 6]); // { tag: "some", value: 5 }
first([]);     // { tag: "none" }
```

The type:

```text
first : List<T> → Option<T>
```

communicates that **the absence of a result is a defined value**, not an unexpected exception. This illustrates extending the function model with structured data types; minimal STLC does not come with an `Option` sum type built in.

### `Result` Expresses Failure Reasons

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type PriceError = "EMPTY_INPUT" | "NOT_POSITIVE_FINITE";

function parsePositivePrice(
  raw: string
): Result<number, PriceError> {
  const text = raw.trim();

  if (text.length === 0) {
    return { ok: false, error: "EMPTY_INPUT" };
  }

  const value = Number(text);

  if (!Number.isFinite(value) || value <= 0) {
    return { ok: false, error: "NOT_POSITIVE_FINITE" };
  }

  return { ok: true, value };
}

parsePositivePrice("100");  // { ok: true, value: 100 }
parsePositivePrice("-10");  // { ok: false, error: "NOT_POSITIVE_FINITE" }
parsePositivePrice("abc");  // { ok: false, error: "NOT_POSITIVE_FINITE" }
```

The function has type `string → Result<number, PriceError>` and clearly states outputs in both cases. Returning `Result` **does not automatically prove** another function—especially one with recursion or I/O—terminates on all inputs. It simply makes **the modeled failure cases** part of the type contract.

## 11. When Types Are Not Enough: Effects, I/O, and Asynchrony

In pure lambda calculus, replacing an expression with an equivalent one is convenient for reasoning. Yet a real application must read files, save orders, call APIs, read current time, or update UI.

An ordinary function type `A → B` **does not fully tell** whether the function causes effects:

```ts
const pureDouble = (n: number): number => n * 2;

let lastDouble = 0;
const effectfulDouble = (n: number): number => {
  lastDouble = n * 2;
  return lastDouble;
};
```

Both functions have signature `(number) => number`; the second **mutates external state**, so it is impure.

One way to organize code is keeping computation pure, then orchestrating I/O at the boundary:

```ts
type SaveError = PriceError | "SAVE_FAILED";

const addVat = (price: number, rate: number): number =>
  price * (1 + rate);

async function calculateAndSavePrice(
  raw: string,
  save: (price: number) => Promise<void>
): Promise<Result<number, SaveError>> {
  const parsed = parsePositivePrice(raw);

  if (!parsed.ok) {
    return parsed;
  }

  const finalPrice = addVat(parsed.value, 0.1);

  try {
    await save(finalPrice);
    return { ok: true, value: finalPrice };
  } catch {
    return { ok: false, error: "SAVE_FAILED" };
  }
}
```

- `parsePositivePrice` and `addVat` are value transformations, easy to test independently.
- `calculateAndSavePrice` has effects through the injected `save` function, written to orchestrate the steps.
- `Promise<Result<...>>` indicates the function **returns a Promise** that upon fulfilling holds a `Result`; it does not automatically guarantee the service will respond, no timeout will happen, or no other runtime error can occur.

Some languages and libraries use **effect** systems, `IO`, `Task`, `Result` structures, or special function types to describe effectful operations. These are **design extensions**, not problems automatically solved by basic STLC.

### Connection to Functor and Monad

When a value sits inside a context such as `Option<T>` or `Result<T, E>`, an operation like `map` allows **applying a function** to the success value while preserving the context. This idea relates to **Functor**. When wanting to chain steps that can each fail, an operation like `flatMap`/`bind` prevents deeply nested contexts; this is the intuition when starting to learn **Monad**.

Both concepts add **structure, operations, and laws** beyond basic function types. Having a well-typed `map` does not automatically prove a data type obeys Functor laws; naming a method `flatMap` does not automatically make a structure a Monad. Those laws must be stated and verified within the corresponding model.

## 12. Recursion, Totality, and Eager/Lazy Evaluation

In pure STLC, there is no arbitrary general recursion operator. When a language permits general recursion, **termination** is no longer guaranteed solely by a function's type.

```ts
const loop = (n: number): number => loop(n);

const value: number = 10;
// loop(value); // Does not return normally; typically overflows the stack.
```

`loop` has a valid `number → number` type in TypeScript, yet returns no result for normal calls. Therefore:

- **Well-typed**: the expression conforms to the applied typing rules.
- **Total**: the expression has a defined result and terminates across the entire declared domain.
- **Pure**: the expression has no observable side effects and its result depends solely on explicit inputs.

These are **three distinct criteria**. A function can be well-typed and pure in the sense of mutating no external state, yet still fail to terminate.

### Eager and Lazy Affect Application

Consider the formal expression:

```text
(λx:A. k) Ω
```

Suppose `k` does not use `x`. In untyped lambda calculus, if applying **normal order** (reducing the outermost redex first), the expression can return `k` without evaluating `Ω`. Under **call by value**, argument `Ω` is computed first so the computation never terminates.

In an eager language like JavaScript, explicit deferral can be expressed with a *thunk*:

```ts
function expensive(): number {
  console.log("Computed expensive");
  return 99;
}

const keepFirst = (
  a: number,
  unused: number
): number => a;

keepFirst(1, expensive()); // Calls expensive before entering keepFirst.

const keepFirstDeferred = (
  a: number,
  unused: () => number
): number => a;

keepFirstDeferred(1, () => expensive());
// Does not call expensive because the thunk is never demanded.
```

Here the type `() => number` indicates **a function taking no parameters, returning a number when called**, yet does not indicate how many times it will be called or whether it is memoized. Do not confuse thunks, generators, and call-by-need: all three can defer work, but sharing mechanics and execution order differ.

**Types and evaluation strategies are two separate dimensions.** A typed lambda expression can still be run under an eager or lazy model depending on the language, library, and API. Specific semantics must be examined when reasoning about performance and side effects.

## 13. What Does TypeScript Guarantee and What Does It Not Guarantee?

TypeScript is very helpful for connecting function types to real code, yet it is not a direct implementation of pure STLC.

| Issue | How TypeScript helps | Limits to remember |
| --- | --- | --- |
| Parameter and return types | Catches many type-mismatch call errors at check time. | Types are erased at runtime; the JavaScript runtime does not enforce type annotations. |
| Generics | Expresses functions operating across many data types. | Not equivalent to all properties of System F or mathematical proofs. |
| Tagged unions | Forces callers to handle `ok`/`error` via type narrowing. | Programmers can still ignore results or bypass type checks. |
| `readonly` | Restricts data mutation at the type level. | Does not freeze at runtime, and may not guarantee deep immutability. |
| `unknown` | Requires checking/narrowing before use as a concrete type. | Whether checks are accurate and complete remains the code's responsibility. |
| `any`, `as` casts | Allows interoperating with untyped code or asserting types. | Can bypass or lose type-checker guarantees. |
| Function `A → B` | Describes calling shape and result type. | Does not prove absence of I/O, guaranteed termination, no thrown errors, or business invariants. |

**Runtime data example:**

```ts
function isUserRecord(value: unknown): value is {
  id: string;
  active: boolean;
} {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;

  return typeof record.id === "string" &&
    typeof record.active === "boolean";
}

function describeUser(input: unknown): string {
  if (!isUserRecord(input)) return "Invalid data";

  return input.active ? `Active: ${input.id}` : "Inactive";
}
```

The `unknown` type forces us to validate before treating external data as a verified object. This is the practical data-boundary approach; merely annotating `(input: User)` does not make JSON from a network call conform to `User`.

**Limitation of the example:** `isUserRecord` only checks the fields it uses. If business rules require `id` to be non-empty, that check must be added. A type system expresses the assumptions we **have modeled**, not unstated business requirements.

## 14. An Integrated Example: A Typed Pipeline, Pure at the Core

Suppose we have multiple input price strings; we want to keep positive finite prices, apply tax, and sum them. Small functions and data types help reason step by step.

```ts
type ValidPrice = Readonly<{
  raw: string;
  value: number;
}>;

function parsePrice(raw: string): Option<ValidPrice> {
  const parsed = parsePositivePrice(raw);

  return parsed.ok
    ? { tag: "some", value: { raw, value: parsed.value } }
    : { tag: "none" };
}

const addTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

function sumValidPrices(
  inputs: readonly string[],
  rate: number
): number {
  const withTax = addTax(rate);

  return inputs
    .map(parsePrice)
    .filter(
      (result): result is Readonly<{
        tag: "some";
        value: ValidPrice;
      }> => result.tag === "some"
    )
    .map(result => withTax(result.value.value))
    .reduce((sum, price) => sum + price, 0);
}

sumValidPrices(["100", "-2", "50"], 0.1); // 165
```

Transformation chain:

```mermaid
flowchart LR
    A["string[]"] --> B["map(parsePrice)"]
    B --> C["Option<ValidPrice>[]"]
    C --> D["filter(some)"]
    D --> E["Valid ValidPrice"]
    E --> F["map(addTax(rate))"]
    F --> G["reduce(sum, 0)"]
    G --> H["number"]
```

Viewed through lambda calculus and type design:

1. **All transformations are functions:** `parsePrice`, `addTax`, and the callbacks to `map` and `filter`.
2. **Higher-order functions:** `map`, `filter`, `reduce` accept functions as arguments; `addTax` returns a function.
3. **Type alignment:** each step's output type fits the next step's input type, and the type guard explicitly eliminates the `none` branch.
4. **Pure computation core by contract:** does not mutate input arrays or shared state; testable via inputs and outputs.
5. **Trade-off:** the illustration prioritizes readability and clear types; `map`/`filter` allocate intermediate arrays in JavaScript. For very large datasets, consider a locally scoped pure loop or lazy iterators and benchmark performance.
6. **Arithmetic limits:** `number` has floating-point rounding error. Real monetary problems require appropriate representations of currency/units and rounding, as well as finite-value checks.

This pipeline resembles mathematical composition in structure, yet does not “become STLC” merely by using arrow functions. It also relies on lists, sum types, JavaScript arithmetic, generics, and runtime execution rules.

## 15. Common Misconceptions

| Claim | Accurate conclusion |
| --- | --- |
| “Writing `(x: A) => ...` means pure lambda calculus.” | The syntax is similar; JavaScript/TypeScript has many capabilities and effects beyond the core model. |
| “A function's type proves it has no side effects.” | Standard `A → B` does not capture all effects; a function can still log, do I/O, or mutate state. |
| “Type inference means untyped code.” | Type inference finds and checks types from context without needing every annotation written out. |
| “All generics are just STLC with different type names.” | Generics/polymorphism require abstraction over types beyond basic STLC. |
| “Well-typed means the function always halts.” | Strong normalization belongs to specific formal systems; practical languages usually allow infinite recursion and loops. |
| “Replacing a function call with its body is always valid.” | With state/I/O and eager evaluation, substitution can alter call counts, order, and results. |
| “Two functions returning the same result have the same identity.” | JavaScript distinguishes function object identity; η-equivalence needs an appropriate semantic context. |
| “`readonly` makes data immutable at runtime.” | `readonly` is mainly checked at the type level and does not automatically freeze objects at runtime. |
| “`Promise<T>` is a lazy computation.” | A Promise represents an asynchronous result; when work starts depends on the API. |
| “A method named `flatMap` automatically proves a Monad.” | Corresponding structure and laws are required, not just a matching method name. |

## 16. Self-Check Exercises and Solutions

### Exercise 1. Determine the Type of an Expression

Given:

```text
λx:A. λy:B. x
```

**Answer:** Apply T-Abs twice; the body `x` has type `A`, so the entire expression has type:

\[
A \to B \to A
\]

This function takes a value of type `A`, then takes `B`, and returns the original `A` value.

### Exercise 2. Which Application Fails Type Checking?

Given:

```text
f : String → Number
g : Number → Boolean
```

Examine `g (f "abc")` and `f (g 1)`.

**Answer:** `g(f "abc")` is valid: `f "abc" : Number`, matching `g`'s input, resulting in `Boolean`. `f(g 1)` is invalid: `g 1 : Boolean`, whereas `f` expects `String`.

### Exercise 3. Why Is `λx. x x` Untypable in STLC?

**Answer:** `x` would have to be both a function accepting the type of `x` itself and have that exact type. That condition leads to an infinite type equation like `A = A → B`, which cannot be expressed with finite simple types in pure STLC.

### Exercise 4. Why Can't `twice(next())` Be Mechanically Replaced with `next() + next()`?

**Answer:** JavaScript evaluates argument `next()` once before calling `twice`; the substituted version evaluates `next()` twice. If `next` mutates state or performs I/O, observable behavior differs. Formal β must be applied within a matching semantic model.

### Exercise 5. Write a Typed Composed Function

From:

```ts
const trimText = (s: string): string => s.trim();
const isEmpty = (s: string): boolean => s.length === 0;
```

Build `isBlank: string → boolean` using `compose`.

**One answer:**

```ts
const isBlank = compose(isEmpty, trimText);

isBlank("   ");      // true
isBlank(" lambda "); // false
```

`trimText` returns `string`, which is the exact type `isEmpty` accepts.

### Exercise 6. Distinguish Typing, Purity, and Totality

Given:

```ts
let totalCalls = 0;

const countAndDouble = (n: number): number => {
  totalCalls += 1;
  return n * 2;
};

const forever = (n: number): number => forever(n);
```

**Answer:** Both have type `(number) => number` in TypeScript. `countAndDouble` is impure because it mutates an outer variable, yet normally terminates. `forever` has no obvious external side effects in its body expression, yet does not terminate normally, so it is not total on the `number` domain. Type annotations do not replace evaluating these properties.

### Exercise 7. Validating Data from an API

When receiving JSON from an external source, is the signature `function process(user: User)` enough to guarantee `user.id` is a valid string?

**Answer:** No. TypeScript does not automatically validate runtime data. Untrusted data must be validated: start with `unknown`, write checks or use a suitable validation library, and only then pass it into typed computation logic.

## 17. Checklist When Moving from Formal Models to Real Code

Before applying a lambda calculus reasoning step to source code, determine:

1. **Expression:** are we defining a function, applying a function, or composing functions? Are parentheses and grouping clear?
2. **Types:** do input/output domains of each function match? Which types are inferred and which are explicit?
3. **Scope:** which lambda does each variable belong to; is there shadowing, closure capture, or mutable outer state?
4. **Semantics:** in which model do α/β/η reductions apply? When moving to runtime, what is observable?
5. **Effects:** does it read/write state, files, network, time, randomness, or throw errors?
6. **Evaluation:** does the language evaluate arguments eagerly or lazily; are there thunks, generators, or memoization?
7. **Termination:** is there recursion, looping, or unbounded I/O waiting? Do function types fail to reflect those risks?
8. **Data:** has external data been validated? Are invalid values still permitted by static types?
9. **Design:** can we keep computation pure, set clear side-effect boundaries, and measure the cost of composition?

**Core takeaway:** Typed lambda calculus provides a precise language for understanding **what a function is, what types it accepts, and what type an application returns**. Practical programming languages extend this model with data, state, I/O, runtimes, and rich type systems. Knowing both the commonalities and limits of each model helps us apply functional programming techniques on sound foundations, instead of assuming that merely writing lambdas or adding type annotations automatically makes a program pure, safe, and always terminating.
