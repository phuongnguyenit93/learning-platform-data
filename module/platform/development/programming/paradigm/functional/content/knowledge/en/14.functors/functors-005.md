# Distinguishing `map` from Side-Effectful Loops

In JavaScript/TypeScript, both snippets below can produce a list of prices discounted by 10%:

```ts
const prices = [100, 200, 300];

const discounted = prices.map((price) => price * 0.9);
// [90, 180, 270]
```

```ts
const prices = [100, 200, 300];
const discounted: number[] = [];

for (const price of prices) {
  discounted.push(price * 0.9);
}
// [90, 180, 270]
```

The results are equal, yet the expressions differ. `map` emphasizes **mapping each input value to an output value**, whereas the loop expresses step-by-step execution, including updating the `discounted` container. This does **not** mean every loop causes dangerous side effects, or that simply using `map` means you have written a pure function.

In *functional programming* thinking, a more important question than syntax is: **Does the transformation function depend on hidden state, mutate shared data, or produce externally observable effects?** In the **Functor** chapter, we will view `map` both as an array-processing tool and as a specific instance of mapping a function over values inside a *context*. From there, we can tell when to use `map` and when to use a loop or `forEach` to orchestrate side effects.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **data mapping** and **executing a side-effectful loop**.
2. Recognize that `Array.prototype.map` **returns a new array** yet can still run an impure callback or return elements sharing references with the input.
3. Explain the relationship between `map` and **Functors**, including the identity and composition laws.
4. Refactor code that mixes computation and I/O into a **pure transformation core** and a **side-effect orchestration shell**.
5. Choose appropriately among `map`, `filter`, `reduce`, `forEach`, `for...of`, and `Promise.all` based on intent and execution requirements.
6. Evaluate the pros and cons of immutability, new array allocation, local mutation, asynchronous processing, and large-data scenarios.

## 1. `map` Expresses a Transformation

Conceptually, the `map` operation takes a structure `F<A>` and a function `f: A → B`, then constructs a structure `F<B>` by applying `f` to the values inside:

\[
\operatorname{map}: (A\to B)\to F(A)\to F(B).
\]

For arrays, `F<A>` is `Array<A>`. Each input element of type `A` is turned into an output element of type `B`, and the output array preserves the corresponding positional order. For example:

```ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

type Label = Readonly<{
  code: string;
  displayPrice: string;
}>;

const products: readonly Product[] = [
  { sku: 'BOOK-1', priceCents: 1250 },
  { sku: 'TOOL-2', priceCents: 2000 },
];

const toLabel = (product: Product): Label => ({
  code: product.sku,
  displayPrice: String(product.priceCents) + ' cents',
});

const labels = products.map(toLabel);
// [
//   { code: 'BOOK-1', displayPrice: '1250 cents' },
//   { code: 'TOOL-2', displayPrice: '2000 cents' }
// ]
```

The function `toLabel` only reads its argument and creates a new object. For the same input, it returns the same contents; it does not log, mutate the original product, or access a database. This is an example of a **pure function** and an easy-to-reason-about use of `map`.

Some important characteristics of `Array.prototype.map`:

- `map` invokes the callback on **existing** elements of the array and creates a **new result array**.
- The callback is called with `(value, index, array)`; if only the value is needed, declare and use a single parameter.
- For *sparse arrays*, empty slots with no elements **do not trigger the callback** and remain empty slots in the result; do not confuse this with "every slot has the value `undefined`."
- `map` is **eager** on JavaScript arrays: calling `map` runs the traversal immediately. It does not defer computation merely because the callback is a lambda.

In typical data-processing practice, we prefer **dense arrays** to avoid surprises from empty slots.

## 2. Loops Can Produce Equivalent Results and Are Not Inherently "Bad"

We can write a transformation using a loop:

```ts
function toSquares(values: readonly number[]): number[] {
  const result: number[] = [];

  for (const value of values) {
    result.push(value * value);
  }

  return result;
}

toSquares([2, 3, 4]); // [4, 9, 16]
```

In this example, `push` mutates a **newly created local array**. While the function runs, no external code holds a reference to `result`, and the input `values` is not mutated. Thus, the function can have **externally observable pure behavior**, even though it uses local mutation to build its result. Distinguish these cases:

| Approach | What gets mutated? | Are side effects observable externally? |
| --- | --- | --- |
| `values.map((x) => x * x)` | Allocates a new result array; does not mutate `values` | No, if the callback is pure |
| `for...of` loop with `result.push(...)` | The locally created `result` array | Typically no, if no reference escapes during computation |
| `values.forEach((x) => console.log(x))` | Writes to the logging output | Yes |
| `values.map((x) => { shared.push(x); return x; })` | The shared `shared` array | Yes |
| `values.map((x) => { x.score++; return x; })` | Input element objects | Yes, if those objects are shared |

**Purity** is concerned with the **dependencies and observable effects** of a computation, not whether the source code contains a loop, `let`, or `push`. An optimized algorithm can use mutation within a controlled private scope while still providing a deterministic API that does not modify its inputs.

Conversely, a callback written as a lambda and passed to `map` can still have side effects. The `map` syntax does not automatically protect against that.

## 3. Using `map` Solely for Side Effects Misrepresents the API's Intent

Consider this snippet:

```ts
const users = ['An', 'Bình', 'Chi'];

const ignored = users.map((user) => {
  console.log('Hello ' + user);
});

// ignored has type void[] and value [undefined, undefined, undefined].
```

The callback does not return a useful transformed result. Yet `map` still allocates an output array. The return value is discarded and the real goal is simply **logging**. Clearer expressions are:

```ts
users.forEach((user) => {
  console.log('Hello ' + user);
});
```

Or:

```ts
for (const user of users) {
  console.log('Hello ' + user);
}
```

In this case, `forEach` and `for...of` state clearly that the program **performs an action on each element**. `forEach` returns `undefined` and does not allocate a corresponding result array. A `for...of` loop allows `break`, `continue`, and `await` in the appropriate context.

Side effects are not inherently bugs. Logging, saving data, calling APIs, updating UI, and writing to devices are all essential software activities. The key point is **not hiding those activities inside a transformation where readers expect to reason in terms of input data → output data**.

For ordered or failable side effects, an explicit loop often makes it easier to place error handling, early exit, and retries in the right spots.

## 4. Using `map` Does Not Guarantee Pure Callbacks

### 4.1. Writing to External State

```ts
const auditTrail: string[] = [];
const numbers = [2, 3, 4];

const doubled = numbers.map((number) => {
  auditTrail.push('Processed ' + number);
  return number * 2;
});

// doubled    = [4, 6, 8]
// auditTrail = ['Processed 2', 'Processed 3', 'Processed 4']
```

The `doubled` array looks right, yet the callback also mutates `auditTrail`. If you only inspect the return value of `map`, you will miss this effect. The same call can leave different state if `auditTrail` already contained entries or is used by other code.

A pure version keeps audit data in the **return value**:

```ts
type Processed = Readonly<{
  value: number;
  auditMessage: string;
}>;

const processed: Processed[] = numbers.map((number) => ({
  value: number * 2,
  auditMessage: 'Processed ' + number,
}));

const doubled = processed.map((entry) => entry.value);
const messages = processed.map((entry) => entry.auditMessage);
```

When messages are produced merely as **data**, the program has not logged anything yet. If actual logging is required, an outer layer can receive `messages` and emit them according to the chosen policy.

### 4.2. Reading Mutable Variables in a Closure

```ts
let multiplier = 2;

const scale = (numbers: readonly number[]): number[] =>
  numbers.map((number) => number * multiplier);

scale([3]); // [6]
multiplier = 5;
scale([3]); // [15], even though the argument is still [3]
```

Here `map` does not write externally, yet `scale` **depends on hidden mutable state**, causing the same public input to produce different outputs. Turn that dependency into an explicit argument:

```ts
const scale = (
  numbers: readonly number[],
  multiplier: number,
): number[] => numbers.map((number) => number * multiplier);

scale([3], 2); // [6]
scale([3], 5); // [15]
```

Having a **closure** or **free variable** does not by itself make a function impure; what matters is whether that variable can change, points to mutable data, or introduces a non-deterministic dependency.

