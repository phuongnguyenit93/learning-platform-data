# Nullary Functions, Multi-Parameter Functions, and Input Representations

In *functional programming*, a **function** is a way of describing a transformation or computation from **inputs** to **outputs**. A function may declare zero parameters, accept one parameter, or accept multiple parameters. However, **the syntactic parameter count alone is not enough to conclude whether a function is pure**, or which data it actually depends on.

This lesson belongs to the **Functions and Expressions** chapter of the **FUNCTIONAL_PROGRAMMING** module. It focuses on how inputs are represented in the functional model: zero-argument functions, multi-argument functions, tuples/records, currying, partial application, optional parameters, variadic parameters, closures, and side-effect boundaries. TypeScript examples illustrate how mathematical ideas turn into testable software designs; a few comparisons with lambda calculus and Haskell clarify differences between **formal models** and **real-language semantics**.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a **declared parameter** from a **call-site argument**, and syntactic parameter count from the amount of data that actually determines the result.
2. Describe zero-argument functions with the type `() => A`, knowing when they represent a pure computation, a deferred **thunk**, or a side-effecting call.
3. Compare ways of representing multiple inputs: multiple direct parameters, **tuples**, **records/objects**, and **curried functions**.
4. Apply **partial application**, **currying/uncurrying**, higher-order functions, and composition without confusing them with producing precomputed values.
5. Design optional parameters, default values, `rest` parameters, and validated inputs using appropriate data types.
6. Detect hidden dependencies via external variables, clocks, I/O, and mutable state; convert them into **explicit inputs** or isolate them at side-effect boundaries.
7. Choose readable, business-appropriate, testable input interfaces without making false assumptions about evaluation order.

## 1. What Does a Function Take and Return?

At the model level, a function from set/type `A` to `B` is written:

\[
f : A \to B
\]

Read as "function `f` takes a value of `A` and produces a value of `B`." For a **total** function in mathematics, every value in domain `A` has a result in `B`. In real programming languages, a call can **throw an error, fail to terminate, or perform side effects**, so an ordinary type signature `A → B` does not guarantee totality.

TypeScript example:

```ts
const square = (x: number): number => x * x;

square(4);  // 16
square(-3); // 9
```

In the declaration `(x: number)`, `x` is the function's **parameter**. In the expression `square(4)`, `4` is the **argument** passed in.

| Concept | Example | Role |
| --- | --- | --- |
| Parameter | `x` in `(x: number) => ...` | Name of the data the function body receives |
| Argument | `4` in `square(4)` | Value or expression supplied at the call site |
| Input type | `number` | Contract of the accepted data domain |
| Output type | `number` | Type contract of the return value |
| Function call | `square(4)` | Applying the function to an argument |
| Function value | `square` | The function as a value that can be passed or stored |

Functions in FP are commonly treated as **first-class values**: they can be assigned to variables, passed into another function, or returned from a function. This is the prerequisite for **higher-order functions**, **currying**, and **composition**.

## 2. Zero-Argument Functions: What Does `() => A` Mean?

A **zero-argument function** (*nullary function*) declares no explicit parameters:

```ts
const getFortyTwo = (): number => 42;

getFortyTwo(); // 42
```

Its TypeScript type is:

```ts
type Supplier<A> = () => A;
```

A value of `Supplier<number>` means "when called with no arguments, it yields a `number` if the function completes normally." It **does not say whether the value is pre-held or computed**, and it **does not prove the function is pure**.

### 2.1. Zero-Argument Functions Can Be Completely Pure

```ts
const constantName = (): string => "Lambda";

constantName(); // "Lambda"
constantName(); // "Lambda"
```

If `constantName` neither reads mutable state nor causes effects, calling `()` repeatedly produces the same result. We can regard this as a constant computation.

A pure zero-argument function can be necessary when an API expects a **callback**:

```ts
const createDefaultLabel = (): string => "Untitled";
```

However, if you only need a constant and have no reason to defer evaluation, using it directly:

```ts
const defaultLabel = "Untitled";
```

is usually simpler than wrapping the value inside a function.

### 2.2. Zero-Argument Functions Can Also Depend on the Environment

```ts
const currentTime = (): number => Date.now();
const randomNumber = (): number => Math.random();
```

Even with zero arguments, results change with time or external randomness. These are **not pure functions in the sense of depending solely on explicit inputs**.

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

next(); // 1
next(); // 2
```

`next()` has the **exact same empty argument list**, yet its result depends on `counter` state and calling it mutates state. Purity cannot be inferred from parameter count.

### 2.3. When Should Zero-Argument Functions Be Used?

- To **defer** computation until actually needed.
- As a callback for APIs expecting a value *supplier/provider*.
- To wrap an action meant to run at an intentional **I/O boundary**.
- As a *factory* creating a fresh object according to a clear policy.
- To return a fixed value when an interface requires a function.

The downside is that `() => A` **does not advertise hidden dependencies**. For business logic needing reproducibility and testing, consider passing data/environment explicitly rather than having a zero-argument function read external dependencies on its own.

## 3. Formal Perspective: Zero-Argument Functions and the `Unit` Type

In pure lambda calculus, the core syntax only needs **single-variable abstraction**:

```text
λx. M
```

Hence, a "parameterless" function is not a mandatory primitive syntactic form in the core model. In typed systems with a **unit type `Unit`** — a type with a single canonical value `()` — we can model a function needing no input data as:

\[
\operatorname{constant} : Unit \to A
\]

Because `Unit` has only one value, the function does not actually have **multiple input choices**. Example in Haskell syntax:

```haskell
constant :: () -> Int
constant () = 42

