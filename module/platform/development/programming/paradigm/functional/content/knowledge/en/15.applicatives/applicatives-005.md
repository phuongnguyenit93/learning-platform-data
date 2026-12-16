# Identifying the Applicative Laws

## Learning Objectives

**Applicative** is a structure in functional programming that allows **applying a function inside a context** to **a value also inside a context**. While Functor lets us transform using a plain function `A → B` via `map`, Applicative additionally provides `pure` and application `<*>` (often called `ap`) to combine multiple contextual values.

The core focus of this lesson is **identifying and verifying the four Applicative laws**. The laws are not stylistic slogans; they are semantic contracts ensuring generic transformations can be composed and refactored reliably.

After this lesson, learners will be able to:

- Read the signatures and explain the meanings of `pure`, `ap`/`<*>`, `map`, and `liftA2`.
- State the four Applicative laws accurately: **identity, homomorphism, interchange, and composition**.
- Verify each law on `Option`, identify the types of variables in the equations, and explain why both sides must be equivalent.
- Recognize a law-violating `ap` implementation, even when its type signature looks valid.
- Explain how Applicative supports independent data validation, error combination, and refactoring computations.
- Distinguish **algebraic laws**, **side-effect ordering**, **evaluation strategies**, and **parallel execution capability**.

## 1. From Functor to Applicative: when both function and argument have contexts

Suppose a name-normalization operation is a pure function:

```ts
const normalizeName = (name: string): string =>
  name.trim().replace(/\s+/g, " ");
```

With the `Option` Functor, we can use `map` to apply a plain function to a potentially absent name:

```text
normalizeName : String → String

map(normalizeName) : Option<String> → Option<String>
```

But what if the **function** itself is in a context?

```text
maybeFormatter : Option<(String → String)>
maybeName      : Option<String>
```

We need an application operation that preserves `Option`'s rule: compute only when both the function and the value are present; if either is missing, the result is `none`.

Applicative generalizes this operation:

```text
pure : A → F<A>

(<*>) : F<(A → B)> → F<A> → F<B>
```

Where:

- `F` is a structure/context, such as `Option`, list, `Result`, or a computation type.
- `pure` places an ordinary value into a context without adding meaningful effects beyond wrapping the value, according to the laws.
- `<*>` or `ap` takes a **function in context** and an **argument in context**, returning a **result in context**.

We can view this as a diagram:

```mermaid
flowchart LR
    F["F&lt;(A → B)&gt;"] --> AP["ap / &lt;*&gt;"]
    X["F&lt;A&gt;"] --> AP
    AP --> Y["F&lt;B&gt;"]
    A["A"] --> P["pure"] --> FA["F&lt;A&gt;"]
```

Letting `fmap = map`, we have an important equation:

```text
map f x = pure f <*> x
```

That means Applicative can reconstruct the Functor transformation. In traditional definitions, a lawful Applicative **is also a Functor** and these two operations must be consistent.

### 1.1. How to read Haskell notation

In Haskell, `<*>` is the application operator; in TypeScript libraries, we typically use the name `ap`. The `<*>` operator is used like this:

```haskell
pure (+) <*> Just 2 <*> Just 3
-- Just 5
```

Because multi-argument functions in this context are **curried**, the expression above is equivalent to:

```text
(pure (+) <*> Just 2) <*> Just 3
```

After the first step, we receive a single-argument function remaining inside `Maybe`; only the second step yields the final value.

**Note:** `<*>` in Haskell is left-associative; the notation `pure f <*> x <*> y` must be read as `(pure f <*> x) <*> y`. TypeScript has no `<*>` operator, so this lesson uses `apOption` or `apValidation` to express the exact same idea.

## 2. The four Applicative laws: cheat sheet

Assume `v : F<A>`, `u : F<(A → B)>`; in the composition law, choose matching types so `u : F<(B → C)>`, `v : F<(A → B)>`, `w : F<A>`. The four standard equations are:

