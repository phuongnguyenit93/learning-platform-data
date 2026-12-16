# Setting Conversion Boundaries Between Error Types and Exceptions

In functional programming, a pure function is expected to express its outcome via its return value so readers can reason about behavior without tracing hidden state. However, real-world programs must still invoke libraries that can throw exceptions, access the filesystem, parse JSON, connect to databases, and satisfy framework interfaces. **Setting conversion boundaries between error types and exceptions** is the technique of explicitly deciding where to use `Result`/`Either`, where to handle exceptions, and where to translate errors into external responses.

Within the **`FUNCTIONAL_PROGRAMMING`** module, this lesson connects error handling to **pure functions**, immutable data, higher-order composition, and reasoning about side effects. The focus is on intentional error flow at the architectural level; `Result` does not make all exceptions disappear automatically, and `try/catch` does not replace modeling known failure cases.

After this lesson, you can:

- Distinguish **expected business errors**, **missing values**, **infrastructure outages**, and **unexpected programming bugs**.
- Choose where to convert `throw`/`Promise.reject` into `Result` or `Either`, and vice versa.
- Write converters at infrastructure and communication boundaries without losing error causes.
- Design `Promise<Result<T, E>>` with clear semantics when performing asynchronous I/O.
- Avoid overly broad catches, masking programming bugs, or leaking sensitive data.

## 1. Why are boundaries needed?

Suppose an account registration system has three common possibilities:

1. User enters a malformed email: predictable and can guide user correction.
2. Email already exists in the database: a handleable business conflict.
3. Storage loses connection: an operational outage; the system can return a temporary error or apply a retry policy.

There is also another case: a bug in source code, such as accessing the wrong property because an internal invariant was broken. Arbitrarily lumping all four cases into `"Invalid email"` hides bugs needing investigation while giving users misleading instructions.

A pragmatic architecture can be pictured as:

```mermaid
flowchart TD
    A["HTTP / CLI / external interface"] --> B["Input boundary: parse + validate"]
    B -->|"Result: valid data or input error"| C["Application / business layer"]
    C -->|"I/O commands"| D["Adapter: DB / API / filesystem"]
    D -->|"Known exceptions → typed error"| C
    D -->|"Unexpected exceptions: rethrow"| E["Outermost error handler"]
    C -->|"Result<T, AppError>"| F["Output boundary: HTTP / CLI"]
    F --> G["Protocol response"]
    E --> H["Internal logging + safe response"]
```

In the **business core**, known errors are represented by a value branch: `Ok(value)` or `Err(error)`. In **adapters**, we interact with libraries that may throw exceptions. At the **output boundary**, we map errors to HTTP status codes, CLI exit codes, or UI behaviors. Each boundary has its own responsibility and contract.

## 2. Classify failures before choosing a mechanism

There is no rigid rule that "exceptions are always bad" or "every error must live in `Result`". Choosing the mechanism depends on the failure's meaning and recoverability.

| Case | Example | Usually suitable representation | Reason |
| --- | --- | --- | --- |
| Value may not exist | Looking up an account by ID and finding none | `Option<User>` or `User \| null` | Not found can be a normal state, not necessarily an error |
| Expected business failure | Invalid email, email already registered | `Result<T, DomainError>` | Caller must branch explicitly and can handle it |
| Expected infrastructure outage with policy | Connection error reported by library via known code | Convert to `Result<T, InfrastructureError>` in adapter if helpful | Application layer can retry, report temporary failure, or return matching error |
| Unexpected error or broken invariant | Programming bug, invalid internal state | Exception or outermost error mechanism | Needs logging/reporting as system error, not disguised as input error |
| Operation cancellation | User cancels an in-flight request | Contracted cancellation signal (`AbortSignal`, dedicated cancel error, etc.) | Usually needs separate handling path, avoiding fake business errors |

An important distinction is that **"no value" does not automatically mean "an error occurred"**. An optional search may return `None`; only when a specific request requires an existing account does the application layer turn `None` into `Err({ kind: "UserNotFound" })`.

