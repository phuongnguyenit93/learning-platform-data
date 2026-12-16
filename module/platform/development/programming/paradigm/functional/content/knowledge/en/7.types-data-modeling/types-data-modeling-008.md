# Pattern Matching and Exhaustive Case Handling

## Learning Objectives

In a real system, an object rarely **exists in just a single state**. An order may be draft, submitted, paid, cancelled, or refunded. A computation may succeed or fail. A field may hold a value, be absent, or have an invalid format. When all of these are encoded in one object with numerous boolean flags and optional fields, **nonsensical** combinations easily survive in memory and spread throughout the application.

**Pattern matching** selects a handling branch based on **the shape or variant of data**, while extracting the exact values that branch is permitted to access. Combined with **sum types (tagged unions)**, we can enforce **handling all cases (*exhaustiveness*)**. Whenever a new state is introduced, the compiler can pinpoint every call site needing an update rather than letting the new variant fall silently into an overly broad `default` branch.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. You will apply **pure functions, immutable data, composition, treating errors as data**, reasoning about side effects, and practical trade-offs when integrating FP into system design. The goal is not forcing every language to share identical `match` syntax, but mastering **the algebraic data model and per-variant handling responsibilities**.

After this lesson, you will be able to:

1. Distinguish **product types** from **sum types**, and model mutually exclusive states accordingly.
2. Recognize when optional fields and boolean flags permit **representable illegal states**.
3. Use TypeScript **discriminated unions** and `switch` statements to match on a discriminant field (`tag` or `kind`).
4. Distinguish **compile-time exhaustiveness checks** from **runtime validation** on `unknown` inputs.
5. Use `never` and `assertNever` to catch unhandled cases when extending a union.
6. Understand the role of `default`, `throw`, `return`, and grouped cases while avoiding fallbacks that mask contract errors.
7. Match **nested patterns**, such as `Result<OrderState, DomainError>`.
8. Design **pure state transitions**: accepting state and event, returning a new state or typed error.
9. Construct a **state × event matrix** explicitly specifying valid and invalid transitions.
10. Compare **fail-fast**, error accumulation, and replacing `if/else` chains with explicit variant models.
11. Write tests verifying **exhaustiveness, input non-mutation, invariants**, and regression safety when adding variants.
12. Identify limits of static typing: JavaScript runtime behavior, `as` type assertions, JSON inputs, concurrency, I/O, and security rules.

> **Primary illustration language:** TypeScript configured with `strict: true` targeting ES2020-compatible JavaScript. TypeScript **lacks a built-in `match` expression like Rust or Haskell**; here we use `switch` with **discriminated-union narrowing** to achieve equivalent variant matching. Brief comparisons with Rust and Java appear near the end. The standalone demo in Section 21 requires no external libraries; checks inside `main`/`runDemo` serve as hands-on practice rather than replacing formal QA review.

## 1. Why Does Exhaustive Checking Matter?

Consider code managing order states:

```ts
type Order = {
  id: string;
  submitted: boolean;
  paid: boolean;
  cancelled: boolean;
  refunded: boolean;
  paymentReference?: string;
  refundReference?: string;
};
```

In theory, four booleans generate \(2^4=16\) combinations, before even counting optional fields. Several combinations are nonsensical:

- `paid=true` while `submitted=false`.
- `cancelled=true` and `paid=true` if business rules forbid cancelling after payment.
- `refunded=true` when never paid.
- `paid=true` without `paymentReference`.
- `refunded=true` without `refundReference`.

Code ends up duplicating defensive checks:

```ts
if (order.refunded) {
  if (!order.paymentReference || !order.refundReference) {
    throw new Error("Invalid state");
  }
  // ...
}
```

We pay **repeated invariant-checking costs everywhere** because the type allows representing too many invalid states.

### 1.1. The fix is not adding more flags

Instead of adding `isRefundedSuccessfully` or `paymentWasAttempted`, ask: **How many genuinely distinct business states exist? Which fields belong to each state?**

A cleaner model lets types reflect each branch directly:

```text
Draft       → holds line items
Submitted   → holds total amount and submission timestamp
Paid        → holds payment reference
Cancelled   → holds cancellation reason
Refunded    → holds refund reference and original payment reference
```

### 1.2. "Illegal states unrepresentable" is a goal, not magic

A type union **eliminates many invalid combinations at the type level**. Yet the compiler cannot verify that a payment reference exists at the gateway, that timestamps follow calendar rules, or that database rows update atomically. Those still require **runtime validation, transactions, and tests**.

## 2. Product Types and Sum Types

Two core building blocks of **algebraic data types (ADTs)** are product types and sum types.

### 2.1. Product types — coexisting components

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;
```

Every `LineItem` holds **all three** fields: `sku`, `unitPriceCents`, and `quantity`. If the domains of the three fields have sizes \(a\), \(b\), and \(c\), the theoretical combination count is:

\[
|LineItem| = a \times b \times c
\]

For infinite or constrained domains, the formula guides **algebraic intuition** rather than literal enumeration.

### 2.2. Sum types — selecting one of multiple variants

```ts
type PaymentState =
  | Readonly<{ tag: "pending" }>
  | Readonly<{ tag: "authorized"; authorizationId: string }>
  | Readonly<{ tag: "declined"; reason: string }>;
```

A `PaymentState` belongs to **strictly one branch** of the union. `authorizationId` is only accessible when `tag === "authorized"`. Algebraically:

\[
|PaymentState| =
|Pending| + |Authorized| + |Declined|
\]

Again, the formula is illustrative given unbounded strings; the essence is **mutually exclusive alternatives**, rather than all fields existing at once.

### 2.3. Products inside sums

```text
PaymentState
  = Pending
  + Authorized(authorizationId)
  + Declined(reason)
```

This pattern is pervasive in FP. Each variant can carry multiple fields (a product), while the overall type represents a choice among alternatives (a sum).

### 2.4. Architectural payoff

When only `Authorized` carries `authorizationId`, you never ask "if state is pending, might `authorizationId` be undefined?". **Variant types let the compiler narrow accessible fields** once a branch is identified.

## 3. Discriminated Unions: Tagging Variants Explicitly

TypeScript uses a shared literal property as a **discriminant**:

```ts
type LoadState<T> =
  | Readonly<{ tag: "idle" }>
  | Readonly<{ tag: "loading"; startedAt: string }>
  | Readonly<{ tag: "success"; value: T }>
  | Readonly<{ tag: "failure"; error: string }>;
```

The `tag` field shares a property name across variants with **distinct literal types**. From `tag`, TypeScript narrows down the active branch:

```ts
function describeLoad<T>(state: LoadState<T>): string {
  switch (state.tag) {
    case "idle":
      return "Not started";
    case "loading":
      return "Loading since " + state.startedAt;
    case "success":
      return "Loaded";
    case "failure":
      return "Error: " + state.error;
  }
}
```

Once the compiler knows `state.tag === "loading"`, it allows reading `startedAt`. Inside the `"idle"` branch, accessing `state.value` is rejected at compile time.

### 3.1. Why pick an explicit `tag`?

While `"value" in state` can sometimes narrow types, an explicit `tag` field typically:

- Reflects domain states directly.
- Serializes and logs cleanly under API contracts.
- Makes exhaustiveness checks straightforward.
- Distinguishes genuine optional fields from same-named fields in different branches.
- Prevents ambiguity when multiple variants happen to share property names.

### 3.2. Use concrete literals, never `tag: string`

```ts
// Too wide: the compiler cannot narrow variants.
type BadState = {
  tag: string;
  value?: number;
};
```

For union narrowing to work, every branch must declare a concrete literal like `tag: "success"`, not a general `string`.

### 3.3. Keep branch-specific fields out of other branches

If `error` belongs only to `"failure"`, place it **only on that variant**. Declaring `error?: string` on every variant brings back "succeeded yet carrying an unrelated error" bugs.

## 4. Pattern Matching in TypeScript: `switch` and Type Narrowing

Branching on `tag` is commonly referred to as **pattern matching over variants**. TypeScript uses **control-flow analysis** to narrow union variables.

```ts
type RemoteData<T, E> =
  | { tag: "empty" }
  | { tag: "loaded"; data: T }
  | { tag: "failed"; error: E };

