# Total Functions and Partial Functions

In *functional programming*, the key question is not only "what does a function take and what does it return?" but also **"does the function determine a result for every input in the domain it claims to accept?"** This question distinguishes a **total function** from a **partial function**.

This lesson belongs to the **Functions and Expressions** chapter of the **FUNCTIONAL_PROGRAMMING** module. This knowledge enables clear reasoning about input domains, error branches, termination conditions, and function composition; it also connects to pure functions, immutable data, higher-order functions, and controlling side effects in software design.

After this lesson, learners will be able to:

- Identify input and output domains when evaluating a function's totality.
- Distinguish **a function undefined on certain inputs** from **a function intentionally returning a value representing an error**.
- Turn operations that can fail into explicit APIs using data types and input validation.
- Recognize that **pure functions** and **total functions** are two independent criteria, and that composition requires totality of each step on its corresponding domain.

## 1. Definition Based on the Domain

Suppose we publish a function from an input set **A** to a result set **B**:

\[
f : A \to B
\]

- **Total function:** for **every** \(x \in A\), the function determines **exactly one** result \(f(x) \in B\). When speaking of executable programs, we typically require the computation to **terminate** with a result belonging to the declared output type/domain.
- **Partial function:** the function is only defined on a subset \(D \subseteq A\). For \(x \in A \setminus D\), the function may fail to produce a valid result, raise an exception, or fail to terminate. Standard mathematical notation uses \(f : A \rightharpoonup B\).

Therefore, **whether a function is total or partial depends on the defined input domain**. A formula can be partial on a broad domain, yet total when the domain is properly restricted.

| Mathematical Function | Declared Domain | Total or Partial? | Explanation |
| --- | --- | --- | --- |
| \(f(x)=x^2\) | \(\mathbb{Z} \to \mathbb{Z}\) | Total | Every integer has an integer square. |
| \(g(x)=1/x\) | \(\mathbb{R} \to \mathbb{R}\) | Partial | Undefined at \(x=0\). |
| \(g(x)=1/x\) | \((\mathbb{R}\setminus\{0\}) \to \mathbb{R}\) | Total | \(0\) is excluded from the allowed domain. |
| \(h(x)=\sqrt{x}\) | \(\mathbb{R} \to \mathbb{R}\) | Partial | Does not yield a real number when \(x<0\). |
| \(h(x)=\sqrt{x}\) | \(\mathbb{R}_{\ge 0} \to \mathbb{R}_{\ge 0}\) | Total | Every allowed input has a non-negative real square root. |

**Key point:** you cannot look solely at a function's body to conclude it is total; you need to know **the data domain, preconditions, and result model**.

In programming languages, static types like `number` or `string[]` are ways of describing domains, yet sometimes they are **wider than the domain the algorithm can actually handle**.

## 2. How Do Partial Functions Appear in Programs?

There are several ways a function fails to handle its entire declared domain. Common symptoms include:

| Symptom | Example | Meaning |
| --- | --- | --- |
| Exception (*throw*) | Taking the first element of an empty array and throwing an error | Some inputs do not return a result of the declared type. |
| Business-invalid value | Dividing by \(0\) produces `Infinity`/`NaN` in JavaScript | The machine returns a value, but it does not belong to the intended useful result domain. |
| Non-termination | Recursion without a terminating branch for certain inputs | No finite result is obtained. |
| Unexpected return | Reading `items[0]` from `[]` yields `undefined` | If the signature only promises `T`, the output contract may be violated. |
| Non-exhaustive cases | Missing handling branch for a data variant | Valid inputs exist that lack a contract-compliant result. |

### Example 1: Taking the First Element

```ts
function firstOrThrow<T>(items: readonly T[]): T {
  for (const item of items) {
    return item;
  }

  throw new Error("An empty array has no first element.");
}

firstOrThrow([10, 20]); // 10
firstOrThrow([]);       // throws error
```

The signature `readonly T[] -> T` indicates the function **accepts empty arrays as well**, yet for `[]` it cannot return a `T` value. Under the contract of "normally returning `T`," this is a partial function. TypeScript does not encode exceptions in the return type `T`.

### Example 2: Division by Zero

