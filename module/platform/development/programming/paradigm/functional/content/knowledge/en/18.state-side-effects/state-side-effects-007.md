# Ordering Side Effects When Composing Steps

In functional programming, composition is how we build larger computations from smaller functions. When all functions are **pure**, we can reason about results from inputs without worrying about what they write externally. Yet once a step sends a network request, saves to a database, writes logs, or reads the clock, **execution order** affects the behavior of the entire system.

This lesson belongs to the **State and Side Effects** chapter of the `FUNCTIONAL_PROGRAMMING` module. We connect pure functions, immutable data, higher-order functions, and Monads to a practical requirement: expressing the order of effects when multiple steps depend on one another, while avoiding confusion between **describing a task** and **executing a task**.

After this lesson, you will be able to:

- Distinguish **value evaluation order**, **side-effect start order**, and **side-effect completion order**.
- Understand why reordering two pure computations is often simpler than reordering two I/O operations.
- Use `Task` and `flatMap` to express a strictly ordered chain of asynchronous tasks in TypeScript.
- Know when independent tasks can run concurrently with `Promise.all` and what it does not guarantee.
- Recognize the consequences of errors, retries, cancellation, idempotency, and partially persisted state.

## 1. Ordering Matters When Side Effects Exist

Suppose an order-processing system must:

1. **Reserve stock** in the warehouse.
2. **Charge payment** once stock is successfully reserved.
3. **Save a receipt** from the results of the first two steps.

Reversing the order to "charge payment → reserve stock" could charge a customer even when inventory is out of stock. Saving the receipt before payment completes could persist a record describing a payment that never occurred.

This example shows that an I/O chain is not merely a sequence of value transformations:

```text
Input(Order)
    │
    ▼
reserveStock(order.sku) ─────→ reservationId
    │ succeeds
    ▼
chargePayment(order.amount) ─→ paymentId
    │ succeeds
    ▼
saveReceipt(reservationId, paymentId)
    │ succeeds
    ▼
Receipt
```

`reservationId` from the first step determines data for subsequent steps or receipt creation. Meanwhile, operations can mutate external program state. That is why we need **explicit dependency ordering**, rather than looking solely at each function's input and output types.

A **side effect** is observable behavior beyond the normal return value: writing files, modifying a database, printing to the console, sending emails, making network requests, or reading a varying source such as current time. Not every side effect is wrong; what matters is specifying **where, when, and in what order they occur**.

## 2. Pure Function Composition vs. Effectful Operation Composition

With two pure functions:

```ts
const increase = (x: number): number => x + 1;
const double = (x: number): number => x * 2;

const calculate = (x: number): number => double(increase(x));

console.log(calculate(3)); // 8
```

`double(increase(3))` applies `increase` first and then applies `double` to its result. Because they are pure, we can substitute calls with equivalent values during reasoning without worrying about logs, network data, or external state.

Now add side effects:

```ts
const stepA = (x: number): number => {
  console.log("A");
  return x + 1;
};

const stepB = (x: number): number => {
  console.log("B");
  return x * 2;
};

const first = (x: number): number => stepB(stepA(x));
const second = (x: number): number => stepA(stepB(x));

first(3);  // prints "A" then "B"; returns 8
second(3); // prints "B" then "A"; returns 7
```

In TypeScript/JavaScript, function arguments are evaluated before calling the outer function. Therefore, `stepB(stepA(x))` triggers `stepA`'s side effect before `stepB`'s. That is a language-specific evaluation rule, not a general guarantee that effectful expressions can be freely rearranged while preserving behavior.

Distinguish two questions:

- **Are the values equal?** For example, with pure addition of two numbers, swapping the two operands does not change the sum.
- **Are the side-effect traces equal?** Swapping two log writes, order creations, or money transfers typically produces two different traces.

With side effects, ordering is often part of the **business contract**. Reordering two steps is only allowed once you have proven they are independent and swapping them changes nothing observed by users or external systems.

## 3. Three Ordering Concepts in Asynchronous Tasks

In JavaScript, clearly separate three moments:

| Concept | Question | Example |
| --- | --- | --- |
| **Evaluation order** | Which expression or call is evaluated first? | `loadA()` is called before `loadB()` |
| **Effect start order** | When does external work begin? | A `fetch()` call may start I/O immediately |
| **Completion order** | Which task finishes processing first? | `loadB()` may finish before `loadA()` |

Consider:

```ts
const aPromise = fetch("/api/a");
const bPromise = fetch("/api/b");

const a = await aPromise;
const b = await bPromise;
```

Both `fetch` calls have already fired before `aPromise` is awaited. Placing two `await` statements afterward does not turn those two requests into sequentially started operations. `bPromise` can complete before `aPromise`; only reading results `a` then `b` occurs in the order of the `await` statements.

If the first task must **succeed before starting** the second task, we need:

```ts
const a = await fetch("/api/a");
const b = await fetch("/api/b");
```

Here `fetch("/api/b")` happens only after `await fetch("/api/a")` completes normally. If the first request rejects without being handled, the second request is never started.

> **Key point:** `await` controls where the program waits. It does not revert an already-created Promise back to an "unstarted" state.

## 4. Describing Work with `Task` to Control Execution Timing

In functional-style TypeScript, a simple way to describe an asynchronous task is a **zero-argument function returning a Promise**:

```ts
type Task<A> = () => Promise<A>;
```

`Task<A>` encapsulates **work that will execute when the function is called**. Constructing a `Task` properly does not start side effects yet. Compare:

```ts
// Creates Promise immediately: request starts when expression is evaluated.
const eagerRequest: Promise<Response> = fetch("/api/orders");

// Only creates a work description; fetch has not been called yet.
const lazyRequest: Task<Response> = () => fetch("/api/orders");

// Only now does the request start.
const response = await lazyRequest();
```

Thunk representation does not automatically make all code pure. If a `Task`-creating function logs during construction, it still produces an early effect. And when `Task` runs, external effects genuinely occur. The model's value lies in **clarifying the boundary between description and execution**.

### `of`: Lifting a Value into a Task

```ts
const ofTask = <A>(value: A): Task<A> => async () => value;
```

`ofTask(5)` builds a task that returns `5` when run, requiring no I/O.

### `map`: Transforming a Successful Result

```ts
const mapTask = <A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> => async () => f(await task());
```

`mapTask` preserves how the source task executes and transforms its result with `f`. In functional style, `f` should be a pure function. Technically TypeScript does not stop `f` from performing side effects, so usage requires design discipline.

### `flatMap`: Chaining a Task After Another Task's Result

```ts
const flatMapTask = <A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> => async () => {
  const value = await first();
  return next(value)();
};
```

This is the most important mechanism in this lesson:

1. Run `first` and wait for its result.
2. Only if `first` succeeds, use the returned value to build task `next`.
3. Run `next` and return the final result.

This sequencing handles **dependent** operations. `flatMapTask` creates a new `Task<B>`, so until the combined task runs, neither inner task has executed.

In Monad terms, `ofTask` and `flatMapTask` enable composing tasks in an asynchronous context. Monad laws are interpreted in terms of **observable behavior** when tasks execute—assuming task-creating functions obey the contract—rather than comparing memory equality of two function objects.

## 5. Complete Example: Reserve Stock → Charge Payment → Save Receipt

We build a self-contained TypeScript workflow. Business data creation uses typed immutable objects; external operations enter via `Ports` to separate them from composition logic.

The example simulates successful tasks using an `events` array to observe ordering. In a real application, the corresponding functions call inventory, a payment gateway, and a database.

