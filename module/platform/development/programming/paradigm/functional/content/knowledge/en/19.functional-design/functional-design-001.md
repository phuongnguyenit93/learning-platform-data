# Functional Core, Imperative Shell: Separating Decisions from Execution

## Learning Objectives

A real-world program has to read data, query databases, make HTTP calls, check the time, write logs, and send notifications. These operations are necessary, but they make a program hard to reason about when mixed directly into business logic. The **Functional Core – Imperative Shell** pattern proposes a way to split responsibilities: **the core computes the decision about what should happen; the shell interacts with the world to execute that decision**.

This does not require using a purely functional programming language. It can be applied in TypeScript/JavaScript, Java, C#, Python, or multi-paradigm systems.

After this lesson, learners can:

- Identify **hidden inputs** and **side effects** that make business logic hard to test.
- Distinguish **pure business decisions** from **reading data and performing actions**.
- Design a core using pure functions, immutable data, and explicit data types.
- Write a shell that injects dependencies such as repositories and clocks, calls the core, and executes the result.
- Express commands and events as **data** rather than performing I/O at decision time.
- Test decisions without a real database or clock, while testing orchestration with fake adapters.
- Understand the limits of layer separation: transactions, retries, idempotency, concurrency, I/O errors, and observability still require dedicated design.

## 1. The Problem: A Function That Handles Both Decision and Execution

Suppose a system has an **order approval** feature. Simple rules:

- Only orders in the `draft` status may be approved.
- An order cannot be approved once the expiration timestamp has been reached or passed.
- Upon approval, transition the status to `approved` and record an `OrderApproved` event.
- Customer notifications are sent from the event after the decision has been persisted successfully.

A common implementation puts everything into one function:

```ts
async function approveOrderMixed(
  id: string,
  repository: OrderRepository,
  mailer: Mailer,
): Promise<void> {
  const order = await repository.findById(id);
  if (!order) throw new Error("Order not found");

  if (order.status !== "draft") {
    throw new Error("Cannot approve order");
  }

  if (Date.now() >= order.expiresAtMs) {
    throw new Error("Order has expired");
  }

  const updated = { ...order, status: "approved" as const };
  await repository.save(updated);
  await mailer.sendApproved(order.email, id);
}
```

`OrderRepository` and `Mailer` in this example are just illustrative I/O ports; they will be defined more thoroughly in later sections.

The function above has several design problems:

1. **Rules and environment are mixed:** to test an expired order, the test must control `Date.now()`, the repository, and the mailer.
2. **Two kinds of errors are mixed:** "order has expired" is an expected business outcome; "database is unresponsive" is an infrastructure failure.
3. **Unclear transaction boundaries:** if saving the order succeeds but sending the email fails, the state has changed while the notification was never sent.
4. **Risk of concurrent updates:** two requests read the order in `draft` status at the same time and both attempt to approve it.
5. **Hard to reuse the decision:** an import job, HTTP handler, or scheduled process all have to pull in I/O just to know whether an order can be approved.

Separating the core and the shell **does not automatically fix all of the problems above**, but it helps pinpoint transparently where each concern needs to be addressed.

## 2. What Are the Functional Core and Imperative Shell?

### 2.1. Functional Core: Computing Decisions

The **Functional Core** is a set of functions that take **explicit input data** and return **explicit output data**, without reading a clock, accessing the network, mutating shared state, or writing to a database.

For example:

```text
decideApproval(order, nowMs)
    → Approved(nextOrder, event)
    or Rejected(reason)
```

Given the same `order` and `nowMs`, the function returns a result with the same meaning. Thus we can substitute the call with its computed result when reasoning about the program, a form of **referential transparency**.

### 2.2. Imperative Shell: Connecting to the Outside World

The **Imperative Shell** accepts requests from the environment, reads current state, retrieves the time, calls the core, and then saves or publishes the result:

```text
HTTP/CLI/Scheduler
       ↓
Shell: read Order + Clock
       ↓
Functional Core: decideApproval(order, nowMs)
       ↓
Shell: persist state and events
       ↓
Shell: return result / coordinate notifications
```

Responsibility diagram:

```mermaid
flowchart TD
    Input["HTTP / CLI / Job"] --> Shell["Imperative Shell"]
    Repo["Repository: read data"] --> Shell
    Clock["Clock: get current time"] --> Shell
    Shell -->|"Order + nowMs"| Core["Functional Core: decideApproval"]
    Core -->|"Decision / Event data"| Shell
    Shell -->|"Commit / Outbox"| Store["Database"]
    Store --> Worker["Notification processor"]
    Worker --> Mail["Email / External API"]
    Shell --> Output["Return result to caller"]
```

**The core does not know whether the database is PostgreSQL or SQLite, which service sends emails, or whether the application is invoked from HTTP or CLI.** Conversely, the shell should not have to redefine approval conditions in multiple places.

### 2.3. Distinguishing the Two Responsibilities

| Question | Appropriate Place | Example |
| --- | --- | --- |
| Has a `draft` order expired? | Functional core | `nowMs >= expiresAtMs` |
| Which status can transition to `approved`? | Functional core | Only unexpired `draft` |
| Where is the current time obtained? | Imperative shell | `clock.nowMs()` |
| Where is the latest order state obtained? | Imperative shell | `repository.findById(id)` |
| Which business event should be created? | Functional core | Description of `OrderApproved` |
| When is the event durably recorded? | Imperative shell | Written in the same transaction updating the order |
| How is the email actually sent? | Imperative shell or I/O processor | Call mail adapter, retry when needed |

There does not have to be **strictly two directories** named `core` and `shell`. It is a **responsibility boundary**: effectful code calls pure code, while the core does not pull in infrastructure dependencies itself.

## 3. Step 1: Model Data Before Writing I/O

The core needs data types that describe state and outcomes. For the order approval example:

```ts
type OrderStatus = "draft" | "approved" | "cancelled";

type Order = Readonly<{
  id: string;
  email: string;
  status: OrderStatus;
  expiresAtMs: number;
  version: number;
}>;

type ApprovalRejection =
  | "already-approved"
  | "cancelled"
  | "expired";

type OrderApproved = Readonly<{
  kind: "OrderApproved";
  orderId: string;
  customerEmail: string;
  occurredAtMs: number;
}>;

type ApprovalDecision =
  | Readonly<{
      kind: "approved";
      nextOrder: Order;
      events: readonly OrderApproved[];
    }>
  | Readonly<{
      kind: "rejected";
      reason: ApprovalRejection;
    }>;
```

These types represent the valid possibilities:

- `Order` is an **input state snapshot**, including `version` for concurrency control during persistence.
- `ApprovalDecision` is a **sum type**: either approved with a new state and proposed events, or rejected with a reason.
- `OrderApproved` is a **data description of an event**, not yet a sent email or a record already existing in the database.

Using `Readonly` helps prevent accidental property assignment at TypeScript type-checking time; it **does not automatically make objects immutable at runtime**, especially with nested objects and shared references. Inside the core, we intentionally **create new values** instead of mutating input parameters.

### 3.1. Rejection Reasons Are Data, Not Necessarily Exceptions

If a user resends a request to approve an already cancelled order, the rejection is an expected business outcome. The core returns:

```text
{ kind: "rejected", reason: "cancelled" }
```

This differs from an unreachable repository or a failed save transaction. The system can translate the rejection reason into HTTP 409, a UI message, or a business error code **in the shell**, rather than forcing the core to know about HTTP status codes.

## 4. Step 2: Write Decisions as Pure Functions

The approval core only needs `order` and `nowMs`:

```ts
function decideApproval(
  order: Order,
  nowMs: number,
): ApprovalDecision {
  if (order.status === "approved") {
    return { kind: "rejected", reason: "already-approved" };
  }

  if (order.status === "cancelled") {
    return { kind: "rejected", reason: "cancelled" };
  }

  if (nowMs >= order.expiresAtMs) {
    return { kind: "rejected", reason: "expired" };
  }

  const nextOrder: Order = {
    ...order,
    status: "approved",
    version: order.version + 1,
  };

  const event: OrderApproved = {
    kind: "OrderApproved",
    orderId: order.id,
    customerEmail: order.email,
    occurredAtMs: nowMs,
  };

  return {
    kind: "approved",
    nextOrder,
    events: [event],
  };
}
```

**Preconditions for this example:** `order.version` is a non-negative safe integer; `nowMs` and `expiresAtMs` are finite timestamps in milliseconds; a `draft` order has valid data. The input layer or domain constructors must check these conditions. Otherwise, for example if `nowMs = NaN`, time comparisons do not behave as intended.

