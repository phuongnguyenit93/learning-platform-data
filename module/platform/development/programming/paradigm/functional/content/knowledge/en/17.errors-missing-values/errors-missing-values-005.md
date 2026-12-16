# Transforming Successful Results Without Losing Errors

When processing data, we often want to pass the result of one step as input to another: parsing a price from a string, computing tax, formatting the price, and displaying it. Yet every step can fail. If the program turns an error into a default value or ignores it to keep computing, wrong data can appear as a valid result.

An important principle of functional programming is: **transform a value only when the computation succeeds; if it has already failed, preserve the error information and pass it along to where it is meant to be handled**. The `Result` structure (often also called `Either` in functional libraries) expresses this principle with data types and transformations governed by clear laws.

This lesson belongs to the **Errors and Missing Values** chapter of the **FUNCTIONAL_PROGRAMMING** module. The overarching mindset is separating pure computation from side effects, keeping data immutable where possible, using higher-order functions to compose steps, and understanding the connection to `Functor`/`Monad`. The purpose is not to replace every `try/catch` statement with complex abstractions, but to **avoid losing the meaning of failure during transformations**.

## 1. Learning objectives

After this lesson, you can:

1. Model a computation that can succeed or fail using `Result<T, E>`.
2. Write `mapResult` to run the callback only on the success branch `Ok` and preserve the error branch `Err`.
3. Distinguish `map`, `mapError`, `flatMap`, and the final handling operation `match`.
4. Compose multiple transformation steps without repeating manual error checks at each step.
5. Explain the `identity` and `composition` laws of `map`, along with limitations when callbacks have side effects.
6. Preserve structured error information and error origin, and distinguish missing data from invalid data.
7. Use `Promise<Result<T, E>>` in asynchronous workflows without confusing a rejected Promise with `Err`.
8. Choose properly between **stopping at the first error** and **collecting multiple independent errors**; know when to use explicit code instead of generic abstractions.

## 2. Why is losing an error more dangerous than a wrong value?

Suppose a service receives a price from a form. The following code returns `0` when the data cannot be converted to a number:

```ts
function parseAmountUnsafe(raw: string): number {
  const value = Number(raw);
  return Number.isFinite(value) ? value : 0;
}

console.log(parseAmountUnsafe("125000")); // 125000
console.log(parseAmountUnsafe("not-a-number")); // 0
```

The input `"not-a-number"` became `0`, yet `0` can be a **valid value** in the business domain (100% discount, free gift, or zero balance). After conversion, the program can no longer tell whether `0` came from real data or an input error.

Another approach is throwing an exception:

```ts
function parseAmountOrThrow(raw: string): number {
  const value = Number(raw);
  if (!Number.isFinite(value)) {
    throw new Error("Invalid amount");
  }
  return value;
}
```

Exceptions can fit at certain boundaries, yet for **anticipated input errors**, throwing pushes the failure path outside the return type `number`. Callers must know the additional exception contract and remember to catch it.

`Result` makes both possibilities explicit in the type:

```text
Input
   |
   v
Parse value
   |
   +---- success --> Ok(125000) --> transform --> Ok(137500)
   |
   +---- failure --> Err(InvalidAmount) ---------> Err(InvalidAmount)
```

The failure branch **does not pass through the tax-calculation function**, and is not replaced by an unfounded default number.

## 3. Defining `Result<T, E>` in TypeScript

A basic implementation uses a **discriminated union**:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Where:

- `T` is the **success value** type.
- `E` is the **error** type, which may be a string, an object, or a business-defined union type.
- `ok: true` / `ok: false` are discriminant tags enabling safe type narrowing in TypeScript.
- `Readonly` expresses the intent not to reassign fields via the type system; this is **not** a runtime deep-freeze mechanism.
- `never` in the constructors indicates that branch holds no value of the opposite side. Thus `ok(value)` can be used wherever `Result<T, E>` is needed for any error type.

Example:

```ts
type InputError =
  | Readonly<{ code: "EMPTY" }>
  | Readonly<{ code: "INVALID_NUMBER"; raw: string }>;

const success: Result<number, InputError> = ok(125_000);

const failure: Result<number, InputError> =
  err({ code: "INVALID_NUMBER", raw: "abc" });
```

Instead of asking "could this value be `null` or could it throw?", readers see **two intentional branches** directly in the function signature.

### Using the discriminated branch

```ts
function describe<T, E>(result: Result<T, E>): string {
  if (result.ok === false) {
    return "Error";
  }

  // TypeScript knows result.value has type T here.
  return "Success";
}
```