| Law name | Equation | Question to remember it by |
| --- | --- | --- |
| **Identity** | `pure id <*> v ≈ v` | Does the identity function in context preserve the contextual value? |
| **Homomorphism** | `pure f <*> pure x ≈ pure (f x)` | Is wrapping pure values then applying the same as computing first then wrapping? |
| **Interchange** | `u <*> pure y ≈ pure (\f -> f y) <*> u` | Can a pure value `y` be moved to the function side without changing meaning? |
| **Composition** | `pure (.) <*> u <*> v <*> w ≈ u <*> (v <*> w)` | Does regrouping the composition of two contextual functions preserve the result? |

Where:

```text
id x = x

(\f -> f y)   is the function that takes f and calls f y.

(.) f g x = f (g x)
```

The symbol `≈` means **equivalent under the observable semantics** of the Applicative under consideration. It does not necessarily mean equality by **object reference** or having the same internal execution path.

**Conditions when reasoning:** the equations are understood within semantics appropriate to the types and effects of the Applicative instance. When translating to JavaScript/TypeScript with callbacks that have arbitrary side effects, exception throwing timing, argument evaluation, or reference comparison, you must not automatically use `===` to conclude both sides behave identically.

## 3. Setting up a concrete Applicative: `Option`

We will use `Option<A>` to inspect each law in turn. `Option` represents **having a value** or **having no value**:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({
  tag: "some",
  value,
});

const none: Option<never> = { tag: "none" };

const pureOption = <A>(value: A): Option<A> =>
  some(value);

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === "none") return none;
  if (wrappedValue.tag === "none") return none;

  return some(wrappedFunction.value(wrappedValue.value));
}

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return apOption(pureOption(f), input);
}
```

Read this implementation as follows:

- `pureOption(x)` creates `some(x)`: places a value into the `Option` context.
- `apOption(some(f), some(x))` returns `some(f(x))`.
- `apOption(none, some(x))`, `apOption(some(f), none)`, and `apOption(none, none)` all return `none`.
- `mapOption(input, f)` is literally `pure f <*> input`.

The `none` branches are not "repaired" or replaced with unexpected defaults. This is how the instance preserves context semantics.

### 3.1. A multi-argument application

```ts
const add = (x: number) =>
  (y: number): number => x + y;

const withFirst = apOption(
  pureOption(add),
  some(20),
);
// Option<(y: number) => number>

const result = apOption(withFirst, some(22));
// { tag: "some", value: 42 }

const missing = apOption(withFirst, none);
// { tag: "none" }
```

In this transformation, `add` is a curried pure function, and `Option` determines whether enough data is present to apply it. The laws in the following sections ensure this combination operation behaves consistently in every situation.

## 4. Identity law: applying the identity function does not change the context

Formula:

```text
pure id <*> v ≈ v
```

With `id(x) = x`, `pure id` puts the identity function into the context. Applying it to `v` must not lose the value, produce an error, or alter the structure.

### 4.1. Checking with `Option`

```ts
const id = <A>(value: A): A => value;

const a: Option<number> = some(7);
const b: Option<number> = none;

apOption(pureOption(id<number>), a);
// { tag: "some", value: 7 }

apOption(pureOption(id<number>), b);
// { tag: "none" }
```

Here `id<number>` is a specialization of the generic `id` function to match the type of `Option<number>`.

We can prove this by checking two cases:

1. If `v = some(x)`, then `pure id <*> some(x) = some(id(x)) = some(x)`.
2. If `v = none`, then the result of `apOption` is `none`.

Thus both variants of `Option` preserve their meaning.

### 4.2. Why is this law necessary?

An API can carry the signature `F<(A → B)> → F<A> → F<B>` and still arbitrarily drop values or mutate state during application. If even `pure id <*> v` is not equivalent to `v`, users cannot trust that a neutral transformation step is safe.

**How to spot it:** when inspecting an `ap` implementation, substitute `id` for the inner function and check whether all forms of values in the context retain their original meaning, including empty/error branches.

## 5. Homomorphism law: lifting pure values before or after gives the same result

Formula:

```text
pure f <*> pure x ≈ pure (f x)
```

Both function `f` and value `x` are **pure and outside the context**. Lifting both into the context and then applying must match computing `f(x)` first and wrapping the result once.

### 5.1. Example

```ts
const triple = (n: number): number => n * 3;

