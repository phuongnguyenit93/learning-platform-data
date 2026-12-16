# Learning Roadmap from Simple Transformations to Application Design

## 1. Destination of the Roadmap

**Functional Programming (FP)** is a way of organizing programs around data transformations and function composition. The starting point is not memorizing the names `map`, `filter`, and `reduce`, but being able to answer three questions when reading a piece of code:

1. **What are the inputs and outputs?** Can the result be described as a function of the input data?
2. **What can change?** Does the function mutate data being used elsewhere, or depend on hidden state?
3. **Where do side effects happen?** How are operations such as reading the clock, calling APIs, writing to a database, generating randomness, and submitting payments managed?

This roadmap progresses from **small pure transformations** to **designing a complete business workflow**. Along the way, we sequentially master pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side-effect boundaries, and understanding Functor/Monad at the language-model level. The ultimate goal is choosing which parts of an application should be written in a functional style and explaining the trade-offs of that choice.

Examples use **TypeScript** to express data types clearly; the same thinking applies to JavaScript, Python, Kotlin, Scala, F#, Haskell, and other languages. In the shopping cart example, money is stored as **integer Vietnamese Dong** (`VND`), avoiding rounding errors commonly encountered when representing decimal currency with `number`.

### Learning Map

| Stage | Core Question | Outcome to Achieve |
| --- | --- | --- |
| 1. Pure transformations | When do the same inputs always yield the same output? | Write and test functions that do not depend on hidden state |
| 2. Immutable data | How do we update data without mutating old values? | Create new versions of lists/objects |
| 3. Higher-order functions | How do we express list-processing rules? | Use `map`, `filter`, `reduce`, and `flatMap` intentionally |
| 4. Composition | How do we combine transformations into a workflow? | Design pipelines with clear type contracts |
| 5. Recursion and lazy evaluation | How do we handle nested structures and on-demand data? | Read recursion and generators; recognize their limits |
| 6. Side-effect boundaries | Where do we place I/O, time, errors, and asynchrony? | Separate the business core from external-world communication |
| 7. Functor/Monad | What do `map` and `flatMap` generalize? | Recognize value contexts and chaining dependent steps |
| 8. Application design | How do we turn all the above thinking into a system? | Build a testable quote and checkout workflow |

The stages are **interdependent capabilities**, not fixed numbers of days. Move to the next stage only after completing the exercises and being able to explain why the code works.

## 2. Stage 1 — Starting with a Pure Transformation

Suppose a business requirement asks to calculate the line total for an order item. A version with hidden state looks short yet is hard to reason about:

```ts
let currentPriceVnd = 200_000;
let currentQuantity = 2;

function lineTotalFromGlobals(): number {
  return currentPriceVnd * currentQuantity;
}
```

The result depends on two external variables. Identical calls to `lineTotalFromGlobals()` can yield different results after another part of the code reassigns them. Let's turn the dependencies into parameters:

```ts
function lineTotalVnd(unitPriceVnd: number, quantity: number): number {
  return unitPriceVnd * quantity;
}

lineTotalVnd(200_000, 2); // 400_000
lineTotalVnd(200_000, 2); // Still 400_000
```

A **pure function** has two essential properties:

- Given the same inputs, the function produces the same result (determinism under the conditions considered).
- Calling the function creates no externally observable side effects, such as modifying global variables, mutating input objects, sending requests, or writing files.

Consequently, the expression `lineTotalVnd(200_000, 2)` can be replaced by the value `400_000` without changing surrounding behavior. This is the idea of **referential transparency**, which aids local reasoning, reuse, and testing.

A function that computes the right result yet logs internally, mutates an input array, or reads `Date.now()` is no longer pure in the strict sense. Not every function in an application needs to be pure: what matters is **identifying and isolating the impure parts**.

**Milestone exercise:** Write `applyDiscount(priceVnd, percent)` and `isFreeShipping(subtotalVnd, thresholdVnd)`; state the rounding rules and input contracts explicitly. Test at least zero price, normal price, and price right at the threshold. Do not let the functions read configuration or cart data from global variables.

## 3. Stage 2 — Treating Data as Immutable Values

Suppose a line item consists of a product SKU, unit price, and quantity:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

const before: ReadonlyArray<CartItem> = [
  { sku: "BOOK", unitPriceVnd: 200_000, quantity: 1 },
  { sku: "PEN", unitPriceVnd: 20_000, quantity: 2 },
];

