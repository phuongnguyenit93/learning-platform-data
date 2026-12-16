# Lifting Multi-Parameter Functions with map2 or Equivalent Operations

In functional programming, a regular function can combine two values:

```ts
const add = (a: number, b: number): number => a + b;

add(10, 20); // 30
```

But what happens if both inputs **reside inside a context**? For instance, we have `Option<number>` for two values that may be absent, `Result<number, Error>` for two checks that may fail, or two `Promise`s representing asynchronous results. We cannot pass those structures into `add` as if they were plain `number`s.

**Applicative** provides a general way to **lift multi-parameter functions** onto inputs in the same kind of context. Common APIs include **`map2`**, **`liftA2`**, **`ap`/`<*>`**, and `mapN` variants. The key point: the computation structure specifies upfront which inputs are needed; how they are combined is expressed by a plain function.

This lesson belongs to the **Applicative** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation to practical problems such as form validation, combining potentially missing data, and aggregating asynchronous tasks. We will also distinguish Applicative from **Functor** and **Monad**, especially when reasoning about side effects, independence, and evaluation order.

## 1. The problem: `map` takes one input, `map2` takes two inputs

For a context `F`, the Functor `map` operation has the conceptual shape:

\[
\operatorname{map} : (A\to B)\to F(A)\to F(B)
\]

It lifts a **single-input** function `A → B` to apply to a value `F<A>`.

```text
double:       number    ──────→ number
map(double):  F<number> ──────→ F<number>
```

If a function needs **two** parameters, we want:

\[
\operatorname{map2} : (A\times B\to C)\to F(A)\to F(B)\to F(C)
\]

The `×` sign denotes a pair of inputs. In a TypeScript API, we typically write:

```ts
map2(fa, fb, (a, b) => makeResult(a, b))
```

`map2` takes:

1. A value of type `F<A>`.
2. A value of type `F<B>`.
3. A plain combining function `(a: A, b: B) => C`.

The result is **`F<C>`**. The two inner values can have **different types** (`string` and `number`, for example).

Business example:

```ts
type Person = Readonly<{ name: string; age: number }>;

const createPerson = (
  name: string,
  age: number
): Person => ({ name, age });
```

`createPerson` is pure and returns new data. The goal is to reuse this exact function when `name` and `age` live inside `Option`, `Result`, or another context, while **the context itself decides how to combine them**.

| Context `F` | Typical meaning of `map2` | Result when conditions are not met |
| --- | --- | --- |
| `Option` | Combine only when both values are present | `None` if any input is `None` |
| Fail-fast `Result` | Combine if both steps succeed | `Err` if a step fails, following error-priority rules |
| Error-accumulating `Validation` | Combine when both are valid | Collects errors from both sides |
| `Promise` | Combine when both tasks succeed | Rejected promise when a failure occurs |
| List with combination semantics | Combines each element of one list with each element of the other | Empty array if either side is empty |

These are **specific interpretations**, meaning not every `F` must behave like `Option`.

## 2. What does Applicative add beyond Functor?

Functor enables mapping:

```text
F<A>  --map(f)--> F<B>
```

Applicative adds the ability to place **a function inside a context** and apply it to **an argument also inside the context**:

\[
\operatorname{ap}:F(A\to B)\to F(A)\to F(B)
\]

And an operation to put a plain value into the context:

\[
\operatorname{pure}:A\rightarrow F(A)
\]

In Haskell, `pure` and application `<*>` are the core operations of `Applicative`. For familiar contexts, `map2` (or `liftA2`) can be expressed in terms of them. Notably, **`pure` depends on the context**: `Some(x)` for `Option`, `Ok(x)` for `Result`, a fulfilled task for `Promise`, etc.

An intuitive diagram:

```mermaid
flowchart LR
    A["F<A>"] --> X["map2(f)"]
    B["F<B>"] --> X
    F["f: (A, B) → C"] --> X
    X --> C["F<C>"]
```

**Applicative is useful when the computations producing the inputs are chosen beforehand**, and what remains is combining those results. Those computations can all be important, yet the **structure** itself does not need to change based on a received value.

**It does not equate to parallel processing.** Applicative expresses **combination structure**; whether execution is parallel, sequential, eager, or lazy depends on the context and implementation.

## 3. Building `map2Option` from scratch