const left = apOption(
  pureOption(triple),
  pureOption(7),
);

const right = pureOption(triple(7));

// left  = { tag: "some", value: 21 }
// right = { tag: "some", value: 21 }
```

There is no missing data or error from the two `pureOption` operations, so wrapping upfront must not alter the result.

### 5.2. Design significance

Homomorphism constrains the behavior of `pure` and `ap` on computations that carry no special effects or context. If an `ap` insists on prepending a prefix to a string, incrementing a counter, reordering data, or "swallowing" values even when both inputs were created with `pure`, this law may be violated.

**How to spot it:** pick a pure function `f` and a pure value `x`, and compare `ap(pure(f), pure(x))` against `pure(f(x))`.

## 6. Interchange law: moving a pure argument to the function side

Formula:

```text
u <*> pure y ≈ pure (\f -> f y) <*> u
```

Here, `u : F<(A → B)>` is **a function inside a context**, while `y : A` is a **plain value**.

Left-hand side: take the function from `u` and apply it to the wrapped `y`.

Right-hand side: put **the function "take a function and apply it to y"** into the context, then apply it to the function value inside `u`.

### 6.1. Example with a function inside `Option`

```ts
const plusFive = (n: number): number => n + 5;
const functions: Option<(n: number) => number> =
  some(plusFive);

const y = 10;

const leftInterchange = apOption(
  functions,
  pureOption(y),
);

const applyToY = (f: (n: number) => number): number =>
  f(y);

const rightInterchange = apOption(
  pureOption(applyToY),
  functions,
);

// Both are some(15).
```

If `functions = none`, both sides return `none`. If `functions = some(f)`, both return `some(f(y))`. These two cases cover every `Option` value for this type.

### 6.2. Why doesn't Interchange say "reorder any two effects"?

The interchange law applies when **the right-hand argument is created with `pure y`**. It does not allow arbitrarily swapping two effectful computations, such as two network calls or two file writes.

In an Applicative where effect execution is ordered, you can have:

```text
liftA2 (,) actionA actionB
```

and

```text
liftA2 (flip (,)) actionB actionA
```

These two expressions may yield the same final pair of values while executing effects in opposite orders. **Commutativity of effects is not one of the four basic Applicative laws.**

**How to spot it:** in the interchange equation, check carefully which element is `pure` and which carries a context. If both inputs carry effects, you cannot invoke this law to swap them.

## 7. Composition law: function composition and application composition must agree

Formula:

```text
pure (.) <*> u <*> v <*> w ≈ u <*> (v <*> w)
```

Where:

```text
u : F<(B → C)>
v : F<(A → B)>
w : F<A>

(.) f g x = f (g x)
```

The right-hand side computes `v <*> w` to pass `w` through the function in `v`, then applies the function in `u` to the result. The left-hand side first **composes the two contextual functions** using `(.)`, and then applies that composed function to `w`.

### 7.1. Tracing with concrete values

```text
u = some(double)       -- double : Number → Number
v = some(plusOne)      -- plusOne : Number → Number
w = some(10)

Right-hand side:
u <*> (v <*> w)
= some(double) <*> some(11)
= some(22)

Left-hand side:
pure (.) <*> u <*> v <*> w
= some(double ∘ plusOne) <*> some(10)
= some(22)
```

If any of `u`, `v`, or `w` is `none`, both sides return `none`. How applications are grouped must not alter the meaning of `Option`.

### 7.2. TypeScript example

```ts
const composeNumber = (
  outer: (n: number) => number,
) => (
  inner: (n: number) => number,
) => (value: number): number =>
  outer(inner(value));

const double = (n: number): number => n * 2;
const plusOne = (n: number): number => n + 1;

const u: Option<(n: number) => number> = some(double);
const v: Option<(n: number) => number> = some(plusOne);
const w: Option<number> = some(10);

const leftComposition = apOption(
  apOption(
    apOption(pureOption(composeNumber), u),
    v,
  ),
  w,
);

