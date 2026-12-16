# Designing Structured Error Types That Preserve Business Information

In *functional programming*, an error **does not have to be an exception that interrupts execution flow**. For predictable failures—invalid data, insufficient inventory, non-existent resources, operations rejected due to business state—we can represent them as **typed values**. This design lets callers know *why* a computation failed, select an appropriate handling path, and avoid losing information when composing functions.

This lesson belongs to the **Errors and Missing Values** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is on **designing structured error types and preserving business meaning**. Concepts of pure functions, immutable data, composition, Functor/Monad, and side effects will be applied to build an order-checking flow that is readable, testable, and extensible.

After this lesson, learners can:

- Distinguish **expected business errors**, **infrastructure errors**, **absent values**, and **programming bugs**.
- Design **discriminated unions** to encode error kinds together with required data.
- Use `Result<T, E>` to chain computations without hiding error causes; distinguish `map`, `flatMap`, `mapError`, and error accumulation with Validation.
- Preserve **stable error codes, contextual data fields, root causes, and actionability** when mapping errors across domain, application, adapter, and HTTP/UI layers.
- Test success/failure cases, handle all error variants exhaustively, and consider information security when displaying or logging.

## 1. Why is a single error message string insufficient?

An ordering application can fail for many reasons:

```text
"Invalid data"
"Insufficient stock"
"Inventory service unresponsive"
"Price has changed"
```

If every function only returns a `string`, callers must **guess the error from text content**:

```ts
function decideByMessage(message: string): string {
  if (message.includes("Insufficient stock")) {
    return "SHOW_STOCK_WARNING";
  }
  return "SHOW_GENERIC_ERROR";
}
```

This approach breaks easily when changing languages, rewording sentences, or when two errors contain similar phrasing. Moreover, a text string does not compel the error producer to provide details such as SKU, requested quantity, remaining stock, or the failing service.

Instead, model errors as **structured data**:

```ts
type OutOfStockError = Readonly<{
  kind: "out_of_stock";
  sku: string;
  requested: number;
  available: number;
}>;

const error: OutOfStockError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 6,
  available: 2
};
```

The `out_of_stock` code identifies the **error kind**; the remaining fields preserve the **business facts needed** to respond, record, or suggest alternatives.

| Representation | What does the caller know? | Strengths / weaknesses |
| --- | --- | --- |
| `false` | A failure occurred | No idea why, where, or how to handle |
| `null`/`undefined` | No value | Fits "absent", but cannot express multiple error kinds |
| An arbitrary string | A description | Hard to process automatically; brittle to language and wording |
| Generic `Error` | Runtime message/stack | Does not enforce variant-specific business fields or discrimination |
| **Tagged error type** | Stable code and per-variant data | Easy to type-check, branch on, test, and translate across interfaces |

**Note:** JavaScript's `Error` remains useful for **abnormal errors, stack traces, and technical causes**. The goal is not to erase all exceptions, but to turn failures **within the business contract** into explicit data.

## 2. Classify accurately before choosing a type

Good error design begins with the question: **What is the nature of this failure and who can handle it?**

### 2.1. Normal absent values

For example, a user has not entered a nickname, a record has an optional description field, or a query need not yield a match. If **absence is not an error**, `Option<T>` or an optional type can be suitable:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

type Profile = Readonly<{
  displayName: Option<string>;
}>;
```

`None` states "no value"; it does not imply "invalid data" or "broken service".

### 2.2. Expected business errors

For example, order quantity exceeds stock, a discount code has expired, or order status disallows cancellation. Users or the application can typically **choose a specific recovery action**.

This is a prime candidate for `Result<T, DomainError>`.

### 2.3. Infrastructure or integration errors

For example, timeout calling inventory, lost connection, unavailable backing service, or partner data violating contract. These usually require **logging, conditional retry, or a temporarily unavailable response**. Network errors must not be mislabeled as "product does not exist".

### 2.4. Programming bugs / broken internal invariants

For example, operating unexpectedly on `undefined`, a violated invariant assumption, or an unreachable code branch being triggered. Do not convert every programming bug into `Err("INVALID_INPUT")`, as doing so obscures the root bug that needs fixing.

| Situation kind | Example | Preferred form (depends on contract) |
| --- | --- | --- |
| Valid absence | No avatar set yet | `Option<Image>` |
| Data validation error | Quantity must be positive | `Result<Quantity, ValidationError>` |
| Business rejection | Insufficient stock | `Result<Order, OutOfStockError>` |
| Expected integration error | Inventory unresponsive | `Result<Inventory, InventoryServiceError>` |
| Unexpected programming bug | Property access on `undefined` | Exception / fail-fast + monitoring, not disguised as business error |

**There is no single rule** for all systems. For example, "not found" can be `Option`, `Result<_, NotFound>`, or an HTTP 404 result depending on **context** and caller requirements.

## 3. Using `Result<T, E>` as the output contract

`Result` lets us state **two possibilities** clearly:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Value constructors:

```ts
const ok = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const err = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});
```

We can define typed errors:

```ts
type QuantityError =
  | Readonly<{ kind: "not_integer"; raw: string }>
  | Readonly<{
      kind: "out_of_range";
      min: number;
      max: number;
      received: number;
    }>;