Checking `result.ok === false` avoids confusing the error branch's `false` with `T` values that could be `0`, `false`, or an empty string.

## 4. `mapResult`: transforming only on success

This is the central operation of this lesson:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) {
    return result;
  }

  return ok(transform(result.value));
}
```

The type of `mapResult` reads as:

\[
\operatorname{mapResult}:
\operatorname{Result}(A,E)
\times (A\to B)
\longrightarrow
\operatorname{Result}(B,E)
\]

We **change the success type from `A` to `B`**, while **preserving the error type `E`**.

### Two-branch outcomes

```ts
const addVat = (amount: number): number =>
  Math.round(amount * 1.1);

const a: Result<number, string> = ok(100_000);
const b: Result<number, string> = err("Invalid input");

console.log(mapResult(a, addVat));
// { ok: true, value: 110000 }

console.log(mapResult(b, addVat));
// { ok: false, error: "Invalid input" }
```

For `Err`, `mapResult`:

1. Does not call `transform`.
2. Does not alter error data.
3. Does not fabricate a fake success value.
4. Returns a valid `Result<B, E>`, even though no `B` value ever existed.

We can summarize this in a table:

| Input data | Does callback run? | Result |
| --- | --- | --- |
| `Ok(a)` | Yes, with `a` | `Ok(f(a))` |
| `Err(e)` | No | `Err(e)` |

**Practical benefit:** The business function `addVat` only needs to take a number and return a number. It does not have to know how `Err` is structured. `mapResult` is responsible for preserving the success/failure context.

### Example with a trace to verify

```ts
let calls = 0;

const double = (n: number): number => {
  calls += 1;
  return n * 2;
};

const failed: Result<number, string> = err("INVALID");
const outcome = mapResult(failed, double);

console.log(outcome); // { ok: false, error: "INVALID" }
console.log(calls);   // 0
```

Note that `double` has a side effect solely to **observe whether the callback was invoked**. In business code, pure callbacks should be used so transformations remain easy to reason about and refactor.

## 5. Complete example: parse then format an amount

Let us define a structured error:

```ts
type AmountError =
  | Readonly<{ kind: "EMPTY_AMOUNT" }>
  | Readonly<{ kind: "INVALID_AMOUNT"; raw: string }>
  | Readonly<{ kind: "NEGATIVE_AMOUNT"; amount: number }>;

function parseAmount(raw: string): Result<number, AmountError> {
  const trimmed = raw.trim();

  if (trimmed === "") {
    return err({ kind: "EMPTY_AMOUNT" });
  }

  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    return err({ kind: "INVALID_AMOUNT", raw });
  }

  if (value < 0) {
    return err({ kind: "NEGATIVE_AMOUNT", amount: value });
  }

  return ok(value);
}

function formatAmount(amount: number): string {
  return amount.toLocaleString("vi-VN") + " VND";
}
```

`Number` is an illustrative choice. If a currency application requires exact precision, define the smallest unit, numeric type, and rounding policy before calculating.

Then format only on the success result:

```ts
const valid = mapResult(parseAmount("125000"), formatAmount);
const invalid = mapResult(parseAmount("-5"), formatAmount);

console.log(valid);
// { ok: true, value: "125.000 VND" }

console.log(invalid);
// { ok: false, error: { kind: "NEGATIVE_AMOUNT", amount: -5 } }
```

Although the success type changes from `number` to `string`, the error information remains `AmountError`. Consequently, the UI layer knows precisely whether to display "Missing amount", "Not a number", or "Negative amount".

### Composing multiple transformations guaranteed to succeed

Suppose we already have a valid amount and want to add a service fee then produce a label:

```ts
const addFee = (amount: number): number => amount + 15_000;
const toLabel = (amount: number): string =>
  "Total payment: " + formatAmount(amount);

const first = mapResult(parseAmount("100000"), addFee);
const finalResult = mapResult(first, toLabel);

// Ok("Total payment: 115.000 VND")
```

This is a **`Result<number, E> → Result<number, E> → Result<string, E>`** pipeline. If `parseAmount` fails, neither fee calculation nor label creation runs. If it succeeds, the steps behave like normal functions.

## 6. Laws of `map` and why they matter

`Result` with `mapResult` is an instance of a **Functor** when transformations are understood over appropriate values and semantics. Two core laws:

### 6.1. Identity — changing nothing changes nothing

Let `id(x) = x`:

\[
\operatorname{mapResult}(r, id) \equiv r
\]

For `Ok(a)`, the callback yields `a`; for `Err(e)`, the callback does not run and the error remains `e`.

```ts
const identity = <T>(value: T): T => value;

