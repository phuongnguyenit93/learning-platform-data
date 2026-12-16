# When the Next Computation Depends on the Result of the Previous One

In many programs, a processing step can only be determined **after knowing the value returned by the previous step**. For example, to quote a shipping fee, the system must read the customer ID, look up the customer, retrieve their zone, and only then know which zone's fee schedule to look up. If the ID is invalid, the customer does not exist, or the zone is not yet supported, the workflow cannot proceed normally.

**Monad** helps express this kind of dependency through a function composition operation such as `flatMap` (also called `bind` or `chain`). As a result, computations remain organized into small functions, while contexts such as "may lack a result", "may encounter an error", or "asynchronous" are propagated through steps according to well-defined rules.

This lesson belongs to the **Monad** chapter of the **FUNCTIONAL_PROGRAMMING** module, continuing the mindset of pure functions, immutable data, higher-order functions, composition, and controlling side effects. The goal is to **recognize data dependencies**, understand why `map` and Applicative do not fully express this case, write readable `flatMap` chains, and know when to use `Option`, `Result`, or `Promise`.

## 1. A Concrete Problem: Calculating Shipping Fees from a Customer ID

Suppose an API receives a string `customerId`, then performs the following steps:

1. Parse the string into a positive integer.
2. Use that number to look up the customer.
3. Read the `zone` of the customer just found.
4. Use the `zone` to look up the shipping fee.
5. Return a quote containing the customer's name, zone, and fee.

~~~text
customerId string
        |
        v
 parseCustomerId(raw)
        |  Some(id) or None
        v
 findCustomer(id)
        |  Some(customer) or None
        v
 feeForZone(customer.zone)
        |  Some(fee) or None
        v
 Create ShippingQuote
~~~

The arrows represent **value dependency**: it is impossible to know which number to call `findCustomer` with before parsing the ID; nor is it possible to know which zone to look up before the customer has been found.

A sample dataset:

~~~ts
type Customer = Readonly<{
  id: number;
  name: string;
  zone: string;
}>;

type ShippingQuote = Readonly<{
  customerId: number;
  customerName: string;
  zone: string;
  feeVnd: number;
}>;

const customers: readonly Customer[] = [
  { id: 101, name: "Lan", zone: "north" },
  { id: 102, name: "Minh", zone: "south" },
  { id: 103, name: "An", zone: "unknown" }
];

const zoneFees: Readonly<Record<string, number>> = {
  north: 25_000,
  south: 35_000
};
~~~

`customers` and `zoneFees` are just fixed data used for illustration; real software might fetch them from a database or an API. Distinguishing between these two cases is very important when discussing purity and side effects.

## 2. Why Is `map` Not Enough?

An ordinary pure function has type `A -> B`. When a computation also carries a context, such as `Option<A>` (which may or may not have a value), Functor allows applying a pure function inside the context:

\[
\operatorname{map}:(A\to B)\to M<A>\to M<B>.
\]

However, in the lookup problem, the function retrieving the customer does not return `Customer` directly. It returns `Option<Customer>` because the customer might not be found:

~~~text
findCustomer : number -> Option<Customer>
~~~

If `map` is used to call `findCustomer` inside `Option<number>`, the result type will be:

~~~text
map(findCustomer, Option<number>)
    -> Option<Option<Customer>>
~~~

We have obtained **a context nested inside a context**. As we keep adding the fee lookup step, the nested layers will make the program cumbersome.

What we need is an operation that can call a function `A -> M<B>` based on the value inside `M<A>`, and keep the final result in **a single layer of context**:

\[
\operatorname{flatMap}:M<A>\times(A\to M<B>)\to M<B>.
\]

In plain words: "If the previous computation has a value `a`, use `a` to **create and execute the next computation**; otherwise, the case with no value is handled according to the rules of the context."

The `flatMap` operation is not merely a renaming of `map`: it **allows the next step to be chosen based on the previous value**, while removing an extra layer of context.

## 3. Building `Option` and `flatMapOption` from Scratch