function parseQuantity(
  raw: string
): Result<number, QuantityError> {
  const text = raw.trim();

  if (!/^[0-9]+$/.test(text)) {
    return err<number, QuantityError>({
      kind: "not_integer",
      raw: text
    });
  }

  const quantity = Number(text);

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return err<number, QuantityError>({
      kind: "out_of_range",
      min: 1,
      max: 100,
      received: quantity
    });
  }

  return ok<number, QuantityError>(quantity);
}
```

Results:

```ts
parseQuantity("4");
// { ok: true, value: 4 }

parseQuantity("abc");
// { ok: false, error: { kind: "not_integer", raw: "abc" } }

parseQuantity("250");
// { ok: false, error: {
//   kind: "out_of_range", min: 1, max: 100, received: 250
// } }
```

Here the error has **two distinct variants**, each carrying case-specific data. Callers do not need to parse human-readable message strings.

**Security:** the `raw` field in the example works well for explaining simple quantity inputs; **never store verbatim by default** authentication tokens, passwords, payment details, or sensitive personal data in errors or logs. When identifying offending input is necessary, consider minimal data, reference IDs, or redacted values.

### Why is `Readonly` present in the type?

`Readonly<{...}>` helps prevent **reassigning properties at the TypeScript check level**. In FP thinking, an error is **a value recording an event**, not mutable state to be altered arbitrarily from multiple places:

```ts
const result = parseQuantity("250");

if (!result.ok) {
  // result.error.kind = "not_integer";
  // TypeScript error: cannot assign to readonly property.
}
```

However, `Readonly` **does not freeze objects at runtime** and **is not deep immutable by default**. For error detail arrays or nested objects, establish appropriate immutability policies.

## 4. Designing an *error taxonomy* around information to preserve

A well-structured error should clearly answer key business questions:

1. **What kind of failure is it?** A stable code/variant, independent of display language.
2. **Where is the scope of impact?** Input field, entity, product SKU, processing step.
3. **What information helps the caller decide?** Limits, available count, current state, condition to fix.
4. **Who is responsible for handling it?** User fixes input, application redirects flow, system retries, or ops investigates.
5. **What information must not be exposed publicly?** Access secrets, infrastructure details, stack traces, sensitive data.

Example domain error set for ordering:

```ts
type ValidationIssue =
  | Readonly<{
      field: "sku";
      code: "REQUIRED";
    }>
  | Readonly<{
      field: "quantity";
      code: "INVALID_POSITIVE_INTEGER";
    }>
  | Readonly<{
      field: "quantity";
      code: "MAX_EXCEEDED";
      max: number;
    }>;

type DomainError =
  | Readonly<{
      kind: "validation";
      issues: readonly ValidationIssue[];
    }>
  | Readonly<{
      kind: "out_of_stock";
      sku: string;
      requested: number;
      available: number;
    }>
  | Readonly<{
      kind: "price_changed";
      sku: string;
      expectedCents: number;
      actualCents: number;
    }>;
```

Infrastructure errors are modeled separately:

```ts
type InfrastructureError =
  | Readonly<{
      kind: "inventory_timeout";
      service: "inventory";
      operation: "read_stock";
    }>
  | Readonly<{
      kind: "inventory_unavailable";
      service: "inventory";
      operation: "read_stock";
    }>;

type AppError = DomainError | InfrastructureError;
```

**Why use a union instead of one object with many optional fields?** The style below easily permits nonsensical states:

```ts
type WeakError = {
  kind: string;
  sku?: string;
  requested?: number;
  available?: number;
  message?: string;
};
```

It allows `kind: "out_of_stock"` **without `requested` or `available`**. Conversely, a tagged union requires each variant to carry its exact essential fields, eliminating many design bugs at compile time.

### Do not turn every tiny case into a hard-to-use separate type

If error codes are too coarse, data is lost; if overly granular, callers must know hundreds of variants and constantly update code. A good rule is to create **separate variants only when handling or information contracts differ significantly**.

For instance, multiple field issues can be grouped under `validation` with an `issues` array, while `out_of_stock` and `price_changed` should have separate variants because they lead to **different business actions**.

## 5. End-to-end case study: validating an order

We build an order-processing core using immutable data and pure functions. Suppose the UI submits `sku` and `quantity` as strings.

```ts
type RawOrder = Readonly<{
  sku: string;
  quantity: string;
}>;

type OrderDraft = Readonly<{
  sku: string;
  quantity: number;
}>;

type ValidationError = Extract<
  DomainError,
  { kind: "validation" }
