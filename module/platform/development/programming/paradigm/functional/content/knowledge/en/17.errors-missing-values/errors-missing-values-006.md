# Failing Fast on the First Error or Accumulating Independent Errors

When receiving user input, reading configuration, or executing a business workflow, programs often face two kinds of questions:

- **Does the next step require a valid result from the previous step?** If so, when the previous step fails, continuing can be meaningless or dangerous.
- **Can multiple checks be performed independently?** If so, stopping right at the first error forces the user to fix and resubmit data multiple times.

Those two situations lead to two important error-handling strategies in **Functional Programming**:

1. **Fail-fast:** stop the processing chain at the first error and propagate that error to the caller.
2. **Error accumulation:** execute independent checks, then **accumulate all errors** into a clearly typed result.

Both can be written with **pure functions**, **immutable data**, and **algebraic data types**. However, they follow different composition rules: fail-fast typically uses `Result`/`Either` with `flatMap` (Monad), while error accumulation typically uses `Validation` with `ap` (Applicative) and an associative error-combining operation.

This lesson belongs to the **Errors and Missing Values** chapter. The goal is not to declare one strategy universally superior, but to examine **data dependencies, error-reporting needs, and side-effect boundaries** to choose the right strategy.

After this lesson, you will be able to:

- Distinguish absent values, malformed data, business errors, and system errors.
- Write `Result` pipelines that fail fast at the first error using `flatMap`.
- Write `Validation` checks that accumulate multiple independent errors using `ap`.
- Explain why an error list needs a lawful combining operation, and why **error message order** still matters.
- Combine both strategies in stages without losing error information.
- Identify traps involving eager evaluation, exceptions, I/O, asynchrony, and testing.

## 1. All called "errors", yet not the same meaning

Suppose the application receives signup data:

~~~ts
type RawSignup = Readonly<{
  displayName: string;
  email: string;
  ageText: string;
}>;

const input: RawSignup = {
  displayName: "A",
  email: "not-an-email",
  ageText: "eighteen",
};
~~~

We can detect **all three invalid fields without needing any other field's result**. For a form UI, returning all three errors is usually far more helpful than returning only "Name is too short".

By contrast, an ordering flow looks like:

~~~text
Quantity string
      │
      ▼
Parse into integer
      │  fails → report error and stop
      ▼
Check inventory stock
      │  fails → report error and stop
      ▼
Compute total and create quote
~~~

You cannot check inventory against `quantity` if the quantity string has not been parsed into a valid integer. In this case, **order and dependency** make fail-fast appropriate.

| Case | Suggested representation | Meaning |
| --- | --- | --- |
| May not exist yet not an error | `Option<A>` or `A \| null` | Not found or not provided |
| A business step can fail | `Result<A, E>` | Success or one error needing handling |
| Multiple independent checks can fail | `Validation<A, E>` | Success or multiple errors |
| Service, network, or storage can fail at runtime | `Task<Result<A, E>>` or equivalent effect model | Execution timing and I/O errors must be managed |

Do not treat **`null`, `None`, validation errors, and system exceptions** as interchangeable ways to write the same thing. "Order not found" may be a normal business outcome; "database unreachable" is an infrastructure failure; "negative quantity" is invalid data. These cases lead to different actions.

## 2. Representing errors as structured data

Returning `"Invalid input"` everywhere makes it hard for callers to tell which field failed, which message to display, and whether to retry. A simpler error model **names the field and error code**:

~~~ts
type Issue = Readonly<{
  field: string;
  code: string;
  message: string;
}>;

function issue(
  field: string,
  code: string,
  message: string
): Issue {
  return { field, code, message };
}
~~~

Example:

~~~ts
const missingName = issue(
  "displayName",
  "TOO_SHORT",
  "Name must be at least 2 characters"
);

console.assert(missingName.field === "displayName");
console.assert(missingName.code === "TOO_SHORT");
~~~

`field` helps the UI attach the error to the right input; `code` supports classification and internationalization; `message` is a description suited to the user or selected display environment. In multilingual systems, it is common to use **error code + parameters** and render messages in the UI layer rather than hardcoding locale-specific text in the business core.

This is a **value**: the error constructor simply takes data and returns an object; it does not log, show a toast, or throw an exception. The presentation layer decides what to do with that error value.

## 3. Fail-fast with Result and flatMap