We represent the presence or absence of a value using a discriminated union in TypeScript:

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
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return input.kind === "some"
    ? some(f(input.value))
    : none<B>();
}

function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.kind === "some"
    ? next(input.value)
    : none<B>();
}
~~~

`flatMapOption` has two important branches:

- For `some(a)`, it calls `next(a)` and returns **the exact context** provided by `next`.
- For `none`, it returns `none` and **does not call** `next`. Therefore, subsequent steps do not have to repeatedly check for missing values themselves.

This implementation uses pure functions and creates new `Option` data; it does not mutate the input object. `Readonly` expresses immutability intent in TypeScript type checking, but does not automatically freeze the object at runtime.

### Writing the Steps of the Problem

~~~ts
function parseCustomerId(raw: string): Option<number> {
  const text = raw.trim();
  if (!/^[1-9]\d*$/.test(text)) return none<number>();

  const id = Number(text);
  return Number.isSafeInteger(id)
    ? some(id)
    : none<number>();
}

function findCustomer(id: number): Option<Customer> {
  const customer = customers.find(item => item.id === id);
  return customer === undefined
    ? none<Customer>()
    : some(customer);
}

function feeForZone(zone: string): Option<number> {
  const fee = zoneFees[zone];

  // 0 VND is a valid value; do not treat 0 as "missing".
  return fee === undefined
    ? none<number>()
    : some(fee);
}
~~~

The `findCustomer` function depends on the fixed sample data `customers` in the example. To give a real design clearer purity at the boundary, we can pass the immutable data table as a parameter or pass a pure lookup function. If replaced with a database query, the lookup belongs to the I/O boundary.

### Composing by Dependency with `flatMap`

~~~ts
function quoteShipping(rawId: string): Option<ShippingQuote> {
  return flatMapOption(parseCustomerId(rawId), id =>
    flatMapOption(findCustomer(id), customer =>
      mapOption(feeForZone(customer.zone), feeVnd => ({
        customerId: customer.id,
        customerName: customer.name,
        zone: customer.zone,
        feeVnd
      }))
    )
  );
}

console.log(quoteShipping("101"));
// {
//   kind: "some",
//   value: {
//     customerId: 101, customerName: "Lan",
//     zone: "north", feeVnd: 25000
//   }
// }

console.log(quoteShipping("999")); // { kind: "none" }
console.log(quoteShipping("103")); // { kind: "none" }
console.log(quoteShipping("abc")); // { kind: "none" }
~~~

In this expression, the parameters `id` and `customer` flow from the previous step to the next step, matching the business dependency relationship:

- `findCustomer(id)` is only created when `id` is successfully parsed.
- `feeForZone(customer.zone)` is only created when `customer` has been found.
- The final function constructs `ShippingQuote` purely from the values already obtained, so `mapOption` is sufficient.

**Not every step needs `flatMap`.** Only when the callback returns an `Option<...>` context again is `flatMapOption` needed. If the callback only returns an ordinary value, use `mapOption`.

## 4. Seeing the Difference Between `map`, `flatMap`, and `join` Clearly

For `Option`, we can define an operation that removes one nested layer of context:

~~~ts
function joinOption<T>(input: Option<Option<T>>): Option<T> {
  return input.kind === "some"
    ? input.value
    : none<T>();
}

const nested = mapOption(
  some(101),
  findCustomer
); // Option<Option<Customer>>

const flattened = joinOption(nested); // Option<Customer>
const chained = flatMapOption(some(101), findCustomer);

console.log(flattened.kind); // "some"
console.log(chained.kind);   // "some"
~~~

This can be understood algebraically:

\[
\operatorname{flatMap}(ma,f)
=
\operatorname{join}(\operatorname{map}(f,ma)).
\]

Three kinds of operations:

| Operation | Input function | Result |
| --- | --- | --- |
| `map` | `A -> B` | `M<B>` |
| `map` with a context-returning function | `A -> M<B>` | `M<M<B>>` |
| `flatMap` | `A -> M<B>` | `M<B>` |

