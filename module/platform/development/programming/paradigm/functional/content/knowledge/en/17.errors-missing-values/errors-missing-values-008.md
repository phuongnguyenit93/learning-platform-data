# Lifting Throwable Functions into Result-Returning Functions

In the **Errors and Missing Values** chapter of **Functional Programming**, we encounter two ways to represent a fallible computation. The first is **throwing an exception** (*throw exception*): the failure path breaks out of the normal return flow. The second is **returning a value describing success or failure** (*Result/Either*): every possibility is stated in the return type.

For instance, `JSON.parse` can throw `SyntaxError` when input text is not valid JSON. If a function wants to handle that error via pure function composition, we can **lift** the risky call into a `Result` context. Then, instead of scattering `try/catch` blocks everywhere, business logic can pass an `Ok` or `Err` value cleanly through `map`, `flatMap`, and explicit conditionals.

This lesson explains lifting throwable functions into Result-returning functions, while highlighting important boundaries: `Result` does not automatically catch exceptions inside arbitrary callbacks, async errors need dedicated handling, and **exceptions caused by programming bugs** should not always be turned into recoverable business errors.

## Learning Objectives

After this lesson, you can:

1. Distinguish `throw`, `null/undefined`, `Option`, and `Result` by business meaning.
2. Define `Result<A,E>` as a tagged union type in TypeScript.
3. Write a **`liftThrowable` adapter** for synchronous throwable functions and handle `catch` with `unknown`.
4. Convert technical errors into meaningful error types, then compose steps with `mapResult` and `flatMapResult`.
5. Write an adapter for rejectable `Promise`s without confusing task creation with `await` timing.
6. Evaluate when to keep exceptions, when to use `Result`, and limitations regarding performance, logging, cancellation, and testing.

## 1. Why do exceptions complicate function composition?

Consider a function turning a JSON string into a JavaScript value:

```ts
function decodeJsonUnsafe(text: string): unknown {
  return JSON.parse(text) as unknown;
}

const valid = decodeJsonUnsafe('{"id": 42}');
// valid is an object with property id equal to 42.

// decodeJsonUnsafe('{"id":');
// Throws SyntaxError; does not return a normal value.
```

The signature `(text: string) => unknown` states the success value type, **yet does not show in the type that the computation can throw**. In JavaScript/TypeScript, exceptions follow a separate control mechanism: if uncaught, they unwind out of the current function and continue up the call stack.

Suppose one step parses JSON, one checks user structure, and one formats a display label. Using ad-hoc exceptions at every step forces callers to know **which step can throw**, what error type it throws, and where to place `try/catch`.

In functional style, we generally prefer to model explicitly:

```text
JSON string
    |
    v
Result<unknown, ParseError>
    |
    v
Result<User, ParseError | ValidationError>
    |
    v
Result<string, ParseError | ValidationError>
```

Success and failure become **data that can pass between functions**, rather than a hidden control-flow jump. This does not eliminate errors; it brings the possibility of failure into the function's **type contract**.

## 2. `Result<A,E>`: success and failure as two explicit branches

A simple representation in TypeScript:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function ok<A>(value: A): Result<A, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Here:

- `A` is the **success value type**;
- `E` is the **error information type**;
- `ok: true` and `ok: false` are discriminant tags separating the two branches;
- `never` indicates the `ok` branch contains no error and the `err` branch contains no success value.

`Result` is analogous to `Either<E,A>` in many functional libraries: one branch for errors, one for valid values. Naming conventions like `Ok/Err`, `Left/Right`, or `kind` fields vary across libraries, yet the core idea is the same.

```ts
type ParseError = Readonly<{
  kind: "parse";
  message: string;
}>;

const parsed: Result<number, ParseError> = ok(42);
const failed: Result<number, ParseError> = err({
  kind: "parse",
  message: "Invalid JSON data"
});

function explain(result: Result<number, ParseError>): string {
  if (result.ok) {
    return "Read number " + result.value;
  }

  return "Error: " + result.error.message;
}
```

When checking `result.ok`, TypeScript narrows the type so the success branch accesses `value` and the failure branch accesses `error`. Callers must choose how to handle errors rather than assuming everything succeeds.

### 2.1. How does `Result` differ from `Option`?

`Option<A>` usually expresses **presence or absence of a value**, whereas `Result<A,E>` expresses **success or failure with a specific reason**:

| Situation | Usually suitable model | Why? |
|---|---|---|
| Looking up a key that does not exist in a data map, a normal case | `Option<A>` | Not necessarily an error |
| Parsing JSON from a request and wanting to report syntax errors | `Result<A,ParseError>` | Need to know the failure reason |
| Loading data that can encounter network errors or permission denial | `Promise<Result<A,E>>` or equivalent error-handling API | Need to describe async outcomes and errors |
| An internal invariant broken due to a programming bug | Usually keep exception or serious error reporting | Should not automatically be treated as an ordinary business error |

Do not force every "no data" case into `Err`. Conversely, returning `null` for parse errors also loses error details when users need a specific reason.

## 3. Lifting a synchronous function with `liftThrowable`

**Lifting a function** here means converting a function:

\[
f:A\rightarrow B\quad\text{(may throw an exception)}
\]

into a function:

\[
\operatorname{liftThrowable}(f):A\rightarrow Result<B,E>.
\]

A generic adapter can preserve the original function's parameter list:

```ts
function liftThrowable<Args extends unknown[], A, E>(
  action: (...args: Args) => A,
  mapError: (cause: unknown) => E
): (...args: Args) => Result<A, E> {
  return (...args: Args) => {
    try {
      return ok(action(...args));
    } catch (cause: unknown) {
      return err(mapError(cause));
    }
  };
}
```

Reading from inside out:

1. The function passed to `action` **remains a synchronous function** that may throw.
2. Calling the lifted function executes `action(...args)` **inside `try`**.
3. If `action` returns `A`, the adapter returns `Ok<A>`.
4. If `action` throws, the `catch` branch catches any thrown value typed as `unknown`, calls `mapError` to convert it to `E`, and returns `Err<E>`.

Typing `cause` as `unknown` is crucial: JavaScript allows `throw new Error(...)`, yet also `throw "message"` or `throw { code: 1 }`. Never assume every thrown value has a `message` property.

### 3.1. Applying to `JSON.parse`

We create an adapter exposing only a user-safe error:

```ts
type JsonParseError = Readonly<{
  kind: "invalid_json";
  message: string;
}>;

const parseJson: (
  text: string
) => Result<unknown, JsonParseError> =
  liftThrowable(
    (text: string): unknown => JSON.parse(text) as unknown,
    (_cause: unknown): JsonParseError => ({
      kind: "invalid_json",
      message: "Text is not valid JSON"
    })
  );

const good = parseJson('{"name":"Lan","age":20}');
// { ok: true, value: { name: "Lan", age: 20 } }

const bad = parseJson('{"name":');
// {
//   ok: false,
//   error: { kind: "invalid_json", message: "Text is not valid JSON" }
// }
```

The reason for returning `Result<unknown,JsonParseError>` instead of `Result<User,JsonParseError>` is that **valid JSON does not mean valid data structure**. `JSON.parse('42')` succeeds, yet the result is not a user object. Validation is a separate step.

### 3.2. Not every exception should map to the same error

The `liftThrowable` adapter above catches **all synchronous exceptions** thrown by `action`. That is useful at library boundaries where the exact failure modes are known. However, if `action` can throw due to a programming bug, turning every `TypeError` or internal invariant error into `"Invalid JSON"` **masks the real bug**.

When only a specific exception class represents a recoverable failure, catch only that class:

```ts
function parseJsonSelective(
  text: string
): Result<unknown, JsonParseError> {
  try {
    return ok(JSON.parse(text) as unknown);
  } catch (cause: unknown) {
    if (cause instanceof SyntaxError) {
      return err({
        kind: "invalid_json",
        message: "Text is not valid JSON"
      });
    }

    // Error not classified as a recoverable parse error.
    throw cause;
  }
}
```

In practice, check the contract of the wrapped library: some libraries use custom error classes, error codes, or error objects that do not inherit from `Error`. Base your policy on **the error kinds that can genuinely occur**, instead of using one broad `catch` across the entire program.

> **Adapter limitation:** `mapError` is invoked inside the `catch` branch and can itself throw. If that happens, the wrapper no longer guarantees returning a `Result`. Therefore `mapError` should be pure, simple, testable, and free of new risky operations.

## 4. Typed errors facilitate communication between layers

An error that is just `"invalid"` may suffice for tiny examples, yet is hard to manage in larger systems. An error type with **stable codes** and **structured context** helps distinguish failures:

```ts
type ValidationError =
  | Readonly<{
      kind: "missing_field";
      field: "name" | "age";
    }>
  | Readonly<{
      kind: "invalid_field";
      field: "name" | "age";
      reason: string;
    }>;

type InputError = JsonParseError | ValidationError;

type User = Readonly<{
  name: string;
  age: number;
}>;
```

