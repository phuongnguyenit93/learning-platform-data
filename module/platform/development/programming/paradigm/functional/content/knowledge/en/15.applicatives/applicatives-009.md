# Relationship Between Applicative, Functor, and Combining Contexts

In functional programming (**FUNCTIONAL_PROGRAMMING**), many computations do not handle a single plain value: data may reside in a list, may be absent, may fail, or may be produced by an asynchronous job. **Functor** lets us apply a function to a value inside a context. **Applicative** goes a step further: combining **multiple values residing inside contexts** to produce a result that also carries that context.

For example, formatting **a single** quantity can be done with `map` on `Option`. But to create a label from both **quantity and unit price**, either might be missing; we need a way to combine two `Option`s while respecting missing-data states. Similarly, to construct an object from multiple independent input fields, we must decide when to return the first error and when to accumulate errors.

This lesson belongs to the **Applicative** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is the relationship between Functor, Applicative, and context combination at the language-model level: higher-order functions, composition, immutable data, reasoning about side effects, and software design trade-offs. Examples use TypeScript without requiring a specialized functional programming library.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **map** needs only one context, while **Applicative** can combine multiple contexts.
2. Read and use the three operations **pure/of**, **ap**, and **map2/lift2**, and understand how `map` is derived from `pure` and `ap`.
3. Apply Applicative to **Option**, **Result**, and **Array**; point out the specific meaning of combining in each case.
4. Distinguish **fail-fast Result** from **error-accumulating Validation**.
5. State the basic Applicative laws and identify limitations when functions have side effects or when data types have special semantics.
6. Choose between Functor, Applicative, and Monad when building data transformation and processing pipelines.

## 1. Functor handles one context; Applicative combines multiple contexts

Suppose we have a pure function that turns a number into a label:

~~~ts
const showPrice = (amount: number): string => amount + " VND";
~~~

If the amount is an **Option<number>**, we can use `map`: format it if `Some`; preserve the absent-data state if `None`.

~~~text
Option<number> --map(showPrice)--> Option<string>
~~~

But if we need to compute a line total from **Option<number> for quantity** and **Option<number> for unit price**, `map` on a single `Option` does not explain how to merge the second `Option`:

~~~text
Option<number> (quantity)   ------\
                                  +--> Option<number> (total)
Option<number> (unit price) ------/
~~~

This is the need for Applicative: **enabling a multi-argument function to work with multiple values wrapped in the same kind of context**.

Two conceptual signatures:

~~~text
Functor:
map  : F<A> -> (A -> B) -> F<B>

Applicative:
pure : A -> F<A>
ap   : F<(A -> B)> -> F<A> -> F<B>

Derivable helper:
map2 : F<A> -> F<B> -> (A -> B -> C) -> F<C>
~~~

The notation `F<A>` denotes a **container/coordination type for value `A`**, not a regular JavaScript function object. With `Result`, the error type `E` must be held fixed, so the context takes the form `F<A> = Result<E, A>`. In plain TypeScript, there is no built-in way to express full *higher-kinded types* as a simple interface, so we use concrete functions for each structure.

### Quick comparison

| Structure | Question solved | Characteristic operations |
| --- | --- | --- |
| **Functor** | Given one `F<A>`, how to transform `A` to `B` while keeping `F`? | `map` |
| **Applicative** | Given multiple `F<A>`, `F<B>`, how to combine via `A × B → C`? | `pure`, `ap`, `map2` |
| **Monad** | After obtaining `A`, how to **choose the next step** returning `F<B>` based on `A` itself? | `flatMap`/`bind` |

Applicative has Functor's capabilities: a valid Applicative provides or can derive `map`. Conversely, **knowing only `map` is not enough** to derive a lawful way to combine multiple contexts under the Applicative laws.

## 2. Three foundational operations: pure, ap, and map2

### 2.1. pure (or of): lifting a plain value into context

**pure(x)** places a value `x` into context `F` without altering `x`'s content:

~~~text
pure(7):
  Option  -> Some(7)
  Result  -> Ok(7)
  Array   -> [7]            (with Cartesian product Applicative)
~~~

