# Avoiding Swallowing Errors or Turning Every Failure into a Missing Value

In *functional programming*, a major advantage of types like `Option`/`Maybe` and `Result`/`Either` is making **the distinct outcomes of a computation** visible right in the function signature. However, merely introducing `null`, `undefined`, or `Option.none` into a program is not enough to handle errors properly. If everything—data not found, malformed format, network loss, unauthorized access, request cancellation—gets converted into "no value", the program **loses the reason for failure**. Consequently, UIs, services, and operators cannot tell what needs fixing, retrying, or escalating.

This lesson belongs to the **Errors and Missing Values** chapter and centers on the principle: **a missing value is a meaningful business state; an error is information that a computation did not complete according to contract**. Both can coexist in one system, yet they should never be equated via a broad `catch` returning `null`. We use TypeScript examples to model how to distinguish, handle, and combine outcomes while respecting purity, immutable data, and side-effect boundaries.

## Learning Objectives

After this lesson, you can:

1. Distinguish **no valid data** from **errors**, **exceptions**, **Promise rejections**, and **operation cancellation**.
2. Recognize common ways errors are **swallowed**: `catch {}`, `catch { return null; }`, `catch { return [] }`, `.catch(() => undefined)`, and defaults that mask failures.
3. Choose judiciously among `Option<T>`, `Result<E, T>`, `Result<E, Option<T>>`, and async tasks wrapping typed results.
4. Translate technical errors into application errors at **I/O boundaries** without losing diagnostic details or exposing sensitive data.
5. Compose computations with `map`, `flatMap`, and intentional error handling without funneling every failure into the missing-data branch.
6. Design tests for every branch: success, not found, invalid input, unauthorized, service outage, invalid response, and cancelled request.
7. Evaluate trade-offs around typed errors, exceptions, logging, retries, and fallback values in real software.

## 1. Four situations that look alike in the UI yet differ in meaning

Suppose an application looks up a user profile by ID. The screen may have no username to display in four situations:

1. **Profile not found:** the query ran properly, and the data store confirmed no matching record exists.
2. **Invalid ID:** input violates format rules, so a valid query cannot even be executed.
3. **Service outage:** connection refused, timeout, auth failure, HTTP 500, or database unavailable.
4. **Request cancelled:** the user navigated away, so the operation was aborted to avoid applying stale results.

All four may lead to "no profile to display", yet the **appropriate action** differs:

| Situation | Meaning | Usually reasonable handling |
| --- | --- | --- |
| Not found | Valid search outcome with no matching item | Show "Not found", possibly allow creating new |
| Invalid input | Cannot interpret or accept request | Show validation message, ask to correct input |
| Network/service error | Cannot determine the true outcome | Show temporary error, allow safe retry |
| Unauthorized | Caller lacks permission to access | Prompt auth/permissions; do not infer record does not exist |
| Cancelled | Task outcome is no longer needed | Do not treat as "not found"; clean up / ignore stale UI update |

If all cases return `null`, the caller cannot tell whether to show "none yet", "fix ID", or "try again". Discarding that meaning can cause **silent data corruption**, not merely unfriendly messages.

Core principle:

> **Not found** should be represented as a missing value only when a search actually completed validly and the business contract treats "no matching item" as a normal outcome. **Being unable to complete the search** is a different state.

## 2. What is "swallowing errors" and why is it dangerous?

*Swallowing errors* means catching or observing a failure and **failing to surface the information or apply an appropriate policy**. Sometimes the program continues as if the operation succeeded or as if the data definitely does not exist.

### 2.1. Swallowing errors by returning `null` in `catch`

```ts
type User = Readonly<{ id: string; displayName: string }>;

async function findUserBad(id: string): Promise<User | null> {
  try {
    return await queryUserFromDatabase(id);
  } catch {
    return null;
  }
}
```

This snippet assumes `queryUserFromDatabase` is a query function provided by the app. The flaw is that `null` can arise when **the query succeeded with no record** or when **the data store threw an error**. Two distinct events are merged into one.

At the call site:

```ts
const user = await findUserBad('user-42');

if (user === null) {
  // Impossible to tell: no profile or broken system?
  showEmptyState();
}
```

If the database goes down, the app may show "Not found" and lead the user into recreating a profile that already exists.

### 2.2. Swallowing errors with an empty array or default value

```ts
async function loadOrdersBad(): Promise<readonly Order[]> {
  try {
    return await fetchOrders();
  } catch {
    return []; // Fails to distinguish "no orders" from "failed to load".
  }
}
```

Especially in reports, analytics, and financial data, `[]` can make `reduce` sum to `0`. Then "unable to load figures" gets interpreted as "revenue equals 0"—a false business conclusion.

Patterns to watch out for:

```ts
// Swallowing errors completely:
try {
  await saveRecord(record);
} catch {
  // Nothing handled.
}

// Returning missing value even though connection failed:
const value = await loadValue().catch(() => undefined);

// Hiding error path behind an empty collection:
const records = await loadRecords().catch(() => []);
```

Sometimes ignoring an error is an **intentional permitted policy**, such as when a non-critical secondary task fails while the main transaction proceeds. Even then, state explicitly **which task may be skipped, why, whether secondary outcomes are affected, and whether ops monitoring must still observe the failure**. An empty `catch` expresses none of that policy.

### 2.3. "Having a fallback" does not mean "having handled the error properly"

A fallback can make sense once a failure has been **classified**:

- Using default config when a config field **was not supplied**.
- Using a placeholder avatar when **there is no image** per data contract.
- Using cached data when a service is temporarily unreachable **if** the app tolerates stale data and enforces TTL, warnings, and monitoring.

Conversely, automatically using `0` for every balance-read error, `[]` for every inventory check failure, or `null` for every authorization error can mask severe incidents. A fallback is a **business decision**, not a default conversion from error to missing value.

## 3. Option and Result express two different kinds of information

`Option<T>` (also called `Maybe<T>`) models **having or not having a value `T`**:

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

const some = <T>(value: T): Option<T> => ({
  tag: 'some',
  value,
});

const none = <T>(): Option<T> => ({ tag: 'none' });
```

`Result<E, T>` (often also called `Either<E, T>`) models **success or failure with error info**:

```ts
type Result<E, T> =
  | Readonly<{ tag: 'ok'; value: T }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, T>(value: T): Result<E, T> => ({
  tag: 'ok',
  value,
});

const err = <E, T>(error: E): Result<E, T> => ({
  tag: 'err',
  error,
});
```

When both errors and absence carry distinct meanings, we can combine them:

```ts
type Lookup<E, T> = Result<E, Option<T>>;

const found: Lookup<string, User> =
  ok<string, Option<User>>(some({ id: '42', displayName: 'An' }));

const missing: Lookup<string, User> =
  ok<string, Option<User>>(none());

const failed: Lookup<string, User> =
  err<string, Option<User>>('Service unresponsive');
```

These three results carry different meanings and are all expressed in the type:

```text
Result<E, Option<T>>
       |
       +--- err(error)         -> did not execute successfully
       |
       +--- ok(none)           -> succeeded, no record
       |
       +--- ok(some(value))    -> succeeded, record found
```

Do not mechanically use `Result<Option<T>>` everywhere. If a pure function looks up an element in an in-memory list and cannot error by contract, `Option<T>` suffices. If a parse **must** yield a valid result or an explanatory error, `Result<ParseError, T>` is clearer.

| Problem | Usually suitable return type | Why? |
| --- | --- | --- |
| Get first element of a list | `Option<T>` | Empty list is a normal state |
| Parse integer from a required string | `Result<ParseError, number>` | Bad format needs a failure reason |
| Look up record via fallible service | `Result<LookupError, Option<T>>` | Separates query failure from missing record |
| Send fallible async request | `Promise<Result<E, T>>` or `TaskResult<E, T>` | Represents asynchrony and typed errors |
| Validate multiple independent form fields | `Validation<Errors, T>` | May need to accumulate multiple errors at once |

**Important condition:** `Option` expresses **no value**; it cannot describe failure reasons. If reasons must be distinguished, do not use `none` in place of `err`.

## 4. Designing rules: when is missing data valid?

There is no single answer for every domain. Examine where the value comes from and its specific contract.

### 4.1. Optional field in input data

Example: field `age` may be omitted; if provided, it must be a valid integer. We should **not** turn invalid inputs into `none`.

```ts
type FieldError = Readonly<{
  field: 'age';
  message: string;
}>;

function decodeOptionalAge(
  raw: unknown,
): Result<FieldError, Option<number>> {
  if (raw === null || raw === undefined) {
    return ok<FieldError, Option<number>>(none());
  }

  if (
    typeof raw !== 'number' ||
    !Number.isInteger(raw) ||
    raw < 0 ||
    raw > 130
  ) {
    return err<FieldError, Option<number>>({
      field: 'age',
      message: 'Age must be an integer from 0 to 130',
    });
  }

  return ok<FieldError, Option<number>>(some(raw));
}

decodeOptionalAge(undefined); // { tag: 'ok', value: { tag: 'none' } }
decodeOptionalAge(0);         // { tag: 'ok', value: { tag: 'some', value: 0 } }
decodeOptionalAge('18');      // { tag: 'err', error: {...} }
```

Here `undefined`/`null` are permitted by the **input contract** to signify omitted data. The string `'18'` is not a number under this contract so it reports an error; if the system wants to accept numeric strings, define an explicit parser instead of ignoring the error.

### 4.2. Searching over an existing collection

```ts
type Product = Readonly<{
  sku: string;
  title: string;
}>;

