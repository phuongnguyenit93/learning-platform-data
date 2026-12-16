# Designing Use Cases as a Pipeline of Input Data, Decisions, and Outcomes

A use case is often described as a sequence of verbs: "receive request", "read data", "validate", "save", "return response". That narrative is helpful, yet when everything is put into one large function, **business decisions** easily get tangled with HTTP, databases, the system clock, and other side effects. Testing rules then becomes difficult, code depends on infrastructure, and the same decision may end up re-implemented in multiple places.

In **FUNCTIONAL_PROGRAMMING** thinking, one approach is to view a use case as a **pipeline of transformations with clear boundaries**:

**Input data → required facts → pure decision → request to perform effects → actual outcome**.

We do not pretend that an application can operate completely without side effects: receiving requests, reading a database, and persisting changes are real work. The goal is to **push decisions that can be computed purely into the core**, leaving the outer layer responsible for interacting with the world and translating execution outcomes into appropriate responses.

This lesson in the **Functional Design** chapter clarifies how to analyze a use case, how to design functions and data types, the difference between a "valid plan" and a "successful operation", and how to manage trade-offs involving immutability, state, errors, and concurrency.

## Learning Objectives

After this lesson, you will be able to:

1. Separate a use case into **inputs**, **facts**, **decisions**, **commands/intents**, **effects**, and **outcomes** without conflating the steps.
2. Identify which parts are pure functions and which are I/O ports; pass required data via arguments instead of reading hidden state inside the function body.
3. Model outcomes using discriminated unions, avoiding ambiguous `boolean` or `null` values.
4. Write an infrastructure-independent decision function in TypeScript, accompanied by boundary tests.
5. Organize an orchestration layer to read facts, invoke the decision function, and execute controlled write operations.
6. Explain why **a valid decision on a state snapshot** does not guarantee a successful write under concurrent requests.
7. Apply ideas of higher-order functions, `Result`, function composition, immutability, and side-effect separation without turning structure into over-abstraction.

## 1. Shifting Perspective: A Use Case Is More Than a Sequence of Commands

Consider the requirement: "A user reserves a number of seats for an event." An imperative description might look like:

```text
Receive request
  -> find event
  -> check seat count
  -> calculate price
  -> subtract remaining seats
  -> save reservation record
  -> return result
```

This description does not show **which rules are pure decisions** and **which steps actually cause effects**. Let's re-express it:

```text
Untrusted Request
       |
       v
Decode + format validation       (data -> Result)
       |
       v
Valid Input
       |
       v
Read EventSnapshot               (I/O)
       |
       v
decide(input, snapshot, policy)  (pure function)
       |
       +---- Rejected(reason) ---> Rejected Outcome
       |
       v
Plan(command)                    (data only)
       |
       v
commitAtomically(command)        (I/O, may fail/conflict)
       |
       v
Actual Outcome
       |
       v
Translate to HTTP/UI response    (present outcome)
```

This diagram distinguishes two necessary boundaries:

- **Decision / Plan:** "Given that these current facts hold, what should we do?" This can be a pure function producing consistent outputs for identical inputs.
- **Commit / Outcome:** "What did the system actually accomplish?" This depends on infrastructure, current state, and other operations that may be occurring concurrently.

A `Plan` must not be called "reservation succeeded" before the database confirms the write operation. Turning a data structure into a business guarantee prematurely is a serious design mistake.

The diagram describes a **new request**. For retried requests sharing the same idempotency key, the orchestrator also needs a branch checking **already-persisted records** before making a new decision on the current snapshot; the complete example in section 8 handles this branch.

## 2. Classifying Steps Before Writing Code

For each step in a use case, ask: "Given the same input data, can this step be computed **without asking the outside world**?"

| Step | Input / Output Data | Nature |
| --- | --- | --- |
| Parse quantity from request | `unknown → Result<Error, Quantity>` | Pure if not reading environment |
| Look up event | `eventId → Promise<EventSnapshot>` | I/O |
| Check sufficient seats | `(quantity, snapshot) → Decision` | Pure |
| Calculate total price | `(quantity, priceCents) → Result<Error, cents>` | Pure, must check overflow |
| Build reservation intent | `facts → ReservationCommand` | Pure |
| Reserve seats and save record | `command → Promise<SaveResult>` | I/O, requires atomicity |
| Map error code to message | `Outcome → ViewModel` | Pure if only creating data |
| Send email, write log, update UI | `data → effect` | Side effect |

**Inputs are not just the request.** A decision function also needs *facts* (system state) and *policy* (configuration rules). Hiding these dependencies inside the function—such as calling a repository or `Date.now()` directly—makes the computation hard to reproduce in tests.

Separating along **functional core, imperative shell** is often helpful:

- **Functional core:** pure functions, immutable data, business rules, outcome transformations.
- **Imperative shell:** reading/writing infrastructure, controlling effect ordering, transactions, retries, logging, notifications.

This is a way to organize responsibilities, not a mandate to purge every `if` statement or `for` loop from the core. A function may use **strictly local** mutation to compute efficiently while still maintaining observably pure behavior.

## 3. Design Contracts Before Designing Algorithms

Running example: **event seat reservation**. A user submits a request ID, an event ID, and a ticket quantity. The system holds an event snapshot containing remaining seats, ticket price, and data version.