>;
```

The validation function can **collect independent errors**:

```ts
function validateOrder(
  input: RawOrder
): Result<OrderDraft, ValidationError> {
  const sku = input.sku.trim();
  const rawQuantity = input.quantity.trim();
  const issues: ValidationIssue[] = [];

  if (sku.length === 0) {
    issues.push({ field: "sku", code: "REQUIRED" });
  }

  const syntacticallyValid = /^[0-9]+$/.test(rawQuantity);
  const quantity = syntacticallyValid
    ? Number(rawQuantity)
    : NaN;

  if (!syntacticallyValid || !Number.isSafeInteger(quantity) || quantity < 1) {
    issues.push({
      field: "quantity",
      code: "INVALID_POSITIVE_INTEGER"
    });
  } else if (quantity > 100) {
    issues.push({
      field: "quantity",
      code: "MAX_EXCEEDED",
      max: 100
    });
  }

  if (issues.length > 0) {
    return err<OrderDraft, ValidationError>({
      kind: "validation",
      issues
    });
  }

  return ok<OrderDraft, ValidationError>({
    sku,
    quantity
  });
}
```

Examples:

```ts
validateOrder({ sku: "PEN-01", quantity: "3" });
// Ok({ sku: "PEN-01", quantity: 3 })

validateOrder({ sku: " ", quantity: "0" });
// Err({ kind: "validation", issues: [
//   { field: "sku", code: "REQUIRED" },
//   { field: "quantity", code: "INVALID_POSITIVE_INTEGER" }
// ] })

validateOrder({ sku: "PEN-01", quantity: "101" });
// Err({ kind: "validation", issues: [
//   { field: "quantity", code: "MAX_EXCEEDED", max: 100 }
// ] })
```

**Key point:** errors are returned **alongside structured data** that the UI can use to highlight each field. The function does not merge everything into a single `"You entered invalid input"` sentence.

`validateOrder` is a pure function over well-typed input and the JavaScript operations used. It makes no DB/API calls, does not mutate `input`, and writes no logs. Data from JSON or external sources must be **structurally validated first** before passing into a function expecting `RawOrder`; TypeScript does not automatically validate JSON at runtime.

## 6. Preserving business data during stock checks

Suppose an inventory gateway supplies fetched information:

```ts
type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
}>;

type AcceptedOrder = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type StockError = Extract<
  DomainError,
  { kind: "out_of_stock" }
>;
```

Separate the business step into a pure function:

```ts
function checkStock(
  draft: OrderDraft,
  stock: StockSnapshot
): Result<AcceptedOrder, StockError> {
  if (draft.quantity > stock.available) {
    return err<AcceptedOrder, StockError>({
      kind: "out_of_stock",
      sku: draft.sku,
      requested: draft.quantity,
      available: stock.available
    });
  }

  return ok<AcceptedOrder, StockError>({
    sku: draft.sku,
    quantity: draft.quantity,
    totalCents: draft.quantity * stock.unitPriceCents
  });
}
```

Error output:

```ts
checkStock(
  { sku: "PEN-01", quantity: 6 },
  { sku: "PEN-01", available: 2, unitPriceCents: 3000 }
);

// Err({
//   kind: "out_of_stock",
//   sku: "PEN-01",
//   requested: 6,
//   available: 2
// })
```

The `requested` and `available` fields allow the UI to display "You ordered 6, only 2 remain" or suggest reducing the quantity. If it only returned `Err("Insufficient stock")`, the caller would have to **query inventory again** for remaining stock or guess how to recover.

**Assumptions to state explicitly:** this example assumes `StockSnapshot` has been validated and matches `draft.sku`. Production systems also need to ensure snapshot consistency, integer currency in minor units, and protection against stock changing between check time and order write time. An `Ok` from `checkStock` **does not itself reserve inventory or perform a transaction**.

### Do not treat operational data as business data without validation

In practice, `stock.available` could be negative due to an integration bug, or `unitPriceCents` could be `NaN`. That is **invalid infrastructure data**, which should not be blindly classified as "customer ordered too much".

Before running `checkStock`, the adapter or application boundary should validate:

```ts
function isStockSnapshot(value: unknown): value is StockSnapshot {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;

  return typeof record.sku === "string" &&
    typeof record.available === "number" &&
    Number.isSafeInteger(record.available) &&
    record.available >= 0 &&
    typeof record.unitPriceCents === "number" &&
    Number.isSafeInteger(record.unitPriceCents) &&
    record.unitPriceCents >= 0;
}
```

This is a **partial** structural check example. If there are rules for non-zero prices, price caps, SKU formatting, currency units, or matching `stock.sku === draft.sku`, add them to the contract. The error type when a snapshot fails these conditions should indicate **bad integration data** or be handled at an appropriate technical boundary, not silently produce `out_of_stock`.

## 7. Distinguishing `map`, `flatMap`, and `mapError` on `Result`

A good pipeline does not lose existing errors when chaining computations.

### `map`: transform success value

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? ok<B, E>(transform(result.value))
    : err<B, E>(result.error);
}
```

If already `Err(e)`, `map` preserves **the same error `e`**; the callback does not run. If `Ok(a)`, the callback receives `a` and returns a new value.