A `Result<A, E>` type represents two cases: success with `A` or failure with `E`:

~~~ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const succeed = <A, E = never>(value: A): Result<A, E> =>
  ({ ok: true, value });

const fail = <A, E>(error: E): Result<A, E> =>
  ({ ok: false, error });

function flatMapResult<A, B, E>(
  current: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return current.ok
    ? next(current.value)
    : current;
}

function mapResult<A, B, E>(
  current: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return current.ok
    ? succeed<B, E>(transform(current.value))
    : current;
}
~~~

`flatMapResult` takes a callback **returning `Result`**. If the current step already failed, it **does not invoke the callback** and forwards the error. If the current step succeeded, it passes the value to the next step and returns that step's `Result` directly.

`mapResult` differs in that its callback returns an ordinary value `B`; `mapResult` wraps `B` in the success state. Use `map` when merely transforming a result, and `flatMap` when the next step **can also fail**.

### Example: checking quantity then generating a quote

We use `number` for safe integer quantities and `bigint` for cents:

~~~ts
function parseQuantity(raw: string): Result<number, Issue> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return fail<number, Issue>(issue(
      "quantity",
      "INVALID_QUANTITY",
      "Quantity must be a positive integer"
    ));
  }

  const quantity = Number(raw);
  if (!Number.isSafeInteger(quantity)) {
    return fail<number, Issue>(issue(
      "quantity",
      "OUT_OF_RANGE",
      "Quantity exceeds safe integer range"
    ));
  }

  return succeed(quantity);
}

function checkStock(
  quantity: number,
  available: number
): Result<number, Issue> {
  return quantity <= available
    ? succeed(quantity)
    : fail<number, Issue>(issue(
        "quantity",
        "INSUFFICIENT_STOCK",
        "Quantity exceeds available stock"
      ));
}

function quoteTotalCents(quantity: number): bigint {
  return BigInt(quantity) * 25_000n;
}

function createQuote(
  rawQuantity: string,
  available: number
): Result<bigint, Issue> {
  const parsed = parseQuantity(rawQuantity);
  const checked = flatMapResult(
    parsed,
    (quantity) => checkStock(quantity, available)
  );
  return mapResult(checked, quoteTotalCents);
}

const accepted = createQuote("3", 5);
const malformed = createQuote("abc", 5);
const outOfStock = createQuote("8", 5);

console.assert(accepted.ok && accepted.value === 75_000n);
console.assert(!malformed.ok && malformed.error.code ===
  "INVALID_QUANTITY");
console.assert(!outOfStock.ok && outOfStock.error.code ===
  "INSUFFICIENT_STOCK");
~~~

**Semantic flow:**

1. If the quantity string is invalid, no quantity exists to check against stock.
2. If stock is insufficient, there is no need to calculate a successful quote.
3. If both conditions hold, compute the pure total and wrap it as success.

The example assumes `available` is already a non-negative integer validated at the boundary. If stock data comes from a database, checking also requires concurrency and consistency policies; **a pure check result does not guarantee stock still exists when writing the order**.

### Why not use sentinel values?

A function returning `-1` on error, `0` on empty result, and a positive number on success invites confusion between cases. `Result` forces readers to distinguish **`ok` and `error` branches** before using the result.

## 4. Value-level fail-fast does not mean "subsequent work is prevented from running"

A precision point for JavaScript/TypeScript: **arguments are evaluated before a function call begins**. Therefore, these two snippets do not have the same control semantics:

~~~ts
const trace: string[] = [];

function stepTwo(): Result<number, Issue> {
  trace.push("ran step two");
  return succeed(2);
}

const previous: Result<number, Issue> =
  fail<number, Issue>(issue("stepOne", "FAILED", "Step one failed"));

const nested = flatMapResult(previous, (_value) => stepTwo());
console.assert(!nested.ok);
console.assert(trace.length === 0); // Callback was not invoked.

// Building step two's result BEFORE calling flatMap:
const evaluatedTooEarly = stepTwo();
const ignored = flatMapResult(previous, (_value) => evaluatedTooEarly);

console.assert(!ignored.ok);
console.assert(trace.join(",") === "ran step two");
~~~

`flatMapResult` only guarantees **not invoking the callback** when `current` fails. It cannot "undo" side effects that occurred while constructing arguments beforehand.

