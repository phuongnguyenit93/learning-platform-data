# Domain, Codomain, Range, and the Meaning of Function Signatures

In **Functional Programming**, a function is the fundamental unit for describing data transformations and composing those transformations into programs. To read, design, or compose functions accurately, we first need to answer three questions: **What inputs does the function accept? What can the function return? What does the function signature promise?** These questions lead to the domain, codomain, image (actual range), and type of a function.

This lesson focuses on the mathematical model of a function and how that model translates into a program interface. Concepts such as pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and types that represent side effects will be used to clarify why function signatures matter in software design.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the **domain**, **codomain**, and **image/range** of a function.
2. Read the notation \(f: A \rightarrow B\), explain the parts of a function signature, and recognize what the signature leaves unsaid.
3. Distinguish a **total** function from a **partial** function, and know how to turn missing values or failures into typed data.
4. Check type compatibility when composing functions, and read signatures of higher-order and generic functions.
5. Identify the boundaries between type contracts, business rules, side effects, and runtime behavior.

## 2. Which Sets Describe a Function?

Mathematically, the notation

\[
f: A \rightarrow B,\qquad x \mapsto f(x)
\]

is understood as follows:

- **\(A\) — domain:** the set of all inputs for which the function is defined.
- **\(B\) — codomain:** the set to which the function's results are declared to belong.
- **\(f(A)=\{f(x)\mid x\in A\}\) — image:** the results the function actually produces when every valid input is passed through it.

By the mathematical definition of a total function, **each** \(x\in A\) must have **exactly one** value \(f(x)\in B\). Multiple inputs may produce the same output; the "exactly one" requirement does not mean the outputs must be distinct.

~~~text
         Domain A                     Codomain B
               a₁  ─────────────────►  b₁   ┐
               a₂  ─────────────────►  b₂   ├─ f(A) ⊆ B
               a₃  ─────────────────►  b₂   ┘
                                           b₃ (unreachable)
~~~

In the diagram, each element of \(A\) has one arrow to \(B\). Two different elements of \(A\) can both map to \(b_2\); meanwhile \(b_3\) is in the codomain but does not necessarily belong to the image.

### Key Example: \(f(x)=x^2\)

Let \(f:\mathbb{R}\rightarrow\mathbb{R}\) with \(f(x)=x^2\):

- Domain: \(\mathbb{R}\) — all real numbers.
- Codomain: \(\mathbb{R}\) — according to the function declaration.
- Image: \([0,+\infty)\) — no negative number is the square of a real number.

Therefore, **\(f(A)\subseteq B\)**, and in this example it is a proper subset, not equal to \(B\). If we change the declaration to \(f:\mathbb{R}\rightarrow[0,+\infty)\) while keeping the same formula \(x^2\), the computed outputs do not change; what changes is the **promised codomain**. With the new codomain, \(f\) is surjective; with the codomain \(\mathbb{R}\), it is not surjective.

> **Terminology note:** In Vietnamese materials, "miền giá trị" sometimes refers to the *codomain* and sometimes to the *set of values actually reached*. The English term *range* can also be used in both ways. When precision is needed, explicitly specify **codomain** or **image**, especially when studying surjectivity or designing return types.

### Comparative Examples

| Function | Domain | Chosen Codomain | Image |
|---|---|---|---|
| \(f(x)=x^2\) | \(\mathbb{R}\) | \(\mathbb{R}\) | \([0,+\infty)\) |
| \(g(x)=1/x\) | \(\mathbb{R}\setminus\{0\}\) | \(\mathbb{R}\) | \(\mathbb{R}\setminus\{0\}\) |
| \(h(x)=\sqrt{x}\) | \([0,+\infty)\) | \([0,+\infty)\) | \([0,+\infty)\) |
| \(\operatorname{isEven}(n)\) | \(\mathbb{Z}\) | \(\{\text{false},\text{true}\}\) | \(\{\text{false},\text{true}\}\) |

The sets in the "Chosen Codomain" column are **choices made when declaring the function**, not the only set that must be chosen for each formula. For example, \(\sqrt{x}\) could also be declared to take a non-negative real number and return an element of \(\mathbb{R}\); that provides less information.

## 3. From Mathematical Mapping to Program Function Signatures

A **function signature** describes the interface a caller can rely on: the parameters, their data types, the result type, and depending on the language, the function name, type parameters, constraints, side-effect information, or other conditions.

