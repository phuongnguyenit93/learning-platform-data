# Error Recovery, Providing Defaults, and Choosing Fallback Branches

In **Functional Programming**, a computation may fail to produce an expected value: a configuration key is missing, a record does not exist, input data has the wrong format, or a remote service errors out. A reliable program must explicitly decide **which cases can proceed with a default value**, **which cases should try an alternative branch**, and **which cases must preserve the error for the caller to handle**.

This lesson belongs to the **Errors and Missing Values** chapter of the `FUNCTIONAL_PROGRAMMING` module. We will apply pure functions, immutable data, higher-order functions, and computation composition to build typed, testable, and predictable recovery policies. `Option`/`Maybe`, `Result`/`Either`, `map`, `flatMap`, and `orElse` also illustrate how Functor and Monad ideas support multi-branch handling in real software.

## 1. Learning outcomes

After this lesson, you can:

1. Distinguish **missing data** from **errors**, and distinguish a valid default value from one that masks errors.
2. Read the signatures of `getOrElse`, `orElse`, `recover`, and `mapError` and know when each is needed.
3. Understand **left-biased** branch selection and the importance of evaluating fallback branches only when needed (*lazy fallback*).
4. Write pipelines using `Option` and `Result` without losing error types or silently discarding serious failures.
5. Design asynchronous recovery chains obeying policies for retry, timeout, cancellation, and side-effect ownership.
6. Record the provenance of fallback values, test edge cases, and recognize trade-offs when fallbacks alter data quality.

## 2. Three situations that must be modeled differently

Consider an application reading UI language and account details:

| Situation | Example | Usually suitable modeling |
|---|---|---|
| **Value present** | User selected language `"vi"` | Normal value, or `some/ok` branch |
| **No value** | User has not selected a language yet | `Option.none`; may use default |
| **Error** | Corrupted config, unauthorized access, API failure | `Result.error` with error code/context |

**Absent** does not necessarily mean **wrong**. A user not choosing a language yet may be a valid state for applying `"vi"` by default. However, "no permission to access profile" should usually not be turned into "user has no profile": doing so distorts business meaning and bypasses data protection.

Mathematically, we can model:

\[
\operatorname{Option}(A)=\operatorname{None}\;|\;\operatorname{Some}(A)
\]

and

\[
\operatorname{Result}(A,E)=\operatorname{Ok}(A)\;|\;\operatorname{Err}(E).
\]

In `Option`, possible absence is part of the **result type**. In `Result`, error is also **data represented in the type**. Both approaches avoid hidden control flows via exceptions and support composition with pure functions.

### Why not just return null?

`null` may suffice at simple boundaries. Yet across multiple steps, a sum type like `Option` clearly separates presence/absence branches and supports uniform definitions of `map`, `flatMap`, and `getOrElse`. When failure reasons are needed, `Result` preserves error details that `null` cannot carry.

**Do not turn every abnormal case into `none`.** Converting `Result.error` into `Option.none` is an **information-losing** operation that requires a clear business justification.

## 3. Types used throughout this lesson

The examples below use TypeScript with `strictNullChecks` and *discriminated unions*.

~~~ts
type Option<A> =
  | { readonly tag: "some"; readonly value: A }
  | { readonly tag: "none" };

type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A = never>(): Option<A> =>
  ({ tag: "none" });

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "error", error });
~~~

Examples creating values:

~~~ts
const chosenLocale: Option<string> = some("vi");
const missingLocale: Option<string> = none();

type LoadError = "Unauthorized" | "Unavailable";
const loadedName: Result<string, LoadError> = ok("Lan");
const failedName: Result<string, LoadError> = err("Unavailable");
~~~

Thanks to `tag`, TypeScript narrows types accurately in each branch. `readonly` reduces the risk of mutating objects through references of these types at compile time; it does not freeze objects at runtime. The functions below are designed **not to mutate their arguments**.

## 4. Supplying defaults for Option: getOrElse

When absence is valid and a clear replacement value exists, we can **extract the value or use a default**:

\[
\operatorname{getOrElse}(\operatorname{Some}(a),d)=a,
\]
\[
\operatorname{getOrElse}(\operatorname{None},d)=d.
\]

~~~ts
function getOrElse<A>(option: Option<A>, defaultValue: A): A {
  return option.tag === "some"
    ? option.value
    : defaultValue;
}

const a = getOrElse(some("en"), "vi"); // "en"
const b = getOrElse(none<string>(), "vi"); // "vi"
~~~