```ts
type Task<A> = () => Promise<A>;

const ofTask = <A>(value: A): Task<A> => async () => value;

const mapTask = <A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> => async () => f(await task());

const flatMapTask = <A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> => async () => {
  const value = await first();
  return next(value)();
};

type Order = Readonly<{
  id: string;
  sku: string;
  amount: number;
}>;

type Receipt = Readonly<{
  orderId: string;
  reservationId: string;
  paymentId: string;
}>;

interface Ports {
  reserveStock(sku: string): Promise<string>;
  chargePayment(amount: number): Promise<string>;
  saveReceipt(receipt: Receipt): Promise<void>;
}

// Builds a Task: does not call any I/O method yet.
const processOrder = (order: Order, ports: Ports): Task<Receipt> =>
  flatMapTask(
    () => ports.reserveStock(order.sku),
    (reservationId) =>
      flatMapTask(
        () => ports.chargePayment(order.amount),
        (paymentId) => {
          const receipt: Receipt = {
            orderId: order.id,
            reservationId,
            paymentId,
          };

          return mapTask(
            () => ports.saveReceipt(receipt),
            () => receipt,
          );
        },
      ),
  );

// Fake adapter: replaces real I/O with an observation trace.
const events: string[] = [];
const fakePorts: Ports = {
  reserveStock: async (sku) => {
    events.push("reserve:" + sku);
    return "r-001";
  },
  chargePayment: async (amount) => {
    events.push("charge:" + amount);
    return "p-001";
  },
  saveReceipt: async (receipt) => {
    events.push("save:" + receipt.orderId);
  },
};

const order: Order = {
  id: "o-001",
  sku: "BOOK",
  amount: 120000,
};

const task = processOrder(order, fakePorts);

console.log(events); // []
const receipt = await task();

console.log(events);
// ["reserve:BOOK", "charge:120000", "save:o-001"]
console.log(receipt);
// { orderId: "o-001", reservationId: "r-001", paymentId: "p-001" }
```

Notable details:

- `processOrder` only **constructs** the workflow. Before `await task()`, `events` is still empty.
- Payment charging starts only after stock reservation succeeds and returns `reservationId`.
- The receipt is saved only after receiving `paymentId`. Constructing `receipt` is a pure data calculation.
- `flatMapTask` expresses data dependencies via return values. `mapTask` restores `receipt` after a persistence task returning `void`.
- The `events` array is mutable state **confined to the test adapter**. Isolating it makes verifying sequential behavior easy without calling real services.

In this example, all three steps succeed nearly instantaneously. With real I/O, each step takes time and can fail. `flatMapTask` guarantees **not starting the next step before the prior step finishes successfully**. It does not by itself solve rollbacks, consistency, or errors arising from external systems.

## 6. Adding an Observation Step with `tap`

Sometimes we want to write a log after a task while preserving the business value for subsequent steps. Instead of rewriting composition manually, we can use a higher-order helper:

```ts
const tapTask = <A>(
  task: Task<A>,
  observe: (value: A) => Task<void>,
): Task<A> =>
  flatMapTask(
    task,
    (value) => mapTask(observe(value), () => value),
  );
```

`tapTask` runs `observe(value)` only after `task` succeeds, waits for it to finish, and returns `value`. Example:

```ts
const loadPrice: Task<number> = async () => 100;

const tracedPrice = tapTask(
  loadPrice,
  (price) => async () => {
    console.log("Loaded price:", price);
  },
);

const price = await tracedPrice(); // Logs message; price === 100
```

Unlike `mapTask`, which takes a pure transformation function, `tapTask` makes explicit the **intent to observe via an effect**. However, if the logging task rejects, `tracedPrice` rejects too. For logs that must never break business flow, define a dedicated logging-failure policy rather than using `tapTask` blindly.

In systems wanting to **accumulate auxiliary metadata without executing I/O yet**, `Writer<W, A>` can be chosen: each step returns a value alongside pure metadata to combine. Only at the outer boundary does the system decide whether to write that information externally. `Task` fits better when describing and running actual asynchronous operations.

## 7. Sequential vs. Concurrent Execution

Not every sequence of tasks must be chained with `flatMap`. If two tasks are **independent**, such as fetching shipping rates and tax tables from two different services, they can run concurrently:

```ts
type Shipping = Readonly<{ fee: number }>;
type TaxRate = Readonly<{ rate: number }>;

const readShipping: Task<Shipping> = () => fetchShipping();
const readTaxRate: Task<TaxRate> = () => fetchTaxRate();

const loadInputs: Task<readonly [Shipping, TaxRate]> =
  () => Promise.all([readShipping(), readTaxRate()]);
```