Unlike human messages that may vary by language, the stable `kind` field lets callers write clear branching code. The `field` property pinpoints the faulty field. In production systems, errors may also carry `code`, `requestId`, or diagnostic aids—yet **avoid leaking sensitive data** such as tokens, passwords, or private data contents into messages returned to users.

### 4.1. Validating structure after parsing

The value returned from `JSON.parse` must be treated as untrusted data. Write a validation function that **does not throw on expected data errors**:

```ts
function validateUser(value: unknown): Result<User, ValidationError> {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    return err({
      kind: "invalid_field",
      field: "name",
      reason: "A user object is required"
    });
  }

  const record = value as Record<string, unknown>;

  if (!Object.prototype.hasOwnProperty.call(record, "name")) {
    return err({ kind: "missing_field", field: "name" });
  }

  if (
    typeof record.name !== "string" ||
    record.name.trim().length === 0
  ) {
    return err({
      kind: "invalid_field",
      field: "name",
      reason: "Name must be a non-empty string"
    });
  }

  if (!Object.prototype.hasOwnProperty.call(record, "age")) {
    return err({ kind: "missing_field", field: "age" });
  }

  if (
    typeof record.age !== "number" ||
    !Number.isSafeInteger(record.age) ||
    record.age < 0
  ) {
    return err({
      kind: "invalid_field",
      field: "age",
      reason: "Age must be a valid non-negative integer"
    });
  }

  return ok({
    name: record.name.trim(),
    age: record.age
  });
}
```

This function assumes data comes from ordinary JSON, not objects with arbitrary getters. In JavaScript, reading a property with a custom getter can also throw; if input is not plain JSON data, guard against this at the boundary. Moreover, this is a **fail-fast** validation example stopping at the first error, rather than collecting errors across all fields.

## 5. Composing steps with `mapResult` and `flatMapResult`

Once expected exceptions are turned into `Result`, we can write composition operations corresponding to Functor and Monad:

**`mapResult`** transforms the value on the success branch using a function `A → B`:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return result.ok ? ok(f(result.value)) : result;
}
```

**`flatMapResult`** chains a subsequent step that can also fail, i.e., a function `A → Result<B,E2>`. The two error types can differ, so the return type includes the union `E1 | E2`:

```ts
function flatMapResult<A, B, E1, E2>(
  result: Result<A, E1>,
  f: (value: A) => Result<B, E2>
): Result<B, E1 | E2> {
  return result.ok ? f(result.value) : result;
}
```

When `result` is `Err`, both helpers **preserve the error** without calling the transform function. When `result` is `Ok`, the next computation runs. This is **data-driven short-circuiting** along the error branch without throwing exceptions.

### 5.1. Building a parse → validate → present pipeline

```ts
function parseUser(text: string): Result<User, InputError> {
  return flatMapResult(parseJson(text), validateUser);
}

function displayUser(text: string): Result<string, InputError> {
  return mapResult(
    parseUser(text),
    user => user.name + " (" + user.age + " years old)"
  );
}

const a = displayUser('{"name":"Lan","age":20}');
// { ok: true, value: "Lan (20 years old)" }

const b = displayUser('{"name":"Lan","age":"20"}');
// {
//   ok: false,
//   error: { kind: "invalid_field", field: "age", reason: ... }
// }

const c = displayUser('{"name":');
// { ok: false, error: { kind: "invalid_json", message: ... } }
```

The entire chain is visible without placing `try/catch` at every layer:

```text
text
  |
  v
parseJson: Result<unknown, JsonParseError>
  |
  +-- Err -------------------------+
  |                                |
  +-- Ok(value)                    |
        |                          |
        v                          |
    validateUser                   |
        |                          |
        +-- Err -------------------+
        |
        +-- Ok(user)
               |
               v
             format
               |
               v
          Result<string, InputError>