This operation has conceptual signature:

\[
\operatorname{getOrElse}:\operatorname{Option}(A)\times A\rightarrow A.
\]

It **leaves the Option context** to return a value `A`. This is a business decision: from that point on, recipients cannot tell whether the value came from the user or from the default unless additional metadata is kept.

### Defaults must be valid in the domain

For instance, if a system needs an exchange rate from an external service, returning `1` when the service errors can produce wrong transactions. Conversely, defaulting font size to `16` when no personal preference is set can be a valid policy.

| Data | Is a default value usually suitable? | Condition |
|---|---|---|
| UI language | Usually yes | `"vi"` is a supported language |
| Rows per page | Usually yes | `20` lies within permitted bounds |
| Currency exchange rate | Requires great caution | Do not turn query failures into rate `1` |
| Access permission | Should not default to "allowed" | Prefer safe denial and reporting the right error kind |

A good default is a **documented policy**, holds a value within the valid domain, and does not hide outages that must be handled.

## 5. Eager defaults vs. lazily evaluated defaults

In strict-evaluation languages like JavaScript, all argument expressions are evaluated before the function is invoked:

~~~ts
function expensiveDefault(): string {
  console.log("Computing default");
  return "vi";
}

getOrElse(some("en"), expensiveDefault());
// expensiveDefault still runs even though Option holds "en".
~~~

If constructing the default is expensive or can fail, use a **deferred function** (*thunk*) to evaluate only when needed:

~~~ts
function getOrElseLazy<A>(
  option: Option<A>,
  defaultFactory: () => A
): A {
  return option.tag === "some"
    ? option.value
    : defaultFactory();
}

const displayLocale = getOrElseLazy(
  some("en"),
  () => expensiveDefault()
);
// "en"; expensiveDefault is not called.
~~~

Conceptual signature:

\[
\operatorname{getOrElseLazy}:\operatorname{Option}(A)\rightarrow
(\mathrm{Unit}\rightarrow A)\rightarrow A.
\]

The function `() => A` is a **deferred computation**, not automatically asynchronous. For performing I/O, `() => Promise<A>` or a dedicated effect model may be needed.

**Note:** "Evaluate when needed" does not guarantee the default function is pure. If `defaultFactory` reads the clock, logs, or calls the network, those remain side effects and must be managed explicitly. Laziness only controls **when evaluation happens**.

## 6. Choosing alternative branches with orElse

`getOrElse` reduces Option to a single value. `orElse` returns an **Option**, preserving the possibility of absence after the fallback branch:

~~~ts
function orElse<A>(
  first: Option<A>,
  alternative: () => Option<A>
): Option<A> {
  return first.tag === "some"
    ? first
    : alternative();
}

const fromProfile: Option<string> = none();
const fromWorkspace: Option<string> = some("fr");
const fromSystem: Option<string> = some("vi");

const chosen = orElse(
  fromProfile,
  () => orElse(fromWorkspace, () => fromSystem)
);
// { tag: "some", value: "fr" }
~~~

The fallback branch **runs only if the prior branch is `none`**. This is a **prioritized choice** (*left-biased choice*), checking sources from left to right:

~~~text
Priority 1: User profile ── some? ──► take immediately
             │ none
             ▼
Priority 2: Workspace ── some? ──► take immediately
             │ none
             ▼
Priority 3: System config ── some? ──► take immediately
             │ none
             ▼
           No value
~~~

Do not confuse `orElse` with `map` or `flatMap`. `map` transforms a value inside the context, `flatMap` chains dependent steps when a value is present, while `orElse` chooses an **alternative path when no value is present**.

### Selecting from multiple sources

~~~ts
function firstSome<A>(
  sources: readonly (() => Option<A>)[]
): Option<A> {
  for (const source of sources) {
    const candidate = source();
    if (candidate.tag === "some") return candidate;
  }
  return none();
}

const selected = firstSome([
  () => none<string>(),
  () => some("workspace"),
  () => some("system") // Does not run.
]);
// { tag: "some", value: "workspace" }
~~~

The API accepts **factories** to ensure lower-priority sources are not accessed when higher-priority sources already have data. Passing an already-evaluated array of `Option`s created via network calls would have fired those calls before entering `firstSome`.

## 7. Recovering from errors with Result: recover and orElse

With `Result<A, E>`, recovery must decide **which error kinds may be converted into another outcome**:

~~~ts
function recover<A, E>(
  result: Result<A, E>,
  onError: (error: E) => A
): A {
  return result.tag === "ok"
    ? result.value
    : onError(result.error);
}

const offline: Result<string, "Unavailable"> =
  err("Unavailable");

const value = recover(offline, error => {
  if (error === "Unavailable") return "Local copy";
  return "No data";
});
// "Local copy"
~~~

`recover` above returns **A**; callers no longer know the result originated from an error unless a provenance-preserving type is used. If only certain errors are recoverable, keep the `Result` type after handling and **propagate non-recoverable errors**:

~~~ts
type ProfileError =
  | { readonly kind: "NotFound" }
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Unauthorized" };

type Profile = {
  readonly name: string;
  readonly mode: "live" | "guest";
};

function recoverNotFound(
  result: Result<Profile, ProfileError>
): Result<Profile, ProfileError> {
  if (result.tag === "ok") return result;

  if (result.error.kind === "NotFound") {
    return ok({ name: "Guest", mode: "guest" });
  }

  // Do not automatically ignore Unauthorized or Unavailable.
  return result;
}
~~~

`NotFound` in this example has a policy converting to a guest profile; `Unauthorized` must not be turned into guest, because that is an access-control scenario whose meaning must be preserved.

### Result.orElse returns a new Result

~~~ts
function orElseResult<A, E, F>(
  first: Result<A, E>,
  alternative: (error: E) => Result<A, F>
): Result<A, F> {
  return first.tag === "ok"
    ? first
    : alternative(first.error);
}

const cached: Result<string, "CacheMiss"> = err("CacheMiss");
const fallback = orElseResult(
  cached,
  _reason => ok<string, "ServiceDown">("Value from another source")
);
// { tag: "ok", value: "Value from another source" }
~~~

`orElseResult` lets the fallback branch **also fail**, returning a `Result` for the caller to handle next. Note, however, that the new error type `F` **replaces** the initial error type `E` if the fallback fails; to keep both, design a composite error or a structure holding attempt history.

## 8. Transforming errors vs. recovering from errors

`mapError` only changes the **error representation**; it does not turn an error into success:

~~~ts
function mapError<A, E, F>(
  result: Result<A, E>,
  f: (error: E) => F
): Result<A, F> {
  return result.tag === "error"
    ? err(f(result.error))
    : result;
}

type ApiError = { readonly status: number };
type DomainError =
  | { readonly kind: "Forbidden" }
  | { readonly kind: "ServiceError" };

function classify(error: ApiError): DomainError {
  return error.status === 403
    ? { kind: "Forbidden" }
    : { kind: "ServiceError" };
}

const remote: Result<string, ApiError> =
  err({ status: 403 });

const domainResult = mapError(remote, classify);
// { tag: "error", error: { kind: "Forbidden" } }
~~~

Comparison:

| Operation | When value present | When absent/error | Return type |
|---|---|---|---|
| `mapOption(f)` | Transforms value inside `some` | Preserves `none` | `Option<B>` |
| `getOrElse(default)` | Extracts value | Uses default | `A` |
| `orElseOption(fallback)` | Keeps `some` | Tries another Option | `Option<A>` |
| `mapResult(f)` | Transforms value inside `ok` | Preserves error | `Result<B,E>` |
| `mapError(f)` | Keeps success | Changes error type | `Result<A,F>` |
| `recover(onError)` | Extracts value | Converts error to value | `A` |
| `orElseResult(fallback)` | Keeps success | Tries another computation | `Result<A,F>` |

In real APIs, function names vary: `fold`, `getOrElse`, `unwrapOrElse`, `catchAll`, `orElse`, `recoverWith`. What matters is **the signature and branch-handling rules**. An API named `orElse` might return a plain value, a contextual wrapper, or handle only a subset of errors; read the definition rather than guessing from the name.

## 9. Composing success values with map and flatMap

Recovery is only **one part** of a pipeline. When a subsequent step depends on the previous result, use `flatMap`/`bind` to keep errors inside the context:

~~~ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => Result<B, E>
): Result<B, E> {
  return result.tag === "ok"
    ? f(result.value)
    : result;
}

type ParseError =
  | { readonly kind: "NotANumber" }
  | { readonly kind: "OutOfRange" };

function parsePercent(raw: string): Result<number, ParseError> {
  if (raw.trim() === "") return err({ kind: "NotANumber" });
  const n = Number(raw);
  if (!Number.isFinite(n)) return err({ kind: "NotANumber" });
  if (n < 0 || n > 100) return err({ kind: "OutOfRange" });
  return ok(n);
}