When calling `decideApproval`:

- There is no `await` because it reads no external data.
- There is no `Date.now()`: the current timestamp is an argument.
- There is no `repository.save(...)` or `mailer.send(...)`.
- There is no `order.status = ...` assignment: the new state is a **new object**.
- Instead of sending an email immediately, the function returns a **proposed event**.

Given identical valid inputs, the output is identical; the decision can be tested or analyzed without starting a server.

### 4.1. Illustrating an Input and Output

```ts
const draft: Order = {
  id: "ord-100",
  email: "an@example.test",
  status: "draft",
  expiresAtMs: 2_000,
  version: 3,
};

const accepted = decideApproval(draft, 1_500);

// accepted.kind === "approved"
// accepted.nextOrder.status === "approved"
// accepted.nextOrder.version === 4
// accepted.events[0].kind === "OrderApproved"

// draft.status is still "draft".
// draft.version is still 3.
```

There is an important point: **the core has not modified the database**. `accepted` is a **plan/decision value**, not proof that the save operation succeeded. The caller must execute the plan and handle the execution outcome.

## 5. Step 3: Inject I/O Ports into the Imperative Shell

The shell needs to know how to read an order, get the current time, and save a decision. We define small ports by **capability**, not by infrastructure library names:

```ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

type CommitResult = "saved" | "conflict";

type OrderRepository = Readonly<{
  findById: (id: string) => Promise<Order | null>;

  // Contract: update the Order and write all events
  // to the outbox within the same atomic transaction.
  // Succeeds only if current version = expectedVersion.
  saveWithOutbox: (
    expectedVersion: number,
    nextOrder: Order,
    events: readonly OrderApproved[],
  ) => Promise<CommitResult>;
}>;

type Dependencies = Readonly<{
  clock: Clock;
  repository: OrderRepository;
}>;
```

The `saveWithOutbox` signature states an **implementation requirement**, not proof that a particular adapter guarantees transactionality. The database adapter must actually perform a conditional update by `id` and `version`, insert into the outbox, commit atomically, and distinguish conflicts from I/O errors. That is the responsibility of the infrastructure layer.

### 5.1. The Shell Orchestrating the Use Case

```ts
type ApproveOutcome =
  | Readonly<{ kind: "approved"; orderId: string }>
  | Readonly<{ kind: "not-found" }>
  | Readonly<{ kind: "rejected"; reason: ApprovalRejection }>
  | Readonly<{ kind: "conflict" }>;

async function approveOrder(
  id: string,
  deps: Dependencies,
): Promise<ApproveOutcome> {
  const order = await deps.repository.findById(id);

  if (order === null) {
    return { kind: "not-found" };
  }

  // Capture a single timestamp for one decision pass.
  const nowMs = deps.clock.nowMs();
  const decision = decideApproval(order, nowMs);

  if (decision.kind === "rejected") {
    return decision;
  }

  const committed = await deps.repository.saveWithOutbox(
    order.version,
    decision.nextOrder,
    decision.events,
  );

  if (committed === "conflict") {
    return { kind: "conflict" };
  }

  return { kind: "approved", orderId: id };
}
```

This is an **impure function**: it calls the repository and the clock, so its outcome also depends on the environment. However, it does not mix rules like "which orders can be approved", "when does an order expire", or "which events must be created" with I/O code. Those rules already live in `decideApproval`.

An HTTP handler can call `approveOrder` and map the outcome to the appropriate HTTP status code; a CLI can display the same outcome differently. Both share the same core.

### 5.2. Why Should Clock Be Injected Instead of Called Directly?

If `approveOrder` called `Date.now()`, testing the exact boundary equal to the expiration time would require adjusting the environment or mocking a global API. With `Clock`:

```ts
const systemClock: Clock = {
  nowMs: () => Date.now(),
};

const fixedClock = (atMs: number): Clock => ({
  nowMs: () => atMs,
});
```

In production, use `systemClock`. In tests, use `fixedClock(2_000)` to deterministically observe the "expired" outcome. Note: **injecting Clock does not make `approveOrder` pure**; it only makes the dependency controllable and observable.

## 6. Step 4: Test the Core Without Standing Up Infrastructure

Pure functions can be tested with input data and output assertions, without needing a network, database, real clock, or email service.