`join` shows that a Monad has the ability to flatten nested contexts. However, "flattening" must preserve the **semantics of the context**, rather than arbitrarily discarding a layer of data. With `Option`, `none` propagates; with `Result`, the error is propagated; with lists, `flatMap` concatenates the result lists in order.

## 5. When You Need to Know the Reason for Failure: `Result` Instead of `Option`

`Option` is suitable when you only care about presence or absence. However, a real API often needs to distinguish between **invalid ID**, **customer does not exist**, and **unsupported zone**. We use `Result<T, E>`:

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const success = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const failure = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : failure<B, E>(input.error);
}

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return input.ok
    ? success<B, E>(f(input.value))
    : failure<B, E>(input.error);
}
~~~

When `input` fails, `flatMapResult` preserves `error` without running the next step. The error type `E` must be compatible across steps. To do that without losing information, we use a discriminated error union:

~~~ts
type QuoteError =
  | Readonly<{ type: "invalid-id"; raw: string }>
  | Readonly<{ type: "not-found"; customerId: number }>
  | Readonly<{ type: "unsupported-zone"; zone: string }>;

function parseIdResult(
  raw: string
): Result<number, QuoteError> {
  const parsed = parseCustomerId(raw);
  return parsed.kind === "some"
    ? success<number, QuoteError>(parsed.value)
    : failure<number, QuoteError>({
        type: "invalid-id", raw
      });
}

function findCustomerResult(
  id: number
): Result<Customer, QuoteError> {
  const customer = findCustomer(id);
  return customer.kind === "some"
    ? success<Customer, QuoteError>(customer.value)
    : failure<Customer, QuoteError>({
        type: "not-found", customerId: id
      });
}

function feeForZoneResult(
  zone: string
): Result<number, QuoteError> {
  const fee = feeForZone(zone);
  return fee.kind === "some"
    ? success<number, QuoteError>(fee.value)
    : failure<number, QuoteError>({
        type: "unsupported-zone", zone
      });
}
~~~

Composition:

~~~ts
function quoteShippingResult(
  rawId: string
): Result<ShippingQuote, QuoteError> {
  return flatMapResult(parseIdResult(rawId), id =>
    flatMapResult(findCustomerResult(id), customer =>
      mapResult(feeForZoneResult(customer.zone), feeVnd => ({
        customerId: customer.id,
        customerName: customer.name,
        zone: customer.zone,
        feeVnd
      }))
    )
  );
}

console.log(quoteShippingResult("not-a-number"));
// { ok: false, error: { type: "invalid-id", raw: "not-a-number" } }

console.log(quoteShippingResult("999"));
// { ok: false, error: { type: "not-found", customerId: 999 } }

console.log(quoteShippingResult("103"));
// { ok: false, error: { type: "unsupported-zone", zone: "unknown" } }
~~~

This representation has an advantage: **each step knows how to report its own error**, while the chaining rule in `flatMapResult` decides to stop and preserve the first error. The caller can branch on `error.type` instead of guessing the cause from a message string.

### It Does Not Automatically Collect All Errors

`flatMapResult` as above **stops at the first error**, because the next step may not even exist if the previous step fails. This is natural for a dependent workflow. If you are validating three completely independent form fields and want to collect all three errors at once, an **Applicative Validation** with an error-list combining operation is usually more appropriate.

## 6. Where Do Applicative and Monad Differ?

Both Applicative and Monad can combine values in a context. The distinguishing point lies in **how the next computation is determined**.

~~~text
Applicative: the structure of work is predetermined

    fa : F<A> ----\
                   +---- combine ---- F<C>
    fb : F<B> ----/

Monad: the next step is decided by the previous value

    ma : M<A> -> take a -> choose next(a) : M<B> -> M<B>
~~~

Independent example: loading fee configuration and exchange rates from two unrelated sources to add/convert; we can know both requests before receiving any result. An Applicative interface such as `liftA2` or `Promise.all` usually makes this clear.

Dependent example: we must load the customer profile first, read `regionCode` from the profile, and **only then know** which region API needs to be called. The callback of `flatMap` has access to `Customer` and returns the computation `fetchRegion(customer.regionCode)`.