const valid = flatMapResult(
  parsePercent("25"),
  n => ok<number, ParseError>(n / 100)
); // { tag: "ok", value: 0.25 }
~~~

If `parsePercent` fails, the callback `n => ...` does not run and the error stays intact. `flatMap` does not automatically recover; it **forwards success to the next step and preserves prior errors when unable to continue**.

Conceptually:

\[
\operatorname{flatMap}:\operatorname{Result}(A,E)
\rightarrow(A\rightarrow\operatorname{Result}(B,E))
\rightarrow\operatorname{Result}(B,E).
\]

That is the computation-combining model commonly called a **Monad** for `Result` with fixed `E`; `map` is the corresponding Functor operation. `orElseResult` runs **along the error branch**, representing the dual composition direction.

### Default before or after validation?

Suppose an input value is optional:

~~~ts
const raw: Option<string> = none();

const rawWithDefault = getOrElse(raw, "25");
const parsed = parsePercent(rawWithDefault);
// { tag: "ok", value: 25 }
~~~

This policy is valid if missing data means using `25`, yet **you must not automatically replace every unparseable string with `25`**. "Not entered" and "entered wrongly" are two distinct cases; applications should normally report specific errors for malformed strings.

## 10. JavaScript operators: ??, ||, and ??=

At ordinary data boundaries, `??` is a concise way to supply defaults when a value is `null` or `undefined`:

~~~ts
const timeoutMs: number | undefined = undefined;
const chosenTimeout = timeoutMs ?? 5000; // 5000

const zeroSetting: number | null = 0;
const emptySetting: string | undefined = "";
const disabledSetting: boolean | undefined = false;

const zero = zeroSetting ?? 5000;        // 0
const empty = emptySetting ?? "default";  // ""
const disabled = disabledSetting ?? true; // false
~~~

By contrast, `||` uses **truthy/falsy**, so it can overwrite `0`, `""`, and `false`:

~~~ts
const pageSize = 0;
const withOr = pageSize || 20;   // 20
const withNullish = pageSize ?? 20; // 0
~~~

In configuration, values like `0` or `false` are often **meaningful**, making `??` more accurate when only handling missing data.

### When is the default evaluated?

~~~ts
function loadDefault(): string {
  console.log("load");
  return "vi";
}

const configuredLocale: string | undefined = "en";
const locale = configuredLocale ?? loadDefault();
// "en", loadDefault does not run.

let preferred: string | null = null;
preferred ??= loadDefault();
// preferred = "vi"; loadDefault runs once.
~~~

`??` and `??=` short-circuit: the right-hand side is evaluated only when the left-hand side is `null` or `undefined`. However, these operators **do not distinguish reasons for absence** and do not represent typed errors. They suit simple data; for business errors needing details, use `Result` or an equivalent representation.

**Practical note:** a property absent from an object and a property explicitly set to `undefined` are treated identically by `??`, even though business logic sometimes needs to distinguish them. When necessary, check property presence via an appropriate mechanism before defaulting.

## 11. Business example: selecting configuration by priority order

A system has three language configuration sources:

1. User preference.
2. Workspace preference.
3. System-wide default.

All sources return `Option<string>`; the source name is retained alongside the result so callers know **where the value came from**.

~~~ts
type SourceName = "user" | "workspace" | "system";

type Sourced<A> = {
  readonly value: A;
  readonly source: SourceName;
};

function firstAvailable<A>(
  sources: readonly {
    readonly name: SourceName;
    readonly load: () => Option<A>;
  }[]
): Option<Sourced<A>> {
  for (const source of sources) {
    const item = source.load();
    if (item.tag === "some") {
      return some({ value: item.value, source: source.name });
    }
  }
  return none();
}

const selection = firstAvailable([
  { name: "user", load: () => none<string>() },
  { name: "workspace", load: () => some("en") },
  { name: "system", load: () => some("vi") }
]);

// { tag: "some", value: { value: "en", source: "workspace" } }
~~~

The program above has **priority rules encoded explicitly**. The `system` source is not invoked once `workspace` provides a value. Because the `load` functions in this example are pure, we can test every branch and outcome without external connections.

### Distinguishing not found from configuration read errors

If a source can return errors, pure `Option` is insufficient. We can use:

\[
\operatorname{Result}(\operatorname{Option}(A),E).
\]

It yields three distinct possibilities: `ok(some(a))`, `ok(none)`, and `error(e)`.