function showRemote<T, E>(r: RemoteData<T, E>): string {
  switch (r.tag) {
    case "empty":
      return "No data";
    case "loaded":
      return "Loaded";
    case "failed":
      return "Unable to load";
  }
}
```

### 4.1. Branches can access variant-specific data

```ts
if (remote.tag === "loaded") {
  // remote.data has type T.
}
```

Calculations inside each branch proceed without repeated type casts.

### 4.2. Comparing exhaustive `if/else` vs. `switch`

An `if/else` chain **can also be exhaustive** when paired with a `never` check. `switch` simply organizes multi-variant dispatch more cleanly. Do not claim "only `switch` is type-safe".

### 4.3. Not every `switch` is exhaustive

```ts
function display(state: RemoteData<string, string>): string {
  switch (state.tag) {
    case "loaded":
      return state.data;
    default:
      return "No data";
  }
}
```

Here `empty` and `failed` are lumped together. If `loading` is added later, it silently falls into `default`. The compiler stays quiet even though handling for the new state was skipped.

**Covering current variants** and **having compiler guardrails to catch newly added variants** are two different guarantees.

## 5. Exhaustiveness: Guaranteeing No Branch Is Forgotten

A function exhaustively handling a union defines an outcome for **every declared variant**.

Given:

```ts
type Mode = "view" | "edit" | "preview";
```

This handles all three:

```ts
function modeLabel(mode: Mode): string {
  switch (mode) {
    case "view":
      return "View";
    case "edit":
      return "Edit";
    case "preview":
      return "Preview";
  }
}
```

If `"archive"` is later added to `Mode`, TypeScript may report missing return paths depending on compiler flags (`strictNullChecks`, `noImplicitReturns`, return type)—**do not rely solely on implicit fallthrough warnings** for `void` functions, default branches, or widened return types.

### 5.1. Using `never` for strict exhaustiveness

`never` represents the **empty set of values** in the type system. Once every variant in a union has been handled, the remaining narrowed type shrinks to `never`.

```ts
function assertNever(value: never): never {
  throw new Error("Unhandled variant: " + String(value));
}

function modeLabelStrict(mode: Mode): string {
  switch (mode) {
    case "view":
      return "View";
    case "edit":
      return "Edit";
    case "preview":
      return "Preview";
    default:
      return assertNever(mode);
  }
}
```

If `"archive"` is added without a matching `case`, inside `default` `mode` narrows to `"archive"` rather than `never`, causing TypeScript to raise a compile error at `assertNever(mode)`.

### 5.2. Runtime `throw` does not replace compiler guarantees

`assertNever` serves two distinct purposes:

1. **Compile-time:** the `never` parameter forces the compiler to prove zero unhandled variants remain.
2. **Runtime:** if malformed external data or plain JS bypasses static types, it throws loudly instead of failing silently.

Writing `default: throw new Error(...)` alone **cannot** catch missing variants at compile time without the `never` constraint.

### 5.3. `never` does not validate external inputs

```ts
const value = JSON.parse(raw) as Mode;
```

Casting `as Mode` **performs zero runtime checks**. If JSON contains `"delete-everything"`, execution still reaches `default` and throws. Boundaries must decode and validate `unknown` inputs before passing values into the core.

## 6. `default` and Fallbacks: When Safe, When Dangerous?

Not every `default` clause is bad. Distinguish **closed choice sets** from **open choice sets**.

### 6.1. Closed sets

```ts
type OrderStatus = "DRAFT" | "SUBMITTED" | "PAID";
```

When every status must be handled explicitly across the app, use exhaustive `switch` + `assertNever`. Silently defaulting unknown statuses to `"DRAFT"` hides bugs.

### 6.2. Open sets

An API might receive partner status codes where unknown future codes are valid per contract:

```ts
type PartnerStatus =
  | { kind: "known"; code: "READY" | "DONE" }
  | { kind: "unknown"; rawCode: string };
```

Here **`unknown` is an explicitly modeled variant**. Matching remains exhaustive over `known` and `unknown`, rather than hiding unhandled codes behind a catch-all `default`.

### 6.3. New errors must never downgrade into success

```ts
function toHttpStatus(error: DomainError): number {
  switch (error.code) {
    // ...
    default:
      return 200; // Dangerous: unknown error becomes HTTP 200!
  }
}
```

When adding a new domain error, the compiler should prompt updating status mappings—or the boundary should define a **genuine failure fallback** that is documented and tested.

### 6.4. Prefer readable explicit branches

For small unions, avoid overengineering. A straightforward 5–10 branch `switch` is far easier to debug than a complex custom "match engine".

## 7. Do Not Forget `return`, `break`, and Fall-Through

In JavaScript `switch`, a `case` block **falls through to the next** unless terminated by `return`, `throw`, or `break`.

```ts
function labelUnsafe(tag: "a" | "b"): string {
  let result = "";

  switch (tag) {
    case "a":
      result = "A";
      // Missing break: execution continues into case "b".
    case "b":
      result = "B";
  }

  return result;
}
```

`labelUnsafe("a")` returns `"B"`—a bug.

### 7.1. Prefer early `return` per branch

```ts
function labelSafe(tag: "a" | "b"): string {
  switch (tag) {
    case "a":
      return "A";
    case "b":
      return "B";
    default:
      return assertNever(tag);
  }
}
```

### 7.2. Group cases only when semantics truly match

```ts
switch (event.type) {
  case "pay":
  case "refund":
    return rejectTransition();
  // ...
}
```

Grouping cases works **when behavior is genuinely identical**. Be careful if `refund` may later require a distinct error message or policy. Group intentionally and test every variant individually.

### 7.3. Exhaustiveness does not catch all control-flow bugs

`never` checks verify **no variant was left uncovered**, not all control-flow rules. Enable compiler/linter checks such as `noFallthroughCasesInSwitch` and test business semantics directly.

## 8. Choosing One Clear, Stable Discriminant

Common property names include `tag`, `kind`, `type`, and `status`. The exact name matters less than **every variant sharing the same field name with disjoint literal values**.

```ts
type Command =
  | { type: "create"; payload: { name: string } }
  | { type: "delete"; id: string }
  | { type: "rename"; id: string; name: string };
```

### 8.1. String literals beat boolean flags

`type: "rename"` is clearer than `isRename: true`, especially as command unions grow.

### 8.2. Literal widening in TypeScript

```ts
const request = { type: "create", payload: { name: "A" } };
```

Without a type annotation, TypeScript often widens mutable object properties like `request.type` to `string` instead of literal `"create"`. Add an explicit annotation or `as const`:

```ts
const createCommand: Command = {
  type: "create",
  payload: { name: "A" }
};
```

Avoid `as any` or direct unchecked casts from JSON, which disable the guardrails you want.

### 8.3. Never share the same tag across differently shaped payloads

If two branches share `type: "update"` where one requires `price` and the other requires `email`, narrowing breaks down. Use distinct tags (`updatePrice`, `updateEmail`) or nest a clean secondary discriminant.

## 9. Nested Pattern Matching: `Result` and States

Consider loading an order:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type OrderView =
  | Readonly<{ tag: "draft"; itemCount: number }>
  | Readonly<{ tag: "paid"; receiptId: string }>;
```

This creates **two layers of choice**: success vs. error; and on success, one of two order states.

```ts
function display(
  outcome: Result<OrderView, string>
): string {
  if (!outcome.ok) {
    return "Error: " + outcome.error;
  }

  const order = outcome.value;

  switch (order.tag) {
    case "draft":
      return "Draft: " + order.itemCount + " items";
    case "paid":
      return "Paid: " + order.receiptId;
    default:
      return assertNever(order);
  }
}
```

### 9.1. Theoretical case structure

`Result<OrderView,E>` is not a flat bag of combinations. It is either **an error branch** or **a success branch carrying strictly one state**. Sum/product structure prevents invalid combinations like "failed yet carrying a required `receiptId`".

### 9.2. Avoid deeply nested conditionals

If nested matching becomes hard to read, extract helpers:

```ts
function showOrder(view: OrderView): string {
  switch (view.tag) {
    case "draft":
      return "Draft";
    case "paid":
      return "Paid";
    default:
      return assertNever(view);
  }
}
```

and let `display` handle `Result`. **Separating handlers by type** makes code easier to test and evolve.

## 10. Exhaustiveness for Domain Errors

Success paths are not the only ones needing full coverage. Given:

```ts
type ValidationError =
  | { code: "MISSING_SKU"; index: number }
  | { code: "INVALID_PRICE"; index: number }
  | { code: "OVERFLOW" };
```

We can match on `error.code`:

```ts
function messageForError(error: ValidationError): string {
  switch (error.code) {
    case "MISSING_SKU":
      return "Missing SKU at item " + error.index;
    case "INVALID_PRICE":
      return "Invalid price at item " + error.index;
    case "OVERFLOW":
      return "Total exceeds safe integer range";
    default:
      return assertNever(error);
  }
}
```

### 10.1. Adding a new error variant

Adding:

```ts
| { code: "INVALID_CURRENCY"; currency: string }
```

causes every exhaustive matcher over `ValidationError` to **fail compilation** until updated. That is a core strength of closed unions.

### 10.2. Separate domain errors from infrastructure failures

`INVALID_PRICE` is an expected user/data validation error. Database timeouts, network drops, and crashes should not be coerced into `INVALID_PRICE` via a catch-all. Keep a separate **application/infrastructure error type** at the outer layer and map responses appropriately.

### 10.3. Guard error payloads against sensitive data leaks

Error payloads like `index` or `field` help callers fix inputs. Never dump sensitive secrets (tokens, card numbers, PII) indiscriminately into logs via `JSON.stringify(error)`. Error models still require security and observability policies.

## 11. Total Functions, Partial Functions, and Invalid Inputs

A **total function** defines a valid return value for every input allowed by its type/contract. A **partial function** fails or goes undefined for some inputs in its parameter type.

Example:

```ts
function first<T>(items: readonly T[]): T {
  return items[0]!;
}
```

This cannot return a meaningful `T` when `items` is empty; `!` merely silences compiler warnings without producing a value.

A better contract:

```ts
type Option<T> =
  | Readonly<{ tag: "none" }>
  | Readonly<{ tag: "some"; value: T }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  return items.length === 0
    ? { tag: "none" }
    : { tag: "some", value: items[0] as T };
}
```

### 11.1. A note on `as T` here

`firstOption` explicitly checks `items.length === 0` before indexing. Under strict TypeScript flags such as `noUncheckedIndexedAccess`, the compiler might still widen `items[0]` to `T | undefined`. Here `as T` relies on **the immediately preceding runtime length guard**, unlike casting arbitrary JSON. A non-empty tuple helper can avoid even this assertion where used frequently.

### 11.2. Exhaustive does not mean exception-free

A `switch` covering every tag can still divide by zero, call networks, dereference nested nulls, or throw inside callbacks. **Variant exhaustiveness** solves one aspect of correctness, not all runtime hazards.

### 11.3. External inputs need validated domains

An `unknown` value is not yet a valid `Option<T>` or `OrderState`. Decoding and validation narrow an unrestricted input space into a controlled domain before total/exhaustive functions operate.

## 12. Modeling Order States with a Sum Type

We build one cohesive example throughout. An order passes through five states:

```text
Draft(items)
  └── submit ──> Submitted(total, submittedAt)
                  ├── pay ───> Paid(total, paymentRef, paidAt)
                  │             └── refund ──> Refunded(total, paymentRef, refundRef, refundedAt)
                  └── cancel ─> Cancelled(total, reason, cancelledAt)
```

No other state jumps are permitted under our sample contract.

### 12.1. Variant types

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type OrderState =
  | Readonly<{
      tag: "draft";
      orderId: string;
      items: readonly LineItem[];
    }>
  | Readonly<{
      tag: "submitted";
      orderId: string;
      totalCents: number;
      submittedAt: string;
    }>
  | Readonly<{
      tag: "paid";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      paidAt: string;
    }>
  | Readonly<{
      tag: "cancelled";
      orderId: string;
      totalCents: number;
      reason: string;
      cancelledAt: string;
    }>
  | Readonly<{
      tag: "refunded";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      refundRef: string;
      refundedAt: string;
    }>;
```

### 12.2. Encoded invariants

- `draft` holds `items`, no payment reference.
- `submitted` holds `totalCents` and `submittedAt`, no `paymentRef` yet.
- `paid` carries `paymentRef` structurally (though string emptiness still requires runtime checks).
- `cancelled` stores `reason`, never a refund reference.
- `refunded` is constructed solely by transitioning from `paid`, preserving both payment and refund references.

### 12.3. Types alone do not prove variant provenance

If constructors and object literals are exposed publicly, callers can still craft `{tag:"refunded",...}` bypassing business flow. To tighten guarantees, expose **smart constructors and module boundaries**, hiding raw creation where warranted. Because TypeScript erases types at runtime, external payloads must always be decoded.

### 12.4. An illustrative contract is not a universal store rule

Real businesses may permit cancelling drafts, partial refunds, multi-stage payments, or chargebacks. Extend the state machine and tests accordingly—never treat these sample branches as universal e-commerce rules.

## 13. Events Are Another Union

Commands/events triggering transitions:

```ts
type OrderEvent =
  | Readonly<{ type: "submit"; at: string }>
  | Readonly<{ type: "pay"; at: string; paymentRef: string }>
  | Readonly<{ type: "cancel"; at: string; reason: string }>
  | Readonly<{ type: "refund"; at: string; refundRef: string }>;
```

Rather than one event with optional fields everywhere, each variant holds **its exact required parameters**.

### 13.1. An event value is not a side effect

```ts
const event: OrderEvent = {
  type: "pay",
  at: "2026-12-07T00:00:00Z",
  paymentRef: "PAY-001"
};
```

This is **data describing** an event observed outside, not a credit card charge call. **Creating an event value** is pure; charging cards and emailing receipts are I/O.

### 13.2. Inject time as data

Rather than calling `Date.now()` in the core, events carry `at` supplied by the outer layer. This lets tests reproduce exact timestamps deterministically.

### 13.3. Parse timestamps at the boundary

Pass only validated timestamps (e.g., canonical ISO UTC strings) into the core. If the core re-checks safety defensively, use a **pure string validator**—still never reading the system clock.

## 14. State × Event Matrix: Specifying Every Outcome

With five states and four event types, the matrix specifies all 20 pairs:

| Current state | Submit | Pay | Cancel | Refund |
| --- | --- | --- | --- | --- |
| **Draft** | Becomes Submitted | Invalid | Invalid | Invalid |
| **Submitted** | Invalid | Becomes Paid | Becomes Cancelled | Invalid |
| **Paid** | Invalid | Invalid | Invalid | Becomes Refunded |
| **Cancelled** | Invalid | Invalid | Invalid | Invalid |
| **Refunded** | Invalid | Invalid | Invalid | Invalid |

### 14.1. "Invalid" is a typed outcome

No need to throw exceptions for out-of-order events. The core can return:

```ts
type DomainError =
  | Readonly<{
      code: "INVALID_TRANSITION";
      state: OrderState["tag"];
      event: OrderEvent["type"];
    }>
  | Readonly<{ code: "INVALID_LINE"; index: number }>
  | Readonly<{ code: "EMPTY_ORDER" }>
  | Readonly<{ code: "OVERFLOW" }>
  | Readonly<{ code: "MISSING_REFERENCE"; field: string }>
  | Readonly<{ code: "INVALID_TIMESTAMP" }>
  | Readonly<{ code: "INVALID_ORDER_ID" }>;
