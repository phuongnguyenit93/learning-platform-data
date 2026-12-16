# Accumulating Multiple Validation Errors Instead of Stopping at the First Error

In the **`FUNCTIONAL_PROGRAMMING`** module, we use pure functions, immutable data, and composition to build programs we can reason about. The **Applicative** chapter introduces a particularly useful tool for data validation: **running independent validation checks and collecting all errors**, rather than returning only the first error encountered. This is also a clear illustration of the difference between combining computations with Applicative and chaining dependent steps with Monad.

After this lesson, you will be able to:

- Distinguish *fail-fast* validation from *error-accumulating* validation.
- Explain why a `Validation` type with an error-combining operation fits Applicative.
- Implement minimal `map`, `ap`, and `lift3` to validate multiple data fields in TypeScript.
- Choose the right boundary between independent checks and dependent checks; recognize the limitations of introducing side effects into a validation flow.

## 1. The problem: a form can have multiple errors at the same time

Suppose a user submits a registration form:

```json
{
  "name": " ",
  "age": 16,
  "email": "invalid-format"
}
```

We have three independent rules: the name must have at least two characters after trimming whitespace; the age must be an integer from 18 to 120; and the email must have a basic valid format.

With a **fail-fast** approach, the program might report `Name must have at least 2 characters.` and stop. The user fixes the name, resubmits, and only then sees the age error; on the next submission, they see the email error. This approach is appropriate when a later step genuinely requires the earlier step's result, yet quite inconvenient when validating multiple independent fields.

With an **error-accumulating** approach, a single validation pass yields:

```text
name  → Name must have at least 2 characters.
age   → Age must be an integer from 18 to 120.
email → Email format is invalid.
```

What we want can be represented as follows:

```mermaid
flowchart TD
    I["Form input data"] --> N["Validate name"]
    I --> A["Validate age"]
    I --> E["Validate email"]
    N --> C["Applicative: combine results"]
    A --> C
    E --> C
    C --> V["Valid: complete record"]
    C --> X["Invalid: list of all errors"]
```

The branches do not need to wait for one another to know what to check. Only the final step decides whether a valid record can be constructed.

## 2. The `Validation<E, A>` model

We describe the validation outcome using a *sum type*:

```text
Validation<E, A> = Valid(A) | Invalid(E)
```

Where:

- `A` is a successfully validated value, such as `number` or `Registration`.
- `E` carries error information, such as a list of errors containing field names and messages.
- `Valid(a)` contains a usable value; `Invalid(e)` contains errors and **does not** contain a value of type `A`.

Examples:

```text
validateAge(21)  = Valid(21)
validateAge(16)  = Invalid(["Age must be at least 18"])
```

When combining two validation checks, we must handle all four cases:

| Result 1 | Result 2 | Combined result |
| --- | --- | --- |
| `Valid(a)` | `Valid(b)` | `Valid` of the combined value |
| `Invalid(e1)` | `Valid(b)` | `Invalid(e1)` |
| `Valid(a)` | `Invalid(e2)` | `Invalid(e2)` |
| `Invalid(e1)` | `Invalid(e2)` | `Invalid(e1 <> e2)` |

The symbol `<>` means **combining errors**. For example, if errors are represented as lists, `e1 <> e2` is list concatenation. This is the most important operation: **not losing the errors from the other branch when both branches fail**.

Algebraically, the error type needs an **associative** combining operation:

```text
(e1 <> e2) <> e3 = e1 <> (e2 <> e3)
```

A type with such a combining operation is called a **Semigroup**. Concatenating error lists satisfies this condition. Concatenation is **not commutative**: `[name error] <> [age error]` differs in order from `[age error] <> [name error]`. Therefore, the order in which checks are passed into `Applicative` also determines the order in which errors are displayed. If a possibly empty error list is used, concatenation also has the identity element `[]`, forming a **Monoid**.

> **Key point:** `Applicative` by itself does not guarantee error accumulation. This behavior comes from how **`Validation`** defines its application operation and how `E` is combined. `Either` with a standard fail-fast implementation still keeps only one error despite having an Applicative interface.

## 3. Building a pure `Validation` in TypeScript

To see the mechanism directly rather than relying on a library, we implement a small version ourselves. In the example, `E` is fixed as a list of structured `Issue` errors. The `NonEmptyArray` type emphasizes that an `invalid` result must contain **at least one error**.