In this illustrative snippet, `fetchShipping` and `fetchTaxRate` are application-provided APIs. Both tasks start only when `loadInputs()` is called. When executed, both `readShipping()` and `readTaxRate()` are invoked while constructing the Promise array; `Promise.all` succeeds only when both succeed.

Comparison diagram:

```mermaid
flowchart TD
    subgraph SEQ["Sequential: dependent"]
        A["reserveStock"] --> B["chargePayment"]
        B --> C["saveReceipt"]
    end
    subgraph PAR["Concurrent: two independent reads"]
        D["Start reading data"] --> E["readShipping"]
        D --> F["readTaxRate"]
        E --> G["Wait for both"]
        F --> G
    end
```

Three easy-to-miss points:

1. **The element order in the result** of `Promise.all` matches the order Promises were passed in, **not** completion order. `[shipping, taxRate]` preserves positions even if tax finishes first.
2. **`Promise.all` does not cancel remaining tasks by default** when one rejects. Tasks already started can keep running and produce side effects. Cancellation requires explicit coordination, such as `AbortSignal` when APIs support it.
3. **Concurrency does not mean atomic transaction.** If two tasks write to shared external state, race conditions or partial results can occur. Analyze dependencies and consistency before running concurrently.

Never use `Promise.all([reserveStock(), chargePayment()])` for an order flow where charging is only valid after reserving stock. Starting both at once violates the business rule even if the code ultimately `await`s both.

## 8. Errors Do Not Make Prior Side Effects Vanish

With `flatMapTask`, if the first task rejects, the next step **is not called**. If the second step rejects, the third is not called. This *short-circuiting* behavior is helpful, yet does not restore the system to its initial state.

Consider:

```text
reserveStock ── succeeded; warehouse has reserved an item
chargePayment ── failed; Promise rejected
saveReceipt ── not executed
```

The item may still be reserved because the first operation created a real side effect. Promise rejection only alters control flow inside the program; **it does not undo already-succeeded I/O commands**.

Handling approaches depend on business logic and infrastructure:

| Solution | Meaning | Limitation |
| --- | --- | --- |
| Single-DB transaction | Commit or roll back operations within a DB-supported transaction scope | Does not automatically cover payment gateways and other external services |
| Compensation step | When payment fails, attempt to release the stock reservation | Compensation itself can fail; needs monitoring and follow-up |
| Stateful saga / workflow | Record progress, retry, or compensate in a managed way | Requires designing intermediate states and recovery mechanisms |
| Outbox / durable events | Combine internal data updates with storing events for later dispatch | Still requires handling duplicates, latency, and delivery order |

A workflow can keep the `Task`/`flatMap` structure while still requiring the mechanisms in the table above. **Ordered composition is a control-flow concern; atomicity and recovery are system-consistency concerns.**

## 9. Retries, Idempotency, and Re-Running Commands

With `Task` represented as a zero-argument function, each invocation can **re-run side effects**:

```ts
const task = processOrder(order, fakePorts);

await task();
await task(); // May reserve stock, charge payment, and save receipt a second time!
```

Do not think of `Task` as a "memoized result." To share a single executed result, caching the Promise or result must be designed explicitly, alongside expiration and error policies.

Similarly, if a timeout occurs after sending a payment request, we **cannot conclude for certain that the transaction failed**: the payment gateway may have processed it while the response was lost. Blind retrying can double-charge.

Therefore:

- Use a stable **idempotency key** for commands at risk of duplication, if supported by the target system.
- Distinguish retryable errors from business errors that should not be retried.
- Set bounded retry counts, backoff, and controlled timeouts.
- Clarify which operations are safe to retry and which require checking status first.
- Never assume retrying the same `Task` produces no new side effects.

**Idempotent** means executing a command repeatedly per contract maintains the same desired **effective state**, without necessarily returning identical responses or producing identical logs. Not every HTTP `POST`, email send, or payment is inherently idempotent.

## 10. Ordering in Language Models and Reasoning Limits