```ts
import assert from "node:assert/strict";

const baseOrder: Order = {
  id: "ord-test",
  email: "test@example.test",
  status: "draft",
  expiresAtMs: 2_000,
  version: 7,
};

const approved = decideApproval(baseOrder, 1_999);

assert.equal(approved.kind, "approved");

if (approved.kind === "approved") {
  assert.equal(approved.nextOrder.status, "approved");
  assert.equal(approved.nextOrder.version, 8);
  assert.deepStrictEqual(approved.events, [{
    kind: "OrderApproved",
    orderId: "ord-test",
    customerEmail: "test@example.test",
    occurredAtMs: 1_999,
  }]);
}

assert.equal(baseOrder.status, "draft");
assert.equal(baseOrder.version, 7);

assert.deepStrictEqual(
  decideApproval(baseOrder, 2_000),
  { kind: "rejected", reason: "expired" },
);

assert.deepStrictEqual(
  decideApproval({ ...baseOrder, status: "cancelled" }, 1_000),
  { kind: "rejected", reason: "cancelled" },
);

assert.deepStrictEqual(
  decideApproval({ ...baseOrder, status: "approved" }, 1_000),
  { kind: "rejected", reason: "already-approved" },
);
```

These tests demonstrate:

- **Boundary checks**: 1 ms before expiration is still valid; at the exact expiration time it is rejected.
- **Immutability**: `baseOrder` is not mutated.
- **Decision branches**: each status leads to the expected outcome.
- **Events as data**: contents can be compared without sending real emails.

### 6.1. Property-Based Testing and Business Invariants

Beyond individual examples, general properties can be stated:

- If `order.status !== "draft"`, the outcome must not be `approved`.
- If `order.status === "draft"` and `nowMs >= expiresAtMs`, the outcome is `rejected("expired")`.
- If approved, `nextOrder.id === order.id` and `nextOrder.version === order.version + 1`.
- If approved, there is exactly one `OrderApproved` event with the matching order ID.
- Given identical inputs and no mutation, the function yields identical results.

These properties can be checked across many auto-generated cases; finite testing helps discover counterexamples but does not replace a proof for all inputs. Constraining valid data domains (version, timestamp) needs to be expressed in generators or constructors.

## 7. Step 5: Test the Shell with Fake Adapters

The shell still needs tests for **interactions with dependencies**: does it read once, skip saving when rejected, forward events properly, and handle conflicts? Instead of spinning up a real database for every unit test, we can create a small fake.

```ts
async function demoShellTest(): Promise<void> {
  let persisted: Order = { ...baseOrder };
  let savedEvents: OrderApproved[] = [];
  let clockReads = 0;
  let commits = 0;

  const clock: Clock = {
    nowMs: () => {
      clockReads += 1;
      return 1_500;
    },
  };

  const repository: OrderRepository = {
    findById: async (id) =>
      id === persisted.id ? persisted : null,

    saveWithOutbox: async (expectedVersion, next, events) => {
      commits += 1;

      if (persisted.version !== expectedVersion) {
        return "conflict";
      }

      // Simulate in-memory update and event persistence.
      persisted = next;
      savedEvents = [...savedEvents, ...events];
      return "saved";
    },
  };

  const outcome = await approveOrder("ord-test", {
    clock,
    repository,
  });

  assert.deepStrictEqual(outcome, {
    kind: "approved",
    orderId: "ord-test",
  });

  assert.equal(clockReads, 1);
  assert.equal(commits, 1);
  assert.equal(persisted.status, "approved");
  assert.equal(persisted.version, 8);
  assert.equal(savedEvents.length, 1);

  // Calling again after state changed:
  // core rejects, shell does not commit again.
  const repeated = await approveOrder("ord-test", {
    clock,
    repository,
  });

  assert.deepStrictEqual(repeated, {
    kind: "rejected",
    reason: "already-approved",
  });
  assert.equal(commits, 1);
}
```

This fake does not actually use transactions, isolation, or an outbox system. It only verifies **application orchestration**. The database adapter needs separate integration tests to prove atomicity and version control under concurrent access.

### 7.1. Testing the Conflict Branch

In a separate test, we can make a repository that always returns `"conflict"` on save and verify that `approveOrder` returns `{ kind: "conflict" }`, rather than reporting success. This is an **update contention error**, distinct from the `"expired"` business rejection reason.