We represent `Option<T>` using a discriminated union. This expresses "has a value" or "has no value" without throwing exceptions:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });
```

A `map2` matching `Option` semantics:

```ts
function map2Option<A, B, C>(
  first: Option<A>,
  second: Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  if (first.tag === "none" || second.tag === "none") {
    return none<C>();
  }

  return some(combine(first.value, second.value));
}
```

Using it with a multi-parameter function:

```ts
const maybeName: Option<string> = some("An");
const maybeAge: Option<number> = some(24);

const person = map2Option(
  maybeName,
  maybeAge,
  createPerson
);
// Some({ name: "An", age: 24 })

const missingAge: Option<number> = none<number>();

const unavailable = map2Option(
  maybeName,
  missingAge,
  createPerson
);
// None
```

In the `Some/Some` case, `combine` is called only **once**. If either is `None`, the combining function does not run because there are not enough input values.

### Reasoning across all four cases

| Input 1 | Input 2 | `map2Option` |
| --- | --- | --- |
| `Some(a)` | `Some(b)` | `Some(combine(a,b))` |
| `Some(a)` | `None` | `None` |
| `None` | `Some(b)` | `None` |
| `None` | `None` | `None` |

Since `Option` has only two branches, these four cases completely describe the behavior of combining two values. `map2Option` **does not decide a fallback value** when data is missing; a default policy requires a separate function like `getOrElse`.

### Price formatting example

```ts
const formatPrice = (
  amount: number,
  currency: string
): string => `${amount} ${currency}`;

const price: Option<number> = some(150);
const currency: Option<string> = some("VND");

const label = map2Option(price, currency, formatPrice);
// Some("150 VND")
```

The result preserves the **presence/absence context** while transforming **two input types** into another result type. This is where `map2` is more useful than plain `map` when both parameters live in a context.

## 4. From `map` and `ap` to `map2`: the role of currying

Suppose we have a two-parameter function:

```ts
const multiply = (a: number, b: number): number => a * b;
```

We can **curry** it into a function taking the first parameter and returning a function taking the second:

```ts
const multiplyCurried =
  (a: number) => (b: number): number => multiply(a, b);
```

In type form:

```text
multiply:        (A, B) → C
multiplyCurried: A → (B → C)
```

For `Option`, first define `map`:

```ts
function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return option.tag === "some"
    ? some(transform(option.value))
    : none<B>();
}
```

Then define `ap`: the first argument holds **a function**; the second holds **a value**.

```ts
function apOption<A, B>(
  fnOption: Option<(value: A) => B>,
  valueOption: Option<A>
): Option<B> {
  return map2Option(
    fnOption,
    valueOption,
    (fn, value) => fn(value)
  );
}
```

Given `mapOption` and `apOption`, we lift a two-parameter function step by step:

```ts
const left: Option<number> = some(3);
const right: Option<number> = some(7);

const partiallyApplied = mapOption(
  left,
  (a: number) => (b: number) => multiply(a, b)
);
// partiallyApplied: Option<(b: number) => number>

const result = apOption(partiallyApplied, right);
// result: Some(21)
```

And we can write it directly:

```ts
const direct = map2Option(left, right, multiply);
// Some(21)
```

Both approaches are equivalent in value under the defined `Option` semantics, assuming a pure, terminating combining function.

### General formula

For an Applicative `F`, the familiar mathematical form is:

\[
\operatorname{liftA2}(f,fa,fb)
=
\operatorname{pure}(\operatorname{curry}(f))
\mathbin{<*>} fa \mathbin{<*>} fb
\]

Another way to write it with `map`:

\[
\operatorname{map2}(fa,fb,f)
=
\operatorname{ap}(\operatorname{map}(fa,\operatorname{curry}(f)),fb)
\]

In TypeScript, choosing parameter order `(fa, fb, f)` or `(f, fa, fb)` is an API design decision; the essence of **lifting a two-parameter function onto two contextual inputs** remains unchanged.

For `Option`, `pureOption` simply needs:

```ts
const pureOption = <T>(value: T): Option<T> => some(value);
```

Writing `apOption` directly in terms of `map2Option` as above illustrates the relationship between the operations, rather than presenting an independent minimal basis for all operations. In real libraries, `pure`/`ap` may be chosen as the basis and `map2` **derived** from them.

## 5. Lifting three, four, or more parameters

The idea does not stop at `map2`. A record-constructing function requiring three fields can be lifted using `map3`, or by chaining `map` and `ap`.

Example:

```ts
type Product = Readonly<{
  name: string;
  quantity: number;
  currency: string;
}>;