```

`INVALID_TRANSITION` captures both **`state` and `event`** so shells and tests know precisely why the transition failed.

### 14.2. The matrix serves as your test oracle

Before implementing, plan tests for:

- The three happy-path forward transitions: submit, pay, refund.
- The cancellation path: submit then cancel.
- **Every invalid cell** in the matrix.
- Old state remains unchanged on valid transitions.
- Old state remains unchanged on rejected transitions.

### 14.3. Adding a new state

If `partiallyRefunded` is added, the matrix gains **a new row** and corresponding specs. Exhaustive `switch` checks prompt updating all `OrderState` matches, while designers still verify **the new business rules**.

## 15. Transition Function: Input Values In, New Values Out

A model-focused signature:

```ts
function evolve(
  state: OrderState,
  event: OrderEvent
): Result<OrderState, DomainError> {
  // Pure decision only.
}
```

Inputs are **snapshot** and **normalized event**; output is the next state or a typed domain error.

### 15.1. No I/O inside `evolve`

Keep out:

```text
database.save(...)
mail.send(...)
paymentProvider.charge(...)
Date.now()
Math.random()
log.info(...)
```

Those belong in the **imperative shell**. The core may emit an outbox/effect descriptor value for the shell if needed, without **executing effects**.

### 15.2. Two-dimensional matching requires an exhaustiveness strategy

A clean testable structure:

```ts
switch (state.tag) {
  case "draft":
    switch (event.type) {
      case "submit":
        // valid transition
      case "pay":
      case "cancel":
      case "refund":
        // return INVALID_TRANSITION error
      default:
        return assertNever(event);
    }
  // other states...
  default:
    return assertNever(state);
}
```

If each level just wrote `default: return INVALID_TRANSITION` **without `assertNever`**, adding a new event would silently skip review in the matrix.

### 15.3. Do you need 20 separate code blocks?

You do not need 20 separate verbose bodies. You can **group invalid event cases** sharing the same rejection behavior—just list their `case` tags explicitly so `default: return assertNever(event)` still catches any newly added event type.

### 15.4. Scaling cost of exhaustive code

When states × events grows huge, nested switches become verbose. You can split bounded contexts, narrow events accepted per state, or use a **transition table** with strong types/validators. Remember dynamic tables trade away cell-level compile checks; optimize for **clarity and maintainability**, not raw line count.

## 16. Invalid Transitions and Layer-Appropriate Error Handling

Suppose a `"refund"` request arrives for a `"draft"` order:

```ts
{
  ok: false,
  error: {
    code: "INVALID_TRANSITION",
    state: "draft",
    event: "refund"
  }
}
```

This is an **expected domain failure** of the state machine, suitable for returning a clear user-facing message.

### 16.1. Do not confuse with duplicate infrastructure webhooks

If a payment gateway resends an already-processed `pay` webhook, current state is `paid` and `evolve` returns `INVALID_TRANSITION`. That **does not implement idempotency** for production systems. The shell must track **processed event/transaction IDs**, revisions, and replay policies before deciding whether to call the core or return a cached receipt.

### 16.2. Avoid catch-all exception masking

```ts
try {
  // handle all transitions
} catch {
  return { ok: false, error: { code: "INVALID_TRANSITION" } };
}
```

Swallowing exceptions hides bugs, DB crashes, and programming errors behind "invalid transition". Model **expected failures** via `Result`, letting infrastructure and programmer errors propagate to proper error-handling layers.

### 16.3. Final error mapping

`DomainError` can map to HTTP 400/409 or UI messages as appropriate. Exhaustively match `error.code` in the mapper too so new error codes never accidentally map to HTTP 200.

## 17. Pattern Matching and Immutable Data

Combine unions with `Readonly`:

```ts
type Draft = Readonly<{
  tag: "draft";
  orderId: string;
  items: readonly LineItem[];
}>;
```

On valid transition, the core allocates **a new object**:

```ts
const next: OrderState = {
  tag: "submitted",
  orderId: old.orderId,
  totalCents: 30_000,
  submittedAt: event.at
};
```

No clearing `old.items` or mutating `old.tag = "submitted"`.

### 17.1. `Readonly` is a compile-time constraint

TypeScript `Readonly` does not stop runtime JS mutations via aliases or casts. When strong runtime immutability is needed, apply `Object.freeze`, defensively copy collections, or use persistent immutable structures.

### 17.2. Snapshots must not leak mutable item aliases

`readonly LineItem[]` does not freeze the array or its elements at runtime. If a caller holds a mutable `LineItem` and edits `quantity`, copying only the array lets `draft` mutate "across time".

In our demo, the smart constructor **copies and freezes each line item and the array** to demonstrate clean ownership boundaries. While not a general deep freeze for arbitrary nested graphs, it suffices for `LineItem` containing only primitive fields.

### 17.3. Value-equality contracts

Calling `evolve` twice with identical inputs returns **two distinct objects**, so `===` is `false`, yet contents are **value-equivalent**. Pure-function reasoning evaluates **value equivalence**, not object reference identity.

## 18. Boundary Validation: `unknown` JSON Is Not Yet a Valid Union

TypeScript compiles to JavaScript, erasing type annotations. An incoming JSON payload could look like:

```json
{"type":"pay","at":"yesterday","paymentRef":null}
```

Casting directly:

```ts
const event = JSON.parse(raw) as OrderEvent;
```

**never checks** whether the timestamp is valid or `paymentRef` is a string.

### 18.1. Decode into `Result`

```ts
function decodeEvent(
  input: unknown
): Result<OrderEvent, DecodeError> {
  // Verify object shape, discriminant, timestamp,
  // and variant-specific fields.
}
```

An explicit decoder converts **untrusted external inputs** into **contract-compliant domain values** for the core.

### 18.2. Decoders handle open inputs; cores handle closed unions

Inside the decoder, `type` starts as `unknown`. `switch (type)` requires a **runtime fallback branch for unrecognized event names** because external input is open and untrusted—never use `assertNever(type)` there. Once the decoder returns `OrderEvent`, the core benefits from exhaustive matching over the **closed union**.

### 18.3. Timestamps must be consistent

This lesson uses canonical second-precision UTC strings:

```text
2026-12-07T00:00:00Z
```

To avoid calendar rollover surprises, decoders should not accept `"2026-02-30T00:00:00Z"` merely because it matches a regex; check calendar existence. The demo pairs regex checks with a UTC round-trip.

### 18.4. Fail-fast vs. error-accumulating decoders

Webhooks often fail on the first error, whereas CSV imports benefit from accumulating all row errors. **Exhaustive pattern matching** handles the decoded variants; **error accumulation** is an orthogonal choice.

## 19. Other Exhaustiveness Techniques

### 19.1. Exhaustive mappings with `satisfies`

When each variant maps directly to a fixed label:

```ts
type Tab = "overview" | "billing" | "security";