`pure` **does not mean** every previously wrapped value was computed by a pure function; it is the name of an algebraic operation. For `Option`, `pure` does not read optional data—it **creates `Some`** from an already available value. For `Result`, `pure` is not a fallible operation—it **creates `Ok`**.

### 2.2. ap: applying a function that is also inside a context

**ap(ff, fa)** takes:

- `ff`: a value of type `F<(A → B)>`, meaning **function `A → B` already wrapped in `F`**;
- `fa`: a value of type `F<A>`;
- result: `F<B>`.

For `Option`:

~~~text
ap(Some(n => n * 2), Some(3)) = Some(6)
ap(None,             Some(3)) = None
ap(Some(n => n * 2), None)    = None
~~~

This mindset feels unusual at first because **the function itself is wrapped**. Yet from here, we can map across multiple contexts using **currying**: converting a two-parameter function into a function taking the first parameter and returning a function taking the second parameter.

~~~ts
const multiply = (a: number, b: number): number => a * b;

const curriedMultiply =
  (a: number) =>
  (b: number): number =>
    multiply(a, b);

console.log(curriedMultiply(3)(5)); // 15
~~~

### 2.3. map2/lift2: combining two contexts with a two-parameter function

Often we do not need to hold an `F` containing a function directly. The **`map2`** API is easier to read:

~~~text
map2(fa, fb, combine)

fa      : F<A>
fb      : F<B>
combine : (A, B) -> C
result  : F<C>
~~~

Example:

~~~text
map2(Some(2), Some(100), (quantity, unitPrice) => quantity * unitPrice)
  = Some(200)
~~~

**`map2` and `lift2`** usually express the same goal, though argument order and currying may differ across libraries. When using a specific library, always check that library's API signature.

## 3. Implementing Option to see the Functor–Applicative relationship

We define `Option` as the sum of two cases:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<A>(value: A): Option<A> {
  return { tag: "some", value };
}

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return input.tag === "some" ? some(f(input.value)) : none;
}

function pureOption<A>(value: A): Option<A> {
  return some(value);
}

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === "none") return none;
  if (wrappedValue.tag === "none") return none;
  return some(wrappedFunction.value(wrappedValue.value));
}
~~~

When all data is present, `apOption` runs the function; if **either context is `None`**, the result is `None`. We do not have to write repeated conditional checks at every call site.

### 3.1. map can be derived from pure and ap

~~~ts
function mapViaAp<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return apOption(pureOption(f), input);
}

console.log(mapViaAp(some(4), n => n + 1));
// { tag: "some", value: 5 }

console.log(mapViaAp(none as Option<number>, n => n + 1));
// { tag: "none" }
~~~

Conceptual identity:

~~~text
map(fa, f) = ap(pure(f), fa)
~~~

This explains the relationship **Applicative subsumes Functor capability**. In an Applicative implementation, `map` and `pure`/`ap` must be **consistent**: they cannot arbitrarily perform different kinds of transformations.

### 3.2. Building map2 from map and ap

~~~ts
function map2Option<A, B, C>(
  fa: Option<A>,
  fb: Option<B>,
  combine: (a: A, b: B) => C,
): Option<C> {
  const partiallyApplied = mapOption(
    fa,
    a => (b: B): C => combine(a, b),
  );

  return apOption(partiallyApplied, fb);
}

const quantity: Option<number> = some(3);
const unitPrice: Option<number> = some(80);

const total = map2Option(
  quantity,
  unitPrice,
  (q, price) => q * price,
);

console.log(total); // Some(240)

console.log(
  map2Option(some(3), none as Option<number>, (q, price) => q * price),
); // None
~~~

Look at **`partiallyApplied`**: mapping over `fa` turns **`Option<A>`** into **`Option<(B → C)>`**. Then `ap` applies that wrapped function to **`Option<B>`**. The `Some`/`None` rule is automatically preserved.

When three independent values are needed together, we can repeat the idea:

~~~ts
function map3Option<A, B, C, D>(
  fa: Option<A>,
  fb: Option<B>,
  fc: Option<C>,
  combine: (a: A, b: B, c: C) => D,
): Option<D> {
  const partial = map2Option(
    fa,
    fb,
    (a, b) => (c: C) => combine(a, b, c),
  );
  return apOption(partial, fc);
}

