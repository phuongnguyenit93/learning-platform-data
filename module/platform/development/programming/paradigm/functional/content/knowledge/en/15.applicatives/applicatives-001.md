# Combining Multiple Independent Computations in the Same Context

When building a feature, we often need **multiple values computed independently**, where each value resides in the same kind of context: it may be missing (`Option`), it may be invalid (`Validation`), or its result will arrive in the future (`Promise`). For example, creating a registration profile requires a name, an age, and an email; validating each field can be done without needing the validation results of the other two fields. How do we combine them into a single profile **while preserving the meaning of the context**?

**Applicative** provides the model for this. It lets us take a pure function that expects multiple arguments, lift that function into the context, and then **apply the arguments already in the same context one by one**. Compared to using only `map`, we can combine multiple contextual computations; compared to a Monad's `flatMap`, we explicitly express that the dependency structure between computations does not need to be decided based on a previous result.

This lesson belongs to the **Applicative** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will move from the language model to TypeScript examples: `pure`/`of`, `ap`, `liftA2`, combining `Option`, accumulating multiple validation errors with `Validation`, and coordinating asynchronous tasks. Along the way, we continue practicing pure function thinking, immutable data, higher-order functions, composition, and controlling side effects.

## 1. The problem: three independent computations, one result

A registration screen receives three strings: name, age, and email. Each string needs to be converted into a valid value before creating a profile.

~~~text
Input name  ------> validate name ---------\
                                            \
Input age   ------> validate age  -----------> create Profile
                                            /
Input email ------> validate email --------/

Branches do not need to inspect each other's results to know how to validate.
~~~

Suppose the profile type is:

~~~ts
type Profile = Readonly<{
  name: string;
  age: number;
  email: string;
}>;

const createProfile =
  (name: string) =>
  (age: number) =>
  (email: string): Profile => ({
    name,
    age,
    email
  });
~~~

`createProfile` is a **pure function written in curried form**: instead of taking three arguments at once, it takes one argument at a time and returns a function waiting for the next argument. We have:

~~~text
createProfile:
  string -> (number -> (string -> Profile))

createProfile("Lan"):
  number -> (string -> Profile)

createProfile("Lan")(27):
  string -> Profile
~~~

Currying allows `map` or `ap` to step gradually from a multi-argument function to the final result without breaking the context.

## 2. What do "independent" and "same context" mean?

Two computations `fa: F<A>` and `fb: F<B>` are **structurally independent** if we can determine both without needing to extract the value `A` from `fa` to decide **which computation `fb` to perform**. The function producing the final result may need both `A` and `B`; that does not make the two value-obtaining steps dependent on each other.

**Same context** means the same type constructor `F<_>`: two `Option`s, two `Validation`s, two `Promise`s, etc. The inner types can differ.

| Scenario | Are the two computations structurally independent? | Context |
| --- | --- | --- |
| Validating name and validating email in two separate input fields | Yes | `Validation<string>` |
| Reading price configuration and reading tax configuration independently | Yes | `Promise<number>` |
| Parsing two URL parameters that may be missing | Yes | `Option<A>` and `Option<B>` |
| Fetching `countryId`, then knowing which city API to call | No | The second call depends on the first value |
| Authenticating password, then choosing a query based on user permissions | No | The second query depends on the authentication result |

**Independence does not mean concurrent execution.** Applicative describes combinability at the level of computation structure. An implementation may evaluate sequentially, in parallel, eagerly, or lazily depending on the context and runtime. With `Promise`, concurrent execution also depends on when the tasks are actually started.

## 3. From Functor `map` to Applicative `ap`

A **Functor** has `map` to transform **one** value inside a context:

\[
\operatorname{map}: (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>
\]

For example, given `Option<number>`, we use `map` to double the number if it exists. But if a function needs **two** independent inputs, such as `(a, b) => a + b`, two separate `map` calls are not enough to combine both values into a single result in the same context.

Applicative adds two core operations:

- **`pure`/`of`** puts a plain value into the context `F`.
- **`ap`** applies a **function already inside the context** to a **value inside that same context**.

In abstract type form:

\[
\operatorname{pure}:A\rightarrow F<A>
\]

\[
\operatorname{ap}:F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\]

Written in notation commonly used in functional programming:

~~~text
pure(f) <*> fa                  -> F<B>

pure(f) <*> fa <*> fb           -> F<C>
if f has the form A -> B -> C
~~~

The operator `<*>` is often read as "apply in context." For two arguments, a helper function `liftA2` can be defined:

\[
\operatorname{liftA2}(f,fa,fb)
=
\operatorname{ap}(\operatorname{map}(f,fa),fb),
\]

when `f` is already curried as `A -> B -> C`. If `f` is written to take two arguments, we curry it first.

This is an **interface and semantic laws**, not merely a syntactic style. Each context decides how "no value," "error," or "pending" are combined.

## 4. Implementing a small Applicative with `Option`

First, consider a context where a value may be missing:

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const some = <T>(value: T): Option<T> => ({
  kind: "some",
  value
});

const none = <T>(): Option<T> => ({
  kind: "none"
});

function mapOption<A, B>(
  fa: Option<A>,
  f: (value: A) => B
): Option<B> {
  return fa.kind === "some"
    ? some(f(fa.value))
    : none<B>();
}

function apOption<A, B>(
  ff: Option<(value: A) => B>,
  fa: Option<A>
): Option<B> {
  if (ff.kind === "none" || fa.kind === "none") {
    return none<B>();
  }

  return some(ff.value(fa.value));
}
~~~

In this implementation, `some` plays the role of `pure`; `apOption` preserves a `some` result **only when both the function and the argument are present**. If either side is missing, the result is `none`.

We can also define `lift2Option` to combine a two-argument function:

~~~ts
function lift2Option<A, B, C>(
  f: (a: A, b: B) => C,
  fa: Option<A>,
  fb: Option<B>
): Option<C> {
  const partlyApplied = mapOption(
    fa,
    (a: A) => (b: B) => f(a, b)
  );

  return apOption(partlyApplied, fb);
}

const sumPresent = lift2Option(
  (a: number, b: number) => a + b,
  some(10),
  some(20)
);
// { kind: "some", value: 30 }

const missingSum = lift2Option(
  (a: number, b: number) => a + b,
  some(10),
  none<number>()
);
// { kind: "none" }
~~~

Design note: `mapOption`, `apOption`, and `lift2Option` are higher-order functions; when given pure callbacks, they do not mutate inputs or external state. `Readonly` in TypeScript types expresses immutability intent at type-checking time, but **does not automatically deep-freeze** objects at runtime.

### Combining three independent computations

The validators below return `Option`; to keep focus on Applicative, the email validation rule is only illustrative and does not replace full email validation in a production system.

~~~ts
function parseName(raw: string): Option<string> {
  const name = raw.trim();
  return name.length > 0 ? some(name) : none<string>();
}

function parseAge(raw: string): Option<number> {
  const text = raw.trim();
  if (!/^(0|[1-9]\d*)$/.test(text)) return none<number>();

  const age = Number(text);
  return Number.isSafeInteger(age) && age > 0
    ? some(age)
    : none<number>();
}

function parseEmail(raw: string): Option<string> {
  const email = raw.trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
    ? some(email)
    : none<string>();
}

const parsedName = parseName(" Lan ");
const parsedAge = parseAge("27");
const parsedEmail = parseEmail("lan@example.com");

const profileOption = apOption(
  apOption(
    mapOption(parsedName, createProfile),
    parsedAge
  ),
  parsedEmail
);

// {
//   kind: "some",
//   value: { name: "Lan", age: 27, email: "lan@example.com" }
// }
~~~

Reading the expression from inside out: `mapOption(parsedName, createProfile)` produces `Option<(age) => (email) => Profile>`; `apOption(..., parsedAge)` produces `Option<(email) => Profile>`; the final `apOption` produces `Option<Profile>`.

If `parsedAge` is `none`, the result is also `none`, but **producing `parsedEmail` does not depend on age**. We know upfront which three fields need to be validated.

## 5. The problem with `Option`: not knowing what went wrong

When any of the three fields is invalid, `Option` returns `none`. That works for the question "is all data present or not?", but it does not help the UI display detailed messages.

~~~ts
const incomplete = apOption(
  apOption(
    mapOption(parseName(""), createProfile),
    parseAge("17")
  ),
  parseEmail("not-an-email")
);

// { kind: "none" }
~~~

The application cannot tell from this single result whether the name was empty or the email was malformed. If we want to present **all independent validation errors in one pass**, we need a context that retains error information and has a meaningful combination operation.

This is where Applicative shows a major strength: **combining independent validation results and accumulating errors**.

## 6. `Validation`: an error-accumulating Applicative

Design a type with two states: valid with a value, or invalid with a list of error messages.

~~~ts
type Validation<T> =
  | Readonly<{ tag: "valid"; value: T }>
  | Readonly<{ tag: "invalid"; errors: readonly string[] }>;

const valid = <T>(value: T): Validation<T> => ({
  tag: "valid",
  value
});

const invalid = <T>(
  ...errors: string[]
): Validation<T> => ({
  tag: "invalid",
  errors
});

function mapValidation<A, B>(
  input: Validation<A>,
  f: (value: A) => B
): Validation<B> {
  return input.tag === "valid"
    ? valid(f(input.value))
    : invalid<B>(...input.errors);
}

function apValidation<A, B>(
  ff: Validation<(a: A) => B>,
  fa: Validation<A>
): Validation<B> {
  if (ff.tag === "invalid" && fa.tag === "invalid") {
    return invalid<B>(...ff.errors, ...fa.errors);
  }

  if (ff.tag === "invalid") {
    return invalid<B>(...ff.errors);
  }

  if (fa.tag === "invalid") {
    return invalid<B>(...fa.errors);
  }

  return valid(ff.value(fa.value));
}
~~~

Unlike `apOption`, `apValidation` concatenates the error lists when **both sides fail**. Error lists have an associative concatenation operation and the empty list as an identity element. This error-combination approach relies on the **Semigroup** structure of non-empty error lists in the failure branch, or the Monoid of lists in general.

Some independent validation functions:

~~~ts
function validateName(raw: string): Validation<string> {
  const name = raw.trim();
  return name.length > 0
    ? valid(name)
    : invalid<string>("Name cannot be empty");
}

function validateAdultAge(raw: string): Validation<number> {
  const text = raw.trim();
  if (!/^(0|[1-9]\d*)$/.test(text)) {
    return invalid<number>("Age must be a valid integer");
  }

  const age = Number(text);
  return Number.isSafeInteger(age) && age >= 18
    ? valid(age)
    : invalid<number>("Age must be at least 18");
}

function validateEmail(raw: string): Validation<string> {
  const email = raw.trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
    ? valid(email)
    : invalid<string>("Invalid email");
}
~~~

Combining the three results using the same pattern used for `Option`:

~~~ts
const registration = apValidation(
  apValidation(
    mapValidation(validateName(" "), createProfile),
    validateAdultAge("17")
  ),
  validateEmail("invalid-email")
);

console.log(registration);
// {
//   tag: "invalid",
//   errors: [
//     "Name cannot be empty",
//     "Age must be at least 18",
//     "Invalid email"
//   ]
// }
~~~

**Why can all three errors be accumulated?** The name validation result does not dictate how age or email are validated. `apValidation` can receive all three results and combine the errors in left-to-right order.

If all fields are valid, the same structure returns `{ tag: "valid", value: Profile }`. Adding a fourth field mainly involves adding an independent validator and one more combination step; there is no need to build a nested `if` tree for every error combination.

### When there are dependencies between validation steps

Suppose the `postalCode` field must be validated according to the **already validated country**. In that case, `country` must be obtained first before deciding which postal code validator to use. Such a value-dependent step fits `flatMap`/`bind`, or splitting the process into **phases**: the first phase accumulates independent errors, and the next phase performs the dependent validation only once the required input is available.

Do not try to force a value-dependent step to look "independent" just to exploit error accumulation. Applicative tells us **which coordination structure is predetermined**, rather than replacing every form of control flow.

## 7. Comparing `map`, `ap`, and `flatMap`

Three operations frequently appear side by side in functional programming literature:

| Operation | Meaning | Abstract type form |
| --- | --- | --- |
| Functor `map` | Transform a single result inside a context | `F<A> + (A -> B) -> F<B>` |
| Applicative `ap` | Apply a function in context to an argument in context | `F<(A -> B)> + F<A> -> F<B>` |
| Monad `flatMap`/`bind` | Use the previous result to **choose the next computation** | `F<A> + (A -> F<B>) -> F<B>` |

With Applicative, we can write:

~~~text
validName  : Validation<string>
validAge   : Validation<number>
validEmail : Validation<string>

createProfile : string -> number -> string -> Profile

pure(createProfile) <*> validName <*> validAge <*> validEmail
  : Validation<Profile>
~~~

With Monad, the next computation can be created **after** reading the previous value:

~~~ts
// Illustrating data dependency, not part of the Validation implementation above.
type Country = Readonly<{ code: string }>;
type City = Readonly<{ id: string; countryCode: string }>;

declare function loadCountry(): Promise<Country>;
declare function loadCities(countryCode: string): Promise<City[]>;

async function loadCountryAndCities() {
  const country = await loadCountry();
  const cities = await loadCities(country.code);
  return { country, cities };
}
~~~

The right argument `loadCities(country.code)` cannot be determined before receiving `country`. This is a genuine data dependency.

**A lawful Monad can also perform Applicative-style combinations**, but using `flatMap` for everything obscures important information about independence. Moreover, error-accumulating `Validation` does not behave like a fail-fast `Either`: when a later step depends on a value that the earlier step failed to provide, validation cannot generally continue merely by concatenating errors.

## 8. Combining `Promise`: independent asynchronous tasks

In JavaScript, `Promise.all` is a familiar way to combine multiple independent asynchronous tasks. For example, base price and shipping fee are loaded from two different sources:

~~~ts
async function totalWithShipping(
  loadBasePrice: () => Promise<number>,
  loadShipping: () => Promise<number>
): Promise<number> {
  const pricePromise = loadBasePrice();
  const shippingPromise = loadShipping();

  const [price, shipping] = await Promise.all([
    pricePromise,
    shippingPromise
  ]);

  return price + shipping;
}
~~~

The summation function only needs two numeric values; reading the price and shipping fee **does not depend on each other's result**. `Promise.all` waits for both to succeed and returns a tuple of results in input order, regardless of completion order. We can build `lift2Promise` to separate the pure combination part:

~~~ts
async function lift2Promise<A, B, C>(
  f: (a: A, b: B) => C,
  fa: Promise<A>,
  fb: Promise<B>
): Promise<C> {
  const [a, b] = await Promise.all([fa, fb]);
  return f(a, b);
}

const totalPromise = lift2Promise(
  (price: number, shipping: number) => price + shipping,
  Promise.resolve(120_000),
  Promise.resolve(15_000)
);

totalPromise.then(console.log); // 135000
~~~

We need to distinguish the **combination model** from the **actual execution mechanism**:

- `Promise.all` **does not start tasks by itself**. In the first example, calling `loadBasePrice()` and `loadShipping()` starts both tasks before awaiting them together.
- Two tasks may wait on I/O concurrently; that does not guarantee two CPU-heavy computations run in parallel across multiple cores.
- If one promise rejects, `Promise.all` rejects accordingly without **automatically canceling** the remaining tasks. If cancellation is needed, an API-provided mechanism such as `AbortSignal` must be used.
- Two operations with side effects should not be combined if their execution order is part of the business contract. `Promise.all` is appropriate when results are independent and starting them together is permitted.

In the example, the data-loading functions and `console.log` form the side-effect boundary; `(price, shipping) => price + shipping` is the pure computation. Using Applicative does not eliminate I/O, but it clearly marks where multiple results are coordinated.

## 9. From `liftA2` to `sequence` and `traverse`

With two or three independent computations, we can combine them directly using `ap`. If we have a whole list of computations in the same context, we often want to **turn a list of contexts into a context containing a list**:

\[
\operatorname{sequence}: [F<A>]\rightarrow F<[A]>.
\]

For example, `[Option<number>]` into `Option<number[]>`: if all elements exist, we get the list; if one element is missing, the result is missing.

~~~ts
function sequenceOption<T>(
  items: readonly Option<T>[]
): Option<readonly T[]> {
  const result: T[] = [];

  for (const item of items) {
    if (item.kind === "none") return none<readonly T[]>();
    result.push(item.value);
  }

  return some<readonly T[]>(result);
}

console.log(sequenceOption([some(2), some(4), some(6)]));
// { kind: "some", value: [2, 4, 6] }

console.log(sequenceOption([some(2), none<number>()]));
// { kind: "none" }

console.log(sequenceOption([]));
// { kind: "some", value: [] }
~~~

This is a concrete implementation of `sequence` for `Option`, using **local** state mutation to avoid copying arrays repeatedly. Semantically, it is equivalent to combining `Option`s sequentially with Applicative. The benefit is that the result preserves element order; when the input is empty, nothing fails, so an empty list inside `some` is returned.

`traverse` combines the step of **mapping each element into a context** with `sequence`. For `Option`, a straightforward version is:

~~~ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const values: B[] = [];

  for (const item of items) {
    const checked = f(item);
    if (checked.kind === "none") return none<readonly B[]>();
    values.push(checked.value);
  }

  return some<readonly B[]>(values);
}