const rightComposition = apOption(
  u,
  apOption(v, w),
);

// Both are some(22).
```

### 7.3. What does this law allow and forbid?

- Allows **regrouping applications** across type-compatible composition steps.
- Allows reasoning about a pipeline built from pure functions lifted into a context.
- Forbids permuting `u`, `v`, and `w` in arbitrary order.
- Does not prove that callbacks can execute in parallel or immediately; that is decided by the effect model and runtime.

**How to spot it:** write out the types of `u`, `v`, and `w`; if those types cannot be filled in or the order of two functions is swapped, you may have written the composition equation wrong.

## 8. Connection to Functor and `liftA2`

Functor has two laws:

```text
map id fa ≈ fa

map (g ∘ f) fa ≈ map g (map f fa)
```

Applicative provides `map` via `pure` and `ap`:

```text
map f fa = pure f <*> fa
```

The four Applicative laws, together with this compatibility requirement, ensure that the derived `map` behaves properly according to the Functor laws.

A common helper is `liftA2`: lifting a two-argument function onto two contextual values:

```text
liftA2 : (A → B → C) → F<A> → F<B> → F<C>

liftA2 f x y = pure f <*> x <*> y
```

In TypeScript with `Option`:

```ts
function liftA2Option<A, B, C>(
  f: (a: A) => (b: B) => C,
  first: Option<A>,
  second: Option<B>,
): Option<C> {
  return apOption(
    apOption(pureOption(f), first),
    second,
  );
}

const fullName = (first: string) =>
  (last: string): string => first + " " + last;

liftA2Option(
  fullName,
  some("Nguyen"),
  some("An"),
);
// some("Nguyen An")

liftA2Option(
  fullName,
  some("Nguyen"),
  none,
);
// none
```

The laws give semantic grounding for **wrapping a pure function**, **splitting a computation into steps**, and **composing those steps**. They do not need to know upfront whether the inner data types are strings, numbers, or objects.

### 8.1. Applicative differs from Monad in data dependency

With Applicative, the combination structure is chosen upfront: we have `F<A>` and `F<B>` and combine them with a pure function. Checks can be **independent** because deciding the second check does not require the value produced by the first check.

With Monad, `flatMap` has the conceptual form:

```text
flatMap : F<A> → (A → F<B>) → F<B>
```

The computation in the next step can **be chosen based on the `A` result** of the previous step. Applicative is especially clear when designing independent transformations, whereas `flatMap` is needed when a later task depends on data from an earlier task.

Being able to describe independent steps does not mean every Applicative runs in parallel by default. Many instances execute sequentially; parallelism requires checking specific semantics or APIs.

## 9. Applicative for Validation: merging independent check results

An application often needs to validate both **email** and **age** on the same registration. The two checks do not depend on each other's result: if the email is invalid, the user still wants to know that the age is also invalid.

We can create an Applicative with a `Validation` context:

```ts
type Validation<A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> => ({
  tag: "valid",
  value,
});

const invalid = (...errors: string[]): Validation<never> => ({
  tag: "invalid",
  errors,
});

function apValidation<A, B>(
  wrappedFunction: Validation<(value: A) => B>,
  wrappedValue: Validation<A>,
): Validation<B> {
  if (
    wrappedFunction.tag === "invalid" &&
    wrappedValue.tag === "invalid"
  ) {
    return {
      tag: "invalid",
      errors: [
        ...wrappedFunction.errors,
        ...wrappedValue.errors,
      ],
    };
  }

  if (wrappedFunction.tag === "invalid") return wrappedFunction;
  if (wrappedValue.tag === "invalid") return wrappedValue;

  return valid(wrappedFunction.value(wrappedValue.value));
}
```

The `invalid` context holds a list of errors. When both sides fail, `apValidation` **concatenates errors** from the function side first and the argument side second; when both sides are valid, we apply the function and return `valid(result)`.

```ts
const validateEmail = (email: string): Validation<string> =>
  email.includes("@")
    ? valid(email)
    : invalid("Email is missing @");