| Question | Applicative | Monad |
| --- | --- | --- |
| Are the input computations known before having the previous value? | Yes | Not necessarily |
| Typical composition operations | `pure`/`ap`/`liftA2` | `flatMap`/`bind` |
| Value-combining function | `(A, B) -> C` | `A -> M<B>` |
| Primary goal | Combine independent computations in context | Chain value-dependent computations |
| Example | Validate email and name separately | Read customer then look up fee by zone |
| Error handling | Can accumulate errors with Validation | Usually propagates the first error with Result |

**Monad is not opposed to Applicative.** A lawful Monad can generally construct compatible Applicative operations. However, using `flatMap` for everything can obscure inherent independence, leaving opportunities to check multiple errors or initiate independent tasks unexpressed.

## 7. Asynchronous Operations: The Result of the First Call Determines the Second Call

The situation above is especially familiar in programs with I/O. Suppose we must call an API to find a customer, then use the region in the result to call an API to fetch the fee schedule.

~~~ts
type RemoteCustomer = Readonly<{
  id: number;
  name: string;
  regionCode: string;
}>;

type RemoteFee = Readonly<{
  regionCode: string;
  feeVnd: number;
}>;

// Implemented in the I/O layer in a real program.
declare function fetchCustomer(id: number): Promise<RemoteCustomer>;
declare function fetchRegionFee(regionCode: string): Promise<RemoteFee>;

function fetchQuote(
  customerId: number
): Promise<ShippingQuote> {
  return fetchCustomer(customerId).then(customer =>
    fetchRegionFee(customer.regionCode).then(fee => ({
      customerId: customer.id,
      customerName: customer.name,
      zone: fee.regionCode,
      feeVnd: fee.feeVnd
    }))
  );
}
~~~

When the callback of `Promise.prototype.then` returns a `Promise<U>`, it **assimilates** that result, so the final call returns `Promise<U>` instead of `Promise<Promise<U>>`. This is a dependent-chaining style close to `flatMap`.

Writing the same flow with `async/await`:

~~~ts
async function fetchQuoteWithAwait(
  customerId: number
): Promise<ShippingQuote> {
  const customer = await fetchCustomer(customerId);
  const fee = await fetchRegionFee(customer.regionCode);

  return {
    customerId: customer.id,
    customerName: customer.name,
    zone: fee.regionCode,
    feeVnd: fee.feeVnd
  };
}
~~~

`async/await` is often easier to read with multiple sequential steps, but the idea is still **using the previous result to construct the next call**. If `fetchCustomer` rejects, the body after the `await` statement does not continue normally; calling `fetchQuoteWithAwait` returns a rejected promise.

### Why Not Use `Promise.all` for These Two Steps?

It is impossible to properly construct `fetchRegionFee(customer.regionCode)` before having `customer`. The following snippet illustrates a **design error**:

~~~ts
// Wrong: customer.regionCode does not exist yet when issuing the requests.
// await Promise.all([
//   fetchCustomer(customerId),
//   fetchRegionFee(unknownRegionCode)
// ]);
~~~

If after fetching the customer we need to load two pieces of information that are **independent of each other but both depend on the same customer**, we can combine both mindsets:

~~~ts
type RemoteTax = Readonly<{ regionCode: string; taxRate: number }>;
declare function fetchRegionTax(regionCode: string): Promise<RemoteTax>;

async function fetchFeeAndTax(customerId: number) {
  const customer = await fetchCustomer(customerId);

  // Both requests are determined after knowing regionCode.
  const [fee, tax] = await Promise.all([
    fetchRegionFee(customer.regionCode),
    fetchRegionTax(customer.regionCode)
  ]);

  return { customer, fee, tax };
}
~~~

**The first dependent step** is chained sequentially; **the two steps within the second stage are independent** and can be coordinated together. In `Promise.all`, the two promise-creating calls are invoked before awaiting their results, though this does not guarantee parallel CPU execution. If one promise rejects, `Promise.all` does not automatically cancel the remaining task; a separate cancellation mechanism must be used if the API supports it.