```ts
const quotient = (a: number, b: number): number => a / b;

quotient(12, 3); // 4
quotient(12, 0); // Infinity in JavaScript
quotient(0, 0);  // NaN in JavaScript
```

Unlike some languages, JavaScript **does not throw an error** on regular numeric division by \(0\). Therefore, the **intended contract** must be stated: if we need *a quotient that is a finite number*, the latter two cases fail the contract. If the contract is merely "return a `number` value under JavaScript semantics," the operation still returns a `number`, including `Infinity` or `NaN`.

This shows that "business-invalid" does **not automatically** mean "undefined in the execution language"; the distinction depends on the chosen result domain.

### Example 3: Non-Terminating Algorithm

```ts
function countdown(n: number): number {
  if (n === 0) return 0;
  return countdown(n - 1);
}

countdown(3);  // reaches 0
countdown(-1); // never reaches 0 under this recursive rule
```

In an idealized computation model, calling `countdown(-1)` continues forever; in actual JavaScript execution, it typically ends with a *stack overflow* error. It does not return a normal function result. Non-integer values, `NaN`, or `Infinity` also invalidate the premise that "it will reach 0."

## 3. Two Design Approaches to Make Totality Explicit

For a partial function, there are two familiar approaches:

1. **Narrow the input domain**: permit only values for which the computation makes sense.
2. **Widen the output domain**: allow either a successful result **or** a value representing inability to compute.

The two approaches can be combined; the right choice depends on whether data is already validated or arrives from outside.

```mermaid
flowchart TD
    A[Operation with invalid inputs] --> B{Contract design}
    B --> C[Narrow the input domain]
    B --> D[Widen the result domain]
    C --> E[NonEmptyArray type]
    D --> F[Option or Result]
    E --> G[Function has valid inputs]
    F --> H[Value has success and failure branches]
    G --> I[Easy-to-reason-about computation]
    H --> I
```

### Approach A: Constrain the Input Domain with Types

For example, instead of allowing any array, accept only **arrays guaranteed to have elements**:

```ts
type NonEmptyArray<T> = readonly [T, ...T[]];

function first<T>(items: NonEmptyArray<T>): T {
  return items[0];
}

const values: NonEmptyArray<number> = [10, 20];
first(values); // 10

// first([]); // Type error in TypeScript at normal call sites.
```

The declared domain of `first` is now `NonEmptyArray<T>`, so taking the first element makes sense for every value in that domain. This is how a partial computation on **all arrays** becomes a total computation on **non-empty arrays**.

In return, data received from APIs, files, or users usually starts as an ordinary array; we must **validate it before asserting it is non-empty**. TypeScript types are checked at compile time and do not validate runtime data automatically. `as`, `any`, external JavaScript, and untrusted data can still bypass type guarantees.

### Approach B: Represent Missing Results with `Option`

If an empty array is a normal input, we can return one of two explicit cases:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  // The loop returns immediately on the first element, if any.
  for (const item of items) {
    return { tag: "some", value: item };
  }

  return { tag: "none" };
}

firstOption([10, 20]); // { tag: "some", value: 10 }
firstOption([]);       // { tag: "none" }
```

Now `firstOption` **returns a defined result for both empty and non-empty arrays**. Note: "no element" is represented as a **value** `none`, rather than causing the function to fail outside its contract.

Using `Option<T>` instead of just `T | undefined` also distinguishes an empty array from an array whose first element **actually has the value `undefined`**.

```ts
function showFirst<T>(result: Option<T>): string {
  if (result.tag === "none") {
    return "Empty list";
  }

  return `First element: ${String(result.value)}`;
}