### 4.3. Mutating the Input Elements Themselves

```ts
type Item = { sku: string; quantity: number };

const items: Item[] = [
  { sku: 'A', quantity: 1 },
  { sku: 'B', quantity: 2 },
];

const updated = items.map((item) => {
  item.quantity += 1;
  return item;
});

console.log(items[0].quantity); // 2: input was mutated
console.log(updated[0] === items[0]); // true
```

`map` created a **new outer wrapper array**, but **the element objects are still the same objects**. That is a common trap when confusing creating a new array with deep immutability.

A version that does not mutate the input:

```ts
type Item = Readonly<{ sku: string; quantity: number }>;

const incrementQuantity = (items: readonly Item[]): Item[] =>
  items.map((item) => ({
    ...item,
    quantity: item.quantity + 1,
  }));
```

Note: `{ ...item }` performs only a **shallow copy**. If `item` contains nested objects, unreplaced nested properties can still share references. TypeScript's `Readonly<T>` is a type-check-time constraint and does not freeze objects at runtime.

## 5. Functors: Why Does `map` Have Laws Worth Caring About?

In functional programming, a **Functor** is a way of describing a structure that can map a function over the values it carries. For data types modeled with a type parameter `F<A>`, we typically write:

\[
\mathrm{map}_{F} : (A \to B) \to F(A) \to F(B).
\]

More important than the method name are the **two Functor laws**. These laws explain why transformations using `map` can be reorganized on sound grounds.

### 5.1. Identity Law

Mapping the identity function does not change the value under the structure's semantics:

\[
\mathrm{map}(\mathrm{id}, fa) = fa,
\qquad \mathrm{id}(x)=x.
\]

For arrays:

```ts
const values = [1, 2, 3];
const mapped = values.map((x) => x);

// Both arrays have the same contents [1, 2, 3].
console.log(mapped);             // [1, 2, 3]
console.log(mapped === values);  // false: map allocates a new outer array
```

The law refers to **value equivalence defined for the structure**; it does not mean `map` must return the **exact same object reference**. For arrays, we normally compare elements and array shape; for another data type, the corresponding equality relation must be defined.

### 5.2. Composition Law

Mapping `f` and then mapping `g` is equivalent to mapping once with `g ∘ f`:

\[
\mathrm{map}(g,\mathrm{map}(f,fa))
= \mathrm{map}(g\circ f,fa).
\]

In JavaScript, the order can be written as:

```ts
const xs = [1, 2, 3];
const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const separate = xs.map(f).map(g);
const combined = xs.map((x) => g(f(x)));

// Both: ['4', '6', '8']
```

If `f` and `g` are pure, the law lets us reason about the results of both forms. The `combined` form can avoid an intermediate array; the `separate` form can be more readable when each step has a clear name. This is a design trade-off, not a rule forcing you to fuse every `map`.

**Do not reorder or fuse casually when callbacks have side effects.** Event order can change:

```ts
const xs = [1, 2];
const events: string[] = [];

const f = (x: number): number => {
  events.push('f' + x);
  return x + 1;
};

const g = (x: number): number => {
  events.push('g' + x);
  return x * 2;
};

xs.map(f).map(g);
console.log(events); // ['f1', 'f2', 'g2', 'g3']

events.length = 0;
xs.map((x) => g(f(x)));
console.log(events); // ['f1', 'g2', 'f2', 'g3']
```

Both still produce the value array `[4, 6]`, yet their recorded histories differ. When considering overall program behavior, the two forms are **not equivalent with respect to side effects**. Functor laws are useful reasoning tools when mapping respects the required semantics and assumptions—especially purity.

## 6. `map` Is a General Idea, Not Just `Array.map`

Here, the term **Functor** is not synonymous with JavaScript's `Map<K, V>` object. `Map<K, V>` is a data structure storing key–value pairs; a Functor is a **mapping concept** governed by laws.

A clearer example beyond arrays is `Option<T>`, representing a value that **may or may not exist**:

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  if (option.tag === 'none') {
    return { tag: 'none' };
  }

  return {
    tag: 'some',
    value: transform(option.value),
  };
}