~~~ts
type ConfigError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Forbidden" };

type ConfigRead = Result<Option<string>, ConfigError>;

function chooseConfig(
  readUser: () => ConfigRead,
  readWorkspace: () => ConfigRead
): ConfigRead {
  const user = readUser();
  if (user.tag === "error") return user;
  if (user.value.tag === "some") return user;

  const workspace = readWorkspace();
  if (workspace.tag === "error") return workspace;
  if (workspace.value.tag === "some") return workspace;

  return ok(some("vi"));
}
~~~

In this design, **only `ok(none)` is allowed to fall through to the next source**. An error reading the current source is preserved to avoid masking outages. If the business allows falling back on `Unavailable`, add **an explicit branch** for that error; do not collapse every `error` into `none`.

## 12. Policy-driven recovery: which errors may be substituted?

An operational policy might be:

- `NotFound`: create a new value or use a default, if missing data is normal.
- `Unavailable`: try the most recent valid cache, if the app permits stale data.
- `InvalidInput`: return the error for the user to fix input.
- `Unauthorized` / `Forbidden`: do not automatically substitute data from another source that could bypass permissions.

Note: this is an **example policy**, not a universal rule across all systems. The meaning of `NotFound` and whether fallback is allowed depend on the business domain.

~~~ts
type DataError =
  | { readonly kind: "NotFound" }
  | { readonly kind: "Unavailable" }
  | { readonly kind: "InvalidInput"; readonly field: string }
  | { readonly kind: "Forbidden" };

type DocumentData = {
  readonly id: string;
  readonly content: string;
};

function chooseDocument(
  remote: Result<DocumentData, DataError>,
  readLocal: () => Option<DocumentData>
): Result<DocumentData, DataError> {
  if (remote.tag === "ok") return remote;

  if (remote.error.kind !== "Unavailable") {
    return remote;
  }

  const cached = readLocal();
  return cached.tag === "some"
    ? ok(cached.value)
    : remote;
}
~~~

`chooseDocument` tries the cache only for `Unavailable`. If the cache is also missing, the function keeps the **original error**, avoiding a false message saying "document does not exist". Choosing between the original error, cache error, or a combined error depends on which information matters most to the caller.

### Do not overlook cache validity

In production programs, `readLocal` must verify TTL, data version, access permissions, and whether stale data is acceptable for the current operation. Fallback data may suit **read-only display**, yet be unsuitable for **transactions requiring real-time accuracy**.

## 13. Asynchronous recovery: run the next branch only after the prior fails

When computations return `Promise<Result<A,E>>`, trying alternative sources must execute **sequentially** if priority policy requires it.

~~~ts
async function orElseAsync<A, E>(
  first: () => Promise<Result<A, E>>,
  fallback: (error: E) => Promise<Result<A, E>>
): Promise<Result<A, E>> {
  const primary = await first();
  return primary.tag === "ok"
    ? primary
    : fallback(primary.error);
}

type NetworkError = { readonly kind: "Unavailable" };

declare function loadPrimary(): Promise<Result<string, NetworkError>>;
declare function loadBackup(): Promise<Result<string, NetworkError>>;

async function readWithBackup(): Promise<Result<string, NetworkError>> {
  return orElseAsync(
    loadPrimary,
    error => error.kind === "Unavailable"
      ? loadBackup()
      : Promise.resolve(err(error))
  );
}
~~~

`loadBackup` is called only if `loadPrimary` returns the error branch. This differs from:

~~~ts
// Both calls start immediately, even though primary might succeed.
const both = Promise.all([loadPrimary(), loadBackup()]);
~~~

`Promise.all` fits when **both results are needed** and there is a policy for coordinating multiple operations; it does not express the priority strategy "call backup only when primary fails".

### A rejected Promise differs from Result.error

`orElseAsync` above handles **`Result.error` values**. If `first()` throws or returns a rejected Promise before yielding a `Result`, the exception **does not enter the `fallback` callback**. There are two options:

1. Require source adapters to always catch expected exceptions and convert them into typed `Result.error`.
2. Use `try/catch` at the I/O boundary, classify the error, and decide whether to try another source or propagate.

~~~ts
type FetchError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Unexpected"; readonly cause: unknown };

async function safeFetch(
  fetcher: () => Promise<string>
): Promise<Result<string, FetchError>> {
  try {
    return ok(await fetcher());
  } catch (cause: unknown) {
    return err({ kind: "Unexpected", cause });
  }
}
~~~

