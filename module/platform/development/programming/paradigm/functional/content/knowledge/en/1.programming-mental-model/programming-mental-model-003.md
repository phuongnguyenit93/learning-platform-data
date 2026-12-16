# Viewing a Program as Transforming Data Through Functions

In *Functional Programming*, an important mindset is viewing a program as **a process of transforming input values into output values through functions with clear meanings**. Instead of starting with "which object needs to change state?" or "which commands need to be executed?", we often start with three questions:

1. What shape and meaning do the input data have?
2. Which transformations need to be applied to obtain the result?
3. Where do interactions with the outside world (reading files, calling APIs, writing to a database, reading the clock, logging) reside?

This perspective is the foundation for learning **pure functions**, **immutability**, **higher-order functions**, **function composition**, **recursion**, and **lazy evaluation**. It also helps explain why concepts such as Functor and Monad arise when data may be absent, fail, or need processing within a specific context. This is a mental model for designing and reasoning about software; not every line of code is required to use functional syntax.

## 1. Shifting from Sequences of Statements to Data Flow

Consider a requirement: given a list of orders, calculate the total amount of paid orders. We can describe the result before thinking about loops or temporary variables:

```text
List of orders
    │
    ▼
Keep paid orders                 filter
    │
    ▼
Extract each order's amount      map
    │
    ▼
Sum the amounts                  reduce
    │
    ▼
Total paid revenue
```

Each step takes a value, applies a rule, and returns another value. We can express the entire computation as:

\[
\operatorname{revenue}(D)
= \operatorname{sum}\bigl(\operatorname{map}(\operatorname{amount},\operatorname{filter}(\operatorname{isPaid},D))\bigr)
\]

In the expression above, `D` is the list of orders. `filter` selects elements matching a condition, `map` transforms each element into a new value, and `sum` combines the values into a result. The order of transformations matters: to sum the amounts of paid orders, we need to know which orders are paid before extracting amounts.

The following TypeScript example directly expresses that data flow. The monetary unit is **cents** as an integer to avoid introducing floating-point errors into the summation example:

```ts
type OrderStatus = "paid" | "pending" | "refunded";

type Order = Readonly<{
  id: string;
  amountCents: number;
  status: OrderStatus;
}>;

const isPaid = (order: Order): boolean => order.status === "paid";
const amountOf = (order: Order): number => order.amountCents;

const sumCents = (amounts: readonly number[]): number =>
  amounts.reduce((total, amount) => total + amount, 0);

const paidRevenueCents = (orders: readonly Order[]): number =>
  sumCents(orders.filter(isPaid).map(amountOf));

const sample: readonly Order[] = [
  { id: "A", amountCents: 1250, status: "paid" },
  { id: "B", amountCents: 3000, status: "pending" },
  { id: "C", amountCents: 750, status: "paid" },
];

console.assert(paidRevenueCents(sample) === 2000);
```

Here `paidRevenueCents` describes **the result to compute** through named transformations; each transformation can be tested and reused separately. The business rule in this example only counts orders with `status === "paid"`; if the system has partial refunds or other transaction types, those rules must be modeled into inputs and additional functions.

The core point is not replacing every loop with `map` and `reduce`. The same calculation could use a loop and a local sum variable and still be a pure function. Data-transformation thinking cares about **inputs, outputs, rules, and reasonability**, not just syntactic form.

## 2. Functions as Transformations with Contracts

A function can be viewed as a mapping from an input value domain to an output value domain:

\[
f : A \rightarrow B
\]

In code, types `A` and `B` help express that contract. For example, `isPaid: Order → boolean`, `amountOf: Order → number`, and `paidRevenueCents: readonly Order[] → number`.

**Pure functions** have two key characteristics:

- Given the same inputs, the function always returns the same result (assuming the input values are not mutated externally).
- Calling the function causes no side effects observable from the outside, such as writing to a global variable, mutating a shared object, sending a network request, or writing a file.

As a result, a function call can be replaced by its resulting value without changing the meaning of the program; this property is called **referential transparency**.