answer = constant ()
```

`()` in Haskell serves both as the unit type in type declarations and as the unit value in call expressions. **Do not completely equate** it with TypeScript's `void` or JavaScript mechanisms that return `undefined`.

To visualize in TypeScript:

```ts
type Unit = Readonly<{ tag: "unit" }>;
const unit: Unit = { tag: "unit" };

const constant = (_: Unit): number => 42;

constant(unit); // 42
```

In this example, `Unit` is an **optional representation convention** to illustrate a single-parameter function receiving a unit value. TypeScript does not automatically restrict objects solely because they share a tag; this is not a full formal model of the unit type.

**Academic note:** "syntactically zero parameters" and "taking one value of a single-element type" are two closely related ways of expressing input information in a suitable model. However, runtime effects such as reading a clock or writing logs **do not disappear** merely by using `Unit`.

## 4. Single-Parameter Functions: Choosing Explicit Input Domains

Single-parameter functions are the easiest form to compose:

```ts
const normalize = (text: string): string =>
  text.trim().toLowerCase();

const length = (text: string): number =>
  text.length;

const normalizedLength = (text: string): number =>
  length(normalize(text));

normalizedLength("  ABC  "); // 3
```

Types:

```text
normalize        : string → string
length           : string → number
normalizedLength : string → number
```

From a design standpoint, having exactly one parameter makes it easy to pass functions into APIs like `map`, `filter`, and `compose`. Yet **a single parameter can be a structure holding many facts**, such as a record containing `price`, `quantity`, and `currency`.

Therefore, do not confuse **syntactic parameter count** with **the amount of input information** a function uses.

## 5. Direct Multi-Parameter Functions

In JavaScript/TypeScript, a function accepts multiple parameters by listing them:

```ts
const calculateTotal = (
  unitPrice: number,
  quantity: number,
  discountRate: number
): number => unitPrice * quantity * (1 - discountRate);

calculateTotal(100, 3, 0.1); // 270
```

Semantically, the function receives an **input triple**. Mathematical notation:

\[
calculateTotal : Number \times Number \times Number \to Number
\]

The Cartesian product `A × B × C` is the set of corresponding triples `(a,b,c)`; this is a way of describing a **composite input domain**, without requiring the program to use an actual runtime tuple.

Direct multi-parameter functions have advantages:

- Concise when there are few parameters with clear roles.
- Idiomatic in JavaScript APIs.
- Easy to read when call sites are near the definition and parameter types are distinct.

Drawbacks to weigh:

```ts
calculateTotal(100, 3, 0.1);
```

All three numeric values share the `number` type; if `unitPrice` and `quantity` are accidentally swapped, TypeScript may still **report no error**, even though business logic is broken.

```ts
calculateTotal(3, 100, 0.1); // 270: coincidental match due to multiplication
```

When a problem has multiple inputs of the same type with **different meanings**, a **record with named fields** is usually easier to understand.

## 6. Single Tuple Parameter: Grouping Multiple Inputs by Position

A **tuple** is a structure with a specified number of positions and corresponding types:

```ts
type PriceInput = readonly [
  unitPrice: number,
  quantity: number,
  discountRate: number
];

const calculateFromTuple = (
  [unitPrice, quantity, discountRate]: PriceInput
): number => unitPrice * quantity * (1 - discountRate);

const input: PriceInput = [100, 3, 0.1];

calculateFromTuple(input); // 270
```

The function type is now:

```text
PriceInput → number
```

Although it still carries three pieces of data, the function receives **one explicit argument** at the call site: a tuple value.

### When Tuples Fit

- Data with a **fixed number of positions**, such as coordinates `(x,y)`, an interval `[start,end]`, or a pair of results.
- Two or three elements whose natural order is universally agreed upon.
- Intermediate input/output values inside algorithms.

### Risks of Tuples

```ts
const ambiguous: PriceInput = [3, 100, 0.1];
```

TypeScript tuple labels help readers in an IDE, yet **they are not distinct nominal types**: a tuple of numbers can still have its numeric elements swapped without being caught.

Things to watch:

- Positions must have precise meanings.
- Element count and types must have a clear contract.
- `readonly` helps prevent tuple mutation at the type level, though it does not freeze the array at runtime.

Some libraries pick tuples for concise positional manipulation; however, for business entities with many fields, **records usually carry clearer meaning**.

## 7. Single Record/Object Parameter: Named Inputs

We can use a record so every piece of data has an explicit name:

```ts
type PriceRequest = Readonly<{
  unitPrice: number;
  quantity: number;
  discountRate: number;
}>;

const calculateFromRecord = (
  input: PriceRequest
): number =>
  input.unitPrice *
  input.quantity *
  (1 - input.discountRate);

