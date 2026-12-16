# Combining Multiple Contexts and Recognizing Emerging Complexity

In functional programming, a computation rarely returns just a plain value of type `T`. Reading configuration can fail, lookups may find no data, service calls can be asynchronous, and a workflow may need to pass a configuration environment or state across multiple steps. These characteristics are commonly modeled as **computational contexts**:

- `Option<T>`: either holds a value `T` or holds none.
- `Result<E, T>` / `Either<E, T>`: either succeeds with `T` or fails with error `E`.
- `Task<T>`: describes a task that can be executed to produce `T`, usually asynchronously.
- `Reader<R, T>`: a computation requiring an environment `R` to produce `T`.
- `State<S, T>`: a computation taking and returning a state `S` together with a result `T`.

As software grows, these contexts often appear **together**, such as `Task<Result<Error, Option<User>>>`: an asynchronous task can fail and, even when succeeding, might still find no user. At that point, understanding each Monad in isolation is **not enough**. We must also reason about **the ordering of context layers**, how steps compose, failure paths, side effects, task cancellation, and abstraction costs.

This lesson explains how to read and combine multiple contexts, especially why **you cannot simply compose two arbitrary Monads and automatically obtain a new Monad**. We use TypeScript to express the examples while connecting to the concept of **Monad transformers** in languages and libraries with stronger functional support.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `map`, `flatMap`/`bind`, and `flatten` within a single context, and recognize when a result nests an extra context layer.
2. Analyze the meanings of `Result<Option<T>, E>`, `Option<Result<E, T>>`, and `Task<Result<E, T>>`; avoid confusing "no data", "business error", and rejected Promises.
3. Write helpers combining asynchronous operations with typed errors without repeating check branches at every step.
4. Explain the ideas behind `OptionT`/`MaybeT`, `ExceptT`, `ReaderT`, and `StateT`, and why layer ordering can change semantics.
5. Recognize the complexity introduced by stacking multiple effects: branch counts, error types, side-effect order, generic types, debuggability, performance, and testing.
6. Choose practical ways to organize processing flows: using a unified context, using transformers in a controlled manner, or handling explicitly at boundaries.

## 1. What Does a Monad Solve When There Is Only One Context?

Given a single context `M<A>`, `map` applies an ordinary function `A → B` while keeping the context:

\[
\mathrm{map}: M(A)\times(A\rightarrow B)\rightarrow M(B).
\]

If the next computation **itself returns a contextual value**, i.e., a function of the form `A → M<B>`, using `map` creates an extra layer:

```text
M<A> --map(A -> M<B>)--> M<M<B>>
```

Monad provides `flatMap`, also called `bind`/`chain`, to **compose by dependency** without keeping a redundant nested layer:

\[
\mathrm{flatMap}: M(A)\times(A\rightarrow M(B))\rightarrow M(B).
\]

Importantly, the next computation can **depend on the value of the previous computation**. With `Option`, if there is no value, the next callback is typically not called; with fail-fast `Result`, if there is an error, the flow typically stops at that error.

### Example: Two Checks with `Result`

```ts
type Result<E, A> =
  | Readonly<{ tag: 'ok'; value: A }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, A>(value: A): Result<E, A> => ({
  tag: 'ok',
  value,
});

const err = <E, A>(error: E): Result<E, A> => ({
  tag: 'err',
  error,
});

function mapResult<E, A, B>(
  result: Result<E, A>,
  f: (value: A) => B,
): Result<E, B> {
  return result.tag === 'ok'
    ? ok<E, B>(f(result.value))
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

Two fallible functions can be composed without producing `Result<E, Result<E, B>>`:

```ts
type ErrorCode = 'EMPTY' | 'NOT_INTEGER' | 'NOT_POSITIVE';

function parseInteger(raw: string): Result<ErrorCode, number> {
  if (raw.trim() === '') return err<ErrorCode, number>('EMPTY');

  const value = Number(raw);
  return Number.isSafeInteger(value)
    ? ok<ErrorCode, number>(value)
    : err<ErrorCode, number>('NOT_INTEGER');
}

function requirePositive(value: number): Result<ErrorCode, number> {
  return value > 0
    ? ok<ErrorCode, number>(value)
    : err<ErrorCode, number>('NOT_POSITIVE');
}

const parsed = parseInteger('42');
const validNumber = flatMapResult(parsed, requirePositive);
// { tag: 'ok', value: 42 }

flatMapResult(parseInteger('-5'), requirePositive);
// { tag: 'err', error: 'NOT_POSITIVE' }

flatMapResult(parseInteger('abc'), requirePositive);
// { tag: 'err', error: 'NOT_INTEGER' }
```

Here `requirePositive` only runs when `parseInteger` succeeds. The callback inside `flatMapResult` does not need to handle the `err` branch of the previous computation itself.

**Careful distinction:** `Result` in this example is a **pure** data type; there is no I/O or Promise. Monad itself is not another name for "asynchronous."

## 2. What States Coexist When We Say "Multiple Contexts"?

A nested type like:

```ts
type Option<A> =
  | Readonly<{ tag: 'some'; value: A }>
  | Readonly<{ tag: 'none' }>;

