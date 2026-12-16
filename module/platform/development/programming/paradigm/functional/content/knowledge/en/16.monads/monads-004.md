# Left Identity, Right Identity, and Associativity Laws

A **Monad** is not merely a data type with a `flatMap` or `bind` method. What makes Monads useful for reasoning about programs are **three laws**: **left identity**, **right identity**, and **associativity**. They specify how lifting a value into a context and chaining contextual computations must behave consistently with one another.

This lesson belongs to the **Monad** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content focuses on the pure-function model, immutable data, higher-order functions, and composition, while connecting to recursion, lazy evaluation, Functor/Applicative, and controlling side effects in real software.

After this lesson, learners will be able to:

1. State the three Monad laws accurately in `pure`/`flatMap` notation and read them in natural language.
2. Explain the role of each law when refactoring pipelines composed of fallible steps.
3. Verify each law via case analysis for `Option` and `Result`.
4. Understand the relationship between the laws and Kleisli composition, `map`, `flatten`, and Applicative.
5. Distinguish **value equivalence under the model** from reference equality or observable behavior of code with side effects.

## 1. First: What Problem Does a Monad Solve?

An ordinary function transforms a value of type `A` into a value of type `B`:

\[
f : A \rightarrow B
\]

However, many steps in an application do not simply return `B`, but return a **result in a context** `M<B>`:

```text
parseUserId: string → Option<number>
findUser:    number → Option<User>
getEmail:    User   → Option<string>
```

If we use ordinary `map` to call an `Option`-returning function, we can get a nested context:

```text
Option<Option<User>>
```

Instead, we usually want to **chain the steps**, stopping when data is missing and continuing when data is present. Monad provides two conceptual operations:

- `pure` (also called `of`, `return` in some sources): lifts a value `A` into the context `M<A>`.
- `flatMap` (also called `bind`, symbol `>>=`): uses the value `A` inside `M<A>` to select a next computation of type `A → M<B>`, returning `M<B>` instead of `M<M<B>>`.

For a chosen data type `M`:

\[
\operatorname{pure}: A \rightarrow M(A)
\]

\[
\operatorname{flatMap}: M(A)\times(A\rightarrow M(B))\rightarrow M(B)
\]

Intuitive diagram:

```mermaid
flowchart LR
    A["m: M<A>"] --> B["flatMap(m, f)"]
    F["f: A → M<B>"] --> B
    B --> C["M<B>"]
    P["pure(a)"] --> D["M<A>"]
```

The notation `M<A>` is a **conceptual notation**, not implying `M` must be a physical container box. `Option`, `Result`, lists, `Reader`, or `State` can all be different contexts if we define the operations in accordance with the laws.

**Key point:** a structure is only considered a Monad under the definition studied here when `pure` and `flatMap` have the right types **and satisfy all three laws**. Naming a method `bind` cannot substitute for the laws.

## 2. Exact Statement of the Three Monad Laws

Given:

```text
a : A
m : M<A>
f : A → M<B>
g : B → M<C>
```

The following three laws must hold under the notion of **equivalence** chosen for context `M`.

### 2.1. Left Identity

\[
\boxed{\operatorname{flatMap}(\operatorname{pure}(a),f)\ \simeq\ f(a)}
\]

Reading: **Lifting a value into the context and immediately passing it through `f` must be equivalent to calling `f` directly on that value.**

`pure(a)` acts as a **left identity** for computation chaining.

```text
pure(a) ──flatMap(f)──> f(a)

a ──────────f────────> f(a)
```

### 2.2. Right Identity

\[
\boxed{\operatorname{flatMap}(m,\operatorname{pure})\ \simeq\ m}
\]

Reading: **Chaining an existing computation with a step that merely puts its value back into the same context must not change the meaning of the computation.**

`pure` acts as a **right identity**: after `m` has produced a result in `M`, the `pure` step must not add any extra effect or transformation outside the contract.

### 2.3. Associativity

\[
\boxed{
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\ \simeq\
\operatorname{flatMap}\bigl(m,\lambda x.\operatorname{flatMap}(f(x),g)\bigr)
}
\]

Reading: **Chaining three computations with left grouping or right grouping must yield the same meaning**, provided the **dependency order** of the steps remains `m` → `f` → `g`.

```text
Form 1: (m >>= f) >>= g
Form 2:  m >>= (x => f(x) >>= g)
```

Associativity is **not** commutativity. The law does not allow swapping `f` and `g`, nor does it say steps can run in an arbitrary order.

| Law | Short statement | What does it let us do? |
| --- | --- | --- |
| Left identity | `pure(a) >>= f ≃ f(a)` | Add/remove an initial value-wrapping step without changing meaning |
| Right identity | `m >>= pure ≃ m` | Eliminate a redundant "re-wrapping" step |
| Associativity | `(m >>= f) >>= g ≃ m >>= (x => f(x) >>= g)` | Change parenthesization and extract sub-pipelines |

