# Distinguishing Side-Effect Control from Eliminating All Changes in a System

A common misconception when starting **Functional Programming** is: "Functional programming forbids changing data, so an application written in functional style is not allowed to change anything." Understood that way, we could never build apps that place orders, send emails, save profiles, process payments, or update UIs. Yet **the goal of functional programming is not to freeze the world**. The goal is to give changes and environmental dependencies **clear locations, ordering, and contracts**, so core logic remains easy to reason about, test, and compose.

This lesson belongs to the **State and Side Effects** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will separate three questions that are often conflated:

1. **Can a value mutate?** This is a question about immutable data and mutable state.
2. **Does a function do anything beyond returning a result?** This is a question about pure functions and side effects.
3. **Can the system change the outside world?** This is a question about organizing and executing effects—not a demand to forbid all change.

After this lesson, you should be able to:

- Distinguish **state values**, **state mutation**, **side effects**, and **business state transitions**.
- Design pure state transitions taking old state and an event, returning new state plus a description of work to do.
- Explain the **functional core, imperative shell** pattern and why real-world interaction cannot be removed.
- Place clocks, randomness, I/O, and effect-executing functions at clear boundaries.
- Recognize limits of immutability, pure unit tests, concurrency handling, transactions, and replayability.
- Judge when to use functional style and when to use local updates or effectful APIs to keep designs maintainable.

## 1. Precise Definitions: State Differs from Side Effects

**State** is information describing a system at a point in time. For example, an order has total `150_000n` cents, status `"pending"`, and version `4`. State can be represented as an **ordinary value**: an object, record, list, or recursive data type.

A **state transition** is the relationship between the state before and after an event:

\[
S_{\text{old}} \xrightarrow{\text{event}} S_{\text{new}}
\]

**Mutation** is the action of modifying an existing data region in place, such as assigning `order.status = "paid"` or appending directly to an array. Mutation can happen purely on a local variable, or affect data referenced in multiple places.

A **side effect** in function design is behavior observable outside the returned value, such as modifying shared state, writing files, making network calls, logging, or altering persisted storage. **Reading** the clock, a random source, or global state may mutate nothing, yet creates **hidden dependencies** making results depend on more than parameters; thus it directly affects purity as well.

| Scenario | Represents state? | Externally observable side effect? |
| --- | --- | --- |
| Compute new price from old price and passed tax rate | Has input/output data | No, if pure |
| Create a new order object with `status: "paid"` | Has new state | No, if only returning a new object |
| Mutate an order object held elsewhere too | Has mutation | Potentially yes, because others see the change |
| Call API to persist order | May update system state | Yes |
| Call `console.log` inside a tax-calculation function | Does not necessarily change business data | Yes |
| Read `Date.now()` to check expiration | Does not necessarily write data | Has environment dependency; impure in explicit inputs |

Key point: **"Having state" does not mean "having side effects," and "not mutating input variables" is insufficient to prove a function is pure.**

## 2. The System Still Changes When Logic Is Written Purely

Suppose an initial order state is:

~~~ts
type SimpleOrder = Readonly<{
  id: string;
  status: "pending" | "paid";
}>;

const before: SimpleOrder = {
  id: "O-42",
  status: "pending",
};

function markPaid(order: SimpleOrder): SimpleOrder {
  return { ...order, status: "paid" };
}

const after = markPaid(before);

console.assert(before.status === "pending");
console.assert(after.status === "paid");
~~~

`markPaid` does not modify `before`; it **creates a value representing the new state**. Nevertheless, the difference between `before` and `after` still expresses a **real business change**: the order has been marked paid in the computed result.

We can write:

\[
\operatorname{update} : S \times I \rightarrow S
\]

Here `S` is the state type and `I` is input data or an event. Given stable `S` and `I`, a pure function returns the same result and affects nothing outside.

If the system needs to save the new state, **another layer must perform the write**. Thus:

~~~text
Old state + new data
         │
         ▼
 State transition function
         │
         ▼
     New state
         │
         ▼
Orchestration layer performs save
         │
         ▼
External system changes
~~~

Only the **save** step is an I/O effect. Computing the new state can remain pure and be tested without a database. That is **controlling where change happens**, not eliminating change.

## 3. Pure Functions and Substitution by Value

A function is commonly called **pure** when its output is determined by its inputs and calling it produces no observable side effects. For example:

~~~ts
function addFeeCents(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  return subtotalCents + feeCents;
}