const success: Result<number, string> = ok(25);
const failure: Result<number, string> = err("INVALID");

console.log(mapResult(success, identity)); // Ok(25)
console.log(mapResult(failure, identity)); // Err("INVALID")
```

The `≡` symbol means **equivalence of Result content**, not necessarily the exact same object reference after mapping the success branch.

### 6.2. Composition — mapping twice equals mapping once with the composition

Given `f: A → B` and `g: B → C`:

\[
\operatorname{mapResult}(\operatorname{mapResult}(r,f),g)
\equiv
\operatorname{mapResult}(r,g\circ f)
\]

This allows fusing or splitting pipelines when callbacks are **pure**:

```ts
const f = (x: number): number => x + 2;
const g = (x: number): string => String(x * 3);

const input: Result<number, string> = ok(4);

const twoSteps = mapResult(mapResult(input, f), g);
const oneStep = mapResult(input, (x) => g(f(x)));

// Both: Ok("18")
```

If `input` is `Err`, both sides preserve the error without calling `f` or `g`.

### Limitation when callbacks have side effects

The two forms may differ in **I/O order, invocation count, exceptions, or observable state** if `f`/`g` are impure. When refactoring code using Functor laws, define equivalence over **structured values and permissible observable effects**. Preferably, keep transformation functions pure so refactoring does not introduce unexpected behavior changes.

## 7. `mapError`: transforming errors is a separate task

`mapResult` only transforms the success branch. When you need to convert a low-level error into a business error or display error, use a dedicated operation for the error branch:

```ts
function mapError<A, E, F>(
  result: Result<A, E>,
  transformError: (error: E) => F,
): Result<A, F> {
  if (result.ok === true) {
    return result;
  }

  return err(transformError(result.error));
}
```

The two transformations serve different purposes:

| Function | Callback processes | Preserves |
| --- | --- | --- |
| `mapResult` | Value inside `Ok` | `Err` and error type `E` |
| `mapError` | Error inside `Err` | `Ok` and success type `A` |

Example converting a technical error into a user-facing message:

```ts
type ApiError =
  | Readonly<{ code: "NOT_FOUND"; resource: string }>
  | Readonly<{ code: "RATE_LIMIT"; retryAfterSeconds: number }>;

function publicMessage(error: ApiError): string {
  switch (error.code) {
    case "NOT_FOUND":
      return "Requested data not found";
    case "RATE_LIMIT":
      return "Too many requests, please try again later";
  }
}

const lookup: Result<number, ApiError> = err({
  code: "RATE_LIMIT",
  retryAfterSeconds: 60,
});

const displayResult = mapError(lookup, publicMessage);
// Err("Too many requests, please try again later")
```

Turning an error into a message **can lose technical details** if the message completely replaces the original error. Therefore, change the error type only at **boundaries where the error vocabulary genuinely needs to change**. Inside the business core, retain full error structure to record, classify, and handle the real cause.

### Need to transform both sides?

A `bimap` operation can accept two independent functions:

```ts
function bimapResult<A, B, E, F>(
  result: Result<A, E>,
  onSuccess: (value: A) => B,
  onError: (error: E) => F,
): Result<B, F> {
  return result.ok
    ? ok(onSuccess(result.value))
    : err(onError(result.error));
}
```

However, if you only need to change the success side, `mapResult` **expresses intent more clearly**. Do not use `bimap` merely to avoid two separate calls when only one side needs changing.

## 8. `flatMap`: when the next step can also fail

`mapResult` fits when the callback has shape `A → B`. If the callback **already returns a Result** with shape `A → Result<B, E>`, `mapResult` produces a **nested Result**:

```ts
function requirePositive(n: number): Result<number, string> {
  return n > 0 ? ok(n) : err("Must be greater than 0");
}

const value: Result<number, string> = ok(10);

const nested = mapResult(value, requirePositive);
// Result<Result<number, string>, string>
```

To maintain **a single Result layer**, use `flatMapResult` (also called `chain`/`bind` in some libraries):

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  if (result.ok === false) {
    return result;
  }

  return next(result.value);
}

const flat = flatMapResult(value, requirePositive);
// Ok(10)
```

Type comparison:

\[
\begin{aligned}
\operatorname{map}:&
\quad (A\to B)\to(Result<A,E>\to Result<B,E>)\\
\operatorname{flatMap}:&
\quad (A\to Result<B,E>)\to(Result<A,E>\to Result<B,E>)
\end{aligned}
\]