### 3.1. External Input vs. Validated Input

HTTP, message queue, or CLI input is **untrusted** data, even if validated on the frontend:

```ts
type ReservationInput = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
}>;

type Policy = Readonly<{
  maxTicketsPerRequest: number;
}>;

type RequestProblem = 'INVALID_REQUEST' | 'TOO_MANY_TICKETS';

type Result<E, A> =
  | Readonly<{ tag: 'ok'; value: A }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, A>(value: A): Result<E, A> => ({
  tag: 'ok',
  value,
});

const err = <E, A>(error: E): Result<E, A> => ({
  tag: 'err',
  error,
});
```

A *decode* function establishes a clear data contract:

```ts
function decodeReservation(
  raw: unknown,
  policy: Policy,
): Result<RequestProblem, ReservationInput> {
  if (typeof raw !== 'object' || raw === null) {
    return err<RequestProblem, ReservationInput>('INVALID_REQUEST');
  }

  const data = raw as Record<string, unknown>;
  const { requestId, eventId, quantity } = data;

  if (
    typeof requestId !== 'string' ||
    requestId.trim().length === 0 ||
    typeof eventId !== 'string' ||
    eventId.trim().length === 0 ||
    typeof quantity !== 'number' ||
    !Number.isSafeInteger(quantity) ||
    quantity < 1
  ) {
    return err<RequestProblem, ReservationInput>('INVALID_REQUEST');
  }

  if (quantity > policy.maxTicketsPerRequest) {
    return err<RequestProblem, ReservationInput>('TOO_MANY_TICKETS');
  }

  return ok<RequestProblem, ReservationInput>({
    requestId,
    eventId,
    quantity,
  });
}
```

Precondition: `policy.maxTicketsPerRequest` has been validated at application startup as a **positive safe integer**. If configuration is invalid, that is a system configuration error; it should not implicitly be treated as a user error.

We use `unknown` instead of asserting the HTTP body definitely has type `ReservationInput`. A type cast `as ReservationInput` performs no runtime check and can let `quantity = NaN`, `quantity = 0`, or a numeric string slip through.

### 3.2. Current Facts from the System

```ts
type EventSnapshot = Readonly<{
  id: string;
  status: 'open' | 'closed';
  availableSeats: number;
  priceCents: number;
  version: number;
}>;
```

`EventSnapshot` is **data**, not a repository object holding a database connection. At the moment `decide` is called, every piece of information needed to apply the rules is in its arguments.

The `version` field is especially important. Two users can read the same snapshot and both be evaluated as "enough seats available". We will use the version at write time to **detect that facts have changed**.

### 3.3. A Decision Does Not Equal the Final Outcome

A decision function can return a **rejection** or an **action plan**:

```ts
type RejectCode =
  | RequestProblem
  | 'EVENT_NOT_FOUND'
  | 'EVENT_CLOSED'
  | 'NOT_ENOUGH_SEATS'
  | 'INVALID_SNAPSHOT'
  | 'AMOUNT_OVERFLOW';

type ReserveCommand = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
  totalCents: number;
  expectedVersion: number;
}>;

type Decision =
  | Readonly<{ tag: 'rejected'; code: RejectCode }>
  | Readonly<{ tag: 'planned'; command: ReserveCommand }>;
```

Model characteristics:

- `tag` is the discriminant label, allowing TypeScript to narrow types inside `if`/`switch`.
- The `rejected` branch carries a **specific reason**, not just `false`.
- The `planned` branch carries **proposed command data**, performing no side effects.
- `expectedVersion` captures the assumption about the facts used by the decision.

This model avoids vague APIs like `checkAndReserve(): boolean`: `false` could mean sold out, event closed, network error, or concurrency conflict. Those situations require different handling paths.

## 4. Writing the Pure Decision Core

Business rules for the example:

1. Reservations are only allowed for open events.
2. Requested seats must not exceed remaining seats.
3. Price must be a non-negative integer in **cents**, and total amount must stay within JavaScript's safe integer range.
4. If eligible, produce a command containing the event version used to make the decision.

```ts
function decideReservation(
  input: ReservationInput,
  event: EventSnapshot | null,
): Decision {
  if (event === null) {
    return { tag: 'rejected', code: 'EVENT_NOT_FOUND' };
  }

  if (
    event.id !== input.eventId ||
    !Number.isSafeInteger(event.version) ||
    event.version < 0 ||
    !Number.isSafeInteger(event.availableSeats) ||
    event.availableSeats < 0 ||
    !Number.isSafeInteger(event.priceCents) ||
    event.priceCents < 0
  ) {
    return { tag: 'rejected', code: 'INVALID_SNAPSHOT' };
  }

  if (event.status !== 'open') {
    return { tag: 'rejected', code: 'EVENT_CLOSED' };
  }

  if (event.availableSeats < input.quantity) {
    return { tag: 'rejected', code: 'NOT_ENOUGH_SEATS' };
  }

  const totalCents = event.priceCents * input.quantity;
  if (!Number.isSafeInteger(totalCents)) {
    return { tag: 'rejected', code: 'AMOUNT_OVERFLOW' };
  }

  return {
    tag: 'planned',
    command: {
      requestId: input.requestId,
      eventId: event.id,
      quantity: input.quantity,
      totalCents,
      expectedVersion: event.version,
    },
  };
}
```