We can add a test asserting that when an order is rejected, `saveWithOutbox` is not called. Call-counting fakes or fakes that throw if called unexpectedly are useful for this purpose.

## 8. Decisions Are Not Execution: Command, Event, and Result

A common source of confusion is seeing the core return an object named as an event or command and assuming the real-world work has already happened.

Let's distinguish them:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Decision / Result** | `{ kind: "rejected", reason: "expired" }` | Business conclusion derived from input data |
| **Proposed next state** | `{ ...order, status: "approved" }` | Desired state **if** persistence succeeds |
| **Command / Intent** | `{ kind: "SendApprovalEmail", to: ... }` | Request to perform an action in the future |
| **Domain event** | `{ kind: "OrderApproved", ... }` | Description of what was decided in the domain; must be successfully recorded before being treated as a committed event |
| **Side effect** | Send email, write DB, call network | Real operation that may fail or be repeated |
| **Execution outcome** | `"saved"`, `"conflict"`, timeout | What actually happened when the shell executed |

### 8.1. The Core Can Return an Action Plan

Another design option is for the core to return a **list of intents**:

```ts
type EffectIntent =
  | Readonly<{
      kind: "RecordApproval";
      orderId: string;
      expectedVersion: number;
    }>
  | Readonly<{
      kind: "NotifyCustomer";
      orderId: string;
      email: string;
    }>;

type Plan = Readonly<{
  nextOrder: Order;
  intents: readonly EffectIntent[];
}>;
```

These objects are **data**; they do not send emails or write to a database. The shell can *interpret* those intents per environment. As a result, tests can assert "what the core asked for" without executing them.

However, a plan containing two actions does not mean both will succeed. If executed sequentially without transactional or delivery guarantees, external state may end up partially applied. Therefore, the practical design in the earlier section chose **atomic state and outbox persistence**, leaving an I/O processor to send notifications afterward.

### 8.2. Events Must Distinguish Between "Proposed" and "Committed"

In `decideApproval`, `OrderApproved` is only a **proposed event** produced by the decision. Only after `saveWithOutbox` completes with `"saved"` is the event considered persisted. If the transaction conflicts or rolls back, notifications must not be dispatched as though the order were approved.

In another system design, names like `ProposedEvent` or `EventToPersist` can be used to clarify the contract. What matters is not a single "universally right" name, but **clearly distinguishing an event inside a computation from an effect that actually occurred**.

## 9. Preserving Correctness with Two I/O Actions

Separating the core makes code clearer, but external side effects have constraints that cannot be solved by pure functions alone.

### 9.1. The Problem of Saving to DB Then Sending Email

Suppose the shell does:

```ts
await repository.save(updatedOrder);
await mailer.sendApproved(updatedOrder.email, updatedOrder.id);
```

If the first statement succeeds and the second fails, the order is approved without an email. Reversing the order risks sending the email while the DB is not saved. A single `try/catch` block does not create an atomic transaction between a DB and an email service.

### 9.2. The Outbox Pattern as a Practical Approach

A common strategy:

1. The core returns the **next state and proposed events**.
2. Within **a single DB transaction**, the shell updates the Order conditioned on version and writes the event to an outbox table.
3. A background processor picks up committed events and sends emails or pushes messages to other systems.
4. Upon successful delivery, the processor marks the event as processed; on failure, it can retry according to policy.

```text
Transaction:
  UPDATE order WHERE id = ... AND version = expectedVersion
  INSERT outbox(orderApprovedEvent)
  COMMIT

After commit:
  Outbox consumer → Mail adapter → record processing result
```

This approach preserves **atomicity between DB state changes and recording the intent to send**. It **does not guarantee an email is sent strictly once**: for example, if the email is sent but the process crashes before marking the outbox entry done, the processor may send it again.

Therefore, you still need **idempotency** (repeated processing does not cause unwanted outcomes), unique event keys/identifiers, status tracking, retry/backoff, and handling for persistent failures depending on system requirements.

### 9.3. Update Contention and Optimistic Locking

Two requests might both read Order version `3`. Both compute version `4`, yet only one request may commit:

```text
Request A reads version=3 → decide → version=4
Request B reads version=3 → decide → version=4

A: UPDATE ... WHERE version=3 → success
B: UPDATE ... WHERE version=3 → no matching row → conflict
```