function changeQuantity(
  items: ReadonlyArray<CartItem>,
  sku: string,
  newQuantity: number,
): ReadonlyArray<CartItem> {
  return items.map((item) =>
    item.sku === sku ? { ...item, quantity: newQuantity } : item,
  );
}

const after = changeQuantity(before, "BOOK", 3);
// before[0].quantity === 1
// after[0].quantity === 3
```

The function returns a new list; the original list still represents the previous state. This approach reduces the risk of one part of the program modifying data without another part knowing, while helping preserve operation history, state comparison, undo, and testing.

`Readonly` and `ReadonlyArray` help TypeScript catch many invalid assignments **at type-checking time**; they do not freeze objects at runtime. Spread syntax `{ ...item }` also copies only **one level**. If an object has nested data, you must update each affected branch or use appropriate data structures/tools. Unchanged elements in the example are reused by reference: immutability **does not require deep-copying the entire data tree**.

Immutability has a cost: creating new objects and arrays can increase memory allocations; for large datasets or performance-sensitive loops, benchmark before choosing the right structure. Avoid turning "immutability" into a demand to copy all data at every step.

**Milestone exercise:** Write `removeItem(items, sku)` and `replacePrice(items, sku, newPriceVnd)` without mutating `items`. Demonstrate that `before` stays unchanged, even when the update touches the first element.

## 4. Stage 3 — Using Higher-Order Functions to Express Intent

A **higher-order function** is a function that takes another function as a parameter or returns a function. For example, `filter` takes a predicate testing elements, `map` takes a transformation rule, and `reduce` takes an accumulation rule.

```ts
const activeItems = before.filter((item) => item.quantity > 0);

const amountsVnd = activeItems.map((item) =>
  lineTotalVnd(item.unitPriceVnd, item.quantity),
);

const subtotalVnd = amountsVnd.reduce(
  (sum, amount) => sum + amount,
  0,
);
// 240_000
```

Read this pipeline in business terms: **select active items → compute each item's line total → sum into subtotal**. Instead of describing how to increment loop indices, the code describes transformations. Even so, `for...of` remains sensible when you need a single pass, early exit, or to avoid intermediate allocations; writing in a functional style is a design choice, not a contest to avoid loops.

Distinguish these operations:

| Operation | Role | Intuitive Result Type |
| --- | --- | --- |
| `map(f)` | Transform each element, keeping list structure | `A[] → B[]` |
| `filter(p)` | Keep elements matching a condition | `A[] → A[]` |
| `reduce(f, seed)` | Fold a sequence into one value | `A[] → B` |
| `flatMap(f)` | Transform each element then flatten one level | `A[] → B[]` |

`flatMap` is useful, for instance, when each order has multiple line items:

```ts
type Order = Readonly<{
  id: string;
  items: ReadonlyArray<CartItem>;
}>;

function orderedSkus(orders: ReadonlyArray<Order>): string[] {
  return orders.flatMap((order) => order.items.map((item) => item.sku));
}
```

Do not confuse `map` with `forEach`: the callback of `map` **returns a transformed result**; `forEach` is typically used when an action needs to be performed, such as emitting logs, and itself produces no result array. Putting I/O inside a `map` callback forfeits the benefits of a pure transformation flow.

**Milestone exercise:** From a list of orders, extract all product SKUs using `flatMap`, filter those with the prefix `BOOK`, and count the total occurrences. Explain why starting `reduce` from `0` allows handling an empty list.

## 5. Stage 4 — Composing Small Steps into a Workflow

**Composition** means the output of the previous step becomes the input of the next step. Given `f: A → B` and `g: B → C`, we obtain `g ∘ f: A → C`. The crucial requirement is that the data types and business semantics between steps match.

```ts
const subtotal = (items: ReadonlyArray<CartItem>): number =>
  items.reduce(
    (sum, item) => sum + lineTotalVnd(item.unitPriceVnd, item.quantity),
    0,
  );

const onlyPositiveQuantity = (
  items: ReadonlyArray<CartItem>,
): ReadonlyArray<CartItem> => items.filter((item) => item.quantity > 0);

const calculateCartSubtotal = (items: ReadonlyArray<CartItem>): number =>
  subtotal(onlyPositiveQuantity(items));