This function does not call HTTP, databases, the clock, an ID generator, or a logger; it does not mutate arguments. For identical `input` and `event` by value, it yields the **same decision**. All rules can be tested in memory without creating a test database.

**Note on immutability:** TypeScript's `Readonly<T>` is primarily a type-checking constraint, **not a runtime object freeze**. Core purity also requires that callers do not mutate shared data while the function executes. For deeply nested data, enforce immutability contracts or use appropriate data structures.

### Each Branch Is a Verifiable Rule

| Input/Facts | Decision | Meaning |
| --- | --- | --- |
| Event does not exist | `rejected(EVENT_NOT_FOUND)` | Query succeeded but no event exists |
| Event is closed | `rejected(EVENT_CLOSED)` | Not accepting new reservations |
| Request 3 seats, 2 left | `rejected(NOT_ENOUGH_SEATS)` | Insufficient capacity |
| Invalid price or negative version | `rejected(INVALID_SNAPSHOT)` | Infrastructure data violated contract |
| Total exceeds safe integer | `rejected(AMOUNT_OVERFLOW)` | Refuse to bill using imprecise value |
| Request 2 seats, 5 left, price 125,000 cents | `planned(totalCents = 250000)` | Plan ready to persist |

`INVALID_SNAPSHOT` is an **internal data failure**, not a user error. That all branches here use `tag: 'rejected'` merely states **no command was planned**; the orchestrator or presentation layer must distinguish internal codes from business rejections so it does not mistakenly return a "fix your request" message when database facts are corrupted.

## 5. Testing Decisions with Fixed Data

This is a direct benefit of the "input data → decision" model. No email stubs, session setup, or running server are needed to test the sold-out rule.

```ts
const policy: Policy = { maxTicketsPerRequest: 6 };

const event: EventSnapshot = {
  id: 'event-ts',
  status: 'open',
  availableSeats: 5,
  priceCents: 125000,
  version: 7,
};

const raw = {
  requestId: 'req-001',
  eventId: 'event-ts',
  quantity: 2,
};

const decoded = decodeReservation(raw, policy);

if (decoded.tag === 'ok') {
  const decision = decideReservation(decoded.value, event);
  console.log(decision);
  // {
  //   tag: 'planned',
  //   command: {
  //     requestId: 'req-001',
  //     eventId: 'event-ts',
  //     quantity: 2,
  //     totalCents: 250000,
  //     expectedVersion: 7
  //   }
  // }
}
```

Edge cases are also expressed as data:

```ts
const validInput: ReservationInput = {
  requestId: 'req-002',
  eventId: 'event-ts',
  quantity: 3,
};

const soldOut = decideReservation(validInput, {
  ...event,
  availableSeats: 2,
});
// { tag: 'rejected', code: 'NOT_ENOUGH_SEATS' }

const closed = decideReservation(validInput, {
  ...event,
  status: 'closed',
});
// { tag: 'rejected', code: 'EVENT_CLOSED' }

const missing = decideReservation(validInput, null);
// { tag: 'rejected', code: 'EVENT_NOT_FOUND' }

const invalid = decodeReservation(
  { requestId: 'req-003', eventId: 'event-ts', quantity: 0 },
  policy,
);
// { tag: 'err', error: 'INVALID_REQUEST' }
```

A good test checks more than "returned the right code". It must also verify **command contents**: ticket count, total amount, request ID, and version, since that is the data infrastructure will use to mutate real state.

## 6. Decision Boundary vs. Execution Boundary

Suppose two customers simultaneously read an event with **2 seats** left, and each wants to reserve **2 seats**:

```text
Initial state: availableSeats = 2, version = 7

Customer A reads snapshot (2, version 7)
Customer B reads snapshot (2, version 7)

decide(A, snapshot) = planned
decide(B, snapshot) = planned
```

Both **pure decisions** are correct given the facts they received. Yet if infrastructure naively executes `availableSeats -= 2` twice, the system can cause **overselling**.

That is not a bug in the pure calculation; it is the gap between **facts observed at decision time** and **actual state at write time**. The solution lies in the write contract:

- Check that `expectedVersion` still matches the current data.
- Check that seats are still sufficient **within the write operation itself**.
- Update the seat count and insert the reservation record in an **atomic** transaction or an equivalent infrastructure guarantee.
- If the conditions no longer hold, return a **conflict**; the orchestrator can decide to re-read and recompute rather than falsely reporting success.

One way to visualize it:

```text
Plan A: reserve 2, expectedVersion=7
Plan B: reserve 2, expectedVersion=7

Commit A: check version 7 -> update to version 8 -> succeeded
Commit B: check version 7 -> currently 8 -> conflict
```

**Design conclusion:** a *pure decision* clarifies **why** the system wants to write; an *atomic commit* ensures **whether the write is consistent with the latest state**. Never use a pure decision as a substitute for transactions, constraints, or concurrency control.

## 7. Defining I/O Ports and Actual Outcomes

A **port** is an interface representing an infrastructure operation needed by the use case, without exposing SQL or HTTP client details. The reservation problem needs three operations: looking up a previously processed request (to guard against retries), loading a snapshot, and committing the reservation.