The `saveWithOutbox` contract requires conditional update and event persistence in the same transaction. On conflict, the shell returns an appropriate outcome or reloads the latest state and recomputes **under an explicit policy**. It must not blindly overwrite newer data.

Architectural takeaway: **the core decides correctly on the supplied data snapshot**, while the shell must ensure that snapshot is still valid at commit time or detect conflicts.

## 10. What Does the Functional Core Simplify and What Does It Not Solve?

### 10.1. Concrete Benefits

- **Fast testing:** test many logic branches using objects and assertions, without booting a DB.
- **Reproducibility:** explicit inputs allow replaying decisions with matching data.
- **Separation of business errors and I/O errors:** clear ownership for handling or translating error types.
- **Logic reuse:** the same decision function works across API, CLI, scheduler, and event-handling jobs.
- **Infrastructure replaceability:** storage mechanisms or mail adapters can be swapped without modifying approval rules.
- **Easier reasoning via function composition:** pure transformations can be composed with `map`, `flatMap`, `fold`, or other higher-order functions where appropriate.

### 10.2. Concerns That Still Require Dedicated Design

- **Data freshness:** a decision based on stale state may no longer be valid at commit time.
- **Atomicity:** multiple side effects do not automatically form one transaction.
- **Retries and idempotency:** failed or retried tasks must still produce sensible results.
- **Reliability of time/randomness sources:** dependency injection does not turn an inaccurate source into an accurate one.
- **Observability:** logs, metrics, and traces are needed in the shell; monitoring should not be sacrificed for the sake of pure functions.
- **Security:** access checks, request authentication, and data protection often belong at other boundaries; the core may receive authenticated identity context when business rules require permission checks.
- **Performance and resources:** immutable data, intermediate objects, and extra abstraction layers can carry overhead; optimization requires measurement.
- **Cross-service consistency:** no pure functional model automatically guarantees exactly-once email delivery or distributed transactions.

**Functional Core – Imperative Shell is a way to organize dependencies and responsibilities, not a guarantee of all operational properties.**

## 11. Connection to Pure Functions, Immutable Data, Functor, and Monad

This design pattern is directly tied to the foundational topics of a functional programming curriculum.

### 11.1. Pure Functions and Immutable Data

`decideApproval` uses only input data and returns a new decision without mutating the old Order. This makes the **input → output** relationship explicit, aiding testing, replay, and verification of business invariants.

Multiple small checks can be organized into a pipeline:

```ts
const isDraft = (order: Order): boolean =>
  order.status === "draft";

const hasNotExpired = (order: Order, nowMs: number): boolean =>
  nowMs < order.expiresAtMs;

const isEligible = (order: Order, nowMs: number): boolean =>
  isDraft(order) && hasNotExpired(order, nowMs);
```

These helpers are also pure. However, a simple `boolean` predicate cannot replace full rejection reasons; if the business needs precise feedback, the `ApprovalDecision` type remains more suitable.

### 11.2. Option/Result for Explicit Failure Paths

A repository may return `Order | null` when not found; the shell maps that to `{ kind: "not-found" }`. The core uses `ApprovalDecision` to distinguish `approved/rejected`. Another codebase might use:

```text
findOrder : Id → Promise<Option<Order>>
decide    : Order × Time → Result<ApprovalPlan, DomainError>
commit    : ApprovalPlan → Promise<Result<Committed, InfraError>>
```

These types clearly express that **missing values**, **business rejections**, and **infrastructure errors** are distinct possibilities. Avoid collapsing every failure into `null` or `Error("something went wrong")`, which prevents callers from handling them properly.

### 11.3. Functor, Applicative, and Monad Do Not Execute I/O by Themselves

`map` transforms a value inside a context; `flatMap` chains steps that depend on prior results; Applicative combines independent checks under a defined contract. These abstractions assist in **expressing computations**, but they do not separate the core and shell if callbacks still directly write to a DB or call the network.

For instance, a pipeline returning `Promise<Result<...>>` may look "functional" in form while still starting I/O immediately when creating a Promise. To defer execution, one can use factory functions or a `Task<A> = () => Promise<A>` model at the appropriate boundary.

Conversely, a completely pure core **does not have to** use Monads. If a clear `switch` function with an exhaustive output type is the best way to express business rules, that is still design according to functional core principles.