const labels = {
  overview: "Overview",
  billing: "Billing",
  security: "Security"
} satisfies Record<Tab, string>;
```

Adding `"notifications"` to `Tab` without adding a key causes a TypeScript error. Note that `satisfies` requires TypeScript 4.9+; check your compiler version.

### 19.2. Record lookup tables do not cover every transition matrix

A plain `Record<EventType, Handler>` dispatches single events, yet **does not statically check state × event matrices**, particularly when event payloads vary. Strongly typed tables require mapped/conditional types plus thorough tests.

### 19.3. Exhaustive `if/else`

```ts
function boolLabel(value: true | false): string {
  if (value === true) return "True";
  if (value === false) return "False";

  return assertNever(value);
}
```

Use whichever control structure reads clearest. The key requirement is **narrowing the remaining type to `never`**, not mandating `switch` syntax exclusively.

### 19.4. `noImplicitReturns`, `strictNullChecks`, `noFallthroughCasesInSwitch`

These compiler options strengthen type checks in complementary ways: `noImplicitReturns` catches missing return paths; `strictNullChecks` separates `null`/`undefined`; `noFallthroughCasesInSwitch` catches accidental fallthrough. **They complement rather than replace sound union design.**

### 19.5. Beware type assertions and `any`

`any` silently disables checks. If a narrowed branch collapses to `any`, passing it to `assertNever` loses exhaustiveness protection. Keep untrusted external data typed as `unknown` until decoded, and never write `as never` just to silence the compiler.

## 20. Testing: Covering Variants, Transitions, and Invariants

A solid test suite covers more than one happy path. For our 5-state × 4-event matrix:

- Test **all 20 matrix cells**, especially the 4 valid transitions.
- Test preconditions per event: non-blank payment/refund references, valid timestamps, valid numeric line bounds.
- Verify **old state remains untouched** after both valid and rejected transitions.
- Verify determinism: identical state + event yields identical output value.
- Verify **line-item totals** against independently calculated expected numbers.
- Verify error precedence per contract (e.g., invalid timestamps rejected prior to transition checks).
- Test decoders against `unknown`, missing fields, unknown tags, nonexistent calendar dates, and mismatched field types.
- Verify error renderers and mappers cover every error variant.
- Verify compile-time exhaustiveness when introducing a temporary variant rather than relying solely on runtime tests.

### 20.1. Boundary test table

| Input | Expected |
| --- | --- |
| Draft with BOOK 2×12,000 and PEN 1×6,000 | Submits with total 30,000 cents |
| Empty draft | `EMPTY_ORDER` |
| Quantity = 0 | `INVALID_LINE` |
| Negative unit price | `INVALID_LINE` |
| `Number.MAX_SAFE_INTEGER × 2` | `OVERFLOW` if individual line bounds permitted input |
| Pay on Draft | `INVALID_TRANSITION` |
| Refund on Submitted | `INVALID_TRANSITION` |
| Pay with `paymentRef=""` on Submitted | `MISSING_REFERENCE` |
| Timestamp `2026-02-30T...Z` | `INVALID_TIMESTAMP` |
| Cancel on Submitted with valid reason | Transitions to Cancelled |
| Refund on Paid with valid ref | Transitions to Refunded |
| Refund on Refunded | `INVALID_TRANSITION` |

### 20.2. State transition properties

For every `Success(next)`:

- `next.orderId === state.orderId`.
- All required payload fields for `next.tag` exist.
- Prior state still matches the initial snapshot.
- No transition forbidden by the matrix ever succeeds.

For every `Failure(error)`:

- No new state is produced for commit.
- Old state remains intact.
- Error code and payload match the failed rule.

### 20.3. Compile-time checks vs. runtime tests

To verify exhaustiveness coverage, you can **temporarily add a test variant on an experimental branch** and confirm the compiler flags missing `assertNever` branches. **Never leave dummy variants in production code.** Runtime tests remain essential for logic conditions and edge values.

### 20.4. Mutation testing ideas

Intentional fault injections:

- Flip `pay` on `draft` from error to success.
- Remove `paymentRef.trim()`.
- Replace safe-integer checks with silent overflow arithmetic.
- Delete a `cancelled` branch.
- Change `default: assertNever(...)` to `default: return ...`.
- Read `state.tag` from an outer variable instead of the parameter.

Runtime tests should catch **behavioral regressions**; compile-time checks should catch **unhandled union variants**.

## 21. Complete TypeScript Program: Exhaustive State Machine

Save as `PatternMatchingExhaustiveDemo.ts`. This program uses **immutable values, typed events, `Result`, exhaustive `switch`es, and a runtime decoder**. It exercises valid/invalid transitions, input snapshots, and error payloads purely in memory without calling databases, payment providers, or email services.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type OrderState =
  | Readonly<{
      tag: "draft";
      orderId: string;
      items: readonly LineItem[];
    }>
  | Readonly<{
      tag: "submitted";
      orderId: string;
      totalCents: number;
      submittedAt: string;
    }>
  | Readonly<{
      tag: "paid";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      paidAt: string;
    }>
  | Readonly<{
      tag: "cancelled";
      orderId: string;
      totalCents: number;
      reason: string;
      cancelledAt: string;
    }>
  | Readonly<{
      tag: "refunded";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      refundRef: string;
      refundedAt: string;
    }>;

type OrderEvent =
  | Readonly<{ type: "submit"; at: string }>
  | Readonly<{
      type: "pay";
      at: string;
      paymentRef: string;
    }>
  | Readonly<{
      type: "cancel";
      at: string;
      reason: string;
    }>
  | Readonly<{
      type: "refund";
      at: string;
      refundRef: string;
    }>;

type DomainError =
  | Readonly<{ code: "INVALID_ORDER_ID" }>
  | Readonly<{ code: "EMPTY_ORDER" }>
  | Readonly<{ code: "INVALID_LINE"; index: number }>
  | Readonly<{ code: "OVERFLOW" }>
  | Readonly<{ code: "INVALID_TIMESTAMP" }>
  | Readonly<{
      code: "MISSING_REFERENCE";
      field: "paymentRef" | "refundRef" | "reason";
    }>
  | Readonly<{
      code: "INVALID_TRANSITION";
      state: OrderState["tag"];
      event: OrderEvent["type"];
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function succeed<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function fail<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function assertNever(value: never): never {
  throw new Error("Unreachable variant: " + String(value));
}

function invalidTransition(
  state: OrderState["tag"],
  event: OrderEvent["type"]
): Result<never, DomainError> {
  return fail<DomainError>({
    code: "INVALID_TRANSITION",
    state,
    event
  });
}

// Validates second-precision UTC timestamps without reading system clock.
function isCanonicalUtcTime(value: unknown): value is string {
  if (
    typeof value !== "string"
    || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)
  ) {
    return false;
  }

  const millis = Date.parse(value);

  if (!Number.isFinite(millis)) {
    return false;
  }

  // Round-trip catches calendar dates silently normalized by Date.parse.
  try {
    return new Date(millis).toISOString()
      === value.replace("Z", ".000Z");
  } catch {
    return false;
  }
}

// Validates per-line invariants prior to totaling.
function isValidLine(line: LineItem): boolean {
  return line.sku.trim() !== ""
    && Number.isSafeInteger(line.unitPriceCents)
    && line.unitPriceCents >= 0
    && Number.isSafeInteger(line.quantity)
    && line.quantity > 0;
}

// Pure calculation: order total in cents with safe integer checks.
function totalOf(
  items: readonly LineItem[]
): Result<number, DomainError> {
  if (items.length === 0) {
    return fail<DomainError>({ code: "EMPTY_ORDER" });
  }

  let total = 0;

  for (let index = 0; index < items.length; index++) {
    const line = items[index];

    // In this program, LineItem already matches the expected shape.
    if (!isValidLine(line)) {
      return fail<DomainError>({
        code: "INVALID_LINE",
        index
      });
    }

    const lineTotal =
      line.unitPriceCents * line.quantity;

    if (
      !Number.isSafeInteger(lineTotal)
      || !Number.isSafeInteger(total + lineTotal)
    ) {
      return fail<DomainError>({ code: "OVERFLOW" });
    }

    total += lineTotal;
  }

  return succeed(total);
}

// Smart constructor: snapshots both the array and each item.
function makeDraft(
  orderId: string,
  items: readonly LineItem[]
): Result<OrderState, DomainError> {
  if (orderId.trim() === "") {
    return fail<DomainError>({ code: "INVALID_ORDER_ID" });
  }

  if (items.length === 0) {
    return fail<DomainError>({ code: "EMPTY_ORDER" });
  }

  // Draft only requires valid individual lines; total overflow
  // is detected when Submit calculates the order sum.
  for (let index = 0; index < items.length; index++) {
    if (!isValidLine(items[index])) {
      return fail<DomainError>({
        code: "INVALID_LINE",
        index
      });
    }
  }

  const snapshot: readonly LineItem[] = Object.freeze(
    items.map(item => Object.freeze({ ...item }))
  );

  return succeed<OrderState>(
    Object.freeze({
      tag: "draft",
      orderId,
      items: snapshot
    })
  );
}

// Pure state transition: every state and event variant is checked.
function evolve(
  state: OrderState,
  event: OrderEvent
): Result<OrderState, DomainError> {
  if (!isCanonicalUtcTime(event.at)) {
    return fail<DomainError>({
      code: "INVALID_TIMESTAMP"
    });
  }

  switch (state.tag) {
    case "draft":
      switch (event.type) {
        case "submit": {
          const total = totalOf(state.items);

          if (!total.ok) {
            return total;
          }

          return succeed<OrderState>({
            tag: "submitted",
            orderId: state.orderId,
            totalCents: total.value,
            submittedAt: event.at
          });
        }

        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "submitted":
      switch (event.type) {
        case "pay":
          if (event.paymentRef.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "paymentRef"
            });
          }

          return succeed<OrderState>({
            tag: "paid",
            orderId: state.orderId,
            totalCents: state.totalCents,
            paymentRef: event.paymentRef,
            paidAt: event.at
          });

        case "cancel":
          if (event.reason.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "reason"
            });
          }

          return succeed<OrderState>({
            tag: "cancelled",
            orderId: state.orderId,
            totalCents: state.totalCents,
            reason: event.reason,
            cancelledAt: event.at
          });

        case "submit":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "paid":
      switch (event.type) {
        case "refund":
          if (event.refundRef.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "refundRef"
            });
          }

          return succeed<OrderState>({
            tag: "refunded",
            orderId: state.orderId,
            totalCents: state.totalCents,
            paymentRef: state.paymentRef,
            refundRef: event.refundRef,
            refundedAt: event.at
          });

        case "submit":
        case "pay":
        case "cancel":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "cancelled":
      switch (event.type) {
        case "submit":
        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "refunded":
      switch (event.type) {
        case "submit":
        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    default:
      return assertNever(state);
  }
}

// Pattern matching on the second union.
function describeState(state: OrderState): string {
  switch (state.tag) {
    case "draft":
      return "Draft: " + state.items.length + " items";

    case "submitted":
      return "Submitted: " + state.totalCents + " cents";

    case "paid":
      return "Paid: " + state.paymentRef;

    case "cancelled":
      return "Cancelled: " + state.reason;

    case "refunded":
      return "Refunded: " + state.refundRef;

    default:
      return assertNever(state);
  }
}

// Error channel is also handled exhaustively.
function describeError(error: DomainError): string {
  switch (error.code) {
    case "INVALID_ORDER_ID":
      return "Invalid order ID";

    case "EMPTY_ORDER":
      return "Order has no line items";

    case "INVALID_LINE":
      return "Invalid line item: " + error.index;

    case "OVERFLOW":
      return "Order total exceeds safe integer bounds";

    case "INVALID_TIMESTAMP":
      return "Invalid timestamp";

    case "MISSING_REFERENCE":
      return "Missing data: " + error.field;

    case "INVALID_TRANSITION":
      return "Cannot apply " + error.event
        + " while order is in state " + error.state;

    default:
      return assertNever(error);
  }
}

type DecodeError = Readonly<{
  code:
    | "NOT_OBJECT"
    | "UNKNOWN_EVENT"
    | "INVALID_TIME"
    | "INVALID_FIELD";
}>;

function decodeFailure(
  code: DecodeError["code"]
): Result<never, DecodeError> {
  return fail<DecodeError>({ code });
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

// Runtime boundary: unknown -> Result<OrderEvent, DecodeError>.
function decodeEvent(
  input: unknown
): Result<OrderEvent, DecodeError> {
  if (!isRecord(input)) {
    return decodeFailure("NOT_OBJECT");
  }

  const type = input.type;
  const at = input.at;

  if (!isCanonicalUtcTime(at)) {
    return decodeFailure("INVALID_TIME");
  }

  switch (type) {
    case "submit":
      return succeed<OrderEvent>({
        type: "submit",
        at
      });

    case "pay":
      if (
        typeof input.paymentRef !== "string"
        || input.paymentRef.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "pay",
        at,
        paymentRef: input.paymentRef
      });

    case "cancel":
      if (
        typeof input.reason !== "string"
        || input.reason.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "cancel",
        at,
        reason: input.reason
      });

    case "refund":
      if (
        typeof input.refundRef !== "string"
        || input.refundRef.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "refund",
        at,
        refundRef: input.refundRef
      });

    default:
      // Boundary for unknown values; do not call assertNever
      // on an unvalidated external string.
      return decodeFailure("UNKNOWN_EVENT");
  }
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

function expectOk<T, E>(result: Result<T, E>): T {
  if (!result.ok) {
    throw new Error(
      "Expected success: " + JSON.stringify(result.error)
    );
  }

  return result.value;
}

function expectDomainError(
  result: Result<OrderState, DomainError>,
  expected: DomainError["code"]
): void {
  check(!result.ok, "Expected domain error");
  check(result.error.code === expected,
    "Wrong error: " + describeError(result.error));
}

// Illustrative checks running purely in memory.
function runDemo(): void {
  const mutableItems: LineItem[] = [
    { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
    { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
  ];

  const draft = expectOk(
    makeDraft("ORD-001", mutableItems)
  );

  check(draft.tag === "draft", "Must begin as draft");

  // Ownership boundary: mutating source does not alter draft.
  mutableItems[0] = {
    sku: "BOOK",
    unitPriceCents: 1,
    quantity: 99
  };

  check(
    draft.items[0].quantity === 2,
    "Draft leaked mutable item reference"
  );

  const submitAt = "2026-12-07T00:00:00Z";
  const payAt = "2026-12-07T00:05:00Z";
  const refundAt = "2026-12-07T01:00:00Z";

  // 1) Draft cannot jump directly to pay.
  expectDomainError(
    evolve(draft, {
      type: "pay",
      at: payAt,
      paymentRef: "PAY-001"
    }),
    "INVALID_TRANSITION"
  );

  // 2) Draft -> Submitted.
  const submitted = expectOk(
    evolve(draft, {
      type: "submit",
      at: submitAt
    })
  );

  check(submitted.tag === "submitted",
    "Submit should transition to submitted");
  check(submitted.totalCents === 30_000,
    "Wrong total");

  check(draft.tag === "draft",
    "Original draft changed");
  check(draft.items.length === 2,
    "Draft items changed");

  // 3) Submitted -> Paid.
  const paid = expectOk(
    evolve(submitted, {
      type: "pay",
      at: payAt,
      paymentRef: "PAY-001"
    })
  );

  check(paid.tag === "paid", "Payment transition failed");
  check(paid.paymentRef === "PAY-001",
    "Missing payment reference");

  // 4) Paid -> Refunded.
  const refunded = expectOk(
    evolve(paid, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-001"
    })
  );

  check(refunded.tag === "refunded",
    "Refund transition failed");
  check(refunded.paymentRef === "PAY-001",
    "Must keep old payment reference");

  // 5) Submitted -> Cancelled is an alternative branch.
  const cancelled = expectOk(
    evolve(submitted, {
      type: "cancel",
      at: "2026-12-07T00:02:00Z",
      reason: "Customer requested"
    })
  );

  check(cancelled.tag === "cancelled",
    "Cancel transition failed");

  // 6) Reject refund while only submitted.
  expectDomainError(
    evolve(submitted, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-999"
    }),
    "INVALID_TRANSITION"
  );

  // 7) Reject duplicate refund per matrix.
  expectDomainError(
    evolve(refunded, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-002"
    }),
    "INVALID_TRANSITION"
  );

  // 8) Reject events missing variant-specific data.
  expectDomainError(
    evolve(submitted, {
      type: "pay",
      at: payAt,
      paymentRef: ""
    }),
    "MISSING_REFERENCE"
  );

  expectDomainError(
    evolve(paid, {
      type: "refund",
      at: refundAt,
      refundRef: ""
    }),
    "MISSING_REFERENCE"
  );

  // 9) Reject invalid event timestamps.
  expectDomainError(
    evolve(submitted, {
      type: "cancel",
      at: "2026-02-30T00:00:00Z",
      reason: "Test"
    }),
    "INVALID_TIMESTAMP"
  );

  // 10) Safe-integer overflow check.
  const large = expectOk(makeDraft("ORD-LARGE", [
    {
      sku: "EXPENSIVE",
      unitPriceCents: Number.MAX_SAFE_INTEGER,
      quantity: 2
    }
  ]));

  expectDomainError(
    evolve(large, {
      type: "submit",
      at: submitAt
    }),
    "OVERFLOW"
  );

  // 11) Decoder validates unknown input shapes.
  const decoded = decodeEvent({
    type: "pay",
    at: payAt,
    paymentRef: "PAY-002"
  });

  check(decoded.ok && decoded.value.type === "pay",
    "Valid event rejected");

  const malformed = decodeEvent({
    type: "refund",
    at: refundAt,
    refundRef: 123
  });

  check(!malformed.ok
      && malformed.error.code === "INVALID_FIELD",
    "Invalid shape not rejected");

  const unknown = decodeEvent({
    type: "reopen",
    at: submitAt
  });

  check(!unknown.ok
      && unknown.error.code === "UNKNOWN_EVENT",
    "Unknown variant not rejected");

  // 12) Purity: equal inputs yield value-equal outputs.
  const first = evolve(draft, {
    type: "submit", at: submitAt
  });
  const second = evolve(draft, {
    type: "submit", at: submitAt
  });

  check(JSON.stringify(first) === JSON.stringify(second),
    "State transition not deterministic");

  // 13) Exhaustive display formatting.
  check(describeState(refunded) === "Refunded: REF-001",
    "Wrong state description");
  check(describeState(cancelled).startsWith("Cancelled:"),
    "Wrong cancelled description");

  console.log(
    "PASS: exhaustive matching, transitions, errors, immutability"
  );
  console.log("Draft: " + describeState(draft));
  console.log("Submitted: " + describeState(submitted));
  console.log("Paid: " + describeState(paid));
  console.log("Refunded: " + describeState(refunded));
}

runDemo();
```