```ts
// Pure: the timestamp is passed in explicitly.
const isExpired = (expiresAtMs: number, nowMs: number): boolean =>
  expiresAtMs <= nowMs;

// Impure: the result depends on the time when the function runs.
const isExpiredNow = (expiresAtMs: number): boolean =>
  expiresAtMs <= Date.now();
```

`Date.now()` is not always wrong: a real application still has to read the time. But if we read the time at the application boundary and pass `nowMs` into the processing function, the rule can be tested at any point in time without mocking the clock.

| Question When Reading a Function | Sign of Easy Reasoning | Sign Requiring Attention |
| --- | --- | --- |
| What does the result depend on? | Passed-in parameters | Clock, global variables, hidden state |
| Does the function modify shared data? | Returns new values | Overwrites elements in inputs |
| Does the function interact externally? | Computation only | Calls API, writes DB, logs inside logic |
| Can it be tested in isolation? | Call with sample data | Must start multiple services to run |

A pure function does not mean "cannot use local variables". For instance, using `let total` in a loop and returning the total can still be pure if it neither reads/writes shared state nor mutates inputs. Purity is a **property of observable behavior**, not a list of banned keywords.

## 3. Immutable Data Keeps Steps Independent

If one step directly mutates data being used by another step, determining "which value at which moment?" becomes complicated. With an immutable mindset, we create new values whenever information needs to change:

```ts
type CartItem = Readonly<{ sku: string; quantity: number }>;

const increaseQuantity = (
  items: readonly CartItem[],
  targetSku: string
): readonly CartItem[] =>
  items.map((item) =>
    item.sku === targetSku
      ? { ...item, quantity: item.quantity + 1 }
      : item
  );

const original: readonly CartItem[] = [
  { sku: "BOOK", quantity: 1 },
];
const updated = increaseQuantity(original, "BOOK");

// original[0].quantity is still 1; updated[0].quantity is 2.
```

The input `original` is unchanged, so it can be used for comparison, undo, or passing to another transformation. For nested structures, the spread operator (`...`) only copies **one level**; safely updating deeper properties requires copying the modified levels or using appropriate data structures. `Readonly` in TypeScript mainly assists compile-time type checking and does not freeze objects at runtime.

Immutability does not mean always copying all data. Inside a pure function, you can create and mutate a buffer that is **owned purely internally**, then return the result without exposing a mutable reference. What needs protection is preventing unexpected mutation of shared data and values held by callers.

## 4. Higher-Order Functions and Composition Build Pipelines

A **higher-order function** is a function that takes another function as a parameter or returns a function. `filter`, `map`, and `reduce` are familiar examples:

| Transformation | Meaning | Result Shape |
| --- | --- | --- |
| `filter(predicate)` | Select elements matching a condition | List that may be shorter |
| `map(transform)` | Transform each element | List preserving element count |
| `reduce(combine, initial)` | Combine elements into an accumulated value | A single aggregate value |
| `flatMap(transform)` | Transform each element into a list then flatten one level | List of varying length |

When steps have compatible types, they can be **composed**: the output of one function becomes the input of the next. If `f: A → B` and `g: B → C`, then `g ∘ f: A → C`, with `(g ∘ f)(x) = g(f(x))`.

```ts
const multiplyByTwo = (value: number): number => value * 2;
const addOne = (value: number): number => value + 1;

const transform = (value: number): number =>
  addOne(multiplyByTwo(value));

transform(3); // 7: runs multiplyByTwo first, then addOne
```

In the orders example, `orders.filter(isPaid).map(amountOf)` is also a chain of transformations, albeit using array methods rather than a general `compose` function. Naming small functions according to their **business meaning** often makes code easier to read than deeply nested lambda expressions.

Composition is especially easy to reason about when each step is pure. For instance, for pure functions `f` and `g`, we can reason that:

```ts
values.map(f).map(g);
// Has the same element values as:
values.map((value) => g(f(value)));
```

This equivalence can break if `f` or `g` logs, mutates shared objects, depends on call counts, or throws different errors based on external state. Therefore, purity both aids testing and provides a basis for refactoring or optimizing pipelines.