In functional programming, we care about **referential transparency**: replacing a pure expression with its value does not alter program behavior. Side effects make reordering, duplicating, or eliminating expressions dangerous.

A few boundaries to keep in mind:

**Function composition does not dictate a universal execution schedule across all tools.** Strict languages like JavaScript evaluate arguments in defined order. Languages or constructs with lazy evaluation may defer evaluating expressions. Tools like `Task` use wrapper functions to defer; only calling `task()` triggers properly placed inner effects.

**Types do not enforce purity.** TypeScript lets a function typed `(x: number) => number` call `console.log`. `map`/`flatMap` combinators are most reliable when core calculations are pure and side effects sit inside explicit adapter functions.

**Side-effect ordering is usually non-commutative.** "Write A then write B" normally differs from "write B then write A." Even if both reach the same final state, logs, notifications, or external observers may perceive different orders.

**Designed order may not match externally observed order.** A service may accept commands in order yet process or emit events asynchronously. If delivery order guarantees are required, sequence numbers, business-key locking, or sequential processors must be designed on the target system.

**Side effects always live at an execution boundary.** Designing a pure core and an I/O shell (*functional core, imperative shell*) simplifies testing: the core decides *what to do* from data; the shell decides *when and how* to invoke external operations. `Task` is one tool for expressing that boundary, not the only way.

## 11. How to Test a Task Chain

For an effectful workflow, checking only the final value is rarely enough. Test both the **call trace** and key failure branches:

- When all steps succeed: the trace `reserve → charge → save` appears in exact order; output holds the exact IDs returned by each step.
- When stock reservation fails: no calls to charge payment or save receipt.
- When payment fails: no call to save receipt; stock-release or failure-recording policy activates in the responsible layer.
- When saving receipt fails: do not blindly charge again; define reconciliation and recovery rules.
- When re-invoking the task: repeat behavior matches the idempotency contract, rather than assuming `Task` memoizes itself.
- When running concurrently: test independence and possible ending states under varied completion orders.

Fake adapters or test doubles recording events into an array like `events` in the example offer a simple way to observe order. However, simulated tests do not replace integration tests for transactions, timeouts, cancellation, or retries with real services.

## 12. Practice Exercises

**Exercise 1 — Classifying a chain.** An application needs to load user configuration, load a product list, and then generate an invoice using the tax rate from configuration. Identify which two steps can load concurrently and which must wait for data. Express this using `Promise.all` and `flatMapTask` or sequential `await`. State the independence assumptions for the two load operations.

**Exercise 2 — Tracing failures.** Replace `fakePorts` with a fake where `chargePayment` returns a rejected Promise. Predict the contents of `events` when running `processOrder` and explain why `saveReceipt` does not appear. Then sketch where a compensating `releaseReservation` step would belong.

**Exercise 3 — Avoiding premature starts.** Compare:

```ts
// A: Both Promises are created before await.
const p1 = sendFirst();
const p2 = sendSecond();
await p1;
await p2;

// B: Call the second step only after the first succeeds.
await sendFirst();
await sendSecond();
```

Assume the functions start I/O when called. **Answer:** A starts both operations before the first `await`, so the second step may run even if the first later rejects; B starts the second step only if the first completes successfully. This guarantee also assumes no related tasks were started elsewhere.

**Exercise 4 — Idempotency.** Design a payment-charge request carrying an idempotency key derived from `order.id`. Describe how to handle sending the command, losing the connection before receiving the response, and retrying. Explain why "calling `processOrder()` again from the start" is not enough to ensure safety.

**Self-check question:** Can `Promise.all` be used for two independent reads and return results in their original positions? **Yes.** However, it does not guarantee completion order, does not automatically cancel remaining tasks when one fails, and does not wrap prior side effects in a transaction.

Composing effectful steps requires treating **ordering** as part of design. By separating pure functions from I/O adapters, describing deferred tasks, and using `flatMap` for data dependencies, we clarify when each action is allowed to begin. When scaling to concurrent execution or distributed systems, error handling, cancellation, retries, and data consistency still require explicit design.