## 8. Where Do Side Effects Live?

In the `Option` and `Result` examples, string parsing, number validation, and quote creation can be **pure functions** if the lookup data is an immutable snapshot: the same input gives the same output, without mutating external state.

Conversely, `fetchCustomer` and `fetchRegionFee` perform I/O; data can change, the network can fail, and call timing affects the result. A Monad allows **describing and coordinating** computations with context, rather than automatically turning every step containing I/O into a pure function.

A useful design choice is to let the I/O layer fetch data, then pass the obtained values into the pure business logic:

~~~ts
type QuoteInput = Readonly<{
  customer: RemoteCustomer;
  fee: RemoteFee;
}>;

function makeQuote(input: QuoteInput): ShippingQuote {
  return {
    customerId: input.customer.id,
    customerName: input.customer.name,
    zone: input.fee.regionCode,
    feeVnd: input.fee.feeVnd
  };
}

async function fetchAndMakeQuote(
  customerId: number
): Promise<ShippingQuote> {
  const customer = await fetchCustomer(customerId);
  const fee = await fetchRegionFee(customer.regionCode);
  return makeQuote({ customer, fee });
}
~~~

`makeQuote` can be tested with two static objects, without needing a network. The orchestration layer owns the side effects and the dependencies between requests.

### Is `Promise` Truly a Deferred Computation?

In JavaScript, calling a function that returns a `Promise` usually **starts the work immediately at call time**. `Promise` itself does not guarantee that the task is lazy. If you want to represent an asynchronous job that **only starts when executed**, you can use a zero-argument function:

~~~ts
type Task<A> = () => Promise<A>;

function flatMapTask<A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await first();
    return next(value)();
  };
}

const loadCustomerTask = (id: number): Task<RemoteCustomer> =>
  () => fetchCustomer(id);

const loadFeeTask = (
  customer: RemoteCustomer
): Task<RemoteFee> =>
  () => fetchRegionFee(customer.regionCode);

const loadCustomerAndFee = (
  id: number
): Task<RemoteFee> =>
  flatMapTask(loadCustomerTask(id), loadFeeTask);

// No API call yet when merely creating the Task.
// const fee = await loadCustomerAndFee(101)(); // Starts when calling ().
~~~

Here, `flatMapTask` produces a **description of work that can run later**. Execution still has side effects, but the start time is more explicit. Complete `Task` layers need additional policies for errors, cancellation, retries, and resource management; the version above only illustrates the dependent composition mechanism.

## 9. What Do the Three Monad Laws Guarantee?

An interface named `flatMap` is not enough to make a lawful Monad. Typically, we consider two operations:

\[
\operatorname{pure}: A \to M<A>
\]

\[
\operatorname{flatMap}: M<A>\times(A\to M<B>)\to M<B>.
\]

The fundamental laws are:

**1. Left identity:**

\[
\operatorname{flatMap}(\operatorname{pure}(a),f)=f(a).
\]

If we already have a pure value `a`, putting it into the context and chaining with `f` has the same meaning as calling `f(a)`.

**2. Right identity:**

\[
\operatorname{flatMap}(ma,\operatorname{pure})=ma.
\]

Chaining an operation that merely puts the value back into the context does not change the meaning of the computation.

**3. Associativity:**

\[
\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)
=
\operatorname{flatMap}
\bigl(ma,a\mapsto\operatorname{flatMap}(f(a),g)\bigr).
\]

Changing how valid chained steps are grouped does not alter the result under the context's equivalence relation. This is **not commutativity**: you may not arbitrarily swap the order of two dependent computations.

### Example Checking the Laws with `Option`

~~~ts
const ofOption = some;

const f = (n: number): Option<number> =>
  n > 0 ? some(n * 2) : none<number>();

const g = (n: number): Option<string> =>
  n % 2 === 0 ? some(String(n)) : none<string>();

const a = 3;
const ma: Option<number> = some(a);