type User = Readonly<{
  id: number;
  name: string;
}>;

type DomainError = Readonly<{
  code: 'INVALID_ID' | 'DB_UNAVAILABLE';
  message: string;
}>;

type LookupResult = Promise<Result<DomainError, Option<User>>>;
```

carries **three layers of meaning**:

1. `Promise`: obtaining the result is asynchronous; in JavaScript, the underlying operation may already have started when the Promise was created.
2. `Result<DomainError, ...>`: the operation returns either success or a **typed application error**.
3. `Option<User>`: even when the operation succeeds, the requested user might **not exist**.

Observable cases:

| Case | Modeled result | Meaning |
| --- | --- | --- |
| User found | Promise fulfilled with `ok(some(user))` | Success with data |
| User not found | Promise fulfilled with `ok(none)` | Query completed validly, no record exists |
| Service returned business error | Promise fulfilled with `err(domainError)` | Failure captured into the `Result` type |
| Promise rejected | Rejected Promise | Failure **outside** the `Result` channel, e.g., unhandled exception, bug, or unconverted I/O failure |
| Promise not yet settled | Pending Promise | Outcome unknown yet; may need timeout/cancellation via API |

**Do not collapse "not found", "error", and "rejected" into one branch when they require different business policies.** For example, not found might return HTTP 404, while losing database connectivity may require retries and incident logging.

### Context Layer Ordering Is Not Mere Syntax

Compare:

```ts
type A = Result<DomainError, Option<User>>;
type B = Option<Result<DomainError, User>>;
```

In `A`, we can distinguish an **explicit error** from a **successful query with no data**. In `B`, the entire check result may **not exist**, even before knowing success or error. Both can express various scenarios, yet **conditional branching and missing-data policies** differ.

A sharper example of context non-commutativity:

```text
Result<E, Array<A>>   // Either one overall error, or a list of A.
Array<Result<E, A>>   // A list of individual results, each element may fail.
```

In the second type, three elements can succeed, fail, and succeed respectively. The first type does not directly retain a list where each element carries its own error, unless an error representation holding detailed per-item info is chosen. Thus **swapping context layer positions changes the result model**.

## 3. Why Can't We Automatically Take Each Layer's `flatMap` to Merge Everything?

Suppose we have `Option<Result<E, A>>` and an ordinary function `f: A → B`. `mapOption` at the outer layer only brings the callback to the **`Result<E, A>` value**, without opening the `Result` layer to reach `A`. To turn it into `Option<Result<E, B>>`, we must map inside the inner layer as well:

```text
Option<Result<E, A>>
    -- mapOption(r => mapResult(r, f)) -->
Option<Result<E, B>>
```

If the next function has type `g: A → Result<E, B>`, using `mapResult(r, g)` on the inner layer produces `Result<E, Result<E, B>>`. Then we need **`flatMapResult(r, g)` on the inner layer**, followed by `mapOption` on the outer layer:

```text
Option<Result<E, A>>
    -- mapOption(r => flatMapResult(r, g)) -->
Option<Result<E, B>>
```

When the next function also returns **another context**, such as `A → Option<Result<E, B>>`, we need an explicit policy to combine `none` and `err` branches. Individual `flatMapOption` and `flatMapResult` operations alone do not specify:

- Should `none` halt the entire workflow?
- Should an application error become `none`, or always remain a distinct error?
- May asynchronous tasks start before knowing the previous step succeeded?
- When state is present, are updates before an error kept or discarded?

Algebraically, **the composition of two arbitrary Monads does not automatically form a Monad for every combination**. Additional structure or lawful interaction rules between the two layers are required. A suitable *distributive law* is one theoretical condition under which two Monads compose, yet it does not exist automatically for every pair.

In practice, there are three common approaches:

1. **Unwrap each layer and handle explicitly** at boundaries, then re-wrap to the desired type.
2. **Define a dedicated combined context**, such as `TaskResult<E, A> = () => Promise<Result<E, A>>`, with matching `map`/`flatMap`.
3. **Use Monad transformers** from a library/language to stack effects systematically, if that complexity is truly warranted.

## 4. Building a Combined Context: `TaskResult<E, A>`

In JavaScript, `Promise<Result<E, A>>` represents an asynchronous task **already created or running**. To describe an **unstarted task**, we can use a thunk:

```ts
type TaskResult<E, A> = () => Promise<Result<E, A>>;
```

This is a "recipe for running a task." Only when `task()` is invoked does the task body run. This helps control **when an operation starts** and build conditional flows.

### 4.1. Lifting a Pure Value into the Context

```ts
function taskOf<E, A>(value: A): TaskResult<E, A> {
  return async () => ok<E, A>(value);
}