```

### 5.2. `map` and `flatMap` do not automatically make risky callbacks safe

Consider:

```ts
const dangerous = mapResult(
  ok('{"answer":'),
  text => JSON.parse(text) as unknown
);
// Can throw SyntaxError at the mapResult line above.
```

The reason is that `mapResult` calls the callback directly on `Ok`. It **does not wrap `f` in `try/catch`**. To uphold the contract that expected parse failures produce `Err`, use the **lifted function**:

```ts
const safe = flatMapResult(
  ok('{"answer":'),
  parseJson
);
// safe.ok === false; does not throw SyntaxError on malformed JSON.
```

A helpful design rule: **convert expected exceptions into `Result` at narrow boundaries, then compose only functions matching that contract**. There is no need to turn every pure function into another `try/catch`.

## 6. How to handle errors: return message, recover, or forward

`Result` makes error decisions explicit. A failed computation does not have to crash the whole program; callers can choose:

| Policy | Example | Consequence |
|---|---|---|
| **Forward** | Return `Err` directly to the caller | Preserves the cause |
| **Translate error type** | `SyntaxError` to `JsonParseError` | Decouples library details from business domain |
| **Display** | Turn `InputError` into UI message | Keeps business flow clean |
| **Recover** | Use default when valid option is absent | Must specify explicitly which cases allow recovery |
| **Rethrow** | Propagate abnormal failures past the boundary | Does not mask programming bugs or system outages |

### 6.1. Turning errors into understandable messages

```ts
function describeInputError(error: InputError): string {
  switch (error.kind) {
    case "invalid_json":
      return error.message;
    case "missing_field":
      return "Missing field: " + error.field;
    case "invalid_field":
      return "Invalid field " + error.field + ": " + error.reason;
  }
}

function renderUserResult(
  result: Result<string, InputError>
): string {
  return result.ok
    ? result.value
    : describeInputError(result.error);
}
```

`describeInputError` has a dedicated branch for each error code. When a new error kind is added, the type checker helps spot places needing updates, especially when adding `never`-based exhaustiveness checks.

### 6.2. When to use default values?

Suppose a user does not pick a UI theme color: using a default color makes sense. Yet if a user submits a malformed monetary amount, **silently using 0** can produce wrong business results.

Therefore distinguish:

- **Missing data valid by business rules:** use `Option` or a specified default value.
- **Invalid input:** return `Err` describing why and ask for correction.
- **Abnormal system failure:** explicitly decide whether to return a structured error, retry safely, or let it escalate to a higher boundary.

`Result` does not make these policies for you; it merely makes the choices visible in code.

## 7. Lifting asynchronous functions: `Promise<Result<A,E>>`

Synchronous `try/catch` cannot catch a Promise **that rejects after the function has already returned**, unless you `await` the Promise inside the `try` scope. Example:

```ts
function returnsRejectedPromise(): Promise<number> {
  return Promise.reject(new Error("Failed to read data"));
}

function notEnough(): Result<Promise<number>, string> {
  try {
    return ok(returnsRejectedPromise());
  } catch {
    return err("Could not create Promise");
  }
}

// notEnough() returns Ok(Promise).
// The inner Promise is still rejected; the catch above does not intercept that rejection.
```

The snippet above only illustrates the distinction; if executed, a rejected Promise without an attached handler can trigger an **unhandled rejection**. Do not use `notEnough` in real applications.

For asynchronous tasks, we generally want:

\[
\boxed{A\rightarrow Promise<Result<B,E>>}
\]

instead of `A → Result<Promise<B>,E>`. The `Result` outcome can only be known **after the task completes or rejects**.

### 7.1. Asynchronous adapter

```ts
function liftAsync<Args extends unknown[], A, E>(
  action: (...args: Args) => Promise<A>,
  mapError: (cause: unknown) => E
): (...args: Args) => Promise<Result<A, E>> {
  return async (...args: Args) => {
    try {
      const value = await action(...args);
      return ok(value);
    } catch (cause: unknown) {
      return err(mapError(cause));
    }
  };
}
```

Here, `await` sits **inside the `try` block**, so the adapter handles both synchronous errors thrown when calling `action` and rejections of the Promise `action` returns. The adapter does not cancel tasks or undo side effects that already happened.

Example with a simulated task:

```ts
type LoadError = Readonly<{
  kind: "load_failed";
  message: string;
}>;

async function loadName(id: number): Promise<string> {
  if (id <= 0) {
    throw new Error("Invalid ID");
  }

  return "User-" + id;
}

const safeLoadName = liftAsync(
  loadName,
  (_cause: unknown): LoadError => ({
    kind: "load_failed",
    message: "Could not load name"
  })
);

// await safeLoadName(3)
// { ok: true, value: "User-3" }