Conversely, a library throwing an exception does **not automatically mean an unexpected bug**. For instance, an SDK may throw a documented exception for a unique-key conflict; the adapter can specifically convert that case into a typed business error.

## 3. `Result<T, E>` makes the error contract explicit

We use a *discriminated union* to represent both possibilities:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const ok = <T>(value: T): Result<T, never> => ({ ok: true, value });

const err = <E>(error: E): Result<never, E> => ({ ok: false, error });
```

When a function returns `Result<T, E>`, the caller checks `ok` before reading `value`. Type `E` states clearly which errors are **modeled in the contract**. For `Either<E, T>`, the idea is similar: `Left(E)` usually holds the error and `Right(T)` holds success.

A pure validation function:

```ts
type InvalidEmail = Readonly<{
  kind: "InvalidEmail";
  message: string;
}>;

const validateEmail = (input: unknown): Result<string, InvalidEmail> => {
  if (typeof input !== "string") {
    return err({ kind: "InvalidEmail", message: "Email must be a string." });
  }

  const email = input.trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return err({ kind: "InvalidEmail", message: "Invalid email format." });
  }

  return ok(email);
};
```

Here `validateEmail` needs no `try/catch` because type checks and regex matching are directly controlled. The email pattern is only an **illustrative syntax check**; real applications need concrete rules and address verification steps if applicable.

`Result` gives great leverage for pure function composition: `Ok` flows into subsequent steps via `map`/`flatMap`, while `Err` keeps error details for callers to decide on. However, TypeScript lacks checked exceptions: a function typed `Promise<Result<T, E>>` can still throw unexpected exceptions. Thus, the return type documents **failures handled as data**, not a guarantee that the program can never `throw`.

## 4. Converting exceptions to typed errors at the adapter

Suppose a storage library throws `EmailConflictException` when an email exists and `StorageUnavailableException` when storage temporarily loses connection. The two exception classes below are named **to illustrate the adapter's contract**; in real projects, use the exact error types/codes provided by the library.

```ts
class EmailConflictException extends Error {}
class StorageUnavailableException extends Error {}

type User = Readonly<{ id: string; email: string }>;

interface UserRepository {
  create(email: string): Promise<User>;
}

type RegisterError =
  | InvalidEmail
  | Readonly<{ kind: "EmailTaken" }>
  | Readonly<{ kind: "StorageUnavailable" }>;

const registerUser = async (
  repo: UserRepository,
  rawEmail: unknown,
): Promise<Result<User, RegisterError>> => {
  const validated = validateEmail(rawEmail);
  if (!validated.ok) return err(validated.error);

  try {
    const user = await repo.create(validated.value);
    return ok(user);
  } catch (cause: unknown) {
    if (cause instanceof EmailConflictException) {
      return err({ kind: "EmailTaken" });
    }

    if (cause instanceof StorageUnavailableException) {
      return err({ kind: "StorageUnavailable" });
    }

    // Error outside the contract understood by the adapter.
    throw cause;
  }
};
```

This example continues using `Result`, `ok`, `err`, `InvalidEmail`, and `validateEmail` from section 3. It illustrates a controlled boundary:

- Input data is checked by a pure function, returning `Err` when invalid.
- The SDK/repository can throw; `try/catch` wraps only the risky I/O call.
- Two **known** exceptions are mapped to `RegisterError` variants.
- **Unrecognized** exceptions are rethrown for the outermost error handler to observe and handle.

Preserving unexpected exceptions is vital. A catch doing `return err({ kind: "InvalidEmail" })` for all errors would misreport a `TypeError` caused by an adapter bug as a user input error. If additional context is needed when rethrowing, create a new `Error` with `cause` (in supported environments) while keeping original info and avoiding sensitive data in messages.

When library errors are identified by string error codes instead of `instanceof`, the adapter should perform strict type checking and match documented codes. Do not match free-form `error.message` text, as messages can change or be localized.

## 5. `Promise<Result<T, E>>` and two failure channels

For an asynchronous function:

```text
Promise<Result<User, RegisterError>>
```

we have **two semantic layers**:

1. Promise *fulfilled* with `Ok(user)` or `Err(registerError)`: the operation completed technically and produced a typed outcome for expected cases.
2. Promise *rejected* by an unconverted exception: a failure outside the `RegisterError` contract occurred, usually needing handling at the outer boundary or system error policy.

Example:

```ts
// Illustrative code showing how to use registerUser from section 4.
const outcome = await registerUser(repo, "sample@example.com");