Written in general notation:

\[
\operatorname{transform}: A \rightarrow B
\]

means a call accepts a value of type \(A\) and is expected to return a value of type \(B\). Placing two ways of writing it side by side:

~~~haskell
-- Haskell-style type signature
lengthOf :: String -> Int
~~~

~~~ts
// TypeScript
function lengthOf(text: string): number {
  return text.length;
}
~~~

Both state a string input and an integer/number output according to their respective type systems. However, **\(A\rightarrow B\) in mathematics and a function type in a programming language are not completely identical**:

- In mathematics, the domain is a precisely defined set of values; a total function must have a result for every element of that set.
- In a program, a type may be wider than the input domain actually supported. For example, the `number` type in JavaScript/TypeScript includes `NaN`, \(+\infty\), and \(-\infty\), whereas an algorithm may only accept finite numbers.
- The result type indicates the group of values *allowed* to be returned; it does not necessarily mean every value in that group can occur.
- An ordinary type declaration may not express preconditions, thrown errors, the possibility of non-termination, or side effects.

### How Much Does a Signature Tell You?

Consider:

~~~ts
function discount(price: number, rate: number): number {
  return price * (1 - rate);
}
~~~

The signature `discount(price: number, rate: number): number` **does not state** that `price` must be non-negative, `rate` must lie in \([0,1]\), the result must be rounded according to currency rules, or whether the function is allowed to mutate external state. Those conditions are part of the **behavioral contract**, which must be expressed through stronger type constraints, input validation, documentation, or appropriate tests.

A good way to read a signature has three layers:

1. **Type layer:** What types are the arguments and result declared to have?
2. **Valid-domain layer:** Are all values of the input type actually handled; are there any business rules?
3. **Behavior layer:** Does the result depend solely on the arguments; can the function throw errors, write data, access the network, or fail to terminate?

## 4. Total Functions and Partial Functions

A **total function** always has a valid output for **every** input in its domain. Conversely, a **partial function** has no result for some inputs belonging to the set the programmer is implicitly treating as the accepted domain.

As a mathematical example, \(x\mapsto 1/x\) is a total function on \(\mathbb{R}\setminus\{0\}\), but **not** a total function from \(\mathbb{R}\) to \(\mathbb{R}\). The issue lies in the choice of domain, not in division itself.

In programs, taking the first element of a list reveals the same thing:

~~~haskell
-- This signature does not guarantee handling an empty list.
head :: [a] -> a
~~~

`head []` in Haskell raises an error when evaluated. The signature `[a] -> a` does not express that failure case. To design an interface that is easier to reason about, there are two main options.

### Approach A: Narrow the Domain

If business requirements guarantee the list is non-empty, put that constraint into the type:

~~~ts
type NonEmptyList<T> = readonly [T, ...T[]];

function first<T>(items: NonEmptyList<T>): T {
  return items[0];
}

const answer = first([10, 20, 30]); // 10
// first([]); // type error in TypeScript
~~~

Here, `NonEmptyList<T>` makes the input domain explicit: a list with **at least one** element. `readonly` helps prevent certain structural mutations through a reference typed this way during TypeScript type checking; it does not by itself guarantee deep immutability or block all runtime mutations.

### Approach B: Widen the Result Set to Represent Missing Values

If an empty list is a valid input, the result must be able to represent the absence of a first element:

~~~ts
type Option<T> =
  | { readonly tag: "some"; readonly value: T }
  | { readonly tag: "none" };

function safeFirst<T>(items: readonly T[]): Option<T> {
  if (items.length === 0) return { tag: "none" };
  return { tag: "some", value: items[0]! };
}

safeFirst([10, 20]); // { tag: "some", value: 10 }
safeFirst([]);       // { tag: "none" }
~~~

The `!` in `items[0]!` is an assertion to the type checker that a value exists after checking `length`; it is not a runtime check. In both designs above, callers know exactly when data is present, instead of guessing what happens with an empty list.

In terms of types:

\[
\begin{aligned}
\operatorname{first}&:\operatorname{NonEmptyList}(A)\rightarrow A\\
\operatorname{safeFirst}&:\operatorname{List}(A)\rightarrow\operatorname{Option}(A)
\end{aligned}
\]