In this lesson, the symbol `≃` **does not default to JavaScript's `===`**. We will explicitly define what equivalence means for each example.

## 3. Building a Self-Contained `Option` Monad

Use TypeScript to represent `Option<T>` with two branches: **has value** and **no value**.

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({
  tag: "none"
});
```

For `Option`, the operation lifting a value into the context is `some`:

```ts
const pureOption = <T>(value: T): Option<T> => some(value);
```

The `flatMap` operation:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}
```

Rule combining the two branches:

| Input | Callback | Result |
| --- | --- | --- |
| `Some(a)` | `f: A → Option<B>` | `f(a)` itself |
| `None` | Callback not called | `None` |

`flatMapOption` **does not pick a default value**, **does not throw on missing data**, and **does not create an extra `Option` layer**.

Example of a business step that can fail:

```ts
const parsePositiveInt = (raw: string): Option<number> => {
  const trimmed = raw.trim();

  if (!/^[0-9]+$/.test(trimmed)) {
    return none<number>();
  }

  const number = Number(trimmed);

  return Number.isSafeInteger(number) && number > 0
    ? some(number)
    : none<number>();
};

const reciprocal = (n: number): Option<number> =>
  n === 0 ? none<number>() : some(1 / n);

const parsed = parsePositiveInt("25"); // Some(25)
const inverse = flatMapOption(parsed, reciprocal); // Some(0.04)
```

`parsePositiveInt` only accepts strings of decimal digits and checks the safe positive integer range; `reciprocal` describes division that can lack a result if given `0`. In this example, both are **pure functions**.

## 4. Proving Left Identity with `Option`

Law:

\[
\operatorname{flatMapOption}(\operatorname{pureOption}(a),f)
\simeq f(a)
\]

Substitute the definition of `pureOption(a)`:

```text
flatMapOption(pureOption(a), f)
= flatMapOption(Some(a), f)
= f(a)
```

Because the `Some(a)` branch of `flatMapOption` **returns the exact result `f(a)`**, both sides are equivalent under observation of the `Option` result.

Example:

```ts
const next = (n: number): Option<string> =>
  n > 0
    ? some(`ID-${n}`)
    : none<string>();

const left = flatMapOption(pureOption(7), next);
const right = next(7);

// left  = Some("ID-7")
// right = Some("ID-7")
```

Even when `next(7)` returns `None`, both sides still return `None`.

**Why does this matter?** If a step starts with an initial value, we are allowed to feed it into a `flatMap` pipeline without changing the meaning:

```ts
const direct = next(7);
const viaMonad = flatMapOption(pureOption(7), next);
```

### Counterexample: An Operation Breaking Left Identity

Suppose a faulty implementation always ignores the callback:

```ts
function brokenFlatMap<A, B>(
  _input: Option<A>,
  _next: (a: A) => Option<B>
): Option<B> {
  return none<B>();
}
```

With `a = 7` and `next(7) = Some("ID-7")`:

```text
brokenFlatMap(Some(7), next) = None
next(7)                     = Some("ID-7")
```

The two sides differ; therefore `brokenFlatMap` cannot be considered a lawful `bind` for the `Option` Monad.

## 5. Proving Right Identity with `Option`

Law:

\[
\operatorname{flatMapOption}(m,\operatorname{pureOption})
\simeq m
\]

Examine **both exhaustive cases** of `Option`.

**Case 1: `m = Some(a)`**

```text
flatMapOption(Some(a), pureOption)
= pureOption(a)
= Some(a)
= m
```

**Case 2: `m = None`**

```text
flatMapOption(None, pureOption)
= None
= m
```

Because `Option` has only two branches, we have checked the full structure of the context under the definition used.

```ts
const present: Option<number> = some(10);
const absent: Option<number> = none<number>();

const presentAgain = flatMapOption(present, pureOption);
// Some(10)

const absentAgain = flatMapOption(absent, pureOption);
// None
```

This is why a **"re-wrapping" step does not change the result**. It must not turn `None` into `Some(defaultValue)` or alter the value inside `Some`.

### Counterexample: Hiding Errors Breaks Right Identity

A faulty example for `Result` is a `bind` that converts every error into `"UNKNOWN"` instead of preserving error information:

```ts
// Pseudocode for a flawed idea, not a lawful Result function:
// badBind(Err("NOT_FOUND"), pure) = Err("UNKNOWN")
// Whereas m = Err("NOT_FOUND").
```

If two errors have different meanings to the user, they are **not equivalent**. Right identity requires that `m >>= pure` **not lose information from `m`**.