```

`calculateCartSubtotal` simply combines two policies; each step can be tested separately. When a pipeline grows complex, naming intermediate states is often clearer than nesting multiple calls:

```ts
function summarizeCart(items: ReadonlyArray<CartItem>) {
  const active = onlyPositiveQuantity(items);
  const amount = subtotal(active);
  return { itemCount: active.length, subtotalVnd: amount };
}
```

More functions is not automatically better. A function is only worth extracting when it carries clear meaning, has a clear contract, or is reused/tested independently. If a pipeline constantly converts between incompatible data types, that may signal the steps were split along the wrong boundaries.

**Milestone exercise:** Add steps `validateCart`, `calculateDiscount`, and `calculateShipping`; sketch the flow from cart to quote. State clearly how `validateCart` reports errors, for instance returning a success/failure result type rather than silently filtering out invalid data.

## 6. Stage 5 — Recursion and Lazy Evaluation in the Right Context

### 6.1. Recursion: Solving a Problem via a Smaller Version of Itself

**Recursion** requires a base case (stopping condition) and a step that reduces the problem to a smaller case. It often fits tree structures, such as nested category groups:

```ts
type Category = Readonly<{
  name: string;
  children: ReadonlyArray<Category>;
}>;

function countCategories(node: Category): number {
  return 1 + node.children.reduce(
    (total, child) => total + countCategories(child),
    0,
  );
}
```

The base case here is a leaf node with `children = []`, where `reduce` returns `0` and the leaf counts as `1`. The problem shrinks along the finite depth of the tree. If data contains reference cycles or is very deep, this implementation may fail to terminate or overflow the call stack; in such cases, detect cycles or switch to an algorithm with an explicit stack.

### 6.2. Lazy Evaluation: Computing Only on Demand

With **eager** evaluation, all intermediate results are usually created immediately. **Lazy evaluation** defers creating values until the consumer needs them. JavaScript can model lazy streams using generators:

```ts
function* positiveItems(
  items: ReadonlyArray<CartItem>,
): Generator<CartItem> {
  for (const item of items) {
    if (item.quantity > 0) yield item;
  }
}

const iterator = positiveItems(before);
const first = iterator.next().value; // Advances only to the first valid element
```

Lazy evaluation can save work when only a few initial results are needed, or when working with long data streams. However, it also changes **when** computation runs and when errors surface; tracing can become harder. A JavaScript generator is a **stateful iterator when consumed**, so do not mechanically equate "lazy" with "pure". In Haskell, lazy evaluation is a core property of the language model; in JavaScript/TypeScript, we explicitly use iterators, generators, or streaming libraries.

**Milestone exercise:** Write `countCategories` for a three-level tree and state the base case. Then create a generator yielding line items with positive quantity; observe the difference between taking the first element and converting the entire output into an array.

## 7. Stage 6 — Managing Side Effects at the Application Boundary

Real-world applications must read data, obtain the time, make network calls, record payments, and handle errors. FP does not eliminate these operations. It aims for **functional core, imperative shell**: the core makes decisions through pure computations; the outer layer interacts with the environment.

```mermaid
flowchart LR
  A[HTTP / UI / Database] --> B[Validate and normalize input]
  B --> C[Pure business functions]
  C --> D[Decision / result data]
  D --> E[Persist data / call services]
```

For example, a pricing policy needs prices and quantities; it **does not need** to read the database or call a payment gateway directly:

```ts
type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

type Coupon = "NONE" | "SAVE10";

function quote(items: ReadonlyArray<CartItem>, coupon: Coupon): Quote {
  const active = items.filter((item) => item.quantity > 0);
  const subtotalVnd = subtotal(active);
  const discountVnd = coupon === "SAVE10"
    ? Math.floor(subtotalVnd * 0.1)
    : 0;
  // Illustrative policy: free shipping if cart is empty
  // or subtotal BEFORE discount reaches 500,000 VND.
  const shippingVnd = active.length === 0 || subtotalVnd >= 500_000
    ? 0
    : 30_000;

  return {
    subtotalVnd,
    discountVnd,
    shippingVnd,
    totalVnd: subtotalVnd - discountVnd + shippingVnd,
  };
}
```

This is a pure function **under the precondition** that `items` has already been validated: valid `sku`, non-negative integer `unitPriceVnd`, non-negative integer `quantity`, calculations not exceeding the safe integer range; `coupon` is an allowed value. Validating and returning errors for user data belongs in the input layer. Using `filter` to drop lines with quantity `0` is a business rule, not a mechanism for silently fixing invalid data like `quantity = -2`.

The orchestration layer receives a side-effect port (dependency injection) from outside:

```ts
type PaymentGateway = Readonly<{
  charge: (amountVnd: number, idempotencyKey: string) => Promise<string>;
}>;