function taskFromResult<E, A>(
  result: Result<E, A>,
): TaskResult<E, A> {
  return async () => result;
}
```

`taskOf` serves as `pure` for this context: representing a task needing no I/O that always resolves with a success value. `taskFromResult` lifts an existing `Result` into the task layer, even if that result is an error.

### 4.2. Mapping Over the Success Value

```ts
function mapTaskResult<E, A, B>(
  task: TaskResult<E, A>,
  f: (value: A) => B,
): TaskResult<E, B> {
  return async () => mapResult(await task(), f);
}
```

`mapTaskResult` preserves error and async semantics while transforming only the **success value**; it does not run `f` when the task returns `err`. Furthermore, because it returns a `() => Promise<...>`, it does not run the task merely by building the pipeline.

### 4.3. Chaining Dependent Steps with `flatMap`

```ts
function flatMapTaskResult<E, A, B>(
  task: TaskResult<E, A>,
  next: (value: A) => TaskResult<E, B>,
): TaskResult<E, B> {
  return async () => {
    const result = await task();

    if (result.tag === 'err') {
      return err<E, B>(result.error);
    }

    return next(result.value)();
  };
}
```

`flatMapTaskResult` performs three steps:

1. Invoke and await the previous task.
2. If `err` is received, return that error, **without calling `next`**.
3. If `ok(value)` is received, use `value` to **select/create the next task**, then execute it.

This is a **fail-fast** and **dependency-sequential** mechanism. It does not automatically run in parallel, retry, or convert Promise rejections into `Result`. Those require separate design.

### 4.4. Complete Example: Reading a Profile by Identifier

We have two stages: parse an input ID into a positive integer, then query the user. Querying can only happen when the ID is valid:

```ts
type Profile = Readonly<{
  displayName: string;
}>;

function parseUserId(raw: string): Result<DomainError, number> {
  const value = Number(raw);
  const valid =
    raw.trim() !== '' &&
    Number.isSafeInteger(value) &&
    value > 0;

  return valid
    ? ok<DomainError, number>(value)
    : err<DomainError, number>({
        code: 'INVALID_ID',
        message: 'Mã người dùng phải là số nguyên dương hợp lệ',
      });
}

type UserRepository = Readonly<{
  findById: (id: number) => Promise<Result<DomainError, User>>;
}>;

function loadProfile(
  rawId: string,
  repository: UserRepository,
): TaskResult<DomainError, Profile> {
  const parsedTask = taskFromResult(parseUserId(rawId));

  return flatMapTaskResult(parsedTask, (id) =>
    mapTaskResult(
      () => repository.findById(id),
      (user): Profile => ({ displayName: user.name }),
    ),
  );
}

// Only constructs TaskResult, does not call repository yet.
// const task = loadProfile('42', repository);
// const result = await task();  // Only now runs the query if ID is valid.
```

The pure computations are `parseUserId` and constructing `Profile`. Side effects reside in `repository.findById`. If the ID is invalid, `flatMapTaskResult` neither creates nor runs the query task; if the repository returns `err`, the error is preserved.

**Example limitation:** `UserRepository.findById` is typed to return `Result`, yet can still **throw exceptions or return a rejected Promise** at the JavaScript level. If you want only a single `DomainError` channel, normalize exceptions/Promise rejections at the **repository boundary** rather than assuming TypeScript types cover every runtime failure.

## 5. Three Channels of "No Value Received": Missing Data, Typed Error, Runtime Error

A real pipeline can distinguish:

```text
Task<Result<E, Option<A>>>
          |
          +-- Task incomplete / cancelled / rejected
          |
          +-- Result err(e): normalized business/infrastructure error
          |
          +-- Result ok(None): succeeded, but no A exists
          |
          +-- Result ok(Some(a)): A is present
```

Lookup data example:

```ts
type MaybeUser = Option<User>;
type LookupTask = TaskResult<DomainError, MaybeUser>;

function renderLookup(result: Result<DomainError, MaybeUser>): string {
  if (result.tag === 'err') {
    return 'Không thể tra cứu: ' + result.error.message;
  }

  if (result.value.tag === 'none') {
    return 'Không tìm thấy người dùng';
  }

  return 'Xin chào ' + result.value.value.name;
}
```

In this example, `renderLookup` is a pure computation: it only converts a structured result into a string. Calling the repository, choosing HTTP status codes, logging, and sending responses still belong to the outer orchestration layer.

**Do not use one generic `null` for all situations.** "Does not exist" may be a valid outcome; "database unreachable" requires operational handling. Choosing the right types makes cases explicit in function signatures and tests.

### Transforming Only the `Option` Layer Inside `Result`

A value of type `Result<E, Option<A>>` cannot be passed directly to `mapOption`. We must map across **two layers**:

```ts
const some = <A>(value: A): Option<A> => ({
  tag: 'some',
  value,
});

const none = <A>(): Option<A> => ({ tag: 'none' });

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === 'some'
    ? some(f(option.value))
    : none();
}

