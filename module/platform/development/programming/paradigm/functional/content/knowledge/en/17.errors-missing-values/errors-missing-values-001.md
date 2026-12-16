# Representing Absence with Option Types Instead of Null

In real-world programs, not every computation always returns a value: looking up a user by ID may find nothing, reading a configuration may not have a key yet, searching a list for an element may find no match, or a customer may not have selected a delivery zone yet. A familiar way to write this is to return `null` or `undefined`. However, when they are mixed with valid values, callers can easily forget to check, supply a wrong default value, or trigger property-access errors at runtime.

An **option type** (*Option*, also called *Maybe*) turns "having a value or having no value" into a case **explicitly visible in the data type**. Instead of implicitly treating a special value as absence, we distinguish two possibilities: `Some(value)` and `None`. Operations such as `map`, `flatMap`, and `match` help build pipelines without having to manually check for `null` at every step.

This lesson belongs to the **Errors and Missing Values** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand why representing absence with an option type supports clearer reasoning in functional programming; how to convert nullable data at system boundaries; and how to compose pure functions, use immutable data, and distinguish "having no value" from **errors**, **unloaded data**, or **empty but valid values**.

> **Principle:** `None` means "no value" according to the contract of the computation. It **does not mean** "some arbitrary error occurred", nor **should it be automatically replaced with `0`, `false`, or an empty string**.

## 1. Why is `null` easily misleading?

Suppose a function looks up a user by ID:

~~~ts
type User = Readonly<{
  id: string;
  name: string;
}>;

const users: readonly User[] = [
  { id: "U1", name: "Lan" },
  { id: "U2", name: "Minh" }
];

function findUserOrNull(id: string): User | null {
  return users.find(user => user.id === id) ?? null;
}

const found = findUserOrNull("U9");

// If you forget to check for null, reading found.name can cause an error.
// console.log(found.name);
~~~

With `strictNullChecks` enabled, TypeScript warns if the author accesses `found.name` without narrowing the type. But the risk has not vanished: JavaScript code lacks static checking; data from JSON, APIs, or unsafe type assertions can slip through; and a large function can still easily handle `null` inconsistently.

Some common mistake patterns:

~~~ts
const user = findUserOrNull("U9");

// Using ! to force TypeScript to trust that the value definitely exists:
// console.log(user!.name); // Can fail at runtime.

// Can hide the fact that the user does not exist:
const displayName = user?.name ?? "Guest";

// displayName is valid handling if the UI truly wants a fallback label.
// But it cannot replace distinguishing "not found"
// from data-loading errors or permission issues.
~~~

What needs to be avoided is not `null` itself. JavaScript and TypeScript have many useful tools for handling nullable values. The problem arises when **absence carries business meaning yet is not designed and handled as an explicit possibility**.

## 2. The Option model: two named, typed branches

Conceptually, we define:

\[
\operatorname{Option}(A)=\operatorname{None}+\operatorname{Some}(A).
\]

The plus sign here is a **sum type**: a value belongs to exactly one of the two cases. In TypeScript, a *discriminated union* can be used:

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function none<T>(): Option<T> {
  return { kind: "none" };
}
~~~

Illustrative values:

~~~ts
const presentCount: Option<number> = some(0);
const absentCount: Option<number> = none<number>();

const presentFlag: Option<boolean> = some(false);
const emptyButPresent: Option<string> = some("");

// some(0), some(false), and some("") all represent Present values.
// Only none<number>() represents No number.
~~~

Why does this matter? In business calculations, `0` can be free shipping, `false` can be a confirmation answer, and `""` can be valid content in some domains. They **are not automatically synonymous with non-existence**.

### 2.1. Safe branching via `kind`

~~~ts
function describeCount(result: Option<number>): string {
  if (result.kind === "none") {
    return "Count not found";
  }

  // Here TypeScript knows result has the value property.
  return "Count: " + String(result.value);
}

console.log(describeCount(some(0)));         // "Count: 0"
console.log(describeCount(none<number>())); // "Count not found"
~~~

