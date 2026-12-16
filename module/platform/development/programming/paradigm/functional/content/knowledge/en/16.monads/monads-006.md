# Chaining Steps That May Lack a Value or Fail

## 1. The Problem: Not Every Step in a Computation Chain Yields a Result

In **Functional Programming**, we often build programs by **composing small functions**. If `f: A → B` and `g: B → C`, the expression `g(f(a))` expresses feeding the first step's result into the next step. However, many business operations are not guaranteed to produce a `B`:

- Looking up an account by ID may **not find one**.
- Reading an email from an account may find it **not provided**.
- Parsing a numeric string may be **invalid**.
- Checking inventory may be **rejected**.
- Calling a service may **fail** and require error details.

When a step returns `Option<B>` or `Result<B, E>`, the result is no longer a pure `B`. If the next step has type `B → Option<C>` or `B → Result<C, E>`, writing `g(f(a))` fails to type-check because `g` only knows how to handle `B`, not how to extract a value from a context.

A traditional style checks each result explicitly:

```ts
function findUsableEmail(
  rows: ReadonlyArray<{ id: string; email?: string }>,
  id: string,
): string | undefined {
  const customer = rows.find((row) => row.id === id);
  if (customer === undefined) return undefined;

  const email = customer.email;
  if (email === undefined) return undefined;

  const normalized = email.trim().toLowerCase();
  if (!normalized.includes("@")) return undefined;

  return normalized;
}
```

In short chains, `if` branches are very easy to follow. Yet as the number of steps grows, the logic "if there is no result, stop" or "if there is an error, forward the error" repeats in many places. **Monad** provides a chaining operation named **`flatMap`** or **`bind`** to express that common pattern.

```text
A ── f ──> M<B> ── flatMap(g) ──> M<C>
                 with g: B → M<C>

M can be a "possibly missing" context (Option),
or a "possibly failing" context (Result).
```

The central idea of this lesson is **chaining dependent steps without manually unwrapping the context and re-wrapping a new layer at every step**. The examples use TypeScript to make the model concrete; `Option` and `Result` are custom-defined since they are not built-in standard types in JavaScript/TypeScript.

## 2. Distinguishing `map`, `flatMap`, and `of`

A Functor provides `map` to transform a value already inside one context layer. A Monad adds a way to chain steps where **the callback itself also returns a context**.

| Operation | Callback type | Result type | Role |
| --- | --- | --- | --- |
| `map` | `A → B` | `M<A> → M<B>` | Transform value, preserve context |
| `flatMap` / `bind` | `A → M<B>` | `M<A> → M<B>` | Chain potentially missing/failing steps, avoid extra nesting |
| `of` / `pure` | Takes a value `A` | `A → M<A>` | Lift an ordinary value into context |

With `m = some(8)`:

```text
map(m, n => n * 2)
    = some(16)

map(m, n => some(n * 2))
    = some(some(16))      // Two Option layers.

flatMap(m, n => some(n * 2))
    = some(16)            // One Option layer.
```

If the callback returns `Option`, using `map` can produce `Option<Option<B>>`. If the goal is to chain steps within the same `Option` context, `flatMap` gives back `Option<B>`.

This is not a rule that "all nested types are wrong." A `Result<Option<A>, E>` value may need **two different layers** to distinguish "query failed" from "query succeeded with no record." `flatMap` chains steps **of the same context type**, whereas handling multiple nested context types requires a more explicit model.

## 3. Building `Option` and Chaining Potentially Missing Steps

### 3.1. Explicit Data Type

`Option<T>` represents a value that is **present** or **absent**:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}
```

`some(0)`, `some(false)`, `some("")` are still **present** values. This is why we should inspect the `kind` tag rather than using `if (value)`, which mistakes falsy data for absence.

### 3.2. Implementing `map` and `flatMap`

```ts
function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? some(f(option.value))
    : none;
}

function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>,
): Option<B> {
  return option.kind === "some"
    ? f(option.value)
    : none;
}
```

The difference is in the `some` branch: `mapOption` wraps the result with `some` because the callback returns `B`, while `flatMapOption` preserves **the callback's `Option` result directly**.

```ts
function halfIfEven(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none;
}