The illustrative adapter above groups all exceptions into `Unexpected` so callers **classify further**, rather than assuming all exceptions are recoverable network failures. In real applications, identify specific error kinds from protocols/drivers instead of guessing over arbitrary thrown values.

## 14. Retry, fallback, timeout, and cancellation are four distinct decisions

| Mechanism | Intent | Example |
|---|---|---|
| **Retry** | Re-attempt **the same source/operation** | Retry API call after transient error |
| **Fallback** | Switch to an **alternative source or handling** | Use cache when API is unavailable |
| **Timeout** | Bound wait duration per contract | Stop waiting on a slow API |
| **Cancellation** | Request stopping ongoing work | User closes screen, result no longer needed |

These mechanisms can be combined, yet they do not replace one another. A reasonable pipeline might be **retry primary a bounded number of times → if still failing with an eligible error, try backup → if no option remains, return error**.

Never assume retries are always safe. Submitting an order, charging payment, or sending email can cause side effects even if the prior call timed out. When retrying, protect against duplicate execution (*idempotency key*, state verification, proper transactions).

### Timeout does not automatically stop I/O

A `Promise.race` between a network call and a timer can resolve the result Promise early, yet **the underlying network work may still continue** without an actual cancellation mechanism. In JavaScript, `AbortController`/`AbortSignal` can be used when APIs support them, releasing resources according to the driver's contract.

~~~ts
async function fetchText(
  url: string,
  signal: AbortSignal
): Promise<string> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.text();
}
~~~

`fetch` accepts an abort signal, yet **not all async tasks support cancellation**. When cancelled by the user, usually preserve a "cancelled" state and stop the pipeline instead of triggering a fallback that keeps doing unwanted work.

### Ordering when combining policies

~~~text
                   Data request
                         │
                         ▼
             Read primary (with timeout)
                 /             \
             Success          Error
                │                │
                ▼                ▼
          Return result    Classify error
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
               Retryable?              Not retryable
                     │                       │
              Bounded retries         Fallback allowed?
                                             │
                                   Yes ──────┴────── No
                                    │                │
                                    ▼                ▼
                               Read backup      Return error
~~~

This is only a **policy diagram**, not a mandate that every error must be retried before fallback. Policy depends on latency, cost, data criticality, permissions, and side effects.

## 15. Recording value provenance after recovery

An API returning bare `A` after fallback leaves consumers **unaware of data quality or provenance**. Where meaningful, use a result type carrying metadata:

~~~ts
type DataSource = "primary" | "cache" | "default";

type Resolved<A> = {
  readonly value: A;
  readonly source: DataSource;
  readonly isStale: boolean;
};

function resolveTheme(
  chosen: Option<string>,
  cached: Option<string>
): Resolved<string> {
  if (chosen.tag === "some") {
    return { value: chosen.value, source: "primary", isStale: false };
  }
  if (cached.tag === "some") {
    return { value: cached.value, source: "cache", isStale: true };
  }
  return { value: "light", source: "default", isStale: false };
}
~~~

For product or financial data, metadata may also need **update timestamp, version, source, and validation level**. `isStale` should not be hardcoded arbitrarily; this example uses constants only to illustrate branches, whereas real apps must derive it from stored metadata.

### Logging is a side effect; keep boundaries clear

If `resolveTheme` is pure, we can test the recovery decision using input data. The orchestration layer can inspect `Resolved` and record metrics or warn "using cached data".

~~~ts
const resolved = resolveTheme(none(), some("dark"));

if (resolved.source === "cache") {
  console.info("Displaying fallback data");
}
~~~

Separating pure decisions from logging prevents **re-evaluating an expression from emitting extra events**. Still, critical metrics like the number of failed primary queries must be measured at the I/O execution boundary, where the app knows actual attempt counts.

## 16. Laws of prioritized choice and transformation limits

Consider prioritized choice on `Option`:

\[
x \mathbin{\lhd} y =
\begin{cases}
x & \text{if }x=\operatorname{Some}(a),\\
y & \text{if }x=\operatorname{None}.
\end{cases}
\]

For pure `Option` values, we have:

- `None` is the **two-sided identity**: `None ◁ x = x` and `x ◁ None = x`.
- This choice is **associative**: `(x ◁ y) ◁ z = x ◁ (y ◁ z)`.
- It is **not commutative**: `Some("A") ◁ Some("B")` picks `"A"`, while swapping order picks `"B"`.