function findProduct(
  products: readonly Product[],
  sku: string,
): Option<Product> {
  const found = products.find((product) => product.sku === sku);
  return found === undefined ? none() : some(found);
}
```

If the input is a valid in-memory array and `sku` is an allowed lookup key, not finding an item is naturally expressed by `none`. **There is no I/O operation** that could fail from network loss. This is the intended use of `Option`.

### 4.3. Searching via a service

The function may return:

```ts
type FindUser = (
  id: string,
) => Promise<Result<LookupError, Option<User>>>;
```

This interface describes **three things**: awaiting a result, possible errors, and possible absence of the user on success. Nested types are worthwhile only when each layer carries such a clear meaning.

## 5. Do not use `catch` as an error-information eraser

In TypeScript/JavaScript, a `catch` block can intercept both `throw` exceptions and rejected Promises when `await`ed. Caught values should be treated as `unknown`: never assume they are always `Error`.

```ts
function describeUnknownError(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === 'string') return error;
  return 'Unknown error';
}
```

This function merely illustrates **checking data types** before access. In real systems, raw error messages may contain internal URLs, sensitive data, or implementation details; do not forward `error.message` directly to end users without a display policy.

### 5.1. Catch errors where decisions can actually be made

A practical rule: catch exceptions only at the layer that actually knows **how to interpret** and **how to handle** them.

- The database layer can classify connection, timeout, or constraint errors into application error codes.
- The business layer knows which cases may retry, which are user errors, and which require halting.
- The HTTP/UI layer knows how to translate classified errors into status codes, messages, and next steps.

If a lower layer does not know an error's meaning, it can **let the exception propagate** or wrap it with cause details—never return `none` just to keep a function signature "simple".

### 5.2. Classifying typed errors

Example using a union `LookupError`:

```ts
type LookupError =
  | Readonly<{ kind: 'transport'; cause: unknown }>
  | Readonly<{ kind: 'cancelled' }>
  | Readonly<{ kind: 'unauthorized'; status: 401 | 403 }>
  | Readonly<{ kind: 'service'; status: number }>
  | Readonly<{ kind: 'invalid-response'; reason: string; cause?: unknown }>;
```

This is a **discriminated union**: `kind` lets callers distinguish and handle each scenario. `cause` has type `unknown` to retain technical root-cause info internally. Do not serialize `cause` verbatim into public responses; use secure logging and sensitive-data scrubbing policies.

Not every error code needs a class extending `Error`. Data-oriented unions make pure functions easy to pattern match. Exceptions remain appropriate in runtime layers, libraries, or conditions outside expected business paths.

## 6. I/O boundary example: distinguishing HTTP 404, HTTP errors, and network errors

Assume `GET /api/users/{id}` has a clear contract:

- `200` with valid user JSON → user present.
- `404` → **user does not exist** (not a routing error in this endpoint's contract).
- `401`/`403` → unauthorized.
- Other failing status codes → service or protocol error.
- Cancelled request → typed cancellation event.

If another API uses `404` for routing errors or does not guarantee "no record exists", do not apply the rule above mechanically.

First define runtime data checks:

```ts
type User = Readonly<{
  id: string;
  displayName: string;
}>;

function isUser(data: unknown): data is User {
  if (typeof data !== 'object' || data === null) return false;

  const obj = data as Record<string, unknown>;
  return (
    typeof obj.id === 'string' &&
    typeof obj.displayName === 'string'
  );
}

function isAbortError(error: unknown): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'name' in error &&
    (error as { name?: unknown }).name === 'AbortError'
  );
}
```

Next, implement a lookup function with **injected HTTP dependency** for testability:

```ts
type FetchUser = (url: string) => Promise<Response>;