if (outcome.ok) {
  // Retrieve the created User.
  useUser(outcome.value);
} else {
  // Handle errors classified in RegisterError.
  showExpectedError(outcome.error);
}
```

This assumes `repo`, `useUser`, and `showExpectedError` are provided by the application. If `registerUser` throws an unrecognized exception, execution will not enter the `else` branch—the `await` itself will throw. Hence **never confuse `Err` with a Promise rejection**.

For a purely `TaskEither`-style API or an adapter layer committed to turning all *predictable* errors into `Left`, apply that policy consistently. Even so, unexpected programming bugs, task cancellations, and out-of-contract outages still need proper handling paths. Avoid writing `.catch(() => ({ ok: false, error: "Unknown" }))` across the entire program just to force everything into one type.

## 6. Converting parser exceptions to `Result` right at input

`JSON.parse` is a classic example of an API that throws on malformed input. If an endpoint accepts user-submitted JSON strings, JSON syntax errors are **expected input failures** and should become typed errors at the request-reading boundary.

```ts
type ParseError = Readonly<{ kind: "MalformedJson" }>;

const parseJsonBody = (raw: string): Result<unknown, ParseError> => {
  try {
    return ok(JSON.parse(raw) as unknown);
  } catch (cause: unknown) {
    if (cause instanceof SyntaxError) {
      return err({ kind: "MalformedJson" });
    }
    throw cause;
  }
};
```

This function catches `SyntaxError` **tightly around the parse operation**; it does not wrap the entire registration flow. That clarifies error origin and limits which exceptions are converted. Returning `unknown` is intentional: syntactically valid JSON can be `null`, an array, a string, or a malformed object. Structure and business rules must be verified before trusting the data.

Do not put `JSON.parse` inside a giant `try/catch` containing business logic and data access. A `SyntaxError` thrown by a bug elsewhere could then be misreported as malformed input JSON.

## 7. Translating error types to HTTP responses at the output boundary

The business layer need not know what HTTP is. The endpoint maps `RegisterError` to status codes and response bodies for external callers. Continuing our running example:

```ts
type HttpResponse = Readonly<{ status: number; body: unknown }>;