### `flatMap`: chain a step that can fail

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? next(result.value)
    : err<B, E>(result.error);
}
```

`flatMap` works with a callback `A → Result<B,E>` and **does not create** `Result<Result<B,E>,E>`. Errors from earlier and later steps flow through the same type `E`.

### `mapError`: intentionally transform the error type

```ts
function mapError<A, E1, E2>(
  result: Result<A, E1>,
  convert: (error: E1) => E2
): Result<A, E2> {
  return result.ok
    ? ok<A, E2>(result.value)
    : err<A, E2>(convert(result.error));
}
```

This operation **does not modify success data**; it only replaces the **error representation** using the converter function.

Example converting a quantity error into an application validation error:

```ts
function toValidationError(
  issue: QuantityError
): ValidationError {
  if (issue.kind === "not_integer") {
    return {
      kind: "validation",
      issues: [{ field: "quantity", code: "INVALID_POSITIVE_INTEGER" }]
    };
  }

  if (issue.received < issue.min) {
    return {
      kind: "validation",
      issues: [{ field: "quantity", code: "INVALID_POSITIVE_INTEGER" }]
    };
  }

  return {
    kind: "validation",
    issues: [{
      field: "quantity",
      code: "MAX_EXCEEDED",
      max: issue.max
    }]
  };
}

const normalized = mapError(
  parseQuantity("250"),
  toValidationError
);
```

**Trade-off:** the error conversion above drops the `raw` field from the old error. This is an **intentional choice** because raw input does not need to be exposed in this error contract. If that information is valuable for investigation, keep it in an **internal diagnostic event** with proper security controls rather than cramming all technical fields into public errors.

### When the next step has a different error type

`flatMapResult` above requires both steps to share `E`. In TypeScript, when two functions return **two different error types**, we can normalize each error into `AppError` before chaining, or define a `flatMap` variant returning the union `E1 | E2`. Both approaches must **preserve identifiability** of each case.

```ts
function flatMapUnion<A, B, E1, E2>(
  source: Result<A, E1>,
  next: (value: A) => Result<B, E2>
): Result<B, E1 | E2> {
  if (!source.ok) {
    return err<B, E1 | E2>(source.error);
  }
  return next(source.value);
}
```

With independent error codes, the union is preserved until a layer needs to pick a policy. Collapsing everything into `"FAILED"` at the first step destroys higher-level business handling capability.

## 8. Accumulating multiple independent errors vs. stopping on dependencies

There are two distinct situations:

- **Independent checks:** SKU and quantity can both be checked immediately, so the user wants to know **all errors at once**.
- **Dependent checks:** stock can only be queried after `sku` and `quantity` are known to be valid; here we should **chain sequentially**.

Diagram:

```mermaid
flowchart TD
    A["RawOrder"] --> B["Check SKU"]
    A --> C["Check quantity"]
    B --> D["Collect Validation issues"]
    C --> D
    D --> E{"Valid?"}
    E -->|No| F["Err(validation issues)"]
    E -->|Yes| G["OrderDraft"]
    G --> H["Read stock snapshot"]
    H --> I["Check stock and price"]
    I --> J["Ok or DomainError"]
```

`validateOrder` used an `issues` array to collect errors. Conceptually, this characterizes **Applicative Validation**: combining independent steps and **accumulating** error information via a consistent combining operation.

Conversely, fail-fast `Result` with `flatMap` **skips dependent subsequent steps** immediately upon receiving `Err`. The two approaches do not conflict: an application can **accumulate errors during input validation**, then use **`flatMap`** to orchestrate steps needing earlier results.

**Do not equate "returning the first error" with "only running the first step":** in JavaScript, when passing precomputed results into `map2`, argument expressions have already been evaluated before entering `map2`. To prevent executing an expensive or I/O-bound computation after an error, use callbacks/thunks or orchestration that truly short-circuits execution.

## 9. Preserving root causes across system layers

An application typically has multiple layers:

```text
Domain:      out_of_stock, price_changed, validation
Application: orchestrate computations, decide handling direction
Adapter:     timeout, connection_lost, bad_remote_response
Transport:   HTTP status, response body, UI notification
```

When converting an error, the goal is not **copying every piece of data**, but **keeping the information needed for the next decision**.

### Preserving business fields when lifting errors

Example creating an application error from a domain error via a wrapper that keeps `domainError`:

```ts
type ApplicationFailure =
  | Readonly<{
      kind: "domain_failure";
      domainError: DomainError;
    }>
  | Readonly<{
      kind: "dependency_failure";
      dependency: "inventory";
      operation: "read_stock";
      causeCode: "TIMEOUT" | "UNAVAILABLE" | "BAD_RESPONSE";
    }>;

const liftDomainError = (
  error: DomainError
): ApplicationFailure => ({
  kind: "domain_failure",
  domainError: error
});
```

`domainError` is preserved so the application layer still knows `out_of_stock` vs. `price_changed`, rather than turning every case into `"BUSINESS_ERROR"`.

### Preserving technical causes without leaking details

Suppose the adapter detects a failure calling the inventory service:

```ts
type InventoryFailure = Readonly<{
  kind: "inventory_timeout";
  operation: "read_stock";
}>;