showFirst(firstOption([5])); // "First element: 5"
showFirst(firstOption([]));  // "Empty list"
```

### Approach C: Return `Result` When Failure Reasons Are Needed

When "cannot process" has **multiple causes**, `Result<T, E>` conveys structured error information:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DivideError =
  | "NON_FINITE_INPUT"
  | "ZERO_DENOMINATOR"
  | "NON_FINITE_RESULT";

function safeDivide(
  numerator: number,
  denominator: number
): Result<number, DivideError> {
  if (!Number.isFinite(numerator) || !Number.isFinite(denominator)) {
    return { ok: false, error: "NON_FINITE_INPUT" };
  }

  if (denominator === 0) {
    return { ok: false, error: "ZERO_DENOMINATOR" };
  }

  const value = numerator / denominator;

  // Two finite operands can still yield Infinity due to numeric overflow.
  if (!Number.isFinite(value)) {
    return { ok: false, error: "NON_FINITE_RESULT" };
  }

  return { ok: true, value };
}

safeDivide(12, 3); // { ok: true, value: 4 }
safeDivide(12, 0); // { ok: false, error: "ZERO_DENOMINATOR" }
```

Under JavaScript's numeric model and assuming both parameters are genuinely `number`, the function above has a `Result` return branch for every case, including `NaN`, infinities, zero denominator, and overflow to infinity.

Neither `Option` nor `Result` makes input data *inherently* more valid. They **move the possibility of failure into the result type**, allowing callers to handle it via the same expression and composition mechanisms as ordinary values.

## 4. How Does Totality Differ from Purity?

These are two distinct axes:

- **Purity** asks: does the result depend only on inputs, and does the function avoid externally observable side effects?
- **Totality** asks: for every input in the declared domain, does the function determine a result and terminate?

| Category | Illustrative Example | Explanation |
| --- | --- | --- |
| **Pure + total** | `n => n * n` on the mathematical integer domain | Always yields a result and alters no external state. |
| **Pure + partial** | Taking the first element with domain = all lists, without a branch for empty lists | Does not need side effects to be partial; simply lacks a case. |
| **Impure + total** | A function reading a shared counter and returning its value, in a model guaranteeing read success | Every input yields a result, yet it depends on external state. |
| **Impure + partial** | A function reading a file and parsing data without handling missing files or malformed content | Both depends on I/O and fails to guarantee a result in every case. |

A clear example showing the independence of the two properties:

```ts
let nextId = 0;

// Side effect: mutates external variable, yet every normal call returns a number.
const allocateId = (): number => {
  nextId += 1;
  return nextId;
};

// Mutates no external state, yet has an input domain that causes an exception.
const requirePositive = (n: number): number => {
  if (n <= 0) throw new Error("Positive number required.");
  return n;
};
```

Evaluating `requirePositive`'s totality also requires checking how `NaN` is handled: `NaN <= 0` is `false`, so the function above returns `NaN`. If the contract requires a **finite positive number**, it must check both `Number.isFinite(n)` and `n > 0`. TypeScript `number` by itself does not guarantee "finite" or "positive."

We must also distinguish **exceptions** from **side effects**. A function can compute purely from its inputs and then throw an exception for invalid cases; it is partial with respect to a normal result contract without necessarily mutating external state. Whether exceptions are treated as an effect depends on how a language models effects; the two concepts should not be conflated.

## 5. Totality in Higher-Order Functions and Composition

FP encourages composing small functions into pipelines. However, **composition does not automatically turn a partial function into a total function**.

Suppose `g: A -> B` and `f: B -> C`. For `f(g(x))` to have a result for every valid `x` in `A`, we need:

1. `g` is defined and terminates on every allowed `x`.
2. Every output of `g` belongs to the domain `f` accepts.
3. `f` is defined and terminates on those outputs.

`f` does not necessarily have to be total on **every** possible value of `B` if `g` only produces a safe subset; however, that contract and invariant must be made explicit.

### `reduce` as a Classic Example

```ts
const add = (a: number, b: number): number => a + b;

[2, 3, 4].reduce(add);    // 9
// [].reduce(add);        // TypeError: empty array with no initial value.

[].reduce(add, 0);        // 0
[2, 3, 4].reduce(add, 0); // 9
```

`reduce(add)` does not work on an empty array. For addition, `0` is the **identity element**: `0 + x = x`. Passing an initial value `0` gives the expression a defined case for empty arrays.

Even so, a `reduce` with `initialValue` is not necessarily total if the **callback** itself throws errors, fails to terminate, or relies on unguaranteed conditions. Similarly, callbacks to `map` or `filter` can be partial functions.

### Chaining Steps That Can Fail