There is no `result.value!` operation to force the value to exist. Branching on `kind` allows the type checker to understand which case the value is in.

### 2.2. What does the Option type actually guarantee?

`Option<T>` helps an interface state clearly that a result may be missing. It **does not automatically guarantee** that `T` contains no `null`: if someone deliberately chooses `T = string | null`, the value `some(null)` can still be represented. In ordinary APIs, there should be a clear convention to **use `None` for non-existence** and `Some(T)` for valid values of the domain.

`Readonly` also only restricts field mutation at the TypeScript type-checking level; it does not automatically freeze nested objects at runtime. Immutability and purity also depend on how values are created and managed.

## 3. Converting `null` and `undefined` to Option at the boundary

In JavaScript, many APIs may return `undefined`, `null`, or another value. We do not need to force every external library to change. Instead, **convert nullable values to Option when data enters the business logic**:

~~~ts
function fromNullable<T>(
  input: T | null | undefined
): Option<T> {
  return input === null || input === undefined
    ? none<T>()
    : some(input);
}

const firstUser = fromNullable(users.find(user => user.id === "U1"));
const missingUser = fromNullable(users.find(user => user.id === "U9"));

console.log(firstUser);
// { kind: "some", value: { id: "U1", name: "Lan" } }

console.log(missingUser);
// { kind: "none" }
~~~

`fromNullable` only collapses the two special values `null` and `undefined` into `none`; valid values such as `0`, `false`, or `""` are preserved.

~~~ts
console.log(fromNullable(0));        // { kind: "some", value: 0 }
console.log(fromNullable(false));    // { kind: "some", value: false }
console.log(fromNullable(""));       // { kind: "some", value: "" }
console.log(fromNullable(null));     // { kind: "none" }
console.log(fromNullable(undefined));// { kind: "none" }
~~~

An important limitation: `fromNullable` is suitable when **both null and undefined have the same meaning of absence**. There are APIs that clearly distinguish "field not provided", "user intentionally set null", and "value present". In those cases, collapsing everything into `None` **loses information**; you need to preserve all three cases with a dedicated sum type rather than using `fromNullable`.

### 3.1. Avoid equating `||` with checking for absence

~~~ts
const freeShipping = 0;

console.log(freeShipping || 30_000); // 30000: wrong if 0 means free.
console.log(freeShipping ?? 30_000); // 0: preserves valid value.

const maybeFee: number | undefined = undefined;
console.log(maybeFee ?? 30_000);     // 30000: only replaces nullish.
~~~

The `||` operator uses *falsy* values (`0`, `false`, `""`, `null`, `undefined`, `NaN`), whereas `??` only replaces `null` or `undefined`. With `Option`, the present/absent choice is explicitly recorded via `kind`, reducing the risk of accidentally using a truthiness check.

## 4. Handling Option with `map`: transforming a value when it exists

One of the most important operations is `map`. It takes an `Option<A>` and a pure function `A -> B`, and returns an `Option<B>`:

\[
\operatorname{map}:(A\to B)\to\operatorname{Option}(A)
\to\operatorname{Option}(B).
\]

~~~ts
function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return input.kind === "some"
    ? some(f(input.value))
    : none<B>();
}

const userName = mapOption(firstUser, user => user.name);
const missingUserName = mapOption(
  missingUser,
  user => user.name
);

console.log(userName);        // { kind: "some", value: "Lan" }
console.log(missingUserName); // { kind: "none" }
~~~

When `input` is `none`, `f` **is not called**. This makes it possible to build a chain of transformations without writing `if (value !== null)` repeatedly.

~~~ts
const displayNameUpper = mapOption(
  mapOption(firstUser, user => user.name),
  name => name.toUpperCase()
);

console.log(displayNameUpper);
// { kind: "some", value: "LAN" }
~~~

If the callback reads the clock, mutates a global variable, or performs I/O, it may no longer be a pure function. `mapOption` helps structure data flow, but it does not automatically eliminate side effects of the function passed in.

## 5. Using `flatMap` when the next step may also be missing