The same applies when a callback invokes an impure function: from a system perspective, a pipeline may depend on call count, order, or external state. When a computation **must definitely not run yet**, pass a function (*thunk*), a Task, or keep the call inside a branch that runs only after the prior step succeeds.

## 5. Why do forms need error accumulation?

Consider three checks:

- `validateName`: name has at least two characters after trimming leading/trailing whitespace.
- `validateEmail`: string matches basic email shape.
- `validateAge`: age is an integer within the supported range.

The result of `validateName` does not need the email, and `validateEmail` does not need the age. Therefore, **no data dependency** requires stopping if the name is invalid.

~~~text
               Form data
               /    |     \
              ▼     ▼      ▼
            Name   Email   Age
             │       │      │
             └───────┼──────┘
                     ▼
              Combine results
                     │
            ┌────────┴────────┐
            ▼                 ▼
       Enough data       Error list
     to build Profile    with 1..n errors
~~~

If `Result` and `flatMap` are used sequentially, the user typically sees only **the first error**. Using a `Validation` type with `ap` defined to accumulate errors lets the user see **all independent errors in one submission**.

This is a **semantic** choice, not merely a UI trick for displaying multiple messages.

## 6. Validation: a valid result or a non-empty list of errors

We define an error list with **at least one element**:

~~~ts
type NonEmpty<E> = readonly [E, ...E[]];

type Validation<A, E> =
  | Readonly<{ valid: true; value: A }>
  | Readonly<{ valid: false; errors: NonEmpty<E> }>;

const valid = <A, E = never>(value: A): Validation<A, E> =>
  ({ valid: true, value });

const invalid = <A, E>(
  first: E,
  ...others: E[]
): Validation<A, E> =>
  ({ valid: false, errors: [first, ...others] });
~~~

Why use `NonEmpty<E>` instead of `E[]`? Because `{ valid: false, errors: [] }` is an incoherent state: **failed without listing any error**. A non-empty tuple type prevents that state in properly type-checked TypeScript code. This is a **type-level** guarantee; data from outside still requires runtime validation, and `readonly` does not deep-freeze objects.

To combine two error lists:

~~~ts
function concatErrors<E>(
  left: NonEmpty<E>,
  right: NonEmpty<E>
): NonEmpty<E> {
  return [left[0], ...left.slice(1), ...right];
}
~~~

Since both input lists are non-empty, the result is also non-empty. Order is preserved: **left errors first, right errors after**.

### map and ap for Validation

~~~ts
function mapValidation<A, B, E>(
  current: Validation<A, E>,
  transform: (value: A) => B
): Validation<B, E> {
  return current.valid
    ? valid<B, E>(transform(current.value))
    : current;
}

function apValidation<A, B, E>(
  wrappedFunction: Validation<(value: A) => B, E>,
  wrappedValue: Validation<A, E>
): Validation<B, E> {
  if (!wrappedFunction.valid && !wrappedValue.valid) {
    return {
      valid: false,
      errors: concatErrors(
        wrappedFunction.errors,
        wrappedValue.errors
      ),
    };
  }
  if (!wrappedFunction.valid) return wrappedFunction;
  if (!wrappedValue.valid) return wrappedValue;

  return valid<B, E>(
    wrappedFunction.value(wrappedValue.value)
  );
}
~~~

`mapValidation` transforms only the **success value** and keeps the error list on failure. `apValidation` combines **a wrapped function** with **a wrapped argument**:

| Function in context | Value in context | Result |
| --- | --- | --- |
| Valid(f) | Valid(x) | Valid(f(x)) |
| Invalid(errorsF) | Valid(x) | Invalid(errorsF) |
| Valid(f) | Invalid(errorsX) | Invalid(errorsX) |
| Invalid(errorsF) | Invalid(errorsX) | Invalid(errorsF ++ errorsX) |

The `++` notation means **ordered list concatenation**. Unlike fail-fast `Result`, `apValidation` does not drop errors on the second argument when both sides fail.

## 7. Combining multiple independent checks with ap

Using `Issue` from section 2 and `Validation` from section 6, we build three independent checks:

~~~ts
function validateName(raw: string): Validation<string, Issue> {
  const name = raw.trim();
  return name.length >= 2
    ? valid(name)
    : invalid<string, Issue>(issue(
        "displayName",
        "TOO_SHORT",
        "Name must be at least 2 characters"
      ));
}