const label = map3Option(
  some("A"),
  some(2),
  some("pcs"),
  (sku, quantity, unit) => sku + ": " + quantity + " " + unit,
);
// Some("A: 2 pcs")
~~~

## 4. Applicative for Result: combining multiple fallible computations

`Result` has two cases: **`Ok`** or **`Err`**. When using `map`, only the `Ok` value is transformed. With `map2`, we need a rule to combine **two `Result`s**:

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  f: (a: A) => B,
): Result<E, B> {
  return input.tag === "ok" ? ok(f(input.value)) : input;
}

function map2Result<E, A, B, C>(
  ra: Result<E, A>,
  rb: Result<E, B>,
  combine: (a: A, b: B) => C,
): Result<E, C> {
  if (ra.tag === "err") return ra;
  if (rb.tag === "err") return rb;
  return ok(combine(ra.value, rb.value));
}
~~~

This `map2Result` uses the **keep the first error by argument order** strategy: if both are `Err`, pick `ra`'s error. The success types do not need to match: `A` can be `number` and `B` can be `string`.

~~~ts
const parsedQuantity: Result<string, number> = ok(3);
const parsedSku: Result<string, string> = ok("BK-01");

const line = map2Result(
  parsedQuantity,
  parsedSku,
  (quantity, sku) => ({ sku, quantity }),
);
// Ok({ sku: "BK-01", quantity: 3 })

const failedLine = map2Result(
  err<string>("Invalid quantity"),
  err<string>("Empty SKU"),
  (quantity: number, sku: string) => ({ sku, quantity }),
);
// Err("Invalid quantity")
~~~

**Important note on evaluation timing:** JavaScript evaluates the first two arguments **before calling `map2Result`**. Therefore, `map2Result` returning the first error **does not mean** evaluating `ra` and `rb` at the call site was skipped if they were produced by functions with side effects. If execution must truly stop immediately when the first computation fails, you must actively coordinate with thunks or a suitable sequential mechanism.

~~~ts
function readQuantity(): Result<string, number> {
  console.log("Reading quantity");
  return err("Wrong quantity");
}

function readSku(): Result<string, string> {
  console.log("Reading SKU");
  return err("Wrong SKU");
}

map2Result(
  readQuantity(),
  readSku(),
  (quantity, sku) => ({ quantity, sku }),
);
// Both log statements run while evaluating arguments.
// Afterward, the result is Err("Wrong quantity").
~~~

Conceptually, Applicative primarily describes how to **combine results in context**. It does not dictate I/O scheduling strategies or cancel tasks the application has already started.

## 5. Validation: why can combining contexts accumulate errors?

In a registration form, the **name**, **email**, and **age** fields can be validated independently. Users generally want to see **all errors at once**. Using a fail-fast `Result`, a single check reports only one issue, even if other fields are also invalid.

We can use **`Validation<E, A>`**: success holds `A`, while failure holds a **list of errors `E`**. `Validation`'s Applicative combines errors across independent checks.

### 5.1. The Validation model and map2

~~~ts
type Validation<E, A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: readonly E[] }>;

function valid<A>(value: A): Validation<never, A> {
  return { tag: "valid", value };
}

function invalid<E>(...errors: E[]): Validation<E, never> {
  // In production, ensure there is at least one error.
  return { tag: "invalid", errors };
}

function mapValidation<E, A, B>(
  input: Validation<E, A>,
  f: (a: A) => B,
): Validation<E, B> {
  return input.tag === "valid"
    ? valid(f(input.value))
    : input;
}

function map2Validation<E, A, B, C>(
  va: Validation<E, A>,
  vb: Validation<E, B>,
  combine: (a: A, b: B) => C,
): Validation<E, C> {
  if (va.tag === "invalid" && vb.tag === "invalid") {
    return invalid(...va.errors, ...vb.errors);
  }
  if (va.tag === "invalid") return va;
  if (vb.tag === "invalid") return vb;
  return valid(combine(va.value, vb.value));
}
~~~

If both are `Valid`, `combine` is called. If only one branch fails, that branch's errors are kept. If both fail, the error lists are concatenated in **argument order**. An error-combining operation like **list concatenation** is associative, providing the foundation for merging three or more independent results.