const createProduct = (
  name: string,
  quantity: number,
  currency: string
): Product => ({ name, quantity, currency });
```

We can define `map3Option` from the operations already learned:

```ts
function map3Option<A, B, C, D>(
  first: Option<A>,
  second: Option<B>,
  third: Option<C>,
  combine: (a: A, b: B, c: C) => D
): Option<D> {
  const firstStep = mapOption(
    first,
    a => (b: B) => (c: C) => combine(a, b, c)
  );

  const secondStep = apOption(firstStep, second);

  return apOption(secondStep, third);
}
```

Usage:

```ts
const product = map3Option(
  some("Pen"),
  some(2),
  some("VND"),
  createProduct
);
// Some({ name: "Pen", quantity: 2, currency: "VND" })
```

If any input is `None`, the result remains `None`, following `Option` semantics. For a large number of fields, libraries often provide `mapN`, `tuple`, `struct`, `sequence`, or `traverse` to collect multiple contextual computations.

**Trade-off:** `map3`, `map4`, ... are very readable for fixed fields; many nested `ap` calls reflect generality but can complicate types and syntax. Choose a representation that clarifies field names, order, and error branches.

## 6. `map2Result`: choosing the fail-at-first-error rule

`Option` only knows present/absent; `Result` also preserves **the reason for failure**.

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const ok = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const err = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});
```

A common combination rule is **fail-fast**, prioritizing the error of the first input over the second:

```ts
function map2Result<A, B, C, E>(
  first: Result<A, E>,
  second: Result<B, E>,
  combine: (a: A, b: B) => C
): Result<C, E> {
  if (!first.ok) {
    return err<C, E>(first.error);
  }

  if (!second.ok) {
    return err<C, E>(second.error);
  }

  return ok<C, E>(combine(first.value, second.value));
}
```

Example combining parsed data results:

```ts
type InputError = "NAME_MISSING" | "AGE_INVALID";

const validName: Result<string, InputError> =
  ok<string, InputError>("An");

const validAge: Result<number, InputError> =
  ok<number, InputError>(24);

map2Result(validName, validAge, createPerson);
// Ok({ name: "An", age: 24 })

const badName: Result<string, InputError> =
  err<string, InputError>("NAME_MISSING");

const badAge: Result<number, InputError> =
  err<number, InputError>("AGE_INVALID");

map2Result(badName, badAge, createPerson);
// Err("NAME_MISSING") per first-error priority rule.
```

**Distinguish two points in time:** `map2Result` only inspects two **already constructed `Result` values**. If you write `map2Result(validateName(rawName), validateAge(rawAge), createPerson)` in JavaScript, both validation functions **are called to produce the arguments before entering `map2Result`**. Therefore "fail-fast" here means **picking the first error result**, not automatically "not running the second computation." If computations have side effects or high cost, call-site organization must be handled separately.

Fail-fast `Result` fits when reporting one prioritized error; for forms that need to report **all independent errors**, different semantics are needed.

## 7. `map2Validation`: accumulating errors from multiple independent fields

Suppose the user enters a name and age, and we want to display **both errors at once**. This is a classic Applicative example because validating the name **does not need to know** the age validation result and vice versa.

We represent a success state or a collection of errors:

```ts
type ErrorList = readonly [string, ...string[]];

type Validation<T> =
  | Readonly<{ tag: "valid"; value: T }>
  | Readonly<{ tag: "invalid"; errors: ErrorList }>;

const valid = <T>(value: T): Validation<T> => ({
  tag: "valid",
  value
});

const invalid = <T>(message: string): Validation<T> => ({
  tag: "invalid",
  errors: [message]
});
```

Define `map2Validation` handling all four cases:

```ts
function map2Validation<A, B, C>(
  first: Validation<A>,
  second: Validation<B>,
  combine: (a: A, b: B) => C
): Validation<C> {
  if (first.tag === "invalid" && second.tag === "invalid") {
    return {
      tag: "invalid",
      errors: [
        first.errors[0],
        ...first.errors.slice(1),
        ...second.errors
      ]
    };
  }

  if (first.tag === "invalid") {
    return { tag: "invalid", errors: first.errors };
  }

  if (second.tag === "invalid") {
    return { tag: "invalid", errors: second.errors };
  }

  return valid(combine(first.value, second.value));
}
```

Error messages are **concatenated left to right**. List concatenation is **associative**, so error accumulation scales cleanly to multiple inputs with consistent rules. The error list uses a non-empty tuple so an `invalid` state genuinely contains at least one error.

Validation example:

```ts
function validateName(raw: string): Validation<string> {
  const name = raw.trim();

  return name.length > 0
    ? valid(name)
    : invalid<string>("Name cannot be empty");
}

function validateAge(raw: string): Validation<number> {
  const age = Number(raw);

  return raw.trim() !== "" &&
    Number.isSafeInteger(age) &&
    age >= 18
      ? valid(age)
      : invalid<number>("Age must be an integer of 18 or higher");
}

const input = map2Validation(
  validateName(" "),
  validateAge("abc"),
  createPerson
);

// Invalid([
//   "Name cannot be empty",
//   "Age must be an integer of 18 or higher"
// ])
```

Differences from `map2Result`:

| Both inputs invalid | Fail-fast `Result` | Accumulating `Validation` |
| --- | --- | --- |
| Result | One error per priority rule | A list containing both errors |
| When suitable | Prioritizing one root cause, dependent computation chains | Checking multiple independent fields |
| Condition to combine successfully | Both succeed | Both valid |
| Execution order of validators | Decided by caller/implementation | Decided by caller/implementation |
| Error-accumulation law | Not applicable | Requires a consistent error-combining operation, typically a *Semigroup* |

**Important note:** Error-accumulating Validation only makes sense when checks are **independent**. If field B only has meaning once field A is valid (e.g., B must be an order ID belonging to the customer A just found), a strategy allowing step B to depend on A's result is needed; the Monad section clarifies this.

## 8. Combining two Promises: same `map2` pattern, different semantics

Two `Promise`s promise future values. We can define:

```ts
async function map2Promise<A, B, C>(
  first: Promise<A>,
  second: Promise<B>,
  combine: (a: A, b: B) => C
): Promise<C> {
  const [a, b] = await Promise.all([first, second] as const);
  return combine(a, b);
}
```

Usage:

```ts
const readName = async (): Promise<string> => "An";
const readAge = async (): Promise<number> => 24;

const personPromise = map2Promise(
  readName(),
  readAge(),
  createPerson
);

// await personPromise -> { name: "An", age: 24 }
```

Here `map2Promise` combines **two results** when both Promises resolve successfully. If either Promise rejects, the resulting Promise also rejects according to `Promise.all` semantics.

### Understanding start timing accurately

In JavaScript:

- An `async` function usually **starts running when called** and executes until its first suspension point.
- The executor passed to `new Promise(...)` runs immediately when the Promise is created.
- `Promise.all` **does not start** work deferred inside an uncalled function; it observes the Promises passed to it.
- When one Promise rejects, the remaining Promises are **not automatically canceled** by `Promise.all`.

```ts
const first = readName(); // Task is already created/started.
const second = readAge();

const combined = map2Promise(first, second, createPerson);
```

This allows tasks to **potentially** make overlapping progress, though it does not guarantee they always run truly in parallel across multiple CPU cores. If the APIs are asynchronous with I/O wait time, overlapping can reduce total duration.

Also note: `Promise.all` **does not accumulate all rejections** into a Validation-style error list. If you need to report all success/failure outcomes, a dedicated mechanism must be designed, such as aggregating from `Promise.allSettled` after interpreting each outcome.

### Applicative and side effects

Combining two Promises involving I/O **does not make the whole program pure**. We only separate the structure **"need both A and B to create C"** from asynchronous execution details.

Because real-world Promises have effects and observable timing, ordering, and state, Applicative's mathematical laws must be understood under **appropriate observational semantics**. Do not assume swapping the argument order of `map2Promise` always preserves all observable behavior.

## 9. Lists: multiple combination choices, not just one `map2`

For two lists, "combining two values" can mean more than one thing.

### All-pairs combination (*Cartesian product*)

