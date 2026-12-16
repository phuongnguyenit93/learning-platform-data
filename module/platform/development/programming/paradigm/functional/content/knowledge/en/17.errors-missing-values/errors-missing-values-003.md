# Modeling Success or Failure with Result or Either

## Learning Objectives

In functional programming, a computation can **return a valid value** or **fail for an expected reason**. For example: an input string is not an integer, a discount code has expired, or an order exceeds a limit. If only `null` is used, callers cannot easily tell why the computation failed; if exceptions are thrown for every case, the failure path is detached from the return type and easily overlooked.

**`Result` or `Either`** models these two possibilities using a **discriminated union / sum type**. As a result, the success path and the error path become **explicit values** that can be transformed with pure functions and composed according to algebraic laws.

After this lesson, learners can:

- Explain when to use `Result`/`Either` instead of `Option`, `null`, or exceptions.
- Define and correctly read `Result<A, E>` with success branch `Ok<A>` and error branch `Err<E>`.
- Write `map`, `flatMap`, `mapError`, and `match`; identify which branch is transformed.
- Use **structured error types** to return failure details, chain multiple validation steps, and handle all branches exhaustively.
- Distinguish pipelines that **stop at the first error** from operations that **accumulate multiple independent errors**.
- Combine pure results with asynchronous I/O, clearly identifying exception boundaries, side effects, and design trade-offs.

## 1. Why model failure as data?

Consider a feature receiving a product quantity from a form. The input string may be empty, contain letters, fall outside the allowed range, or be valid.

An implementation that omits the cause:

```ts
function parseQuantityOrNull(raw: string): number | null {
  const n = Number(raw);
  return Number.isInteger(n) && n >= 1 ? n : null;
}

parseQuantityOrNull("3");   // 3
parseQuantityOrNull("abc"); // null
parseQuantityOrNull("");    // null
```

The code is short, but `null` only says "no valid number"; it does not help the UI distinguish an **empty field** error from a **not an integer** error. Moreover, `Number("")` returns `0`, so the author must understand type-coercion subtleties to satisfy the requirements.

Another approach is throwing an exception:

```ts
function parseQuantityOrThrow(raw: string): number {
  const n = Number(raw);
  if (!Number.isInteger(n) || n < 1) {
    throw new Error("Invalid quantity");
  }
  return n;
}
```

Exceptions can fit abnormal errors or library interfaces whose contract specifies `throw`. However, the signature `string → number` **does not express** that a malformed string is an expected outcome; the caller must remember to wrap it in `try/catch`.

With `Result`, the contract states explicitly:

```text
parseQuantity : string → Result<number, InputError>
```

This states: the computation either returns a valid quantity or returns **an error value of type `InputError`**. Callers can handle both using pattern matching, `map`, or `flatMap` without relying on exception control flow to express routine business errors.

### 1.1. Three cases to distinguish

| Situation | Usually suitable representation | Reason |
| --- | --- | --- |
| Nickname field is optional; absence is valid | `Option<string>` or `string \| undefined` | Missing data is a normal state, not necessarily an error |
| Quantity must be a positive integer; invalid input | `Result<number, InputError>` | Needs the failure reason clearly stated so data can be corrected |
| Network disconnect, out-of-memory, unexpected programming bug | Exception or `Result` at a handleable boundary | Must decide which errors are recoverable and where to convert them into error values |

**Not every missing value is an error.** Decide what the business considers a failure before choosing the representation type.

## 2. Result is a sum type of two mutually exclusive branches

Conceptually:

```text
Result<A, E> = Ok(A) | Err(E)
```

Where:

- `A` is the type of the **success value**.
- `E` is the type of the **error value**.
- `Ok(value)` and `Err(error)` are two distinct variants; any specific result belongs to **one** branch.
- Once the branch is known, the program can use the corresponding value without assuming non-existent properties.

In TypeScript, using a discriminated union:

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