Comparison:

~~~text
Result (keep first error):
  Err(["Empty name"]) + Err(["Invalid email"])
    -> Err(["Empty name"])

Validation (merge errors):
  Invalid(["Empty name"]) + Invalid(["Invalid email"])
    -> Invalid(["Empty name", "Invalid email"])
~~~

These are **two different Applicative implementations**, because their error-combining rules differ. The choice depends on business requirements. Do not confuse **`Result`'s `map`** with **error-accumulation capability**: `map` alone only transforms success values; error-merging behavior is decided when combining **multiple contexts**.

### 5.2. Creating an object from three independent checks

~~~ts
type User = Readonly<{
  name: string;
  email: string;
  age: number;
}>;

function checkName(name: string): Validation<string, string> {
  return name.trim() === ""
    ? invalid("Name cannot be empty")
    : valid(name.trim());
}

function checkEmail(email: string): Validation<string, string> {
  return email.includes("@") && email.trim() !== ""
    ? valid(email.trim())
    : invalid("Email is missing @");
}

function checkAge(age: number): Validation<string, number> {
  return Number.isSafeInteger(age) && age >= 18
    ? valid(age)
    : invalid("Age must be at least 18");
}

function map3Validation<E, A, B, C, D>(
  va: Validation<E, A>,
  vb: Validation<E, B>,
  vc: Validation<E, C>,
  combine: (a: A, b: B, c: C) => D,
): Validation<E, D> {
  const partial = map2Validation(
    va,
    vb,
    (a, b) => (c: C) => combine(a, b, c),
  );
  return map2Validation(partial, vc, (build, c) => build(c));
}

const checked = map3Validation(
  checkName("   "),
  checkEmail("invalid-email"),
  checkAge(21),
  (name, email, age): User => ({ name, email, age }),
);

// Invalid({
//   errors: ["Name cannot be empty", "Email is missing @"]
// })
~~~

This design lets users fix multiple fields in one pass. The name and email checks do not depend on each other's result; all three checks are **declared directly from the raw inputs**. `checkEmail` here is a very simple illustrative example; real-world email validation requires a proper contract and often a separate verification step.

### 5.3. Why do error order and structure matter?

Concatenating error lists is associative:

~~~text
([e1] ++ [e2]) ++ [e3] = [e1] ++ ([e2] ++ [e3])
~~~

Yet it is **not commutative**:

~~~text
[e1] ++ [e2] != [e2] ++ [e1]
~~~

Applicative does not require reordering values. When displaying errors in input field order, preserving merge order is helpful. In systems needing order-independent display, errors can be normalized with a separate rule, as long as it stays consistent with UI contracts and tests.

Error-accumulating `Validation` **does not stop early automatically**. If each check has side effects, running all of them can incur unwanted costs and behavior; therefore prefer **pure** field checks, and separate complex I/O steps from error-merging logic when needed.

## 6. Array is Applicative in more than one way: Cartesian product

`Array.map` transforms each element in a list. But when combining **two lists of independent choices**, a natural Applicative interpretation generates **every possible pair**.

~~~ts
function pureArray<A>(value: A): A[] {
  return [value];
}

function apArray<A, B>(
  functions: readonly ((a: A) => B)[],
  values: readonly A[],
): B[] {
  const output: B[] = [];
  for (const f of functions) {
    for (const value of values) {
      output.push(f(value));
    }
  }
  return output;
}

function map2Array<A, B, C>(
  as: readonly A[],
  bs: readonly B[],
  combine: (a: A, b: B) => C,
): C[] {
  const partiallyApplied = as.map(
    a => (b: B) => combine(a, b),
  );
  return apArray(partiallyApplied, bs);
}

const colors = ["Red", "Blue"];
const sizes = ["S", "M", "L"];

const variants = map2Array(
  colors,
  sizes,
  (color, size) => color + "-" + size,
);

console.log(variants);
// ["Red-S", "Red-M", "Red-L", "Blue-S", "Blue-M", "Blue-L"]
~~~

Each color combines with **all sizes**. If the lists have `m` and `n` elements, the result has up to **`m × n`** elements; with three lists, combinations grow as the product of all three sizes. This is the **Cartesian product** rule and can generate very large datasets.