```ts
function map2Array<A, B, C>(
  first: readonly A[],
  second: readonly B[],
  combine: (a: A, b: B) => C
): C[] {
  return first.flatMap(a =>
    second.map(b => combine(a, b))
  );
}

map2Array(
  ["S", "M"],
  ["Red", "Blue"],
  (size, color) => `${size}-${color}`
);

// ["S-Red", "S-Blue", "M-Red", "M-Blue"]
```

If the first list has `m` elements and the second has `n` elements, the result contains **`m × n` elements** for regular arrays. With two large arrays, memory and computation costs can grow rapidly.

### Positional pairing (*zip*)

```ts
function zipWith<A, B, C>(
  first: readonly A[],
  second: readonly B[],
  combine: (a: A, b: B) => C
): C[] {
  const length = Math.min(first.length, second.length);
  const result: C[] = [];

  for (let i = 0; i < length; i += 1) {
    result.push(combine(first[i], second[i]));
  }

  return result;
}

zipWith(
  ["S", "M"],
  ["Red", "Blue"],
  (size, color) => `${size}-${color}`
);

// ["S-Red", "M-Blue"]
```

Both combination methods make sense for different problems, but **cannot be used interchangeably**.

A formal point: the familiar **Cartesian** Applicative on lists has `pure(x) = [x]`. By contrast, a **zip** Applicative that satisfies the identity law needs `pure(x)` to behave like an **infinite stream repeating `x`** (or an equivalent structure), rather than an ordinary singleton array `[x]`. Having `zipWith` alone is not enough to conclude you have defined a lawful zip Applicative on finite arrays with `pure(x)=[x]`.

| Combination | Input example | Output | Model |
| --- | --- | --- | --- |
| Cartesian | `[1, 2]`, `[10, 20]` | `[11, 21, 12, 22]` when adding | All combinations |
| Zip | `[1, 2]`, `[10, 20]` | `[11, 22]` when adding | Corresponding positions |

The question "how will Applicative on lists combine?" can only be answered after **choosing specific semantics and operations**.

## 10. Reader: combining two computations needing the same environment

Applicative does not have to describe a physical container. With `Reader<Env, A>`, the context is **"requires environment `Env` to produce a value `A`"**:

```ts
type Reader<Env, A> = (env: Env) => A;

function map2Reader<Env, A, B, C>(
  first: Reader<Env, A>,
  second: Reader<Env, B>,
  combine: (a: A, b: B) => C
): Reader<Env, C> {
  return env => combine(first(env), second(env));
}
```

Example of two independent config reads using the same source:

```ts
type Config = Readonly<{
  host: string;
  port: number;
}>;

const readHost: Reader<Config, string> = config => config.host;
const readPort: Reader<Config, number> = config => config.port;

const address = map2Reader(
  readHost,
  readPort,
  (host, port) => `${host}:${port}`
);

address({ host: "localhost", port: 8080 });
// "localhost:8080"
```

`map2Reader` does not need an object "pre-holding" a host string or port number; it creates **a new function** that, upon receiving an environment, computes two values and combines them. Thus an Applicative context can be **an environment-dependent computation**, not merely a box holding a value.

In this example, evaluating the Readers happens when calling `address(config)`, so evaluation timing differs from eager `Array.map`. If the Readers have side effects, the call order `first(env)` then `second(env)` becomes observable; in a pure model, differences in evaluation schedule rarely affect the resulting value.

## 11. When to use Applicative, and when is Monad needed?

Distinguish **two inputs already known to be computed** from **a next step that depends on the value of the previous step**.

### Applicative case: two independent inputs

```ts
// Both name and age must be validated according to their own rules.
const checkedPerson = map2Validation(
  validateName("An"),
  validateAge("24"),
  createPerson
);
```

The age validation step does not need to see whether the name is valid yet. We can **describe upfront** the entire structure: "validate name," "validate age," then "combine into a person." This allows error accumulation when the context supports it.

### Monad case: the next computation depends on the previous result

For example, finding a user's order after obtaining `userId`:

```ts
type User = Readonly<{ id: string }>;
type Order = Readonly<{ ownerId: string; total: number }>;

function findUser(name: string): Option<User> {
  return name === "An" ? some({ id: "u-1" }) : none<User>();
}

function findOrder(userId: string): Option<Order> {
  return userId === "u-1"
    ? some({ ownerId: userId, total: 200 })
    : none<Order>();
}
```