function mapOptionalResult<E, A, B>(
  input: Result<E, Option<A>>,
  f: (value: A) => B,
): Result<E, Option<B>> {
  return mapResult(input, (option) => mapOption(option, f));
}

const found: Result<DomainError, Option<User>> =
  ok<DomainError, Option<User>>(
    some({ id: 42, name: 'An' }),
  );

const nameResult = mapOptionalResult(found, (user) => user.name);
// { tag: 'ok', value: { tag: 'some', value: 'An' } }
```

There is no magic `flatten` here that erases every layer. The result remains `Result<E, Option<B>>` because **we want to retain both meanings**: success/failure and presence/absence of data.

## 6. Monad Transformers: A Way to Organize Multi-Layer Chaining

In strongly typed functional programming, **Monad transformers** provide structures and operations to layer one effect on top of a base Monad. Common forms, written in traditional Haskell type notation, include:

| Transformer | Approximate shape | Purpose |
| --- | --- | --- |
| `MaybeT m a` | `m (Maybe a)` | Add possible absence on top of base `m` |
| `ExceptT e m a` | `m (Either e a)` | Add typed errors on top of base `m` |
| `ReaderT r m a` | `r -> m a` | Add readable environment dependency |
| `StateT s m a` | `s -> m (a, s)` | Add state threading across steps |
| `WriterT w m a` | `m (a, w)` | Add accumulated value, typically requiring `Monoid w` |

The symbol `m` is an existing **base Monad**. Transformers typically provide `lift` operations to **bring a computation from the base Monad into the multi-layer context**. Libraries may name or organize APIs differently.

Conceptual example:

```haskell
-- ExceptT Error IO User can be viewed as IO (Either Error User)
-- while receiving operations to compose errors and I/O at one abstraction level.

type App a = ExceptT AppError IO a
```

The TypeScript `TaskResult<E, A>` in the previous section can be viewed as **a specialized variant of "typed errors layered over an asynchronous task"**. It avoids repeating `err` checks, yet is not a general transformer framework and does not automatically carry verified instances or laws.

### 6.1. The Role of `lift`

Suppose we already have a computation `m A`, while the current function works in `ExceptT E m A`. We need to bring that computation **without typed errors** into the error-aware context:

```text
lift : m A -> ExceptT E m A
```

In our hand-written task version, `taskOf` and `taskFromResult` illustrate *lifting a value or result into context*, yet **are not the general `lift` signature of a transformer**. Given an existing `Task<A> = () => Promise<A>`, a specialized lift can be written as:

```ts
type Task<A> = () => Promise<A>;

function liftTask<E, A>(task: Task<A>): TaskResult<E, A> {
  return async () => ok<E, A>(await task());
}
```

Because `liftTask` does not catch Promise rejections, it only lifts the **success path** into `Result`; if the task rejects, the outer Promise still rejects. Turning runtime errors into `E` requires an error-handling function at the boundary, with an **intentional error-classification rule**.

### 6.2. Why Transformers Are Not a "Free" Addition

When stacking another effect layer, the program must determine:

- **Layer ordering:** which effect is outer, which is inner.
- **Lifting:** which layer receives pure work, environment reads, logs, or failures.
- **Error rules:** which errors halt the workflow, which accumulate, and which are translated.
- **Effect semantics:** does an error discard state updates or only discard the return value?
- **Runtime interaction:** threads, Promises, cancellation, and external resources.

Not every codebase needs the full transformer list. Some combinations are provided as dedicated contexts, such as `ReaderTaskEither` in TypeScript FP ecosystems. The goal is expressing effect contracts clearly, not stacking as many layers as possible.

## 7. Layer Ordering Can Change Semantics

This is one of the hardest points when combining multiple contexts. Compare two ways of combining **state** and **errors**:

### 7.1. State *Inside* the Error Channel

A shape analogous to `StateT S (Either E) A` has type:

```text
S -> Either<E, (A, S)>
```

Given an input state `S`, the computation either:

- Returns `Right(value, newState)` on success.
- Returns `Left(error)` on failure; **no success pair `(A, S)`** carrying a new state is returned via that result type.

### 7.2. Error Channel *Inside* State

A shape analogous to `ExceptT E (State S) A` has type:

```text
S -> (Either<E, A>, S)
```

In this form, the computation always returns a state `S` alongside either a success or error result. Thus, on failure, **the updated state can still be returned** to the caller under that design.

Comparison:

| Layer ordering | Shape | When an error occurs |
| --- | --- | --- |
| `StateT S (Either E) A` | `S -> Either<E, (A,S)>` | Does not return a new state in the `Left` result |
| `ExceptT E (State S) A` | `S -> (Either<E,A>, S)` | Returns a state `S` even when the result is an error |

This **does not automatically determine whether an external transaction rolls back**. If database writes occurred, undoability depends on real transactions. The table only describes the **shape of pure return values** of the two effect combinations.

### Design Choice Example: Processing an Order

Suppose a step increments a processed counter, then discovers the order is invalid:

- If business logic wants **no state updated upon error**, a model returning no new state on `Left` can be convenient.
- If business logic wants to keep **the attempt count**, even on failure, a model returning state alongside the error result can fit.

This is why **reordering transformers is not merely a syntactic refactor**. It can change the post-failure state contract.

## 8. Combining Lists, Errors, and `Validation`: Fail-Fast vs. Error Accumulation

When converting a list of inputs into fallible results, what is the desired result type?

```text
Array<Result<E, A>>    // Each element carries its own error or success.
Result<E, Array<A>>    // One overall result: all succeed or one error.
```

A `traverse`/`sequence` operation can convert the first model into the second **according to the chosen combining rule**.

### 8.1. Fail-Fast with `Result`

```ts
function traverseResult<E, A, B>(
  items: readonly A[],
  transform: (item: A) => Result<E, B>,
): Result<E, B[]> {
  const values: B[] = [];

  for (const item of items) {
    const result = transform(item);

    if (result.tag === 'err') {
      return err<E, B[]>(result.error);
    }

    values.push(result.value);
  }

  return ok<E, B[]>(values);
}