function validateEmail(raw: string): Validation<string, Issue> {
  const email = raw.trim();
  // Minimal example only, not a full email validator.
  const plausible = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  return plausible
    ? valid(email)
    : invalid<string, Issue>(issue(
        "email",
        "INVALID_EMAIL",
        "Email does not match supported format"
      ));
}

function validateAge(raw: string): Validation<number, Issue> {
  if (!/^(0|[1-9]\d*)$/.test(raw)) {
    return invalid<number, Issue>(issue(
      "ageText",
      "INVALID_AGE",
      "Age must be a non-negative integer"
    ));
  }

  const age = Number(raw);
  return Number.isSafeInteger(age) && age >= 18 && age <= 120
    ? valid(age)
    : invalid<number, Issue>(issue(
        "ageText",
        "AGE_OUT_OF_RANGE",
        "Age must be between 18 and 120"
      ));
}
~~~

Each function transforms only one value and neither reads nor mutates shared state. We can test them independently and run them under identical rules in any environment. The email rule here is intentionally simple to focus on **error aggregation**, not to replace real email verification.

### Constructing Profile via a curried function

`ap` applies each argument to a curried function. First define the final data type:

~~~ts
type Profile = Readonly<{
  displayName: string;
  email: string;
  age: number;
}>;

const makeProfile =
  (displayName: string) =>
  (email: string) =>
  (age: number): Profile =>
    ({ displayName, email, age });

function validateProfile(
  raw: RawSignup
): Validation<Profile, Issue> {
  const name = validateName(raw.displayName);
  const email = validateEmail(raw.email);
  const age = validateAge(raw.ageText);

  return apValidation(
    apValidation(
      apValidation(valid<typeof makeProfile, Issue>(makeProfile), name),
      email
    ),
    age
  );
}

const acceptedProfile = validateProfile({
  displayName: "Ngoc",
  email: "ngoc@example.org",
  ageText: "25",
});

const rejectedProfile = validateProfile({
  displayName: "A",
  email: "not-an-email",
  ageText: "eighteen",
});

console.assert(acceptedProfile.valid);
if (acceptedProfile.valid) {
  console.assert(acceptedProfile.value.age === 25);
}

console.assert(!rejectedProfile.valid);
if (!rejectedProfile.valid) {
  console.assert(rejectedProfile.errors.length === 3);
  console.assert(
    rejectedProfile.errors.map((e) => e.field).join(",") ===
    "displayName,email,ageText"
  );
}
~~~

Three checks produce three `Validation` results. `valid(makeProfile)` supplies **the Profile constructor in the success context**. Each `apValidation` consumes one argument; if errors occur, it accumulates them in order name → email → age.

**Key observation:** `makeProfile` **is not called to build a Profile** when any of the three inputs is invalid. Yet `validateName`, `validateEmail`, and `validateAge` **all ran** to gather every error. That is the right policy for independent checks.

### Do not confuse "independent" with "unrelated"

Two checks can inspect the same source data and still be **independent in result** if each check needs only the raw source. For example, checking that a name is non-empty and checking that it does not exceed 100 characters can run concurrently. Conversely, a check requiring **the value already parsed by an earlier step** is not independent merely because both mention "age".

## 8. Why not use flatMap to accumulate errors?

If independent checks are chained with fail-fast `flatMapResult`, when the first step fails, later steps are never called. That is **right** for tasks depending on prior results, yet can **miss the UX goal** of a form:

~~~ts
const first: Result<string, Issue> =
  fail<string, Issue>(issue("displayName", "TOO_SHORT", "Name is too short"));

const nextStep = (name: string): Result<string, Issue> =>
  succeed(name.toUpperCase());

const result = flatMapResult(first, nextStep);

console.assert(!result.ok);
~~~

Here `nextStep` is never called. If the user also entered an invalid email and age, the pipeline surfaces only the name error. One could write a manual function checking all three fields and collecting errors, yet that essentially re-invents **error-accumulation semantics**; `Validation`/`ap` gives a reusable, law-governed model.

**Key takeaway:** It is not that "Monad handles errors poorly". `Result` with `flatMap` solves **chains of data-dependent steps**. `Validation` with `ap` solves **combining multiple independent results**. Because the two requirements differ, stopping vs. continuing behavior also differs.