```ts
type Field = "name" | "age" | "email";

type Issue = Readonly<{
  field: Field;
  message: string;
}>;

type NonEmptyArray<A> = readonly [A, ...A[]];

type Validation<A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: NonEmptyArray<Issue> }>;

const valid = <A>(value: A): Validation<A> => ({
  tag: "valid",
  value,
});

const invalid = (field: Field, message: string): Validation<never> => ({
  tag: "invalid",
  errors: [{ field, message }],
});

// Functor: transform the success value, preserve errors.
const map = <A, B>(
  result: Validation<A>,
  f: (value: A) => B,
): Validation<B> =>
  result.tag === "valid" ? valid(f(result.value)) : result;

// Applicative: apply a function in Validation context
// to a value also in Validation context.
const ap = <A, B>(
  resultF: Validation<(value: A) => B>,
  resultA: Validation<A>,
): Validation<B> => {
  if (resultF.tag === "invalid" && resultA.tag === "invalid") {
    return {
      tag: "invalid",
      errors: [...resultF.errors, ...resultA.errors],
    };
  }

  if (resultF.tag === "invalid") return resultF;
  if (resultA.tag === "invalid") return resultA;

  return valid(resultF.value(resultA.value));
};

// Lift a three-argument curried function into Validation context.
const lift3 = <A, B, C, D>(
  f: (a: A) => (b: B) => (c: C) => D,
  a: Validation<A>,
  b: Validation<B>,
  c: Validation<C>,
): Validation<D> => ap(ap(map(a, f), b), c);
```

`map` transforms the value only when `Valid`. `ap` handles errors from both inputs; if both are `Invalid`, it concatenates the two lists. When both are `Valid`, `ap` applies the function to the value. `lift3` uses `map` and two `ap` calls to bring a three-parameter record constructor into the validation context.

In a generic `Validation<E, A>` implementation, `ap` accepts an additional combining operation for `E`, or is constructed from a `Semigroup<E>`. Fixing `Issue` here keeps the example easy to run while still demonstrating the exact principle.

## 4. Applying it to a registration form

Continuing with the functions and types declared in the previous section:

```ts
type FormInput = Readonly<{
  name: unknown;
  age: unknown;
  email: unknown;
}>;

type Registration = Readonly<{
  name: string;
  age: number;
  email: string;
}>;

const validateName = (value: unknown): Validation<string> => {
  if (typeof value !== "string" || value.trim().length < 2) {
    return invalid("name", "Name must have at least 2 characters.");
  }
  return valid(value.trim());
};

const validateAge = (value: unknown): Validation<number> => {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 18 ||
    value > 120
  ) {
    return invalid("age", "Age must be an integer from 18 to 120.");
  }
  return valid(value);
};

const validateEmail = (value: unknown): Validation<string> => {
  if (
    typeof value !== "string" ||
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
  ) {
    return invalid("email", "Email format is invalid.");
  }
  return valid(value.trim());
};

// Curried pure function: takes one field at a time and creates a new record.
const makeRegistration =
  (name: string) =>
  (age: number) =>
  (email: string): Registration => ({ name, age, email });

const validateRegistration = (input: FormInput): Validation<Registration> =>
  lift3(
    makeRegistration,
    validateName(input.name),
    validateAge(input.age),
    validateEmail(input.email),
  );

const bad = validateRegistration({
  name: " ",
  age: 16,
  email: "invalid-format",
});

const good = validateRegistration({
  name: "  Lan  ",
  age: 24,
  email: "lan@example.com",
});

console.log(bad);
console.log(good);
```

The result of `bad` looks like:

```json
{
  "tag": "invalid",
  "errors": [
    { "field": "name", "message": "Name must have at least 2 characters." },
    { "field": "age", "message": "Age must be an integer from 18 to 120." },
    { "field": "email", "message": "Email format is invalid." }
  ]
}
```

The result of `good` is:

```json
{
  "tag": "valid",
  "value": {
    "name": "Lan",
    "age": 24,
    "email": "lan@example.com"
  }
}
```

Notice three things:

1. **Each check reads only its own raw input.** `validateAge` does not need a valid name before running; `validateEmail` does not need a valid age either.
2. **No `Registration` record is built while errors exist.** Only when every field is `Valid` does `makeRegistration` receive all values and construct the record.
3. **Results do not mutate the input.** Normalizing `name` and `email` creates new strings inside the success result. The validation functions are pure and easy to test with input/output cases.

In TypeScript, function calls evaluate arguments before running `lift3`: all three `validate...` functions are called, and then `ap` combines the results. Applicative **does not require parallel execution**; the core idea is that the combination structure is determined without relying on the success value of a prior check.

The main expression is semantically equivalent to:

```text
Valid(makeRegistration)
  <*> validateName(input.name)
  <*> validateAge(input.age)
  <*> validateEmail(input.email)
```