const age: Option<number> = { tag: 'some', value: 20 };
const unknownAge: Option<number> = { tag: 'none' };

mapOption(age, (value) => value + 1);
// { tag: 'some', value: 21 }

mapOption(unknownAge, (value) => value + 1);
// { tag: 'none' }
```

`mapOption` preserves the **presence/absence** context. On `some`, the transformation runs once; on `none`, it does not run. If the transformation is pure, this structure satisfies both Functor laws.

We can see the same idea across both structures:

| Property | `Array.map` | `mapOption` |
| --- | --- | --- |
| Context holding values | List of elements | Presence or absence of one element |
| Transform `A → B` | Applied to present elements | Applied only when `some` |
| Result | `Array<B>` | `Option<B>` |
| Missing-value case | Empty array remains empty | `none` remains `none` |
| Preserving the laws | With pure mappings and appropriate equivalence | With pure mappings and appropriate equivalence |

Functors are closely tied to **higher-order functions** and **function composition**. The **Monad** concept typically arises when we need to **chain computations that return a context**, such as `A → Option<B>`. `map` requires only `A → B`; if the callback itself returns `Option<B>`, `mapOption` produces `Option<Option<B>>`. Removing one nested context layer belongs to a different topic, usually expressed with `flatMap`/`chain`.

## 7. Real-World Example: Creating Notifications and Sending Them

Suppose an application processes validated orders. The system needs to build notifications containing the order ID and amount, then send them via an external service. This is a situation where it is very easy to mix **data transformation** and **side effects** inside the same `map` callback.

### 7.1. Version Mixing Computation and I/O

```ts
type Order = Readonly<{
  id: string;
  customerEmail: string;
  totalCents: number;
}>;