## 6. Proving Associativity with `Option`

Recall the formula:

\[
(m \mathbin{>>=} f)\mathbin{>>=}g
\ \simeq\
m\mathbin{>>=}(\lambda x.f(x)\mathbin{>>=}g)
\]

Where `f: A → Option<B>` and `g: B → Option<C>`.

### When `m = None`

**Left-hand side:**

```text
flatMapOption(flatMapOption(None, f), g)
= flatMapOption(None, g)
= None
```

**Right-hand side:**

```text
flatMapOption(None, x => flatMapOption(f(x), g))
= None
```

No callbacks are executed on either side.

### When `m = Some(a)`

**Left-hand side:**

```text
flatMapOption(flatMapOption(Some(a), f), g)
= flatMapOption(f(a), g)
```

**Right-hand side:**

```text
flatMapOption(Some(a), x => flatMapOption(f(x), g))
= flatMapOption(f(a), g)
```

Both sides reduce to the exact same remaining expression. This holds regardless of whether `f(a)` evaluates to `Some(b)` or `None`.

### Concrete Example with Three Steps

```ts
const f = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const g = (id: number): Option<string> =>
  id < 100 ? some(`user-${id}`) : none<string>();

const original: Option<string> = some("12");

const left = flatMapOption(
  flatMapOption(original, f),
  g
);

const right = flatMapOption(
  original,
  raw => flatMapOption(f(raw), g)
);

// Both = Some("user-12")
```

The steps still execute in logical order: take `raw`, perform `f(raw)`, and if that succeeds perform `g(id)`. The law only permits **rearranging the associative parentheses**, without changing data-dependency semantics.

Diagram:

```mermaid
flowchart TD
    M["m: Option<A>"] --> L["LHS: flatMap(m, f)"]
    L --> LG["flatMap(result, g)"]
    M --> R["RHS: flatMap(m, a => ...)"]
    R --> RF["f(a)"]
    RF --> RG["flatMap(f(a), g)"]
    LG --> E["Equivalent result"]
    RG --> E
```

## 7. `Result`: The Laws Preserve Both Success and Failure Paths

With `Result<A,E>`, the context represents a success value or **an error of type `E`**:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A, E>(value: A): Result<A, E> => ({
  ok: true,
  value
});

const err = <A, E>(error: E): Result<A, E> => ({
  ok: false,
  error
});

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : { ok: false, error: input.error };
}
```

Within a given `Result<_,E>` Monad, **the error type `E` is held fixed**, and `pure` is the success branch:

```ts
const pureResult = <A, E>(value: A): Result<A, E> =>
  ok<A, E>(value);
```

Example of a validation chain:

```ts
type ErrorCode = "EMPTY" | "BAD_NUMBER" | "TOO_LARGE";

const parseNumber = (raw: string): Result<number, ErrorCode> => {
  if (raw.trim() === "") return err<number, ErrorCode>("EMPTY");

  const value = Number(raw);

  return Number.isFinite(value)
    ? ok<number, ErrorCode>(value)
    : err<number, ErrorCode>("BAD_NUMBER");
};

const limit = (n: number): Result<number, ErrorCode> =>
  n <= 100
    ? ok<number, ErrorCode>(n)
    : err<number, ErrorCode>("TOO_LARGE");

const result = flatMapResult(
  parseNumber("120"),
  limit
);
// Err("TOO_LARGE")
```

When the input is already `Err`, the callback **does not run** and the error is preserved. When the input is `Ok(a)`, `flatMapResult` calls the callback and **returns the exact callback result**. These two rules suffice to verify the three laws similarly to `Option`.

### Checking Each Law with Errors

**Left identity:**

```text
flatMapResult(Ok(a), f) = f(a)
```

**Right identity:**

```text
flatMapResult(Ok(a), pureResult) = Ok(a)
flatMapResult(Err(e), pureResult) = Err(e)
```

**Associativity:**

- For `Err(e)`, both groupings return `Err(e)` without calling `f` or `g`.
- For `Ok(a)`, both groupings reduce to `flatMapResult(f(a),g)`. If `f(a)` fails, both sides preserve that same error.

That is the basis for reorganizing a `Result` pipeline **without accidentally dropping the error branch**.

**Distinguishing expected errors from exceptions:** `Result` only models the errors we put into type `E`. If a callback throws a JavaScript exception, fails to terminate, or causes uncontracted I/O, the three laws do not automatically guarantee that all runtime behavior matches the pure model.

## 8. Relationship to `map` and `flatten`

One reason Monad builds upon **Functor** knowledge is that `map` can be expressed via `flatMap` and `pure`:

\[
\operatorname{map}(m,f)
=
\operatorname{flatMap}(m,x\mapsto \operatorname{pure}(f(x)))
\]

Example:

```ts
function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return flatMapOption(
    input,
    value => pureOption(f(value))
  );
}
```

If `f` returns an ordinary value `B`, the result is `Option<B>`. If `f` **already returns** `Option<B>`, using `map` produces `Option<Option<B>>`:

```ts
const fromText = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const nested = mapOption(
  some("42"),
  fromText
);
// Option<Option<number>>; Some(Some(42))