**Rule of thumb:** If the next step simply **computes a value**, use `map`. If the next step can **return an error**, use `flatMap` to compose fallible computations.

### Multi-step conditional example

```ts
type ValidationError =
  | Readonly<{ kind: "NOT_INTEGER"; raw: string }>
  | Readonly<{ kind: "OUT_OF_RANGE"; value: number }>;

function parseInteger(raw: string): Result<number, ValidationError> {
  if (!/^-?\d+$/.test(raw.trim())) {
    return err({ kind: "NOT_INTEGER", raw });
  }

  const number = Number(raw);
  if (!Number.isSafeInteger(number)) {
    return err({ kind: "OUT_OF_RANGE", value: number });
  }
  return ok(number);
}

function ensurePositive(n: number): Result<number, ValidationError> {
  return n > 0
    ? ok(n)
    : err({ kind: "OUT_OF_RANGE", value: n });
}

const amount = flatMapResult(parseInteger("15"), ensurePositive);
// Ok(15)

const invalid = flatMapResult(parseInteger("-5"), ensurePositive);
// Err({ kind: "OUT_OF_RANGE", value: -5 })
```

If integer parsing fails, the positive check **does not run**. If parsing succeeds but the number is non-positive, `ensurePositive` creates a new error with its own meaning. Neither branch converts errors into arbitrary numbers.

### When two steps have different error types

In practice, a parsing step and an API call step may return two different error types. When that happens, you must **widen the error type** or map both errors into a common error type.

```ts
function flatMapW<A, B, E1, E2>(
  result: Result<A, E1>,
  next: (value: A) => Result<B, E2>,
): Result<B, E1 | E2> {
  return result.ok === false
    ? result
    : next(result.value);
}
```

The letter `W` is used in several libraries for *widening*: preserving both `E1` and `E2` in the union type `E1 | E2`. Rather than declaring the error as `unknown` and losing discrimination, use a tagged union that is easy to handle.

## 9. No new error does not mean the old error was recovered

A common scenario: the input is already `Err`, and the next step formats, calculates fees, or builds a report. `mapResult`/`flatMapResult` intentionally **do not recover from earlier errors**. Recovering requires an explicitly expressed business decision.

Example:

```ts
function recover<A, E>(
  result: Result<A, E>,
  fallback: (error: E) => A,
): A {
  return result.ok === true
    ? result.value
    : fallback(result.error);
}
```

Here, the error is **consumed** to pick a replacement value. That is a different decision from preserving errors. Use a fallback only when the business has a sound reason, such as an optional setting with a documented default.

Do not replace every `Err` with `Ok(0)` or `Ok([])` just to avoid handling errors. Doing so can turn "service down" into "no records", causing wrong conclusions or dangerous actions.

### Distinguishing handled errors from masked errors

- **Handled:** The caller receives a structured error, records it at an appropriate boundary, shows a safe message, or applies a retry policy.
- **Masked:** The program discards the error and fabricates a valid result, leaving no trace or contract indicating failure occurred.

An API may offer `getOrElse`, `unwrapOr`, or `recover`; the name should clarify that the error **is no longer propagated**.

## 10. Preserving structured errors and origin

Simple string errors are convenient for learning, yet larger applications should consider **tagged discriminated errors**:

```ts
type CheckoutError =
  | Readonly<{ type: "INVALID_INPUT"; field: string; reason: string }>
  | Readonly<{ type: "PRODUCT_NOT_FOUND"; productId: string }>
  | Readonly<{ type: "PAYMENT_DECLINED"; requestId: string }>;

function toPublicMessage(error: CheckoutError): string {
  switch (error.type) {
    case "INVALID_INPUT":
      return "Field " + error.field + " has invalid data";
    case "PRODUCT_NOT_FOUND":
      return "Product not found";
    case "PAYMENT_DECLINED":
      return "Payment was declined";
  }
}
```

Advantages:

- **Classifies errors** instead of matching natural-language strings.
- **Preserves necessary context** such as field name, product ID, or request ID.
- **Checks error branches** via `switch` and TypeScript union narrowing.
- **Separates internal details from public messages**, avoiding exposing stack traces, URLs with tokens, or sensitive details.

When attaching additional context while passing errors across layers, you can create a new error holding a **structured cause**:

```ts
type StorageError =
  Readonly<{ type: "STORAGE_UNAVAILABLE"; operation: string }>;

type ServiceError = Readonly<{
  type: "SERVICE_FAILED";
  service: string;
  cause: StorageError;
}>;

const lowerLevel: Result<string, StorageError> = err({
  type: "STORAGE_UNAVAILABLE",
  operation: "read",
});

const upperLevel: Result<string, ServiceError> =
  mapError(lowerLevel, (cause): ServiceError => ({
    type: "SERVICE_FAILED",
    service: "catalog",
    cause,
  }));
```

Here, the error type is **intentionally translated** from `StorageError` to `ServiceError`, yet `cause` preserves the original information. The failure path can be analyzed when needed without losing context. Sensitive data should not be retained in errors sent outward without access controls.

## 11. Missing values and errors carry two different meanings

The **Errors and Missing Values** chapter distinguishes at least three states:

1. **A valid value exists.**
2. **No value exists, which is acceptable in the business domain.**
3. **An error occurred that requires handling.**

`Option<T>` fits when **absence** is a normal branch. `Result<T, E>` fits when expressing **success or failure with error information**.

```ts
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Profile lookup examples:

- No nickname: can be `Option<string>` with `none`.
- Stored nickname violates validation rules: can be `Result<string, ValidationError>` with `Err`.
- Database service unreachable: can be a `Result` carrying an infrastructure error.
- Lookup succeeded but no profile found: depending on contract, can be `Result<Option<User>, LookupError>`.

`Result<Option<User>, LookupError>` clearly distinguishes **a successful query that found nothing** from **a failed query**:

```ts
type LookupError = Readonly<{ code: "DATABASE_UNAVAILABLE" }>;
type User = Readonly<{ id: string; name: string }>;

const notFound: Result<Option<User>, LookupError> =
  ok({ kind: "none" });

const unavailable: Result<Option<User>, LookupError> =
  err({ code: "DATABASE_UNAVAILABLE" });
```

These two states should not both be turned into `null`.

### Falsy values can still represent success

`0`, `false`, and `""` can be valid data. Do not use truthiness expressions to infer success:

```ts
const result: Result<number, string> = ok(0);

if (result.ok === true) {
  console.log(result.value); // 0, completely valid.
}
```

Use the `ok` tag, never `if (result.value)`. In systems with optional data, `??` differs from `||`: `??` only replaces `null`/`undefined`, whereas `||` replaces all falsy values. However, neither operator **substitutes** for the full semantics of a typed `Result`.

## 12. Asynchrony: `Promise<Result<T, E>>` is not `Result<Promise<T>, E>`

In web applications, computations may call APIs or databases. A commonly useful type is:

\[
Promise<Result<T,E>>
\]

Meaning **after the asynchronous work completes**, we receive `Ok(T)` or `Err(E)`.

```ts
type FetchError =
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "NETWORK_UNAVAILABLE" }>;

async function fetchScore(
  userId: string,
): Promise<Result<number, FetchError>> {
  // Illustration: logic is simulated, no real network I/O.
  if (userId === "missing") {
    return err({ kind: "NOT_FOUND" });
  }

  return ok(80);
}

async function loadScoreLabel(
  userId: string,
): Promise<Result<string, FetchError>> {
  const scoreResult = await fetchScore(userId);

  return mapResult(
    scoreResult,
    (score) => "Score: " + score,
  );
}
```

If `fetchScore` returns `Err`, `mapResult` forwards the error. If `Ok`, the formatting callback runs.

### Common mistake: callback returning a Promise

`mapResult` takes a callback of type `A → B`. If `B` is a Promise, mapping produces a **Result holding a Promise**:

```ts
async function getLabelFromServer(
  score: number,
): Promise<string> {
  return "Score: " + score;
}

const score: Result<number, string> = ok(80);

const nestedAsync = mapResult(score, getLabelFromServer);
// Result<Promise<string>, string>
// NOT Promise<Result<string, string>>
```

To obtain `Promise<Result<B, E>>`, use a dedicated function:

```ts
async function mapResultAsync<A, B, E>(
  source: Result<A, E>,
  transform: (value: A) => Promise<B>,
): Promise<Result<B, E>> {
  if (source.ok === false) {
    return source;
  }

  return ok(await transform(source.value));
}