mapOption(some(8), halfIfEven);     // some(some(4))
flatMapOption(some(8), halfIfEven); // some(4)
flatMapOption(some(7), halfIfEven); // none
flatMapOption(none as Option<number>, halfIfEven); // none
```

When the input is `none`, `flatMapOption` **does not call** the callback. The missing result is preserved without forcing subsequent functions to know why it was missing.

### 3.3. Example: Customer → Email → Normalization

Suppose an application has a snapshot of validated customer data:

```ts
type Customer = Readonly<{
  id: string;
  email?: string;
}>;

const customers: ReadonlyArray<Customer> = [
  { id: "C-01", email: " CONTACT@EXAMPLE.COM " },
  { id: "C-02" },
];

function findCustomer(
  rows: ReadonlyArray<Customer>,
  id: string,
): Option<Customer> {
  const found = rows.find((customer) => customer.id === id);
  return found === undefined ? none : some(found);
}

function readEmail(customer: Customer): Option<string> {
  return customer.email === undefined
    ? none
    : some(customer.email);
}

function normalizeEmail(text: string): Option<string> {
  const email = text.trim().toLowerCase();
  // Illustrative rule, not a comprehensive email validator.
  const valid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  return valid ? some(email) : none;
}
```

Chaining the steps:

```ts
function lookupUsableEmail(
  rows: ReadonlyArray<Customer>,
  id: string,
): Option<string> {
  return flatMapOption(
    flatMapOption(findCustomer(rows, id), readEmail),
    normalizeEmail,
  );
}

lookupUsableEmail(customers, "C-01");
// some("contact@example.com")

lookupUsableEmail(customers, "C-02");
// none: customer has no email yet.

lookupUsableEmail(customers, "C-99");
// none: customer not found.
```

Each function only handles **input matching its own type**. `flatMapOption` takes responsibility for not calling the next step when no value is present.

```mermaid
flowchart TD
    A["findCustomer(id)"] --> B{"Customer found?"}
    B -->|No| X["none"]
    B -->|Yes| C["readEmail(customer)"]
    C --> D{"Email present?"}
    D -->|No| X
    D -->|Yes| E["normalizeEmail(email)"]
    E --> F{"Email usable?"}
    F -->|No| X
    F -->|Yes| G["some(normalized email)"]
```

`Option` fits when business logic only needs to know **whether a usable value exists**. The downside is that `none` does not distinguish a missing account, a missing email, and an invalid email. If you need to report exact messages to users, switch to `Result`.

### 3.4. When Is a Custom `Option` Unnecessary?

TypeScript already supports `T | undefined` and the `?.` operator; for short access chains, they are often clear enough. `Option` is useful when you want to turn "presence/absence" into a **consistent context** with `map`/`flatMap` and clear laws. Do not introduce an `Option` wrapper around every property access if it complicates code without improving the contract.

## 4. `Result`: Failing While Preserving the Reason

### 4.1. Declaring and Implementing Chaining

`Result<T, E>` has two branches: success with `T` or failure with `E`.

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return result.ok ? success(f(result.value)) : result;
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return result.ok ? f(result.value) : result;
}
```

Short example:

```ts
function requirePositive(n: number): Result<number, string> {
  return n > 0 ? success(n) : failure("not_positive");
}

function reciprocal(n: number): Result<number, string> {
  return n !== 0
    ? success(1 / n)
    : failure("division_by_zero");
}

flatMapResult(requirePositive(4), reciprocal);
// success(0.25)

flatMapResult(requirePositive(-4), reciprocal);
// failure("not_positive")
```

If the first step fails, `reciprocal` is not called. If it succeeds, the callback receives a `number`, not a `Result<number, string>`.

This `flatMapResult` function uses the same error type `E` across steps for clarity. FP libraries can support steps with different error types and unify `E1 | E2`. The chaining model does not change: errors are preserved until a dedicated recovery operation handles them.

## 5. Complete Example: Quoting with Multiple Failure Reasons

Let us use a chain: **validate request → find product → check stock → calculate price**. This is an example of pure business logic; catalog data is passed in rather than read from global variables or API calls.

### 5.1. Type Declarations

```ts
type Product = Readonly<{
  sku: string;
  priceVnd: number;
  available: number;
}>;

type PurchaseRequest = Readonly<{
  sku: string;
  quantity: number;
}>;

type Matched = Readonly<{
  request: PurchaseRequest;
  product: Product;
}>;

type Quote = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  totalVnd: number;
}>;

type QuoteError =
  | "invalid_sku"
  | "invalid_quantity"
  | "unknown_product"
  | "out_of_stock"
  | "invalid_price"
  | "network_error";

const catalog: ReadonlyArray<Product> = [
  { sku: "BOOK", priceVnd: 120_000, available: 5 },
  { sku: "PEN", priceVnd: 15_000, available: 20 },
];
```