const flat = flatMapOption(
  some("42"),
  fromText
);
// Option<number>; Some(42)
```

A related operation is **`flatten`/`join`**, used to merge two context layers:

\[
\operatorname{join}:M(M(A))\rightarrow M(A)
\]

For `Option`:

```ts
const flattenOption = <T>(
  input: Option<Option<T>>
): Option<T> => flatMapOption(input, inner => inner);

flattenOption(some(some(42)));  // Some(42)
flattenOption(some(none<number>())); // None
flattenOption(none<Option<number>>()); // None
```

We have the relation:

\[
\operatorname{flatMap}(m,f)
=
\operatorname{join}(\operatorname{map}(m,f))
\]

In the abstract model, `pure`, `map`, and `join` can also be used to formulate the Monad laws in an equivalent form. Regardless of which API is chosen, the **identity/associativity laws of chaining** remain the foundation for reasoning.

### Comparison with Applicative

| Structure | Typical operations | Expressive capability |
| --- | --- | --- |
| Functor | `map: M<A> × (A→B) → M<B>` | Transform a value inside a context |
| Applicative | `pure`, `ap`, `map2` | Combine multiple contextual computations with a predetermined structure |
| Monad | `pure`, `flatMap` | Choose the next contextual computation **based on the value** of the previous step |

A standard Monad can derive compatible Functor and Applicative behavior, but not every Functor/Applicative permits a lawful `flatMap`. This lesson focuses on the **three Monad laws**, rather than conflating all of these structures.

## 9. The Three Laws and Kleisli Composition

Ordinary composition of two pure functions has types:

```text
f : A → B
g : B → C
g ∘ f : A → C
```

But for **context-returning** functions:

```text
f : A → M<B>
g : B → M<C>
```

We cannot call `g(f(a))` directly, because `g` expects `B` rather than `M<B>`.

**Kleisli composition** chains these functions using `flatMap`:

\[
(g\star f)(a) = \operatorname{flatMap}(f(a),g)
\]

TypeScript example for `Option`:

```ts
function composeKOption<A, B, C>(
  first: (a: A) => Option<B>,
  second: (b: B) => Option<C>
): (a: A) => Option<C> {
  return a => flatMapOption(first(a), second);
}
```

Usage:

```ts
const readId = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const findLabel = (id: number): Option<string> =>
  id <= 99 ? some(`user-${id}`) : none<string>();

const readLabel = composeKOption(readId, findLabel);

readLabel("12");  // Some("user-12")
readLabel("abc"); // None
```

### The Monad Laws Become the Laws of Kleisli Composition

Viewing `pure` as the **identity function**:

- Left identity: `composeKOption(pureOption, f)` has the same meaning as `f`.
- Right identity: `composeKOption(f, pureOption)` has the same meaning as `f`.
- Associativity: `composeKOption(composeKOption(f,g),h)` is equivalent to `composeKOption(f,composeKOption(g,h))`, when types align.

This is one of the richest insights: **Monads turn "context-returning" functions into arrows that can compose consistently.** We can split, combine, or re-parenthesize steps while preserving meaning within the model under consideration.

**Not reordering:** `f` → `g` → `h` still preserves dependency order; the laws only govern grouping and the presence of the identity.

## 10. Lists: The Laws Hold, but the Context Is Multiple Possibilities

For ordinary finite lists, a familiar Monad model is:

```ts
const pureArray = <T>(value: T): T[] => [value];

function flatMapArray<A, B>(
  items: readonly A[],
  f: (value: A) => readonly B[]
): B[] {
  return items.flatMap(value => [...f(value)]);
}
```

Notice that a callback returns **multiple results**. `flatMapArray` concatenates each element's results in **traversal order**:

```ts
const candidates = [1, 2];

const variants = (n: number): readonly number[] =>
  [n, n * 10];

flatMapArray(candidates, variants);
// [1, 10, 2, 20]
```

The laws seen through the list structure:

**Left identity**:

```text
flatMapArray([a], f) = elements of f(a)
```

**Right identity**:

```text
flatMapArray([a,b], x => [x]) = [a,b]
```

**Associativity**: concatenating lists after expanding each element under different groupings still yields an equivalent element sequence, assuming **dense** arrays, pure callbacks, and no data mutation during traversal.

### Important Note About JavaScript Lists

`Array.prototype.flatMap` has JavaScript-specific behaviors, such as **skipping empty slots** (*holes*) in sparse source arrays. Therefore, when stating laws for *lists* in the mathematical model, we should assume lists are ordinary element sequences without holes, effectful proxies/generators, or unexpected mutation.

Counterexample with a sparse array source:

```ts
const sparse = Array<number>(2);
sparse[1] = 7;