const parsedNumbers = traverseOption(
  ["10", "20", "30"],
  parseAge
);
// { kind: "some", value: [10, 20, 30] }
~~~

Here, `traverseOption` stops early upon encountering `none`; this matches `Option` semantics. An error-accumulating `traverseValidation` would need to check all elements and concatenate their error lists rather than stopping at the first error.

`sequence` and `traverse` are natural generalizations of combining multiple independent computations in a context. They do not have to be implemented as nested `ap` calls to carry Applicative semantics.

## 10. Fundamental Applicative laws

Having an API named `pure` and `ap` is not enough to guarantee a lawful Applicative. The operations must satisfy laws ensuring that **composition does not arbitrarily alter meaning**. In the notation below, `<*>` is `ap`, `id(x) = x`, and `compose(f)(g)(x) = f(g(x))`.

| Law | Expression | Intuition |
| --- | --- | --- |
| Identity | `pure(id) <*> v = v` | Applying a do-nothing function preserves the context. |
| Homomorphism | `pure(f) <*> pure(x) = pure(f(x))` | A pure computation gives the same result whether lifted before or after application. |
| Interchange | `u <*> pure(y) = pure(f => f(y)) <*> u` | A pure value can be supplied to application in two equivalent ways. |
| Composition | `pure(compose) <*> u <*> v <*> w = u <*> (v <*> w)` | Composing functions in context is consistent with function composition structure. |