const accepted: Result<number, string> = ok(3);
const rejected: Result<number, string> = err("Invalid quantity");
```

`tag` is the **discriminant**: when `tag === "ok"`, TypeScript narrows the type to the branch with `value`; when `tag === "err"`, we get `error`.

```ts
function displayResult(
  result: Result<number, string>,
): string {
  if (result.tag === "ok") {
    return "Quantity: " + result.value;
  }

  return "Invalid: " + result.error;
}

displayResult(accepted); // "Quantity: 3"
displayResult(rejected); // "Invalid: Invalid quantity"
```

In this design, you cannot simultaneously have `tag: "ok"` and validly access `error` at the type level. Error handling is thus encoded into the program structure.

**Boundary of guarantees:** TypeScript checks types at compile time, yet data received from JSON/APIs at runtime still needs validation. Arbitrary type assertions like `as Result<...>` do not validate data; `Readonly` also does not freeze objects at runtime.

### 2.1. How does Either differ from Result?

Another common representation is `Either<L, R>`:

```ts
type Either<L, R> =
  | Readonly<{ tag: "left"; left: L }>
  | Readonly<{ tag: "right"; right: R }>;

function toEither<A, E>(result: Result<A, E>): Either<E, A> {
  return result.tag === "ok"
    ? { tag: "right", right: result.value }
    : { tag: "left", left: result.error };
}
```

By **common convention** in many FP libraries, `Left<E>` represents error and `Right<A>` represents success. In general, however, `Either<L, R>` simply represents two possibilities `Left`/`Right`; the error/success interpretation depends on the library's contract.

| Common name | Left/error branch | Right/success branch | How to read |
| --- | --- | --- | --- |
| `Result<A, E>` | `Err<E>` | `Ok<A>` | Result of a computation that can fail |
| `Either<E, A>` | `Left<E>` | `Right<A>` | One of two possibilities; by convention Right is the success value |

The differences lie in **naming, type parameter ordering, and library APIs**; both model failure explicitly. Do not assume all libraries use the same `<A, E>` or `<E, A>` parameter order: read the actual signatures.

## 3. Basic operations: identifying the right branch before transforming

Defining `Result` only describes the data. To use it in a functional style, we want **generic** transformations so we do not rewrite the `tag` check for every business rule.

### 3.1. map: transforming success while preserving error

```text
map : Result<A, E> × (A → B) → Result<B, E>
```

```ts
function mapResult<A, B, E>(
  input: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(transform(input.value))
    : input;
}

const double = (n: number): number => n * 2;

mapResult(ok<number, string>(3), double);
// { tag: "ok", value: 6 }

mapResult(err<string, number>("Invalid data"), double);
// { tag: "err", error: "Invalid data" }
```

`mapResult` **does not invoke the callback** on `Err`. The error path stays untouched and the error type `E` remains unchanged. This separates the pure calculation `A → B` from the question "did the previous computation succeed?".

### 3.2. mapError: transforming error while preserving success

If we need to translate a storage-layer error into a business-layer error or turn error information into a message, we can use `mapError`:

```text
mapError : Result<A, E> × (E → F) → Result<A, F>
```

```ts
function mapErrorResult<A, E, F>(
  input: Result<A, E>,
  transformError: (error: E) => F,
): Result<A, F> {
  return input.tag === "err"
    ? err<F, A>(transformError(input.error))
    : input;
}

const badQuantity: Result<number, string> =
  err("Invalid quantity");

const localized = mapErrorResult(
  badQuantity,
  (message) => ({ code: "INVALID_QUANTITY", message }),
);
// Result<number, { code: string; message: string }>
```

`map` follows the **success branch**; `mapError` follows the **error branch**. They solve different requirements and can be combined when both types need changing.

### 3.3. match/fold: resolving both branches into one result

At display, logging, or HTTP-response boundaries, we often need to **consume** the result and reduce both possibilities to a common output type.

```ts
function matchResult<A, E, R>(
  input: Result<A, E>,
  handlers: Readonly<{
    onOk: (value: A) => R;
    onErr: (error: E) => R;
  }>,
): R {
  return input.tag === "ok"
    ? handlers.onOk(input.value)
    : handlers.onErr(input.error);
}