// await safeLoadName(-1)
// { ok: false, error: { kind: "load_failed", message: ... } }
```

In JavaScript, **calling an `async` function starts running its body immediately**, at least up to the first `await`; network requests may begin right at call time. `liftAsync` defers invoking `action` until **the lifted function is called**, not until the caller `await`s the returned Promise.

### 7.2. HTTP errors are not Promise rejections

With `fetch` in JavaScript environments, the Promise usually **does not reject merely because HTTP returned 404 or 500**. We must check `response.ok` separately:

```ts
type HttpError =
  | Readonly<{ kind: "network"; message: string }>
  | Readonly<{ kind: "http_status"; status: number }>;

async function getText(url: string): Promise<Result<string, HttpError>> {
  let response: Response;

  try {
    response = await fetch(url);
  } catch (_cause: unknown) {
    return err({
      kind: "network",
      message: "Unable to connect to service"
    });
  }

  if (!response.ok) {
    return err({
      kind: "http_status",
      status: response.status
    });
  }

  try {
    return ok(await response.text());
  } catch (_cause: unknown) {
    return err({
      kind: "network",
      message: "Unable to read response body"
    });
  }
}
```

This is an illustrative adapter: production systems must define timeouts, cancellation, retries, response-read error classification, and error information security. **Do not assume all exceptions are safe to retry**; a partially executed write can cause duplicate side effects if re-run.

## 8. Testing `liftThrowable` and error branches

A solid adapter must be tested on both paths:

1. The original function **returns a normal value**.
2. The original function **throws expected exceptions**, including non-`Error` thrown values.

Example:

```ts
const safeDivide = liftThrowable(
  (a: number, b: number): number => {
    if (b === 0) {
      throw new RangeError("Cannot divide by 0");
    }
    return a / b;
  },
  (cause: unknown): string =>
    cause instanceof RangeError ? "DIVIDE_BY_ZERO" : "UNKNOWN"
);

const success = safeDivide(8, 2);
// { ok: true, value: 4 }

const failure = safeDivide(8, 0);
// { ok: false, error: "DIVIDE_BY_ZERO" }
```

With a function throwing an arbitrary value:

```ts
const safeUnexpected = liftThrowable(
  (): number => {
    throw "legacy_error";
  },
  (cause: unknown): string =>
    typeof cause === "string" ? cause : "UNKNOWN"
);