### 5.2. Pure Functions by Single Responsibility

```ts
function validateRequest(
  request: PurchaseRequest,
): Result<PurchaseRequest, QuoteError> {
  if (!/^[A-Z0-9-]+$/.test(request.sku)) {
    return failure("invalid_sku");
  }

  if (
    !Number.isSafeInteger(request.quantity) ||
    request.quantity <= 0
  ) {
    return failure("invalid_quantity");
  }

  return success(request);
}

function findProduct(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Matched, QuoteError> {
  const product = products.find((item) => item.sku === request.sku);
  return product === undefined
    ? failure("unknown_product")
    : success({ request, product });
}

function ensureStock(match: Matched): Result<Matched, QuoteError> {
  return match.request.quantity <= match.product.available
    ? success(match)
    : failure("out_of_stock");
}

function makeQuote(match: Matched): Result<Quote, QuoteError> {
  const { request, product } = match;
  const totalVnd = product.priceVnd * request.quantity;

  if (
    !Number.isSafeInteger(product.priceVnd) ||
    product.priceVnd < 0 ||
    !Number.isSafeInteger(product.available) ||
    product.available < 0 ||
    !Number.isSafeInteger(totalVnd)
  ) {
    return failure("invalid_price");
  }

  return success({
    sku: product.sku,
    quantity: request.quantity,
    unitPriceVnd: product.priceVnd,
    totalVnd,
  });
}
```

Assume `catalog` is validated input data, SKUs are unique, and unit prices are in **integer VND**. The example checks `Number.isSafeInteger` to avoid exceeding the safe range of `number`. These operations handle **quote generation**; there is no actual stock reservation, inventory deduction, or payment collection yet.

### 5.3. Composing Steps with `flatMapResult`

```ts
function buildQuote(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Quote, QuoteError> {
  return flatMapResult(
    flatMapResult(
      flatMapResult(
        validateRequest(request),
        (validated) => findProduct(validated, products),
      ),
      ensureStock,
    ),
    makeQuote,
  );
}

buildQuote({ sku: "BOOK", quantity: 2 }, catalog);
// success({ sku: "BOOK", quantity: 2,
//   unitPriceVnd: 120000, totalVnd: 240000 })

buildQuote({ sku: "BOOK", quantity: 9 }, catalog);
// failure("out_of_stock")

buildQuote({ sku: "MISSING", quantity: 1 }, catalog);
// failure("unknown_product")

buildQuote({ sku: "BOOK", quantity: 0 }, catalog);
// failure("invalid_quantity")
```

Diagram:

```text
PurchaseRequest
      |
      v
validateRequest    -- invalid_sku/invalid_quantity --> Error Result
      |
      v
findProduct        -- unknown_product -------------> Error Result
      |
      v
ensureStock        -- out_of_stock ----------------> Error Result
      |
      v
makeQuote          -- invalid_price ---------------> Error Result
      |
      v
Result<Quote, QuoteError>
```

If any step returns `failure`, subsequent callbacks in the `flatMapResult` chain are not called. The first error is propagated to the final result. This is **fail-fast** behavior, appropriate because later steps require valid data from earlier steps.

### 5.4. Writing Explicit Checks Is Still Valid

Monad is a composition model, not a ban on `if`:

```ts
function buildQuoteExplicit(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Quote, QuoteError> {
  const validated = validateRequest(request);
  if (!validated.ok) return validated;

  const matched = findProduct(validated.value, products);
  if (!matched.ok) return matched;

  const stocked = ensureStock(matched.value);
  if (!stocked.ok) return stocked;

  return makeQuote(stocked.value);
}
```

Both versions express the same short-circuiting policy. A `flatMap` chain is useful when you want to reuse the chaining pattern; explicit checks can be easier to read when multiple intermediate values matter. Choose the style for **contract clarity**, not based on line count.

## 6. Monad Laws: Chaining Must Preserve Meaning

A Monad is defined by lifting a value into context and chaining, together with **three laws**. The laws help explain why we can change a pipeline's structure without changing its result under an **appropriate equivalence relation**.