const asyncMapped = await mapResultAsync(score, getLabelFromServer);
// Ok("Score: 80")
```

This function **does not automatically catch exceptions or Promise rejections** from `transform`. If `transform` fails by throwing/rejecting, the outer Promise is also rejected. That is a **separate error channel** from the returned `Err(E)`.

### Do not equate a rejected Promise with Err

Define an explicit policy:

- Expected business errors: usually converted into `Err(DomainError)`.
- Expected infrastructure errors: depending on architecture, can be converted into structured `Err(InfrastructureError)`.
- Unexpected programming bugs: should not be silently turned into "not found" or a default value.
- Task cancellation, timeouts, and retries: require dedicated rules; `Promise` and `Result` do not implement cancellation by themselves.

A function converting exceptions at an **intentional boundary**:

```ts
async function fromPromise<A, E>(
  task: () => Promise<A>,
  toError: (cause: unknown) => E,
): Promise<Result<A, E>> {
  try {
    return ok(await task());
  } catch (cause) {
    return err(toError(cause));
  }
}
```

When using `fromPromise`, the designer must decide the **error-catching scope**. The function above converts every exception/rejection inside `task` via `toError`; use it only when that is truly the boundary's policy. Do not accidentally lump programming bugs into the same category as user input errors.

## 13. Fail-fast or accumulate multiple errors?

`flatMapResult` above has **short-circuit** behavior: upon encountering `Err`, subsequent steps do not run. This is right when the next step depends on the previous step's output:

```text
Read data -> Parse -> Validate -> Calculate price
               |
               +-- Err: skip later steps
```

If parsing fails, do not calculate a price from invalid data.

Yet when validating **multiple independent fields of a form**, users often want to see **all errors at once**. In that case, using a `flatMap` chain alone skips later checks and can degrade user experience.

Example of two independent validators:

```ts
type FieldError = Readonly<{
  field: string;
  message: string;
}>;

function validateName(name: string): Result<string, FieldError> {
  return name.trim() !== ""
    ? ok(name.trim())
    : err({ field: "name", message: "Cannot be empty" });
}

function validateAge(raw: string): Result<number, FieldError> {
  const age = Number(raw);

  return Number.isSafeInteger(age) && age >= 18
    ? ok(age)
    : err({ field: "age", message: "Must be at least 18" });
}
```

To collect **both errors**, explicitly run both checks:

```ts
type Form = Readonly<{ name: string; age: number }>;

function validateForm(
  rawName: string,
  rawAge: string,
): Result<Form, readonly FieldError[]> {
  const name = validateName(rawName);
  const age = validateAge(rawAge);

  const errors: FieldError[] = [];
  if (name.ok === false) errors.push(name.error);
  if (age.ok === false) errors.push(age.error);

  if (errors.length > 0) return err(errors);

  // Both results succeeded; re-check branches so
  // TypeScript narrows types without unsafe casts.
  if (name.ok === true && age.ok === true) {
    return ok({ name: name.value, age: age.value });
  }

  throw new Error("Inconsistent validation state");
}

const form = validateForm("", "12");
// Err([{ field: "name", ... }, { field: "age", ... }])
```

This is **independent error accumulation**, close in spirit to validation/applicative structures. It differs from fail-fast `flatMap`. Both are right **for different goals**:

| Problem | Approach | Why |
| --- | --- | --- |
| Step B needs a valid value from step A | `flatMapResult` | Do not run B when A fails |
| Want to transform an already-valid result | `mapResult` | Does not alter the error branch |
| Want to convert error types between two layers | `mapError` | Expresses an explicit error-vocabulary change |
| Check multiple independent fields and return all errors | Validation combinator or run separately and collect errors | User fixes multiple errors in one turn |
| Handle errors right at the display boundary | `match`/`fold` or `switch` | Converts Result into final response |

**Not all errors can be collected independently.** If check B requires data already parsed by A, running B regardless of A's failure can be meaningless or cause new errors.

## 14. Final handling with `match`, not keeping Result forever

Result is helpful while business flow needs to distinguish two branches, yet at the **application boundary** we usually must build an HTTP response, UI notification, or log entry. At that point, handle both branches explicitly:

```ts
function matchResult<A, E, R>(
  result: Result<A, E>,
  onSuccess: (value: A) => R,
  onError: (error: E) => R,
): R {
  return result.ok === true
    ? onSuccess(result.value)
    : onError(result.error);
}
```

Example:

```ts
type Notice = Readonly<{
  severity: "success" | "error";
  text: string;
}>;

const parsed = parseAmount("-5");

const notice = matchResult(
  parsed,
  (amount): Notice => ({
    severity: "success",
    text: "Amount: " + amount,
  }),
  (error): Notice => ({
    severity: "error",
    text: error.kind === "NEGATIVE_AMOUNT"
      ? "Amount cannot be negative"
      : "Invalid amount",
  }),
);