const message = matchResult(accepted, {
  onOk: (quantity) => "Selected " + quantity + " items",
  onErr: (error) => "Error: " + error,
});
// "Selected 3 items"
```

`matchResult` is a form of **fold/catamorphism on a two-branch sum type**: the caller supplies handlers for each variant, and the function returns the result matching the present variant. This pattern reduces the risk of forgetting a branch and keeps display logic outside the core.

## 4. flatMap: chaining computations that can fail

`map` fits when the callback returns an ordinary value `B`. If the callback **can also fail** and returns `Result<B, E>`, using `map` creates a nested result:

```text
parse : String → Result<Int, Error>

map(parse, Ok("42"))
  : Result<Result<Int, Error>, Error>
```

In most failure-handling pipelines, we want `Result<B, E>`. `flatMap`, also known as `bind` or `chain`, expresses this exact idea:

```text
flatMap : Result<A, E> × (A → Result<B, E>) → Result<B, E>
```

```ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}
```

Simple rule:

- If the input is `Ok(a)`, call `next(a)` and **return directly** the `Result<B, E>` it produces.
- If the input is `Err(e)`, **do not call** `next` and preserve `Err(e)`.

`flatMap` can be understood as `map` with a context-producing callback, followed by `flatten` by one layer:

```text
flatMapResult(r, f) = flattenResult(mapResult(r, f))
```

For a fixed error type `E`, an illustrative definition of `flatten`:

```ts
function flattenResult<A, E>(
  nested: Result<Result<A, E>, E>,
): Result<A, E> {
  return nested.tag === "ok" ? nested.value : nested;
}
```

Not every nested structure can be flattened arbitrarily. `Result<Result<A, ValidationError>, NetworkError>` has **two different error types**; if you want to merge them into one `Result`, you must define how to unify the errors into a common type while preserving semantics.

## 5. Practical problem: validating quantity then calculating total

Let us build an ordering rule that takes a quantity string, checks validity, and computes the total price in **integer Vietnamese Dong**. Business rules:

- Input must not be blank and must consist of digits.
- Quantity must be a positive integer **from 1 to 100**, within the safe integer range.
- Each cart line allows at most **10 items**.
- Sample unit price is **12,000 VND**.

### 5.1. Clearly typed errors

A generic string like `"Invalid data"` is hard to use for multilingual UIs or log analysis. We create a discriminated error type with stable codes:

```ts
type InputError =
  | Readonly<{ kind: "Blank" }>
  | Readonly<{ kind: "NotInteger"; raw: string }>
  | Readonly<{
      kind: "OutOfRange";
      min: number;
      max: number;
      actual: number;
    }>
  | Readonly<{ kind: "CartLimit"; max: number }>;
```

The variants indicate **which kind** of error occurred and carry necessary details. They are decoupled from display messages, since messages can depend on user language.

### 5.2. Parsing the string with a pure function

```ts
function parseQuantity(raw: string): Result<number, InputError> {
  const text = raw.trim();

  if (text === "") {
    return err<InputError>({ kind: "Blank" });
  }

  if (!/^[0-9]+$/.test(text)) {
    return err<InputError>({ kind: "NotInteger", raw });
  }

  const quantity = Number(text);
  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return err<InputError>({
      kind: "OutOfRange",
      min: 1,
      max: 100,
      actual: quantity,
    });
  }

  return ok<number, InputError>(quantity);
}

parseQuantity("3");   // Ok(3)
parseQuantity("  ");  // Err({ kind: "Blank" })
parseQuantity("abc"); // Err({ kind: "NotInteger", raw: "abc" })
parseQuantity("101"); // Err({ kind: "OutOfRange", ... })
```

Inputs and validation rules are passed explicitly; there is no need to read a database, clock, or global variable. Given the same input string, the function yields the same result. This is an easily testable **pure function**.

### 5.3. Chaining the check step and the pricing step

```ts
function ensureCartLimit(
  quantity: number,
): Result<number, InputError> {
  return quantity <= 10
    ? ok<number, InputError>(quantity)
    : err<InputError>({ kind: "CartLimit", max: 10 });
}