Thus, fallback sources can be **grouped** differently as long as priority order stays intact. These laws pertain to the meaning **pick the first Some**, without requiring all factories to execute.

~~~ts
const a: Option<string> = none();
const b: Option<string> = some("B");
const c: Option<string> = some("C");

const left = orElse(orElse(a, () => b), () => c);
const right = orElse(a, () => orElse(b, () => c));
// Both select Some("B").
~~~

For factories that log, perform I/O, mutate state, or throw, **comparing return values alone is insufficient** to conclude two refactorings behave identically. Algebraic laws are stated at the **pure-value** level; side-effect boundaries must be specified separately.

### Interaction with map

For a pure function `f: A -> B` and `mapOption`, prioritized choice distributes over value transformation:

\[
\operatorname{map}(f,\,x\lhd y)
=\operatorname{map}(f,x)\lhd\operatorname{map}(f,y).
\]

This property allows **choosing the source first then formatting the value**, or **formatting existing sources then choosing**, provided formatting is pure, terminates, and does not alter presence. In strict-evaluation programs, the second form may waste work formatting unchosen sources; use factories when preserving laziness.

## 17. When should you not recover?

Error recovery does not mean **always trying to return success**. Some errors must be preserved or escalated to orchestration:

- **Unauthorized:** Do not replace an authorization error with data from a weaker source if doing so bypasses access control.
- **Invalid data:** Do not apply defaults to mask bad input that the user can fix.
- **Business invariant violations:** Do not substitute values that could create invalid orders, balances, or states.
- **Side-effecting operations with unknown status:** Do not resend or switch sources before knowing whether the prior attempt executed.
- **User cancellation:** Do not treat cancellation as a reason to automatically try a new source.

A good policy specifies **recoverable errors**, **permitted fallback sources**, and **who is responsible when no source succeeds**. The function signature then reflects the true information flow instead of turning every failure into a seemingly valid value.

## 18. Testing recovery branches

Tests should cover both the **outcome** and the **number of fallback source calls**:

~~~ts
const calls: string[] = [];

const selected = firstSome([
  () => {
    calls.push("primary");
    return none<string>();
  },
  () => {
    calls.push("secondary");
    return some("found");
  },
  () => {
    calls.push("default");
    return some("fallback");
  }
]);

console.assert(selected.tag === "some");
console.assert(
  JSON.stringify(calls) === JSON.stringify([
    "primary",
    "secondary"
  ])
);
~~~

`firstSome` in section 6 accepts a list of **factories**, so the right test passes functions as shown above. When checking **value provenance** too, use `firstAvailable` from section 11, which accepts objects with `name` and `load`:

~~~ts
const calls2: string[] = [];
const selected2 = firstAvailable([
  { name: "user", load: () => {
    calls2.push("user");
    return none<string>();
  } },
  { name: "workspace", load: () => {
    calls2.push("workspace");
    return some("found");
  } },
  { name: "system", load: () => {
    calls2.push("system");
    return some("fallback");
  } }
]);
// selected2 = { tag: "some",
//   value: { value: "found", source: "workspace" } }
// calls2 = ["user", "workspace"]; system did not run.
~~~

In strict unit tests, standardize **one function signature per snippet** and use stubs/mocks to verify invocation counts. Never test only a single happy path.

| Scenario | Expectation to verify |
|---|---|
| Primary has value | Fallback not called |
| Primary lacks valid data | Next source chosen in order |
| All sources missing | Returns `none` or default per contract |
| `Unavailable` error permits fallback | Backup called once; provenance kept |
| `Forbidden` error | Does not call backup against policy |
| Backup also fails | Which error is returned and whether root cause is preserved |
| Expensive default | Default not computed when unnecessary |
| Values `0`, `false`, or `""` | Not confused with missing data |
| I/O cancelled | Stops recovery chain, triggers no new source |
| Retry after effectful op | Duplicate-execution protection in place |

## 19. Practice exercises

**Exercise 1 — Choosing operators.** Given `pageSize = 0` and default `20`, what are the results of `pageSize || 20` and `pageSize ?? 20`? Which fits when `0` carries business meaning?

**Exercise 2 — Option and default.** Given `some("en")` and `none<string>()`, write `getOrElse` to default to `"vi"`; distinguish using an eager default from using a factory.

**Exercise 3 — Priority branches.** Source A returns `none`, B returns `some("B")`, C returns `some("C")`. What does `firstSome([A,B,C])` choose and is source C called? Why?