const legacy = safeUnexpected();
// { ok: false, error: "legacy_error" }
```

### 8.1. Invariants and properties to test

For `liftThrowable`, we expect:

- If `action(args)` returns `value` normally, the wrapper returns `Ok(value)`.
- If `action(args)` throws `cause`, the wrapper returns `Err(mapError(cause))`, **provided `mapError` itself does not throw**.
- The original function is invoked **once** per wrapper call, never silently retried.
- For pure original functions and pure error mappers, identical arguments yield identical `Result`s under appropriate equality.

To test `flatMapResult`, include an `Err` case whose callback contains a counter or dummy throw; the callback **must not be invoked** when the input is `Err`. However, distinguish this test from proving **purity**: a `Result` helper cannot guarantee arbitrary callbacks have no side effects.

### 8.2. Combining lifted functions with Monad laws

`Result` typically has `flatMap` satisfying the three Monad laws when used with appropriate, pure functions:

\[
\begin{aligned}
\operatorname{flatMap}(Ok(a),f) &\equiv f(a),\\
\operatorname{flatMap}(m,Ok) &\equiv m,\\
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
&\equiv\operatorname{flatMap}(m,a\mapsto \operatorname{flatMap}(f(a),g)).
\end{aligned}
\]

When `m` is `Err(e)`, the `flatMap` rule preserves the error and skips subsequent steps. When `m` is `Ok(a)`, it executes the supplied function. Two explicit branches allow reasoning about composition **without writing `try/catch` at every step**.

These laws **do not mean every throwable function automatically becomes a pure function**. Lifting a risky call establishes an **explicit exception-handling boundary**; side effects and determinism of the underlying function still require separate analysis.

## 9. Limitations and trade-offs in software design

### 9.1. Benefits

- **Failure-describing return types:** callers see `Result<A,E>` instead of bare `A`.
- **Composable:** `mapResult` and `flatMapResult` propagate errors along the data flow.
- **Easy to test:** no need to assert thrown exceptions at every layer; `Ok/Err` values can be compared directly.
- **Clear boundaries:** legacy libraries can keep throwing while new business layers receive structured errors.
- **Policy clarity:** distinguishes syntax errors, missing data, bad formats, and system errors.

### 9.2. What `Result` does not solve automatically

- **Does not catch exceptions in other callbacks:** `mapResult(ok(x), f)` still throws if `f` throws.
- **Does not automatically catch Promise rejections:** requires `await` inside `try` or proper `.catch` handling on Promises.
- **Does not automatically roll back:** a write or money transfer cannot be undone simply by returning `Err`.
- **Does not guarantee immutability:** returned objects may reference data mutated elsewhere.
- **Does not automatically log or monitor:** if errors must be recorded, place controlled logging at application boundaries.
- **Does not replace error classification:** an overly broad `Err("unknown")` still obscures root causes.
- **Not zero-cost:** `Result` allocates wrapper objects; in large pipelines, balance clarity, error construction, and performance.

### 9.3. Why not wrap the entire program in one `try/catch`?

An overly broad `try/catch` turns programming bugs, network errors, configuration bugs, and user errors into the same `"Failed"` message. Callers then lose the ability to decide whether to **retry, alert the user, fix input, or escalate to operations**.

Better practice:

1. Identify **known risky boundaries**: library parsers, API calls, file reads, legacy libraries.
2. Convert only errors that the current layer is responsible for **understanding and handling**.
3. Use errors with **codes and structured data**, never leaking sensitive details to the UI.
4. Keep business transformations **pure and immutable** when feasible.
5. For abnormal or unrecoverable failures, maintain proper error-reporting channels; never silently turn everything into defaults.

## 10. Practice exercises

**Question 1.** `JSON.parse` can throw an exception. Explain the significance of lifting it from `string → unknown` (throwable) to `string → Result<unknown,JsonParseError>`. Why can it not directly return `Result<User,JsonParseError>`?

**Question 2.** With `liftThrowable`, what happens if the original function executes `throw 42`? Why should the `catch` parameter be typed `unknown` instead of `Error`?

**Question 3.** Given `parseJson` and `validateUser`, write a pipeline returning `Result<User, InputError>`. When parsing fails, is `validateUser` called?

**Question 4.** Why can `mapResult(ok("{"), JSON.parse)` still throw an exception, even though `Result` has an explicit error branch?

**Question 5.** Distinguish `Result<Promise<A>,E>` from `Promise<Result<A,E>>`. Which form better expresses an asynchronous task that can fail after starting?

**Question 6.** A `fetch` call receives HTTP 404, yet the Promise still fulfills with a `Response`. Is an adapter that only catches `Promise rejection` sufficient to return `Err({kind:"http_status"})`?

**Question 7.** Why should we keep exceptions for severe internal invariant bugs instead of always converting them into `Err({kind:"invalid_input"})`?

**Question 8.** A function returns `null` when a user's color preference is not found. Should `Option` or `Result` be used? What would change that choice?

<details>
<summary>Suggested answers</summary>

1. Brings expected failure into the return type as data; valid JSON can still be `null`, a number, string, or object not matching `User` structure, requiring separate validation.
2. `catch` receives `42` typed as `unknown`. JavaScript permits throwing any value, not strictly `Error` instances.
3. `flatMapResult(parseJson(text), validateUser)`. When parsing yields `Err`, `flatMapResult` returns that error directly without calling `validateUser`.
4. `mapResult` only maps the `Ok` branch and does not wrap callbacks in `try/catch`; use `flatMapResult(ok(text), parseJson)`.
5. `Result<Promise<A>,E>` holds a Promise in the success branch and does not capture future rejections. `Promise<Result<A,E>>` allows classifying errors once the Promise settles.
6. Insufficient; you must check `response.ok`/`status` and explicitly return a typed HTTP error.
7. Because programming bugs must be observed, fixed, and investigated. Labeling them "invalid input" misattributes the cause and hides outages.
8. `Option` usually fits if "no color preference" is normal. Use `Result` if the lookup can fail due to network errors, permissions, or data constraints and must carry the cause.

</details>

## Takeaways

- **Lifting a throwable function** means placing a risky call inside a **controlled error-catching boundary**, then representing outcomes as `Ok(value)` or `Err(error)`.
- `Result<A,E>` makes failure **visible in the data type**, unlike `throw` and unlike normal absence in `Option`.
- `liftThrowable` is for **synchronous exceptions**; asynchronous tasks usually need an `async` adapter with `await` inside `try`, returning `Promise<Result<A,E>>`.
- After converting errors into `Result`, use `mapResult` and `flatMapResult` to compose steps, propagating errors without calling subsequent callbacks once failed.
- **Do not catch everything blindly**: distinguish expected data errors from programming bugs, system outages, and side effects; `Result` does not automatically provide rollbacks, purity, or recovery.