// sparse[0] is a hole; this is not a dense list.
const flattened = sparse.flatMap(x => [x]);
// The actual result contains [7], not preserving the hole.
```

This is the difference between the **pure list model** and **runtime Array characteristics**. One should not claim laws for every JavaScript object merely because it has a `flatMap` method.

## 11. `Reader`: The Three Laws as Function Equalities Over an Environment

`Reader<Env, A>` is a **function needing an environment `Env`** to produce a value `A`:

```ts
type Reader<Env, A> = (env: Env) => A;

function pureReader<Env, A>(value: A): Reader<Env, A> {
  return _env => value;
}

function flatMapReader<Env, A, B>(
  input: Reader<Env, A>,
  next: (value: A) => Reader<Env, B>
): Reader<Env, B> {
  return env => next(input(env))(env);
}
```

Mechanism explanation:

1. Upon receiving `env`, compute `input(env)` to obtain `A`.
2. Pass `A` into `next` to choose the **next Reader**.
3. Supply the **same `env`** to that Reader to receive `B`.

Example:

```ts
type Config = Readonly<{
  basePrice: number;
  vatRate: number;
}>;

const readPrice: Reader<Config, number> =
  config => config.basePrice;

const priceWithTax: Reader<Config, number> =
  flatMapReader(
    readPrice,
    price => config => price * (1 + config.vatRate)
  );

priceWithTax({ basePrice: 100, vatRate: 0.1 }); // 110
```

### Deriving Identity and Associativity Laws

**Left identity:**

```text
flatMapReader(pureReader(a), f)(env)
= f(pureReader(a)(env))(env)
= f(a)(env)
```

**Right identity:**

```text
flatMapReader(m, pureReader)(env)
= pureReader(m(env))(env)
= m(env)
```

**Associativity:** both groupings, when run with the same `env`, compute `m(env)`, select `f(a)` and use `env` to get `b`, then select `g(b)` and continue running with `env`. Hence they are equal **in function output for every environment**, assuming pure Readers and callbacks under the model.

`Reader` helps us recognize that **a context need not be a container holding data inside**; it can be a computation awaiting an environment. The laws still use the same `pure`/`flatMap` formula.

## 12. `State`: Laws Preserving State Threading

A deeper example is **State**, representing a computation that takes an input state and returns a **value together with a new state**:

```ts
type State<S, A> = (state: S) => readonly [A, S];
```

We define:

```ts
function pureState<S, A>(value: A): State<S, A> {
  return state => [value, state];
}

function flatMapState<S, A, B>(
  input: State<S, A>,
  next: (value: A) => State<S, B>
): State<S, B> {
  return initialState => {
    const [value, nextState] = input(initialState);
    return next(value)(nextState);
  };
}
```

For `State`, the crucial point is **passing the resulting state of the previous step** into the next step. Accidentally giving `initialState` to both steps breaks the laws and state-threading semantics.

Example of a counter-incrementing computation:

```ts
const increment: State<number, number> = count =>
  [count, count + 1];

const program: State<number, string> =
  flatMapState(
    increment,
    first => flatMapState(
      increment,
      second => pureState<number, string>(
        `trước=${first}, sau-lần-1=${second}`
      )
    )
  );

program(0);
// ["trước=0, sau-lần-1=1", 2]
```

**General proof by executing on state:**

- `pureState(a)(s)` returns `[a,s]`; therefore **left identity** alters neither the data nor the state received by `f(a)`.
- `flatMapState(m,pureState)(s)` runs `m(s)` to get `[a,s1]`, after which `pureState(a)(s1)` returns `[a,s1]`; that is **right identity**.
- For **associativity**, both groupings thread state along the sequence `s0 → s1 → s2 → s3`, corresponding to `m`, `f`, `g`. They neither duplicate nor skip any state step.

If comparing `State` values with `===` in JavaScript, two functions constructed by two expressions will usually not be equal by reference identity. The appropriate equivalence here is **same behavior on all permitted input states**, within the pure-function model.

## 13. Relationship to Recursion and Lazy Evaluation

`flatMap` can make chains of computations very readable, yet it **does not prove a program terminates**.

```ts
const never = (n: number): Option<number> => never(n);