const numbers = traverseResult(
  ['1', '2', 'oops', '4'],
  parseInteger,
);
// { tag: 'err', error: 'NOT_INTEGER' }
```

In this approach, upon hitting an error at `'oops'`, the callback for `'4'` **does not run**. `values.push(...)` only mutates a local array freshly allocated within the call; the input array is not mutated. This can be an efficient implementation while maintaining a pure input–output contract if `transform` is pure.

### 8.2. Accumulating All Errors with Applicative `Validation`

If users need to fix **all errors in one pass**, a `Validation` type with error combination may fit better:

```ts
type Validation<E, A> =
  | Readonly<{ tag: 'valid'; value: A }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

function validateAll<E, A, B>(
  items: readonly A[],
  transform: (item: A) => Validation<E, B>,
): Validation<E, B[]> {
  const values: B[] = [];
  const errors: E[] = [];

  for (const item of items) {
    const result = transform(item);
    if (result.tag === 'valid') values.push(result.value);
    else errors.push(...result.errors);
  }

  return errors.length > 0
    ? { tag: 'invalid', errors }
    : { tag: 'valid', value: values };
}
```

This performs **independent validation and error accumulation**, close to Applicative Validation semantics; it is not by default a fail-fast `flatMap` of `Result`. If validating a later element **needs the transformed value of an earlier element**, design a sequential dependency instead of assuming independence.

A program can use both: **Validation** at the input-validation boundary to collect form errors, then **fail-fast Monad** when executing dependent business operations. Do not force all failure types into one combining style when policies differ.

## 9. A Realistic Example: Quoting an Order Across Multiple Contexts

Problem: accept an order ID as a string; validate the ID; fetch the order from a service; if the order has a coupon code, look up the coupon; then calculate the payable amount. Layers of meaning include:

- **Input error**: ID is not a positive integer.
- **Asynchronous I/O**: querying order/coupon.
- **Infrastructure or business error**: service unreachable, coupon invalid.
- **Optional data**: an order may **have no coupon**.
- **Pure computation**: subtract discount, prevent negative total.

First define the data types:

```ts
type QuoteError = Readonly<{
  code: 'INVALID_ID' | 'ORDER_MISSING' | 'COUPON_INVALID' | 'SERVICE_FAILURE';
  message: string;
}>;

type Order = Readonly<{
  id: number;
  totalCents: number;
  couponCode: string | null;
}>;

type Coupon = Readonly<{
  code: string;
  discountCents: number;
}>;

type Quote = Readonly<{
  orderId: number;
  payableCents: number;
}>;

type QuoteDeps = Readonly<{
  loadOrder: (id: number) => TaskResult<QuoteError, Order>;
  findCoupon: (code: string) => TaskResult<QuoteError, Coupon>;
}>;
```

**Data preconditions:** `totalCents` and `discountCents` are already validated as non-negative integers within the safe integer range; no overflow occurs in subtraction. If the domain requires very large monetary values or strict precision, use a dedicated money type or `bigint` with explicit rounding rules.

The result calculation function can be a pure function:

```ts
function calculateQuote(
  order: Order,
  coupon: Coupon | null,
): Quote {
  const discount = coupon?.discountCents ?? 0;

  return {
    orderId: order.id,
    payableCents: Math.max(0, order.totalCents - discount),
  };
}
```

Next, write a unified pipeline using `flatMapTaskResult`:

```ts
function parseOrderId(raw: string): Result<QuoteError, number> {
  const id = Number(raw);
  const valid = raw.trim() !== '' && Number.isSafeInteger(id) && id > 0;

  return valid
    ? ok<QuoteError, number>(id)
    : err<QuoteError, number>({
        code: 'INVALID_ID',
        message: 'Mã đơn hàng không hợp lệ',
      });
}