~~~text
Array<A>        × Array<B>         -> Array<(A, B)>
["Red","Blue"]  × ["S","M","L"]    -> 6 pairs
~~~

### 6.1. Difference from zip

Another meaning is **pairing elements at matching positions**:

~~~ts
function zipWith<A, B, C>(
  as: readonly A[],
  bs: readonly B[],
  combine: (a: A, b: B) => C,
): C[] {
  const result: C[] = [];
  const length = Math.min(as.length, bs.length);
  for (let i = 0; i < length; i++) {
    result.push(combine(as[i]!, bs[i]!));
  }
  return result;
}

console.log(zipWith([1, 2, 3], [10, 20], (a, b) => a + b));
// [11, 22]
~~~

**Cartesian product** creates all pairs; **zip** pairs by index and stops when the shorter list ends. These are **two distinct combination semantics**. You cannot take `pureArray(x) = [x]` from the Cartesian Applicative and arbitrarily swap `ap` with `zipWith`: Applicative laws such as identity on lists longer than one element will break. A lawful zip Applicative needs a corresponding **`pure`** and context design, such as an infinite constant stream for a stream-based zip.

### 6.2. Map and Applicative on arrays have different costs

| Operation | Typical result size | When appropriate |
| --- | --- | --- |
| `Array.map` on an array of N present elements | N | Transform each element |
| `map2Array` with two arrays of M and N elements | M × N | Generate all combinations |
| `zipWith` with two arrays of M and N elements | min(M, N) | Pair by position |
| `Array.filter` | From 0 to N | Remove elements failing a condition |

Thus, even with the same word **`map2`**, the specific Applicative choice determines semantics. Never assume "combining two lists" always means pairing by index.

## 7. Modeling relationships with formulas and diagrams

In a valid Applicative implementation, **`map`** can be seen as the single-context case of **`ap`**:

~~~text
map(fa, f) = ap(pure(f), fa)
~~~

And `map2` can be built from **`map` and `ap`**:

~~~text
map2(fa, fb, combine)
  = ap(map(fa, a => (b => combine(a, b))), fb)
~~~

Diagram:

~~~mermaid
flowchart TD
    FA["F<A>"] --> M["map with curry(combine)"]
    M --> FF["F<(B → C)>"]
    FB["F<B>"] --> AP["ap"]
    FF --> AP
    AP --> FC["F<C>"]
    P["pure: C → F<C>"] -.-> FC
~~~

The **computation function `combine`** knows only `A` and `B`. `map2` is responsible for threading that function through context `F`. Consequently, the exact same pure computation can be reused for `Option`, `Result`, `Validation`, or `Array` without embedding context-handling branches inside `combine`.

### 7.1. Applicative combines independent computations

If the second computation **does not need to know the first computation's result in order to be constructed**, Applicative is the right tool:

~~~text
F<A> and F<B> are described independently
       |
       v
map2(fa, fb, combine) : F<C>
~~~

This makes the dependency structure explicit: the application knows upfront it needs two data sources. Still, "independent" here refers to **data dependency of the computations**, not that the two sources automatically run in parallel or never share external state.

## 8. Applicative and Monad: limits of independent combination

If we need to **use the value from the first step to decide the next step**, plain `map2` no longer captures the full requirement. For example:

1. Read a valid country code.
2. **Based on that code**, select the list of available shipping methods.

The function in step 2 has type **`A → F<B>`**, rather than an `F<B>` already available before knowing `A`. **`flatMap`/`bind`** expresses this dependent chaining.

Example with `Option`:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

function shippingMethods(country: string): Option<readonly string[]> {
  if (country === "VN") return some(["standard", "express"]);
  if (country === "JP") return some(["air"]);
  return none;
}

const selectedCountry: Option<string> = some("VN");

const available = flatMapOption(
  selectedCountry,
  country => shippingMethods(country),
);
// Some(["standard", "express"])
~~~

If `country` is `None`, `shippingMethods` does not run. If `Some`, the function decides a new context based on the `country` value. This differs from passing **two pre-existing `Option`s** and combining them with `map2`.