```ts
type InfraError = Readonly<{
  kind: 'unavailable' | 'timeout';
}>;

type ReservationRecord = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
  totalCents: number;
}>;

type CommitResult =
  | Readonly<{ tag: 'saved'; record: ReservationRecord }>
  | Readonly<{ tag: 'already-saved'; record: ReservationRecord }>
  | Readonly<{ tag: 'version-conflict' }>
  | Readonly<{ tag: 'idempotency-conflict' }>;

type ReservationStore = Readonly<{
  findByRequest: (
    requestId: string,
  ) => Promise<Result<InfraError, ReservationRecord | null>>;

  loadEvent: (
    eventId: string,
  ) => Promise<Result<InfraError, EventSnapshot | null>>;

  commitAtomically: (
    command: ReserveCommand,
  ) => Promise<Result<InfraError, CommitResult>>;
}>;
```

The `commitAtomically` contract must be specified concretely:

1. If the version and available seats are still valid, **create the reservation record, decrement seats, and increment the version in a single atomic unit**.
2. For a `requestId` that previously succeeded with **equivalent request contents**, return `already-saved` with the original record, without decrementing seats again.
3. If the same `requestId` is reused with **different contents**, return `idempotency-conflict`.
4. If the facts have changed relative to `expectedVersion`, return `version-conflict`; do not persist an invalid reservation.
5. For infrastructure errors, return `Result.err(InfraError)` or use a separate, explicitly documented exception contract.

Every change that **affects decisions** (open/closed status, price, available seats) must be reflected in the version or re-checked inside the write transaction. If a significant change does not bump `version` and the adapter does not check the corresponding condition, optimistic locking can let a decision based on stale facts slip through.

`findByRequest` returns `ok(null)` when **no successful request exists for that key**, not when the database loses connection. Another operation can interleave between `findByRequest` and `commitAtomically`, so **checking idempotency inside the write transaction** remains mandatory. When handling an existing key, the adapter must inspect the original record before applying the version check for a new request, so retries are not wrongly blocked simply because the current snapshot has changed.

In multi-user/multi-tenant systems, idempotency keys must be **scoped to the authenticated caller**; a client-supplied `requestId` is not proof of authorization. This minimal example omits the auth layer, yet a real adapter must enforce permissions and never return another user's record just because keys match.

The example does not implement SQL here because **atomicity** must be guaranteed by database transactions, conditional updates, locks, or equivalent storage mechanisms. Extracting a port does not automatically make writes safe; **the adapter must uphold the port's promise**.

### A Saved Record Differs from a Proposed Command

`ReserveCommand` is data about **what we want to do**; `ReservationRecord` is data about **what has been recorded**. Even though many fields look similar, avoid naming both `Reservation` and letting readers confuse a "plan" with "committed state".

## 8. Writing the Use-Case Orchestration Layer

The orchestrator reads data, calls pure functions, and executes commands. It **has side effects**, while keeping business decisions in the already-tested core.

Define a result type for the use case:

```ts
type Outcome =
  | Readonly<{ tag: 'rejected'; code: RejectCode }>
  | Readonly<{
      tag: 'reserved';
      record: ReservationRecord;
      replayed: boolean;
    }>
  | Readonly<{ tag: 'conflict' }>
  | Readonly<{ tag: 'idempotency-conflict' }>
  | Readonly<{ tag: 'unavailable' }>;
```

Orchestrator function:

```ts
async function reserveSeats(
  raw: unknown,
  policy: Policy,
  store: ReservationStore,
): Promise<Outcome> {
  // 1. Reject malformed requests before touching infrastructure.
  const decoded = decodeReservation(raw, policy);
  if (decoded.tag === 'err') {
    return { tag: 'rejected', code: decoded.error };
  }

  // 2. If the request previously completed, return the original result.
  const prior = await store.findByRequest(decoded.value.requestId);
  if (prior.tag === 'err') {
    return { tag: 'unavailable' };
  }
  if (prior.value !== null) {
    if (
      prior.value.eventId !== decoded.value.eventId ||
      prior.value.quantity !== decoded.value.quantity
    ) {
      return { tag: 'idempotency-conflict' };
    }
    return {
      tag: 'reserved',
      record: prior.value,
      replayed: true,
    };
  }

  // 3. Load facts; an I/O error is not "event not found".
  const loaded = await store.loadEvent(decoded.value.eventId);
  if (loaded.tag === 'err') {
    return { tag: 'unavailable' };
  }

  // 4. Use a pure function to make the decision.
  const decision = decideReservation(decoded.value, loaded.value);
  if (decision.tag === 'rejected') {
    return decision;
  }

  // 5. Execute the command only after obtaining a plan.
  const committed = await store.commitAtomically(decision.command);
  if (committed.tag === 'err') {
    return { tag: 'unavailable' };
  }

  switch (committed.value.tag) {
    case 'saved':
      return {
        tag: 'reserved',
        record: committed.value.record,
        replayed: false,
      };
    case 'already-saved':
      return {
        tag: 'reserved',
        record: committed.value.record,
        replayed: true,
      };
    case 'version-conflict':
      return { tag: 'conflict' };
    case 'idempotency-conflict':
      return { tag: 'idempotency-conflict' };
  }
}
```

Key points in the code:

- **Invalid input** causes no database lookup because it is rejected in step 1.
- **Retried requests already saved successfully** return the original record before checking current seats; otherwise, an event that sold out after the first write could wrongly reject the retry itself.
- **Event not found** is `ok(null)` after a successful read; a **read error** is `err(InfraError)`. The two cases are not conflated.
- **Rejected decisions** do not invoke write operations.
- **Planned decisions** take effect only when `commitAtomically` actually succeeds.
- **Version conflicts** are not disguised as sold out or "reserved", because the snapshot just read may have been stale.
- **Resending the same request** can return a saved result with `replayed: true`, relying on the adapter's idempotency guarantee.

This function assumes the adapter **normalizes expected infrastructure errors** into `Result.err`. In JavaScript/TypeScript, Promises can still reject or functions can still throw programming errors. A `Promise<Result<...>>` signature **does not prevent runtime exceptions by itself**. The HTTP/process layer needs unexpected-exception handling and incident logging; never write `catch { return { tag: 'rejected', code: 'EVENT_NOT_FOUND' } }` to swallow all errors.

## 9. Domain Outcomes Differ from Protocol Responses

`Outcome` is use-case data. It **does not need to know HTTP**. A REST adapter can translate it into a status code and body:

```ts
type HttpView = Readonly<{
  status: number;
  body: Readonly<Record<string, unknown>>;
}>;

function toHttpView(outcome: Outcome): HttpView {
  switch (outcome.tag) {
    case 'reserved':
      return {
        status: 201,
        body: {
          requestId: outcome.record.requestId,
          eventId: outcome.record.eventId,
          totalCents: outcome.record.totalCents,
          replayed: outcome.replayed,
        },
      };
    case 'rejected':
      return {
        status:
          outcome.code === 'EVENT_NOT_FOUND' ? 404
          : outcome.code === 'EVENT_CLOSED' ||
            outcome.code === 'NOT_ENOUGH_SEATS' ? 409
          : outcome.code === 'INVALID_SNAPSHOT' ||
            outcome.code === 'AMOUNT_OVERFLOW' ? 503
          : 400,
        body: { error: outcome.code },
      };
    case 'conflict':
    case 'idempotency-conflict':
      return {
        status: 409,
        body: { error: outcome.tag },
      };
    case 'unavailable':
      return {
        status: 503,
        body: { error: 'SERVICE_UNAVAILABLE' },
      };
  }
}
```

Status `201` is only an **illustrative convention**; if a retried request is recognized as already saved, the endpoint may choose `200` according to its idempotency contract. In practice, you must also consider security, avoiding leaking resource existence, error standardization, and user-facing messages. **The presentation layer is where protocol policy changes**, not where seat counts are recalculated.

With the same `Outcome`, a CLI application can print a message, a worker can emit an event, and a REST API can send JSON. The business decision remains a single function.

## 10. Explicit Data Flow Prevents Hidden Side Effects

Compare two ways of writing this:

### An Approach Prone to Hidden Dependencies

```ts
// Anti-pattern illustration — do not use as implementation.
async function reserveBad(request: ReservationInput) {
  const event = await globalDatabase.findEvent(request.eventId);
  if (!event) return false;
  if (event.availableSeats < request.quantity) return false;

  event.availableSeats -= request.quantity;
  await globalDatabase.save(event);
  globalLogger.info('Reserved!');
  return true;
}
```

The problems go beyond a missing return type:

- Repository and logger are **hidden dependencies**.
- `false` does not indicate why the request was rejected.
- `event.availableSeats -= ...` mutates an object that may be shared.
- Reading then writing as two separate operations does not guard against concurrency.
- Logging "Reserved!" does not prove a complete reservation record was atomically created.
- Testing rules forces standing up fakes for the entire infrastructure.

### An Approach That Exposes Every Responsibility

```text
raw request
  |
  v
decodeReservation(raw, policy)                -> Result
  |
  v
store.loadEvent(eventId)                      -> Result<InfraError, Snapshot?>
  |
  v
decideReservation(input, snapshot)            -> Decision
  |
  v
store.commitAtomically(command)               -> CommitResult
  |
  v
toHttpView(outcome)                           -> HttpView
```

What matters is not whether a program literally has "one function per step". What matters is that **each step has a clear contract**: what data it accepts, what data it outputs, whether it is allowed to cause side effects, and what happens on failure.

## 11. Time, Random Numbers, and IDs Must Also Cross the Boundary

A common anti-pattern:

```ts
function decideDiscount(totalCents: number): number {
  return Date.now() % 2 === 0 ? totalCents * 0.9 : totalCents;
}
```

This is not a pure function: even when `totalCents` does not change, the result depends on when the executing machine invokes the function. If a policy truly depends on time, **read the time at the boundary** and pass it in as a fact:

```ts
type DiscountPolicy = Readonly<{
  validUntilEpochMs: number;
  discountPercent: number;
}>;

function discountApplicable(
  nowEpochMs: number,
  policy: DiscountPolicy,
): boolean {
  return nowEpochMs <= policy.validUntilEpochMs;
}
```

`discountApplicable` is pure when its arguments are valid. The caller is responsible for obtaining `nowEpochMs` from the chosen clock. Test results are deterministic because time is supplied as data.

Similarly:

- New IDs can be generated by a `generateId()` port outside the decision function and passed into `input`.
- Random numbers can come from an adapter-injected randomness source or an explicitly passed stateful generator.
- Environment-specific configuration should be passed as `Policy` data.
- Reading user settings, balances, and access permissions requires snapshots with clear freshness contracts.