async function findUserHttp(
  id: string,
  fetchUser: FetchUser,
): Promise<Result<LookupError, Option<User>>> {
  let response: Response;

  try {
    response = await fetchUser('/api/users/' + encodeURIComponent(id));
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<LookupError, Option<User>>({ kind: 'cancelled' });
    }
    return err<LookupError, Option<User>>({
      kind: 'transport',
      cause,
    });
  }

  // 404 means "not found" only if the API contract confirms it.
  if (response.status === 404) {
    return ok<LookupError, Option<User>>(none());
  }

  if (response.status === 401 || response.status === 403) {
    return err<LookupError, Option<User>>({
      kind: 'unauthorized',
      status: response.status,
    });
  }

  if (!response.ok) {
    return err<LookupError, Option<User>>({
      kind: 'service',
      status: response.status,
    });
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<LookupError, Option<User>>({ kind: 'cancelled' });
    }
    return err<LookupError, Option<User>>({
      kind: 'invalid-response',
      reason: 'Could not read valid JSON',
      cause,
    });
  }

  if (!isUser(body)) {
    return err<LookupError, Option<User>>({
      kind: 'invalid-response',
      reason: 'Missing field or wrong user data type',
    });
  }

  return ok<LookupError, Option<User>>(some(body));
}
```

This function does not use `catch` to collapse all errors into `none`. It **converts errors at the boundary** into typed branches, returning `none` only when HTTP 404 **by contract** signifies non-existence.

Several important notes:

1. **`fetch` does not reject on HTTP 404/500**. It typically fulfills with a `Response` object, so check `response.status` or `response.ok`. It can reject on network failures or cancellation.
2. **`response.json()` can fail** because content is not valid JSON or body reading failed. Successfully parsed data can still **violate schema**, so runtime checking is a separate step.
3. **Cancellation is not "not found"**. The example models `cancelled` as an error variant so callers do not confuse them; another app might let `AbortError` propagate as its own control mechanism.
4. **HTTP 204** carries no body. If the API contract permits 204, define its meaning separately before calling `response.json()`; the example assumes 200 with JSON.
5. **`cause` is internal technical data**. Never put it straight into public messages or uncontrolled logs; use error codes, correlation IDs, and sanitized data.

The function above illustrates **outcome classification**, not a complete HTTP client library. Depending on the app, you may also need timeouts, retries, token refresh, tracing, and sensitive-data protection at the same boundary.

## 7. Handling outcomes without losing meaning

A function converting lookup outcomes into UI states can be written in two layers: **handle Result first**, then handle **Option** inside the success branch.

```ts
type UserView =
  | Readonly<{ tag: 'ready'; name: string }>
  | Readonly<{ tag: 'missing'; message: string }>
  | Readonly<{ tag: 'error'; message: string }>
  | Readonly<{ tag: 'cancelled' }>;

function assertNever(value: never): never {
  throw new Error('Unhandled variant: ' + String(value));
}

function toUserView(
  result: Result<LookupError, Option<User>>,
): UserView {
  if (result.tag === 'ok') {
    if (result.value.tag === 'none') {
      return { tag: 'missing', message: 'User not found' };
    }
    return {
      tag: 'ready',
      name: result.value.value.displayName,
    };
  }

  switch (result.error.kind) {
    case 'cancelled':
      return { tag: 'cancelled' };
    case 'unauthorized':
      return { tag: 'error', message: 'Access denied' };
    case 'transport':
    case 'service':
      return {
        tag: 'error',
        message: 'Could not load profile. Please try again.',
      };
    case 'invalid-response':
      return {
        tag: 'error',
        message: 'Invalid response data received.',
      };
    default:
      return assertNever(result.error);
  }
}
```

`toUserView` is a **pure function** over inputs structured as immutable data: the same result produces the same UI state without network calls. Side effects like showing toasts, updating DOM, and logging happen in an outer layer.

The advantage of `switch` on `kind` is that when a new error code is added, `never` type checking helps catch unhandled locations (with suitable TypeScript configuration). Never replace `default` with a branch returning "Not found" for unknown errors.

### Be careful with phrasing like "could not load"

When the UI needs to distinguish "unauthorized", "no data", and "temporary failure", messages **must derive from typed states**, not from `if (!user)` after everything has been coerced to `null`.

## 8. `map` and `flatMap` preserve the error channel

Instead of catching errors at every step and returning `undefined`, use combinators on `Result`:

```ts
function mapResult<E, A, B>(
  result: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return result.tag === 'ok'
    ? ok<E, B>(transform(result.value))
    : err<E, B>(result.error);
}

function flatMapResult<E, A, B>(
  result: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return result.tag === 'ok'
    ? next(result.value)
    : err<E, B>(result.error);
}
```

`mapResult` transforms the success value while leaving errors intact. `flatMapResult` chains a **fallible step**: if the previous step failed, it skips the next step.

Example entering product quantity:

```ts
type QuantityError =
  | Readonly<{ code: 'INVALID_NUMBER' }>
  | Readonly<{ code: 'NON_POSITIVE' }>;

function parseQuantity(raw: string): Result<QuantityError, number> {
  const value = Number(raw);

  return raw.trim() !== '' && Number.isSafeInteger(value)
    ? ok<QuantityError, number>(value)
    : err<QuantityError, number>({ code: 'INVALID_NUMBER' });
}

function requirePositive(
  quantity: number,
): Result<QuantityError, number> {
  return quantity > 0
    ? ok<QuantityError, number>(quantity)
    : err<QuantityError, number>({ code: 'NON_POSITIVE' });
}

function parseValidQuantity(
  raw: string,
): Result<QuantityError, number> {
  return flatMapResult(parseQuantity(raw), requirePositive);
}