function loadOptionalCoupon(
  order: Order,
  deps: QuoteDeps,
): TaskResult<QuoteError, Coupon | null> {
  return order.couponCode === null
    ? taskOf<QuoteError, Coupon | null>(null)
    : deps.findCoupon(order.couponCode);
}

function makeQuote(
  rawId: string,
  deps: QuoteDeps,
): TaskResult<QuoteError, Quote> {
  return flatMapTaskResult(
    taskFromResult(parseOrderId(rawId)),
    (id) => flatMapTaskResult(
      deps.loadOrder(id),
      (order) => mapTaskResult(
        loadOptionalCoupon(order, deps),
        (coupon) => calculateQuote(order, coupon),
      ),
    ),
  );
}

// Create task:
// const task = makeQuote('42', deps);
//
// Run task:
// const result = await task();
```

Control flow is clearly defined:

```text
parseOrderId
   |
   +--- err(INVALID_ID) ----------------------> stop
   |
   v
loadOrder(id)
   |
   +--- err(...) -----------------------------> stop
   |
   v
order.couponCode === null?
   |                       |
   | has coupon            | no coupon
   v                       v
findCoupon(code)           null
   |                       |
   +--- err(...) ----------+-----------------> stop on error
   |                       |
   +-----------+-----------+
               |
               v
       calculateQuote
               |
               v
          ok(Quote)
```

**Explaining dependencies:** `id` is needed to query the order; `order.couponCode` is needed to determine whether to query a coupon. This is a **dynamic data dependency** well suited to `flatMap`; you cannot put every step into `Promise.all` up front.

**I/O boundary:** `deps.loadOrder` and `deps.findCoupon` wrap operations that may have side effects. `calculateQuote` is the pure computational core. Calling `makeQuote` only constructs the task, so I/O calls only run when `task()` executes, provided the functions in `deps` genuinely obey the thunk contract.

**Business boundary:** in this illustrative model, a coupon exists and is valid when `findCoupon` returns `ok(Coupon)`; if the coupon is invalid, the repository must return `err(COUPON_INVALID)`. If a system uses `Option<Coupon>` to represent a non-existent coupon, it must explicitly decide whether a missing coupon means "no discount" or a business error; never conflate the two silently.

### When Is Explicit Style Better?

The same flow can be expressed using `async`/`await` and explicit `if` branches, without needing extra helpers:

```ts
async function makeQuoteExplicit(
  rawId: string,
  deps: QuoteDeps,
): Promise<Result<QuoteError, Quote>> {
  const parsed = parseOrderId(rawId);
  if (parsed.tag === 'err') {
    return err<QuoteError, Quote>(parsed.error);
  }

  const loaded = await deps.loadOrder(parsed.value)();
  if (loaded.tag === 'err') {
    return err<QuoteError, Quote>(loaded.error);
  }

  const order = loaded.value;
  const couponResult = await loadOptionalCoupon(order, deps)();
  if (couponResult.tag === 'err') {
    return err<QuoteError, Quote>(couponResult.error);
  }

  return ok<QuoteError, Quote>(
    calculateQuote(order, couponResult.value),
  );
}
```

Both approaches can produce the same result **when dependencies and errors obey the stated contracts**, yet they are **not at the same abstraction level**. The `flatMap` pipeline highlights systematic chaining operations; `async`/`await` helps newcomers trace each stopping point. Choose based on workflow complexity, team conventions, and reusability.

## 10. Real Sources of Complexity When Stacking Contexts

Stacking another type layer does more than lengthen signatures. It can multiply **the number of semantics to coordinate**:

| Source of complexity | Manifestation when combining contexts | Questions to clarify |
| --- | --- | --- |
| **Branch count** | `none`, `err`, rejected Promise, timeout, cancelled | Which branch is an error, which is a valid result? |
| **Layer order** | `Result<Option<A>>` vs `Option<Result<A>>` | Which order matches the return contract? |
| **Lifting/unwrapping** | `lift`, multi-level `map`, `flatMap`, `sequence` | Are standard helpers available to avoid boilerplate? |
| **Execution order** | Data dependency, sequential, concurrent | Is rescheduling allowed? |
| **State and I/O** | Write data then fail, call API twice | Are transactions, idempotency, retries needed? |
| **Cancellation and resources** | In-flight Promise, unclosed file/socket | Who owns resources and how are they cleaned up? |
| **Layered errors** | Parse error, validation error, infra error | At which boundary are errors translated? |
| **Type complexity** | Many parameters `E`, `R`, `S`, `A`; hard inference | Which types should be aliased or split by module? |
| **Testing** | Need to mock time, failure, environment | Can the core be tested purely input–output? |
| **Performance** | Closures, wrappers, Promises, allocations | Which parts cause measurable cost? |

A pipeline with three context layers is not necessarily three times as complex in lines of code, yet it can sharply increase **the number of cases to specify and test**. That usually matters far more than whether type names are long or short.

### Do Not Equate Wrappers with Side Effects

A pure `Result` value performs no I/O; neither does a pure `Option`. However, `Task` can perform I/O when invoked, and `State` can represent pure state updates or be paired with mutable state in a concrete implementation. Adding wrapper types does not automatically make a program safe or pure.

### Do Not Equate "Has a Monad" with "Runs in Parallel"

`flatMap` typically expresses **sequential dependency**: the next step needs the previous step's value. Independent operations can be combined via Applicative or suitable concurrent primitives, though everything depends on the **execution semantics of the effect type**, not the label `Monad` or `Applicative`.

### Do Not Equate Promise Rejection with `Result.err`

The signature `Promise<Result<E, A>>` does not prevent a rejected Promise at runtime. A safe practice is usually to **translate unexpected failures into a meaningful error type** at the I/O boundary when appropriate, without masking severe programming bugs under meaningless business error codes.

## 11. Monad Laws Still Need to Hold When Combining Contexts

Organizing around `flatMap` is useful because algebraic rules support reasoning about composed computations. The three Monad laws are commonly written:

With `pure`/`of` lifting a value into the Monad, `m` a computation in the Monad, and `f, g` appropriately typed:

\[
\begin{aligned}
\mathrm{flatMap}(\mathrm{of}(a),f) &= f(a)
&&\text{(left identity)},\\
\mathrm{flatMap}(m,\mathrm{of}) &= m
&&\text{(right identity)},\\
\mathrm{flatMap}(\mathrm{flatMap}(m,f),g)
&= \mathrm{flatMap}(m,a\mapsto\mathrm{flatMap}(f(a),g))
&&\text{(associativity)}.
\end{aligned}
\]

Equalities are understood under **the Monad's semantics** and appropriate equivalence relation; for contexts with I/O, checking the laws must account for modeled side effects, not merely comparing object references.

**Transformers must preserve the laws** within the combined layer's semantics, not merely satisfy TypeScript return types. If a custom helper arbitrarily logs, re-runs tasks, or swallows errors differently on the two sides, it can break expected equivalence. When adopting a real FP library, review its documentation on laws, effect types, and execution contracts.

### Checking the Meaning of a Law with `Result`

Left identity example:

```ts
const plusOne = (
  x: number,
): Result<string, number> => ok<string, number>(x + 1);