const unitPriceVnd = 12_000;

const totalPrice = (quantity: number): number =>
  quantity * unitPriceVnd;

function quoteLine(
  input: string,
): Result<number, InputError> {
  const checked = flatMapResult(
    parseQuantity(input),
    ensureCartLimit,
  );

  return mapResult(checked, totalPrice);
}

quoteLine("3");   // Ok(36000)
quoteLine("11");  // Err({ kind: "CartLimit", max: 10 })
quoteLine("abc"); // Err({ kind: "NotInteger", raw: "abc" })
```

Choose the combinator based on the **callback signature**:

| Step | Function type | Combinator | Reason |
| --- | --- | --- | --- |
| `parseQuantity` | `string → Result<number, InputError>` | Start pipeline | Produces the initial Result |
| `ensureCartLimit` | `number → Result<number, InputError>` | `flatMapResult` | Next step can also fail |
| `totalPrice` | `number → number` | `mapResult` | Transforms an already-valid number, produces no new Result |

If the first step errors, `ensureCartLimit` does not run; if the limit check errors, `totalPrice` does not run. There is no need to turn an error outcome into a fake number like `0` to proceed.

### 5.4. Defining messages only at the UI boundary

```ts
function formatInputError(error: InputError): string {
  switch (error.kind) {
    case "Blank":
      return "Please enter a quantity";
    case "NotInteger":
      return "Quantity must be a string of digits";
    case "OutOfRange":
      return "Quantity must be between " +
        error.min + ".." + error.max;
    case "CartLimit":
      return "Each line allows at most " + error.max +
        " items";
    default: {
      const impossible: never = error;
      return impossible;
    }
  }
}

function displayQuote(raw: string): string {
  return matchResult(quoteLine(raw), {
    onOk: (total) => "Total: " + total + " VND",
    onErr: formatInputError,
  });
}

displayQuote("3");  // "Total: 36000 VND"
displayQuote("11"); // "Each line allows at most 10 items"
```

The `impossible: never` variable helps TypeScript warn during exhaustive type checking if a new error variant is added and someone forgets to handle it. This pattern is useful only when runtime data actually conforms to the declared type.

The pricing rule in the example uses a small data domain so it does not exceed safe integers. In real payment systems, currency rules, rounding policies, overflow checks, and exact arithmetic must be added.

## 6. Comparing Result, Option, and exceptions

### 6.1. Option: absence is not necessarily failure

`Option<A>` has two branches `Some<A>` and `None`, yet `None` usually **contains no cause**. It fits when absence is permitted, such as a user not entering a middle name or a cache not having an entry yet.

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };
```

If a missing value is considered a **business error**, it can be converted to Result at a meaningful boundary:

```ts
function requireValue<A, E>(
  option: Option<A>,
  onMissing: () => E,
): Result<A, E> {
  return option.tag === "some"
    ? ok<A, E>(option.value)
    : err<E, A>(onMissing());
}

const optionalNickname: Option<string> = none;

const requiredNickname = requireValue(
  optionalNickname,
  () => ({ kind: "NicknameRequired" as const }),
);
// Err({ kind: "NicknameRequired" })
```

This conversion is a **business decision**; one should not assume `None` always equates to an error.

### 6.2. Exceptions: differences in representation and propagation

An exception flows through the language's `throw`/`try...catch` mechanism; it can skip multiple call frames until caught. An `Err(e)` is a **normal value** returned by a function, so the caller must decide whether to inspect, transform, ignore, or forward that value.