async function sendOrderNotifications(
  orders: readonly Order[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  await Promise.all(
    orders.map(async (order) => {
      const body =
        'Order ' + order.id + ': ' + order.totalCents + ' cents';

      await sendEmail(order.customerEmail, body);
    }),
  );
}
```

This code is **valid**, and `Promise.all` can wait for all initiated tasks. However, the `map` callback both builds data and calls the service; reading and testing the content generation therefore involves the I/O flow. In addition, all tasks are **initiated almost immediately** during the `map` pass, which can put load pressure on the mail service if the list is large.

### 7.2. Separating Notification Creation into a Pure Function

```ts
type Notification = Readonly<{
  recipient: string;
  body: string;
}>;

function toNotification(order: Order): Notification {
  return {
    recipient: order.customerEmail,
    body: 'Order ' + order.id + ': ' + order.totalCents + ' cents',
  };
}

function planNotifications(
  orders: readonly Order[],
): Notification[] {
  return orders.map(toNotification);
}

async function deliverSequentially(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  for (const notification of notifications) {
    await sendEmail(notification.recipient, notification.body);
  }
}

async function processOrders(
  orders: readonly Order[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  const plan = planNotifications(orders);
  await deliverSequentially(plan, sendEmail);
}
```

This architecture has clear boundaries:

```text
List of Order
      |
      v
map(toNotification)
      |
      v
List of Notification            <- data, no I/O yet
      |
      v
deliverSequentially
      |
      v
sendEmail via external service  <- side effects, can fail
```

Benefits:

- `toNotification` and `planNotifications` can be tested with **inputs/outputs** without mocking the network.
- `deliverSequentially` explicitly expresses the decision to **send each notification in order**; if one send fails, the function stops at that error unless a handling policy is added.
- Changing notification content rules does not force changes to the delivery mechanism.
- Sequential delivery can be swapped for concurrent delivery with a **concurrency limit**, depending on load, ordering, retry, and idempotency requirements.

This separation is commonly called **functional core, imperative shell**: the core transforms data; the shell performs I/O.

Emails can be duplicated during retries. That problem requires task IDs, state persistence, or an appropriate idempotency strategy; merely separating `map` does not by itself resolve side effects that already occurred before a failure.

### 7.3. Concurrent Delivery When Allowed

If delivery tasks are independent and the infrastructure permits concurrency:

```ts
async function deliverConcurrently(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  await Promise.all(
    notifications.map((notification) =>
      sendEmail(notification.recipient, notification.body),
    ),
  );
}
```

Here `map` **intentionally creates an array of Promises**; the resulting array is meaningful coordination data, and `Promise.all` awaits those Promises. Even so, the side effects have already been initiated inside the callback. Keep in mind:

- `Promise.all` returns a Promise that fulfills when all fulfill, or rejects when one task fails; it **does not automatically cancel** the remaining tasks.
- Already-started tasks may continue running after the first rejection.
- `Promise.all` provides no **concurrency limit**. For large lists, batching or an appropriate concurrency limiter is needed.
- If business rules require **delivery order**, concurrent sending does not guarantee tasks complete in input order. The result array from `Promise.all`, if any, is ordered by input position, but the timing of external effects can differ.

Using `map` in this scenario is not "wrong"; it is an example of **mapping each request to a Promise** to coordinate I/O explicitly. What must be distinguished is callback purity and when tasks start.

## 8. Common Mistakes with `map` and Asynchronous Side Effects

### 8.1. `forEach(async ...)` Does Not Wait for Promises

```ts
// EASY BUG if you want to wait for all sends to finish:
async function wrong(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  notifications.forEach(async (n) => {
    await sendEmail(n.recipient, n.body);
  });
  // wrong may finish before the sends complete.
}
```

`forEach` ignores the Promise value returned by its callback. An `async` callback still returns a Promise, but the `forEach` loop **does not await** it. Errors inside those Promises may also not propagate to the outer function as the author expects.

If **sequential** processing is required, use:

```ts
for (const notification of notifications) {
  await sendEmail(notification.recipient, notification.body);
}
```

If **concurrent** processing is required, build an array of Promises and await `Promise.all`, while accounting for load and errors.

### 8.2. `map(async ...)` Returns `Promise[]`, Not Resolved Values

```ts
const delayedSquares = [1, 2, 3].map(async (x) => x * x);
// Type: Promise<number>[]

const squares = await Promise.all(delayedSquares);
// Type: number[]; value: [1, 4, 9]
```

`map` is eager; the `async` callback is invoked immediately for each array element. The resulting Promises may not have settled yet, so `map` does not automatically turn `Promise<number>[]` into `number[]`.

### 8.3. Passing a Function with an Incompatible Callback Signature

`Array.map`'s callback receives up to three arguments passed by the array: `value`, `index`, and `array`. If the passed function **assigns a different meaning** to its second parameter, bugs can happen:

```ts
const values = ['10', '10', '10'];

values.map(parseInt);               // [10, NaN, 2]
values.map((text) => parseInt(text, 10)); // [10, 10, 10]
```

`parseInt` uses its second parameter as the **radix**, while `map` passes the **index** in that position. This is a callback-signature bug, not a Functor bug. To keep transformation functions reusable and independent of the caller's API, write callbacks that accept only the arguments they actually need.

### 8.4. Confusing "New Array" with "Immutable Elements"

```ts
const original = [{ value: 10 }];
const copied = original.map((item) => item);

console.log(original === copied);       // false
console.log(original[0] === copied[0]); // true
```

Replacing the outer array does not replace the object references inside it. Create new objects for parts that need to change or use appropriate immutable data structures.

## 9. Choosing `map`, `forEach`, `for...of`, `filter`, or `reduce`?

| Need | Usually appropriate tool | Reason |
| --- | --- | --- |
| One input element → one output element | `map` | Expresses a one-to-one transformation |
| Keep elements matching a condition | `filter` | Expresses element selection |
| Aggregate multiple elements into one result | `reduce`/`fold` | Expresses accumulation |
| Log, emit events, update UI for each element | `forEach` or `for...of` | Expresses intent to perform side effects |
| Need `break`, `continue`, or sequential `await` | `for...of` | Clear control flow |
| Turn each element into a Promise and await all | `map` + `Promise.all` | Constructs and coordinates async task lists |
| Produce elements on demand as requested | Appropriate iterator/generator | Avoids creating the full result array upfront |

Example of a pure processing pipeline:

```ts
type Student = Readonly<{
  name: string;
  active: boolean;
  score: number;
}>;

const activeNames = (students: readonly Student[]): string[] =>
  students
    .filter((student) => student.active)
    .map((student) => student.name);
```

`filter` returns the list of active students; `map` converts student objects to names. Each step passes data via its **return value**, without writing to a global array.

When aggregating results into a number:

```ts
const totalActiveScore = (students: readonly Student[]): number =>
  students
    .filter((student) => student.active)
    .reduce((sum, student) => sum + student.score, 0);
```

A `reduce` using a local accumulator can also build an array, but when merely transforming each element, `map` usually expresses intent more clearly. By the same principle, using `map` only to discard the result and cause side effects makes it hard for readers to recognize the real role of the code.

## 10. Complexity, Allocation, and Sensible Optimization

For a normal array of `n` elements, one `map` pass performs linear work in the number of elements (`O(n)`, aside from the callback's own execution cost) and allocates a new result array. Two consecutive `map` calls can allocate **one intermediate array**:

```ts
const values = [1, 2, 3, 4];

const result = values
  .map((x) => x + 1)
  .map((x) => x * 2);
```

When both callbacks are pure, they can be composed:

```ts
const result = values.map((x) => (x + 1) * 2);
```

Or written with a local loop:

```ts
const result: number[] = [];

for (const value of values) {
  result.push((value + 1) * 2);
}
```

The latter two options avoid allocating an intermediate array in source code. However, **do not assume one is always faster**: actual cost depends on the JavaScript engine, data size, callback shape, engine optimizations, and team readability needs. For small lists, clarity often outweighs barely noticeable allocation differences.

Points to weigh:

- **Deep immutability has a cost:** creating new arrays is easy to reason about, but deep-cloning objects on every step can consume memory. Immutable structures with structural sharing can reduce cost in some applications.
- **Local mutation can be reasonable:** using `push` on a new array owned solely within one function does not necessarily cause external side effects.
- **Side effects make optimizations harder to justify:** fusing two `map` calls can alter log/API-call ordering even when the result array is unchanged.
- **Laziness is a separate concern:** `Array.map` is eager; if data is very large or infinite, an iterator/generator or lazy pipeline is what should be considered.
- **Improved testability:** pure transformations are usually fast to test with input–output tables; the I/O part can be tested separately against service contracts.

## 11. Testing the Two Functor Laws with a Small Example

For normal (non-sparse) arrays of numbers and pure transformation functions, we can test the laws on sample data:

```ts
const xs = [1, 2, 3];
const id = <T>(value: T): T => value;

const f = (x: number): number => x + 10;
const g = (x: number): string => String(x * 2);

const identityHolds =
  JSON.stringify(xs.map(id)) === JSON.stringify(xs);

const compositionHolds =
  JSON.stringify(xs.map(f).map(g)) ===
  JSON.stringify(xs.map((x) => g(f(x))));

console.log(identityHolds);    // true
console.log(compositionHolds); // true
```

This is a **sample check**, not a proof for all functions and all data. `JSON.stringify` is used here solely as a simplified comparison for primitive-value arrays in the example; it is not a general structural equality check, especially with `undefined`, sparse arrays, circular objects, or special types.

In a real system, **property-based testing** can generate many inputs to search for counterexamples after clearly defining the structure's **equality relation**. Crucially, callbacks in law tests must match the purity assumption; if a callback performs I/O, comparing only result arrays conceals observable behavioral differences.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Using `map` automatically means functional programming." | `map` is a mapping tool; callbacks can still cause side effects or read mutable state. |
| "Every loop is impure." | A loop that mutates only private local data can yield a pure function at its observable boundary. |
| "`map` never mutates the input." | `map` does not replace the input outer array itself, yet a callback can mutate element objects or the source array. |
| "`map` returns a new array, so all data is deep-copied." | The new array can hold the exact same element references. |
| "`forEach` awaits `async` callbacks." | `forEach` does not await or collect Promises returned by its callback. |
| "`map(async ...)` returns a normal array of results." | It returns an array of Promises; waiting for results requires explicit async handling. |
| "Separate `map` passes and a composed pass are always equivalent, including logs." | Observable effects can change order when callbacks are fused. |
| "Functor is JavaScript's `Map<K,V>`." | A Functor is a structure with a lawful mapping operation; `Map<K,V>` is just one specific container type. |
| "Immutability means you cannot use `let` or `push` anywhere." | What matters is data ownership, observable purity, and ease of reasoning. |

## 13. Self-Practice Exercises

### Exercise 1 — Finding Hidden Side Effects

Read the snippet:

```ts
const audit: string[] = [];

function summarize(prices: readonly number[]): number[] {
  return prices.map((price) => {
    audit.push('processed');
    return price * 0.9;
  });
}
```

Answer: Does `map` create a new array? Is `summarize` pure? How can you separate price calculation from audit logging?

**Suggested answer:** `map` allocates a new result array, but `audit.push` mutates external state so `summarize` is not pure. You can use `prices.map(price => price * 0.9)` for pure computation, then record audit messages in an outer layer according to a separate policy.

### Exercise 2 — Are Elements Copied?

```ts
const input = [{ points: 2 }];
const output = input.map((user) => user);
output[0].points = 9;
```

What is `input[0].points`? Why?

**Answer:** `9`. `output` is a new array, yet `output[0]` and `input[0]` still reference the exact same object.

### Exercise 3 — Choosing the Right Tool

Pick the tool that expresses each need most clearly:

1. Get a list of names from a list of users.
2. Keep only active orders.
3. Compute total revenue.
4. Send notifications sequentially, stopping on error.
5. Create an array of Promises to await all independent requests.

**Suggested answer:** (1) `map`; (2) `filter`; (3) `reduce`; (4) `for...of` with `await`; (5) `map` + `Promise.all`, when concurrency is acceptable and error/load policies are in place.

### Exercise 4 — Checking the Composition Law

Given `f(x) = x + 2` and `g(x) = 3 × x`, for `xs = [1, 2]`, evaluate:

```text
xs.map(f).map(g)
xs.map(x => g(f(x)))
```

**Answer:** both yield `[9, 12]` if `f` and `g` are pure. The composition law lets us reason about value equivalence.

### Exercise 5 — Spotting Issues with Effects

Suppose `f` logs `"f"` and `g` logs `"g"` for each element. Why can `xs.map(f).map(g)` log in a different order than `xs.map(x => g(f(x)))`?

**Answer:** the two-`map` form runs `f` for all elements first, then `g` for all elements; the composed form runs `f` and `g` back-to-back on each element. When logging is part of observable behavior, the two snippets are no longer fully equivalent.

### Exercise 6 — Fixing an Async Function

Does the following function actually wait for all emails to finish sending?

```ts
async function sendAll(
  emails: readonly string[],
  sendEmail: (email: string) => Promise<void>,
): Promise<void> {
  emails.forEach(async (email) => {
    await sendEmail(email);
  });
}
```

**Answer:** no. To send sequentially, use a `for...of` loop and `await sendEmail(email)`. To send concurrently, you can use `await Promise.all(emails.map(sendEmail))` if infrastructure permits and error, load, and retry policies are handled.

## 14. Principles for Real-World Projects

When reading or designing code that uses `map`, check in order:

1. **Is the goal actually data transformation?** If you only need to call an API or log, use a construct that expresses side effects.
2. **What does the callback receive and return?** Prefer functions that take explicit arguments, return new values, and have easily testable contracts.
3. **Is any shared reference or state mutated?** Check the source array, element objects, external variables, and services called inside the callback.
4. **Can Functor laws guide refactoring?** Verify purity and value equality before fusing, reordering, or splitting mapping steps.
5. **Are there async tasks?** Clarify sequential vs. concurrent execution, completion order, load limits, errors, and retries.
6. **Is performance actually an issue?** Measure intermediate-array and copying costs on representative data; a local loop can be used if needed, as long as the boundary between data and side effects remains clear.

`map` delivers the most value when it immediately signals a mapping **from input data to output data**. Side-effectful loops remain necessary for programs to interact with the world. Understanding Functors and the laws of `map` tells us **when transformations compose safely**; understanding mutation scope and side effects helps us place effectful operations in the right spot in software design.