Suppose `m: M<A>`, `f: A → M<B>`, `g: B → M<C>`.

### 6.1. Left Identity

```text
flatMap(of(a), f) = f(a)
```

Lifting value `a` into context and chaining `f` is equivalent to calling `f` immediately:

```ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none;

flatMapOption(some(3), f); // some(4)
f(3);                      // some(4)
```

`some` is `Option`'s `of`; `success` is `Result`'s `of`.

### 6.2. Right Identity

```text
flatMap(m, of) = m
```

A step that merely re-wraps the value without transforming it does not alter the chain's meaning:

```ts
flatMapOption(some(3), some); // some(3)
flatMapOption(none, some);    // none
```

Resulting arrays/objects may be new references. Equality here means **equivalence in content and contextual behavior**, not necessarily `Object.is(...) === true`.

### 6.3. Associativity

```text
flatMap(flatMap(m, f), g)
    =
flatMap(m, a => flatMap(f(a), g))
```

Changing parenthesization does not change the order of executing `f` then `g`:

```ts
const half = (n: number): Option<number> =>
  n % 2 === 0 ? some(n / 2) : none;

const label = (n: number): Option<string> =>
  some("value=" + n);

const start: Option<number> = some(8);

const left = flatMapOption(
  flatMapOption(start, half),
  label,
);

const right = flatMapOption(
  start,
  (n) => flatMapOption(half(n), label),
);

// Both: some("value=4")
```

**Associativity is not commutativity.** We can regroup steps, but we may not arbitrarily swap the order of **checking stock** and **generating the quote**, especially when business logic or types depend on earlier outputs.

### 6.4. Why Do the Laws Have Limits in Real Programs?

The laws apply when the semantics of `M` are well defined. For pure, terminating, well-typed functions, they give a basis for refactoring. However, if callbacks read clocks, write logs, mutate shared variables, throw exceptions outside `Result`, or return Promises with custom scheduling, observations such as **side-effect order, error timing, and object identity** can differ.

Monad does not automatically make callbacks pure. Nor are the laws a license to reorder arbitrary effectful actions.

## 7. Why Can `map` Be Built from `flatMap`?

A typical Monad also has a Functor structure. `map` can be defined via `flatMap` and the context-lifting operation:

```text
map(m, f) = flatMap(m, x => of(f(x)))
```

Example:

```ts
function mapOptionUsingBind<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return flatMapOption(option, (value) => some(f(value)));
}

mapOptionUsingBind(some(7), (n) => n * 3);
// some(21)
```

If the callback returns a plain value `B`, **`map` remains the clearer way to write it**. `flatMap` earns its keep when the callback directly returns a contextual result `M<B>`.

This distinction helps avoid misusing abstract terms: start from **the callback's type** and **the result contract**, then choose the corresponding chaining operation.

## 8. `Option` and `Result` Have Different Meanings

Both can short-circuit a chain, yet the information they retain differs:

| Result type | Information represented |
| --- | --- |
| `some(customer)` | Customer exists |
| `none` | No value, without indicating the cause |
| `success(customer)` | Succeeded with customer |
| `failure("not_found")` | Failed, with a reason |
| `Result<Option<Customer>, E>` | Can fail; even when succeeding, may still not find one |

If you need to attach an error to a `none`, convert intentionally:

```ts
function optionToResult<A, E>(
  option: Option<A>,
  ifNone: E,
): Result<A, E> {
  return option.kind === "some"
    ? success(option.value)
    : failure(ifNone);
}

const result = optionToResult(
  findCustomer(customers, "C-99"),
  "customer_not_found",
);
// failure("customer_not_found")
```

This conversion is only semantically sound when the caller **knows the reason for absence** or has the authority to apply a policy treating absence as error `ifNone`. If the original `none` collapsed multiple causes, attaching a specific error code can produce misleading messages.

### 8.1. `Result<Option<A>, E>` Is Not `Option<Result<A, E>>`

```text
Result<Option<Customer>, E>

success(some(customer)) : query succeeded, data present
success(none)           : query succeeded, not found
failure(e)              : query failed


Option<Result<Customer, E>>

some(success(customer)) : result present, succeeded
some(failure(e))        : result present, failed
none                    : no result to inspect
```