// This function does not terminate normally in the model; real runtimes
// usually report a stack overflow when called.
```

If `never` is placed in a branch executed by `flatMapOption`, the whole pipeline may produce no result. Monad laws are typically stated for functions within the chosen model's scope; one must not infer that merely returning `Option` makes every computation **total**.

We must also distinguish **eager** and **lazy evaluation**:

```ts
const fromValue = flatMapOption(
  some(10),
  value => some(value + 1)
);
```

In JavaScript, arguments passed to `flatMapOption` are evaluated eagerly. With `Option` in the example, the `next` branch only runs if `input` is `Some`; if `input` is `None`, the callback does not run. However, expressions **producing the argument values** already ran before entering `flatMapOption`.

A thunk defers the **body** of the computation:

```ts
const delayed = () => flatMapOption(
  some(10),
  value => some(value + 1)
);

// Creating delayed does not run the function body yet.
// Only delayed() executes the computation chain.
```

**Call by need** shares results, whereas an ordinary thunk may re-execute on every call. A Monad having a `flatMap` operation does not determine whether it is eager, lazy, or memoized. The laws must be interpreted within the corresponding evaluation model and permitted observations.

## 14. Side Effects and Limits of "Equality"

The three Monad laws are often used to **rewrite a program without changing its meaning**. However, we must specify what the **observed meaning** is.

### 14.1. Two Identical Results Do Not Imply Same Reference

```ts
const x = some({ id: 1 });
const y = some({ id: 1 });

// x === y is false because they are two distinct objects.
// Yet the two values can be equivalent as data structures.
```

For pure `Option` or `Result`, the laws usually compare **branch and content**, without requiring newly allocated objects to share identity.

### 14.2. Logging, I/O, and Timing Can Change Observations

```ts
let calls = 0;

const effectful = (n: number): Option<number> => {
  calls += 1;
  return some(n + 1);
};
```

In very simple examples, both sides of a law might call `effectful` once and return identical values. However, with **an effectful Monad implementation or context** and details like execution timing, evaluation counts, or caching, the "equivalence" relation must specify **which observations are valid** and **how computations are modeled**.

In particular, **never use pure Monad laws to arbitrarily delete, duplicate, swap, or parallelize I/O instructions**. Associativity is not a license to reorder effects: `m`, `f`, and `g` still have a dependency order.

### 14.3. Caution When Treating `Promise` as a Monad

One can write chaining for asynchronous results:

```ts
const flatMapPromise = <A, B>(
  input: Promise<A>,
  next: (value: A) => Promise<B>
): Promise<B> => input.then(next);

const purePromise = <T>(value: T): Promise<T> =>
  Promise.resolve(value);
```

Their types and shapes resemble `pure`/`flatMap`. Within the scope of **observing settled values** and suitable assumptions, they evoke intuition for the three laws.

Yet with **real JavaScript Promises**, task creation/start, microtask ordering, Promise identity, logging, and rejections are observable. `Promise.resolve(x)` may create or reuse a Promise depending on the input, `.then()` creates a new Promise, and the executor of `new Promise(...)` runs immediately upon construction. Therefore, one should not claim that every Promise expression rewritten according to Monad laws preserves **all** observable runtime behavior.

For asynchronous tasks with effects, some libraries use **`Task`/thunks returning Promises** to describe starting a task rather than holding an already-started Promise. Even then, equivalence, cancellation management, timeouts, and effect ordering must still be explicitly defined.

## 15. How Do the Monad Laws Guide Refactoring?

Suppose a pipeline validates an identifier and looks up an email:

```ts
type User = Readonly<{ id: number; email: string }>;

const findUser = (id: number): Option<User> =>
  id === 7
    ? some({ id: 7, email: "user@example.test" })
    : none<User>();

const getEmail = (user: User): Option<string> =>
  user.email.length > 0
    ? some(user.email)
    : none<string>();
```

### Version 1: Nested `flatMap`

```ts
const original = flatMapOption(
  flatMapOption(parsePositiveInt("7"), findUser),
  getEmail
);

// Some("user@example.test")
```

### Version 2: Regrouped via Associativity

```ts
const regrouped = flatMapOption(
  parsePositiveInt("7"),
  id => flatMapOption(findUser(id), getEmail)
);

// Some("user@example.test")
```

If the component functions are pure and `Option` obeys the three laws, we can **prove the two expressions are equivalent**. Changing parentheses can help:

- Extract `id => flatMapOption(findUser(id), getEmail)` into a separate function.
- Reuse steps in another flow.
- Write unit tests for each processing segment.
- Move from deeply nested syntax to linear readability while preserving the error contract.

Using Kleisli composition:

```ts
const findEmail = composeKOption(findUser, getEmail);
const fromInput = composeKOption(parsePositiveInt, findEmail);