## 9. Combining both strategies in stages

In real applications, an entire workflow is rarely purely independent or purely sequentially dependent. A common pattern is:

~~~mermaid
flowchart TD
  A["Raw data"] --> B["Check each field independently"]
  B --> C{"All valid?"}
  C -- "No" --> D["Return list of errors"]
  C -- "Yes" --> E["Create normalized Profile"]
  E --> F["Check business rules depending on Profile"]
  F --> G{"Rules valid?"}
  G -- "No" --> H["Return business error"]
  G -- "Yes" --> I["Orchestrate data persistence"]
~~~

For example, fields must first have valid types; only then can we apply the rule "only users aged 21 or older may register for a particular service".

To preserve **all independent errors** when transitioning to the fail-fast phase, do not take only the first error and discard the rest. Convert `Validation<A, E>` into `Result<A, NonEmpty<E>>`:

~~~ts
function validationToResult<A, E>(
  input: Validation<A, E>
): Result<A, NonEmpty<E>> {
  return input.valid
    ? succeed(input.value)
    : fail<A, NonEmpty<E>>(input.errors);
}

function checkAdultPolicy(
  profile: Profile
): Result<Profile, NonEmpty<Issue>> {
  return profile.age >= 21
    ? succeed(profile)
    : fail<Profile, NonEmpty<Issue>>([
        issue(
          "ageText",
          "POLICY_MIN_AGE",
          "This service requires age 21 or older"
        )
      ]);
}

function validateApplication(
  raw: RawSignup
): Result<Profile, NonEmpty<Issue>> {
  const independent = validationToResult(validateProfile(raw));
  return flatMapResult(independent, checkAdultPolicy);
}

const incomplete = validateApplication({
  displayName: "A",
  email: "bad",
  ageText: "not-a-number",
});

const tooYoung = validateApplication({
  displayName: "Ngoc",
  email: "ngoc@example.org",
  ageText: "19",
});

console.assert(!incomplete.ok && incomplete.error.length === 3);
console.assert(!tooYoung.ok &&
  tooYoung.error[0].code === "POLICY_MIN_AGE");
~~~

Design points:

1. **Validation stage:** runs **independent** checks, accumulating all input errors.
2. **Result stage:** proceeds only once a valid `Profile` exists; subsequent business steps may stop at the first error.
3. **Effect stage:** only after pure rules succeed does the orchestration layer persist data or send notifications.

The "21 or older" rule cannot be checked before `ageText` is parsed into a number. Placing it after `validateProfile` is therefore not accidental—it reflects a **data dependency**.

### Trade-off: should business errors also be accumulated?

If three business rules are **truly independent and all already have normalized data**, another `Validation` stage can report multiple errors together. There is no rule stating "all business errors must fail fast". Conversely, if a later rule only makes sense when an earlier rule succeeds, process sequentially or model the dependency explicitly.

**Choose the strategy according to the relationship between computations**, not according to labels like "validation" vs. "business rule".

## 10. Associativity of error combining and display ordering

`apValidation` above uses **error-list concatenation**. For three lists `a`, `b`, `c`:

\[
(a \mathbin{+\!\!+} b)\mathbin{+\!\!+} c
=a\mathbin{+\!\!+}(b\mathbin{+\!\!+} c)
\]

That is **associativity**: we may change how combining operations are **grouped** while retaining the exact same list of errors.

Example:

~~~ts
const a = ["Name too short"];
const b = ["Invalid email format"];
const c = ["Invalid age"];

const leftGrouped = a.concat(b).concat(c);
const rightGrouped = a.concat(b.concat(c));

console.assert(leftGrouped.join("|") === rightGrouped.join("|"));
~~~

The empty list `[]` is the **identity element** of concatenation: `[] ++ xs = xs = xs ++ []`. Hence lists under concatenation form a **Monoid**. `NonEmpty<E>` specifically disallows the empty list; concatenating two non-empty lists remains **associative**, forming a **Semigroup**.

This is the foundation allowing `Validation` to accumulate errors compositionally. Note, however:

\[
a \mathbin{+\!\!+} b \ne b \mathbin{+\!\!+} a
\]

for many lists `a` and `b`. List concatenation is **not commutative**. If the UI requires errors in field order, concurrent checks must not merge errors in **arbitrary completion order**.