| Criterion | `Result<A,E>` | Exception |
| --- | --- | --- |
| Expected error appears in return type | Yes, via `E` | Not fully with an ordinary `A` signature in TypeScript |
| Propagation mechanism | Return `Err`, composable via `flatMap` | `throw` to an appropriate `catch` |
| Use in pure computations | Easy to model as data | Throwing is an effect needing execution-semantics consideration |
| On unrecoverable errors | Can be represented, though not always ideal | Often suitable for reporting abnormal errors and aborting current execution path |
| End-user control | Easy to map error codes to specific messages | Must catch at boundary and avoid leaking internal details |

**There is no absolute "never throw" rule.** A library may specify exceptions for precondition violations, system failures, or programming bugs; `Result` typically provides the greatest value for **expected and handleable failures**.

## 7. Converting exceptions to Result at an explicit boundary

Parsing JSON is a classic example: `JSON.parse` can throw `SyntaxError`. If the business interface wants to handle malformed JSON as a normal outcome, catch the exception **at the conversion boundary**:

```ts
type ParseError = Readonly<{ kind: "InvalidJson" }>;

function parseJson(
  text: string,
): Result<unknown, ParseError> {
  try {
    return ok<unknown, ParseError>(JSON.parse(text));
  } catch {
    return err<ParseError>({ kind: "InvalidJson" });
  }
}
```

`Result<unknown, ParseError>` intentionally uses `unknown`: syntactically valid JSON **does not guarantee the business-expected data structure**. Structure must be verified before using properties or converting to a stronger type.

Profile validation example:

```ts
type Profile = Readonly<{ id: string; name: string }>;

type ProfileError =
  | ParseError
  | Readonly<{ kind: "InvalidProfile" }>;

function validateProfile(
  raw: unknown,
): Result<Profile, ProfileError> {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    return err<ProfileError>({ kind: "InvalidProfile" });
  }

  const record = raw as Record<string, unknown>;
  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err<ProfileError>({ kind: "InvalidProfile" });
  }

  return ok<Profile, ProfileError>({
    id: record.id,
    name: record.name,
  });
}

function decodeProfile(
  text: string,
): Result<Profile, ProfileError> {
  const parsed = mapErrorResult(
    parseJson(text),
    (error): ProfileError => error,
  );

  return flatMapResult(parsed, validateProfile);
}
```

This pipeline goes through two steps: **syntax parsing** and **structural validation**. Both return errors belonging to `ProfileError`, so they can be chained with `flatMap`. Using `mapErrorResult` makes explicit how to **lift an error** from a narrower type to a common error type.

## 8. Result with asynchronous tasks: two layers of meaning

A network call can yield a result **later** and can **fail**. These two dimensions are distinct:

- `Promise` expresses how an asynchronous result is received and how abnormal task failures are handled.
- `Result` expresses the success/failure branches modeled as data.

They can be combined:

```text
Promise<Result<Profile, LoadError>>
```

Read as: "An asynchronous task will return a **Result** upon completion". These are two different contexts and should not be merged using `flattenResult`.

### 8.1. Example converting expected I/O errors into values

```ts
type LoadError =
  | Readonly<{ kind: "Network" }>
  | Readonly<{ kind: "HttpStatus"; status: number }>
  | Readonly<{ kind: "InvalidJson" }>
  | Readonly<{ kind: "InvalidPayload" }>;

async function loadProfile(
  id: string,
): Promise<Result<Profile, LoadError>> {
  let response: Response;

  try {
    response = await fetch(
      "/api/profiles/" + encodeURIComponent(id),
    );
  } catch {
    return err<LoadError>({ kind: "Network" });
  }

  if (!response.ok) {
    return err<LoadError>({
      kind: "HttpStatus",
      status: response.status,
    });
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    return err<LoadError>({ kind: "InvalidJson" });
  }

  if (
    typeof payload !== "object" ||
    payload === null ||
    Array.isArray(payload)
  ) {
    return err<LoadError>({ kind: "InvalidPayload" });
  }

  const record = payload as Record<string, unknown>;
  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err<LoadError>({ kind: "InvalidPayload" });
  }

  return ok<Profile, LoadError>({
    id: record.id,
    name: record.name,
  });
}

async function loadDisplayName(
  id: string,
): Promise<Result<string, LoadError>> {
  const loaded = await loadProfile(id);
  return mapResult(loaded, (profile) => profile.name.trim());
}
```