To fetch the order, we **must know `id` from `User` first**. `map2Option(findUser(name), ???, ...)` cannot fill in the order lookup because `userId` is not available yet. Use `flatMap`:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (a: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}

const order = flatMapOption(
  findUser("An"),
  user => findOrder(user.id)
);
// Some({ ownerId: "u-1", total: 200 })
```

This is a **data-dependent structure**: the kind of next computation and its parameters can only be decided after obtaining the previous result.

| Question | Applicative (`map2`/`ap`) | Monad (`flatMap`/`bind`) |
| --- | --- | --- |
| Are the computations to combine known upfront? | Usually yes | Possibly no |
| Does the next step need the previous step's value to decide the computation? | No in a pure `map2` structure | Yes |
| Can it check independent fields and accumulate errors? | Yes, with an appropriate Validation Applicative | Chained `Result`/`Option` typically stop on error |
| Does it run in parallel automatically? | No | No |
| Primary emphasis | Combining **contextual results** in a fixed structure | Chaining **contextual computations** where later steps depend on earlier ones |

Applicative is not "weak" in practical value: when cases are independent, the very **absence of dynamic data dependency** lets us express error collection, structural analysis, and sometimes concurrent execution.

## 12. Applicative laws and relationship with Functor

A valid implementation does not just have a method named `ap`: `pure` and `ap` must be consistent with the **Applicative laws**. Writing `<*>` for `ap`:

| Law | Intuitive statement | Standard expression |
| --- | --- | --- |
| Identity | Applying the identity function leaves the result unchanged | `pure id <*> v = v` |
| Homomorphism | Lifting a pure function and value then applying equals lifting the computed result | `pure f <*> pure x = pure (f x)` |
| Interchange | For a pure value `y`, application can be shifted via a corresponding intermediate function | `u <*> pure y = pure ($ y) <*> u` |
| Composition | Functions in context compose in a consistent structure | `pure (.) <*> u <*> v <*> w = u <*> (v <*> w)` |

Here `($ y)` is the function taking `f` and returning `f(y)`, and `(.)` is the curried function composition operator. The formulas are understood with matching types and an appropriate notion of **equivalence**; for instance, TypeScript does not require two newly created objects to share reference identity `===`.

Applicative can also derive Functor mapping:

\[
\operatorname{map}(f,fa)
=
\operatorname{ap}(\operatorname{pure}(f),fa).
\]

This is why we often say **Applicative extends Functor** in structural capability: it can apply functions inside a context, not just map plain functions over a single contextual value.

With multiple inputs, using identity and composition laws allows regrouping steps while preserving behavior **within an appropriate model**. However, if callbacks log, read external state, or call APIs, "equivalence" must account for effects and observable ordering; an arithmetically valid rewrite may not preserve the full side-effecting program's behavior.

### Checking intuition on `Option`

Suppose `id` is the identity function:

```ts
const id = <T>(value: T): T => value;

const identityResult = apOption(
  pureOption(id<number>),
  some(5)
);
// Some(5)
```

A TypeScript detail: `id<number>` above is an **instantiation expression** for a generic function in TypeScript versions supporting this syntax. You can avoid syntax dependence by writing `(n: number) => n`:

```ts
const simpleIdentity = apOption(
  pureOption((n: number) => n),
  some(5)
);
// Some(5)
```

This is only a **concrete example check**, not a proof of the entire law across all types and contexts. To confirm an Applicative, one must inspect the definitions and reason about the laws.

## 13. Side effects, purity, immutability, and evaluation strategies

### 13.1. `map2` does not make callbacks automatically pure

```ts
let calls = 0;

const combineWithEffect = (a: number, b: number): number => {
  calls += 1;
  return a + b;
};

const value = map2Option(
  some(1),
  some(2),
  combineWithEffect
);

// value = Some(3), calls = 1
```

The `Option` result may be right, yet the program also mutates `calls`. To reason using Applicative/Functor laws as pure transformations, prefer **combining functions that do not mutate external state**.

### 13.2. Immutable data makes results easier to reason about

```ts
type Bounds = Readonly<{ min: number; max: number }>;

const makeBounds = (min: number, max: number): Bounds => ({
  min,
  max
});