fromInput("7");   // Some("user@example.test")
fromInput("bad"); // None
```

Operations **adding/removing identity** are also valid:

```ts
const direct = getEmail({ id: 7, email: "user@example.test" });

const withLeftUnit = flatMapOption(
  pureOption<User>({ id: 7, email: "user@example.test" }),
  getEmail
);

// direct and withLeftUnit are equivalent in Option content.
```

```ts
const source = parsePositiveInt("7");
const withRightUnit = flatMapOption(source, pureOption);

// source and withRightUnit are equivalent in Option content.
```

**Do not refactor blindly:** if the code has throwing callbacks, side effects, or unintended data mutation, re-check the law assumptions and observation goals. Laws are **a basis for reasoning**, not a guarantee that runtime semantics can be ignored.

## 16. Testing the Three Laws with Sample Data

Law verification exercises have two levels:

1. **Reasoning from the definitions** of `pure`/`flatMap` to prove for all cases within the model.
2. **Sample data testing** or property-based testing to catch implementation bugs.

Example checking `Option<number>` with pure functions:

```ts
const eqOptionNumber = (
  left: Option<number>,
  right: Option<number>
): boolean =>
  left.tag === right.tag &&
  (
    left.tag === "none" ||
    (
      right.tag === "some" &&
      Object.is(left.value, right.value)
    )
  );

const identity = (n: number): Option<number> => some(n);

const plusOne = (n: number): Option<number> => some(n + 1);
const onlyEven = (n: number): Option<number> =>
  n % 2 === 0 ? some(n * 2) : none<number>();

const samples: readonly Option<number>[] = [
  none<number>(),
  some(-2),
  some(0),
  some(3)
];

const plainSamples = [-2, 0, 3];

for (const a of plainSamples) {
  // Left identity law.
  if (!eqOptionNumber(
    flatMapOption(pureOption(a), plusOne),
    plusOne(a)
  )) {
    throw new Error("Left identity failed");
  }
}

for (const m of samples) {
  // Right identity law.
  if (!eqOptionNumber(
    flatMapOption(m, identity),
    m
  )) {
    throw new Error("Right identity failed");
  }

  // Associativity law.
  const left = flatMapOption(
    flatMapOption(m, plusOne),
    onlyEven
  );

  const right = flatMapOption(
    m,
    n => flatMapOption(plusOne(n), onlyEven)
  );

  if (!eqOptionNumber(left, right)) {
    throw new Error("Associativity failed");
  }
}
```

`identity` here has type `number → Option<number>` and plays the role of `pure` **on the number domain**. The comparison function `eqOptionNumber` only serves the example with numeric contents; for objects, lists, Reader, or State, an **appropriate notion of equality** is needed (structural comparison or running with the same inputs).

**A few test samples are not a general proof.** When using property-based testing, generate values and **pure, terminating** functions within the domain of interest, while testing branches such as `None`, `Err`, boundary numbers, and edge cases aligned with the contract.

## 17. Common Misconceptions

| Claim | Accurate explanation |
| --- | --- |
| "A Monad is a box holding a value." | Only a limited intuition; `Reader` and `State` describe computations depending on an environment or state. |
| "Just having a function named `flatMap` makes a Monad." | You need `pure`, matching types, and satisfaction of **all three laws**. |
| "Left identity lets you delete any initial step." | It only allows replacing `flatMap(pure(a), f)` with `f(a)` under suitable semantics. |
| "Right identity means errors can be replaced with defaults." | No; `m >>= pure` must preserve the meaning of `m`, including missing/error branches. |
| "Associativity lets you swap the positions of two computations." | No; it only changes grouping, keeping dependency order `m` → `f` → `g`. |
| "Equal results mean two objects are `===`." | No; the laws usually check value/structural equality or observable semantics. |
| "Monads automatically make every callback pure and safe." | No; callbacks can throw errors, fail to terminate, or create side effects. |
| "Monad and Applicative are identical." | Applicative combines along a predetermined structure; Monad can pick the next step based on the previous value. |
| "Using `flatMap` makes code run faster." | No; cost depends on context, evaluation strategy, and data. |
| "A Promise is a lazy computation." | Not by default; many tasks have already started when the Promise is created. |
| "The laws let you swap I/O operations." | No; effect ordering must be considered according to the context's semantics. |
| "`Result` guarantees every runtime error becomes `Err`." | No; only explicitly encoded errors are covered, not all exceptions, timeouts, or system failures. |

## 18. Self-Check Exercises and Solutions

### Exercise 1. Name the Law

Given `x: A`, `m: M<A>`, `f: A → M<B>`, `g: B → M<C>`. Name each equation:

```text
(a) flatMap(pure(x), f) ≃ f(x)

(b) flatMap(m, pure) ≃ m