### 11.4. Eager vs. Lazy Is Another Design Dimension

The core can compute all data upfront (*eager*) or produce a plan/stream interpreted on demand (*lazy*). What determines the purity of the core is **observable behavior and dependence solely on inputs**, not when a consumer requests evaluation.

An object describing an email-sending command is **pure data** when constructed, while the command interpreter in the shell still performs the side effect. Conversely, deferring a `fetch` call in a thunk only delays when the side effect occurs; it does not turn I/O into a pure function.

## 12. Choosing Reasonable Boundaries in Real Projects

Several code layouts can work well, depending on scale:

| Scale and Characteristics | Suggested Organization | Notes |
| --- | --- | --- |
| Small business function, a few conditions | Pure function + I/O-calling handler | No need to create unused interfaces |
| API with multiple data sources | Core domain functions + application service + adapters | Keep dependencies pointing from shell to core, not vice versa |
| Workflow with many outcomes or errors | Typed Decision/Result + executor | Distinguish proposed state from committed state |
| Event-driven system needing reliability | Core produces events/intents + outbox/worker | Requires idempotency, retries, and monitoring |
| Multiple test/production environments | Small Clock/Repository/Notifier ports | Avoid creating a "God Dependencies" object with a hundred methods |

### 12.1. Step-by-Step Refactoring Process

If you have a function that mixes many concerns, you can follow a safe progression:

1. **List actual inputs:** DB data, time, configuration, version, feature flags, random values.
2. **List side effects:** DB writes, sending emails, creating files, HTTP calls, emitting events, logging.
3. **Extract the decision:** turn inputs into parameters of a pure function, creating a clear result type.
4. **Define execution responsibilities:** the shell fetches data, calls the core, saves results, and handles infrastructure errors.
5. **Set transaction boundaries:** which decisions must be committed atomically? Which actions must go through an outbox?
6. **Inject hard-to-control dependencies:** Clock, RNG, repository, gateway; keep interfaces small with concrete contracts.
7. **Write core tests first:** happy paths, error cases, boundary conditions, invariants, and domain rules.
8. **Write shell and adapter tests:** call counts, conflicts, rollbacks, retries, idempotency, I/O errors.
9. **Measure and adjust:** only optimize or add abstraction layers when justified by real requirements.

### 12.2. Signs of Misplaced Boundaries

- A function named `calculate...` makes HTTP calls or sends emails on its own.
- Business calculation tests must boot a database.
- The same expiration rule is duplicated across HTTP handlers, schedulers, and background jobs.
- A domain object needs to import an email SDK just to update its status.
- A pure function accepts `Dependencies` with `now()` or `random()` methods and invokes them; environmental inputs have not truly been passed as **values**.
- The core returns a `Promise` that immediately starts I/O instead of a decision value or task description.
- Seeing an "event" immediately triggers external dispatch without checking whether the transaction committed.
- The shell rewrites business `if` conditions instead of calling the existing decision function.

Not every item above is a severe bug, but they are signals to inspect the degree of separation of concerns.

## 13. Common Misconceptions

1. **"The functional core cannot contain `if` statements or loops."** False. Pure functions can use conditionals, recursion, and local loops; what matters is having no observable effects outside the return value.
2. **"The imperative shell is bad code that should be eliminated."** False. Applications still need I/O, time, randomness, storage, and user communication. The pattern puts them in the right place.
3. **"Injecting a repository makes a function pure."** False. A function calling `repository.findById` still observes external state; dependency injection only makes it easier to control.
4. **"Returning an event means the notification has been sent."** False. An event in the core's output is not yet committed; emails are only sent when the shell actually executes.
5. **"Immutability means concurrency control is unnecessary."** False. Two immutable copies of the same stale state can still produce conflicting decisions upon write.
6. **"Wrapping all I/O in `Result` eliminates side effects."** False. `Result` represents success/failure as data, while I/O still happens at runtime.
7. **"Using an outbox guarantees emails are sent strictly once."** False. An outbox generally prevents losing the intent to send after commit, yet recipients may receive duplicates; proper idempotency or deduplication is required.
8. **"All logic must sit inside a single pure function."** False. The core is a set of small composable transformations, provided inputs and outputs are well-defined.
9. **"Only code using Functor/Monad counts as functional design."** False. Pure functions and immutable data are the foundation; abstractions are used when they genuinely clarify the model.
10. **"Separating core and shell automatically makes the system faster."** Not necessarily. This is a tool for correctness and maintainability; runtime cost should be measured separately.