const toApplicationFailure = (
  error: InventoryFailure
): ApplicationFailure => ({
  kind: "dependency_failure",
  dependency: "inventory",
  operation: error.operation,
  causeCode: "TIMEOUT"
});
```

Technical details such as stack traces, internal hostnames, connection strings, or request bodies **do not belong in `ApplicationFailure` returned to clients**. Depending on the system, investigative details can be written to an internal telemetry channel with proper access controls and retention policies.

A structure like the following helps separate **user explanations** from **operational diagnostics**:

```text
DomainError / ApplicationFailure
      |
      +--> Public error response: code + safe details
      |
      +--> Internal diagnostic event: traceId + cause + technical metadata
```

When logging, **`traceId`/`correlationId`** links the response to the internal event. Generate/manage this ID at the request boundary or via tracing infrastructure; **do not use that ID as a substitute for all business facts**.

### Should a `cause` chain be error data?

For JavaScript exceptions, `Error` can carry `cause`. This is useful in adapters:

```ts
async function readExternalData(): Promise<string> {
  try {
    return await Promise.reject(new Error("network unavailable"));
  } catch (cause: unknown) {
    // Preserve cause so the technical layer can investigate.
    throw new Error("Failed to read external data", { cause });
  }
}
```

This example illustrates **exceptions and technical causes**, not a pure function and not a `Result`-style domain API. When converting to `Result`, catch errors at the **I/O boundary**, assign an appropriate technical code, and record the cause for monitoring. Never turn an arbitrary exception into `"NOT_FOUND"`.

**Not every `Error` is safe to serialize:** messages and stacks may contain sensitive data; do not send them verbatim to clients.

## 10. Exception boundary: from `unknown` to typed errors

Functions calling the network or reading files can throw or return a rejected Promise. A safe principle is to **catch at the responsible boundary**, determine what can be asserted, and convert to an application error type.

Example adapter interface receiving an injected inventory reader:

```ts
type Inventory = StockSnapshot;

type InventoryReadError =
  | Readonly<{ kind: "inventory_unavailable" }>
  | Readonly<{ kind: "inventory_bad_response" }>;

async function loadInventory(
  sku: string,
  fetchRaw: (sku: string) => Promise<unknown>
): Promise<Result<Inventory, InventoryReadError>> {
  let raw: unknown;

  try {
    raw = await fetchRaw(sku);
  } catch (_cause: unknown) {
    // Do not assert every exception is a timeout without a signal.
    return err<Inventory, InventoryReadError>({
      kind: "inventory_unavailable"
    });
  }

  if (!isStockSnapshot(raw)) {
    return err<Inventory, InventoryReadError>({
      kind: "inventory_bad_response"
    });
  }

  if (raw.sku !== sku) {
    return err<Inventory, InventoryReadError>({
      kind: "inventory_bad_response"
    });
  }

  return ok<Inventory, InventoryReadError>(raw);
}
```

Here:

- `fetchRaw` is injected, making the adapter easy to test with stubs.
- External output is treated as `unknown` until validated.
- Exceptions without reliable error-type signals are converted to **`inventory_unavailable`**, rather than guessed as `timeout` or `not_found`.
- Malformed data or mismatched SKUs are reported separately as **`inventory_bad_response`**.
- Internal logging and preserving `cause` can be handled by a wrapper/telemetry layer elsewhere.

**Limitations:** the example does not yet distinguish timeouts from other forms of unavailability via client-specific error codes, does not implement retry/cancellation, and does not verify every price/stock rule. In real implementations, identify reliable signals for classification, enforce time limits, and define payload acceptance policies.

**Important:** `Promise<Result<...>>` does not guarantee the function always completes. If a Promise hangs or an error occurs before/outside the `try`, no result may be received. The return type describes how **modeled cases are represented**, not a general proof of totality.

## 11. Exhaustive error branching with `never`

A major advantage of discriminated unions is that the compiler can help verify whether **all variants have been handled**.

```ts
function assertNever(value: never): never {
  throw new Error(`Unexpected variant: ${String(value)}`);
}
```

With `DomainError`, we can produce the **action code** needed by the UI:

```ts
type RecoveryAction =
  | "FIX_INPUT"
  | "REDUCE_QUANTITY"
  | "CONFIRM_NEW_PRICE";