Here, the network-response handler converts identified failure modes into `Err<LoadError>`. After `await` yields `Result<Profile, LoadError>`, `mapResult` processes only the success value without rewriting every HTTP/JSON branch.

**Limitation:** this illustrative code does not attempt to anticipate every environmental issue. Exceptions outside the `try/catch` blocks can still reject the Promise. A production system must explicitly decide which errors are expected, cancellation policies, timeouts, retries, and safe levels of error detail to expose publicly.

### 8.2. Result does not automatically make I/O pure or lazy

Calling `fetch` is still a side effect against the outside world. Returning `Result` only changes **how the outcome is represented**; it does not eliminate the effect.

Similarly, `async function loadProfile(...)` begins executing when invoked; `await` is not a start button for an already-created task. If you need to **defer starting execution**, you can wrap it as:

```ts
type TaskResult<A, E> = () => Promise<Result<A, E>>;

const delayedLoad: TaskResult<Profile, LoadError> =
  () => loadProfile("c-01");

// Data loading starts when delayedLoad() is called.
```

Separating **pure computation** from **I/O orchestration** is a common organization style in FP; `Result` can be used in both places, but side-effect semantics must still be described separately.

## 9. Stop at the first error or accumulate all errors?

`flatMapResult` above has **short-circuit** behavior: encountering `Err` skips subsequent steps. This is right when the next step **depends on the result** of the previous one.

For example, you cannot check if a number is positive if the prior step failed to parse the string into a number.

However, in a registration form, validating **email** and **age** can be independent. Users usually want to receive both errors in one pass.

### 9.1. Two distinct goals

| Goal | Suitable approach | Result when two errors exist |
| --- | --- | --- |
| Sequential computations where later step needs earlier value | `Result` with `flatMap` | Stops at the first error encountered in the chain |
| Checking multiple independent fields | `Validation` type with Applicative and an error-combining operation | Can accumulate multiple errors |
| Recording both errors and warnings | Context designed to retain multiple pieces of info | Depends on the specific error/warning contract |

Data-shape example:

```text
validateEmail("abc")  = Invalid(["Invalid email"])
validateAge(15)       = Invalid(["Underage"])

combineValidation(...) =
  Invalid(["Invalid email", "Underage"])
```

The ability to **accumulate errors** is typically tied to Validation's `ap` operation and an associative error-combining operation, such as list concatenation. Standard short-circuiting `Result`/`Either` with `flatMap` fully obeys Monad laws, yet does not automatically accumulate all errors.

**Do not use `flatMap` to express two independent checks if the business requirement is to report all errors.** Conversely, do not run a subsequent check when input data is not yet sufficient to validate properly.

## 10. Algebraic laws make pipelines trustworthy

`Result<A,E>` with fixed `E` forms a **Functor** via `map` and a **Monad** via `ok` (lifting a value into the context) and `flatMap`. The laws let us reason about how transformations compose.

### 10.1. Functor laws

```text
Identity:
map(id, r) ≈ r

Composition:
map(g, map(f, r)) ≈ map(x => g(f(x)), r)
```

For `Ok(a)`, `map` applies the functions to `a`; for `Err(e)`, both sides preserve `Err(e)`. These laws explain why we can compose pure transformations without breaking the success/error structure.

### 10.2. Three Monad laws

Let `pure(a) = Ok(a)`, `r : Result<A,E>`, `f : A → Result<B,E>`, `g : B → Result<C,E>`:

```text
Left identity:
flatMap(pure(a), f) ≈ f(a)

Right identity:
flatMap(r, pure) ≈ r

Associativity:
flatMap(flatMap(r, f), g)
≈ flatMap(r, x => flatMap(f(x), g))
```