**Exercise 4 — Not masking errors.** A profile reader returns `Result<Option<Profile>, ProfileError>`. Which cases correspond to "data present", "not found yet query succeeded", and "query failed"? Which case should try a default?

**Exercise 5 — Error mapping vs. recovery.** An API returns HTTP 403. When use `mapError` and when use `recover`? Why should 403 not be turned into a guest profile in every context?

**Exercise 6 — Lazy fallback.** `loadDefault()` is both slow and logs. Why does `getOrElse(some("en"), loadDefault())` still run `loadDefault` in JavaScript? Write a variant that invokes it only when data is missing.

**Exercise 7 — Async composition.** `loadPrimary()` returns `Promise<Result<A,E>>`. If it returns `Result.error`, call `loadBackup()`; if it succeeds, do not call backup. Write the control flow and explain why `Promise.all` fails to express this policy.

**Exercise 8 — Double failure.** Primary and backup both fail. Propose an error type retaining both failure origins. What is the trade-off between keeping all errors versus keeping only the last error?

**Exercise 9 — Algebraic laws.** With `x = none`, `y = some("B")`, `z = some("C")`, evaluate `(x ◁ y) ◁ z` and `x ◁ (y ◁ z)`. Is prioritized choice commutative?

**Exercise 10 — Cache policy.** A system reads product prices for checkout. The API fails with `Unavailable` and the cache expired one day ago. Should the stale cache immediately be used as the billing price? What information is needed before deciding?

### Answer hints

1. `0 || 20` is `20`; `0 ?? 20` is `0`. When defaulting only for `null`/`undefined`, use `??`.
2. `getOrElse(some("en"), "vi")` returns `"en"`, while `getOrElse(none<string>(), "vi")` returns `"vi"`. Use `getOrElseLazy(option, () => createDefault())` to construct the default only when needed.
3. Selects `some("B")`; because B already has a value, C is not called in an implementation taking factories and iterating sequentially.
4. `ok(some(profile))` is data present; `ok(none)` is query succeeded without data; `error(e)` is query failed. Defaulting should apply only where policy allows, usually `ok(none)`.
5. `mapError` keeps the error branch, translating 403 into a domain error like `Forbidden`. `recover` produces a substitute value. Do not turn 403 into guest automatically, as it can mask authorization errors and leak data.
6. JavaScript evaluates arguments before the call. Use `getOrElseLazy(some("en"), () => loadDefault())`.
7. Await primary; if `ok`, return immediately; if `error`, call backup. `Promise.all` starts both sources, violating the requirement to query backup only after failure.
8. One can use `{ kind: "AllSourcesFailed", failures: [{source:"primary", error:e1},{source:"backup",error:e2}] }`. Keeping all errors aids diagnostics but requires controlling size, sensitive info, and user display.
9. Both pick `some("B")` by associativity. Not commutative: `some("A") ◁ some("B")` differs from `some("B") ◁ some("A")`.
10. Do not automatically use stale cache for checkout pricing. You need pricing policies, validity windows, user consent, order consistency, and authoritative price confirmation.

## 20. Checklist for designing error recovery

1. **Classify states:** Is missing data an error? Which error kinds are eligible for recovery?
2. **Signature:** Should it return `A`, `Option<A>`, or `Result<A,E>`? Does provenance need recording?
3. **Default values:** Is the default valid, safe, and documented in the business domain?
4. **Laziness:** Is the fallback branch evaluated only when needed, or is I/O accidentally started eagerly?
5. **Source order:** Is there a clear priority order independent of unpredictable concurrent completion timing?
6. **Error preservation:** If fallback fails, does it preserve root causes or at least a diagnosable error code?
7. **Security and permissions:** Does using a fallback source bypass permissions or serve expired data?
8. **Retry/cancel:** Are retry limits, true I/O cancellation, and duplicate-execution protection present?
9. **Side effects:** Is the recovery decision separated from logging, network calls, or external state updates?
10. **Testing:** Are cases covered for `0`, `false`, `""`, all sources missing, primary success, non-recoverable errors, and mid-flight cancellation?

Error recovery in functional programming is **a contracted choice**, not simply catching every exception and returning an arbitrary value. `Option` models **absence**, `Result` preserves **error information**, `getOrElse` applies defaults, `orElse` selects alternative branches, and `mapError` classifies errors without hiding them. When these decisions are expressed with pure functions, clear data types, and testable priority policies, systems become easier to reason about—while I/O, retries, and cancellation must still be managed at real execution boundaries.