const leftIdentity = flatMapOption(ofOption(a), f);
const fDirect = f(a);

const rightIdentity = flatMapOption(ma, ofOption);

const leftAssoc = flatMapOption(
  flatMapOption(ma, f),
  g
);

const rightAssoc = flatMapOption(
  ma,
  x => flatMapOption(f(x), g)
);

// Corresponding pairs have the same content under Option semantics.
console.log(leftIdentity, fDirect);
console.log(rightIdentity, ma);
console.log(leftAssoc, rightAssoc);
~~~

The laws are understood in terms of **equivalence of values and modeled behavior**, not requiring two objects to share the same reference `===`. For `Option`, comparing `kind` and `value` by value is more appropriate.

In real programs, testing a few examples does not replace proving the laws for all values. If callbacks have unmodeled side effects, law-based transformations can alter logs, execution timing, or observable state; you must carefully consider the semantics of the Monad type and those effects.

## 10. `flatMap` Is Not Only for Errors or Promises

`Array.prototype.flatMap` is another familiar example. One input element can produce **zero, one, or many** output elements:

~~~ts
const words = ["fp", "monad"];

const letters = words.flatMap(word => [...word]);

console.log(letters);
// ["f", "p", "m", "o", "n", "a", "d"]
~~~

Here, the callback returns an array for each word. `flatMap` concatenates the resulting arrays into a single array. In other words, the `word` value itself determines **the next list of elements**.

| Context | `pure(x)` | Meaning of `flatMap(mx, f)` |
| --- | --- | --- |
| `Option<T>` | `Some(x)` | If there is a value, run `f`; if missing, remain missing |
| `Result<T,E>` | `Ok(x)` | If succeeded, run `f`; if failed, preserve the error |
| Array | `[x]` | Replace each element with an array and concatenate results |
| `Promise<T>` | `Promise.resolve(x)` | Await the value then run the next promise-returning step |
| `Task<T>` per example | `() => Promise.resolve(x)` | Describe a new job, running the next step upon execution |

These contexts have **different meanings**. One cannot deduce that everything with `flatMap` is automatically lawful; one must know `pure`, the equivalence relation, and how chaining is defined.

## 11. Common Design Mistakes

### 11.1. Using `map` for a Context-Returning Function and Ignoring the Nested Layer

If `parseCustomerId` already returns `Option<number>`, using `mapOption(..., findCustomer)` produces `Option<Option<Customer>>`. Accessing `customer.name` directly will fail type checking. Replace it with `flatMapOption` or `joinOption(mapOption(...))` when you want a single `Option` layer.

### 11.2. Using Default Values to Hide Errors

~~~ts
const customerId = 0; // Do not use 0 to represent every invalid ID.
~~~

If `0` becomes a valid ID in the future, or if the system needs to distinguish an invalid ID from a customer not found, using a default value loses information. `Option` or `Result` accurately represents missing data or failure.

### 11.3. Writing Too Many `flatMap` Calls When a Step Only Transforms Values

Once you have `Customer` and the fee, creating `ShippingQuote` is a pure transformation `(Customer, number) -> ShippingQuote`. Using `map` at the final step expresses intent more clearly than unnecessarily wrapping with `some` or `success` inside `flatMap`.

### 11.4. Confusing Data Dependency with Side-Effect Ordering

Two API calls might need to execute sequentially due to a business requirement on write ordering, even if their inputs are known upfront. Conversely, two independent validations can be described with Applicative even if the runtime executes them sequentially. **Data dependency** and **effect-ordering constraints** are two different reasons for choosing a coordination pattern.

### 11.5. Promising Purity Merely Because a Monad Is Used

`Promise.then`, `flatMapTask`, or `flatMapResult` does not prevent a callback from logging, mutating shared state, or making network calls. Purity is a behavioral property of computations and how effects are managed; the API only supports organizing that model.

### 11.6. Letting a Giant Chain Obscure Business Logic