async function checkout(
  items: ReadonlyArray<CartItem>,
  coupon: Coupon,
  idempotencyKey: string,
  payment: PaymentGateway,
): Promise<{ receiptId: string; amountVnd: number }> {
  // Assume data has been validated at the input boundary.
  const amountVnd = quote(items, coupon).totalVnd;
  if (amountVnd <= 0) throw new Error("No payable amount");

  const receiptId = await payment.charge(amountVnd, idempotencyKey);
  return { receiptId, amountVnd };
}
```

`checkout` is impure because it calls the payment service; it is kept short so it is obvious where the side effect occurs. `PaymentGateway` allows using a real implementation in production or a fake implementation in tests. `idempotencyKey` is passed in so the payment layer can prevent duplicate charges on retries; **merely passing a key does not automatically guarantee idempotency**, the real service must enforce that policy.

Reason similarly about time, randomness, errors, and asynchrony: pass "current time" as a value to expiration-checking functions; pass an ID generator or ID-generation port from the outer layer; keep reading/writing and retry handling in the orchestration layer. An `async` function is not automatically pure; its purity depends on the operations it performs.

**Milestone exercise:** Try writing `isExpired(expiry, now)` depending only on two parameters. Create a `Clock` port with a `now()` method in the outer layer and call it only before passing `now` into the pure function. Explain why tests with fixed timestamps are more stable than tests calling `Date.now()` inside the function.

## 8. Stage 7 — Functor and Monad as Ways of Talking About Context

This is an **advanced stage after becoming comfortable with `map`, composition, and error handling**. These two concepts are easier to understand when viewing a value as living inside a "context": it could be a list of multiple values, an optional value, a result with an error, or an asynchronous task.

**Functor** generalizes the idea of applying a function `A → B` to a value inside a context while keeping the context's form. For arrays, that is `map`:

```ts
const pricesVnd = [100_000, 200_000];
const doubled = pricesVnd.map((price) => price * 2);
// [200_000, 400_000]: still an array
```

A mathematically valid Functor must satisfy fundamental laws: `map` with the identity function leaves the result unchanged, and `map` of a composition must equal composing two `map` calls. These laws allow reorganizing pipelines while preserving meaning.

**Monad** adds chaining steps where each step itself returns a value **in the same context**. For arrays, `flatMap` performs `map` and flattens one level:

```ts
const groups = [["A", "B"], ["C"]];
const letters = groups.flatMap((group) => group);
// ["A", "B", "C"] instead of [["A", "B"], ["C"]]
```

When a lookup may return **no result**, an `Option`/`Maybe` type can model that situation; when a computation may **fail**, `Result`/`Either` usually represents success and error as two explicit branches. An appropriate `flatMap` allows chaining functions that return the same kind of context without manually unwrapping a nested layer at every step. Some languages or libraries also offer similar operations for asynchrony (`Promise.then` in JavaScript exhibits automatic Promise flattening behavior, though you should not equate every characteristic of JavaScript Promises with a general mathematical Monad).

In everyday applications, **you do not need to write your own Functor/Monad library** to benefit from this model. Start with the question: "Does the function return a direct value, a collection of values, a potentially missing value, or a result that can fail?" Then choose the matching type and chaining operation. Renaming `map` to an abstract term without clarifying data types will only make code harder to read.

**Milestone exercise:** Explain why `orders.map(o => o.items.map(...))` creates a nested list, whereas `orders.flatMap(o => o.items.map(...))` creates a flat list. Give a scenario where returning `Result` is preferable to `throw`, such as validating a coupon code under business rules.

## 9. Stage 8 — From Small Exercises to Application Design

Use a **shopping cart quote and checkout application** as a combined practice project. Minimum features: receive a list of products and a coupon code, validate data, compute a quote, display the result, and submit a payment request. Divide responsibilities as follows:

| Component | Responsibility | Nature |
| --- | --- | --- |
| Data receiver (HTTP/UI) | Receive JSON, convert types, reject malformed inputs | Has external interaction |
| `validateCart` | Verify integers, amount/quantity limits, purchasable products | Can be pure if given sufficient data |
| `quote` | Calculate subtotal, discount, shipping fee from valid data | Pure |
| Orchestration layer | Load trusted prices, call quote, handle results and errors | Has external interaction |
| `PaymentGateway` | Submit payment, manage idempotency, return result | Has side effects |
| Storage | Save order, payment status, and history | Has side effects |

Implementation workflow in increasing order of difficulty:

1. **First step:** Compute `lineTotalVnd` and `subtotal` from hardcoded data. Test with ordinary value comparisons.
2. **Add policies:** Implement `quote` with 10% discount and shipping fee. Each policy has predefined inputs and outputs.
3. **Add immutability:** Update the cart with `changeQuantity`, preserving the previous version to inspect changes.
4. **Add edge conditions:** Distinguish empty cart, invalid coupon, negative quantity, and amounts exceeding safe integer limits. Clearly define whether an error belongs to input validation or business logic.
5. **Add integration:** Write `checkout` accepting `PaymentGateway`; use a fake object to verify the amount sent, errors, and retry scenarios.
6. **Design the real flow:** Identify which price data can be trusted from the client; in a real system, server-verified prices must be loaded before calculating totals. Distinguish "quoted" from "charged"; manage transactions, consistency, failure states, and error observability.

### Checking Results with Concrete Examples

The calculations below use the shipping rule of `quote`: a merchandise subtotal **before discount** of 500,000 VND or more qualifies for free shipping.

```ts
const book: CartItem = {
  sku: "BOOK",
  unitPriceVnd: 200_000,
  quantity: 2,
};