const validateAge = (age: number): Validation<number> =>
  Number.isInteger(age) && age >= 18
    ? valid(age)
    : invalid("Age must be an integer of 18 or higher");

type Registration = Readonly<{
  email: string;
  age: number;
}>;

const buildRegistration = (email: string) =>
  (age: number): Registration => ({ email, age });

const rejected = apValidation(
  apValidation(
    valid(buildRegistration),
    validateEmail("invalid-email"),
  ),
  validateAge(15),
);

// {
//   tag: "invalid",
//   errors: [
//     "Email is missing @",
//     "Age must be an integer of 18 or higher"
//   ]
// }

const accepted = apValidation(
  apValidation(
    valid(buildRegistration),
    validateEmail("an@example.com"),
  ),
  validateAge(22),
);
// { tag: "valid", value: { email: "an@example.com", age: 22 } }
```

When multiple independent check results are available, Applicative can **accumulate errors** instead of returning only the first error. List concatenation is associative and the empty list is its identity element, forming the basis for the combination laws of the Validation model.

### 9.1. An important distinction: error accumulation is not a mandatory condition of Applicative

A `Result/Either` type that returns only the **first error** can also be a lawful Applicative. On the other hand, `Validation` typically designs `ap` to accumulate errors as just illustrated.

The requirement is that **the specific instance obeys the laws it commits to**. No Applicative law automatically demands that every failure type must merge all errors.

In this `Validation` example, we assume combining error lists preserves order and obeys concatenation associativity. If a non-associative or side-effecting error-merging operation is chosen, reasoning about the laws must be re-examined.

### 9.2. Do not confuse independence with parallel evaluation

Both `validateEmail(...)` and `validateAge(...)` calls in the TypeScript example are **evaluated when passed as arguments** to `apValidation`. Although the model expresses independent checks, the code neither spawns parallel threads nor is necessarily lazy.

When combining real API calls, you must explicitly choose sequential/parallel strategy, retries, cancellation, exception handling, and effect order. Applicative laws do not substitute for operational design.

## 10. Identifying a law-violating `ap`

A function with the right **type signature** can still be wrong in **semantics**.

### 10.1. Counterexample intentionally breaking the Identity law

Suppose someone implements `ap` for `Option` as follows:

```ts
function brokenAp<A, B>(
  _wrappedFunction: Option<(value: A) => B>,
  _wrappedValue: Option<A>,
): Option<B> {
  return none;
}

brokenAp(pureOption(id<number>), some(5));
// none
```

Yet the identity law requires:

```text
pure id <*> some(5) ≈ some(5)
```

We have a counterexample: `none` and `some(5)` are not equivalent. Just one valid counterexample is enough to conclude the instance does not satisfy the full set of laws.

### 10.2. Not every "unusual" outcome is a violation

`Option` stops on a missing value, whereas `Validation` merges multiple errors. That **does not mean either one breaks the laws**: they have different context contracts.

Similarly, `ap` on lists can be designed in multiple ways, such as applying **every function to every element** (Cartesian product), or pairing corresponding positions like `ZipList`. Those semantics require a matching `pure` and must satisfy their respective laws. Do not deduce how a structure's `ap` works from its type name or a single example alone.

### 10.3. Purity and the boundaries of the equations

Formally, the laws speak about **semantic equivalence**. In JavaScript code with external effects, one must also check:

- Does the callback mutate external variables, write logs, or make network calls?
- Does moving an expression from one side to the other change the timing or invocation count of the callback?
- Are values mutable objects or read-only?
- Is comparison based on content, object identity, errors, effect order, or completion time?

With pure functions and immutable data, reasoning is usually simpler. If effects must be represented as data, the exact effect contract of the Applicative instance must be defined rather than comparing only final values.

## 11. How to check the four laws in practice

Before claiming an API is a lawful Applicative, follow these steps:

1. **Identify `F` and the context's meaning.** `none`, `invalid`, or other states must be clearly defined.
2. **Identify `pure` and `ap`.** Do they have the right type signatures, and do they handle every branch of `F`?
3. **Define a sensible equality comparison.** Compare by content/branch/errors, and order if that is part of the semantics.
4. **Test the four laws.** Try simple cases, empty cases, failure cases, and multiple nested functions.
5. **Check assumptions.** Are passed-in functions pure? Is data immutable enough to apply substitutions?
6. **Use property-based testing where appropriate.** Test across many representative values and functions; add formal reasoning when general proof of laws is required.

### 11.1. A small test suite for `Option`

The snippet below uses the definitions of `Option`, `pureOption`, `apOption`, `id`, and `composeNumber` introduced earlier. The `equalOption` function compares the tag and numeric value, not object references:

```ts
function equalOption(
  a: Option<number>,
  b: Option<number>,
): boolean {
  if (a.tag !== b.tag) return false;
  if (a.tag === "none") return true;
  return b.tag === "some" && Object.is(a.value, b.value);
}