(c) flatMap(flatMap(m, f), g)
    ≃ flatMap(m, x => flatMap(f(x), g))
```

**Answer:** `(a)` left identity, `(b)` right identity, `(c)` associativity.

### Exercise 2. Why Does `None` Not Call the Callback?

```ts
let calls = 0;

const result = flatMapOption(none<number>(), n => {
  calls += 1;
  return some(n * 2);
});
```

**Answer:** The `none` branch of `flatMapOption` returns `None` immediately without calling the callback; `calls === 0`. Using a counter variable here is only for observation, whereas standard Monad laws should be stated in a model appropriate for effects.

### Exercise 3. Checking Left Identity

```ts
const f = (n: number): Option<string> =>
  n > 0 ? some(`N-${n}`) : none<string>();
```

Compute:

```text
flatMapOption(pureOption(2), f)
f(2)
```

**Answer:** Both are `Some("N-2")`. For `-1`, both are `None`, so the law holds not only on the success branch.

### Exercise 4. Checking Right Identity with `Result`

Given `m = Err("NOT_FOUND")` and `pureResult(x) = Ok(x)`. What is the result of `flatMapResult(m, pureResult)`?

**Answer:** Still `Err("NOT_FOUND")`; the error branch is preserved. If an implementation changes the error to `"UNKNOWN"`, it violates right identity under semantics that distinguish error codes.

### Exercise 5. Re-parenthesizing via Associativity

Transform:

```ts
flatMapOption(
  flatMapOption(some("18"), parsePositiveInt),
  reciprocal
)
```

into the right-associated grouping.

**Answer:**

```ts
flatMapOption(
  some("18"),
  raw => flatMapOption(
    parsePositiveInt(raw),
    reciprocal
  )
)
```

Both yield `Some(1/18)` under JavaScript numeric semantics for the sample data (without needing exact identity to mathematical rational numbers).

### Exercise 6. Why Can't `flatMap` Be Replaced by `map`?

Given `parsePositiveInt: string → Option<number>`, when calling:

```ts
mapOption(some("18"), parsePositiveInt)
```

what is the result type?

**Answer:** `Option<Option<number>>`. Using `flatMapOption` yields `Option<number>` because it **does not keep an extra Option layer**.

### Exercise 7. Analyzing Order in `State`

With:

```ts
const increment: State<number, number> =
  count => [count, count + 1];
```

Predict `flatMapState(increment, first => pureState<number, number>(first))(0)`.

**Answer:** `[0, 1]`: `increment(0)` returns value `0` and state `1`, then `pureState(0)` keeps state `1` unchanged. This is an example of right identity.

### Exercise 8. Choosing the Appropriate Composition Form

A system has two steps:

```text
readCustomerId: Request → Result<CustomerId, Error>
loadOrders:     CustomerId → Result<Order[], Error>
```

Can we use `map2` on two independent results, or do we need `flatMap`?

**Answer:** `loadOrders` needs the `CustomerId` value to be called, so the next step **has a data dependency** on the previous step; `flatMap`/bind or explicit sequential orchestration is the natural choice. You cannot produce the result of `loadOrders(id)` before having `id`.

## 19. Checklist When Applying the Monad Laws

Before using the laws to design or refactor, check:

1. **What is the context?** `Option`, `Result<E>`, Array, Reader, State, or another type?
2. **What does the unit `pure` do?** How does it lift a value into context without adding behavior outside the defined unit semantics?
3. **What does `flatMap` do?** On missing/error/empty values, how does it handle them; when a value is present, does it return the right next computation?
4. **Does left identity hold?** Is `flatMap(pure(a), f)` equivalent to `f(a)` for all valid cases?
5. **Does right identity hold?** Does `flatMap(m, pure)` preserve both values and status/error branches?
6. **Does associativity hold?** Do both groupings of `m`, `f`, `g` preserve ordering and semantics?
7. **In what sense are we comparing?** Value, structure, state, error info, or effect observations?
8. **Where are side effects?** Are there logs, I/O, mutation, throws, async, caching, or cancellation mechanisms?
9. **What about termination and evaluation?** Are there non-terminating loops/recursion, lazy vs. eager operations, and result-consumption conditions?
10. **Is it the right problem?** When computations are independent, Applicative/Validation can be clearer; when later steps depend on earlier data, `flatMap` is useful.

**Conclusion:** The three laws—**left identity, right identity, and associativity**—make `pure` and `flatMap` consistent tools for composing contextual computations. They guarantee that **adding a unit does not change meaning** and **regrouping does not alter the dependency flow**—within a model with clear equivalence rules. When bringing these laws to JavaScript/TypeScript or systems with I/O, you must continue examining purity, immutable data, evaluation strategies, and effects to choose truly safe transformations.