## 14. Practice Exercises

**Exercise 1 — Identify side effects.** In `approveOrderMixed` from section 1, mark the lines that read external data, read the clock, write to the DB, and send an email. Which lines are business rules that can be extracted into a pure function?

**Exercise 2 — Pure decision.** Write `decideApproval(order, nowMs)` so that only unexpired `draft` orders are approved. Explain how to test an order at `nowMs = expiresAtMs` without mocking `Date.now()`.

**Exercise 3 — Immutable state.** After the core approves an `Order` with `version = 4`, what should the new value's `version` be? Why not mutate `order.status` directly?

**Exercise 4 — Error branches.** Explain the difference between `{kind:"rejected", reason:"expired"}`, `{kind:"not-found"}`, `{kind:"conflict"}`, and an exception caused by a lost database connection. Which cases can be mapped to expected HTTP errors?

**Exercise 5 — Testing the shell.** Create a fake Clock returning `1_000` and a fake repository holding an order in `cancelled` status. Call `approveOrder`; assert that `saveWithOutbox` is **not called**. Why is this an orchestration test rather than a core test?

**Exercise 6 — Outbox and retries.** Suppose the DB commit succeeds, but the email-sending process terminates before marking the event as processed. If the processor resends the email, what design is needed to avoid unwanted duplicate side effects?

**Exercise 7 — Concurrency.** Two requests both read an Order at version `5` and both produce an approval decision. Describe how optimistic locking ensures only one update commits and the other request receives `conflict`.

**Exercise 8 — Categorizing work.** Place each operation below into either the core or the shell, with reasoning: calculating tax from a given value; reading config from the environment; parsing an already-provided JSON string; sending a notification; checking token expiration with a passed timestamp; getting a timestamp from Clock; deciding a business error code; mapping an error code to an HTTP status.

**Exercise 9 — Designing an action plan.** Define a data type for an `EffectIntent` requesting a notification. How do you ensure this object only **describes** the action rather than performing I/O itself?

### Suggested Answers

- **Exercise 1:** `findById`, `Date.now`, `save`, and `sendApproved` are environment interaction points; status/expiration conditions and the new state can be moved into the core.
- **Exercise 2:** Pass `nowMs` as milliseconds; expiration check uses `nowMs >= expiresAtMs`; no real clock is needed.
- **Exercise 3:** The new version is `5`; create `{ ...order, status:"approved", version:5 }` to avoid mutating the parameter.
- **Exercise 4:** `rejected` is a business rule rejection, `not-found` is missing data, `conflict` is update contention; a lost database connection is an infrastructure error. HTTP mapping depends on the API contract.
- **Exercise 5:** The core rejects cancelled orders; the shell must not commit when rejected. The test verifies **whether an adapter is called or not**, not merely the decision function's output.
- **Exercise 6:** Use a unique event identifier, a retry policy, and an idempotency/deduplication mechanism wherever controllable.
- **Exercise 7:** An update statement `WHERE version = 5` succeeds for the first request; the second request finds no matching old version and receives `conflict`.
- **Exercise 8:** Core: calculating tax, parsing JSON from a provided string (if errors are represented properly), checking expiration from a timestamp, deciding error codes. Shell: reading env, sending notifications, reading Clock, mapping errors to HTTP at the protocol boundary.
- **Exercise 9:** For example, `{kind:"NotifyCustomer", orderId, email}`; the object is just data. Actual sending requires a separate interpreter/adapter.

## Conclusion

**Functional Core – Imperative Shell separates the question "what should be done?" from the question "how, with which systems, and when should it be done?".** The core takes provided data, performs pure transformations, and returns decisions or action plans; the shell reads the environment, orchestrates I/O, and takes responsibility for execution. Consequently, business logic becomes easier to test, reuse, and reason about using functional programming principles.

Even so, transactions, concurrency, retries, idempotency, and I/O errors must still be solved at the execution boundary. Good design does not attempt to "erase" all side effects from an application, but instead **makes them explicit, well-placed, and governed by contracts**, while protecting the decision core from unnecessary dependencies.