A stable strategy is to **place results in their original positions and merge left-to-right**. With `Promise.all`, the result array preserves the order of input Promises when all succeed, even if completion times differ.

## 11. Validating multiple items with traverseValidation

Problems do not stop at three fixed fields. Sometimes we must validate an **independent list of records**, such as multiple product names entered by a user.

A `traverse` operation in the Validation context transforms:

\[
\operatorname{Array<A>}\rightarrow
(A\rightarrow\operatorname{Validation<B,E>})
\rightarrow\operatorname{Validation<Array<B>,E>}
\]

Meaning **validate each item** and combine results: if all are valid, return an array of normalized values; if any fail, return all accumulated errors.

~~~ts
function traverseValidation<A, B, E>(
  items: readonly A[],
  check: (input: A) => Validation<B, E>
): Validation<readonly B[], E> {
  const append =
    (values: readonly B[]) =>
    (value: B): readonly B[] =>
      [...values, value];

  return items.reduce<Validation<readonly B[], E>>(
    (acc, item) => apValidation(
      mapValidation(acc, append),
      check(item)
    ),
    valid<readonly B[], E>([])
  );
}

const names = traverseValidation(
  ["Linh", "A", "Minh", ""],
  validateName
);

console.assert(!names.valid);
if (!names.valid) {
  console.assert(names.errors.length === 2);
}
~~~

Here `check(item)` is called for every item, **even when `acc` already holds errors**. That is necessary to collect all independent errors.

For an empty array, the result is `Valid([])`: no item failed. For large arrays, this example can spend time copying arrays due to `[...values, value]` at each step. In performance-sensitive applications, build an efficient local accumulator or use a library with an optimized traversal; **observable immutability does not forbid local temporary variables**.

### Adding position to error information

For an array of records, storing only `field = "displayName"` is insufficient to tell which item failed. You can add `index` or a structured path such as `"items[3].displayName"` in the error object. The goal is helping consumers locate **both position and cause** without relying on implicit message ordering.

## 12. Asynchrony: error accumulation does not mean every exception is caught

Suppose two checks query independent external services:

~~~ts
declare function checkUsernameAvailable(
  username: string
): Promise<Validation<string, Issue>>;

declare function checkEmailAvailable(
  email: string
): Promise<Validation<string, Issue>>;

async function checkAvailability(
  username: string,
  email: string
): Promise<Validation<Readonly<{
  username: string;
  email: string;
}>, Issue>> {
  const [nameResult, emailResult] = await Promise.all([
    checkUsernameAvailable(username),
    checkEmailAvailable(email),
  ]);

  const create = (name: string) => (address: string) => ({
    username: name,
    email: address,
  });

  return apValidation(
    apValidation(valid<typeof create, Issue>(create), nameResult),
    emailResult
  );
}
~~~

Both calls start without waiting for the previous one to finish. If **both Promises resolve with `Validation` values**, we can aggregate errors from both checks.

Yet there is a critical difference:

- `Invalid([issue(...)])` is an **expected validation outcome**, represented in data.
- A Promise **rejected** due to timeout, network loss, or programming bug **does not automatically become `Invalid`**. `Promise.all` will reject.
- `Promise.all` **does not automatically cancel** remaining tasks when one Promise rejects.
- `Promise.all` preserves **result order matching input Promises**, not completion order.

To include infrastructure errors in the returned result, define an **exception-to-typed-error mapping policy**, e.g., wrapping tasks in `try/catch` and returning `Result` or `Validation` with clear error codes. Still, do not treat unexpected exceptions as user input errors displayed as if the user can fix them.

### Facts can change after checking

Checking "username is not taken" via an HTTP request **does not guarantee** the name remains free when saving the account. Another request may register the same name in between. Therefore, **uniqueness** constraints at the storage layer or an appropriate transaction mechanism are still required. Validation improves feedback, but does not replace system consistency.

## 13. Do not let "collect all errors" trigger unnecessary side effects

Accumulating all independent errors **does not mean running every operation across the entire system**. Distinguish:

1. **Pure value checks**: e.g., name length, format, numeric range.
2. **Checks depending on external services**: querying availability, active policies, changing data.
3. **Effectful actions**: writing accounts, charging payments, sending emails, allocating stock.