`map` is suitable if `f: A -> B`. But if the next step itself returns `Option<B>`, using `map` produces `Option<Option<B>>`. When steps **depend on the previous result**, `flatMap` (or `bind`/`chain`) is the natural choice:

\[
\operatorname{flatMap}:
\operatorname{Option}(A)\times(A\to\operatorname{Option}(B))
\to\operatorname{Option}(B).
\]

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.kind === "some"
    ? next(input.value)
    : none<B>();
}
~~~

For example, a function that reads a positive integer from a string:

~~~ts
function parsePositiveInteger(raw: string): Option<number> {
  const text = raw.trim();

  if (!/^[1-9]\d*$/.test(text)) {
    return none<number>();
  }

  const numberValue = Number(text);

  return Number.isSafeInteger(numberValue)
    ? some(numberValue)
    : none<number>();
}

const parsed = flatMapOption(
  some("42"),
  parsePositiveInteger
);

const invalid = flatMapOption(
  some("42x"),
  parsePositiveInteger
);

console.log(parsed);  // { kind: "some", value: 42 }
console.log(invalid); // { kind: "none" }
~~~

Difference compared to `mapOption`:

~~~ts
const nested = mapOption(some("42"), parsePositiveInteger);
// Option<Option<number>>

const flattened = flatMapOption(
  some("42"),
  parsePositiveInteger
);
// Option<number>
~~~

`flatMap` does not arbitrarily "strip a layer of data"; it **composes computations while preserving Option semantics**: if there is no value at any step, the final result is `none`.

## 6. Practical example: looking up an optional shipping fee

Suppose we need to generate a shipping quote from a customer ID. A customer may not have selected a zone yet, a zone may not exist in the fee table, and a valid shipping fee may be `0`.

~~~ts
type Customer = Readonly<{
  id: string;
  name: string;
  preferredZoneId: string | null;
}>;

type ShippingQuote = Readonly<{
  customerName: string;
  zoneId: string;
  feeVnd: number;
}>;

const customers: readonly Customer[] = [
  { id: "C1", name: "Lan", preferredZoneId: "Z-N" },
  { id: "C2", name: "Minh", preferredZoneId: null },
  { id: "C3", name: "An", preferredZoneId: "Z-X" }
];

const fees: Readonly<Record<string, number | undefined>> = {
  "Z-N": 0,
  "Z-S": 30_000
};

function findCustomer(id: string): Option<Customer> {
  return fromNullable(customers.find(customer => customer.id === id));
}

function zoneOf(customer: Customer): Option<string> {
  return fromNullable(customer.preferredZoneId);
}

function findFeeVnd(zoneId: string): Option<number> {
  return fromNullable(fees[zoneId]);
}
~~~

Now compose the steps into a function returning `Option<ShippingQuote>`:

~~~ts
function quoteShipping(id: string): Option<ShippingQuote> {
  return flatMapOption(findCustomer(id), customer =>
    flatMapOption(zoneOf(customer), zoneId =>
      mapOption(findFeeVnd(zoneId), feeVnd => ({
        customerName: customer.name,
        zoneId,
        feeVnd
      }))
    )
  );
}

console.log(quoteShipping("C1"));
// { kind: "some", value: {
//   customerName: "Lan", zoneId: "Z-N", feeVnd: 0
// } }

console.log(quoteShipping("C2")); // { kind: "none" }
console.log(quoteShipping("C3")); // { kind: "none" }
console.log(quoteShipping("C9")); // { kind: "none" }
~~~

The processing chain has three missing-value situations that differ in cause:

1. The customer is not found.
2. The customer does not have a delivery zone yet.
3. The zone has a name but has no fee schedule.

All of them map to `None` if **the function's contract only cares whether a quote can be produced**. Specifically, `C1` has a fee of `0` and still returns `Some(quote)`. This is where a truthiness check could break the business logic.

The steps have a clear line of responsibility. `findCustomer` and `findFeeVnd` read immutable sample data; `zoneOf` only converts a nullable field; and the final `mapOption` builds the quote object from values already confirmed to exist.

### Why not return `null` at every step?