const bounds = map2Option(
  some(10),
  some(100),
  makeBounds
);
// Some({ min: 10, max: 100 })
```

Combining with functions that return new objects reduces reliance on shared mutable state. `Readonly` in TypeScript restricts mutation at the type level, **without freezing at runtime**; when working with data arriving from elsewhere, you still need to know whether references are mutated.

### 13.3. Eager vs. lazy decides *when* inputs are computed

In JavaScript:

```ts
function trace(label: string): Option<number> {
  console.log("Create:", label);
  return some(1);
}

map2Option(
  trace("A"),
  trace("B"),
  (a, b) => a + b
);

// Logs "Create: A", then "Create: B" before map2Option runs.
```

If `trace("A")` returns `None`, `trace("B")` **is still called** because JavaScript arguments are evaluated eagerly before invoking `map2Option`. Do not infer that `None` prevents remaining arguments from executing.

If true deferral is desired, the API must **accept thunks** or use an appropriate lazy structure:

```ts
function map2OptionDeferred<A, B, C>(
  first: () => Option<A>,
  second: () => Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  const a = first();

  if (a.tag === "none") return none<C>();

  return map2Option(a, second(), combine);
}
```

This version **does not call** `second()` if `first()` returns `None`; the evaluation-timing semantics have changed. Nor does it automatically support **two-sided error accumulation** like `Validation`. Choosing lazy, eager, or concurrent evaluation must match the goal, rather than being inferred from the word "Applicative" alone.

## 14. Performance and design choices

Lifting multi-parameter functions gives an **explicit way to state which inputs must combine**, though each context carries its own costs.

| Context | Cost / properties to consider | Guidance |
| --- | --- | --- |
| `Option` | `Some`/`None` branching, allocating small result values | Suitable when missing data is a normal state |
| `Result` | Picks one error; may drop other independent errors | Use when an error-priority rule is clear |
| `Validation` | Collects and allocates error lists | Fits forms and independent validations needing stable error order |
| `Promise` | Awaits multiple tasks; tasks may involve I/O, failure, and cancellation | Distinguish starting tasks, awaiting results, and handling rejections |
| Cartesian Array | Result size grows as the product of input sizes | Avoid generating all combinations if only a subset is needed |
| Reader | Reads the same environment for multiple computations | Convenient for separating configuration from transformation functions |

Do not equate Applicative with faster execution. A well-structured pipeline can aid analysis and optimization, yet **performance depends on implementation**, element counts, evaluation strategy, intermediate allocations, and side effects.

With many data fields to validate, writing with `map2`/`mapN` often reduces **repeated conditional branches**, makes contracts easier to test, and lowers the risk of accidentally dropping an error result. For data-dependent workflows, forcing every step into `map2` can make code hard to read and control; `flatMap` or explicit coordination fits better.

## 15. Common misconceptions

| Claim | Explanation |
| --- | --- |
| "`map2` is only for adding two numbers." | False. The callback can be **any type-compatible two-parameter function**: creating records, formatting labels, matching data. |
| "Functor is enough to combine two independent contextual inputs." | Single-input `map` does not provide a general way to combine two `F`s; Applicative adds that capability. |
| "`map2` always runs in parallel." | No. Promises can overlap work, while `Option` and `Reader` are typically synchronous; it depends on the API. |
| "Fail-fast `Result` means the second validator does not run." | Not if it was already evaluated to construct the argument for `map2Result` in JavaScript. |
| "Applicative always collects all errors." | No. Error accumulation depends on **Validation semantics** and an error-combining operation. |
| "`map2` and `flatMap` have the same expressive power." | `flatMap` can choose the next step based on the previous value; `map2` combines according to a known structure. |
| "If inputs are arrays, `map2` always zips." | False. Cartesian product and zip are different choices; the rules and structure must be stated. |
| "A context having a method named `ap` is definitely a valid Applicative." | False. You must examine `pure`, types, and the **Applicative laws**. |
| "Using `readonly` alone guarantees the callback has no effects." | False. Callbacks can still log, make network calls, or mutate external variables. |
| "`Promise.all` cancels the remaining tasks when one Promise rejects." | False. `Promise.all` does not automatically cancel input Promises. |

## 16. Practice exercises and solutions

### Exercise 1. Determine the lifted type

Given:

```ts
const makeLabel = (id: number, name: string): string =>
  `${id}: ${name}`;