calculateFromRecord({
  quantity: 3,
  discountRate: 0.1,
  unitPrice: 100
}); // 270
```

Destructuring can also be used:

```ts
const calculateFromRecord2 = ({
  unitPrice,
  quantity,
  discountRate
}: PriceRequest): number =>
  unitPrice * quantity * (1 - discountRate);
```

This is still a **single-parameter** function syntactically—that parameter is an object with three fields.

### Benefits

- Field names explain each value's **business role**.
- Property order at the call site **does not matter**.
- Easy to add optional fields in the future if consistent with API compatibility.
- Easy to pass a structured value across layers without depending on positional order.

### Trade-offs

- Requires creating/passing an object; has allocation/field-lookup overhead depending on the case.
- Avoid dumping all system inputs into one giant "God object."
- Easy to accidentally create hidden coupling if the input object includes a DB client, HTTP request, logger, or unrelated data.

**Practical choice:** if three parameters share the same type or multiple business rules make each value's meaning critical, a record usually improves clarity. If there are just two numbers `min` and `max` in a small math helper, direct parameters may suffice.

## 8. Currying: From Multi-Parameter Functions to a Chain of Single-Parameter Functions

**Currying** is a structural transformation:

\[
(A \times B \to C)
\;\longleftrightarrow\;
(A \to (B \to C))
\]

Direct multi-parameter form:

```ts
const addDirect = (a: number, b: number): number => a + b;

addDirect(2, 3); // 5
```

Curried form:

```ts
const addCurried = (a: number) =>
  (b: number): number => a + b;

addCurried(2)(3); // 5
```

The second form **takes `a` and returns a new function taking `b`**. In the simplest lambda calculus notation:

```text
λa. λb. a + b
```

Addition in this example is an extended operator for illustration; pure lambda calculus does not need built-in primitive addition.

### Why Is Currying Useful?

It enables **fixing part of the input** to create a reusable function:

```ts
const addTax = (rate: number) =>
  (amount: number): number => amount * (1 + rate);

const addVat = addTax(0.1);

addVat(100); // 110
addVat(200); // 220
```

`addTax(0.1)` is a function accepting `amount`. `rate` is retained in the **closure** created by the first call.

### Type Reading Convention

In function type notation, arrows usually **associate to the right**:

```text
A → B → C = A → (B → C)
```

Do not misread it as:

```text
(A → B) → C
```

In TypeScript, both can be written, yet they are **two completely different types**.

## 9. `curry` and `uncurry`: Converting Between Representations

For two-argument functions, we can write type adapters explicitly:

```ts
function curry2<A, B, C>(
  f: (a: A, b: B) => C
): (a: A) => (b: B) => C {
  return a => b => f(a, b);
}

function uncurry2<A, B, C>(
  f: (a: A) => (b: B) => C
): (a: A, b: B) => C {
  return (a, b) => f(a)(b);
}
```

Example:

```ts
const power = (base: number, exponent: number): number =>
  base ** exponent;

const curriedPower = curry2(power);

curriedPower(2)(3); // 8

const directPower = uncurry2(curriedPower);

directPower(2, 3); // 8
```

An adapter for tuple types:

```ts
function tupled2<A, B, C>(
  f: (a: A, b: B) => C
): (pair: readonly [A, B]) => C {
  return ([a, b]) => f(a, b);
}

const multiply = (a: number, b: number) => a * b;
const multiplyPair = tupled2(multiply);

multiplyPair([4, 5]); // 20
```

**Important caveat:** these representations can be **equivalent in computed value** for pure functions on valid inputs, yet in JavaScript they are not necessarily equivalent across all runtime observations:

- The curried form allocates extra closures.
- `f(a)(b)` differs from `f(a,b)` in invocation timing and layer evaluation order.
- Parameter length reflected via `function.length`, `this`, stack traces, and function identity may differ.
- For functions with side effects or reading mutable state, **splitting the call into two invocations** can alter the result or when effects occur.

Do not rewrite an effectful API using currying and assume **every** behavior remains identical.

## 10. How Does Partial Application Differ from Currying?

**Partial application** is the operation of **fixing some arguments ahead of time** to produce a new function accepting the remaining arguments.

Example from a multi-parameter function:

```ts
const formatAmount = (
  currency: string,
  amount: number
): string => `${amount} ${currency}`;

const inVND = (amount: number): string =>
  formatAmount("VND", amount);

inVND(150); // "150 VND"
```

The original function does not need to be written in curried form to perform partial application. We can write a generic two-parameter helper:

```ts
function partialFirst<A, B, C>(
  f: (a: A, b: B) => C,
  fixed: A
): (b: B) => C {
  return b => f(fixed, b);
}

const formatVND = partialFirst(formatAmount, "VND");