The same algorithm could be written with `if` conditions and returning `null`. That is not automatically wrong. The advantage of Option appears when **multiple functions need to be composed**, when "present/absent" needs to propagate across multiple layers without repeating nullable checks, and when readers need to see this semantics clearly in the API signature.

## 7. `match` and `getOrElse`: handling the missing case at the boundary

`Option` should not pass through every application layer indefinitely. At the point where UI is rendered, an HTTP response is constructed, or an action is decided, we usually have to **resolve both cases definitively**.

### 7.1. `matchOption`: forcing both branches to be stated

~~~ts
function matchOption<A, R>(
  input: Option<A>,
  onNone: () => R,
  onSome: (value: A) => R
): R {
  return input.kind === "some"
    ? onSome(input.value)
    : onNone();
}

function renderQuote(id: string): string {
  return matchOption(
    quoteShipping(id),
    () => "Cannot generate shipping quote",
    quote => quote.customerName + ": " + quote.feeVnd + " VND"
  );
}

console.log(renderQuote("C1")); // "Lan: 0 VND"
console.log(renderQuote("C2")); // "Cannot generate shipping quote"
~~~

`matchOption` is beneficial when the two cases require **two different behaviors**. The caller cannot forget the `None` branch while still using this function signature properly.

### 7.2. `getOrElse`: obtaining an intentional fallback value

~~~ts
function getOrElse<T>(
  input: Option<T>,
  fallback: () => T
): T {
  return input.kind === "some"
    ? input.value
    : fallback();
}

const quotedFee = mapOption(
  quoteShipping("C1"),
  quote => quote.feeVnd
);

console.log(getOrElse(quotedFee, () => 30_000)); // 0

const noFee = mapOption(
  quoteShipping("C2"),
  quote => quote.feeVnd
);

console.log(getOrElse(noFee, () => 30_000)); // 30000
~~~

The `fallback` parameter is a **zero-argument function** so that it runs only when the input is `None`. This avoids unnecessary fallback computation; if the fallback function performs I/O, it is also not called in the `Some` branch. However, choosing `30_000` as a fallback fee is only valid if the business **truly allows estimating a default fee**. `getOrElse` should not be used to hide a missing fee schedule that could cause billing inaccuracies.

### 7.3. `orElse`: trying another source while keeping Option

~~~ts
function orElseOption<T>(
  input: Option<T>,
  alternative: () => Option<T>
): Option<T> {
  return input.kind === "some"
    ? input
    : alternative();
}

const preferredFee = findFeeVnd("Z-X");
const fallbackFee = orElseOption(
  preferredFee,
  () => findFeeVnd("Z-S")
);

console.log(fallbackFee); // { kind: "some", value: 30000 }
~~~

`orElseOption` is useful for fallback data sources that **are permitted as substitutes** by contract. If the reason for absence needs to be reported, it may be inappropriate to switch immediately to another source and discard that information.

## 8. Additional operations: filtering an Option and traversing a list

A `filterOption` operation keeps a value when it exists and satisfies a predicate; otherwise it returns `None`:

~~~ts
function filterOption<T>(
  input: Option<T>,
  predicate: (value: T) => boolean
): Option<T> {
  if (input.kind === "none") {
    return none<T>();
  }

  return predicate(input.value)
    ? input
    : none<T>();
}

const affordable = filterOption(
  some(25_000),
  fee => fee <= 30_000
);

const tooExpensive = filterOption(
  some(35_000),
  fee => fee <= 30_000
);

console.log(affordable);  // { kind: "some", value: 25000 }
console.log(tooExpensive);// { kind: "none" }
~~~

On lists, we often need to **transform a sequence of values into Options**, succeeding only if all of them have values. This applies the Applicative `sequence`/`traverse` idea:

~~~ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const collected: B[] = [];

  for (const item of items) {
    const result = f(item);

    if (result.kind === "none") {
      return none<readonly B[]>();
    }

    collected.push(result.value);
  }

  return some<readonly B[]>(collected);
}

const numbers = traverseOption(
  ["12", "30", "5"],
  parsePositiveInteger
);

const invalidNumbers = traverseOption(
  ["12", "oops", "5"],
  parsePositiveInteger
);