For category 1, running all checks to collect errors is usually safe. For category 2, consider cost, timeouts, concurrency limits, and infrastructure errors. For category 3, **never execute just to "see what all the errors look like"**: submitting two payment charges is not an independent validation check.

A common organization:

~~~text
External data
   │
   ▼
Pure parse/validate, accumulate independent errors
   │
   ├── Invalid → return error list to user
   │
   ▼
Checks depending on normalized results
   │
   ├── Error → stop, handle error explicitly
   │
   ▼
Write data / orchestrate effects
   │
   └── success or infrastructure error needing separate handling
~~~

**Neither `ap` nor `flatMap` automatically guarantees "run exactly once".** When retries, idempotency, transactions, rollbacks, or resource cleanup are needed, design them at the appropriate layer. Functor, Applicative, and Monad concepts help **describe composition**, not replace operational system requirements.

## 14. Choosing a strategy: comparison table

| Design question | Fail-fast with `Result/flatMap` | Accumulation with `Validation/ap` |
| --- | --- | --- |
| Does the next step need the previous step's value? | Suitable | Insufficient with `ap` alone |
| Want only the first error in a dependent chain? | Suitable | Can add complexity and lack meaning |
| Can fields be checked independently? | Usable, but keeps only one error | Very suitable |
| Can multiple errors fit in one result? | Possible if error type is a list, yet `flatMap` remains fail-fast | Yes, `ap` combines errors from independent branches |
| Can check order be changed? | Usually changes which first error appears | Combining order can still alter error display order |
| Can steps perform I/O? | Needs effect and error management | Needs effect and error management |
| Primary reasoning model | Monad, chaining dependent steps | Applicative, combining independent values |

**Do not equate the type with the strategy.** `Result<A, NonEmpty<E>>` still stops at the first failure in a `flatMap` chain; holding errors in an array does not automatically turn a pipeline into accumulating validation. Similarly, for `Validation` to truly accumulate errors, `apValidation` must implement the combining rule properly.

## 15. Testing outcomes, order, and what did not happen

For fail-fast, a crucial test case is **the next step was not called**:

~~~ts
const events: string[] = [];

const start: Result<number, Issue> =
  fail<number, Issue>(issue("quantity", "INVALID", "Invalid quantity"));

const stopped = flatMapResult(start, (quantity) => {
  events.push("check stock");
  return succeed<number, Issue>(quantity);
});

console.assert(!stopped.ok);
console.assert(events.length === 0);
~~~

For accumulating validation, test **one, many, or zero errors**:

~~~ts
const tests: RawSignup[] = [
  { displayName: "Linh", email: "linh@example.org", ageText: "24" },
  { displayName: "", email: "linh@example.org", ageText: "24" },
  { displayName: "A", email: "bad", ageText: "abc" },
];

const outcomes = tests.map(validateProfile);
console.assert(outcomes[0].valid === true);
console.assert(outcomes[1].valid === false);
console.assert(outcomes[2].valid === false);

if (!outcomes[2].valid) {
  console.assert(outcomes[2].errors.length === 3);
}
~~~

Additional properties worth testing:

- **No lost errors:** if two independent inputs are both invalid, the resulting list contains errors from both in the defined order.
- **No empty Invalid:** every failed outcome has at least one error.
- **Immutability:** validators do not mutate input objects or error lists from earlier steps.
- **Associativity of error combining:** combining as `(a ++ b) ++ c` or `a ++ (b ++ c)` produces the same list.
- **Stopping at the right time:** when a `Result` step fails, the `flatMap` callback does not run.
- **No unwarranted assumptions about I/O:** separately test timeouts, network failures, retries, cancellation, and storage failures after validation.

*Property-based testing* can generate many inputs and partition cases to find counterexamples to laws. However, testing a handful of cases or thousands of samples **is not a formal proof** over all inputs.

## 16. Common mistakes

### Mistake 1: Treating "stop on first error" as good UX in every context

A user fills three independent fields wrongly but sees only one error per submission. This slows correction and causes frustration. For pure, independent, cheap checks, error accumulation is the sensible choice.

### Mistake 2: Trying to accumulate errors for steps without valid input yet

You cannot calculate total price from the string `"three"` before parsing the quantity. Forcing every step to run creates secondary noise errors or requires fake placeholder values. Split into an **independent validation stage** and a **dependent stage**.

### Mistake 3: Seeing `E[]` in the type and assuming errors are accumulated