formatVND(150); // "150 VND"
```

Comparison:

| Concept | What Changes | Example |
| --- | --- | --- |
| Currying | Converts a multi-input function into a chain of single-input functions | `(a,b) => c` to `a => b => c` |
| Partial application | Pre-fixes some inputs to obtain a function with fewer inputs | `formatAmount("VND", amount)` into `amount => ...` |
| Closure | A function retains access to bindings from its creation scope | `fixed` used by the returned function |
| Function composition | The result of one function becomes the input of another | `f(g(x))` |

**Currying often makes partial application feel more natural**, yet the two concepts are not the same. Partial application can be applied directly to a multi-parameter function.

## 11. Potentially Missing Inputs: Optional, Default, and `Option`

An **optional** parameter can carry several distinct meanings. We must distinguish:

1. **The caller omitted the parameter**, and a sensible default value exists.
2. **Data is genuinely absent in the domain**, and that absence must be preserved.
3. **Missing input is a contract error**, requiring a structured error response.

### 11.1. Optional Parameters

```ts
const greet = (name?: string): string =>
  `Hello, ${name ?? "friend"}!`;

greet("An"); // "Hello, An!"
greet();     // "Hello, friend!"
```

`name?: string` allows the value inside the body to be `undefined`. The `??` operator selects the fallback only when the value is `null` or `undefined`, **not** replacing an empty string `""`.

### 11.2. Default Parameters

```ts
const greetWithDefault = (
  name: string = "friend"
): string => `Hello, ${name}!`;

greetWithDefault();          // "Hello, friend!"
greetWithDefault(undefined); // "Hello, friend!"
greetWithDefault("An");      // "Hello, An!"
```

In JavaScript, a **default initializer** is used when the actual argument at that position is `undefined` or omitted; it does **not** automatically trigger for `null`.

```ts
const choose = (value = 10) => value;

choose();          // 10
choose(undefined); // 10
choose(null as any);// null: does not trigger default.
```

The line with `as any` only illustrates runtime semantics and is not recommended for bypassing type checks.

**Watch out for side effects in default initializers:**

```ts
let calls = 0;

const makeCode = (
  code: string = `CODE-${++calls}`
): string => code;

makeCode(); // "CODE-1"
makeCode(); // "CODE-2"
```

The default value here **is evaluated when a call needs it**, not once as a constant at declaration time. The function depends on state and is impure.

### 11.3. `Option<T>` When Absence Is Business Data

If **having no phone number** is a valid profile state, express it explicitly:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

type Profile = Readonly<{
  userId: string;
  phone: Option<string>;
}>;
```

This prevents accidentally treating `undefined` as `""`, `"unknown"`, or a default phone number with a different business meaning.

**Rule of thumb:** default values are a **business or interface decision**; `Option` preserves absence. When **missing data is an error**, consider returning `Result` instead of filling in a value automatically.

## 12. Rest Parameters: Variable Number of Arguments

Some functions accept a **variable** number of values of the same kind. Use `rest`:

```ts
const sum = (...numbers: readonly number[]): number =>
  numbers.reduce((total, value) => total + value, 0);

sum();         // 0
sum(1, 2, 3);  // 6
```

`...numbers` gathers passed arguments into an array. The function is declared with **one rest parameter**, yet call sites can pass **0, 1, or more arguments**.

At the model level, `sum` can be seen as taking a **sequence of numbers**:

\[
sum : List(Number) \to Number
\]

If arguments are already in an array:

```ts
const values = [1, 2, 3] as const;

sum(...values); // 6
```

We can contrast two representations:

```ts
const sumArray = (values: readonly number[]): number =>
  values.reduce((a, b) => a + b, 0);

sumArray([1, 2, 3]); // 6
sum(1, 2, 3);        // 6
```

`sumArray` takes **one array**; `sum` takes a **variable number of arguments** and collects them into an array at runtime.

### Identity Element of Aggregation

For addition, `0` is the identity element, so `sum()` returning `0` makes sense. For other aggregations, an empty array **does not always have a sensible business result**:

```ts
const average = (values: readonly number[]): number | null =>
  values.length === 0
    ? null
    : values.reduce((a, b) => a + b, 0) / values.length;
```

Do not mechanically apply `reduce` to an empty array without an initial value, or return `NaN` without clarifying the contract. `Option`/`Result` types can be better when missing data must be handled explicitly.

## 13. Parameter Length, Argument Count, and Differences Between TypeScript and JavaScript

**Declared parameter count is not a fixed runtime guarantee.** JavaScript normally allows calling a function with fewer or more arguments than its parameter list; missing arguments become `undefined`, and extra arguments are usually ignored if the function does not use `arguments` or rest.

```ts
function first(a: unknown): unknown {
  return a;
}

first(10); // 10
```

At JavaScript runtime one could call `first()` or `first(10,20)`, whereas **TypeScript typically reports a type error** when calling with the wrong number of arguments per the declared signature (aside from optional, rest, or special configurations).

```ts
const add = (a: number, b: number): number => a + b;

// add(2);    // TypeScript: missing argument.
// add(2, 3, 4); // TypeScript: too many arguments.
```

Some runtime details to observe:

- `Function.length` counts formal parameters per JavaScript rules, **stopping before the first parameter with a default value**; rest parameters are excluded from this count.
- `Function.length` is **not** a complete description of the type contract or the number of usable inputs.
- Functions can use `arguments`, rest, closures, or `this` to access data not fully visible in the parameter list.