parseValidQuantity('3');    // { tag: 'ok', value: 3 }
parseValidQuantity('0');    // { tag: 'err', error: { code: 'NON_POSITIVE' } }
parseValidQuantity('abc');  // { tag: 'err', error: { code: 'INVALID_NUMBER' } }
```

If we returned `None` for `'abc'`, we would lose the fact that **the user needs to enter a valid numeric format**. When a required string has bad format, that is not "field omitted" (unless the input contract intentionally defines it that way).

### Preserve the cause; convert error types only at boundaries

A function converting error `E1` to `E2` helps when moving from infrastructure errors to business errors:

```ts
function mapError<E1, E2, A>(
  result: Result<E1, A>,
  transform: (error: E1) => E2,
): Result<E2, A> {
  return result.tag === 'err'
    ? err<E2, A>(transform(result.error))
    : ok<E2, A>(result.value);
}
```

Error type conversion should **preserve information needed** for subsequent decisions. For instance, mapping connection errors to `SERVICE_UNAVAILABLE` can be sensible; mapping all connection errors to "profile does not exist" is **semantically wrong**.

## 9. Recovery is a decision, not erasing errors

*Recovery* means **handling a known failure** to transition to another meaningful mode of operation. For example:

- When querying an optional setting returns **not found**, a default setting can be used.
- When valid cached data exists and the service transiently errors, the app may serve cache per **stale-while-revalidate** or permitted fallback policies.
- When authentication fails, prompt the user to fix credentials or re-login.

However, if you need to know whether a record truly exists, you cannot "recover" a connection error into `none`. Proper recovery requires knowing the **error kind** and **business context**.

Example of a simple retry policy:

```ts
function canRetryLookup(error: LookupError): boolean {
  return (
    error.kind === 'transport' ||
    (error.kind === 'service' && error.status >= 500)
  );
}
```

This is only an **illustrative rule**: not every `5xx` should be retried immediately; you also need attempt caps, timeouts, backoff, jitter, and overload protection. Some real network errors are also unsafe to auto-retry if the operation has **non-idempotent side effects**. For charging payments, creating orders, or sending notifications, determine whether the prior attempt partially executed.

### Logging errors without leaking sensitive data

```ts
type Logger = Readonly<{
  warn: (message: string, context: Readonly<Record<string, unknown>>) => void;
}>;

function reportLookupFailure(
  logger: Logger,
  error: LookupError,
  requestId: string,
): void {
  logger.warn('User lookup failed', {
    requestId,
    kind: error.kind,
    // Do not dump tokens, emails, response bodies, or raw cause into logs.
  });
}
```

Logging/tracing is an **intentional** side effect in the orchestration layer. Typed error data helps select safe fields for observability without pushing raw internal info to UIs or logs.

Note: **logging does not replace returning the error**. If the caller must decide based on the failure, the function must still return or throw per contract. "Already logged it, so return `null`" still causes upper layers to take wrong actions.

## 10. Default values: distinguishing missing data from valid zero

The `||` and `??` operators in JavaScript have different meanings:

```ts
const quantity = 0;

quantity || 10; // 10: because 0 is falsy
quantity ?? 10; // 0: because 0 is not null/undefined

const label = '';
label || 'No label'; // 'No label'
label ?? 'No label'; // ''
```

If `0`, `false`, or `''` are **valid values**, using `||` for fallback alters data unintentionally. `??` substitutes only when the value is `null` or `undefined`.

Even so, **`??` does not handle errors by itself**. If a function already turned a network outage into `undefined`:

```ts
const balance = (await loadBalanceBad()) ?? 0;
```

then `??` still masks the error: the program already lost the information inside `loadBalanceBad`. Apply fallbacks only after **confirming** that missing data is a valid case.

### Optional chaining is not a general error-handling mechanism

```ts
const city = user?.address?.city;
```

`?.` safely reads nested properties when an object may be `null`/`undefined`, yet it does not validate full schema conformance, replace I/O exception handling, or turn malformed responses into valid outcomes. If `address` is **required** by contract yet missing, silently yielding `undefined` hides corrupted data.

## 11. Asynchrony: `Promise<Result<E, T>>` can still reject

A signature such as:

```ts
type RemoteLookup = (
  id: string,
) => Promise<Result<LookupError, Option<User>>>;
```

helps **model** application errors, yet **TypeScript cannot prevent runtime exceptions or Promise rejections**. Possible outcomes include:

```text
Promise<Result<E, Option<T>>>
  |
  +--- fulfilled: err(E)
  |
  +--- fulfilled: ok(none)
  |
  +--- fulfilled: ok(some(T))
  |
  +--- rejected: runtime exception/error outside the Result channel
```

The I/O boundary can choose to **convert expected errors** into `Result.err`. Yet avoid catching every exception and converting it into a generic business error if doing so hides programming bugs. Example:

```ts
type ServiceError =
  | Readonly<{ code: 'UNAVAILABLE'; cause: unknown }>
  | Readonly<{ code: 'CANCELLED' }>;