## 5. Placing Side Effects at the Application Boundary

Real-world applications cannot avoid side effects: they must receive HTTP requests, query data, display results, and persist changes. A clear way to organize this is **the outer shell performs I/O; the inner core transforms data**:

```mermaid
flowchart LR
    A[HTTP / DB / File] --> B[Read and validate data]
    B --> C[Pure transformation functions]
    C --> D[Business result]
    D --> E[API / UI / Storage]
```

```ts
// Business function: pure and unaware of where data comes from.
const calculate = (orders: readonly Order[]): number =>
  paidRevenueCents(orders);

// Orchestration function: works with side-effectful I/O sources.
async function displayRevenue(
  loadOrders: () => Promise<readonly Order[]>,
  publishCents: (amount: number) => void
): Promise<void> {
  const orders = await loadOrders();
  const result = calculate(orders);
  publishCents(result);
}
```

`loadOrders` and `publishCents` are capabilities passed in from outside. They may call an API or update the UI; `calculate` only processes values. This allows testing the revenue rule with a static array, and separately testing how the application handles network errors or UI updates.

`loadOrders(): Promise<readonly Order[]>` should not be assumed to guarantee that JSON received over the network is valid. At a real boundary, we still need to validate data types, monetary amounts, and valid statuses before turning them into `Order` values.

## 6. Data Transformations Must Also Handle Failure Cases

Not every input can be transformed into the desired output. For example, a string containing an amount may not be a valid integer. Instead of hiding the possibility of failure, we represent it in the **result type**:

```ts
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

const parseCents = (input: string): Result<number> => {
  const cents = Number(input);

  return Number.isSafeInteger(cents) && cents >= 0
    ? { ok: true, value: cents }
    : { ok: false, error: "Invalid cent amount" };
};

parseCents("1250");  // { ok: true, value: 1250 }
parseCents("12.5");  // { ok: false, error: ... }
```

The `parseCents` function is still pure: it does not modify data elsewhere, and the same input produces the same result. The difference lies in the output contract `Result<number>` instead of `number`. Subsequent steps must check `ok` before using `value`; thus the error branch is expressed explicitly. This example accepts strings that convert to non-negative integers; real systems may need stricter format validation (such as rejecting whitespace or scientific notation).

Precisely this need—**to continue transforming when a value is present, while preserving the context when absent or encountering an error**—leads to higher-level abstractions:

- **Functor**: a structure/context supporting `map` to transform the inner value while preserving the context type. `Array<T>` maps over each element; an `Option<T>` can map when a value is present and keep the `None` state when absent.
- **Monad**: in addition to mapping, supports chaining steps where **the next step itself also returns the same kind of context**, commonly called `flatMap`, `bind`, or `andThen`. This avoids nesting multiple context layers like `Result<Result<T>>` in dependent processing chains.

At the mental-model level, we only need to grasp: `map` expresses "transform a value inside a context"; `flatMap` expresses "continue transforming with a function that also produces a context". These abstractions are useful when repeating the same rules for propagating errors, missing values, or multiple results. There is no need to force Functor/Monad into every simple problem just to make code look "functional".

## 7. Recursion and Lazy Evaluation Are Also Data Transformations

A `map`/`filter` chain fits flat lists, but data can also have **recursive structures** such as directory trees, syntax trees, or nested categories. In those cases, a function handling a node can combine the results of processing its child nodes:

```ts
type TreeNode = Readonly<{
  name: string;
  children: readonly TreeNode[];
}>;

const countNodes = (node: TreeNode): number =>
  1 + node.children.reduce(
    (total, child) => total + countNodes(child),
    0
  );
```

In the base case, a leaf node has empty `children`, so the sum from `reduce` is `0` and the result is `1`. For a node with children, we add the results of the subtrees. This is still a `TreeNode → number` transformation. For extremely deep trees, recursion may exceed the call stack limit; an algorithm using an explicit stack may be more appropriate.

**Lazy evaluation** defers executing a transformation until the result is needed. `Array.prototype.map` and `filter` in JavaScript evaluate eagerly and create intermediate arrays. `Generator` lets us produce values one by one on demand:

```ts
function* paidAmounts(
  orders: Iterable<Order>
): Generator<number> {
  for (const order of orders) {
    if (order.status === "paid") {
      yield order.amountCents;
    }
  }
}

const iterator = paidAmounts(sample);
iterator.next(); // { value: 1250, done: false }
iterator.next(); // { value: 750, done: false }
```

With large data sources or when only the first few results are needed, on-demand processing can reduce memory usage and unnecessary work. However, laziness **does not automatically guarantee purity**: a generator can still read external state, and iterating multiple times may yield different results if the input source changes. Distinguish *when* computation happens from *whether the computation has side effects*.

## 8. When This Model Helps, and the Trade-offs

Data-transformation thinking is particularly well-suited for list processing, input normalization, business calculations, event processing, data analysis, validation rules, and building pipelines. It has concrete benefits and limitations:

| Aspect | Benefit | Point to Consider |
| --- | --- | --- |
| Readability | Steps have clear names and types | Too many one-line functions can break reading flow |
| Testing | Pure functions run with fixed inputs | Still must test I/O, integration, and real error handling |
| State | Fewer bugs from mutating shared data | Copying large structures can cost memory/CPU |
| Composition | Reuse small transformations | Data types and step order must be compatible |
| Large data processing | Can use iterators/streams to compute on demand | Laziness can make error or side-effect timing harder to predict |
| Abstraction | `Result`, `Option`, `map`, `flatMap` unify handling | New concepts create learning overhead if overused |

With large arrays, multiple `filter().map().reduce()` steps can allocate intermediate arrays. When profiling shows this is a bottleneck, you can use a single pass, iterators, streaming, or specialized data structures. Do not conclude that "the more compositions, the more optimal"; prioritize a clear model first, then measure performance in the real context.

A common mistake is hiding side effects inside a seemingly pure transformation:

```ts
// Hard to reason about: map both creates data and mutates external state.
const audit: string[] = [];
const amounts = sample.map((order) => {
  audit.push(order.id);
  return order.amountCents;
});
```

In this example, the order and number of callback executions affect `audit`. If the goal is to produce both a list of amounts and a list of order IDs, it is better to **return both values as data** and let the orchestration layer decide whether logging is needed.

## 9. Practical Workflow When Designing a Feature

When receiving a new data-processing requirement, you can work from the outside in using these steps:

1. **Define inputs and outputs**: determine types, units of measurement, validity conditions, and missing-data cases.
2. **Write transformations in business terms**: e.g., `selectPaidOrders`, `extractAmounts`, `sumCents`, instead of starting from operations on temporary variables.
3. **Choose a failure contract**: will invalid inputs be rejected, intentionally filtered out, or return a `Result`? This decision must be explicit.
4. **Connect the steps**: check that the previous step's output matches the input the next step expects; abstract only steps that are genuinely reused or need naming.
5. **Isolate I/O**: loading data, reading the clock, and displaying results belong to the orchestration layer; pass the needed values into business functions.
6. **Test examples and edge cases**: empty data, different statuses, zero amounts, invalid data, and large element counts.

**Practice exercise.** Using `sample` from section 1, write `paidOrderCount(orders): number` to count paid orders without mutating the input array. Then write `paidRevenueAbove(orders, minCents): number` to sum the amounts of paid orders with `amountCents > minCents`. Self-check these cases: empty array; no paid orders; threshold `1000` on the sample data (the revenue result must be `1250`). Identify which parts are pure rules and which parts would be side effects if the application displays this result in the UI.

## Key Takeaways

Picture a program as **a flow of values with defined types and meanings**. Pure functions express transformation rules; immutable data prevents steps from unexpectedly interfering with one another; higher-order functions and composition connect small rules; recursion handles nested structures; lazy evaluation decides when results need to be produced; and patterns such as `Result`, Functor, and Monad help organize transformation chains when extra context or potential failure is involved. Programs still have to interact with the outside world, but separating the boundary between **computing values** and **performing side effects** makes logic easier to test, reason about, and change.