Additionally, `map` must typically be compatible with `pure` and `ap`:

\[
\operatorname{map}(f,fa)
\equiv
\operatorname{ap}(\operatorname{pure}(f),fa).
\]

Equality here means **equivalence under the semantics of the context**, not necessarily object reference identity. With `Validation`, error combination relies on an associative operation; if errors are combined in a non-associative way, results can change when expressions are regrouped.

The laws generally assume that passed-in functions are **pure** and values are within valid domains. If a callback prints logs, mutates a global variable, or reads a clock, two rewrites that are value-equivalent may differ in observable behavior. Algebraic laws are not a license to arbitrarily reorder side effects.

## 11. Strengths and trade-offs in software design

The value of Applicative goes beyond replacing nested `if`s with `ap`. It provides a way to represent computation flow:

- **Explicit independence:** readers know the next validation or data fetch does not need to be selected from the previous step's result.
- **Reuse of pure functions:** `createProfile`, price addition, and validators do not need to know about the specific context.
- **Swapping error-handling policies:** with the same result-combining shape, `Option` expresses presence/absence while `Validation` can accumulate a list of errors.
- **Easy composition of multiple inputs:** from `ap` and `liftA2` to `sequence`/`traverse`.
- **Enabling suitable execution strategies:** some contexts can run independent tasks concurrently; others use sequential order or lazy evaluation.