async function runRemote<A>(
  task: () => Promise<A>,
): Promise<Result<ServiceError, A>> {
  try {
    return ok<ServiceError, A>(await task());
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<ServiceError, A>({ code: 'CANCELLED' });
    }
    return err<ServiceError, A>({ code: 'UNAVAILABLE', cause });
  }
}
```

**Important limitation:** `runRemote` above classifies **every non-cancellation exception** as `UNAVAILABLE`. Use it only when `task`'s contract genuinely guarantees remaining exceptions denote infrastructure outages. If `task` can harbor `TypeError` bugs, data-parsing errors, or business-check exceptions, classify more finely or let programming bugs propagate. No generic `try/catch` can infer the true cause automatically.

### `Promise.all` does not handle business semantics automatically

```ts
const tasks = ids.map((id) => findUserHttp(id, fetchUser));
const results = await Promise.all(tasks);
// When fulfilled: Result<LookupError, Option<User>>[].
```

If `findUserHttp` settles with `Result.err`, `Promise.all` still considers that Promise **fulfilled**, because `Result.err` is **a value**. Conversely, if a Promise truly rejects, `Promise.all` rejects and **does not cancel** other already-started operations.

To aggregate results, decide:

- Do we need **all** records or allow returning partial results?
- Should one item's error fail the entire operation?
- Must we keep **not found** distinct from **infrastructure error** for each ID?
- When one request fails, may remaining requests continue or must they be cancelled?

If you want to collect **runtime settlement status** for all Promises (including rejections), use `Promise.allSettled` and classify afterward:

```ts
const tasks = ids.map((id) => findUserHttp(id, fetchUser));
const settled = await Promise.allSettled(tasks);

for (const item of settled) {
  if (item.status === 'rejected') {
    // Runtime exception: handle on the appropriate channel.
    continue;
  }

  if (item.value.tag === 'err') {
    // Modeled application error.
    continue;
  }

  if (item.value.value.tag === 'none') {
    // Query succeeded with no record.
    continue;
  }

  // Valid User available at item.value.value.value.
}
```

`Promise.allSettled` **does not accumulate business errors automatically**; it only exposes each Promise's runtime status. Using `continue` in this illustration only marks branches—it is **not** a recommended production policy: real systems must record outcomes, surface reports, or apply corresponding recovery.

## 12. Fail-fast vs. error accumulation: two distinct policies

`Result` composed with `flatMap` suits **fail-fast**: if the prior step fails, do not run the next step.

```ts
function validateAndParse(
  raw: string,
): Result<QuantityError, number> {
  return flatMapResult(parseQuantity(raw), requirePositive);
}
```

When validating multiple **independent** fields, we often want to return **all errors** so the user fixes them in one turn. That is the goal of `Validation` in an Applicative context:

```ts
type Validation<E, T> =
  | Readonly<{ tag: 'valid'; value: T }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

type FormError = Readonly<{ field: string; message: string }>;

function validateName(value: string): Validation<FormError, string> {
  return value.trim().length > 0
    ? { tag: 'valid', value: value.trim() }
    : {
        tag: 'invalid',
        errors: [{ field: 'name', message: 'Name cannot be empty' }],
      };
}

function validateAge(value: number): Validation<FormError, number> {
  return Number.isInteger(value) && value >= 18
    ? { tag: 'valid', value }
    : {
        tag: 'invalid',
        errors: [{ field: 'age', message: 'Age must be 18 or older' }],
      };
}

type FormData = Readonly<{ name: string; age: number }>;

function validateForm(
  rawName: string,
  rawAge: number,
): Validation<FormError, FormData> {
  const name = validateName(rawName);
  const age = validateAge(rawAge);
  const errors: FormError[] = [];

  if (name.tag === 'invalid') errors.push(...name.errors);
  if (age.tag === 'invalid') errors.push(...age.errors);

  if (errors.length > 0) {
    return { tag: 'invalid', errors };
  }

  // Both conditions hold only when no errors remain.
  if (name.tag === 'valid' && age.tag === 'valid') {
    return {
      tag: 'valid',
      value: { name: name.value, age: age.value },
    };
  }

  throw new Error('Inconsistent Validation state');
}