// { severity: "error", text: "Amount cannot be negative" }
```

`matchResult` **consumes the Result** to return a unified value `R`. Its placement should correspond to where the application **genuinely needs the final outcome**. Calling `matchResult` too early and converting every error into a string loses cause classification for downstream layers.

### When `Err` is data, not exception-based control flow

`Result` does not negate the value of exceptions. Exceptions remain useful for unexpected failures or API boundaries where throwing is the contract. However, expected business errors like "product code not found" or "invalid price field" are usually easier to describe and test with `Result` than with sprawling `throw`/`catch` chains.

## 15. Pure core, effect boundaries, and error information

A manageable application flow can be separated as:

```mermaid
flowchart TB
  A["Input from UI / API"] --> B["Parse + validate -> Result"]
  B --> C{"Ok or Err?"}
  C -->|"Ok"| D["Pure business transformations"]
  C -->|"Err"| E["Preserve structured error"]
  D --> F["Ok new value"]
  F --> G["Boundary: response / persistence / display"]
  E --> G
```

Steps in the core can use `mapResult`/`flatMapResult` to compose. At the boundary, the system:

- Chooses appropriate error codes (such as HTTP status or notification type).
- Logs technical errors in a controlled manner.
- Avoids exposing secrets, token contents, connection strings, or stack traces to users.
- Decides retries, compensating actions, or manual-intervention alerts.

When a function returns `Result` yet silently logs, updates a database, or throws undocumented exceptions, **`Result` does not automatically make the function pure**. Both the return value and observable side effects must be considered.

### Connection to Functor and Monad

- `mapResult` is the **Functor** operation: preserving success/failure structure while transforming only the value inside the success branch.
- `flatMapResult` is the operation chaining fallible computations, related to **Monad** for `Result<_, E>` with a fixed error type `E`.
- Algebraic laws are useful because they express **equivalence of pure pipelines**, not because abstract names magically eliminate logic bugs.

You do not need a complex typeclass system to benefit: a few clearly typed `Result` functions already improve error handling substantially in small programs.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Turning parse errors into `0` or empty strings | Cannot tell valid data from errors | Return structured `Err` |
| Using `mapResult` with a callback returning `Result` | Produces nested `Result<Result<B,E>,E>` | Use `flatMapResult` to flatten |
| Replacing `Err` with `Ok(default)` at every layer | Hides outages and makes results look valid | `recover` only where fallback policy is explicit |
| Converting all errors to `"An error occurred"` too early | Loses error kind, code, and context | Keep structured errors until the proper boundary |
| Broad `try/catch` treating all errors as bad input | Masks programming bugs and infrastructure errors | Convert only per each boundary's policy |
| Using `result.value` as success condition | `0`, `false`, and `""` get misunderstood | Check `result.ok` |
| Assuming `mapResult` catches callback exceptions | Exceptions can still escape | Use pure callbacks; specify throwable errors explicitly |
| Assuming `Promise<Result>` cannot reject | A Promise rejection path can still exist | Model and handle separately per contract |
| Using fail-fast for independent multi-field checks | Users must fix errors one by one across turns | Use error-accumulating validation |
| Passing arbitrary `Error` values across boundaries | Hard to classify, risks leaking sensitive data | Use tagged unions and separate public messages |

## 17. Testing error preservation and map laws

Alongside business tests, `mapResult` has testable properties:

1. **Callback not invoked on Err:** the error passes through intact.
2. **Success mapping:** for `Ok(a)`, the result is `Ok(f(a))`.
3. **Identity:** `mapResult(r, x => x)` is equivalent to `r`.
4. **Composition:** two consecutive pure maps equal mapping with the composed function.
5. **Error type preserved:** `Result<A,E>` becomes `Result<B,E>`, not silently `Result<B,string>`.

A short test example:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const failure: Result<number, string> = err("BAD_INPUT");
let invoked = false;

const mapped = mapResult(failure, (value) => {
  invoked = true;
  return value * 2;
});

assert(!invoked, "Must not invoke callback on Err");
assert(
  mapped.ok === false && mapped.error === "BAD_INPUT",
  "Must preserve original error",
);

const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const original: Result<number, string> = ok(10);
const sequential = mapResult(mapResult(original, f), g);
const combined = mapResult(original, (x) => g(f(x)));

assert(
  JSON.stringify(sequential) === JSON.stringify(combined),
  "Violated composition law in example",
);
```