Do not ignore the `Result` error branch when computing the next step. We can build a small higher-order helper to chain computations that can fail:

```ts
function andThen<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok ? next(input.value) : input;
}

function reciprocal(value: number): Result<number, DivideError> {
  return safeDivide(1, value);
}

const half = andThen(
  safeDivide(100, 10), // { ok: true, value: 10 }
  reciprocal            // 1 / 10
);
// { ok: true, value: 0.1 }

const failed = andThen(safeDivide(5, 0), reciprocal);
// { ok: false, error: "ZERO_DENOMINATOR" }
```

`andThen` invokes the next step **only when the previous step succeeded**. The error branch becomes a normal part of the data flow, neither forgotten nor needing exceptions to exit the pipeline. This is also the opening intuition for `flatMap`/`bind`-style operations when learning **Monad**; there is no need yet to treat it as a full Monad definition or conclude a function is total merely because it uses `flatMap`.

**Note:** `andThen` only preserves totality if the callback `next` is total over the values it can receive and the code runs under valid assumptions. It cannot "fix" a non-terminating callback.

**Connection to Functor and lazy evaluation:** a `map`-style operation on `Option`/`Result` introduces the idea of a **Functor**: applying a function to a value inside a context. However, a callback that throws or never halts remains a totality issue. With **lazy evaluation**, errors or non-terminating computations may appear only when the value is demanded; deferring evaluation does not turn a partial computation into a total one.

## 6. Termination Conditions and Recursion

In functional programming, recursion often expresses processing by splitting a problem into smaller cases. To argue that a recursive function is total, one must prove:

- The **base case** is defined.
- **Each recursive step moves closer to the base case** along a decreasing measure.
- **No valid path loops infinitely** or recurses with non-progressing state.

For example, over non-negative integers, the mathematical definition:

\[
S(0) = 0, \qquad S(n) = n + S(n-1)\quad (n>0)
\]

For every \(n \in \mathbb{N}_0\), the number of recursive calls decreases with \(n\) and eventually reaches \(0\); that is a termination argument. If the declared domain were **all integers**, negative numbers would remain unresolved.

In JavaScript/TypeScript, a direct recursive implementation is also constrained by the call stack and finite number types. Therefore, distinguish **total in the mathematical model** from **safe to run for every input size in an actual runtime**. When large inputs must be supported, use loops, controlled reduction structures, or other algorithms after clearly defining domain bounds.

## 7. I/O Boundaries, Expected Errors, and Programming Bugs

Not every operation that can fail should be turned into `Option` or `Result` at every layer.

| Situation | Typically Suitable Approach | Reason |
| --- | --- | --- |
| List can legitimately be empty per business rules | `Option<T>` or `NonEmptyArray<T>` domain | "No element" is an expected state to account for. |
| Input data violates validation rules | `Result<T, ValidationError>` | Callers need a reason to report back or fix inputs. |
| Number division where denominator might be 0 | Constrain denominator or return `Result` | Clarifies the intended result domain. |
| Network calls, file reads | Handle exceptions/rejections at I/O boundaries and map expected errors to typed results when useful | I/O depends on external systems and has multiple failure modes. |
| Internal invariant broken due to a bug | Can *fail fast*, log the error, and fix the root cause | Not every programming bug should be turned into a silently swallowed error value. |

Example orchestrating invariants and side effects with clear boundaries:

```ts
type ServiceError =
  | DivideError
  | "SAVE_FAILED";

async function calculateAndSave(
  total: number,
  count: number,
  saveAverage: (value: number) => Promise<void>
): Promise<Result<number, ServiceError>> {
  const average = safeDivide(total, count);

  if (!average.ok) {
    return average;
  }

  try {
    await saveAverage(average.value);
    return average;
  } catch {
    return { ok: false, error: "SAVE_FAILED" };
  }
}
```

`safeDivide` is the computation part requiring no I/O. `calculateAndSave` is the **side-effecting** part and expresses expected persistence failures via `Result`. A `Promise<Result<...>>` can still fail to terminate if the service hangs, gets canceled, or another error occurs outside the `try` block; **the return type does not universally prove totality** of an I/O operation.