Expected output:

```text
PASS: exhaustive matching, transitions, errors, immutability
Draft: Draft: 2 items
Submitted: Submitted: 30000 cents
Paid: Paid: PAY-001
Refunded: Refunded: REF-001
```

### 21.1. Scope verified by the demo

- Exact line totaling for the BOOK/PEN case against manual calculation.
- Rejects jumping straight from Draft to Paid.
- Valid transitions Submit, Pay, Refund, and Cancel.
- Rejects Refund while Submitted, and double Refund after Refunded.
- Reports missing `paymentRef`/`refundRef`.
- Catches nonexistent calendar dates in timestamps.
- Detects safe-integer overflow on totals.
- Draft snapshot stays unaffected when mutable source arrays change.
- Runtime decoder distinguishes valid events, malformed fields, and unknown event tags.
- `describeState` and `describeError` handle all variants with `assertNever`.
- Identical inputs produce content-equivalent state transitions.

### 21.2. Explicitly stated limitations

- Uses `number` up to `Number.MAX_SAFE_INTEGER`, not a production currency engine. For huge amounts or decimal rules, use `bigint` or a decimal library with explicit rounding.
- `Date.parse`/`Date` validates UTC strings within **this demo's canonical format**; it is not a general business timezone/calendar engine.
- `Object.freeze` in the smart constructor only freezes explicitly frozen objects. New states produced by `evolve` carry compile-time `Readonly` without deep runtime freezing.
- No live payment/refund APIs, database transactions, idempotency keys, or optimistic locking; this is a **pure state machine**, not a full service.
- Does not exhaustively test all 20 cells at runtime; the matrix provides the spec for expanding test suites while compile checks guard new variants at match sites.
- Event fields like `at` and per-event properties are checked inside the core as well, while the runtime decoder validates raw payloads before entering the core.
- `decodeEvent` tolerates extra properties under the sample contract; strict schemas should reject unknown keys at the boundary.
- `JSON.stringify` in the check compares values of small known objects, not a general deep-equality utility.