The outer wrapper determines **which behavior takes priority**. `map` and `flatMap` on one layer do not automatically swap two different layers; that requires an additional context-conversion rule. In software design, choose the type that accurately represents business states before writing the pipeline.

## 9. Fail-Fast Differs from Collecting All Errors

In a dependent chain, one error leaves later steps without valid input. `Result` with `flatMap` typically fits because it is **fail-fast**.

However, when validating multiple **independent** fields of a form, the UI usually needs to display **all errors** at once:

```text
validateName     -> "name_required"
validateEmail    -> "email_invalid"
validatePassword -> "password_too_short"

Fail-fast Result:
  usually returns only the first error.

Accumulating Validation:
  can return a list of all three errors.
```

If independent checks must all run, an accumulating **Validation** structure using Applicative and an error-combining operation (such as list concatenation) can be used. Not every Applicative accumulates errors; the **instance and combining operation** determine that behavior.

A sequential `flatMapResult` chain does not automatically become a tool for collecting all errors. This reflects the nature of **data dependency**: a later step only runs when the earlier step provides a usable value.

## 10. `Promise` and Asynchronous Chains: Do Not Confuse Two Error Channels

JavaScript's `Promise.then` has chaining behavior close to `flatMap` intuition. When a callback returns a Promise, `then` adopts the returned Promise's state instead of leaving nested Promises:

```ts
function loadNumber(): Promise<number> {
  return Promise.resolve(10);
}

function doubleAsync(n: number): Promise<number> {
  return Promise.resolve(n * 2);
}

const task = loadNumber().then(doubleAsync);
// Promise<number> resolving to 20.
```

However, `Promise` has its own rules for scheduling, thenables, exceptions, and rejections. It is also **not synonymous with lazy evaluation**: calling a Promise-returning function can start the task immediately. When applying Monad terminology to Promises, choose an appropriate observation model and avoid treating all runtime details as identical to a pure Monad.

Distinguish two forms of failure:

```ts
const businessFailure: Promise<Result<number, QuoteError>> =
  Promise.resolve(failure("unknown_product"));

const networkFailure: Promise<Result<number, QuoteError>> =
  Promise.reject(new Error("network failure"));
```

`businessFailure` is a Promise **fulfilled** with a failed `Result` value; `networkFailure` is a **rejected** Promise and no `Result` is passed to the success callback. `flatMapResult` does not catch Promise rejections on its own.

### 10.1. Separating Side Effects at the Boundary

An application can accept a repository as a dependency of the orchestration layer:

```ts
type ProductRepository = Readonly<{
  load: (sku: string) => Promise<Product | undefined>;
}>;
```

Then validate the request, call the repository, and apply pure business functions:

```ts
async function quoteFromRepository(
  request: PurchaseRequest,
  repo: ProductRepository,
): Promise<Result<Quote, QuoteError>> {
  const checked = validateRequest(request);
  if (!checked.ok) return checked;

  try {
    const product = await repo.load(checked.value.sku);

    if (product === undefined) {
      return failure("unknown_product");
    }

    const matched: Matched = {
      request: checked.value,
      product,
    };

    return flatMapResult(ensureStock(matched), makeQuote);
  } catch {
    return failure("network_error");
  }
}
```

`quoteFromRepository` is impure because it performs I/O. `validateRequest`, `ensureStock`, and `makeQuote` can be tested independently with fixed data. This is the **functional core, imperative shell** pattern: business decisions live in pure functions, while external interactions live in the orchestration layer.

In real systems, `catch` should distinguish expected errors (timeouts, connection failures) from programming bugs, with proper logging/retry mechanisms; reading inventory on a snapshot also does not replace transactions and concurrency locks when actually placing an order. Monads do not automatically manage idempotency or rollbacks.

## 11. Multiple Elements: `traverse`/`sequence` Is a Different Problem

Suppose we have an array of strings, each of which might fail to parse:

```ts
function parsePositiveInt(text: string): Result<number, string> {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? success(n)
    : failure("invalid_positive_integer");
}

const each = ["2", "5", "bad"].map(parsePositiveInt);
// Array<Result<number, string>>
```

`map` yields an **array of Results**. If we want the outcome to be **one Result containing the whole array**, we need an operation that collects results under a defined policy, such as fail-fast `traverse`:

```ts
function traverseResultArray<A, B, E>(
  items: ReadonlyArray<A>,
  f: (value: A) => Result<B, E>,
): Result<ReadonlyArray<B>, E> {
  const output: B[] = [];

  for (const item of items) {
    const mapped = f(item);
    if (!mapped.ok) return mapped;
    output.push(mapped.value);
  }

  return success(output);
}

traverseResultArray(["2", "5"], parsePositiveInt);
// success([2, 5])

traverseResultArray(["2", "bad", "5"], parsePositiveInt);
// failure("invalid_positive_integer")

traverseResultArray([], parsePositiveInt);
// success([])
```

`traverseResultArray` converts `Array<A>` into `Result<Array<B>, E>` when the callback has type `A → Result<B, E>`. If we already have `Array<Result<A,E>>`, the corresponding `sequence` operation converts it into `Result<Array<A>,E>`.

Differences:

- **`flatMap`:** chains dependent steps within a single context.
- **`traverse`:** applies a contextual transformation across multiple elements and collects the results.
- **`sequence`:** collects already-contextual values into a single contextual structure.

With pure, terminating callbacks, the `traverse` version above yields the same result as `sequence(items.map(f))`. However, `items.map(f)` evaluates **all** callbacks before `sequence` processes them, whereas `traverseResultArray` can stop at the first error. When callbacks have effects or may not terminate, differences in execution timing must be considered.

## 12. When Is a Monad Chain Considered Pure?

`flatMap` is a **composition style**, not a tool that automatically eliminates side effects. The following example uses a callback with hidden state:

```ts
let counter = 0;

const observed = flatMapOption(some(5), (n) => {
  counter += 1; // Side effect: mutates external variable.
  return some(n + counter);
});
```

With this callback, re-running can change the result. That makes algebraic-law refactorings hard to justify in pure-function terms.

A controlled approach:

1. Pass required inputs as parameters instead of reading hidden variables.
2. Represent changing state as immutable values, returning a new state when appropriate.
3. Place I/O, time, randomness, and transactions in the orchestration layer or a well-defined effect abstraction.
4. When applying Monad laws, specify **which equivalence** must be preserved: value, error, side-effect order, execution timing, or reference identity.

In real programs, Monadic types can be combined with procedures, loops, and objects. The goal is **clear and testable contracts**, not eliminating every `if` statement.

## 13. Common Design Mistakes

### Mistake 1 — `map` Unintentionally Returning a Nested Context

```ts
mapOption(some(8), halfIfEven);     // Option<Option<number>>
flatMapOption(some(8), halfIfEven); // Option<number>
```

Choose `flatMap` if the next step truly is `A → Option<B>` and you want to continue in **a single `Option` layer**.

### Mistake 2 — Losing the Failure Reason

Turning every `Result.err` into `none` prevents the application from distinguishing "not found" from "unauthorized" or "connection lost." Only discard error information when business logic allows it and there is an explicit conversion step.

### Mistake 3 — Using Falsy Values to Signal Missing Results

`0`, `false`, and `""` can still be valid. Check `kind` or `ok` to distinguish the status layer from the payload.

### Mistake 4 — Assuming `flatMapResult` Catches Exceptions Automatically

If a callback executes `throw`, the error follows the exception mechanism. `flatMapResult` only handles **returned `Result` values**. Converting exceptions into `failure` must be placed at an appropriate boundary.

### Mistake 5 — Assuming Monads Guarantee Transactions

An error returned after submitting a payment does not automatically issue a refund; a retry does not automatically prevent duplicate transactions. You need dedicated idempotency, transactions, locks, and error policies.

### Mistake 6 — Reordering Steps Because of Associativity

Associativity only permits **changing grouping**, preserving execution order. You cannot move price calculation before input validation, or swap any two callbacks that have dependencies and side effects.

### Mistake 7 — Over-abstracting Too Deeply

TypeScript does not directly support higher-kinded types like some FP-first languages. Explicitly named functions like `flatMapOption`/`flatMapResult` can be a better fit than a heavy abstraction framework if the application scope is modest.

## 14. Testing the Happy Path and Every Failure Point

For `buildQuote`, test the following cases:

| Input | Expected result |
| --- | --- |
| `{ sku: "BOOK", quantity: 2 }` | Success, total `240000 VND` |
| `{ sku: "BOOK", quantity: 0 }` | Error `invalid_quantity` |
| `{ sku: "MISSING", quantity: 1 }` | Error `unknown_product` |
| `{ sku: "BOOK", quantity: 9 }` | Error `out_of_stock` |
| Product with negative price or exceeding safe integer range | Error `invalid_price` |