validateForm('', 12);
// { tag: 'invalid', errors: [name error, age error] }
```

The function above illustrates **accumulating error info**, rather than turning errors into `none`. In general Applicative implementations, error combining relies on a Semigroup or Monoid (e.g., list concatenation) obeying corresponding laws.

**Special case:** `throw new Error(...)` at the end of the example reacts to a state **impossible by program logic**, not an ordinary input error. With careful design and TypeScript control-flow narrowing, code can be structured without needing this branch. Crucially, do not turn a genuine programming bug into "user omitted input".

## 13. Not finding data does not always mean `Option.none`

Even "not found" must be interpreted in **business context**.

Examples:

- **Optional search:** searching products by keyword with no results is normal → `Option.none` or an empty array when the query succeeded.
- **Required reference:** an order declares `userId`, yet the referenced user does not exist → may be a **data invariant error**, not "an order without a user is fine".
- **Required configuration:** a startup configuration key is missing → **configuration error**, not an optional missing value.
- **Cache miss:** absence in cache is usually a **normal outcome** triggering primary-source lookup; **cache server disconnect** is a different outage.
- **Authorization:** an API may deliberately return the same `404` response when a resource exists yet the caller lacks permission, preventing existence disclosure. Here `404` belongs to the **endpoint's security contract**, so you cannot assume every `404` proves the record does not exist.

Therefore the question is not "what does `null` mean in the language?", but **"in this function's business contract, what does absence represent?"**. When an operation failed so you cannot know for sure, return an error rather than guessing missing data.

## 14. Testing to catch swallowed errors

Do not test only the **happy path**. For a function that may lack data or fail, maintain a **path matrix**:

| Input / simulated scenario | Expected outcome | What must not happen |
| --- | --- | --- |
| Valid ID, API 200, valid JSON | `ok(some(user))` | Do not alter user data |
| Valid ID, API 404 per contract | `ok(none)` | Do not report 500 server error |
| API 401/403 | `err(unauthorized)` | Do not return `none` |
| API 503 | `err(service)` | Do not return empty array or dummy data |
| Network rejected | `err(transport)` | Do not report "not found" |
| AbortError | `err(cancelled)` per example policy | Do not treat as data error |
| API 200 with schema-invalid JSON | `err(invalid-response)` | Do not blind-cast `as User` and proceed |
| `age` field omitted | `ok(none)` | Do not report required error if contract is optional |
| `age` field has wrong type string | `err(FieldError)` | Do not silently skip into `none` |
| Quantity 0 when positive required | `err(NON_POSITIVE)` | Do not use `||` to substitute another number |

A simple test for pure functions:

```ts
function expectEqual(actual: unknown, expected: unknown): void {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error('Unexpected result');
  }
}

expectEqual(
  decodeOptionalAge(undefined),
  ok<FieldError, Option<number>>(none()),
);

expectEqual(
  decodeOptionalAge(0),
  ok<FieldError, Option<number>>(some(0)),
);

expectEqual(
  parseValidQuantity('0'),
  err<QuantityError, number>({ code: 'NON_POSITIVE' }),
);
```

`JSON.stringify` is used here only as a simplified equality check for **small, plain JSON data structures** in examples. It is not a general deep-equality comparator for `undefined`, `Error`, `Map`, circular structures, or objects with keys constructed in different orders. In real projects, use test framework assertions and type-appropriate comparisons.

### Testing HTTP boundaries without a real network

Because `findUserHttp` accepts `fetchUser` as a dependency, tests can pass stubs:

```ts
const notFoundResponse = async (_url: string): Promise<Response> =>
  new Response(null, { status: 404 });

const notFound = await findUserHttp('missing-id', notFoundResponse);
expectEqual(
  notFound,
  ok<LookupError, Option<User>>(none()),
);

const unavailableResponse = async (_url: string): Promise<Response> =>
  new Response(null, { status: 503 });