| Question | Functor | Applicative | Monad |
| --- | --- | --- | --- |
| Have one `F<A>` and function `A → B`? | Yes | Yes | Yes |
| Combine independent `F<A>` and `F<B>` via `A × B → C`? | Not enough | Yes | Can be constructed |
| Next step has type `A → F<B>`, depending on `A`? | Not enough | Not enough in general | Yes |
| Notable operations | `map` | `pure`, `ap`, `map2` | `flatMap`/`bind` |

A valid Monad can define compatible Applicative operations, and an Applicative can define a compatible Functor. Yet **each abstraction layer has its own expressive purpose**. Picking the simplest operation that fits the problem helps readers immediately see step dependencies.

### Why does error-merging Validation have its own niche?

When checks are independent, Applicative can **run/evaluate according to application policy and merge errors from both sides**. If the next step depends on the success value of the first step, it cannot be fully determined when the first step fails. Therefore a **fail-fast `flatMap`** usually has different semantics from **error-accumulating `map2Validation`**.

Do not assume from the name "Monad" that any Applicative context can be chained with `flatMap` **with the same accumulation rules**. Combining independent errors is a specific strength of Applicative `Validation`.

## 9. Applicative laws and consistency with Functor

Just as Functor has identity and composition laws, Applicative has laws for **`pure`** and **`ap`**. They ensure results do not depend on algebraically equivalent rewrites.

### 9.1. Identity

Applying the wrapped identity function must not change the value under the semantics of the context:

~~~text
ap(pure(x => x), v) = v
~~~

Example:

~~~ts
const v: Option<number> = some(5);
const identity = (n: number): number => n;

console.log(apOption(pureOption(identity), v));
// Some(5)
~~~

For `Option` and structures allocating new objects, **semantic equality** does not require identical JavaScript object references.

### 9.2. Homomorphism

If both function and value are lifted into context with `pure`, the result equals computing normally and then applying `pure`:

~~~text
ap(pure(f), pure(x)) = pure(f(x))
~~~

This is why `pure` must not arbitrarily alter values according to hidden extra rules.

### 9.3. Interchange

With `u` being a function inside the context and `y` a plain value:

~~~text
ap(u, pure(y))
  =
ap(pure(f => f(y)), u)
~~~

Both sides pass `y` through the functions inside `u`, respecting valid context structure.

### 9.4. Composition

For `u: F<(B → C)>`, `v: F<(A → B)>`, and `w: F<A>`, composing functions must be consistent with composing applications:

~~~text
compose(f, g) = x => f(g(x))

ap(ap(ap(pure(compose), u), v), w)
  =
ap(u, ap(v, w))
~~~

In the notation above, **`compose`** is understood in curried form:

~~~ts
const compose =
  <B, C>(f: (b: B) => C) =>
  <A>(g: (a: A) => B) =>
  (a: A): C =>
    f(g(a));
~~~

The composition law ensures nested contextual function applications agree with ordinary function composition. The laws are stated for a **specific `pure`/`ap` pair**; pairing any two TypeScript type-compatible functions is not enough for a valid Applicative.

### 9.5. Relationship with the two Functor laws

When `map` is defined as **`ap(pure(f), value)`** and the Applicative laws hold, we can derive the two Functor laws:

~~~text
map(v, id) = v

map(map(v, f), g)
  =
map(v, x => g(f(x)))
~~~

If an API provides both `map` directly and `pure`/`ap`, the two representations **must be consistent**. Thus, when designing a new data type, writing each function and testing them in isolation is not enough; you must verify the relationships between them as well.

## 10. Applicative does not decide I/O execution timing

Many problems require combining two network requests or two data reads. To defer starting them, we can represent asynchronous work as **`Task<A> = () → Promise<A>`**:

~~~ts
type Task<A> = () => Promise<A>;

function map2Task<A, B, C>(
  ta: Task<A>,
  tb: Task<B>,
  combine: (a: A, b: B) => C,
): Task<C> {
  return async () => {
    const [a, b] = await Promise.all([ta(), tb()]);
    return combine(a, b);
  };
}

const readName: Task<string> = async () => "Lan";
const readPoints: Task<number> = async () => 42;