function chooseRecovery(error: DomainError): RecoveryAction {
  switch (error.kind) {
    case "validation":
      return "FIX_INPUT";

    case "out_of_stock":
      return "REDUCE_QUANTITY";

    case "price_changed":
      return "CONFIRM_NEW_PRICE";

    default:
      return assertNever(error);
  }
}
```

If a `coupon_expired` variant is later added to `DomainError`, TypeScript can flag an error at `assertNever(error)` until code adds handling policy for the new variant.

### Exhaustiveness does not replace runtime checks

If error data is parsed from external JSON, someone might send:

```json
{ "kind": "an_unknown_error" }
```

TypeScript **does not check JSON at runtime**. Ensuring runtime inputs match the union still requires **schema validation** at the boundary. `assertNever` protects **static type exhaustiveness** provided data actually conforms to that type; it does not make external data trustworthy.

**Do not use `default: return "UNKNOWN"` too early** if you want the compiler to remind you when the error system gains a new variant. Even so, at a public interface, a safe fallback for unrecognized error codes from external systems may still be a compatibility requirement; distinguish **internal exhaustiveness** from **tolerance for incompatible API data**.

## 12. Stable error codes, friendly messages, and internationalization

**Error codes serve logic; wording serves humans.** Do not hardcode Vietnamese sentences into the business core if the application supports multiple languages.

Error example:

```ts
const outOfStock: DomainError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 6,
  available: 2
};
```

A formatter for a Vietnamese UI:

```ts
function formatDomainErrorVi(error: DomainError): string {
  switch (error.kind) {
    case "validation":
      return `There are ${error.issues.length} fields to check`;

    case "out_of_stock":
      return `Product ${error.sku} only has ${error.available} left, ` +
        `not enough for requested ${error.requested}.`;

    case "price_changed":
      return `Price of ${error.sku} has changed. ` +
        "Please reconfirm the price.";

    default:
      return assertNever(error);
  }
}
```

A renderer for another language can produce its own phrasing **without changing `kind` codes or business rules**.

Components to distinguish:

| Component | Example | Role |
| --- | --- | --- |
| Stable error code | `out_of_stock` | Programmatic handling branch |
| Business info | `sku`, `requested`, `available` | Supports suggesting actions |
| Display message | "Only 2 items left" | User language/context |
| Internal diagnostic context | trace ID, operation name, cause | Supports operations |
| HTTP status | 409, 422, 503 per API contract | Status transport at network boundary |

**Do not use HTTP status as the sole business error code.** Multiple domain error kinds may share HTTP 409 or 422 yet require different actions. Conversely, a domain error code can be represented differently if the API uses GraphQL, RPC, or another response mechanism.

### Sensitive information considerations

For example, `sku` and `available` should only be shown if the business permits users to know stock levels. Some systems treat inventory counts or discount pricing as restricted data; in that case, **public responses** should include only permitted fields, while internal domain errors can retain richer details.

Preserving information **across internal layers** does not mean **broadcasting all information to every client**.

## 13. Translating domain errors to API responses without losing business actions

An HTTP boundary can map selected domain errors into responses with clear codes:

```ts
type ApiErrorBody = Readonly<{
  code: string;
  message: string;
  details?: readonly ValidationIssue[] |
    Readonly<{ requested: number; available: number }>;
}>;

type ApiFailure = Readonly<{
  status: number;
  body: ApiErrorBody;
}>;
```

An adapter:

```ts
function toApiFailure(error: DomainError): ApiFailure {
  switch (error.kind) {
    case "validation":
      return {
        status: 422,
        body: {
          code: "ORDER_VALIDATION_FAILED",
          message: "Order data is invalid",
          details: error.issues
        }
      };

    case "out_of_stock":
      return {
        status: 409,
        body: {
          code: "ORDER_OUT_OF_STOCK",
          message: "Insufficient stock available",
          details: {
            requested: error.requested,
            available: error.available
          }
        }
      };

    case "price_changed":
      return {
        status: 409,
        body: {
          code: "ORDER_PRICE_CHANGED",
          message: "Product price has changed"
        }
      };

    default:
      return assertNever(error);
  }
}
```

Depending on the contract, `traceId`, `retryAfter`, or `action` can be added **when meaningful and safe**. Using 409 for state conflicts and 422 for invalid content is only an **illustrative API design choice**, not a mandatory rule for all systems.

**Intentional omission:** the `out_of_stock` response omits the raw `sku` or other internal stock values; the `price_changed` response omits price details if the contract requires the user to reload the quote. The domain error still retains the data needed for backend processing.

## 14. Side effects, logging, and duplication risks

In FP, creating and transforming errors are usually **pure functions**:

```ts
const makeOutOfStock = (
  sku: string,
  requested: number,
  available: number
): StockError => ({
  kind: "out_of_stock",
  sku,
  requested,
  available
});
```

This function only constructs an error value; it does not write logs or send notifications. By contrast, the following actions have side effects:

- Sending an HTTP response.
- Writing an event to logs/tracing.
- Automatically retrying a request.
- Updating an order in the database.
- Sending an email or user notification.

Keep boundaries clear:

```text
Pure checks
     ↓
Result<Order, DomainError>
     ↓
Application selects policy
     ├─→ Public response
     └─→ Internal telemetry (if appropriate)