Example:

```ts
const withDefault = (a: number, b = 10) => a + b;
const withRest = (...values: number[]) => values.length;

withDefault.length; // 1
withRest.length;    // 0
```

**Do not write business logic depending on `function.length`** to infer valid argument counts. Rely on **types, validation, and explicit contracts**.

## 14. Closures and Hidden Inputs: What a Function Uses Beyond Parameters

Consider:

```ts
let taxRate = 0.1;

const totalWithTax = (price: number): number =>
  price * (1 + taxRate);

totalWithTax(100); // 110
taxRate = 0.2;
totalWithTax(100); // 120
```

The function declares **one parameter** `price`, yet its result actually depends on **two facts**: `price` and `taxRate` in the outer environment. Because `taxRate` can change, the function is not pure with respect to its explicit inputs.

An explicit design:

```ts
const calculateTotalWithTax = (
  price: number,
  taxRate: number
): number => price * (1 + taxRate);

calculateTotalWithTax(100, 0.1); // 110
calculateTotalWithTax(100, 0.2); // 120
```

Or bind configuration in a returned function:

```ts
const withTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

const withTenPercent = withTax(0.1);

withTenPercent(100); // 110
```

In the second version, `rate` is a **value passed explicitly when creating the function** and is not mutated in the example. `withTenPercent` is pure with respect to `price` assuming no unlisted side effects.

### Passing Environment as a Single Parameter

When multiple functions share configuration, we can pass a configuration object:

```ts
type TaxPolicy = Readonly<{
  rate: number;
  freeThreshold: number;
}>;

const tax = (
  amount: number,
  policy: TaxPolicy
): number =>
  amount >= policy.freeThreshold
    ? 0
    : amount * policy.rate;
```

Do not build an environment object containing **the entire application** just to pass it through every function. Each computation should accept **only the data it needs**. Injecting I/O ports like clocks, repositories, or HTTP clients belongs at the effectful orchestration boundary rather than inside pure computation functions.

## 15. Inputs as Domain Types: Preventing Role Mix-ups

A function taking two numbers:

```ts
const transfer = (fromAccountId: number, toAccountId: number) => {
  // ...
};
```

Nothing stops callers from **swapping the two numbers** at the type level. For values with distinct business meanings that share the same underlying representation, we can create **branded types** in TypeScript:

```ts
type AccountId = number & {
  readonly __brand: "AccountId";
};

type AmountCents = number & {
  readonly __brand: "AmountCents";
};
```

Such tagged types help prevent passing `AmountCents` where `AccountId` is expected, yet **do not replace runtime data validation**. Reliable constructors/decoders are needed to validate and construct verified values.

A more practical example uses a structural type for transactions:

```ts
type TransferRequest = Readonly<{
  fromAccount: string;
  toAccount: string;
  amountCents: number;
}>;

type TransferError =
  | Readonly<{ kind: "same_account" }>
  | Readonly<{ kind: "invalid_amount" }>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const validateTransfer = (
  request: TransferRequest
): Result<TransferRequest, TransferError> => {
  if (
    !Number.isSafeInteger(request.amountCents) ||
    request.amountCents <= 0
  ) {
    return {
      ok: false,
      error: { kind: "invalid_amount" }
    };
  }

  if (request.fromAccount === request.toAccount) {
    return {
      ok: false,
      error: { kind: "same_account" }
    };
  }

  return { ok: true, value: request };
};
```

This is only the **pure input-validation step**, not the money transfer itself. Reading balances, reserving funds, recording the transaction, and guaranteeing atomicity still belong to the I/O boundary and additional business rules.

**Keep input models close to semantics:** `quantity`, `price`, `age`, and `duration` may all be `number`, yet they have different bounds, units, and handling rules. A record with named fields plus validation can deliver far more value than forcing everything into a positional numeric signature.

## 16. Side Effects and Lazy Evaluation: Unexecuted Calls

Sometimes we do not want to pass just **a value**, but rather **a way to produce that value when needed**. That is a **thunk**:

```ts
type Thunk<A> = () => A;
```

Example of a fallback-selecting function:

```ts
function getOrElse<A>(
  value: A | null,
  fallback: Thunk<A>
): A {
  return value === null ? fallback() : value;
}

const fromCache = getOrElse(
  10,
  () => {
    console.log("Computing fallback");
    return 99;
  }
);
// fromCache = 10; does not log.
```

The `fallback` function **does not run** when `value` is already present. This differs from passing an already-computed result:

```ts
const expensive = (): number => {
  console.log("Computed");
  return 99;
};

const eagerResult = getOrElse(10, () => expensive());
// Also does not call expensive when 10 is already present.
```

If the API were changed to accept `fallback: A` and called as `getOrElse(10, expensive())`, JavaScript would **evaluate `expensive()` before entering the function**, even though it is never used afterward.

### A Thunk Is Not Memoization

```ts
let calls = 0;

const generated: Thunk<number> = () => {
  calls += 1;
  return calls;
};

generated(); // 1
generated(); // 2
```

Calling twice computes twice. **Call by need** is a lazy evaluation strategy that **shares results**; an ordinary thunk merely defers execution without automatically caching results.