The core point: **when a computation is undefined on certain inputs, explicitly decide whether to exclude them from the input domain or include the possibility of failure in the result type**.

## 5. When the Image Is Smaller Than the Return Type

Consider taking the square root of a real number. Mathematically, the exact signature can be:

\[
\sqrt{\phantom{x}}:\mathbb{R}_{\geq 0}\rightarrow\mathbb{R}_{\geq 0}
\]

In TypeScript, `number` does not accurately represent \(\mathbb{R}_{\geq 0}\). Negative inputs must be handled, and `number` also includes special floating-point values.

An interface can handle every value of type `number` by **returning errors as data**:

~~~ts
type Result<T, E> =
  | { readonly tag: "ok"; readonly value: T }
  | { readonly tag: "error"; readonly error: E };

type RootError = "NegativeInput" | "NonFiniteInput";

function checkedSqrt(x: number): Result<number, RootError> {
  if (!Number.isFinite(x)) {
    return { tag: "error", error: "NonFiniteInput" };
  }
  if (x < 0) {
    return { tag: "error", error: "NegativeInput" };
  }
  return { tag: "ok", value: Math.sqrt(x) };
}

checkedSqrt(9);       // { tag: "ok", value: 3 }
checkedSqrt(-1);      // { tag: "error", error: "NegativeInput" }
checkedSqrt(NaN);     // { tag: "error", error: "NonFiniteInput" }
~~~

The practical signature is now `number -> Result<number, RootError>`:

- **Type-level input domain:** all of `number` (under normal JavaScript execution assumptions).
- **Type-level result set:** two branches, `ok` or `error`; callers must inspect the branch before using the result.
- **Image of the `ok` branch:** finite, non-negative square-root results representable as floating-point numbers. The `number` type does not separately encode the "non-negative" property.

Thus, `Result` turns a conditional computation into a function defined for all inputs the API claims to accept, even though some inputs receive a structured error result. This is the premise for using `Either`/`Result` and `Option`/`Maybe` in functional style.

**Do not confuse "the output is an error value" with "the function throws an exception."** With `Result`, an error is a case in the return type and can be handled with normal transformations; exceptions typically do not appear in a TypeScript signature.

## 6. Reading Multi-Parameter and Curried Function Signatures

A function taking two parameters is sometimes modeled as a mapping on a Cartesian product:

\[
\operatorname{add}: \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}.
\]

Here, one complete input is a pair \((a,b)\). In TypeScript code:

~~~ts
function add(a: number, b: number): number {
  return a + b;
}
~~~

Meanwhile, **currying** turns a function taking an input pair into a function taking one argument at a time:

\[
\operatorname{addCurried}: \mathbb{Z}\rightarrow(\mathbb{Z}\rightarrow\mathbb{Z}).
\]

~~~ts
const addCurried =
  (a: number) =>
  (b: number): number => a + b;

const addFive = addCurried(5); // number -> number
const result = addFive(3);     // 8
~~~

Because the arrow associates to the **right**, the signature `A -> B -> C` is read as `A -> (B -> C)`: take an `A`, return **a function** that takes a `B` and produces a `C`. This explains why *partial application* works naturally in functional programming languages and libraries.

**Distinction:** A *partial function* lacks a result for some inputs; *partial application* fixes one or more arguments ahead of time to create a new function. Both terms include "partial," but they refer to two different phenomena.

## 7. Signatures Enable Checking Function Composition

If

\[
f:A\rightarrow B,\quad g:B\rightarrow C,
\]

then we can compose them:

\[
(g\circ f):A\rightarrow C,\qquad (g\circ f)(x)=g(f(x)).
\]

The result set of \(f\) must fit within the **input domain that \(g\) can handle**. Checking this compatibility before running is one of the greatest benefits of a type system.

~~~ts
function compose<A, B, C>(
  g: (value: B) => C,
  f: (value: A) => B
): (value: A) => C {
  return (value: A) => g(f(value));
}

const normalize = (text: string): string => text.trim();
const countCodeUnits = (text: string): number => text.length;

const normalizedLength = compose(countCodeUnits, normalize);
normalizedLength("  hello  "); // 5
~~~

In this example:

\[
\operatorname{normalize}:\text{String}\rightarrow\text{String},\qquad
\operatorname{countCodeUnits}:\text{String}\rightarrow\text{Number}
\]