console.log(numbers);
// { kind: "some", value: [12, 30, 5] }

console.log(invalidNumbers); // { kind: "none" }
console.log(traverseOption([], parsePositiveInteger));
// { kind: "some", value: [] }
~~~

`traverseOption` in the example uses a locally mutable array to collect results; this data is only returned after completion. That can be compatible with **purity at the function boundary** when the callback is also pure. If the input is empty, no element fails, so the result is `Some([])`, not `None`.

Also note: this traversal **stops immediately at the first `None`**. If you need to record every independent parsing error, you must use a type such as `Validation` with an error-accumulation mechanism, rather than relying on `Option` alone.

## 9. Distinguishing "absent" from "error" and "not yet loaded"

This is the most important part when designing real-world APIs. `Option<T>` gives us two branches: present or absent. However, the three states below are usually **not equivalent**:

| Situation | Meaning | Type to consider |
| --- | --- | --- |
| Lookup succeeded but customer not found | Absence is a valid result | `Option<Customer>` |
| Database could not connect | Lookup operation failed | `Result<Customer, DbError>` or `Result<Option<Customer>, DbError>` |
| UI has not finished loading | Result is not yet known | State type `Loading / Loaded / Failed` |
| User set `0` as the fee | Value exists and equals 0 | `Some(0)` |
| User has not chosen a zone | No choice made yet | `None` |
| Data contains an invalid value | Domain rule violation | `Result<T, ValidationError>` |

### 9.1. `Result` preserves the cause of failure

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DbError = Readonly<{
  code: "timeout" | "disconnected";
  message: string;
}>;

type FindCustomerResponse = Result<Option<Customer>, DbError>;
~~~

The type `Result<Option<Customer>, DbError>` holds **three distinct meanings**:

- `ok: true`, `value: Some(Customer)`: query succeeded and found the customer.
- `ok: true`, `value: None`: query succeeded but found no customer.
- `ok: false`: a query error occurred that needs to be handled or reported.

If an API only returns `Option<Customer>` and turns database errors into `None`, the system may wrongly display "customer not found" when the service is actually experiencing an outage.

### 9.2. Data loading state needs its own type

~~~ts
type LoadState<T> =
  | Readonly<{ status: "idle" }>
  | Readonly<{ status: "loading" }>
  | Readonly<{ status: "loaded"; data: T }>
  | Readonly<{ status: "failed"; message: string }>;

function describeCustomerState(
  state: LoadState<Option<Customer>>
): string {
  switch (state.status) {
    case "idle":
      return "Loading has not started";
    case "loading":
      return "Loading data";
    case "failed":
      return "Unable to load: " + state.message;
    case "loaded":
      return matchOption(
        state.data,
        () => "Customer not found",
        customer => "Hello " + customer.name
      );
  }
}
~~~

This type represents the outer **request lifecycle**, while `Option` represents whether the customer was found within a **successful load result**. Using only `null` for all of "loading", "not found", and "error" loses three distinct meanings.

## 10. Option types and built-in TypeScript facilities

Although an explicit Option is useful, not every TypeScript project needs a dedicated Option library. TypeScript already supports **unions with `undefined`/`null`**, `?.`, `??`, and type narrowing.

~~~ts
function findDisplayName(id: string): string | undefined {
  return users.find(user => user.id === id)?.name;
}

const name = findDisplayName("U9");
const nameForUI = name ?? "Unnamed";
~~~

This can still be a good design if the scope is small, conventions are clear, and there is no need to compose many contextual operations. The strengths of `Option` emerge when:

- You want to **name** the two cases and require consumers to handle them.
- There are multiple `A -> Option<B>` operations that need to be chained with `flatMap`.
- You want to share `map`, `filter`, `match`, `traverse`, or fallback strategies.
- You want to maintain a uniform type contract across multiple modules or languages.

The trade-off is adding wrapper objects, helper functions, and API onboarding effort. For very performance-critical hot paths, measure the cost of allocating `Some`/`None` values and consider a suitable representation. **Do not turn the goal of avoiding `null` into a formalistic requirement to wrap every value in Option.**