To keep contracts reliable, agree on input validation boundaries, timeout/cancellation rules, and how expected errors are translated at appropriate layers.

## 8. Common Misconceptions

| Claim | Assessment |
| --- | --- |
| "A function with return type `T` always returns `T`." | **False.** It can still throw, loop infinitely, or be called with mistyped runtime data. |
| "A function without side effects is a total function." | **False.** A pure function can still omit a branch for some input or fail to terminate. |
| "Returning `none` means the function is undefined." | **False.** When `none` belongs to the output type, it is a **defined result**. |
| "Just adding `try/catch` makes every function total." | **False.** Issues like non-termination, uncaught errors, and incomplete output contracts remain. |
| "Providing an initial value to `reduce` guarantees totality." | **Insufficient.** The callback and accumulated value domain must also be examined. |
| "TypeScript guarantees JSON data matches the declared type." | **False.** TypeScript types do not automatically validate runtime data. |
| "A function using `Result` can never fail." | **False.** Using a structured return type only makes **modeled failures** explicit. |

## 9. Self-Check

**Question 1.** Look at the two mathematical signatures below. Which one is total?

\[
f:\mathbb{Z}\to\mathbb{Z},\quad f(x)=x+1
\]
\[
g:\mathbb{Z}\to\mathbb{Z},\quad g(x)=10/x
\]

**Answer:** `f` is total on the integers; `g` is partial because it is undefined at \(x=0\) and for many other integers \(10/x\) is not an integer (for example \(x=3\)). You must check **both input and output domains**.

**Question 2.** Is the function below total on `readonly string[]`?

```ts
function longest(items: readonly string[]): string {
  if (items.length === 0) {
    throw new Error("Missing data");
  }

  return items.reduce(
    (best, current) => current.length > best.length ? current : best
  );
}
```

**Answer:** No, because an empty array is a valid input according to the signature yet causes an exception. You can narrow the domain to `NonEmptyArray<string>`, or return `Option<string>` if an empty array is a normal case.

**Question 3.** Why can `safeDivide` returning `Result<number, DivideError>` be considered total for ordinary JavaScript `number` values, yet not prove every program calling it is total?

**Answer:** The function explicitly handles both success and failure cases for the `number` domain. However, a program calling it might still use non-terminating callbacks, depend on I/O, bypass type checks, or misinterpret the `Result`.

**Question 4.** When designing a feature to compute the average price of a group, choose the signature best suited to the requirement: **having zero elements** is a normal situation a user may encounter.

**Suggested Answer:**

```ts
type AverageError = "EMPTY_GROUP" | "NON_FINITE_VALUE";

function average(values: readonly number[]): Result<number, AverageError> {
  if (values.length === 0) {
    return { ok: false, error: "EMPTY_GROUP" };
  }

  if (!values.every(Number.isFinite)) {
    return { ok: false, error: "NON_FINITE_VALUE" };
  }

  const total = values.reduce((sum, value) => sum + value, 0);
  const result = total / values.length;

  if (!Number.isFinite(result)) {
    return { ok: false, error: "NON_FINITE_VALUE" };
  }

  return { ok: true, value: result };
}
```

Because we cannot guarantee the input always has elements, `Result` allows handling the empty case normally. The function also checks non-finite numeric values and overflow results per the chosen contract.

## 10. Checklist When Reading or Designing a Function

Before calling a function "total," verify:

1. **Input domain:** which values are truly permitted? Are there empty arrays, `0`, `null`, `NaN`, out-of-range values, or untrusted data?
2. **Output domain:** what is the normal result? Are values representing errors included in the return type and clearly documented?
3. **All branches:** does every valid input have a return path? Are there exceptions or uncovered branches?
4. **Termination:** for loops/recursion, is there an argument that execution progresses toward termination?
5. **Composition:** does the output of the previous step belong to the valid domain of the next step? Can callbacks fail?
6. **Real-world boundaries:** are runtime data, numeric/stack limits, and I/O handled consistently with the contract?

The primary skill of this lesson is **clarifying the domain and failure cases before composing computations**. When preconditions are expressed via data types, or unsuccessful cases are returned as `Option`/`Result`, processing flows tend to become more readable, testable, and less reliant on hidden assumptions.