so `normalizedLength` has the signature `String -> Number`. In JavaScript, `text.length` counts UTF-16 code units, which may differ from the number of user-perceived characters. If `countCodeUnits` is replaced with a function that only accepts `Date`, the types cannot connect; the program needs a conversion step or a different interface design.

Composition is easier to reason about when functions are **pure**: the same input always yields the same output and evaluating the function causes no observable side effects. Then the expression `g(f(x))` can be understood as value substitution and data transformation. The type `A -> B` by itself **does not prove** a function is pure.

### Higher-Order Functions and Type Parameters

Higher-order functions take functions as arguments or return functions. For instance, the conceptual signature:

\[
\operatorname{map}:(A\rightarrow B)\rightarrow
\operatorname{List}(A)\rightarrow\operatorname{List}(B)
\]

states that `map` takes a transformation from `A` to `B`, and transforms a list of `A` into a list of `B`.

~~~ts
function mapList<A, B>(
  values: readonly A[],
  transform: (value: A) => B
): B[] {
  return values.map(transform);
}

const labels = mapList([1, 2, 3], n => "ID-" + n);
// ["ID-1", "ID-2", "ID-3"]
~~~

The symbols `A`, `B`, and `C` are **type parameters**, not concrete values. The following `identity` function has the universal signature \(\forall A.\ A\rightarrow A\):

~~~ts
function identity<A>(value: A): A {
  return value;
}
~~~

Generic signatures allow expressing the same rule for many data types while preserving the relationship between input type and output type. In a sufficiently strict type system with assumptions of purity and totality, simple polymorphic signatures even tightly constrain the valid implementations. However, in TypeScript, unsafe type casts, exceptions, side effects, or non-termination can break that ideal reasoning.

## 8. Signatures, Side Effects, and the Limits of Type Contracts

In the functional programming model, we must distinguish the **result value** from the **effect of computing it**. Two functions both declared as `() => number` can behave completely differently:

~~~ts
const constant = (): number => 42;

let counter = 0;
const nextId = (): number => ++counter;
~~~

`constant()` is pure in the sense that an empty input always leads to the value `42` and changes no state. `nextId()` mutates state outside the function, so two calls cannot be arbitrarily substituted for each other even though their TypeScript signatures are identical. Similarly, a function returning `Promise<User>` may access the network and be rejected; looking only at `Promise<User>` does not reveal all effects or error types.

Some type systems make computational effects explicit in the interface. For example, in Haskell:

~~~haskell
getLine :: IO String
~~~

`IO String` indicates an interaction with the environment that may produce a `String` when executed in the `IO` context. It does not mean the read operation always succeeds or always terminates. In other ecosystems, developers commonly use `Task`, `Effect`, `Future`, or similar types to distinguish a **description of a computation** from an **already available pure value**.

**Recursion** and **lazy evaluation** also show the limits of a type-only perspective: a computation can have a matching result signature yet run forever; with lazy data structures, an infinite result can be represented without computing the whole thing immediately. Therefore, when asserting that a function is "total" in the strict sense, one must consider whether it **returns a result for every input**, not just whether the compiler accepts the type.

### Functor and Monad Viewed Through Signatures

This is only a preview to prepare for later lessons, without needing the full algebraic laws yet:

| Transformation | Conceptual Signature | Meaning |
|---|---|---|
| Functor's `map` | \((A\to B)\to F(A)\to F(B)\) | Transform the value inside a context \(F\), preserving the context's structure |
| Monad's `flatMap`/`bind` | \(F(A)\to(A\to F(B))\to F(B)\) | Chain steps where each step produces a value still wrapped in the context |

With `Option`, the context represents the possibility of **no value**; with `Result`, the context represents **success or failure**. The signatures of `map` and `flatMap` explain why data-processing pipelines can be built without ignoring missing or failed cases. Not every type `F` is a Functor or Monad; it must have the right operations and satisfy the corresponding laws.

## 9. How to Design Meaningful Signatures

Suppose a sales system needs to calculate a discounted price. The function `discount(price: number, rate: number): number` shows the raw data structure but does not convey the rules. A tighter design process is:

1. **Identify the business domain.** `price` must be a valid monetary amount; `rate` lies in the permitted range. Are non-finite values accepted? What are the currency unit and rounding rules?
2. **Decide how to represent constraints.** Validate at the system boundary to construct verified `Money` and `DiscountRate` types, or accept raw data and return a `Result` when invalid.
3. **Choose the result set.** Does success only produce a valid monetary value, or must there be multiple cases such as "not applicable" and "missing data"?
4. **Separate pure computation from I/O.** Fetching prices from a database is an effect; calculating the price once data is available can be a pure function. This separation makes testing and composition easier.
5. **Check totality and invariants.** Is there any execution path that throws an error outside the contract? Can any value slip past the type system and break a business condition?

In strongly typed languages, the goal is to make **invalid states harder to represent**. In flexible type systems, type declarations must be combined with runtime validation at the right input boundaries. A good signature clarifies the promise; the implementation must keep that promise.

## 10. Common Misconceptions

| Common Misconception | Accurate Understanding |
|---|---|
| "The range always equals the return type." | The return type usually corresponds to an **approximate codomain**; the actual image may be smaller. |
| "`number -> number` means the function accepts every real number." | `number` in JavaScript has floating-point semantics, including `NaN` and infinities; check the actual conditions. |
| "Having a valid signature means the function always returns a result." | A function can throw an error, encounter an input outside its implemented domain, or fail to terminate. |
| "A function that returns `undefined` or throws is still a total `A -> B`." | If `undefined` is not in \(B\) or errors are not represented in the result, the contract is missing a case. |
| "Two functions with the same type have the same behavior." | Types do not specify formulas, business rules, or side effects. |
| "Using `readonly` guarantees data is immutable at runtime." | TypeScript's `readonly` is primarily a type-checking constraint; runtime immutability requires separate mechanisms/design. |
| "Currying and partial functions are the same thing." | Currying changes how arguments are received; partiality is about inputs without a defined result. |

## 11. Self-Check Exercises

**Exercise 1.** Given \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2+1\). Identify the domain, codomain, and image. If the codomain is changed to \([1,+\infty)\), does the formula change?

**Exercise 2.** Given \(g(x)=1/(x-2)\). Choose a domain so that \(g\) becomes a total real-valued function. Can the output equal \(0\)?

**Exercise 3.** How do the two signatures `NonEmptyList<A> -> A` and `List<A> -> Option<A>` express two different design decisions? Which design fits when the list may be empty?

**Exercise 4.** Given \(f:\text{String}\to\text{Number}\), \(g:\text{Number}\to\text{Boolean}\), and \(h:\text{Date}\to\text{String}\). Do the compositions `g ∘ f`, `f ∘ h`, and `h ∘ g` type-check?

**Exercise 5.** A function with signature `getTemperature(): number` reads a physical sensor. Can we conclude from the signature alone that this function is pure or total? State at least two issues that still need verification.

<details>
<summary>Answer Hints</summary>

1. Domain \(\mathbb{R}\); initial codomain \(\mathbb{R}\); image \([1,+\infty)\). Changing the codomain does not alter the computation \(x^2+1\).
2. We can choose domain \(\mathbb{R}\setminus\{2\}\) and codomain \(\mathbb{R}\); the image is \(\mathbb{R}\setminus\{0\}\).
3. The first type **excludes empty lists from the input domain**; the second **allows empty lists and represents a missing result with `none`**. When the list can be empty, the second is usually more directly suitable.
4. `g ∘ f` type-checks (`String -> Boolean`); `f ∘ h` type-checks (`Date -> Number`); `h ∘ g` does not match because `g` returns `Boolean` while `h` expects `Date`.
5. No. We must check whether the function reads external state/has side effects, whether the sensor can fail or disconnect, whether the read value is valid/finite, and whether the function can block or fail to terminate.

</details>

## 12. Takeaways for Reading and Designing Functions

- **Domain** answers: *Which inputs are allowed?* **Codomain** answers: *Which set is the result promised to belong to?* **Image** answers: *Which results are actually reached?*
- The notation \(f:A\to B\) and signatures in code guide design, but specific guarantees depend on the language, type system, and implementation.
- When an input case can fail, either **narrow the input type** or **represent failure explicitly in the result type** using `Option`, `Result`, or an appropriate structure.
- When composing functions, match the output of the previous step with the input of the next step. Signatures of higher-order and generic functions allow describing these transformation pipelines generally.
- Purity, termination, side effects, and data immutability directly affect reasoning about functions; a simple signature does not automatically guarantee all of these properties.