## 22. Cross-Language Comparison: TypeScript, Rust, and Java

### 22.1. TypeScript — structural tagged unions

```ts
type Shape =
  | { kind: "circle"; radius: number }
  | { kind: "rectangle"; width: number; height: number };

function area(shape: Shape): number {
  switch (shape.kind) {
    case "circle":
      return Math.PI * shape.radius * shape.radius;
    case "rectangle":
      return shape.width * shape.height;
    default:
      return assertNever(shape);
  }
}
```

Strengths: integrates naturally with JavaScript and decoded JSON; compile-time unions and narrowing. Limitations: erased at runtime, bypassable via `any`/casts, and objects are not frozen by default.

### 22.2. Rust — `enum` and `match`

```rust
enum Payment {
    Pending,
    Authorized { reference: String },
    Declined { reason: String },
}

fn describe(state: &Payment) -> &'static str {
    match state {
        Payment::Pending => "Pending",
        Payment::Authorized { .. } => "Authorized",
        Payment::Declined { .. } => "Declined",
    }
}
```

Rust provides `match` as a built-in expression enforcing exhaustiveness over enum variants while verifying ownership and borrowing. Never equate Rust's guarantees directly with TypeScript's, as **their languages and runtime guarantees differ**.

### 22.3. Java 17 — sealed types and `instanceof` patterns

```java
sealed interface Outcome
    permits Completed, Rejected {}

record Completed(String receiptId) implements Outcome {}
record Rejected(String reason) implements Outcome {}

static String describe(Outcome outcome) {
    if (outcome instanceof Completed ok) {
        return "Completed: " + ok.receiptId();
    }

    if (outcome instanceof Rejected bad) {
        return "Rejected: " + bad.reason();
    }

    throw new IllegalStateException("Unexpected variant");
}
```

Java 17 supports sealed classes/interfaces and pattern matching for `instanceof`. **Pattern matching in `switch` over type patterns is not a finalized standard feature of Java 17**; full pattern `switch` requires newer Java releases (standardized in Java 21). Never copy Java 21 syntax into a Java 17 codebase claiming it compiles without preview flags.

### 22.4. Haskell and algebraic data types

```haskell
data Payment
  = Pending
  | Authorized String
  | Declined String

describe :: Payment -> String
describe payment =
  case payment of
    Pending       -> "Pending"
    Authorized _  -> "Authorized"
    Declined _    -> "Declined"
```

Each language expresses pattern matching differently; the shared core idea is **modeling choices as explicit variants and declaring handling per variant**.

## 23. Common Misconceptions

1. **"Pattern matching just means writing `switch`."** No: it is dispatching and destructuring by data structure/variant; `switch` is one syntax.
2. **"Every `switch` is exhaustive."** No: broad `default` clauses hide new cases.
3. **"Having `default: throw` makes the compiler catch new variants."** No: you need a `never` check or language-native exhaustiveness checking.
4. **"`never` validates runtime JSON."** No: `never` exists only in the compile-time type checker.
5. **"Casting `as OrderState` validates data."** False: type assertions perform zero runtime shape or invariant checks.
6. **"Adding a new tag never breaks existing handlers."** Only true for open-world contracts; closed unions require updating handlers.
7. **"Objects full of booleans make good ADTs."** No: exponential combinations of flags breed invalid states.
8. **"Optional fields everywhere work just as well as variant payloads."** Usually weaker, since fields can be absent when required by semantics.
9. **"Product types and sum types are the same."** No: products hold components simultaneously; sums choose one branch.
10. **"A `tag: string` discriminant narrows just like literals."** No: distinct literal types are needed for narrowing.
11. **"Two variants can share the same `tag` string."** Duplicate tags break payload narrowing.
12. **"You can keep exhaustiveness while using `any`."** `any` disables static type guarantees.
13. **"`assertNever` runs on valid branches."** No: it guards the unreachable tail or catches unexpected runtime breaches.
14. **"`assertNever` can never throw at runtime."** It throws if untrusted/casted invalid data slips in.
15. **"Exhaustiveness proves business rules are right."** No: individual branches can still contain buggy logic.
16. **"A `Result` with plain `string` errors always suffices."** Coded error unions with structured payloads are often clearer.
17. **"Not found, error, and pending all equal `null`."** No: they mean distinct things—use `Option`, `Result`, or state variants.
18. **"Runtime validation is redundant if TypeScript compiles."** False for untrusted JSON, APIs, and databases.
19. **"`Object.freeze` automatically deep-freezes everything."** No: nested structures require explicit copying/freezing.
20. **"`Readonly` stops all runtime JavaScript mutations."** No: it is checked only at compile time.
21. **"Any function using `switch` on a union is pure."** False if branches touch DBs, clocks, randomness, or logs.
22. **"Every variant must be its own class."** No: tagged plain object unions work cleanly in TypeScript.
23. **"`default` is always wrong."** Not for untrusted open inputs; model unknown variants or clear errors explicitly.
24. **"Invalid transitions must always throw system exceptions."** Expected domain rejections work well as `Result` values.
25. **"State machines automatically make duplicate refunds idempotent."** No: shells still need dedup/idempotency keys.
26. **"Unions make database updates atomic."** No: transactions and optimistic concurrency still apply.
27. **"Calling `Date.now()` in the core is harmless."** Hidden clock dependencies make tests non-deterministic.
28. **"Creating an event object means external APIs ran."** No: event data differs from executing side effects.
29. **"Once compilation passes after adding a variant, you're done."** Update transition matrices and test expectations too.
30. **"All validation errors must always accumulate."** No: dependent steps require fail-fast behavior.
31. **"Deeper nested matches are always more functional."** Extract domain helpers for clarity.
32. **"Infrastructure errors should become `INVALID_TRANSITION`."** Wrong: that hides real operational failures.
33. **"One happy-path test is enough."** No: test negative, boundary, and new-variant cases.
34. **"`noImplicitReturns` completely replaces `assertNever`."** No: a `default` returning a fallback value still hides new variants.
35. **"Comparing two `Result` values with `===` checks value equality."** No: `===` checks object reference identity.
36. **"Java 17 supports all Java 21 switch pattern syntax."** False: track exact JDK version support.
37. **"Only Rust/Haskell teach exhaustive matching."** TypeScript, Java, and other languages support equivalent patterns.
38. **"Pattern matching and Monads are the same concept."** Matching inspects variants; Monads abstract context-preserving composition.
39. **"Sum types eliminate all invalid states completely."** Empty strings, bad numbers, runtime inputs, and cross-state rules still require validation.
40. **"A sound type model alone makes a production service."** Auth, I/O, idempotency, concurrency, observability, and recovery are also required.

## 24. Practice Exercises

**Exercise 1 — Sum vs. product.** Given `User(name,email)` and `PaymentState=Pending|Paid(receipt)|Failed(reason)`, which is a product and which is a sum? Explain.

**Exercise 2 — Invalid states.** From an object with four booleans `submitted, paid, cancelled, refunded`, list at least four meaningless combinations and propose a replacement union.