On the flip side, an overly generic API can make code harder for beginners to read, especially with curried functions and multiple layers of generics. If you only need to add two plain numbers, `a + b` is clearer than a chain of combinators. If a later step depends on data from an earlier step, use Monad-style coordination or separate phases clearly. When dealing with asynchrony, consider resources, errors, task cancellation, and side-effect ordering rather than relying solely on the word "independent."

## 12. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Applicative is a way to run in parallel." | Applicative describes combining independent computations; parallel execution is an implementation/context decision. |
| "`map` is enough to combine any number of contextual values." | `map` transforms one context; `ap`/`liftA2` combine multiple contexts. |
| "Having `ap` automatically means it is lawful." | It must satisfy the identity, homomorphism, interchange, and composition laws. |
| "`Validation` always stops at the first error." | Applicative `Validation` can accumulate errors if `ap` is defined to combine errors. |
| "Independent combination means the final result doesn't use both values." | The final function can still need both; independence refers to how **input computations are chosen and constructed**. |
| "`Promise.all` automatically cancels remaining tasks if one fails." | No; it rejects early without automatically canceling the other promises. |
| "Currying is mandatory for every Applicative API." | No; currying is a convenient representation for `ap`, whereas `liftA2` can take a regular two-argument function. |
| "Applicative can always replace Monad." | No; data dependencies that choose the next computation require `flatMap`/`bind`. |