const registerEndpoint = async (
  repo: UserRepository,
  rawBody: string,
): Promise<HttpResponse> => {
  const parsed = parseJsonBody(rawBody);
  if (!parsed.ok) {
    return { status: 400, body: { code: "MALFORMED_JSON" } };
  }

  const payload = parsed.value;
  const rawEmail =
    typeof payload === "object" &&
    payload !== null &&
    !Array.isArray(payload) &&
    "email" in payload
      ? payload.email
      : undefined;

  const outcome = await registerUser(repo, rawEmail);

  if (outcome.ok) {
    return {
      status: 201,
      body: { id: outcome.value.id, email: outcome.value.email },
    };
  }

  switch (outcome.error.kind) {
    case "InvalidEmail":
      return {
        status: 422,
        body: { code: "INVALID_EMAIL", message: outcome.error.message },
      };
    case "EmailTaken":
      return { status: 409, body: { code: "EMAIL_TAKEN" } };
    case "StorageUnavailable":
      return { status: 503, body: { code: "SERVICE_UNAVAILABLE" } };
  }

  const exhaustive: never = outcome.error;
  return exhaustive;
};
```

The HTTP status codes are chosen for an **illustrative contract**: `400` for syntactically invalid JSON; `422` for syntactically valid data violating validation rules; `409` for email conflict; `503` for temporarily unavailable infrastructure. Real APIs may choose different codes depending on policy and conventions, as long as they are consistent, documented, and avoid leaking sensitive details.

The `switch` discriminates on `kind` with a `never` check to catch missing updates when adding a new error variant. Codes like `EMAIL_TAKEN` belong to the API contract; exception class names and SDK specifics stay inside the adapter. Thus, swapping storage libraries does not force changes to the client contract.

If `registerUser` throws an unexpected error, `registerEndpoint` rejects as well. In an HTTP app, the framework's **outermost error handler** or endpoint wrapper logs the internal cause and emits a safe `500` response—never returning raw stack traces, connection strings, or user data.

```ts
// Standalone example of an outermost boundary for an HTTP system.
const safelyHandleRegistration = async (
  repo: UserRepository,
  rawBody: string,
): Promise<HttpResponse> => {
  try {
    return await registerEndpoint(repo, rawBody);
  } catch (cause: unknown) {
    // console is an intentional side effect at the outermost boundary.
    // In production, use an error logger with proper security policies.
    console.error("Unexpected registration failure", cause);
    return { status: 500, body: { code: "INTERNAL_ERROR" } };
  }
};
```

In systems supporting request cancellation, the outermost handler may need to detect cancellation to stop or forward appropriately rather than defaulting to `500`. Infrastructure also needs request size limits and timeouts; `Result` does not solve those operational concerns automatically.

## 8. The reverse direction: from `Result` to exceptions

Not every interface accepts `Result`. A framework callback or external library compatibility API may require **throwing an exception** when an operation fails. In that case, convert **right at the outward-facing adapter**, instead of converting all business functions to `throw`.

Example of an adapter exposing a `registerOrThrow` API:

```ts
type RegisterFailureCode =
  | "INVALID_EMAIL"
  | "EMAIL_TAKEN"
  | "STORAGE_UNAVAILABLE";

class RegistrationException extends Error {
  constructor(readonly code: RegisterFailureCode) {
    super(code);
    this.name = "RegistrationException";
  }
}

const registerOrThrow = async (
  repo: UserRepository,
  rawEmail: unknown,
): Promise<User> => {
  const result = await registerUser(repo, rawEmail);
  if (result.ok) return result.value;

  switch (result.error.kind) {
    case "InvalidEmail":
      throw new RegistrationException("INVALID_EMAIL");
    case "EmailTaken":
      throw new RegistrationException("EMAIL_TAKEN");
    case "StorageUnavailable":
      throw new RegistrationException("STORAGE_UNAVAILABLE");
  }

  const exhaustive: never = result.error;
  return exhaustive;
};
```

Here, known errors are intentionally turned into `RegistrationException`. Callers of `registerOrThrow` follow the throwing API contract. Meanwhile, `registerUser` retains its `Promise<Result<User, RegisterError>>` contract for components that prefer errors as data.

To avoid unnecessary "round-tripping", each boundary should have **one clear conversion direction**. Do not catch an exception, turn it into `Result`, throw it again, and catch it back into `Result` across multiple layers without adding information or changing the actual contract.

## 9. When does a missing value become an error?

In **Errors and Missing Values**, conversion boundaries also apply to `Option`/`Maybe`. Consider an account lookup:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const requireUser = (
  found: Option<User>,
): Result<User, Readonly<{ kind: "UserNotFound" }>> =>
  found.kind === "some"
    ? ok(found.value)
    : err({ kind: "UserNotFound" });
```

In an *optional search*, `none` can be a completely valid result. In *updating an account that must exist*, that same `none` becomes `Err(UserNotFound)`. If exposed over HTTP, the output boundary may map it to `404`. Conversion happens when **the request semantics change**, not merely because a value is `null`/`undefined`.

Do not reflexively throw an exception on every `None`. Determine first whether absence is expected in the workflow. Conversely, do not replace every `null` with `Ok(null)` if missing data violates the contract.