const samples: Option<number>[] = [
  none,
  some(-2),
  some(0),
  some(5),
];

const funcs: Option<(n: number) => number>[] = [
  none,
  some((n) => n + 1),
  some((n) => n * 3),
];

const assertLaw = (ok: boolean, label: string): void => {
  if (!ok) throw new Error("Law failed: " + label);
};

// 1. Identity
for (const value of samples) {
  assertLaw(
    equalOption(apOption(pureOption(id<number>), value), value),
    "identity",
  );
}

// 2. Homomorphism
const increment = (n: number): number => n + 1;
assertLaw(
  equalOption(
    apOption(pureOption(increment), pureOption(4)),
    pureOption(increment(4)),
  ),
  "homomorphism",
);

// 3. Interchange
for (const wrappedFn of funcs) {
  const y = 4;
  assertLaw(
    equalOption(
      apOption(wrappedFn, pureOption(y)),
      apOption(
        pureOption((f: (n: number) => number) => f(y)),
        wrappedFn,
      ),
    ),
    "interchange",
  );
}

// 4. Composition
for (const outer of funcs) {
  for (const inner of funcs) {
    for (const value of samples) {
      const leftSide = apOption(
        apOption(
          apOption(pureOption(composeNumber), outer),
          inner,
        ),
        value,
      );
      const rightSide = apOption(
        outer,
        apOption(inner, value),
      );

      assertLaw(
        equalOption(leftSide, rightSide),
        "composition",
      );
    }
  }
}
```

The cases above test both `some` and `none`, along with several typical pure functions. **Finite testing is not a proof for all values and functions**. For `Option`, a complete proof usually examines each `none`/`some` case according to the definition of `apOption` and verifies each equation.

### 11.2. Reading laws from an implementation

When asked to evaluate a new `ap`, one can ask:

| Law | Quick check | Warning signs |
| --- | --- | --- |
| Identity | Does `ap(pure(id), v)` match `v`? | Dropping elements, altering errors, adding gratuitous effects |
| Homomorphism | Does `ap(pure(f), pure(x))` match `pure(f(x))`? | Pure wrapping alters the result or adds behavior |
| Interchange | Does `ap(u, pure(y))` match `ap(pure(f => f(y)), u)`? | Inconsistent handling between contextual functions and pure values |
| Composition | Do both sides of combining `u`, `v`, `w` match? | Inconsistent combination, dropped branches, misordered error merging |

These are questions for **identifying and checking laws**; they do not replace clearly specifying types, equivalence semantics, and the preconditions of an instance.

## 12. Common misconceptions

1. **"Having `pure` and `ap` makes an Applicative."** Not enough: they must also satisfy the four laws and be consistent with `map`.
2. **"Identity is just a Functor law."** Functor has `map id fa = fa`; Applicative has a related but distinct law: `pure id <*> v = v`.
3. **"Homomorphism is the same as identity."** Identity preserves a value already in context; homomorphism compares **lifting two pure values then computing** with **computing first then lifting**.
4. **"Interchange allows swapping two effects."** False: the equation involves `pure y`; commutativity of effects is an extra property.
5. **"Composition allows reordering any functions."** False: the law changes the grouping of composition, still keeping `g` before `f` in `f (g x)`.
6. **"Applicative always runs in parallel."** False: computations may be data-independent while the instance executes sequentially.
7. **"Error-accumulating Validation is the only valid Applicative."** False: other semantics, such as stopping at the first error, can still be lawful.
8. **"Using `map` or `<*>` eliminates side effects."** False: purity and I/O boundaries must be designed separately.
9. **"Both sides of a law must refer to the exact same object."** Not necessarily: what is required is equivalence under the stated semantics, which can mean equal content and error branches.
10. **"Testing a few examples proves the laws hold."** False: examples can find counterexamples, whereas a general proof requires reasoning over all relevant cases.

## 13. Self-check exercises

**Exercise 1 — Fill in the laws.** Write out all four Applicative equations and explain in one sentence the role of `pure` in each law.

**Exercise 2 — Choose the right equation.** Which is the interchange law?

```text
A. pure id <*> v = v
B. u <*> pure y = pure (\f -> f y) <*> u
C. pure f <*> pure x = pure (f x)
D. pure (.) <*> u <*> v <*> w = u <*> (v <*> w)
```

Explain why the right-hand side of the correct answer needs a **function that takes a function**.

**Exercise 3 — Trace by hand.** With `u = some(n => n * 2)`, `v = some(n => n + 1)`, `w = some(5)`, evaluate both sides of the composition law and state the order of operations.

**Exercise 4 — Counterexample.** Given `brokenAp` which always returns `none`, use `v = some(1)` to identify the violated law; explain why the type signature fails to catch the bug.

**Exercise 5 — Applicative and errors.** If both `validateEmail` and `validateAge` return `invalid`, what errors will `apValidation` produce? If error concatenation is replaced with a non-associative merging operation, which law must be re-examined?

**Exercise 6 — Commutativity.** Why can we not automatically conclude `liftA2 (,) actionA actionB` is equivalent to `liftA2 (flip (,)) actionB actionA` when both actions log or perform I/O?

**Exercise 7 — Map and flatMap.** Distinguish combining two independent validation checks with Applicative from using data from the first step to decide whether to run the second step. Which case needs `flatMap`?

**Exercise 8 — Testing laws.** Write `apOption` for `Option`, then test the four laws using `some`, `none`, and two pure numeric functions. Explain why testing only a few values is insufficient for a formal proof.

### Answer hints

- **Exercise 1:** Identity preserves `v`; homomorphism preserves meaning when wrapping pure values; interchange moves a pure argument into the applied function; composition preserves meaning when regrouping contextual functions.
- **Exercise 2:** **B**. `pure (\f -> f y)` holds a function that takes a function `f` and applies it to `y`.
- **Exercise 3:** `v <*> w = some(6)`; then `u` produces `some(12)`. The left-hand side creates `double ∘ plusOne` and applies it to `5`, also yielding `some(12)`.
- **Exercise 4:** The **identity** law: `pure id <*> some(1)` must be `some(1)`, yet `brokenAp` returns `none`.
- **Exercise 5:** The result contains both the email error and the age error in deterministic order. A non-associative merge can break **composition** when regrouping applications.
- **Exercise 6:** Changing the execution order of effects can change logs, write timing, or state; there is no general commutativity law.
- **Exercise 7:** Independent checks fit Applicative. If the later computation depends on the value of the earlier computation, use `flatMap`/Monad or design an explicit dependent structure.
- **Exercise 8:** Finite tests can uncover counterexamples but cannot cover infinitely many values/functions; a structural proof on `Option` must analyze `some` and `none` along with their corresponding combinations.

## Conclusion

The four laws—**identity, homomorphism, interchange, and composition**—specify how `pure` and `<*>` must interact for an Applicative to serve as a reliable generic transformation. Identity preserves the context when applying the identity function; homomorphism preserves the meaning of pure computations; interchange handles a pure argument consistently; and composition ensures composing contextual functions does not alter meaning. These laws form the foundation for combining independent data, writing `liftA2`, building Validators, and refactoring pipelines; when applying them to real applications, always consider purity, error models, effect ordering, and evaluation strategies.