```

An anti-pattern is **every layer logging as if the error just happened**, causing a single inventory error to be logged three or four times with different messages. This not only creates operational noise but can also expose sensitive data across multiple channels.

A practical policy is to record **one traceable technical event at an appropriate boundary** and/or use distributed tracing to link steps instead of copying the entire stack into every domain error. The exact logging volume depends on architecture and system observability standards.

### Retry is a policy, not an intrinsic property of an error

An `inventory_unavailable` error can be retried if the operation is **idempotent**, within a time budget, and poses no dangerous side effects. However, an `out_of_stock` error should generally not be auto-retried indefinitely: the user must change the quantity or wait for inventory to change.

A `retryable: true` flag on an error type does not by itself make retrying **safe**. One must assess **idempotency, retry limits, backoff, timeout, cancellation support, and overhead costs**.

## 15. What information to keep and what to strip?

A useful rule: **keep enough for the recipient to make the right decision; strip whatever is outside the contract or unsafe**.

| Error data | Keep in domain/application? | Return publicly? |
| --- | --- | --- |
| Stable `kind` | Yes | Usually yes via API code |
| Valid/invalid field names | Yes | Yes if belonging to user form |
| Quantity limits or requested amount | Yes | Yes if permitted to display |
| Product SKU | Yes when routing/handling needs it | Depends on access rights |
| Dependency error code | Yes in technical layer | Can translate to generic public code |
| Stack trace | In controlled diagnostic channel | Usually no |
| API keys, passwords, tokens | Avoid collecting in errors/logs | No |
| `traceId` | Yes to correlate logs/spans | Can return benign ID per policy |
| Raw request body | Collect only when truly needed, scrubbed | Not by default |

**Data minimization principle:** an error type is not a place to store a full copy of the request object. The more data sits inside an error object, the more places can accidentally serialize, log, cache, or send it outward.

To avoid losing semantics, instead of keeping a free-form message string, keep **code + structured data**. To reduce leakage risk, do not stuff all technical details into the domain variant itself.

## 16. Evolution lifecycle of error types and compatibility

Error types evolve over time. If a public API supplies error codes to mobile apps or partners, renaming or deleting an error code can break clients.

Design rules:

1. **Stable error codes**: do not arbitrarily rename `ORDER_OUT_OF_STOCK` just because display copy changed.
2. **Clear contract ownership**: clarify which codes are publicly committed and which are internal details.
3. **Version when needed**: if field meanings or response shapes change incompatibly, consider API versioning or a deprecation period.
4. **Safe unknown-code handling on clients**: clients need a fallback such as "Unable to complete operation" for unrecognized codes.
5. **Internal exhaustiveness**: in TypeScript, use discriminated unions and `never` so the compiler flags missing branches when adding new variants.
6. **Contract testing**: verify codes, required fields, and boundaries of data allowed to be emitted.

Balance two demands: **internal types as precise as possible**, and **public contracts with a compatibility strategy**. Do not turn every error into `{ code: string; details: any }` just for extensibility, which strips type checking from all data.

## 17. Testing behavior and information preservation

Testing structured errors does not stop at checking `ok === false`; it must also verify **the right variant and business data**.

### Testing the validation function

```ts
const invalid = validateOrder({
  sku: "",
  quantity: "0"
});

if (invalid.ok) {
  throw new Error("Expected validation failure");
}

if (invalid.error.kind !== "validation") {
  throw new Error("Wrong error kind");
}

const codes = invalid.error.issues.map(
  issue => `${issue.field}:${issue.code}`
);

if (
  !codes.includes("sku:REQUIRED") ||
  !codes.includes("quantity:INVALID_POSITIVE_INTEGER")
) {
  throw new Error("Missing expected validation details");
}
```

### Testing stock error and preserved information

```ts
const stockCheck = checkStock(
  { sku: "PEN-01", quantity: 6 },
  { sku: "PEN-01", available: 2, unitPriceCents: 3000 }
);

if (stockCheck.ok || stockCheck.error.kind !== "out_of_stock") {
  throw new Error("Expected out_of_stock");
}

if (
  stockCheck.error.requested !== 6 ||
  stockCheck.error.available !== 2
) {
  throw new Error("Lost stock information");
}
```

### Testing response mapping

```ts
const api = toApiFailure(stockCheck.error);