const profile: Task<string> = map2Task(
  readName,
  readPoints,
  (name, points) => name + ": " + points + " points",
);

// At this point, the bodies of readName/readPoints have not run yet.
// const text = await profile(); // Calling it starts both Tasks.
~~~

In this example, **`map2Task` explicitly uses `Promise.all`** to launch both Tasks in the same run and await both. That is an implementation choice; the word "Applicative" by itself **does not command parallel execution**. Another implementation may run sequentially if the effect-ordering contract requires it.

When one Task fails, `Promise.all` rejects the combined result without **automatically canceling** the other Task. If writes, notifications, or irreversible operations are involved, cancellation, retries, idempotency, and transaction management policies must be defined appropriately for the context.

A pure function applied across a `Task` may remain pure; yet the overall `Task` performing I/O **does not become a pure function** just because it was combined with `map2`. What helps is **making the data-combination logic and side-effect execution explicit**.

## 11. Common pitfalls

### 11.1. Confusing `map2` with a single `map`

`map` transforms the value **inside one context**. `map2` combines data from **two contexts**. Writing manual `None` and `Err` branches at every step leads to duplicated, inconsistent logic; on the other hand, do not force Applicative onto a computation that only needs a simple `map`.

### 11.2. Assuming `pure` handles errors or missing states

**`pureOption(x)`** creates `Some(x)`, and **`pureResult(x)`** creates `Ok(x)`. They do not validate `x` or handle failing APIs. Producing `None`/`Err` requires validation rules or real data sources.

### 11.3. Using `map2Result` and expecting all errors to be collected

`map2Result` in Section 4 prioritizes `ra`'s error. When you need to display **all independent validation errors**, choose a `Validation` type with an error-accumulating rule; do not try to tack this onto ordinary `map`.

### 11.4. Using Cartesian product on overly large datasets

Combining 1,000 choices on each side can produce **1,000,000 pairs**, not counting additional dimensions. Bound inputs, use iterators, or filter/reduce the choice space when domain rules permit.

### 11.5. Merging computations that are actually dependent

If the second computation needs the first computation's value to **choose the next job**, use `flatMap`/`bind` or an explicit coordination structure. Applicative shines when input contexts are specified independently.

### 11.6. Ignoring laws or side effects

Two functions with type-valid `pure` and `ap` signatures do not necessarily form a valid Applicative. The identity/homomorphism/interchange/composition laws must hold under an appropriate equivalence relation. If a combining function logs, mutates shared objects, or depends on timing, regrouping can change observable behavior.

### 11.7. Confusing principles with TypeScript mechanics

TypeScript does not natively support **higher-kinded types** like some other functional languages; using concrete functions like `map2Option` or `map2Result` is pragmatic for lessons and medium-sized codebases. In FP libraries, you may encounter complex HKT-encoding interfaces to write code polymorphic over `F`; avoid adding that abstraction layer unless genuine reuse demands it.

## 12. Choosing the right model in applications

| Need | Typically suitable tool | Why |
| --- | --- | --- |
| Format a value already inside `Option` | `mapOption` | Transforms only one context |
| Combine quantity and unit price, both optional | `map2Option` | Needs both values; if one is missing, `None` |
| Combine two `Result`s prioritizing first error | `map2Result` | Clear single-error handling contract |
| Validate multiple independent fields and show all errors | `map2Validation` / `map3Validation` | Combines error lists across multiple branches |
| Generate all color × size variant pairs | `map2Array` (Cartesian) | Needs every combination |
| Pair elements by position | `zipWith` / dedicated Zip type | Different semantics from Cartesian product |
| Choose next list based on previous step result | `flatMap`/`bind` | Next step depends on previous value |
| Combine two independent Tasks | `map2Task` with clear execution schedule | Separates job description from execution timing |

A practical rule: **express the pure computation as a function `A × B → C` first**, then pick the context and combination mechanism. This separates **business logic** from **`None`/`Err` rules, error accumulation, list combinations, or Task execution**, making testing and design changes easier.

## 13. Practice exercises

### Exercise 1 — Reasoning about Option results

Given:

~~~ts
const a: Option<number> = some(4);
const b: Option<number> = some(5);
const c: Option<number> = none;
~~~