**Passing an I/O function as a callback does not make a function pure.** If the core calls `getCurrentTime()` or `loadConfig()` internally, the core still produces effects or depends on hidden state. To achieve pure decisions, pass **already-read fact values**, not tools for secretly reading them inside the decision.

## 12. Composing Transformations Without Turning Everything into `map`

Functional design leverages **small functions** and **composition**. However, you should not force every business flow into a single chain of `map` calls.

In our example, there are three kinds of operations:

1. **Pure value transformations:** `Input → ValidInput`, `(Input, Snapshot) → Decision`, `Outcome → HttpView`.
2. **Short-circuiting on error:** `Result<E, A>` with `flatMap` lets subsequent steps run only when prior steps succeed.
3. **Infrastructure reads/writes:** asynchronous tasks requiring orchestration and error handling at the boundary.

To see the difference, consider a pricing function:

```ts
type Line = Readonly<{ unitCents: number; quantity: number }>;

function lineTotal(line: Line): number {
  return line.unitCents * line.quantity;
}

function orderTotal(lines: readonly Line[]): number {
  return lines
    .map(lineTotal)
    .reduce((sum, value) => sum + value, 0);
}
```

`map` expresses transforming each line into a subtotal; `reduce` sums them. Yet this approach **does not check** numeric overflow or input validity; in real financial problems, one must ensure `unitCents` and `quantity` are valid safe integers and the sum stays within computational bounds. In particular, `number` arithmetic has precision/range limits; large-scale monetary calculations may require `bigint` or a dedicated money type.

For computations that can fail per line, you can use `Result` and a short-circuiting fold:

```ts
type AmountError = 'INVALID_LINE' | 'AMOUNT_OVERFLOW';

function validatedLineTotal(line: Line): Result<AmountError, number> {
  if (
    !Number.isSafeInteger(line.unitCents) ||
    line.unitCents < 0 ||
    !Number.isSafeInteger(line.quantity) ||
    line.quantity < 0
  ) {
    return err<AmountError, number>('INVALID_LINE');
  }

  const amount = line.unitCents * line.quantity;
  return Number.isSafeInteger(amount)
    ? ok<AmountError, number>(amount)
    : err<AmountError, number>('AMOUNT_OVERFLOW');
}

function validatedOrderTotal(
  lines: readonly Line[],
): Result<AmountError, number> {
  let total = 0;

  for (const line of lines) {
    const computed = validatedLineTotal(line);
    if (computed.tag === 'err') return computed;

    total += computed.value;
    if (!Number.isSafeInteger(total)) {
      return err<AmountError, number>('AMOUNT_OVERFLOW');
    }
  }

  return ok<AmountError, number>(total);
}
```

This local `for...of` loop is **clear and observably pure**, despite using a mutable accumulator `let`. It allows exiting immediately on error without allocating intermediate arrays. The goal of functional style is not replacing every loop with `reduce`, but **controlling dependencies, data, and side effects to make reasoning easier**.

### Relation to Functor, Applicative, and Monad

| Tool | When Useful for a Use Case? | What Not to Expect? |
| --- | --- | --- |
| `map` / Functor | Transforming a success value or data elements to another form | Does not safely execute I/O or guarantee callback purity |
| `flatMap` / Monad | Chaining steps **dependent on prior results**, potentially fail-fast | Does not automatically manage transactions, retries, or concurrency |
| Applicative | Combining multiple **pre-determined** checks/reads, sometimes accumulating errors | Does not automatically guarantee parallel execution |
| `fold`/`reduce` | Accumulating data into a result following rules; using an identity for empty lists when appropriate | Does not turn a lawless combination operation into a Monoid |

These concepts assist in **expressing data flow**; they do not replace the decision to draw boundaries between business rules and effects.

## 13. Two-Tier Testing: Decision Core and Orchestrator

### 13.1. Testing the Core with a Data Table

A test matrix should cover both typical cases and edge cases:

| Case | Function Under Test | Expected Result |
| --- | --- | --- |
| Request missing `eventId` | `decodeReservation` | `err(INVALID_REQUEST)` |
| `quantity = 0` or `NaN` | `decodeReservation` | `err(INVALID_REQUEST)` |
| `quantity` exceeds policy limit | `decodeReservation` | `err(TOO_MANY_TICKETS)` |
| Snapshot does not exist | `decideReservation` | `rejected(EVENT_NOT_FOUND)` |
| Event closed | `decideReservation` | `rejected(EVENT_CLOSED)` |
| Remaining seats insufficient | `decideReservation` | `rejected(NOT_ENOUGH_SEATS)` |
| Invalid price or overflow | `decideReservation` | `rejected(INVALID_SNAPSHOT/AMOUNT_OVERFLOW)` |
| Valid facts, enough seats | `decideReservation` | Command with exact seats, total, and version |

Simple automated checks:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const decision = decideReservation(
  { requestId: 'r-1', eventId: 'event-ts', quantity: 2 },
  event,
);

assert(decision.tag === 'planned', 'Expected a plan');