## 13. Practice exercises

**Exercise 1 — identifying independence.** In a ticket-booking application, classify the following pairs: (a) validating email format and phone number format; (b) fetching a flight code and using it to load the price; (c) loading exchange rates and transaction fees from two independent sources. Which pairs can be expressed directly with Applicative?

**Exercise 2 — combining two `Option`s.** Use `lift2Option` to combine `some("Lan")` and `some(27)` into an object `{ name, age }`. What is the result if age is `none<number>()`?

**Exercise 3 — changing the error policy.** If both `validateName` and `validateEmail` return `invalid`, why does the `Validation` combination above retain both error messages while `Option` loses that information?

**Exercise 4 — checking dependencies.** You must validate a promo code's expiration date in the time zone of the country selected by the user. If the country must first be looked up from an identifier, explain where data dependency must be handled and which steps can still be validated independently.

**Exercise 5 — testing the identity law.** With `some(5)` and `none<number>()`, compare `apOption(some(x => x), value)` with `value` by value. Why is using `===` to compare `Option` objects not an appropriate way to test this law?

**Exercise 6 — managing Promises.** If `loadBasePrice()` succeeds but `loadShipping()` rejects, what does `Promise.all` return? Does it automatically cancel fetching the base price? If two calls mutate the same database record, should they run concurrently by default?

**Exercise 7 — `sequence` and the empty set.** Explain why `sequenceOption([])` returns `some([])` instead of `none`. With an error-accumulating `traverseValidation`, what happens when three elements at different positions are invalid?

**Reference hints:** Exercise 1: (a) and (c) are independent; (b) is dependent. Exercise 2: `some({name:"Lan",age:27})` or `none`. Exercise 3: `apValidation` concatenates the error lists of both invalid inputs. Exercise 4: choosing the validator after knowing the country is dependent; other fields can be validated independently in the first phase. Exercise 5: compare `kind` and `value` by content. Exercise 6: the combined promise rejects, and the other task is not automatically canceled; the I/O contract must be considered. Exercise 7: no element failed, so the empty success list is returned; an error-accumulating `Validation` combines all three errors.

---

**Key takeaway:** Applicative solves the problem of **combining multiple independent computations in the same context**, by lifting a pure function into the context and applying contextual arguments via `ap` or `liftA2`. `Option` expresses the presence of all values, `Validation` can accumulate multiple errors, and `Promise.all` illustrates coordinating independent asynchronous tasks. What matters is understanding **structural independence**, the laws to preserve, and the side-effect policy of each context.