### 10.1. Optional properties are not completely identical to Option

In TypeScript, `nickname?: string` allows a property to be absent; it does not itself define a `Some/None` API. When reading the property, the type is typically `string | undefined`, and we can convert it to Option if uniform handling is desired:

~~~ts
type AccountDto = Readonly<{
  id: string;
  nickname?: string;
}>;

function nicknameOption(account: AccountDto): Option<string> {
  return fromNullable(account.nickname);
}

console.log(nicknameOption({ id: "A1" })); // { kind: "none" }
console.log(nicknameOption({ id: "A2", nickname: "" }));
// { kind: "some", value: "" }
~~~

If **missing key** and **key with value undefined** carry different meanings at a JSON/patch boundary, you must check property presence and use a model with more states. A two-branch `Option` may not be enough for certain partial-update APIs.

## 11. Functor and Monad laws make Option composable

`Option` is a simple example showing the benefit of **algebraic laws**. Laws govern value/semantic behavior, not just method names.

### 11.1. Laws of `mapOption`

**Identity:**

\[
\operatorname{mapOption}(x,\mathrm{id})\simeq x.
\]

**Composition:**

\[
\operatorname{mapOption}(\operatorname{mapOption}(x,f),g)
\simeq
\operatorname{mapOption}(x,g\circ f).
\]

Example:

~~~ts
const id = <T>(x: T): T => x;
const double = (n: number): number => n * 2;
const label = (n: number): string => "Number " + n;

const base: Option<number> = some(12);

const identityMapped = mapOption(base, id);
const mappedTwice = mapOption(
  mapOption(base, double),
  label
);
const mappedComposed = mapOption(
  base,
  n => label(double(n))
);

// Compare Options by kind/value, not by === reference.
console.log(identityMapped); // { kind: "some", value: 12 }
console.log(mappedTwice);     // { kind: "some", value: "Number 24" }
console.log(mappedComposed);  // { kind: "some", value: "Number 24" }
~~~

### 11.2. Three Monad laws of `flatMapOption`

With `pure(a) = some(a)`:

1. **Left identity:** \(\operatorname{flatMap}(\operatorname{some}(a),f)\simeq f(a)\).
2. **Right identity:** \(\operatorname{flatMap}(ma,\operatorname{some})\simeq ma\).
3. **Associativity:** \(\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)\simeq\operatorname{flatMap}(ma,a\mapsto\operatorname{flatMap}(f(a),g))\).

These laws allow reorganizing how pure processing steps are composed without altering the present/absent semantics. They should not be misunderstood as permission to **reorder** arbitrary steps; if a later computation needs an earlier result, dependency order still matters. Nor do the laws turn callbacks with side effects into pure functions.

Testing a few examples helps catch incorrect implementations, though it does not prove the laws for all values. For complex applications, *property-based testing* and reasoning from the implementation can be used.

## 12. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `if (value)` to check presence | Confuses `0`, `false`, `""` with missing | Branch on `kind` or check nullish explicitly |
| Using `Some(null)` when null conventionally means missing | Inconsistent two-state model | Convert nullable to Option at the boundary |
| Using `getOrElse` with an arbitrary default | Masks missing data and breaks business logic | Pick defaults per contract, or handle `None` separately |
| Turning every exception into `None` | Loses error details and hurts observability | Use `Result` for failures with a cause |
| Using `map` with a function returning `Option` unhandled | Creates unintended `Option<Option<T>>` | Use `flatMap` when the next step returns Option |
| Using `Option` for loading state | Confuses unknown with non-existent | Separate `LoadState` and `Option` |
| Using `!.` or type assertions to bypass null checks | Runtime errors despite successful compilation | Keep type constraints and handle both cases |
| Wrapping every local variable in Option | Adds unnecessary complexity | Use only where absence is part of the contract |

A special case is **safe-assumption values**: on a display screen, replacing a blank name with "Guest" may be reasonable; in billing, replacing a missing fee with `0` can cause revenue loss. The exact same `getOrElse` technique can be right or wrong depending on business context.