## 10. Common mistakes and design principles

**Catching everything and returning a generic business error.** `catch (e) { return err({ kind: "InvalidInput" }) }` around an entire workflow can hide bugs. Catch near the source, convert only known meaningful exceptions, and leave a path for unexpected failures.

**Catching without awaiting a Promise.** `try { return repo.create(email); } catch { ... }` fails to catch a Promise that is returned and then rejects. For async operations needing error conversion, use `return await repo.create(email)` inside `try` or attach a `.catch` with equivalent classification.

**Using `Error.message` as a public contract.** SDK message strings can change, leak sensitive data, or lack localization. Map to stable `kind`/`code` tags, use controlled public messages, and retain internal causes in logs.

**Putting HTTP codes into the domain.** `Err({ status: 409 })` in the business core couples the model to transport protocols. An `EmailTaken` variant can map to `409` in HTTP, an exit code in CLI, or a UI message without touching the domain.

**Turning all infrastructure exceptions into retryable errors.** Database auth errors, config errors, bad queries, and connection timeouts do not share the same meaning. Assign `StorageUnavailable` only to error classes genuinely defined by the adapter contract; retry policies also require bounds, backoff, and awareness of operation idempotency.

**Forgetting cancellation and unrecoverable errors.** Cancellation via `AbortSignal` or task interruption can be a distinct control-flow outcome. Do not turn it into "invalid email" or auto-retry when the user already cancelled. Let system boundaries handle and observe unexpected errors appropriately.

**Assuming using `Result` removes all side effects.** `Result` is data; an async function can still access the network, write files, or mutate databases. The benefit lies in **explicitly representing and composing expected failures**, while I/O must still be placed and controlled at proper boundaries.

## 11. Practice exercises

**Exercise 1 — Classifying errors.** A profile-update API encounters: malformed JSON, non-existent user, library connection loss, valid data where an internal helper accesses the wrong property, and client request cancellation. Indicate which cases should be modeled as `Result`/`Option`, which should go through the outermost error handler, and which need a dedicated cancellation signal. Justify based on predictability and recoverability.

**Exercise 2 — Building an adapter.** Write `loadConfig(path): Promise<Result<Config, ConfigLoadError>>` calling a throwable file-reading API. Distinguish `FileNotFound` (which may be `Err(MissingConfig)` if the app requires the file), `PermissionDenied`, and unrecognized exceptions. Do not wrap subsequent pure configuration logic in `try/catch`.

**Exercise 3 — Protocol design.** Given `Result<Order, OrderError>` with variants `InvalidQuantity`, `OutOfStock`, and `DependencyUnavailable`, propose suitable HTTP responses and a CLI adapter for the same error type. Explain why `httpStatus` should not be added to `OrderError`.

**Exercise 4 — Checking the `await` boundary.** Compare:

```ts
// Option A: Promise is returned before rejecting.
try {
  return repo.create(email);
} catch (e) {
  return handle(e);
}

// Option B: rejection enters the current catch.
try {
  return await repo.create(email);
} catch (e) {
  return handle(e);
}
```

Suppose `repo.create` always returns a Promise and may reject asynchronously. **Answer:** Option B lets `catch` intercept the rejection for classification at the boundary; Option A catches only errors thrown synchronously before returning the Promise. This snippet illustrates the principle; `handle` must be defined in a real program and map only known errors.

**Self-check question:** When should a `Result` be converted into an exception? When an external receiving API requires `throw`/rejection semantics and the conversion occurs intentionally at the adapter. When should an exception be converted into `Result`? When it is an expected failure, reliably identified at an I/O or parsing boundary, and the caller has a typed error-handling policy.

Good boundary design lets the business flow state clearly what *can fail as expected*, while unexpected exceptions remain available for the system to handle and investigate. By isolating error conversion in adapters and protocol layers, we can compose functions in a functional style, test error branches as ordinary data, and still operate safely alongside I/O and exception-based frameworks.