`JSON.stringify` here is only a simplified comparison for small structures without special values or circular references. It is unsuitable for asserting equivalence of arbitrary JavaScript values. In real projects, use test-framework assertions and *property-based testing* over defined input domains.

A solid test suite should include: empty input, `0`, negatives, large numbers, malformed strings, `Err` with various codes, callbacks returning different types, async failures, and public messages.

## 18. Practice exercises

### Exercise 1 — Identifying the transformed branch

Given:

```ts
const input: Result<number, string> = err("MISSING");
const output = mapResult(input, (n) => n + 1);
```

What is `output`? Does the callback run?

**Answer hint:** `Err("MISSING")`, the callback does not run. The success type of the result is still `number`, though no success value is created.

### Exercise 2 — Not losing parse errors

Write a function accepting a non-negative integer string and returning `Result<number, string>`. Then use `mapResult` to turn the number into the message `"Quantity: n"`. Invalid inputs must preserve the error.

**Reference answer:**

```ts
function parseCount(raw: string): Result<number, string> {
  const trimmed = raw.trim();

  if (!/^\d+$/.test(trimmed)) {
    return err("Invalid quantity");
  }

  const n = Number(trimmed);

  return Number.isSafeInteger(n)
    ? ok(n)
    : err("Quantity out of range");
}

function countLabel(raw: string): Result<string, string> {
  return mapResult(
    parseCount(raw),
    (n) => "Quantity: " + n,
  );
}

console.log(countLabel("5"));   // Ok("Quantity: 5")
console.log(countLabel("-2"));  // Err("Invalid quantity")
```

### Exercise 3 — Map or flatMap?

`findDiscount` takes a product ID and returns `Result<number, LookupError>`. If you already have a `Result<string, LookupError>` holding the product ID, should you use `mapResult` or `flatMapResult` to get the discount?

**Answer hint:** `flatMapResult`. The callback already returns `Result<number, LookupError>`, so using `map` would create unnecessary nesting.

### Exercise 4 — Error transformation differs from success transformation

Given `Result<User, StorageError>`, which function turns `User` into a display string while keeping `StorageError`? Which function converts `StorageError` into `ServiceError`?

**Answer hint:** Use `mapResult(result, displayUser)` for the success branch, `mapError(result, toServiceError)` for the error branch. The two functions have distinct responsibilities.

### Exercise 5 — Is falsy an error?

Given `Ok(0)`, `Ok(false)`, and `Ok("")`, why must we not check `if (result.value)` to test for success?

**Answer hint:** All three values are falsy yet valid. Check the branch with `result.ok === true`, not by the truthiness of the success value.

### Exercise 6 — Promises and nested types

Given `result: Result<number, E>` and `async function fetchText(n: number): Promise<string>`, what type does `mapResult(result, fetchText)` return, and how do you obtain `Promise<Result<string,E>>`?

**Answer hint:** It returns `Result<Promise<string>, E>`. Use `mapResultAsync` (or combine `await` and Result) to obtain `Promise<Result<string,E>>`. Also specify Promise rejection handling.

### Exercise 7 — Fail-fast vs. error accumulation

A form has three independent fields: full name, email, age. The user wants to receive all errors at once. Should the three validators be chained with fail-fast `flatMapResult`?

**Answer hint:** No, if the goal is collecting independent errors. Run all three checks and combine the error list, or use an appropriate validation/applicative structure. When step B truly depends on A being valid, fail-fast `flatMap` remains appropriate.

### Exercise 8 — Preserving error origin

A data read fails with `StorageError`, yet the API must return `ServiceError`. Provide a conversion that still allows tracing the root cause.

**Answer hint:** Use `mapError` to create `ServiceError` with a `cause: StorageError` field; when returning an external response, map to a public message stripped of sensitive info.

## 19. Takeaways

**Transforming successful results without losing errors** means **callbacks run only on `Ok`; `Err` passes through intact until an intentional error-handling step appears**. `Result<T,E>` makes both branches explicit in the type system; `mapResult` transforms `T` while keeping `E`; `mapError` changes the error vocabulary; `flatMapResult` chains fallible steps; `matchResult` handles results at the boundary.

What matters most is not memorizing the names Functor or Monad, but the ability to **preserve failure semantics** when designing pipelines: never arbitrarily convert errors into `0` or `null`, never drop needed context, never equate missing data with errors, and never assume side effects or Promise rejections are automatically handled by Result. Keep the computational core pure, use clear error types, and handle or display errors at the layer responsible for them.