if (decision.tag === 'planned') {
  assert(decision.command.totalCents === 250000, 'Wrong total');
  assert(decision.command.expectedVersion === 7, 'Wrong version');
}
```

Because this is a pure function, tests do not depend on a database, execution time, or network. Property-based testing can be added: if `availableSeats` is increased while other facts stay constant, a request with sufficient seats should not become insufficient; if `quantity` increases past available seats, a valid plan cannot be returned.

### 13.2. Testing the Orchestrator with Fake Ports

The orchestrator performs I/O, so fakes are needed to verify **which operations are called and which are not**:

```ts
let priorCalls = 0;
let loadCalls = 0;
let commitCalls = 0;

const fakeStore: ReservationStore = {
  findByRequest: async () => {
    priorCalls += 1;
    return ok<InfraError, ReservationRecord | null>(null);
  },
  loadEvent: async () => {
    loadCalls += 1;
    return ok<InfraError, EventSnapshot | null>(event);
  },
  commitAtomically: async (command) => {
    commitCalls += 1;
    return ok<InfraError, CommitResult>({
      tag: 'saved',
      record: {
        requestId: command.requestId,
        eventId: command.eventId,
        quantity: command.quantity,
        totalCents: command.totalCents,
      },
    });
  },
};

const invalidOutcome = await reserveSeats(
  { requestId: '', eventId: 'event-ts', quantity: 2 },
  policy,
  fakeStore,
);

assert(invalidOutcome.tag === 'rejected', 'Must reject invalid input');
assert(priorCalls === 0, 'Invalid input must not query prior requests');
assert(loadCalls === 0, 'Invalid input must not read database');
assert(commitCalls === 0, 'Invalid input must not write database');

const successfulOutcome = await reserveSeats(
  { requestId: 'r-2', eventId: 'event-ts', quantity: 2 },
  policy,
  fakeStore,
);