Even though `flatMap` eliminates repetitive check branches, a chain nested ten steps deep is still hard to read. You can name steps such as `parseId`, `findCustomer`, `loadZone`, `makeQuote`, or use `async/await` to express an asynchronous sequence in order. **Good organization clarifies dependencies**, rather than merely reducing line count.

## 12. Workflow for Choosing the Right Coordination Operation

When facing a multi-step problem, consider the following in order:

1. **Annotate the type of each step.** Is it `A -> B`, `A -> Option<B>`, `A -> Result<B,E>`, or `A -> Promise<B>`?
2. **Find data dependencies.** Do you need to read value `a` to decide the next computation `next(a)`? If yes, you need a chaining form like `flatMap`.
3. **Choose the context matching business needs.** Only missing values -> `Option`; need to preserve error cause -> `Result`; asynchronous operations -> `Promise`/`Task`.
4. **Use `map` for the pure transformation at the end of the chain.** If the callback returns an ordinary value, do not create an extra context layer.
5. **Separate independent segments from dependent segments.** Independent steps can be combined with Applicative; dependent steps run based on the previous result.
6. **Check error, empty, and I/O behavior.** What happens in the second step when the first step fails? Has any task already started? Do side effects need cancellation or rollback?
7. **Keep the API clearly named and test separately.** Test `parseCustomerId`, `findCustomer`, `feeForZone`, then test the full chain with both success and failure cases.

## 13. Practice Exercises

**Exercise 1 — Classify dependencies.** For a travel application, classify the pairs of tasks: (a) load weather and exchange rates for two known locations; (b) look up an airport code from a city name then load flight schedules by that code; (c) validate email and phone number formats; (d) read `userId` from the login session then read that user's cart. Which pairs have a data dependency?

**Exercise 2 — Write `flatMapOption` yourself.** Using an `Option<string>` holding `some("101")`, call `parseCustomerId`, then call `findCustomer`. What is the final result type? If the input is `some("abc")`, is the customer-lookup callback called?

**Exercise 3 — Convert `map` to `flatMap`.** Consider `mapOption(some(101), findCustomer)`. State the exact result type and two ways to turn it into `Option<Customer>`.

**Exercise 4 — Structured errors.** Run `quoteShippingResult` with `"999"`, `"103"`, and `"xyz"`. Explain why using `Option` alone cannot return three distinct failure reasons without adding other information.

**Exercise 5 — Combine dependent and independent steps.** After loading `RemoteCustomer`, the application needs to load the fee schedule and tax for `regionCode`. Design one dependent step to load the customer and one independent step to load fee/tax. Describe when `Promise.all` is appropriate.

**Exercise 6 — Monad laws.** Using `Option`, write three expressions illustrating left identity, right identity, and associativity, using `some`, `none`, and `flatMapOption`. Why can using `===` on two different `Some` objects lead to a wrong conclusion about the laws?

**Exercise 7 — Identify side effects.** A `flatMapTask` callback calls an email-sending API. What do creating the Task, executing the Task, and executing the Task a second time mean? Why is this different from transforming a pure `Option` value?

**Reference hints:** Exercise 1: (b), (d) have data dependencies; (a), (c) are independent. Exercise 2: type `Option<Customer>`; `none` prevents the next lookup step. Exercise 3: `Option<Option<Customer>>`, handled with `joinOption` or `flatMapOption`. Exercise 4: the errors are `not-found`, `unsupported-zone`, and `invalid-id` respectively. Exercise 5: `await fetchCustomer` first, then `Promise.all` for the two operations based on the same `regionCode`. Exercise 6: compare by content/context semantics. Exercise 7: the Task is created without running; each invocation can trigger a new email, so an appropriate I/O policy is needed.

---

**Key takeaway:** When the next computation **depends on the value of the previous computation**, we need a way to compose `A -> M<B>` without creating multiple layers of context. `flatMap`/`bind` is the core Monad tool for this. `Option` propagates absence, `Result` preserves errors, `Promise` chains asynchronous work, and the Monad laws keep how computations are grouped consistent. In real design, distinguish independent steps, keep side effects at the boundary, and use `map` for pure transformations that do not need to create another context.