A `() => Promise<A>` can also be used to **defer when an asynchronous task starts**:

```ts
type Task<A> = () => Promise<A>;

const loadText: Task<string> = () =>
  Promise.resolve("hello");

// Defining loadText does not invoke the task yet.
// loadText() creates the Promise when called.
```

However, an already-created `Promise` is not necessarily lazy; the executor of `new Promise` runs upon construction. Names like `Thunk`, `IO`, or `Task` are meaningful only when the **execution-timing contract** is implemented properly.

### Not Automatically Pure Just Because It Uses a Thunk

```ts
const logNow: Thunk<void> = () => console.log("hi");
```

`logNow` is a zero-argument function, yet **it has a side effect when called**. Deferral controls **when** an effect happens; it does not make the effect disappear.

## 17. Higher-Order Functions: Parameter Types Can Also Be Functions

A parameter does not have to be primitive data; it can be **another function**. This is a key point of FP.

```ts
function transform<A, B>(
  value: A,
  f: (input: A) => B
): B {
  return f(value);
}

const result = transform(5, n => n * 2);
// 10
```

`transform` takes two parameters: a value `A` and a function `A → B`. Mathematically, it receives a **value and a transformation**.

### Composing Two Functions

```ts
const compose = <A, B, C>(
  outer: (b: B) => C,
  inner: (a: A) => B
): ((a: A) => C) =>
  a => outer(inner(a));

const trim = (s: string): string => s.trim();
const length = (s: string): number => s.length;

const trimmedLength = compose(length, trim);

trimmedLength("  fp  "); // 2
```

`compose`'s types help guarantee that the output of `inner` matches the input of `outer`:

```text
inner: A → B
outer: B → C
compose(outer, inner): A → C
```

Representing typed functions as **inputs** to other functions underpins `map`, `filter`, `reduce`, Functor, and Monad. However, type compatibility does not prove callbacks lack side effects; pipeline transformation laws typically require pure functions and suitable equivalence relations.

## 18. Which Interface Should You Choose for Real Problems?

Suppose we need to calculate a shipping fee from **weight**, **distance**, and **service tier**. We have several choices:

### A. Multiple Direct Parameters

```ts
const feeDirect = (
  weightKg: number,
  distanceKm: number,
  priority: boolean
): number =>
  weightKg * 1000 + distanceKm * 200 + (priority ? 5000 : 0);
```

Call:

```ts
feeDirect(2, 5, true); // 8000
```

Pros: short, readable with few arguments. Cons: the two numbers can easily be swapped; a Boolean does not express meaning as clearly as a domain-specific type.

### B. A Tuple

```ts
type FeeTuple = readonly [
  weightKg: number,
  distanceKm: number,
  priority: boolean
];

const feeTuple = (
  [weightKg, distanceKm, priority]: FeeTuple
): number =>
  weightKg * 1000 + distanceKm * 200 + (priority ? 5000 : 0);

feeTuple([2, 5, true]); // 8000
```

Pros: convenient for formal operations or existing tuple data. Cons: numeric positions are easy to mix up without clear conventions.

### C. A Named-Field Record

```ts
type DeliveryRequest = Readonly<{
  weightKg: number;
  distanceKm: number;
  service: "standard" | "priority";
}>;

const feeRecord = ({
  weightKg,
  distanceKm,
  service
}: DeliveryRequest): number =>
  weightKg * 1000 +
  distanceKm * 200 +
  (service === "priority" ? 5000 : 0);

feeRecord({
  distanceKm: 5,
  service: "priority",
  weightKg: 2
}); // 8000
```

Pros: clarifies measurement units, avoids `boolean blindness` (*a Boolean variable that does not explain itself at call sites*), and scales easily when business attributes grow.

### D. Currying to Build Policy-Parameterized Functions

```ts
type FeePolicy = Readonly<{
  pricePerKg: number;
  pricePerKm: number;
  prioritySurcharge: number;
}>;

const makeFeeCalculator = (policy: FeePolicy) =>
  (delivery: DeliveryRequest): number =>
    delivery.weightKg * policy.pricePerKg +
    delivery.distanceKm * policy.pricePerKm +
    (
      delivery.service === "priority"
        ? policy.prioritySurcharge
        : 0
    );

const calculateFee = makeFeeCalculator({
  pricePerKg: 1000,
  pricePerKm: 200,
  prioritySurcharge: 5000
});

calculateFee({
  weightKg: 2,
  distanceKm: 5,
  service: "priority"
}); // 8000
```

This form **separates policy** from per-request data. You can inject a different policy for tests without reading config files or global variables inside the function.

**There is no single always-best form.** Choose based on:

- Number and roles of arguments.
- Stability of the API contract.
- Reusability and partial application needs.
- How often policy changes.
- Risk of swapping values of the same type.
- Performance and allocation overhead requirements.
- Whether data crosses serialization boundaries or stays internal.

## 19. Common Mistakes When Representing Inputs