const left = flatMapResult(
  ok<string, number>(4),
  plusOne,
);

const right = plusOne(4);

// Both left and right are equivalent by value:
// { tag: 'ok', value: 5 }
```

Checking a few values **is not a proof** of all laws; yet it helps catch bugs when writing custom helpers. Callbacks used in such checks should be pure so you do not accidentally compare differing effect flows.

## 12. Choosing Between Transformers, Specialized Types, and Explicit Boundaries

There is no single right choice for every system. Use this table to decide:

| Situation | Suggestion |
| --- | --- |
| Two simple steps, one error type and one network call | `async`/`await` + explicit `Result` can be easiest to read |
| Many consecutive steps sharing `TaskResult<E, A>` | Standard `flatMapTaskResult`/`mapTaskResult` can reduce repeated error logic |
| Many functions share a config environment | Pass dependencies explicitly; consider `Reader`/`ReaderTaskEither` if benefits are clear |
| Multiple state and error paths | Inspect `StateT`/`ExceptT` order, or model transactions explicitly |
| Validating multiple independent fields needing all errors | Applicative `Validation` fits better than fail-fast `flatMap` |
| Collecting results from multiple independent tasks | `traverse`/`sequence` or Promise coordination with explicit concurrency policy |
| Pipeline with too many transformers hard to debug | Separate layers by responsibility, normalize error types, simplify at boundaries |

Design guidelines worth considering:

1. **Model each kind of "no result" with one clear meaning.** For example, `None` = "not found", not simultaneously = "infrastructure error."
2. **Place effects at the boundary.** Network reads, file writes, clock, randomness, logging, and database access should be injected through testable interfaces; pure transformations stay in the core.
3. **Use domain-language type aliases.** `TaskResult<QuoteError, Quote>` is far easier to understand than an unexplained four-level generic type.
4. **Reduce scattered error types.** Classify and translate errors at boundaries so pipelines do not arbitrarily combine many `E` types.
5. **Do not hide task-launch semantics.** A thunk `() => Promise<...>` has different semantics from an already-started Promise; pick one consistently.
6. **Design side-effect policies.** Define retries, timeouts, cancellation, resource cleanup, idempotency, transactions, and observability independently of whether `flatMap` is used.
7. **Measure performance before optimizing.** Some wrappers allocate closures or Promises, yet real cost depends on workload; do not reject clear structures based on unverified assumptions.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Composing any two Monads always gives a new Monad." | Not automatically; lawful interaction rules and compatible semantics between layers are required. |
| "`map` is enough to chain a `Result`-returning computation into `Result`." | `map` yields `Result<E, Result<E, B>>`; linear chaining typically needs `flatMap`. |
| "`Result<Option<A>,E>` is completely equivalent to `Option<Result<E,A>>`." | Layer ordering determines how errors and missing data are classified and cannot be swapped arbitrarily. |
| "`Promise<Result<E,A>>` is never rejected." | TypeScript does not prevent runtime exceptions or Promise rejections. |
| "`None` is just another kind of error." | `None` can be a valid query outcome; business policy should distinguish them. |
| "Adding transformers automatically handles retries, timeouts, and cancellation." | Those policies require concrete mechanisms at the I/O/runtime layer. |
| "Transformers can swap positions arbitrarily." | State/Error ordering can change whether state is preserved on failure. |
| "Monad forbids parallel execution." | Monad describes dynamic dependencies; independent parts can still run concurrently if semantics permit. |
| "Packing more effects into one type is always better." | Each layer adds cognitive, testing, debugging, and maintenance burden; pick layers matching real needs. |
| "Using `flatMap` makes every callback automatically pure." | Callbacks can still read mutable state or cause side effects depending on context. |

## 14. Practice Exercises

### Exercise 1 — Choosing `map` or `flatMap`

Given `parseInteger: string -> Result<ErrorCode, number>` and `requirePositive: number -> Result<ErrorCode, number>`. To chain both checks without keeping nested `Result`s, choose `mapResult` or `flatMapResult`?

**Answer:** `flatMapResult`. Using `mapResult(parseInteger(raw), requirePositive)` gives a success value of type `Result<ErrorCode, number>`, making the whole expression `Result<ErrorCode, Result<ErrorCode, number>>`.

### Exercise 2 — Distinguishing Error from Not Found

A task has type `TaskResult<DomainError, Option<User>>`. Distinguish the three outcomes: `err(DB_UNAVAILABLE)`, `ok(none)`, and `ok(some(user))`.

**Answer:** repository error; valid query with no user found; successful query with user present. If the Task holds a rejected Promise, that is an additional runtime failure path outside those three `Result` outcomes.

### Exercise 3 — Ordering of `State` and `Error`

Between `S -> Either<E, (A,S)>` and `S -> (Either<E,A>, S)`, which one still returns state in the return value when the computation reports an error?

**Answer:** The **second** form. The first returns `Left(error)` without a new `S`; the second always returns an `S` alongside `Either<E,A>`.

### Exercise 4 — Failure in `traverseResult`

Given `['1', '2', 'bad', '4']`, for how many elements will `traverseResult(items, parseInteger)` invoke `parseInteger`, and what will it return?

**Answer:** Invoked for the first **three** elements, stopping at `'bad'` and returning `err('NOT_INTEGER')`; the callback is not called for `'4'`. This is the fail-fast policy of the chosen implementation.

### Exercise 5 — When Is Concurrency Appropriate?

A service needs to load a customer's address by ID, then load shipping fees for that address. Should both start with `Promise.all`?

**Answer:** You cannot start the shipping-fee call with an unknown address. You must load the address first before constructing the second call. If there is another independent query, you can coordinate that independent part concurrently when safe for effects and resources.

### Exercise 6 — Evaluating Abstraction Cost

An endpoint has only two asynchronous steps, yet the project plans to use `ReaderT` + `StateT` + `ExceptT` + `WriterT` for the endpoint. State at least three questions to answer before accepting that design.

**Suggested answer:** Do we genuinely need to thread state across steps? Does `Writer` accumulation fit runtime logging or only pure data? Does failure need to preserve state? Does a `Reader` environment outperform explicit dependency passing? Does the team have library support, law tests, and operational familiarity? Would `async`/`await` + `Result` be clearer and easier to maintain?

## 15. Checklist When Encountering a Nested Context Type

When reading a complex type like `Reader<R, TaskResult<E, Option<A>>>`, do not try to "decode the entire type" in one leap. Go in order:

1. **Read outside-in:** needs environment `R`, producing a task; the task may fail with `E`; on success, `A` may be present or absent.
2. **Enumerate result branches:** value present, value absent, typed error, rejected Promise, pending, or cancelled.
3. **Identify dynamic dependencies:** which step needs the previous step's result to choose an operation or determine arguments?
4. **Pick the right combinator:** `map` to transform inner values; `flatMap` to chain computations in the same context; `traverse` to collect multiple computations; Applicative when independent structure is known up front.
5. **Check layer order and effects:** with `State`, `Writer`, `Error`, or I/O, which layer wraps which can change failure semantics.
6. **Clarify runtime behavior:** when are Promises started, who handles retry/timeout/cancellation, and which resources must be released?
7. **Evaluate whether the complexity pays off:** do the extra contexts solve a real problem, or just make code harder to read and test?

**Conclusion:** Monads help chain value-dependent computations without manually unwrapping and re-wrapping the same context at every step. When **multiple** contexts appear together, that benefit comes with the need to understand **layer ordering, error types, possible absence of data, side effects, and execution semantics**. Good design is not the design using the most Monads, but the one accurately modeling cases, keeping effect boundaries clear, and keeping complexity at a level the team can verify and maintain.