Compute `map2Option(a, b, (x, y) => x + y)`, `map2Option(a, c, (x, y) => x + y)`, and `apOption(pureOption((n: number) => n * 2), a)`. In which case is the combining function not called?

### Exercise 2 — Deriving map2 from map and ap

Rewrite `map2Option` according to the formula:

~~~text
map2(fa, fb, f) = ap(map(fa, a => b => f(a, b)), fb)
~~~

Explain the type of the value after the first `map` step and why the final return type is still `Option<C>`.

### Exercise 3 — Independent error validation

A form receives an empty full name, an email without `@`, and an age of 16. Write the result of combining all three checks via `map3Validation`. Compare this with using `map2Result` in the order name → email → age. When should errors be accumulated?

### Exercise 4 — Generating product variants

Given colors `["Black", "White"]` and sizes `["S", "M", "L"]`, predict the result of `map2Array` and the number of elements produced. Then compare with `zipWith` on the same two lists.

### Exercise 5 — Applicative or Monad?

Classify these scenarios:

1. Reading two independent fields and combining them into a record.
2. Reading a user ID and using it to build a request for transaction history.
3. Turning the quantity inside `Some(3)` into a string.
4. Merging two independent error message lists.

State the primary operation and why.

### Exercise 6 — Checking the laws

With the implemented `Option`, verify:

~~~text
ap(pure(id), Some(3)) = Some(3)
ap(pure(x => x + 2), pure(5)) = pure(7)
~~~

Test similarly with `None`. Explain why structural/value comparison is more suitable than `===` reference comparison.

### Exercise 7 — Designing safe Tasks

Two independent Tasks read configuration and product catalog. Describe the pros and cons of using `Promise.all` inside `map2Task` versus sequential execution. If one Task fails while the other is writing data, what must be controlled?

### Suggested answers

- **Exercise 1:** `Some(9)`, `None`, `Some(8)`. When either `Option` is `None`, the `combine` function in `map2Option` is not called.
- **Exercise 2:** After `map(fa)`, we obtain `Option<(B → C)>`; `ap` with `Option<B>` yields `Option<C>`. Currying turns a two-argument function into a one-argument function returning a function.
- **Exercise 3:** `Validation` accumulates all three errors in field order. `Result` keeps the first error per its contract. Accumulate when checks are independent and you want to report all errors in one pass.
- **Exercise 4:** Cartesian product creates 6 pairs; `zip` creates 2 pairs by index. The two goals are different.
- **Exercise 5:** (1) Applicative; (2) Monad/`flatMap`; (3) Functor/`map`; (4) Applicative `Validation` or error-list concatenation depending on the model.
- **Exercise 6:** Both equations hold under `Option` semantics. With `None`, `ap(pure(id), None) = None`. Freshly created `Some` objects can be `!==` by reference while still equal by value.
- **Exercise 7:** `Promise.all` can reduce total wait time for two independent tasks; sequential execution can be helpful when limiting load or enforcing ordering constraints. `Promise.all` does not automatically cancel other tasks when one branch fails; appropriate cancellation/rollback/idempotency policies are required.

## Key takeaways

- **Functor** expresses **mapping a function `A → B` over a context `F<A>`**; **Applicative** adds **`pure`** and **`ap`** to combine multiple independently specified contexts.
- We can derive **`map(fa, f) = ap(pure(f), fa)`** and build **`map2`** using `map` and `ap`. These functions must obey the Applicative laws and remain consistent with Functor.
- **`Option`** combines data if all branches are `Some`; **`Result`** can keep the first error; **`Validation`** can accumulate all independent errors; **`Array`** under Cartesian product generates all combinations.
- **Applicative and Monad** both extend Functor's power, yet Monad's **`flatMap`** additionally expresses a subsequent computation depending on **a value received in an earlier step**.
- Context-combination rules **do not automatically decide** parallel execution, task cancellation, exception catching, or purity. Cost, error order, mutable state, and side effects must still be designed explicitly.

When you can distinguish **transforming a single value in context**, **combining multiple independent contexts**, and **chaining dependent computations**, you will know when to use `map`, Applicative, or `flatMap`—making your functional programming pipelines easier to reason about and test.