| Claim | Why Is It Inaccurate? |
| --- | --- |
| "Zero-argument functions are always pure." | They can read time, randomness, I/O, or mutate external variables. |
| "A single-parameter function depends on only one piece of data." | That parameter can be a large record; a closure can also hold hidden data. |
| "Two `number` parameters are enough to prevent role mix-ups." | No; swapping `price` and `quantity` can still type-check. |
| "Currying and partial application are the same thing." | Currying transforms function structure; partial application fixes some arguments. |
| "`f(a)(b)` is always completely equivalent to `f(a,b)`." | With effects, call timing, closures, `this`, or identity, runtime observations can differ. |
| "`void`, `undefined`, and `Unit` are identical concepts." | They play different roles across type systems and languages; context matters. |
| "Optional parameters and default parameters mean the same thing." | Optional allows `undefined`; default also evaluates an initializer when omitted/`undefined`. |
| "A rest parameter is a static parameter count equal to the passed elements." | Rest gathers variable runtime arguments into an array. |
| "Using `readonly` guarantees runtime immutability." | TypeScript checks statically; data can still be mutated through another reference. |
| "A thunk can run multiple times yet always uses a cached result." | Deferral does not imply memoization. |
| "TypeScript guarantees all network inputs match their types." | External data requires runtime validation before treating it as domain types. |
| "Signature `(a:A,b:B)=>C` proves the function always returns `C`." | The function can throw, fail to terminate, or hit runtime errors. |

### A Very Real Bug: Default Values Destroying Information

```ts
const normalizeQuantity = (quantity = 1) => quantity;

normalizeQuantity(); // 1
```

In an order form, if the user **forgot to enter a quantity** yet business rules require it, defaulting to `1` can mask the error. Using a default is only appropriate when **business policy permits** choosing that value automatically.

### Another Mistake: Over-Bundling

```ts
type Everything = {
  httpRequest: unknown;
  database: unknown;
  logger: unknown;
  user: unknown;
  settings: unknown;
};
```

A fee-calculation function needing only `DeliveryRequest` and `FeePolicy` should not accept that entire object. **Few parameters do not mean few dependencies** if the single parameter carries the entire application state.

## 20. Practice: Separating Input, Validation, and Pure Computation

Suppose a form accepts `quantity` as a string. The pure pricing function should accept only a **validated quantity**, without touching the DOM, query string, or network responses.

Define an input error type:

```ts
type QuantityError =
  | Readonly<{ kind: "not_integer"; raw: string }>
  | Readonly<{ kind: "outside_range"; min: number; max: number }>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;
```

Create a parser:

```ts
const parseQuantity = (
  raw: string
): Result<number, QuantityError> => {
  const text = raw.trim();

  if (!/^[0-9]+$/.test(text)) {
    return {
      ok: false,
      error: { kind: "not_integer", raw: text }
    };
  }

  const quantity = Number(text);

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return {
      ok: false,
      error: { kind: "outside_range", min: 1, max: 100 }
    };
  }

  return { ok: true, value: quantity };
};
```

A UI-independent calculation function:

```ts
type PricePolicy = Readonly<{
  unitPriceCents: number;
  discountRate: number;
}>;

const calculateCents = (
  quantity: number,
  policy: PricePolicy
): number =>
  Math.round(
    quantity * policy.unitPriceCents * (1 - policy.discountRate)
  );
```

With an example:

```ts
const policy: PricePolicy = {
  unitPriceCents: 1000,
  discountRate: 0.1
};

const parsed = parseQuantity("3");

if (parsed.ok) {
  const total = calculateCents(parsed.value, policy);
  // total === 2700
}
```

We have two layers:

```mermaid
flowchart TD
    A["String input from form/API"] --> B["parseQuantity(raw)"]
    B --> C{"Result?"}
    C -->|Err| D["Report input error"]
    C -->|Ok| E["quantity: valid number"]
    E --> F["calculateCents(quantity, policy)"]
    F --> G["total: number"]
```

However, **the pricing step above is an illustrative model**. In a real monetary system, `policy` must be validated, currency units and rounding rules defined, and safe-integer bounds checked; floating-point discount rates may not suit every product. If exact arithmetic is required, discounts can be represented as **integer numerator/denominator** and calculated with safe integers or `bigint` under explicit rounding rules.

The key lesson: **parsing inputs, applying rules, and performing I/O** are separate responsibilities. Separating them lets the exact same `calculateCents` serve web, CLI, batch jobs, or UI-free tests.

## 21. Exercises and Sample Solutions

### Exercise 1 — Classify Parameter Counts

Given:

```ts
const a = () => 5;
const b = (x: number) => x * 2;
const c = (x: number, y: number) => x + y;
const d = ({ x, y }: { x: number; y: number }) => x + y;
```

Question: how many **declared parameters** does each function have, and which functions actually use two input facts?

**Answer:** `a` has 0; `b` has 1; `c` has 2; `d` has 1 destructured object parameter. Both `c` and `d` use two data facts `x` and `y`, despite differing syntax.

### Exercise 2 — Check Purity

```ts
let setting = 10;
const f = (): number => setting * 2;
```

Is `f` pure with respect to explicit inputs? Fix it to make testing easy.

**Answer:** No, if `setting` can change externally between calls; calling `()` can yield different results. Fix:

```ts
const twice = (setting: number): number => setting * 2;
```

Then callers **pass the concrete value explicitly**, rather than letting the function read an outer variable.

### Exercise 3 — Convert Two Parameters to a Tuple

Given:

```ts
const distance = (x: number, y: number): number =>
  Math.hypot(x, y);
```

Write a function accepting a two-number tuple.

**One Solution:**

```ts
const distanceTuple = (
  [x, y]: readonly [number, number]
): number => Math.hypot(x, y);

distanceTuple([3, 4]); // 5
```

### Exercise 4 — Convert Multiple Parameters to a Record

```ts
const makeUser = (
  id: string,
  active: boolean
) => ({ id, active });
```

Create a `UserInput` type and a function taking a record, avoiding confusing `active` with another Boolean.

**Hint:**

```ts
type UserInput = Readonly<{ id: string; active: boolean }>;

const makeUserFromRecord = ({ id, active }: UserInput) =>
  ({ id, active });

makeUserFromRecord({ active: true, id: "u1" });
```

### Exercise 5 — Currying and Partial Application

Given:

```ts
const multiply = (a: number, b: number): number => a * b;
```

Create a `triple` function **without modifying `multiply`**.

**One Solution:**

```ts
const triple = (b: number): number => multiply(3, b);

triple(7); // 21
```

This is **partial application**. If you want a curried form:

```ts
const multiplyCurried = curry2(multiply);
const tripleCurried = multiplyCurried(3);
```

### Exercise 6 — Optional and Default

Explain the outputs:

```ts
const label = (name = "Guest") => `Hi ${name}`;

label();
label(undefined);
label("");
```

**Answer:** `"Hi Guest"`, `"Hi Guest"`, and `"Hi "`, respectively. An empty string is a present value; the default **does not** replace it.

### Exercise 7 — Rest and Empty Input

Given:

```ts
const product = (...values: number[]) =>
  values.reduce((result, x) => result * x, 1);
```

What does `product()` return? Why is `1` reasonable here?

**Answer:** It returns `1`, because `1` is the **multiplicative identity**. Just as an empty sum can return `0`, an empty product can return `1` by algebraic convention. If business rules disallow empty lists, validate separately instead of silently returning the identity.

### Exercise 8 — Thunk and Execution Timing

```ts
const create = () => {
  console.log("RUN");
  return 10;
};

const value = create();
const thunk = () => create();
```

When does the log appear?

**Answer:** `create()` runs immediately when assigning `value`, printing `"RUN"` once. When assigning `thunk`, `create` **has not run yet** through that function; each call to `thunk()` prints once more.

### Exercise 9 — Choose Parameter Representation

A fee calculation function needs `region`, `service`, `weightKg`, `distanceKm`, `insuranceCents`, `isFragile`. Should it use six direct parameters or a record?

**Suggested Answer:** A **record with named fields and domain types** is usually easier to read, reduces mixing up same-typed parameters, and adapts smoothly to rule changes. You can split `DeliveryRequest` and `DeliveryPolicy` if one group represents the request and the other represents policy; avoid dumping unrelated things into one giant object.

### Exercise 10 — Bug When Data Comes from an API

A function declares:

```ts
const charge = (amount: number) => amount * 2;
```

Can you pass `JSON.parse(body)` directly and trust TypeScript to guarantee `amount` is a finite positive number?

**Answer:** No. Data from JSON is untrusted runtime data; you must validate its type, value range, currency unit, and business rules before passing it into computations. The signature `number → number` does not encode every business constraint.

## 22. Checklist for Designing Function Inputs

Before finalizing a function, answer:

1. **What data does the function truly depend on?** Are there hidden dependencies via closures, external state, clocks, or I/O?
2. **Does it need parameters at all?** If it needs no data and only returns a constant, would a direct value be simpler?
3. **Direct parameters or a record?** Are same-typed arguments easy to swap? Do field names clarify meaning?
4. **Is a tuple appropriate?** Is positional order stable and natural?
5. **Is there an opportunity for currying/partial application?** Can part of the input be fixed to reuse the function?
6. **What does a missing parameter mean?** Valid with a default, absent value as `Option`, or an error needing `Result`?
7. **Does variable-length input have a rule for the empty case?** Does `rest`/list have an identity element or should it report an error?
8. **Has external data been validated?** Do static types reflect runtime rules?
9. **Can callbacks have side effects?** Are invocation timing, call count, and lazy evaluation made explicit?
10. **Can the function be tested purely with input–output data?** Or must you spin up DB/HTTP/UI just to test one calculation?
11. **Does the output type clearly state expected failures?** Are `Option`, `Result`, or domain types better than arbitrarily returning `null`?
12. **How do cost and readability balance?** Does an extra record, tuple, or closure genuinely bring value over direct parameters?

**Key takeaway:** nullary functions, multi-parameter functions, tuples, records, and currying are **ways to organize input interfaces**. They do not by themselves determine purity, totality, or whether side effects occur. When inputs are explicitly modeled with **business-meaningful types and values**, functions become easy to compose, easy to test, and free of hidden dependencies; that is a crucial first step toward building pure computations and controlling effects in software design.