if (api.status !== 409 ||
    api.body.code !== "ORDER_OUT_OF_STOCK") {
  throw new Error("Wrong API mapping");
}
```

These examples are sample-value tests. Real systems also need:

- Quantity boundaries (`0`, `1`, `100`, `101`), empty strings, whitespace, very large numbers, and `NaN` from external data.
- When multiple issues exist, checking **all errors** and stable ordering if the UI relies on it.
- When `Result` is `Err`, verifying callbacks in subsequent steps are not invoked.
- When receiving infrastructure errors, ensuring they are not accidentally turned into business errors.
- Checking that public responses **do not contain** stack traces, tokens, or out-of-policy data.
- Schema/contract tests and handling of unrecognized error codes.

**Avoid comparing objects with `===`** when structural value equality is required. Newly created errors can be two different object references carrying identical content.

## 18. Common misconceptions

| Statement | Evaluation |
| --- | --- |
| "Errors are exceptional cases so all must be thrown with `throw`." | **False.** Many expected business failures fit returning as `Result`. |
| "`Option` is always better than `Result`." | **False.** `Option` expresses absence, whereas `Result` retains the error reason. |
| "A `message` string is enough for all callers." | **False in many systems.** Handling logic typically needs stable codes and per-variant data. |
| "Having a `kind` field means the error is well-structured." | **Not enough.** Typed variants, required fields, and clear conversion rules are also needed. |
| "`mapError` must preserve every original field." | **Not always.** Preserve necessary meaning while respecting security and the receiving layer's contract. |
| "Every network exception is a `timeout`." | **False.** Reliable signals are needed to classify, or use an unspecified infrastructure error group. |
| "Returning `Result` guarantees no runtime errors can occur." | **False.** Runtime still has exceptions, non-termination, and unmodeled I/O. |
| "`Readonly` freezes objects at runtime." | **False.** It is primarily a static TypeScript type constraint. |
| "`flatMap` and `map` always produce the same result." | **False.** `flatMap` chains context-returning steps, avoiding nested `Result` layers. |
| "Having types means external JSON is always valid." | **False.** Runtime validation is required before trusting external data. |
| "Multiple independent `Result`s automatically collect all errors." | **False.** Fail-fast `Result` differs from error-accumulating Validation. |
| "Whatever a domain error contains should be returned verbatim to clients." | **False.** Data must be scoped by access permissions and security policies. |

## 19. Self-check exercises and solutions

### Exercise 1. Choose `Option` or `Result`

A profile may **not have a display name yet**; an order may be **rejected due to insufficient stock**. Which structure should each case use?

**Suggested answer:** Optional display name can use `Option<string>`. Rejection due to stock should use `Result<Order, OutOfStockError>` or a variant in `DomainError` to retain `sku`, `requested`, and `available`.

### Exercise 2. Classify errors

Classify three situations: (a) user enters `quantity = "abc"`; (b) inventory service loses connection; (c) accessing a property on an `undefined` variable due to a programming bug.

**Answer:** (a) expected validation error, (b) infrastructure/integration error, (c) programming bug or broken invariant. Do not lump all three into `Err("BAD_INPUT")`.

### Exercise 3. Why is `message` not a stable error code?

If the application switches from Vietnamese to English, what happens if the client checks `message.includes("Không đủ hàng")`?

**Answer:** The handling branch may fail because the display sentence changes language. Instead, use a code like `ORDER_OUT_OF_STOCK`, and use `message` for display.

### Exercise 4. Preserving business information

Given:

```ts
const failure: DomainError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 8,
  available: 3
};
```

When converting to an API response, what minimum information must be kept so the UI can help the user lower the quantity?

**Answer:** A stable error code representing insufficient stock, along with `requested` and `available` **if the user is allowed to see them**. `sku` may be needed if a response covers multiple line items, though exposing it depends on contracts and permissions.

### Exercise 5. Adding a new error and handling all branches

If we add:

```ts
type CouponExpired = Readonly<{
  kind: "coupon_expired";
  couponCode: string;
}>;
```

to `DomainError`, why is `chooseRecovery` with `assertNever` helpful?

**Answer:** The compiler will detect that the `switch` does not handle the new variant, enforcing a recovery action decision instead of letting the error silently fall into an ambiguous generic branch.

### Exercise 6. Should `mapError` turn `out_of_stock` into `"FAILED"`?

**Suggested answer:** Only when the receiving layer **truly needs no distinction** or is not allowed to know details. If the application still needs to show remaining stock, suggest an alternative product, or map to API status 409, flattening early to `"FAILED"` loses critical information.

### Exercise 7. When is error accumulation needed?

A form has independent `sku` and `quantity` fields; the user enters both wrongly. Which combinator style should be used to display all errors at once?

**Answer:** Use error-accumulating Validation (an Applicative with an error-list combiner), or a pure function collecting a list of `ValidationIssue` like `validateOrder`. Once input is valid, use `Result`/`flatMap` for subsequent data-dependent steps.

### Exercise 8. Retrying infrastructure errors

An order-creation request times out. Can we conclude no order was created and immediately retry?

**Answer:** No. A timeout does not prove the operation was not applied on the server. One must consider idempotency keys, transaction status, result-polling mechanisms, retry policies, and duplicate-order risks before retrying.

## 20. Checklist for designing structured error types

Before finalizing an error contract, ask:

1. **Is it truly an error?** If it is just normal missing data, is `Option` enough?
2. **Who handles it?** User fixes a field, application switches flow, system retries, or ops investigates?
3. **Are codes stable?** Does logic rely on `kind/code` rather than multilingual message text?
4. **What information is required?** Does each variant carry sufficient fields for business handling?
5. **Is there excess or sensitive information?** Are raw requests, tokens, stacks, or internal data leaking into public errors?
6. **Are layers separated?** Are boundaries between domain, application, integration, and transport clear?
7. **Does error conversion lose meaning?** Does `mapError` preserve necessary branches, codes, context, and permitted data?
8. **Are all cases handled?** Are discriminated unions and `never` used in appropriate internal code?
9. **What about ordering and independence?** Is error-accumulating Validation needed, or `flatMap` stopping on dependent steps?
10. **Is runtime checked?** Have `unknown`, JSON, and external service responses been validated?
11. **What happens on exceptions?** Are there classification policies, telemetry, timeouts, and no bug masking?
12. **Has the contract been tested?** Are variants, required fields, API mappings, and non-leakage tested?

**Conclusion:** Designing structured error types brings **expected failures** into the program's data model. `Result`, discriminated unions, and `map`/`flatMap`/`mapError` clarify control flow, yet design quality rests on **accurate classification, preserving sufficient business info, and setting sensible public/security boundaries**. When errors are expressed by contract rather than arbitrary wording, pure computational steps compose cleanly, become easier to test, and users receive concrete guidance on what to do next.