The `<*>` symbol is commonly used to denote Applicative application; `lift3` simply wraps this style.

## 5. Why do Monad flows usually stop at the first error?

In a fail-fast `Either`/`Result` flow, the `flatMap` or `chain` operator runs the next step only when the current step succeeds:

```ts
// Conceptual illustration, not sharing the Validation type above.
const result = chain(validateName(input.name), (name) =>
  chain(validateAge(input.age), (age) =>
    mapEither(validateEmail(input.email), (email) =>
      ({ name, age, email })
    )
  )
);
```

If `validateName` returns an error, the two steps inside the callback may never execute. This stems from **dependent structure**: the callback of `chain` is given the successful `name` value and granted the power to choose the next step. For independent checks, we do not need that choice power.

| Criterion | Fail-fast `Either`/`Result` flow | Accumulating `Validation` with Applicative |
| --- | --- | --- |
| When two branches fail | Usually keeps the first error | Combines both errors |
| Step structure | Later step can depend on earlier result | Checks must be determinable independently |
| Suitable scenarios | Staged decoding, reading a resource then using it | Validating multiple fields of a form, config, or input data |
| Final value | Present only when the chain of steps succeeds | Present only when all branches succeed |

**Do not assume every Monad must stop early**, or that every Applicative accumulates errors. Both behaviors depend on the data type and how the operators are defined. What matters is that a standard `chain` can let later branches depend on earlier values; forcing accumulating `Validation` into that mechanism tends to break consistency between the two ways of combining.

## 6. Boundaries of independent validation

Not every rule can be applied upfront from the start. Consider an order form with `country` and `postalCode`:

- Checking whether `country` belongs to the supported countries and whether `postalCode` is a string: can be done independently, collecting errors at the same time.
- Choosing the **postal code rule based on the validated country**: requires a valid `country` value, so it is a dependent validation step.

A clean design consists of two phases:

```text
Phase 1 — Applicative
  country valid?     ─┐
  postalCode string? ─┴─> Valid(CountryAndCode) | Invalid([errors])

Phase 2 — Dependent
  If Valid: validate postalCode against the validated country
  If Invalid: return Phase 1 errors
```

If a cross-field rule can be safely evaluated directly from raw input, it can also be written as an independent branch to accumulate alongside the others. However, avoid producing overlapping messages—for example, reporting both `invalid country` and `postalCode has wrong format for country` when the country has not even been identified.

## 7. Common pitfalls

**Calling a batch of validators and keeping only the first error.** Calling all validators is not enough; if `ap` writes `if (resultF invalid) return resultF` before checking both errors, the program is still fail-fast. There must be a branch combining `Invalid(e1)` with `Invalid(e2)`.

**Concatenating errors as unstructured strings.** One long string makes it hard for the UI to attach errors to the right fields, localize messages, or merge results. Use a list of `Issue` objects with `field`, `message` (and possibly `code`), and format messages at the UI layer.

**Equating error accumulation with side effects.** The functions in the examples only return data. For validators that call APIs, log, mutate state, or send network requests, running every branch may be costly or undesirable. Keep pure checks separate from I/O operations; clearly define concurrency, resource limits, and error collection if asynchronous steps are involved.

**Assuming all errors are independent and should all be shown.** Rules with dependencies or duplicate messages should be grouped into phases. Accumulating multiple errors is only useful when the errors are genuinely actionable.

**Confusing email syntax checking with verifying that an email exists.** The regular expression in the example only illustrates simple syntax validation; in a real product, email verification is a separate workflow.

## 8. Practice exercise

Extend the registration example with a `password` field having two **independent** rules: at least 12 characters long and must contain at least one digit. If the password violates both rules, the user should receive **two errors**, instead of just one.

There are two design options:

1. Write two validators returning `Validation` and combine them with Applicative, returning the original password only if both succeed.
2. Write a single pure validator that collects both `Issue`s into a non-empty list on failure. Then combine that validator's result with the remaining fields using Applicative.

Both are valid as long as invariants are preserved: `Invalid` always has at least one error, `Valid` appears only when all required rules pass, and error order is well-defined.

**Check question:** If name is invalid, age is invalid, and email is valid, what does `lift3` return? Does `makeRegistration` run? Answer: `Invalid` containing the name error and age error, in the order passed in; `makeRegistration` is not applied to create a record because three valid values are not available.

Using `Validation` in Applicative style turns a set of independent checks into a pure, strongly typed composition that preserves full error information. When rules begin to depend on values validated in earlier steps, express that dependency as a separate phase so the processing flow remains easy to reason about.