assert(successfulOutcome.tag === 'reserved', 'Must save reservation');
assert(priorCalls === 1, 'Must check idempotency once');
assert(loadCalls === 1, 'Must load once');
assert(commitCalls === 1, 'Must commit once');
```

Fake ports verify the **orchestration flow**; they **do not prove** that the real database adapter ensures atomicity, version checks, or idempotency. Those require **integration tests** against real infrastructure, especially testing concurrent requests to verify no overselling occurs.

### 13.3. Avoid Testing "Logged a Message" Instead of Outcomes

A log line reading "reservation succeeded" is not proof that a transaction completed. Tests should assert on **returned data**, **committed records**, and **system invariants**, not merely on log strings.

## 14. Trade-offs of Organizing Use Cases in a Functional Style

Not every application needs a multi-layered architecture. Separating boundaries is valuable when **decision rules are complex or many effects must be controlled**, though it also carries costs.

| Benefit | Cost / Condition |
| --- | --- |
| Pure rules are easy to test with data | Must model explicit input, snapshot, and outcome types |
| Reduced direct coupling to frameworks/databases | Must design and maintain ports, adapters, and contracts |
| Errors and rejections have explicit codes | More `Result`/`Decision`/`Outcome` branches to handle exhaustively |
| Decisions can be reused across API, CLI, worker | Must avoid leaking protocol or infrastructure data into the domain |
| Decisions can be replayed with the same snapshot | Does not replace concurrency control on real data writes |
| Easy to verify laws with property-based testing | Requires valid test data and awareness of preconditions |
| Side effects are concentrated in adapters | May introduce extra mapping layers or boilerplate |

Some practical notes:

- **Performance:** allocating immutable objects or wrapper layers can add overhead, though it is rarely the primary bottleneck when most time is spent in I/O. Measure before optimizing.
- **Large datasets:** you do not have to copy an entire dataset to make pure decisions; you can operate on an appropriate snapshot or use structurally shared immutable data structures.
- **Error modeling:** avoid turning every failure into `null`. Distinguish bad requests, missing entities, conflicts, database errors, and runtime exceptions.
- **Consistency:** no "functional" architecture replaces database transactions, locks, uniqueness constraints, or idempotency mechanisms.
- **Maintainability:** use types expressive enough for the domain; there is no need to stack `ReaderT`, `StateT`, and multiple Monad transformers for a simple two-operation use case.
- **Purity:** simply renaming a repository to a "port" does not make code pure. The decision must use **already-fetched fact values** rather than calling I/O through a hidden function.

## 15. Common Design Mistakes

**"Having `Decision.planned` means it succeeded."** False. A plan only indicates an intent matching a snapshot. Writing can fail or conflict; the final outcome is confirmed only after commit.

**"Pure functions eliminate race conditions."** False. A decision function can be completely pure, yet two equally stale snapshots still lead to write contention. Infrastructure must check the latest state.

**"Immutability means loops are forbidden."** False. A loop with local mutation that never escapes outside can still expose an observably pure API.

**"Using `Readonly` freezes data."** False. TypeScript does not apply `Object.freeze` at runtime nor automatically guard all nested references.

**"Returning `boolean` is better because it's simpler."** Suitable only when there are genuinely two outcomes handled identically. With multiple rejection reasons and conflicts, discriminated unions make the contract clearer.

**"Every not-found result is an infrastructure error."** False. `ok(null)` from a successful query differs from `err(unavailable)`; the application must decide the business meaning of absence.

**"Just passing a repository into the core separates side effects."** If the core invokes the repository itself, it remains impure. The boundary must lie between **facts already read** and **decisions made from facts**.

**"More layers always mean better design."** Layer count is not the goal. A small use case may only need pure functions and a short orchestrator; add abstractions when they clearly reduce coupling, duplication, or risk.

## 16. Self-Practice Exercises

### Exercise 1 — Classify Steps

Given the "redeem discount code" use case: receive code, load promotion details, check expiration date, compute discount, record code redemption, return response. Classify which steps are **pure** once all facts are available, and which require I/O.

**Suggested Answer:** parsing the code, checking expiration when **the current time is passed in**, computing the discount, and creating the plan can all be pure. Reading the promotion and recording redemption are I/O. Remaining redemption counts must be checked atomically at write time, not only on the snapshot.

### Exercise 2 — Why Separate Plan and Outcome?

Two customers book the last seat of an event simultaneously, both read `availableSeats = 1`, and both are accepted by `decideReservation`. Can "reservation succeeded" be returned to both right then?

**Answer:** no. Both only have valid plans relative to a stale snapshot. The adapter must perform an atomic check; only the request whose commit succeeds may return `reserved`.

### Exercise 3 — Spot Hidden Dependencies

```ts
function decideDeliveryFee(order: Order): number {
  const rules = globalConfig.deliveryRules;
  const today = new Date();
  return rules.isHoliday(today) ? 5000 : 2000;
}
```

Rewrite the signature so the decision can be tested with fixed data.

**Suggested Answer:** accept `rules` and a normalized `now`/**date code** as facts; e.g. `decideDeliveryFee(order, rules, date): number`. Retrieving configuration and reading the clock belong in the shell, not inside the decision body.

### Exercise 4 — Testing Invalid Input

If a request has `quantity = 0`, should `reserveSeats` call `store.loadEvent`? Why or why not?

**Answer:** no. `decodeReservation` rejects the request before touching infrastructure. A fake-port test can count calls and assert neither `loadEvent` nor `commitAtomically` is invoked.

### Exercise 5 — Distinguish Sold Out from Conflict

Suppose `decideReservation` reads a snapshot with 3 seats left and allows a request for 2 seats, yet `commitAtomically` returns `version-conflict`. Why can't this always be converted into `NOT_ENOUGH_SEATS`?

**Answer:** the version may have changed because the event price was updated, the event was closed/opened, or another request reserved seats; a conflict only states **the snapshot is stale**, not that current seats are insufficient. You must re-read if you want to determine the new reason and re-decide according to policy.

### Exercise 6 — Choosing a Result Type

A call may return: "reservation succeeded", "not enough seats", "version conflict", "service unavailable". Why is `Promise<boolean>` insufficient? Propose a discriminated union type.

**Suggested Answer:** use `Outcome` with tags such as `reserved`, `rejected`, `conflict`, `unavailable`; branches can carry error codes or records. Different cases require different UI, HTTP statuses, and retries, so they need distinct representations.

### Exercise 7 — Idempotency

A customer resends `requestId = 'req-001'` because they never received the first response. If the first transaction already created a reservation, should the system deduct seats again?

**Answer:** no. The storage adapter must use `requestId` as an idempotency key (within the contracted scope and retention window), verify equivalent request contents, and return the saved record; if the same key carries different data, it must report a conflict. This must be enforced at a concurrency-safe layer, not just in single-process memory.

### Exercise 8 — Core Unit Tests vs. Integration Tests

Is a unit test of `decideReservation` enough to prove the system will not oversell seats when 100 requests arrive concurrently?

**Answer:** no. Unit tests prove pure rules for given facts; atomicity, consistency, optimistic locking, and idempotency must be verified with integration tests or concurrency tests appropriate for the real adapter.

## 17. Checklist for Data-Flow Use-Case Design

When preparing to implement a new use case, follow this sequence:

1. **Write the business goal statement.** Who requests what, what is the success condition, and what is forbidden?
2. **Sketch input data and validation.** Which data comes from the outside world and is untrusted?
3. **List the facts to be read.** Which snapshots, policies, and timestamps does the decision need; how stale can those facts be?
4. **Extract the decision function.** Given the facts, the function must return a concrete result and **never call I/O itself**.
5. **Model rejections and plans with explicit types.** Do not replace all branches with `false`/`null`.
6. **Describe effects as contracted commands.** Does the write command require version checks, atomicity, uniqueness, or idempotency?
7. **Distinguish plan from outcome.** Notify the user of success only once the effect is confirmed.
8. **Define the orchestration layer.** Who loads facts, invokes the decision, calls adapters, handles runtime errors, and translates outcomes to HTTP/UI?
9. **Test along the boundaries.** Unit-test the core with data tables; use fake ports for orchestration; integration-test transactions and race conditions.
10. **Evaluate practical complexity.** Do the number of types, layers, data copies, and overhead justify themselves given the complexity of rules and infrastructure?

Designing use cases as **input data → decisions → outcomes** makes clear where business reasoning lives and where real-world interaction happens. When facts are passed explicitly, decisions are computed with pure functions, and side effects sit at contracted boundaries, programs become easier to test, easier to adapt to new infrastructure, and easier to debug. Still, functional style **does not remove the responsibility** for handling errors, race conditions, transactions, or security; it helps place those responsibilities **where they can be controlled and verified**.