**Exercise 3 — Discriminated union.** Write `ApiState<T>` covering `idle`, `loading`, `success(value)`, and `failure(error)`. Write a function returning a label with `switch`.

**Exercise 4 — Exhaustiveness.** Add `"stale"` to `ApiState`; where should `assertNever` trigger an error? Why wouldn't `default: return "unknown"` provide the same protection?

**Exercise 5 — `never`.** Explain why `assertNever(value: never)` rejects a union that still has unhandled variants.

**Exercise 6 — Runtime boundary.** JSON arrives as `{"type":"pay","paymentRef":42}`. Why is casting `as OrderEvent` unsafe? List the decoding steps needed.

**Exercise 7 — `Option` and `Result`.** Use one example of looking up a nonexistent user and one of parsing an invalid price to choose the right type.

**Exercise 8 — Typed errors.** Design a `PriceError` union for `INVALID_CURRENCY`, `NEGATIVE_PRICE`, and `OVERFLOW`, then write an exhaustive `message(error)` function.

**Exercise 9 — Fall-through.** Write a `switch` exhibiting a missing-`break` bug, then fix it with per-case `return`s. What test catches the bug?

**Exercise 10 — Literal widening.** Why can `{type:"pay"}` infer as `type:string`? Fix it with a type annotation or `as const`.

**Exercise 11 — Nested unions.** Given `Result<OrderState,DomainError>`, write code handling errors first, then switching exhaustively on the succeeded state.

**Exercise 12 — State matrix.** From the 5×4 table in Section 14, count how many valid cells exist and list each valid transition.

**Exercise 13 — Pure transition.** Write `evolve(state,event)`'s signature and explain why it takes neither a repository nor a live clock.

**Exercise 14 — Timestamps.** Why cannot `"2026-02-30T00:00:00Z"` be accepted merely because it matches a regex?

**Exercise 15 — Smart constructors.** Write `makeDraft` copying both the list and its line items. Contrast `Readonly` with `Object.freeze`.

**Exercise 16 — Overflow.** With `unitPriceCents=Number.MAX_SAFE_INTEGER` and `quantity=2`, what should the totaling function return and why?

**Exercise 17 — Illegal transitions.** Predict outputs for `evolve(draft,pay)`, `evolve(submitted,refund)`, and `evolve(refunded,refund)`.

**Exercise 18 — Valid path.** Trace `Draft→Submitted→Paid→Refunded`, noting the newly required fields introduced at each state.

**Exercise 19 — Cancel branch.** Why does this lesson permit `Submitted→Cancelled` yet forbid `Paid→Cancelled`? If policy changes, what must be updated?

**Exercise 20 — Idempotency.** A `pay` webhook arrives twice. Why isn't an exhaustive state machine alone enough to prevent charging or saving receipts twice?

**Exercise 21 — Property tests.** State three invariants of `evolve` and one non-interference test on `Draft`.

**Exercise 22 — Exhaustive mapping.** Given `type Role = "admin"|"editor"|"viewer"`, use `satisfies Record<Role,string>` to catch missing keys when adding a role.

**Exercise 23 — Cross-language comparison.** Contrast `switch` over TypeScript discriminated unions, Rust `match` on enums, and Java 17 `instanceof` patterns.

**Exercise 24 — Capstone.** A returns service needs states `Requested, Approved, Rejected, PaidOut`; design the state union, event union, transition matrix, domain errors, pure transition function, input decoder, and test matrix. Name limitations not solved by pattern matching alone.

### Suggested answers

- **Exercise 1:** `User(name,email)` is a product holding both fields together; `PaymentState` is a three-case sum; `Paid` and `Failed` carry product payloads.
- **Exercise 2:** Examples: paid before submitted, refunded without paid, paid and cancelled both true, refunded lacking a reference. Replace with a tagged union.
- **Exercise 3:** `type ApiState<T>={tag:"idle"}|{tag:"loading"}|{tag:"success";value:T}|{tag:"failure";error:string}`; `switch(state.tag)` returns each label.
- **Exercise 4:** At `default: assertNever(state)`, the remaining type is `"stale"`, failing compilation. A plain string fallback silently accepts the new variant.
- **Exercise 5:** After all handled variants are ruled out, the variable narrows to `never`. If any variant remains, its type is not assignable to `never`.
- **Exercise 6:** Casting performs no runtime validation; verify object shape, valid `type`, timestamp format/calendar validity, and non-empty string `paymentRef`.
- **Exercise 7:** Normal lookup absence can use `Option`; invalid price parsing needs structured reasons so use `Result` with typed errors.
- **Exercise 8:** Union `{code:"INVALID_CURRENCY";currency:string}|{code:"NEGATIVE_PRICE"}|{code:"OVERFLOW"}`; switch on `error.code` with `assertNever`.
- **Exercise 9:** Two cases assigning the same variable without `break` overwrite the earlier value; replace with immediate `return` per case and test inputs matching the earlier case.
- **Exercise 10:** Mutable object literal properties widen to `string`; annotate `const event:OrderEvent={...}` or use `as const`.
- **Exercise 11:** `if(!result.ok) return showError(result.error); switch(result.value.tag){...}`.
- **Exercise 12:** Four valid cells: Draft+Submit, Submitted+Pay, Submitted+Cancel, Paid+Refund; the other 16 cells return errors.
- **Exercise 13:** `function evolve(state:OrderState,event:OrderEvent):Result<OrderState,DomainError>`; explicit data inputs keep the core pure and deterministic in tests.
- **Exercise 14:** Regex checks syntax shape only; February 30 does not exist on the calendar, requiring date parsing/round-trip verification.
- **Exercise 15:** Copy the array and each item, freezing appropriate objects; `Readonly` checks statically at compile time while `Object.freeze` guards frozen objects at runtime.
- **Exercise 16:** `OVERFLOW`, because the product exceeds `Number.MAX_SAFE_INTEGER`; never silently wrap or round to another monetary amount.
- **Exercise 17:** All three yield `INVALID_TRANSITION` per the lesson's matrix.
- **Exercise 18:** `Submitted` adds `totalCents` and `submittedAt`; `Paid` adds `paymentRef`/`paidAt`; `Refunded` retains `paymentRef` and adds `refundRef`/`refundedAt`.
- **Exercise 19:** This demo contract disallows cancelling after payment; changing it requires updating the matrix, transitions, variant fields, and tests (plus considering refunds/chargebacks).
- **Exercise 20:** Shells/providers need event/request IDs, persisted outcomes, versions/transactions, and idempotency handling. Exhaustive switches only dispatch whatever event enters the core.
- **Exercise 21:** `orderId` stays unchanged, old state stays unmodified, new state matches target variant, invalid events error cleanly; assert before/after `Draft` snapshots.
- **Exercise 22:** `const labels={admin:"...",editor:"...",viewer:"..."} satisfies Record<Role,string>;`; adding a new role flags a missing property error.
- **Exercise 23:** TypeScript relies on control-flow narrowing and erased runtime types; Rust enforces `match` exhaustiveness alongside ownership guarantees; Java 17 provides `sealed` + `instanceof` patterns, whereas standardized pattern `switch` requires Java 21.
- **Exercise 24:** State union and payload-specific event union; exhaustive match in core; `unknown` decoder; tests covering the full state×event matrix, errors, boundaries, and immutability. Transactions, payouts, retries, auth, and concurrency require the outer shell.

## Conclusion

**Pattern matching and exhaustive case handling** bring a foundational Functional Programming practice into daily design: **dispatch logic must mirror explicitly modeled data variants**, rather than relying on loosely coupled boolean flags and optional fields that can contradict one another. With **product types** and **sum types**, we define meaningful states; with **discriminated unions** and `switch`, we inspect each state; and with **`never`/`assertNever`**, the compiler flags missing handlers whenever the variant set expands.

At the same time, **compile-time exhaustiveness does not guarantee valid runtime inputs, sound business rules, deep immutability, or safe I/O**. External API payloads must be decoded, branch logic needs test oracles and invariant checks, and payments, database transactions, idempotency, and concurrency must be coordinated inside the imperative shell.

Start small with a focused union, write the variant transition matrix before coding, enforce `assertNever` on closed matches, and keep **data, errors, states, and transitions** explicit. The ultimate payoff is simple: **whenever a new case emerges, the system actively points to every decision site needing attention**, rather than falling into a silent default and breeding hard-to-trace bugs.