## 13. Process for designing an API that handles missing values

When a function might not produce a result, ask in order:

1. **Is absence a normal outcome?** If not finding anything is valid, `Option<T>` may fit. If an error requires reporting a cause, consider `Result<T,E>`.
2. **How many states actually exist?** Not yet loaded, load failed, and load succeeded with nothing found should not be collapsed into a single `None`.
3. **Does the domain have valid values that are easily confused?** Check `0`, `false`, `""`, empty lists, and `NaN` if numeric data can be invalid.
4. **Convert at the boundary.** Data from libraries, databases, or JSON can be nullable; use `fromNullable` when null/undefined truly share the same meaning of absence.
5. **Compose with the right operation for the intent.** Use `map` for `A -> B` transforms, `flatMap` for `A -> Option<B>` steps, `match` to branch output, and `traverse` for lists of computations.
6. **Apply defaults at the business decision point.** Do not apply defaults too early and erase traces of missing data.
7. **Keep business steps pure and inputs immutable where possible.** Separate I/O from Option handling; test `Some`, `None`, and boundary values separately.

## 14. Practice exercises

**Exercise 1 — Three non-synonymous values.** Given `Some(0)`, `Some(false)`, `Some("")`, and `None`, identify which case actually represents absence. Why does `if (value)` fail to represent the result accurately?

**Exercise 2 — Converting at the boundary.** Write a function `findProduct(id: string): Option<Product>` that retrieves data from an array using `Array.find` without exposing `undefined` in the return type.

**Exercise 3 — map or flatMap?** Given `getUser(id): Option<User>`, `getManagerId(user): Option<string>`, and `formatName(user): string`, choose `mapOption` or `flatMapOption` for each step if the goal is to get an `Option<string>` containing the manager ID, and another operation to get the user's name.

**Exercise 4 — Not losing zero.** The fee table for zone `Z-N` has price `0`, while `Z-X` has no fee. Explain why `findFeeVnd("Z-N")` must be `Some(0)` while `findFeeVnd("Z-X")` is `None`.

**Exercise 5 — Classifying absence vs. error.** A customer lookup service can encounter (a) found, (b) not found, (c) connection timeout. Design a type signature reflecting all three cases and explain why a bare `Option<Customer>` is insufficient.

**Exercise 6 — Default cost.** A delivery app uses `getOrElse(findFeeVnd(zone), () => 0)`. When can this choice cause incorrect charges? Propose a better way to handle `None` if a missing fee schedule is an error condition that must be reported.

**Exercise 7 — List of numbers.** Apply `traverseOption` and `parsePositiveInteger` to `["2","3","4"]`, `["2","x","4"]`, and `[]`. Explain which cases return `Some` and why an empty list does not cause the traversal to fail.

**Exercise 8 — Reasoning with laws.** For `Option<number>`, verify by example that `mapOption(x, n => n)` is equivalent to `x`. When comparing two `Some` values containing objects with different references but identical content, which equality relation should be chosen?

**Reference hints:** Exercise 1: only `None` is absent. Exercise 2: `fromNullable(products.find(product => product.id === id))`. Exercise 3: `flatMapOption(getUser(id), getManagerId)` and `mapOption(getUser(id), formatName)`. Exercise 4: zero is a valid fee, whereas a non-existent key is missing. Exercise 5: `Result<Option<Customer>, DbError>` or an equivalent sum type. Exercise 6: handle `None` with an error message/error type rather than defaulting to free. Exercise 7: respectively `Some([2,3,4])`, `None`, `Some([])`. Exercise 8: identity law; compare structure/value rather than requiring reference equality.

---

**Takeaway:** `Option<T>` turns absence from an implicit `null` convention into a **named, typed, and composable possibility**. `Some` holds any valid value, including `0` and `false`; `None` represents having no value. Use `map` to transform, `flatMap` to chain steps that can be missing, `match` to decide the output, and `getOrElse` when a default is an intentional policy. Most importantly: **do not collapse absence, error, and not-yet-loaded into the same state**; choose types that express the true business meaning.