const unavailable = await findUserHttp('user-42', unavailableResponse);
if (
  unavailable.tag !== 'err' ||
  unavailable.error.kind !== 'service'
) {
  throw new Error('Must distinguish service error from not found');
}
```

Tests need no network or database connection. More complex runtime branches such as timeouts, `AbortError`, invalid JSON, and schema mismatches should also have dedicated tests. This is the payoff of separating the **pure computational core** from the **I/O layer**.

## 15. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`catch` returning `null` makes programs safer." | It can mask errors and cause callers to act wrongly. Safety requires classification and intentional handling. |
| "No data and failed to load data are both `None`." | One is a valid outcome; the other is an operation failure. |
| "Using `Result` means exceptions can never be thrown." | JavaScript still has exceptions and Promise rejections outside `Result`. |
| "Error 404 always means the record does not exist." | Depends on API contract, routing, and security policies. |
| "Using `?? 0` is right whenever numbers are missing." | Only when nullish means valid absence and the business permits defaulting to 0. |
| "`?.` replaces schema checking." | Optional chaining does not validate shapes or classify protocol failures. |
| "Logging then returning `none` means the error is handled." | Logging does not restore outcome info needed by callers. |
| "`Promise.all` turns `Result.err` outcomes into rejections." | `Result.err` remains a fulfilled Promise value. |
| "`Promise.allSettled` automatically recovers business errors." | It only reports Promise statuses; business policy remains the program's responsibility. |
| "Every missing piece of data needs an error." | In optional cases, `Option.none` is the right, clear outcome. |
| "Having a fallback means error handling is done." | Fallbacks need permitted conditions, staleness tracking, and sometimes degraded-service reporting. |

## 16. Self-practice exercises

### Exercise 1 — Spot the swallowed error

```ts
async function getInventory(): Promise<readonly Item[]> {
  try {
    return await readInventory();
  } catch {
    return [];
  }
}
```

**Question:** When is `[]` a valid outcome? Why can `catch` here be dangerous?

**Answer hint:** `[]` is valid when reading **succeeded** and confirmed zero items exist. If the inventory service goes down, `catch` tricks the program into thinking stock is empty, risking wrong ordering decisions or reports. Return a typed error or let exceptions propagate to a handleable layer.

### Exercise 2 — Choose the return type

Choose `Option`, `Result`, or `Result<Option>` for three computations:

1. Find an item with code `sku` in an already-loaded valid array.
2. Parse a required ID string that must be a positive integer.
3. Look up a profile via an API that can drop the network, where a valid profile may not exist.

**Answer:** (1) `Option<Product>`; (2) `Result<ParseError, number>`; (3) `Promise<Result<LookupError, Option<User>>>` if asynchronous.

### Exercise 3 — Predict `||` vs. `??` outcomes

```ts
const count = 0;
const a = count || 5;
const b = count ?? 5;
```

**Answer:** `a = 5`, `b = 0`. If `0` is a valid value, `??` is preferable to substitute only on `null` or `undefined`.

### Exercise 4 — Distinguishing Promise from Result

A function returns `Promise<Result<E, T>>`. It fulfills with `{ tag: 'err', error: e }`. Does `Promise.all` treat that Promise as fulfilled or rejected?

**Answer:** fulfilled. `Result.err` is a **normal Promise value**; a rejected Promise is a different channel. Read and handle `result.tag` after the Promise settles.

### Exercise 5 — Intentional recovery

An app loads a product list. When returning `ok([])`, it displays "No products yet". When returning `err(service)`, it may use stale cache per an allowed policy. Why should `err(service)` not immediately be converted into `ok([])`?

**Answer:** because a failed operation **does not prove** the list is truly empty. `ok([])` masks the error state, risking misleading UI or wrong business decisions. When using cache, mark data as stale or at least retain degraded-service status for layers that need it.

### Exercise 6 — Testing not found vs. disconnected

Design two stubs for `findUserHttp`: one returning `Response(404)` and one returning a Promise rejected with `Error('network down')`. How must their two outcomes differ?

**Answer:** the `404` stub should yield `ok(none)` if the API contract defines 404 as no profile. The rejected stub (not an AbortError) must yield `err({ kind: 'transport', ... })`, never `ok(none)`.

### Exercise 7 — Analyzing errors at the boundary

An API returns HTTP 200 with JSON `{ "id": 10, "displayName": null }`, while `User` requires both `id` and `displayName` to be strings. Should you cast `as User` and proceed?

**Answer:** no. Runtime JSON violates the schema; return an invalid-response error such as `err(invalid-response)`. TypeScript type assertions do not make bad JSON valid and can cause errors downstream.

## 17. Checklist for any function that can lack data or fail

When writing or reviewing code, ask in turn:

1. **Is "no value" a valid outcome of this computation?** If yes, define clearly when `None` is returned; if no, use a meaningful error.
2. **Which failure causes exist?** Bad input, unauthorized access, infrastructure outage, invalid response, timeout, cancellation, or programming bug?
3. **What action does each cause require?** Fix input, intentionally ignore, retry, fallback, abort operation, or alert ops?
4. **Does any `catch` erase error kinds?** Specifically inspect `catch {}`, `catch { return null }`, `catch { return [] }`, and `.catch(() => undefined)`.
5. **Does any default mask valid data?** Check `0`, `false`, empty strings, and `||` vs. `??`.
6. **Does the I/O boundary classify errors accurately?** Avoid turning every HTTP 404 into "no data" unless the API commits to it; validate JSON and scope public errors.
7. **Are async error channels defined?** Distinguish `Result.err`, Promise rejections, task cancellation, runtime bugs, and started-but-unfinished tasks.
8. **Do combinators preserve semantics?** Use `map` for success values, `flatMap` for fallible steps, Validation when multiple independent errors are needed.
9. **Are there separate tests for each critical branch?** Especially include a test proving **network loss is not reported as "not found"**.
10. **Where do side effects sit?** Control logging, HTTP, database, retries, and UI updates in orchestration; keep result-to-data transformations as pure as possible.

**Conclusion:** `Option` helps describe **valid absence**; `Result` carries **why a computation did not complete properly**; Promises and runtime effects add channels requiring dedicated handling. Functional programming does not encourage hiding errors behind `None`. On the contrary, functional design encourages **modeling every possibility as typed data**, transforming them with lawful functions, and choosing fallbacks or ignoring errors only when **the business contract genuinely permits it**.