const a = quote([book], "NONE");
// subtotal = 400,000; discount = 0; shipping = 30,000; total = 430,000

const b = quote([book], "SAVE10");
// subtotal = 400,000; discount = 40,000; shipping = 30,000; total = 390,000

const c = quote([{ ...book, quantity: 3 }], "SAVE10");
// subtotal = 600,000; discount = 60,000; shipping = 0; total = 540,000
```

Some properties worth testing instead of only comparing three fixed examples:

- Given valid data and no negative discount, `totalVnd` must be non-negative.
- Reordering line items does not change the total if policies are order-independent.
- Running `quote` multiple times on the same valid data yields the same result and does not mutate the cart.
- Increasing the quantity of a positively priced product never decreases `subtotalVnd`.
- For the same quote value, a fake `PaymentGateway` must receive the exact amount and idempotency key provided by the outer layer.

These properties help spot architectural flaws: if testing the quote requires starting a server, opening a network connection, or waiting on a database, the core is very likely coupled too deeply to I/O.

## 10. Self-Assessment and Choosing a Design Style

At the end of the roadmap, explain the following scenarios to yourself without running code:

1. **Pure function:** Two calls to a function with identical arguments return different results because it reads the clock; which property was violated and how should it be fixed?
2. **Immutability:** Writing `{ ...state }` yet mutating `state.user.address.city` still changes the old data; why was a single-level copy insufficient?
3. **Higher-order function:** When filtering, transforming, and summing data, what do `filter`/`map`/`reduce` express that a `for` loop does not express directly?
4. **Composition:** Each transformation works individually, yet composing them causes a type error; what should you inspect at the boundary between two functions?
5. **Recursion/lazy:** When must you worry about reference cycles, stack overflow, or deferred execution timing?
6. **Effects:** Where should API calls, ID generation, logging, and payments live so business policies can be tested independently?
7. **Functor/Monad:** What is the difference between transforming a value inside a context with `map` and chaining steps that return a context with `flatMap`?

### Trade-offs When Applying to Real-World Software

| Scenario | Strength of Functional Style | Point to Consider |
| --- | --- | --- |
| Business calculations, pricing rules | Easy to test, substitute, and reason about | Do not over-split to the point of losing business context |
| UI state or shared data | Immutable updates make changes predictable | Allocations, copying, and deeply nested structures |
| Processing data sequences | Readable, composable pipelines | Multiple intermediate steps can cost memory; benchmark performance |
| Tree structures | Recursion mirrors data structure | Depth, reference cycles, stack limits |
| Large streams or reading only a few items | Laziness avoids computing unused elements | Hard to trace execution timing and when errors occur |
| Asynchronous I/O integration | Pure core clearly separated from periphery | Still must manage retries, timeouts, consistency, and real errors |
| `Option`/`Result` types and chaining | Transparently models errors/missing data | Abstract concepts can be harder for the team to adopt |

There is no requirement to turn every piece of code into a pure function. Systems typically combine multiple styles sensibly: objects encapsulate resources or lifecycles, pure functions express rules, and orchestration procedures execute interaction steps. Evaluation criteria are **correctness, reasonability, testability, maintainability, and operational cost**.

### Signs You Are Ready to Move to Larger Application Design

You can write a pipeline from validated inputs to business results on your own; core computations do not invoke I/O; old state is preserved on updates; tests can run with fixed data; every side effect has a clear owner; and you can explain why you chose `map`, `flatMap`, recursion, or iterators for a specific situation. When you reach those signs, you have moved from **knowing functional programming syntax** to **using functional thinking to design software**.