Properties to verify:

- **No input mutation:** `request` and `catalog` remain unchanged after each call.
- **Determinism:** identical valid data and fixed catalog produce identical results.
- **Short-circuiting:** when an error occurs, callbacks for subsequent steps do not run.
- **Error preservation:** the failure reason passes through steps unless a recovery function handles it.
- **Monad laws:** on sample values, left identity, right identity, and associativity hold by **content**.
- **Business invariants:** total amount is a non-negative safe integer computed accurately from price and quantity.

For `some` and `Result` objects, check content with **deep equality**, rather than using `===` to compare structurally identical values that may differ in reference.

## 15. Practice Exercises with Guided Solutions

### Exercise 1 — Chaining Three `Option` Steps

From `customers`, write a pipeline that finds a customer, gets their email, and normalizes it. Run with IDs `"C-01"`, `"C-02"`, and `"C-99"`. Explain why the last two cases both return `none` and when to switch to `Result`.

### Exercise 2 — Comparing `map` and `flatMap`

Given `x = some(8)` and `f = halfIfEven`. Predict the types/results of `mapOption(x, f)` and `flatMapOption(x, f)`. If `x = none`, is `f` called?

Answer: `some(some(4))`, `some(4)`; for `none`, the callback does not run in either operation.

### Exercise 3 — Preserving Specific Errors

Create three purchase requests: unknown SKU, invalid quantity, and exceeding stock. Identify which step raises the error, which steps are skipped, and which error reaches the final result.

### Exercise 4 — Verifying Monad Laws

With `m = some(8)`, `f = halfIfEven`, and `g(n) = some("value=" + n)`, compare:

```ts
const m: Option<number> = some(8);
const g = (n: number): Option<string> => some("value=" + n);

const left = flatMapOption(
  flatMapOption(m, halfIfEven),
  g,
);

const right = flatMapOption(
  m,
  (n) => flatMapOption(halfIfEven(n), g),
);

// Both: some("value=4")
```

Explain why the two sides only change **grouping**, not order.

### Exercise 5 — All Form Errors

A form has three independently validated fields that are all invalid. Does fail-fast `flatMapResult` return all three errors? Design a `Validation` type or an error-collecting accumulator containing field name, error code, and message.

### Exercise 6 — `Promise` and `Result`

Distinguish `Promise.resolve(failure("unknown_product"))` from `Promise.reject(new Error("network"))`. Why does `flatMapResult` alone not handle a rejected Promise?

### Exercise 7 — From Quote to Actual Order Placement

Design a flow including loading authoritative prices, validating the request, checking stock, reserving stock, charging payment, and saving the order. Clearly specify which steps are pure functions, which are I/O, which ordering is mandatory, and which mechanisms are required for retries or rollbacks.

### Self-Assessment Questions

1. How do callback return types differ between `map` and `flatMap`?
2. Why does `flatMap` avoid `Option<Option<A>>` when chaining an Option-returning step?
3. When does `Option` carry insufficient information for business needs?
4. How does handling expected errors with `Result` differ from `throw`?
5. What refactorings do the three Monad laws enable, and what changes do they prohibit?
6. Why do quote-calculation steps still have an order even if all of them can be pure functions?
7. Why does error-accumulating Validation require a different combining operation than a fail-fast `Result` chain?
8. How can `Promise` and `Result` represent two separate failure channels?
9. How does `traverse` differ from `flatMap` when working with lists?
10. Which side effects must still be managed even when a pipeline uses Monads?

## 16. From Chaining to Application Design

The central model of this lesson is:

```text
f : A → M<B>
g : B → M<C>

M<A> ── flatMap(f) ──> M<B> ── flatMap(g) ──> M<C>
```

For `Option`, `M` means **a value may be missing**. For `Result`, `M` means **success or failure with a reason**. `flatMap` carries that context across a dependent chain, and the Monad laws ensure chaining groupings remain consistent under the chosen equivalence model.

What matters when applying Functional Programming is **identifying the exact states to represent**, **business ordering**, **the type of each step**, and **side-effect boundaries**. When these factors are clear, `map`, `flatMap`, `Result`, and `Option` help organize potentially absent or failing flows into small, testable, and explainable functions.