The three laws state:

- **Left identity:** wrapping a value and passing it to `f` is equivalent to calling `f` directly.
- **Right identity:** chaining an additional step that merely re-wraps does not alter the outcome.
- **Associativity:** changing how two dependent steps are grouped does not alter meaning.

**Associativity does not permit swapping the order of two steps.** If `g` depends on `f`'s output, swapping them can break both types and business logic.

### 10.3. Why must side effects be stated explicitly?

The equations above are understood under **pure-function** semantics and structural/value equivalence. If a JavaScript callback logs, mutates external variables, or throws exceptions, grouping and call timing can affect observable behavior. Returning `Result` does not automatically make callbacks pure.

Testing laws on sample inputs can uncover counterexamples, though it does not replace a proof across all valid inputs. For `Result`, one can reason separately over the `Ok` and `Err` cases to prove the laws for the simple implementation shown above.

## 11. Trade-offs in designing typed errors

When using Result/Either extensively, several practical considerations arise.

### 11.1. Choosing the scope of error type `E`

If `E` is too broad, such as `string` for every kind of error, callers struggle to distinguish **error kinds** and logic ends up matching message text. If `E` is overly granular and exposed across all system layers, implementation changes can break API contracts.

A commonly useful design:

- **Input layer:** format errors, out-of-domain values, missing fields.
- **Business layer:** unsatisfied rules, state disallowing operation.
- **Infrastructure layer:** connectivity, timeout, query failure, invalid response.
- **Public boundary:** translate these errors into stable codes or messages, limiting exposed details.

`mapError` is a tool for translating errors across layers while keeping the success path intact. When using multiple error types in `flatMap`, define a common error type—such as a tagged union—and convert explicitly instead of using casts that lose information.

### 11.2. When does Result make code more complex?

Not every computation needs `Result`. A function `double(n)` with valid numeric input and no business failure cases usually only needs to return `number`. If every computation wraps into `Result` and immediately unwraps, code becomes verbose, hard to read, and adds unnecessary abstraction layers.

Balance **error explicitness** against **API simplicity**:

| Situation | Suggestion |
| --- | --- |
| Pure mathematical function, already-validated input | Return `A` directly |
| Looking up an optional key in configuration | `Option<A>` or suitable nullable type |
| Validating user input | `Result<A, ValidationError>` |
| Sequential business steps that can fail | `flatMap` on Result |
| Checking multiple independent fields needing all errors reported | Error-accumulating Validation/Applicative |
| Network calls, JSON parsing, database access | Convert expected errors to Result at boundary, define exception policy |

### 11.3. Performance, immutability, and readability

`Result` typically allocates `Ok/Err` wrapper objects; `map` and `flatMap` also add function-call layers. This cost should be weighed against real workload demands, rather than assuming it is a bottleneck without measuring.

Immutable data simplifies testing and law-based refactoring. However, TypeScript's `Readonly` checks only at the type level; if nested objects are mutated through another reference, earlier results can be affected. Protect data boundaries when sharing across modules.

If a pipeline has too many nested `flatMap` calls, extract **clearly named business functions** and use dedicated library helpers to preserve readability. The goal is accurately modeling success/failure paths, not maximizing combinator usage.

## 12. Common misconceptions

1. **"Err means the program threw an exception."** False. `Err` is a **value**; exceptions are a separate control mechanism.
2. **"Result is just a longer way to write numbers or null."** False. `E` can carry error codes and data needed for handling.
3. **"Either always uses Left for error in every library."** Not necessarily. `Left/Right` hold two possibilities; interpretation depends on the API.
4. **"mapResult automatically handles errors thrown inside callbacks."** False. A callback throwing an exception can still cause `mapResult` to throw unless explicitly caught.
5. **"flatMap always accumulates all errors."** False. `flatMapResult` shown above stops at the first error; accumulating independent errors needs a different structure.
6. **"Returning Result means a function is pure."** False. The function can still log, make network calls, or mutate external state.
7. **"Parsing JSON means you already have a valid Profile."** False. Syntactically valid JSON still requires checking shape and field types.
8. **"Every null value is a failure."** False. Missing data can be a valid state modeled with `Option`.
9. **"Two Results with different error types can always be flattened directly."** False. You must decide how to convert errors while preserving meaning.
10. **"Using map/flatMap guarantees automatic error handling at every layer."** False. Each boundary must define contracts for expected errors, exceptions, retries, and exposed information.