```

Given `Option<number>` and `Option<string>`, what type does `map2Option` return?

**Answer:** `Option<string>`. The function takes `number` and `string` and returns `string`; the `Option` context layer is preserved.

### Exercise 2. Evaluate `map2Option`

```ts
map2Option(some(3), some(4), (a, b) => a * b);
map2Option(some(3), none<number>(), (a, b) => a * b);
```

**Answer:** `Some(12)` and `None`. In the second case, the callback is not called.

### Exercise 3. Write `map2` using `map` and `ap`

Given `mapOption` and `apOption`, lift `(x: number, y: number) => x - y` onto two `Option<number>` values.

**Suggested solution:**

```ts
const subtract = (x: number, y: number) => x - y;

const subtracted = apOption(
  mapOption(
    some(10),
    x => (y: number) => subtract(x, y)
  ),
  some(3)
);

// Some(7)
```

First transform `Some(10)` into an Option holding **a function taking the remaining parameter**; then use `ap` to pass `Some(3)` into that function.

### Exercise 4. Compare two error-reporting styles

If both `validateName(" ")` and `validateAge("abc")` fail, compare fail-fast `map2Result` with `map2Validation`.

**Answer:** `map2Result` returns a single `Err` according to error priority (e.g., `"NAME_MISSING"` if that result is passed first). `map2Validation` returns `Invalid` with both error messages. Both validators may have already run before combining; returning one error does not automatically imply skipping computation of the other input.

### Exercise 5. Distinguish Cartesian and zip

```text
A = [1, 2]
B = [10, 20, 30]
combine(a, b) = a + b
```

Predict the outputs of `map2Array(A, B, combine)` and `zipWith(A, B, combine)`.

**Answer:**

```text
Cartesian: [11, 21, 31, 12, 22, 32]
Zip:       [11, 22]
```

Cartesian produces all combinations; zip only pairs elements at matching indices up to the shorter length.

### Exercise 6. Identify when `flatMap` is needed

Workflow: receive region code `regionId`; from that region code, fetch the list of warehouses. Can `getWarehouses(regionId)` be called before having `regionId`?

**Answer:** No, if the warehouse lookup requires `regionId` as input. The second computation **depends on the value** of the first; use `flatMap`/`bind` or explicit sequential coordination.

### Exercise 7. Evaluation timing in JavaScript

```ts
const a = trace("A");
const b = trace("B");

map2Option(a, b, (x, y) => x + y);
```

Compare with:

```ts
map2OptionDeferred(
  () => none<number>(),
  () => trace("B"),
  (x, y) => x + y
);
```

**Answer:** In the first snippet, both `trace("A")` and `trace("B")` run when assigning `a` and `b`. In the second snippet, `first()` returns `None`, so `second()` does not run; hence there is no `"B"` log from the second callback.

## 17. Checklist for using `map2` in a program

Before lifting a multi-parameter function, determine:

1. **What is the original function's type?** `(A, B) → C`, or does it take three or more parameters?
2. **What is the context?** `Option`, `Result`, `Validation`, `Promise`, list, or Reader?
3. **What is the specific combination rule?** Missing data yields `None`, fail-fast error, accumulated errors, all combinations, or positional pairing?
4. **Are the inputs independent?** If a previous result is needed to choose the next computation, consider `flatMap`.
5. **When do the computations run?** Are arguments evaluated eagerly; are Promises already started; are there thunks or lazy iterators?
6. **Where are the side effects?** Could callbacks mutate data, log, or call services? Does regrouping affect observable order?
7. **Are the laws satisfied?** Are `pure`/`ap` consistent with the Applicative laws, under the chosen types and equivalence?
8. **What is the practical cost?** Could it create an oversized Cartesian array, keep too many pending tasks, or collect too many errors?

**Key point to remember:** `map2` lifts a function `(A, B) → C` onto a structure combining `F<A>` and `F<B>` to return `F<C>`. `ap`, `pure`, currying, `liftA2`, and `mapN` are ways of expressing the same Applicative idea at different levels of generality. Its practical value lies in **reusing pure functions to combine contextual results**, while forcing us to clarify the **semantics of missing data, errors, and side effects**.