console.assert(addFeeCents(12_000n, 500n) === 12_500n);
~~~

This function does not read the clock, global variables, or API results; nor does it write data externally. Hence, in ordinary value-consuming contexts, `addFeeCents(12_000n, 500n)` can be replaced by `12_500n` without changing program meaning. That is the intuition behind **referential transparency**.

Conversely:

~~~ts
let calls = 0;

function addFeeTracked(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  calls += 1;
  return subtotalCents + feeCents;
}

addFeeTracked(12_000n, 500n); // calls = 1
addFeeTracked(12_000n, 500n); // calls = 2
~~~

Both calls return the same amount, yet the program can also observe `calls`. We cannot substitute the call with a constant while preserving all behavior. Likewise, a function reading `Date.now()` may write no state, yet current time is a **hidden input** making the computation non-deterministic from declared parameters alone.

**Scope note:** calling a function pure usually assumes valid inputs, that data is not mutated concurrently mid-computation, and no undocumented effects/exceptions occur. In JavaScript/TypeScript, seeing `const` or `Readonly<T>` alone does not prove these conditions.

## 4. A Pure State Transition Can Also Return an Effect Plan

In real applications, state transitions often entail follow-up work: marking an order paid, sending a receipt, creating an audit event. We can separate **decision** from **execution** via a pure function returning:

\[
\operatorname{decide} :
S \times E \rightarrow
\operatorname{Result}(S' \times \operatorname{Commands}, Error)
\]

Where:

- `S` is the current state.
- `E` is the validated event or input.
- `S'` is the proposed state after handling.
- `Commands` is **data describing effects to execute**, not I/O calls yet.
- `Error` is the reason business rules could not apply.

### 4.1. The Data Types

~~~ts
type OrderStatus = "pending" | "paid";

type Order = Readonly<{
  id: string;
  status: OrderStatus;
  totalCents: bigint;
  version: number;
  paymentId?: string;
}>;

type PaymentCaptured = Readonly<{
  kind: "payment-captured";
  paymentId: string;
  amountCents: bigint;
}>;

type EffectCommand = Readonly<{
  kind: "enqueue-receipt";
  orderId: string;
  paymentId: string;
}>;

type Decision =
  | Readonly<{
      ok: true;
      order: Order;
      commands: readonly EffectCommand[];
    }>
  | Readonly<{
      ok: false;
      error:
        | "INVALID_AMOUNT"
        | "ALREADY_PAID_WITH_ANOTHER_PAYMENT";
    }>;
~~~

The types express clearly **what can happen**. `PaymentCaptured` is known input info; `EffectCommand` merely describes intent to enqueue a receipt. Neither `sendEmail` nor `saveOrder` exists inside these types.

### 4.2. Making Business Decisions Without Touching I/O

~~~ts
function decideCapturedPayment(
  order: Order,
  event: PaymentCaptured
): Decision {
  if (event.amountCents !== order.totalCents) {
    return { ok: false, error: "INVALID_AMOUNT" };
  }

  if (order.status === "paid") {
    // Event with the same paymentId arrives again: create no new work.
    if (order.paymentId === event.paymentId) {
      return { ok: true, order, commands: [] };
    }
    return {
      ok: false,
      error: "ALREADY_PAID_WITH_ANOTHER_PAYMENT",
    };
  }

  return {
    ok: true,
    order: {
      ...order,
      status: "paid",
      paymentId: event.paymentId,
      version: order.version + 1,
    },
    commands: [{
      kind: "enqueue-receipt",
      orderId: order.id,
      paymentId: event.paymentId,
    }],
  };
}

const initial: Order = {
  id: "O-42",
  status: "pending",
  totalCents: 12_500n,
  version: 4,
};

const event: PaymentCaptured = {
  kind: "payment-captured",
  paymentId: "P-9",
  amountCents: 12_500n,
};

const decision = decideCapturedPayment(initial, event);
console.assert(decision.ok);
if (decision.ok) {
  console.assert(initial.status === "pending");
  console.assert(decision.order.status === "paid");
  console.assert(decision.order.version === 5);
  console.assert(decision.commands.length === 1);
}
~~~

Here a **business state change** has been completely computed, yet no database row has been written and no email has been sent. When receiving the same event again against **the updated state**, the function returns the existing state and an empty command list:

~~~ts
if (decision.ok) {
  const repeated = decideCapturedPayment(decision.order, event);
  console.assert(repeated.ok);
  if (repeated.ok) {
    console.assert(repeated.order.version === 5);
    console.assert(repeated.commands.length === 0);
  }
}
~~~

This expresses the rule **do not propose sending a second receipt** when receiving duplicate `paymentId`. Still, this is idempotency only **at the decision level against updated state**; by itself it does not guarantee the real system handles duplicate messages safely across multiple concurrent processes.

### 4.3. Why Is the Receipt Command Still Just Data?

The value:

~~~ts
const command: EffectCommand = {
  kind: "enqueue-receipt",
  orderId: "O-42",
  paymentId: "P-9",
};
~~~

contains only a **description of work to perform**. It sends no email, writes no log, and opens no connection. Creating and inspecting an `EffectCommand` is as pure as creating any immutable object.

**Describing an effect is not executing an effect.** An orchestration layer, worker, or *interpreter* must take this command and decide when, how, and with what error policy to execute it.

## 5. Functional Core and Imperative Shell

A commonly used architecture is **functional core, imperative shell**:

- **Functional core**: receives existing values, computes rules, and returns results/new state/planned commands.
- **Imperative shell**: communicates with databases, networks, clocks, users, and messaging systems; controls ordering, errors, and resource lifecycles.

~~~mermaid
flowchart TD
    A["HTTP / Event / Scheduler"] --> B["Shell: validate and load data"]
    B --> C["Core: pure decision"]
    C --> D{"Outcome?"}
    D -- "Business error" --> E["Shell: return typed error"]
    D -- "Success" --> F["Shell: commit state and commands"]
    F --> G["DB / Outbox / Message broker"]
    G --> H["Worker executes commands and handles retries"]
~~~

This pushes **effects to the boundary** so rules remain reusable and independently testable. Avoid thinking the shell is "unimportant code": the shell itself guarantees transactions, authorization, timeouts, retries, cancellation, logging, and other operational properties.

### 5.1. The Orchestration Layer That Actually Writes Data

Suppose the system exposes these operations:

~~~ts
type PersistencePorts = Readonly<{
  loadOrder: (id: string) => Promise<Order | null>;
  commitWithOutbox: (
    expectedVersion: number,
    next: Order,
    commands: readonly EffectCommand[]
  ) => Promise<"committed" | "conflict">;
}>;

type HandlePaymentResult =
  | "committed"
  | "already-handled"
  | "not-found"
  | "invalid-event"
  | "version-conflict";

async function handlePaymentCaptured(
  orderId: string,
  event: PaymentCaptured,
  ports: PersistencePorts
): Promise<HandlePaymentResult> {
  const previous = await ports.loadOrder(orderId);
  if (previous === null) return "not-found";

  const decision = decideCapturedPayment(previous, event);
  if (!decision.ok) return "invalid-event";
  if (decision.order === previous && decision.commands.length === 0) {
    return "already-handled";
  }

  const saved = await ports.commitWithOutbox(
    previous.version,
    decision.order,
    decision.commands
  );
  return saved === "committed"
    ? "committed"
    : "version-conflict";
}
~~~

This is the **impure** part: `loadOrder` and `commitWithOutbox` interact externally. The name `commitWithOutbox` expresses a **contract requirement**: the storage layer must update the order version and write commands into the outbox **within the same durable transaction**, or return a version conflict. TypeScript **cannot enforce** that condition itself; the storage implementation must fulfill it and undergo integration testing.

Using `expectedVersion` detects when two processes read the same version and both attempt to update. If commit fails due to conflict, the orchestration layer can reload, re-evaluate the decision, and retry under a bounded policy. It must never silently overwrite newer state.

Email delivery can be handled later by a worker reading the outbox. If sending fails, the worker can retry; to avoid duplicate emails, the system needs **unique keys, deduplication, or receiver-side idempotency** depending on infrastructure capabilities. "Writing in the same transaction" bridges the gap between saving the order and saving **the intent to send**, without providing exactly-once network delivery on its own.

### 5.2. Who Decides When Effects Occur?

The pure core decides that an `enqueue-receipt` command **needs** to be recorded. The shell decides:

- Where authorization checks run and which data is trusted.
- How the current state version is loaded.
- Ordering of commits, message publishing, and response returns.
- When I/O fails, how retries, rollbacks, alerts, or compensation happen.
- How soon the outbox is processed and how completed work is detected.

This division does not reduce operational design needs; it **separates business decisions from mechanisms affecting the real world**.

## 6. Passing Clocks, Randomness, and Configuration as Input Data

A classic hidden dependency is **the current time**:

~~~ts
function isExpiredImplicit(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}
~~~

Given the same `expiresAtMs`, results can differ across calls. We can make time an explicit input:

~~~ts
function isExpiredAt(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}

console.assert(isExpiredAt(5000, 4999) === false);
console.assert(isExpiredAt(5000, 5000) === true);
~~~

In the outer layer, we capture a **timestamp snapshot**:

~~~ts
const nowMs = Date.now(); // Executed at the boundary.
const expired = isExpiredAt(5000, nowMs);
~~~

Similarly, to pick an experiment variant, the core can receive a validated `bucket` in `0..99` rather than calling `Math.random()`. For taxes or fees, the core receives **already-read and validated policies**, instead of reading environment variables or calling a config service in every function.

Moving dependencies to parameters makes tests reproducible, yet does not solve everything automatically: **configuration can change between computation and write**, clocks across machines can drift, or policies can update mid-request. Those are **data-versioning and consistency** issues, unsolvable by a single pure function alone.

### Passing an I/O Capability Differs from Passing a Value

~~~ts
type Clock = Readonly<{ now: () => number }>;

function expiredUsingClock(
  expiresAtMs: number,
  clock: Clock
): boolean {
  return clock.now() >= expiresAtMs;
}
~~~

`Clock` **makes the dependency public and easy to fake** in tests, yet `expiredUsingClock` still invokes an environment-reading capability; if `clock.now()` returns different values, the call is non-deterministic in `expiresAtMs` alone. To make the core truly a fixed value transformation, sample `nowMs` at the boundary and **pass the timestamp value** into the core.

Dependency injection improves substitutability and testability; it **does not prove purity** of the function using the dependency.

## 7. Data Immutability Is Not a Ban on Every Assignment

A local variable can be updated during computation without producing externally observable effects:

~~~ts
function sumLocal(values: readonly bigint[]): bigint {
  let total = 0n;
  for (const value of values) {
    total += value;
  }
  return total;
}

console.assert(sumLocal([2n, 3n, 5n]) === 10n);
~~~

In this example, `total` exists solely within the function scope. No external reference lets other code read/write `total`; the output depends only on the stable input number array. Therefore, using a local temporary variable **does not make the function lose purity** in observable behavior.

Conversely:

~~~ts
const sharedTotals: bigint[] = [];

function sumWithSharedEffect(values: readonly bigint[]): bigint {
  const total = values.reduce((a, b) => a + b, 0n);
  sharedTotals.push(total); // Mutates externally visible data.
  return total;
}
~~~

The second function has a side effect because anyone holding `sharedTotals` can observe the appended element.

### Shallow Copy and Shared References

~~~ts
type Cart = Readonly<{
  items: readonly Readonly<{ sku: string; quantity: number }>[];
}>;

function appendItem(
  cart: Cart,
  item: Readonly<{ sku: string; quantity: number }>
): Cart {
  return {
    ...cart,
    items: [...cart.items, item],
  };
}
~~~

`appendItem` creates a new cart object and a new array, without calling `push` on the input array. However, **spread only performs a shallow copy**, so existing item objects remain shared by reference. `Readonly<T>` in TypeScript is primarily type-checked; it **does not freeze objects at runtime**, nor automatically prevent nested references from being mutated by other code.

When values must stay stable across steps, agree on **data ownership**, validate inputs, snapshot where needed, or use appropriate immutable structures. Do not blindly deep-clone everything: memory, copy cost, and clarity are design factors too.

## 8. Describing Effects as Values Differs from Deferring with Thunks

There are at least two common ways to separate **description** from **execution**:

1. Create **command-describing data** (`EffectCommand`). An executor interprets the command.
2. Create **an uninvoked function** (thunk or `Task`) that performs work only when called.

Minimal `Task` example:

~~~ts
type Task<A> = () => Promise<A>;

function makeSaveTask(
  order: Order,
  save: (value: Order) => Promise<void>
): Task<void> {
  return () => save(order);
}

const calls: string[] = [];
const fakeSave = async (value: Order): Promise<void> => {
  calls.push("saved " + value.id);
};

const task = makeSaveTask(initial, fakeSave);
console.assert(calls.length === 0);

async function runTaskDemo(): Promise<void> {
  await task();
  console.assert(calls.join(",") === "saved O-42");
}

void runTaskDemo();
~~~

`makeSaveTask` only builds a function capturing `order` and `save`. Calling `task()` runs `save(order)`. However:

- **A described `Task` does not guarantee the effect will ever run**; something must invoke the `Task`.
- Calling `task()` multiple times can write multiple times, unless the underlying API deduplicates.
- A `Task` can close over references mutated unexpectedly; reasoning over stable data requires managing ownership.
- Calling an `async` function starts running its body immediately (up to the first `await`), and `new Promise(...)`'s executor runs when the Promise is created. **Promises are not lazy work descriptions by default.**

Unlike `Task`, `EffectCommand` is **serializable data** if its fields are plain data. That helps when persisting to an outbox and recovering work. Yet a command does not know **how** to execute itself; an interpreter and error contract are required.

**Both approaches aim to control when and how execution happens, not to eliminate side effects.**

## 9. Distinguishing Pure Errors, Exceptions, and I/O Errors

In the pure core, expected business errors should be represented as typed results when appropriate:

~~~ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function requirePositiveAmount(
  amountCents: bigint
): Result<bigint, "NON_POSITIVE_AMOUNT"> {
  return amountCents > 0n
    ? { ok: true, value: amountCents }
    : { ok: false, error: "NON_POSITIVE_AMOUNT" };
}

console.assert(requirePositiveAmount(5n).ok);
console.assert(!requirePositiveAmount(0n).ok);
~~~

Yet the outer layer can encounter failures unrelated to business inputs: database timeouts, dropped connections, version conflicts, service rejections, or resource exhaustion. These may surface as Promise rejections, exceptions, or API error values.

It is vital **not to conflate**:

- `InvalidAmount`: invalid input.
- `OrderNotFound`: missing business entity.
- `VersionConflict`: state changed compared to the snapshot used to decide.
- `DatabaseUnavailable`: infrastructure failed to serve the request.

They lead to different actions: asking the user to fix input, reporting not found, reloading and recomputing, or bounded retrying. Returning `false` for every failure obscures what went wrong and risks retrying the wrong kind of failure.

Additionally, a callback inside `map`, `flatMap`, or `reduce` **can throw exceptions**. Even though these operations are common in functional style, method names do not guarantee callbacks are pure, non-throwing, or free of shared-state mutation.

## 10. Controlling Effects Under Concurrency

When multiple operations attempt to modify the same data, having a pure decision function **does not resolve conflicts by itself**.

Suppose two requests read concurrently:

~~~text
Order version = 4, status = pending
         /                       \
        /                         \
  Request A                    Request B
  reads v4                     reads v4
  computes state v5            computes state v5
        \                         /
         \                       /
    Both attempt to write to the same order
~~~

Without version checks or proper transactions, both requests can produce **the same transition** and emit the receipt command twice. The pure core yields the same decision for the same input; that helps reasoning, not synchronization.

Techniques that usually must be combined:

- **Optimistic concurrency control:** write only if the current version still equals `expectedVersion`.
- **Unique constraints:** reject duplicate records sharing a `paymentId` or business key where appropriate.
- **Transactions:** update related records atomically within what the storage engine supports.
- **Transactional outbox:** persist state changes alongside message-publishing intent so workers can resume after crashes.
- **Idempotency keys and deduplication:** recognize already-processed operations when requests are resent.
- **Bounded retries:** retry only under appropriate conditions; never blindly retry every error type.

**In-memory object immutability and distributed data consistency are two separate problems.** Design and test at both levels.

### Idempotent Does Not Mean "The Network Only Calls Once"

An idempotent API can be called multiple times while leaving the final state with the **same business effect** as calling once, within a defined key and policy. It does not guarantee the sender or network only sends one request.

For example, a worker might send an email and lose connection before recording completion; a retry may resend. When strict non-duplication is required, implement deduplication or idempotency at the executor/receiver layer. The pure `decideCapturedPayment` function **cannot provide exactly-once delivery on its own**.

## 11. Event Sourcing and Reducers: Rebuilding State via Fold

A view natural to functional thinking is: **state is computed from an initial state and a sequence of events**.

\[
S_n =
\operatorname{foldl}(\operatorname{reduce},S_0,[e_1,e_2,\dots,e_n])
\]

If `reduce` is pure and events hold complete data, **replaying** the same event sequence in the same order produces the same final state.

Small example:

~~~ts
type CounterEvent =
  | Readonly<{ kind: "increment"; amount: bigint }>
  | Readonly<{ kind: "reset" }>;

function reduceCounter(
  count: bigint,
  event: CounterEvent
): bigint {
  switch (event.kind) {
    case "increment":
      return count + event.amount;
    case "reset":
      return 0n;
  }
}

const history: readonly CounterEvent[] = [
  { kind: "increment", amount: 3n },
  { kind: "increment", amount: 2n },
  { kind: "reset" },
  { kind: "increment", amount: 7n },
];

const finalCount = history.reduce(reduceCounter, 0n);
console.assert(finalCount === 7n);
~~~

`reduceCounter` only transforms values without reading or writing externally. Yet **persisting event history, preserving order, deduplicating, checking versions, and publishing events** remain boundary effects.

Not every system needs event sourcing; often storing current state with a version suffices. Replay also requires attention to **business rule versions and reference data**. If a reducer secretly reads current tax rates or wall-clock time, replaying history can yield different outcomes; required facts must be captured or versioned explicitly.

## 12. Side Effects of Logging and System Observability

Logging, metrics, and tracing are invaluable in production, yet at the function level they are **interactions outside the return value**:

~~~ts
function calculateDiscountWithLog(
  total: bigint,
  discount: bigint
): bigint {
  console.log("calculating discount");
  return total - discount;
}
~~~

If the core must stay pure, it can emit **diagnostic information** as data and let the shell log it:

~~~ts
type Calculation = Readonly<{
  remainingCents: bigint;
  diagnostics: readonly string[];
}>;

function calculateDiscount(
  total: bigint,
  discount: bigint
): Calculation {
  return {
    remainingCents: total - discount,
    diagnostics: ["Discount calculated"],
  };
}

const calculated = calculateDiscount(10_000n, 1_500n);
console.assert(calculated.remainingCents === 8_500n);

// At the I/O boundary:
for (const message of calculated.diagnostics) {
  console.log(message);
}
~~~

There is no need to return all logs from every function in production. The example only shows that **diagnostic decisions and log writing** can be separated. In real systems, observability often needs correlation IDs, trace contexts, log levels, sensitive-data redaction, and resource budgeting; some operational logs belong directly in the shell.

### Why "Push Logging Out" Should Not Be Applied Dogmatically?

Returning a large array of diagnostic events can consume more memory than streaming logs; a flow may crash before logs are flushed; concurrent requests also need aggregation and ordering. Separate business logic needing reasoning from observability details, without **sacrificing operational needs merely to make the entire program look pure**.

## 13. Testing: Verifying Pure Decisions and Effects Separately

Separating core and shell yields **two kinds of tests with distinct purposes**.

### 13.1. Testing the Core with Fixed Values

~~~ts
const pendingOrder: Order = {
  id: "O-100",
  status: "pending",
  totalCents: 9_000n,
  version: 3,
};

const paidEvent: PaymentCaptured = {
  kind: "payment-captured",
  paymentId: "P-100",
  amountCents: 9_000n,
};

const accepted = decideCapturedPayment(pendingOrder, paidEvent);
console.assert(accepted.ok);
if (accepted.ok) {
  console.assert(pendingOrder.status === "pending");
  console.assert(accepted.order.version === 4);
  console.assert(accepted.commands.length === 1);

  const duplicate = decideCapturedPayment(accepted.order, paidEvent);
  console.assert(duplicate.ok);
  if (duplicate.ok) {
    console.assert(duplicate.commands.length === 0);
  }
}

const wrongAmount = decideCapturedPayment(pendingOrder, {
  ...paidEvent,
  amountCents: 8_000n,
});
console.assert(!wrongAmount.ok &&
  wrongAmount.error === "INVALID_AMOUNT");
~~~

No database or email is needed to test decision logic. Additional cases to test: order already paid with a different `paymentId`, negative amounts, out-of-range versions, inputs with mutated references, and other business constraints. Clarify which inputs were validated before entering the core.

### 13.2. Testing the Shell with Fake Dependencies

~~~ts
const saved: string[] = [];

const fakePorts: PersistencePorts = {
  loadOrder: async (id) =>
    id === "O-100" ? pendingOrder : null,
  commitWithOutbox: async (expectedVersion, next, commands) => {
    saved.push(
      expectedVersion + ":" + next.version + ":" + commands.length
    );
    return "committed";
  },
};

async function testShell(): Promise<void> {
  const result = await handlePaymentCaptured(
    "O-100",
    paidEvent,
    fakePorts
  );
  console.assert(result === "committed");
  console.assert(saved.join("|") === "3:4:1");
}

void testShell();
~~~

This test confirms **the orchestration layer calls ports with the expected data**. It **does not prove** the real database commits atomically, the outbox is read properly, or duplicate emails are prevented. Those require **integration tests** or system tests with real or sufficiently realistic infrastructure.

### 13.3. Properties Worth Testing

- **Old input unchanged:** the decision does not mutate objects passed in.
- **Determinism:** same state and valid event produce equivalent results.
- **Decision-level idempotency:** duplicate already-applied events generate no new commands.
- **Nothing sent on error decision:** shell does not commit when core returns an error.
- **Version conflicts are never overwritten:** shell returns or handles `version-conflict` per contract.
- **Infrastructure errors separated from business errors:** Promise rejections, timeouts, and connection drops are handled separately.
- **Commands not lost or duplicated by transactions:** test outbox, dedup, and retry implementations.

## 14. Deferred Side Effects Change Observed Ordering

When a computation is **created** and when it is **executed** are two different moments. When effects are wrapped in a thunk or `Task`, creating the value does not automatically run the effect:

~~~ts
const events: string[] = [];

const deferred = (): number => {
  events.push("ran");
  return 42;
};

console.assert(events.length === 0);
const answer = deferred();
console.assert(answer === 42);
console.assert(events.join(",") === "ran");
~~~

This property helps **control** effects, yet introduces responsibilities: who runs the `Task`, how many times, can it be cancelled, and what happens if nobody runs it?

A lazy pipeline may process only **part** of the data, meaning logging or DB-writing callbacks placed inside might not run to completion. Therefore, **never implement mandatory side actions by hoping an iterator or pipeline will always be consumed to the end**.

### Ordering Is Not Decoration

With I/O steps, ordering can be part of business logic:

~~~text
Validate → compute decision → commit → publish message
~~~

You cannot arbitrarily rearrange it to:

~~~text
Publish message → commit → validate
~~~

because a confirmation might be sent for an order that was never saved. Meanwhile, **commit then send email directly** still leaves a gap if the process dies between steps. That is why the outbox pattern or an equivalent mechanism can be helpful.

Pure-function composition laws and Monad laws support **regrouping computations within defined semantics**, yet do not authorize arbitrarily reordering I/O. When interpreting effects, specify what equivalence is promised: final value only, errors too, or ordering and effect counts as well.

## 15. When to Choose Purity vs. Controlled Updates?

| Decision | When beneficial | Trade-offs and limits |
| --- | --- | --- |
| Compute new state with pure functions | Complex business rules, needing tests and replay | May allocate new values, requires immutable data management |
| Use local variables and internal updates | Large aggregations, high-performance algorithms | Must avoid leaking references and mutating shared inputs |
| Use `Readonly` or immutable structures | Reduce accidental mutation, easier reasoning | `Readonly` does not enforce runtime/deep immutability |
| Pass time/policy as values | Reproducible results, easy testing | Requires snapshot and data-version management |
| Inject I/O interfaces | Easy implementation swapping, shell testing | Functions calling I/O still have effects |
| Return commands as data | Pure decisions, persistable/replayable intent | Requires interpreter, durable persistence, and retries |
| Use transactions/outbox | Increase consistency between changes and command emission | More complex infrastructure and operations |
| Log directly in the shell | Convenient operational observability with context | Logging is an effect; control sensitive data and cost |

There is no rule saying "every line of code must be pure." A program made solely of pure functions with zero I/O execution could never interact with users or persist results. Conversely, coupling all business logic directly to databases and HTTP makes testing and reasoning hard.

**The practical goal is creating code regions with clear behavior and placing effects where they can be observed, monitored, and recovered.**

## 16. Design Process for Controlling Changes

When designing a feature with state and I/O, follow these steps:

1. **Identify states and events**: what does the system know beforehand, what new data arrives, and what states can it transition into?
2. **Write business rules as transformations**: where appropriate, take state/event and return an error or new state plus command descriptions.
3. **Make all external dependencies explicit**: clocks, configuration, randomness, databases, current user, and external system states; choose snapshots or ports as needed.
4. **Bound where effects run**: identify which functions are allowed to save, send, log, or emit events; never let callbacks disguised as data transforms silently perform I/O.
5. **Specify ordering and consistency**: which effects must happen first; are transactions, version checks, unique keys, or an outbox required?
6. **Specify errors and replayability**: how business errors differ from infrastructure errors; which operations can retry; how idempotency keys are defined.
7. **Test in two layers**: core with fixed inputs, shell with fake ports, then integration tests for real infrastructure.
8. **Measure cost and refine**: avoid unnecessary cloning of large structures; use isolated local updates when beneficial, provided observable contracts stay unchanged.

There is no need to build a command bus, event sourcing, outbox, or effect framework for adding two numbers. The level of abstraction and infrastructure should be **proportional to the consequences of effects being duplicated, lost, or executed out of order**.

## 17. Practice Exercises

### Exercise 1 — Classifying State and Side Effects

For each snippet below, determine: does it read hidden dependencies, does it mutate shared data, does it cause observable side effects, and can it be tested as a pure transformation?

~~~ts
const a = (x: number): number => x + 3;

const b = (x: number): number => x + Date.now();

const c = (items: readonly number[]): number =>
  items.reduce((sum, x) => sum + x, 0);

const log: number[] = [];
const d = (x: number): number => {
  log.push(x);
  return x + 3;
};
~~~

Explain why `b` may mutate no data yet still be impure, while `c` can be pure despite performing many calculation steps.

### Exercise 2 — Converting an In-Place Mutating Function

The following function mutates its input object:

~~~ts
type MutableOrder = {
  id: string;
  status: "pending" | "paid";
};

function payInPlace(order: MutableOrder): void {
  order.status = "paid";
}
~~~

Write `payImmutable(order): Readonly<MutableOrder>` returning a new object. Verify the original object is unchanged and the new result has `status === "paid"`. Explain why **creating a new state itself** is not a database call.

### Exercise 3 — Duplicate Payment Event Handling

Use `decideCapturedPayment`. Test three cases: successful payment from `pending`, duplicate `paymentId` on `paid` state, and a different `paymentId` on an already-paid state. Check the command count in each case. Give at least one reason why these tests are **insufficient** to prove a receipt will never be sent twice across multiple workers.

### Exercise 4 — Passing Time as Input

A coupon-checking function calls `Date.now()` internally. Rewrite it as `isCouponUsable(coupon, nowMs)`, where `coupon` has `enabled` and `expiresAtMs`. Test disabled, valid, and **at the exact expiration instant**. Identify which layer should supply `nowMs`.

### Exercise 5 — How Many Times Does a Task Run?

Create a `Task` taking a fake `save` function that increments a counter on each call. Check the counter after building the `Task`, after the first call, and after the second call. Explain why wrapping an operation in a `Task` **does not make it idempotent**.

### Exercise 6 — Planning Effects Without Executing Immediately

Write a pure function taking a `paid` order and returning the list of `EffectCommand`s needed to send a notification; then write a simple interpreter taking commands and calling an `enqueue` callback. Use a fake array to record the trace. Verify that **when creating the command list, zero calls to `enqueue` occur**.

### Exercise 7 — State and Consistency

Two requests both read version `10` and both want to write version `11`. Sketch the sequence of events if the system writes without version checks versus using `expectedVersion`. Explain how to handle the conflict on the second operation. Explain why a **pure reducer function** does not prevent lost updates by itself.

### Exercise 8 — Designing Boundaries for a Real System

An ordering application needs to check prices, select shipping fees, validate coupon codes, persist the order, publish messages, and send email. Split the tasks into **pure transformation core** and **I/O-executing shell**. Identify which data should be passed as snapshots, which effects need transactions or an outbox, and which errors should be returned as business data rather than treated as system errors.

## Takeaways

**Controlling side effects does not mean eliminating all change.** A pure function can compute a **new state**, a business decision, or a list of commands to execute. Real changes to databases, UIs, messaging systems, or external services happen when the **orchestration layer** executes those effects.

In Functional Programming, **immutable data**, **pure functions**, **composition**, **folds/reducers**, **Task**, and **data-described effects** all make core computations easier to reason about. Still, they do not replace transaction design, concurrency control, idempotency, retries, or operational observability. Clearly distinguish **computing state**, **executing changes**, and **ensuring changes happen reliably**: three related responsibilities that must never be conflated.