## 13. Practice exercises

**Exercise 1 — Type identification.** Write the type of a function taking a quantity as a string and returning a positive integer or a reasoned error. Explain why `number | null` is insufficient for reporting error causes.

**Exercise 2 — Choosing map or flatMap.** Given `r: Result<number, E>`, `format: number → string`, and `validate: number → Result<number, E>`, choose the operation to apply each function to `r` and determine the result types.

**Exercise 3 — Distinguishing three values.** Given `Result<Result<number, string>, string>`, explain the possible meanings of `Ok(Ok(3))`, `Ok(Err("Invalid"))`, and `Err("Failed to load")`. When would flattening lose information the business needs?

**Exercise 4 — Error types.** Add the variant `{ kind: "StockUnavailable"; sku: string }` to an error union. Write a function converting that variant into a display message and observe how TypeScript helps catch missing cases.

**Exercise 5 — Validating JSON data.** Write a function accepting `unknown` and returning `Result<Profile, ProfileError>` only when `id` and `name` are strings. Why should you not write `JSON.parse(raw) as Profile` and use it immediately?

**Exercise 6 — Independent errors.** A form has both invalid email and invalid age. If the requirement is to show both errors, why might a sequential `flatMapResult` pipeline be unsuitable? Choose an alternative structure.

**Exercise 7 — Monad laws.** Write the three laws using `pure`/`flatMap`. Use the case `Err("Invalid")` to verify right identity and associativity.

**Exercise 8 — Async boundary.** Design the type for a function loading a profile from an API that can fail and only returns when the request finishes. Distinguish `Promise<Result<Profile, LoadError>>` from `() => Promise<Result<Profile, LoadError>>`.

### Answer hints

- **Exercise 1:** `(raw: string) => Result<number, InputError>`. `null` carries no cause.
- **Exercise 2:** `mapResult(r, format) : Result<string,E>`; `flatMapResult(r, validate) : Result<number,E>`.
- **Exercise 3:** The outer layer may represent the fetch/read step; the inner layer represents business validation. If both errors carry distinct meanings, preserve them with explicit error types before merging.
- **Exercise 4:** Extend the union and add `case "StockUnavailable"`. `never` in the default branch helps catch unhandled cases at compile time.
- **Exercise 5:** Check `typeof raw === "object"`, exclude `null`/arrays, and verify `id` and `name` are strings; type assertions are not runtime validation.
- **Exercise 6:** `flatMapResult` short-circuits per step; use Validation/Applicative with an error-accumulation mechanism.
- **Exercise 7:** `flatMap(pure(a),f)≈f(a)`; `flatMap(r,pure)≈r`; `flatMap(flatMap(r,f),g)≈flatMap(r,x=>flatMap(f(x),g))`. When `r=Err(e)`, all paths preserve `Err(e)` without calling dependent functions.
- **Exercise 8:** `Promise<Result<...>>` is a task yielding a result later; the `() =>` version is a **factory** deferring execution until invoked.

## Conclusion

**Result/Either turns expected failures into an explicit data branch alongside the success branch.** `map` transforms the success value, `mapError` changes error details, `flatMap` chains fallible steps, and `match` handles both branches exhaustively at the boundary. This explicitness helps functional programming keep business logic pure, data typed, and composition easy to reason about. When choosing Result, clarify what counts as a business error versus valid missing data, where exceptions are caught, and where side effects occur so the API is both accurate and ergonomic.