`Result<A, Issue[]>` only states that **a returned error can hold a list**. If `flatMap` still stops at the first failure, errors from subsequent checks **will not appear**.

### Mistake 4: Accumulating errors by pushing into a global array

~~~ts
const sharedErrors: string[] = [];

function unsafeCheckName(raw: string): boolean {
  if (raw.trim().length < 2) {
    sharedErrors.push("Name too short");
    return false;
  }
  return true;
}
~~~

With this approach, outcomes depend on earlier calls; tests must reset state; concurrent execution can duplicate or mix errors. Instead, **return a Validation value** containing the current check's error, and merge with a pure function.

### Mistake 5: Relying on async completion order to display errors

Two services completing in nondeterministic order can shuffle the error list across runs. If the UI requires a fixed field order, **attach positions** or preserve input Promise order before merging.

### Mistake 6: Catching every exception and labeling it "invalid data"

Timeouts or database disconnects do not mean the user's email is wrong. **Separate business domain errors from operational errors.** Sensitive details from exceptions or internal logs should not be exposed verbatim to the UI.

### Mistake 7: Treating `readonly` types as absolute runtime immutability

TypeScript `readonly` mainly protects during type checking. For nested data or references retained by other code, enforce ownership rules, appropriate copying, or runtime freezing if required.

## 17. Practice exercises

The exercises use the types/functions defined in this lesson unless instructed to rewrite a portion. Start by **identifying data dependencies** before choosing `flatMap` or `ap`.

### Exercise 1 — Stopping properly at the first error

Create three functions `parseCount(raw)`, `requirePositive(count)`, and `requireWithinLimit(count)`, each returning `Result<number, Issue>`. Chain them with `flatMapResult`. Test `"abc"`, `"-1"`, and `"100"` with limit `10`. Use a trace array to prove subsequent steps do not run when an earlier step fails.

### Exercise 2 — Accumulating errors across three fields

Using `validateProfile`, test `{ displayName: "", email: "bad", ageText: "abc" }`. Predict the error count and `field` order before running. Then swap the application order of fields in the Profile builder and explain why the message list order can change while the **set of errors** does not.

### Exercise 3 — Adding independent rules for name

Require that name is **non-empty**, **at least two characters**, and **at most 50 characters**. Decide whether to report all three errors simultaneously for one field or one representative error. Design an appropriate `validateName` function and explain the trade-off in message usefulness.

### Exercise 4 — Combining stages

Input has email, age, and region code. First validate each field's format and accumulate errors. Once all three are valid, check the rule "region is supported for this age group". Write a result type preserving the input error list and business error, without forcing system errors into input errors.

### Exercise 5 — Validating an independent list

Use `traverseValidation` to check `["An", "", "B", "Minh"]`. The result should contain **two errors**. Add element index to `Issue` or the `field` path so the user knows the exact two invalid positions.

### Exercise 6 — Error-combining laws

Given three error arrays `a`, `b`, `c`, verify in TypeScript that `(a.concat(b)).concat(c)` matches `a.concat(b.concat(c))`. Then try swapping `a` and `b`; explain why the two lists may no longer be equal despite containing the same messages.

### Exercise 7 — Separating business errors from system errors

A username availability API has three outcomes: `available`, `taken`, and `timeout`. Propose a return type distinguishing them. Describe how the UI should respond to each case, and explain why timeout cannot be treated as proof the username is taken.

### Exercise 8 — Designing effect boundaries

An application accepts an order, validates three independent fields, checks inventory, and saves the order. Draw a diagram separating **error-accumulating Validation**, **fail-fast Result**, and **persistence I/O**. Identify which step requires concurrency handling, idempotency, or transactions to avoid duplicate orders.

## Takeaway

**Fail-fast and error accumulation are two error-composition patterns serving two kinds of data relationships.** For steps that **depend on each other's results**, `Result` with `flatMap` stops at the right time and forwards the error. For **independent** steps, `Validation` with `ap` and associative error concatenation returns all errors in one pass.

The most important design decision lies not in function names, but in the **data contract**: do we have valid input for the next step yet, is the failure business data or an infrastructure exception, must error ordering be preserved, and at which boundary do side effects occur? Accumulate errors where checks are independent, stop where genuine dependencies exist, and perform I/O only with clear policies for errors, consistency, and retries.
