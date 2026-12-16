# Representing State Transitions as Functions Taking Old State and Returning New State

An application always has data that changes over time: the number of items in a shopping cart, the current step of a form, an order status, a task list, or a user session. In the imperative programming style, we often mutate a variable or object directly and expect other parts of the program to track that change. This approach can be concise, but when multiple steps modify the data together, determining **when the state changed, by which action, and whether any rule was violated** becomes difficult.

Functional programming offers a different model: **the new state is computed from the old state and an explicit input**. Instead of mutating an existing object, we write a *state transition function* that returns a new value. If the function is pure and inputs are kept immutable, we can test, replay sequences of actions, reason step by step, and separate business logic from external read/write operations.

This lesson belongs to the **State and Side Effects** chapter in the **FUNCTIONAL_PROGRAMMING** module. The content connects *pure functions*, immutability, higher-order functions, *fold*, and the State Monad concept to a practical problem. The goal is not to claim that every variable must be immutable everywhere, but to know how to **draw a clear boundary between state transitions and side effects**.

## 1. The Core Model: Old State → Function → New State

Let `S` denote the state type and `A` denote the action or event type. A state transition function has the form:

\[
\operatorname{transition}: S \times A \rightarrow S.
\]

Given the same `state` and `action`, a pure state transition function produces the same **meaningful data result**, without relying on the clock, global variables, network, or hidden state.

~~~text
       Old state (S) ----------------\
                                      \
                                       v
                                transition(S, A) ----> New state (S)
                                       ^
                                      /
       Action (A) -------------------/

Do not mutate the old S; the new S describes the result of one step.
~~~

Example of a counter:

~~~ts
type CounterState = Readonly<{
  count: number;
}>;

type CounterAction =
  | Readonly<{ type: "increment" }>
  | Readonly<{ type: "decrement" }>
  | Readonly<{ type: "reset" }>;

function nextCounter(
  state: CounterState,
  action: CounterAction
): CounterState {
  switch (action.type) {
    case "increment":
      return { count: state.count + 1 };
    case "decrement":
      return { count: state.count - 1 };
    case "reset":
      return { count: 0 };
  }
}

const before: CounterState = { count: 3 };
const after = nextCounter(before, { type: "increment" });

console.log(before.count); // 3
console.log(after.count);  // 4
~~~

`before` is not mutated. `after` is a different state value expressing one step forward in the program. Both state and action are passed **via parameters**, making all dependencies of the computation easy to observe.

This example only illustrates a simple transition; when the counter must obey numeric domain bounds or disallow decrementing below `0`, those rules must be put into the transition function, and errors or action-blocking decisions must be represented explicitly.

### A Function Taking Old State and Returning New State

Not every transition needs an action parameter. A single transition can be written as:

\[
f:S\rightarrow S.
\]

~~~ts
const increment = (state: CounterState): CounterState => ({
  count: state.count + 1
});

const reset = (_state: CounterState): CounterState => ({
  count: 0
});
~~~

We can view `nextCounter(state, action)` as a way of **selecting an `S -> S` operation based on the action**. The `S × A -> S` form is convenient when a program has many event types and needs to consolidate handling rules into a single *reducer*.

## 2. Distinguishing "Data Change" from "Side Effect"

Two concepts are easily conflated:

- **Modeled state transformation:** computing a new data structure that represents the system after an action.
- **Side effect:** changing or interacting with something outside the function call, such as mutating a shared variable, writing to a database, emitting notifications, sending emails, calling an API, writing a file, or reading the clock.

A pure function can **describe data changing over time** without creating side effects itself. For example:

~~~ts
const a = { count: 4 };
const b = increment(a);

// The change is described in b, not executed
// by mutating a or writing data externally.
console.log(a.count); // 4
console.log(b.count); // 5
~~~

Conversely, an imperative approach mutates the object directly:

~~~ts
function incrementInPlace(state: { count: number }): void {
  state.count += 1;
}

const shared = { count: 4 };
incrementInPlace(shared);
console.log(shared.count); // 5: the old object itself was mutated.
~~~

When multiple components reference `shared`, in-place mutation can make the results of other functions depend on **execution order and hidden mutations**.

Not all mutation is forbidden: using a **local variable or buffer owned by the function** can be a reasonable optimization. What needs to be controlled is **whether mutation leaks outside the function boundary and alters the caller's data**.

## 3. Using State and Action Types to Clarify Business Logic

A more realistic example is a shopping cart: the user can set the quantity for each product SKU or clear the entire cart. Each action produces a new cart, while the old cart remains usable for inspection or comparison.

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CartState = Readonly<{
  lines: readonly CartLine[];
}>;

type CartAction =
  | Readonly<{
      type: "setQuantity";
      sku: string;
      quantity: number;
    }>
  | Readonly<{ type: "clear" }>;

const emptyCart: CartState = { lines: [] };
~~~

We define the **business invariants**:

1. Each `sku` is non-empty and normalized with `trim`.
2. A `sku` appears at most once in `lines`.
3. `quantity` stored in the state is always a safe integer in the range `1` to `999`.
4. The `setQuantity` action with quantity `0` means removing that line item.
5. `clear` removes all line items; do not keep `quantity: 0` entries inside the cart.

These invariants belong to a **specific business domain**, not mandatory rules for every shopping cart system.

### When an Action Is Invalid, Return a Typed Result

The `S × A -> S` signature suffices if every action is valid. However, UI or API data may contain an empty `sku`, negative numbers, decimals, or out-of-range quantities. In that case, we can use:

\[
\operatorname{transition}:S\times A
\rightarrow \operatorname{Result}(S,E).
\]

With `Result`, success returns the new state, and failure returns a meaningful error. The caller keeps the old state unchanged when the computation fails.

~~~ts
type CartError = Readonly<{
  code: "INVALID_SKU" | "INVALID_QUANTITY";
  message: string;
}>;

type TransitionResult<S> =
  | Readonly<{ ok: true; state: S }>
  | Readonly<{ ok: false; error: CartError }>;

const accepted = <S>(state: S): TransitionResult<S> => ({
  ok: true,
  state
});

function rejected(
  code: CartError["code"],
  message: string
): TransitionResult<CartState> {
  return {
    ok: false,
    error: { code, message }
  };
}
~~~

If there is an error, `TransitionResult` does not contain a "half-written new state." The result is returned as a value; only the external orchestrator decides whether to **save or apply** that state.

## 4. Implementing a Cart State Transition Without Mutating Old Data

~~~ts
function nextCart(
  state: CartState,
  action: CartAction
): TransitionResult<CartState> {
  if (action.type === "clear") {
    return state.lines.length === 0
      ? accepted(state)
      : accepted({ lines: [] });
  }

  const sku = action.sku.trim();
  const quantity = action.quantity;

  if (sku.length === 0) {
    return rejected("INVALID_SKU", "Product SKU must not be empty");
  }

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 0 ||
    quantity > 999
  ) {
    return rejected(
      "INVALID_QUANTITY",
      "Quantity must be an integer in range 0..999"
    );
  }

  const existing = state.lines.find(line => line.sku === sku);

  if (quantity === 0) {
    return existing === undefined
      ? accepted(state)
      : accepted({
          lines: state.lines.filter(line => line.sku !== sku)
        });
  }

  if (existing?.quantity === quantity) {
    return accepted(state);
  }

  if (existing === undefined) {
    return accepted({
      lines: [...state.lines, { sku, quantity }]
    });
  }

  return accepted({
    lines: state.lines.map(line =>
      line.sku === sku
        ? { ...line, quantity }
        : line
    )
  });
}
~~~

The key point is not `switch` or `if`, but the **update rules**:

- `filter`, `map`, and the spread operator `...` create a **new array** when the list needs to change.
- Updating a line item creates a new `{ ...line, quantity }` object for the modified line; unchanged lines can be reused by reference.
- When nothing changes, returning the existing `state` itself is a valid optimization choice. **Immutability does not mean every call must allocate a new object**.
- Do not call APIs, `Date.now()`, `Math.random()`, `console.log()`, or write external data inside `nextCart`.
- Validation rules for invalid values live in one place rather than being scattered across multiple event handlers.

Example of applying one step:

~~~ts
const start: CartState = { lines: [] };

const first = nextCart(
  start,
  { type: "setQuantity", sku: " SKU-A ", quantity: 2 }
);

if (first.ok) {
  console.log(start.lines); // []: old state is unchanged.
  console.log(first.state.lines);
  // [{ sku: "SKU-A", quantity: 2 }]

  const second = nextCart(
    first.state,
    { type: "setQuantity", sku: "SKU-A", quantity: 3 }
  );

  if (second.ok) {
    console.log(first.state.lines[0].quantity);  // 2
    console.log(second.state.lines[0].quantity); // 3
  }
}
~~~

This snippet is only sound over the domain of valid initial states—meaning the cart has no duplicate `sku` and quantities are in range. If the system receives a snapshot from an untrusted external source, we must **validate or normalize the input state** before feeding it into the transition function.

### Why Must We Avoid Mutating Nested Objects?

A shallow copy only copies the outer object:

~~~ts
const shallowCopy = { ...start };

// shallowCopy.lines and start.lines point to the same array.
console.log(shallowCopy.lines === start.lines); // true
~~~

If `shallowCopy.lines` is mutated via `push`, or a shared `CartLine` is mutated, the old state can be affected. Therefore, we must **copy the exact branches being modified** or use a *persistent data structure* when nested state is complex.

`readonly` in TypeScript is a compile-time type-checking constraint. It does not automatically deep-freeze objects at runtime; the immutability contract also relies on functions obeying it and not exposing references that can be mutated externally.

## 5. Representing an Entire History with Fold

One action produces one step `state -> state'`. Multiple actions form a **sequence of transition steps**:

\[
s_1=T(s_0,a_1),\quad
s_2=T(s_1,a_2),\quad
\dots,\quad
s_n=T(s_{n-1},a_n).
\]

If all actions are valid, we can fold the list of actions with the initial state using `reduce`. Because `nextCart` can return an error, the accumulator uses `TransitionResult<CartState>` and **semantically stops** after the first error:

~~~ts
function runCartActions(
  initial: CartState,
  actions: readonly CartAction[]
): TransitionResult<CartState> {
  return actions.reduce<TransitionResult<CartState>>(
    (current, action) =>
      current.ok
        ? nextCart(current.state, action)
        : current,
    accepted(initial)
  );
}
~~~

Once an error is encountered, `Array.reduce` may still invoke the callback for remaining elements, but `nextCart` is no longer called; the error result is preserved. If **actually breaking out of the loop** is needed for performance, we can use `for...of` with an early `return`.

~~~ts
const actions: readonly CartAction[] = [
  { type: "setQuantity", sku: "SKU-A", quantity: 2 },
  { type: "setQuantity", sku: "SKU-B", quantity: 1 },
  { type: "setQuantity", sku: "SKU-A", quantity: 3 },
  { type: "setQuantity", sku: "SKU-B", quantity: 0 }
];

const finalCart = runCartActions(emptyCart, actions);

console.log(finalCart);
// { ok: true, state: { lines: [{ sku: "SKU-A", quantity: 3 }] } }

console.log(emptyCart); // { lines: [] }
~~~

**An empty action list** returns `accepted(initial)`. This is the identity rule: no actions means no state transition.

Computing the entire sequence in memory and only saving the result when all steps succeed can provide "all-or-nothing" behavior **at the pure computation level**. However, it **does not automatically create a database transaction**. If intermediate states have already been written externally, or two requests update concurrently, a separate transaction/synchronization mechanism is required.

## 6. Composing State Transitions and Action Ordering

Each pure transition `f: S -> S` can be composed with another `g: S -> S`. If we define `andThen(f, g)` to mean **run f first, then g**, we have:

~~~ts
type StateChange<S> = (state: S) => S;

function andThen<S>(
  first: StateChange<S>,
  second: StateChange<S>
): StateChange<S> {
  return state => second(first(state));
}

const plusOne: StateChange<CounterState> =
  s => ({ count: s.count + 1 });

const double: StateChange<CounterState> =
  s => ({ count: s.count * 2 });

const change = andThen(plusOne, double);

console.log(change({ count: 3 })); // { count: 8 }
~~~

This composition has two important properties:

**Identity.** The function \(\operatorname{id}(s)=s\) leaves the state unchanged when composed on the left or right.

**Associativity.** How parentheses are grouped when composing three functions does not change the result:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

However, **order is usually not commutative**. With `count = 3`:

- Incrementing by `1` then multiplying by `2` gives `8`.
- Multiplying by `2` then incrementing by `1` gives `7`.

Similarly, setting an item's quantity to `2` then to `3` differs from the reverse order. Therefore, **recording the exact order of actions is a requirement** for reconstructing state via replay.

### Fold Law for a Sequence of Actions

For a non-failing transition `T` and two action lists `xs`, `ys`:

\[
\operatorname{fold}(s, [])=s
\]

and

\[
\operatorname{fold}(s, xs\mathbin{+\!\!+}ys)
=
\operatorname{fold}(\operatorname{fold}(s,xs),ys).
\]

Here, \(xs\mathbin{+\!\!+}ys\) is order-preserving concatenation. This law allows splitting a sequence of actions into segments, processing the first segment, and using the resulting state to process the next segment. It does not permit arbitrarily reordering segments.

In the error case, an error-propagation rule must be added: if the first segment fails, business transitions in the next segment are not run. In that case, the composition law must be understood in the `Result` context.

## 7. Business Invariants and Derived Data

A good state transition function must **preserve invariants**:

\[
\operatorname{Valid}(s)\land
\operatorname{Accepted}(T(s,a))
\Rightarrow
\operatorname{Valid}(s').
\]

For the cart, if the initial state has no duplicate line items and all quantities are within the valid range, `nextCart` is responsible for never producing a state that violates those conditions. If an action is invalid, it returns `CartError` without modifying the old state.

Sometimes a system also stores a quantity **computable from the state**, such as the total item count. If both `lines` and `totalQuantity` are stored, every operation must update two places; forgetting once will make them drift out of sync.

We can **compute derived quantities** on demand:

~~~ts
function totalUnits(state: CartState): bigint {
  return state.lines.reduce(
    (sum, line) => sum + BigInt(line.quantity),
    0n
  );
}

const exampleCart: CartState = {
  lines: [
    { sku: "SKU-A", quantity: 3 },
    { sku: "SKU-B", quantity: 2 }
  ]
};

console.log(totalUnits(exampleCart)); // 5n
~~~

The example uses `bigint` to avoid precision loss when summing across very many lines; a product UI can choose another numeric representation according to its controlled domain. For large states, derived values can be *memoized* against an immutable snapshot or cached carefully, but do not store redundant copies without a clear performance reason.

### An "Unchanged" State Is Also a Valid Result

If `SKU-A` is set to the quantity it already has, `nextCart` returns `accepted(state)`. This makes `setQuantity` **idempotent** on a valid cart:

\[
T(T(s,\operatorname{set}(k,q)),\operatorname{set}(k,q))
=
T(s,\operatorname{set}(k,q))
\]

in terms of **state value**, given valid actions and no external modifications. However, the `increment` action is **not idempotent** because calling it a second time increments again. One must not automatically assume every action is safe to re-execute.

## 8. Placing Side Effects at the I/O Boundary

In a real application, state is typically loaded from a database or storage and then saved back. We can separate them as follows:

~~~text
  External source (database / API / UI)
                 |
                 | I/O: load state + receive action
                 v
          old state, action
                 |
                 | Pure function: nextCart(state, action)
                 v
       Result<new state, business error>
                 |
                 | I/O: save / render / emit events
                 v
          External system
~~~

Example orchestration layer:

~~~ts
interface CartRepository {
  load(cartId: string): Promise<CartState>;
  save(cartId: string, next: CartState): Promise<void>;
}

async function handleCartAction(
  repository: CartRepository,
  cartId: string,
  action: CartAction
): Promise<TransitionResult<CartState>> {
  const previous = await repository.load(cartId);
  const result = nextCart(previous, action);

  if (!result.ok) {
    return result; // Do not persist new state when business validation fails.
  }

  if (result.state !== previous) {
    await repository.save(cartId, result.state);
  }

  return result;
}
~~~

`nextCart` can still be called independently without accessing the database. `handleCartAction` handles I/O, while business rules stay inside the state transition function.

**Limitation of this example:** `load` or `save` can fail and cause the `Promise` to reject. `TransitionResult` here only represents **business errors**, not infrastructure failures. A complete application should define policies for timeouts, retries, and storage failures at the I/O boundary; these can be mapped to a separate `Result` if appropriate.

### Do Not Put Side Effects Inside a Reducer

Example of what not to do:

~~~ts
// Discouraged: computing state while also sending an external request.
function nextCartWithSideEffect(
  state: CartState,
  action: CartAction
): CartState {
  // fetch("/audit", { method: "POST", body: JSON.stringify(action) });
  return state;
}
~~~

This function does not actually represent a complete business update, and it hides a side effect that may re-run if the caller evaluates the state transition multiple times. If there is replay, retry, or re-evaluation of the transition function, the I/O request risks being sent repeatedly.

Instead of sending notifications directly inside `transition`, we can **return an effect description** or a domain event alongside the new state; the orchestration layer decides when and by what policy to send it. This separates *deciding what to do* from *performing I/O*.

## 9. Clocks, Random Numbers, and Hidden Dependencies

Suppose a session state needs to record the last activity time. The following style makes the function depend on the system clock:

~~~ts
type SessionState = Readonly<{
  lastActivityMs: number;
}>;

// Impure: same state called at different times can return different results.
function touchImpure(state: SessionState): SessionState {
  return { lastActivityMs: Date.now() };
}
~~~

We can pass time as an **explicit input**:

~~~ts
type SessionAction = Readonly<{
  type: "activity";
  occurredAtMs: number;
}>;

function nextSession(
  state: SessionState,
  action: SessionAction
): SessionState {
  if (!Number.isFinite(action.occurredAtMs)) {
    return state; // Illustrative policy: ignore invalid timestamp.
  }

  return {
    lastActivityMs: Math.max(
      state.lastActivityMs,
      action.occurredAtMs
    )
  };
}

// The I/O layer decides the timestamp and constructs the action.
const current: SessionState = { lastActivityMs: 1000 };
const next = nextSession(
  current,
  { type: "activity", occurredAtMs: 1500 }
);

console.log(next.lastActivityMs); // 1500
~~~

Given the same state and event, the business result is always identical. If random numbers are used to generate IDs, we can pass an **ID generated at the boundary** into the action, or pass an explicitly modeled random source. This dependency should not be hidden inside the reducer.

In distributed systems, "client time" is not necessarily trustworthy; the boundary layer must decide which authenticated source to take timestamps from. Moving time into a parameter improves **explicitness**, not clock authentication or synchronization by itself.

## 10. Immutability Alone Does Not Solve Concurrent Updates

Pure functions make each state transition **easy to reason about**, but they do not prevent two requests from overwriting each other. Suppose A and B both read an empty cart:

~~~text
A: load() -> S0  -> add SKU-A -> SA
B: load() -> S0  -> add SKU-B -> SB

A: save(SA)
B: save(SB)

Final result may have only SKU-B: A's update is lost.
~~~

Both `nextCart(S0, actionA)` and `nextCart(S0, actionB)` can be pure and correct. The problem lies in the **shared read-write mechanism** of the data store.

A common solution is **optimistic concurrency control**:

1. Load the state along with a `version`.
2. Compute the new state using the pure transition function.
3. Conditionally write: "update only if `version` is still the version that was read."
4. On conflict, reload and decide whether to retry the action or ask the user to resolve it.

The version check must be performed **atomically at the storage layer**, not merely as a comparison in application memory. Purity also makes it easier to recompute the transition on the new version, though one must verify whether the action is safe to retry, has external side effects, and how the business state has changed.

**Note:** an absolute quantity-setting operation can be value-idempotent within a snapshot; that does not mean it is always appropriate to retry automatically when someone else has just changed the same product.

## 11. From `S -> S` to the `State<S, A>` Model

Sometimes a transition step needs not only a new state, but also to **return a value for the next step**. For example, allocating a sequence ID; the next step needs both that ID and the updated counter.

Abstract model:

\[
\operatorname{State}(S,A)=S\rightarrow(A,S).
\]

In TypeScript, a State computation takes a state `S` and returns a pair `[A, S]`: a result `A` and a new state.

~~~ts
type State<S, A> = (state: S) => readonly [A, S];

function pureState<S, A>(value: A): State<S, A> {
  return state => [value, state];
}

function flatMapState<S, A, B>(
  first: State<S, A>,
  next: (value: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value, updated] = first(initial);
    return next(value)(updated);
  };
}

function getState<S>(): State<S, S> {
  return state => [state, state];
}

function modifyState<S>(
  change: (state: S) => S
): State<S, void> {
  return state => [undefined, change(state)];
}
~~~

We can combine two operations without manually threading the state through every call:

~~~ts
type SequenceState = Readonly<{ nextId: number }>;

const advance = modifyState<SequenceState>(
  state => ({ nextId: state.nextId + 1 })
);

const advanceAndRead: State<SequenceState, SequenceState> =
  flatMapState(advance, () => getState<SequenceState>());

const [observed, afterAdvance] = advanceAndRead({ nextId: 4 });

console.log(observed.nextId);     // 5
console.log(afterAdvance.nextId); // 5
~~~

`flatMapState` **threads the new state** from the first operation into the next. No global variable is needed to hold the "current state." When the component functions are pure, the entire State computation can also be tested as a pure function.

This is the intuition leading to the **State Monad**: `pureState` lifts a value into the state context without modifying it; `flatMapState` chains computations that can depend on previous results while threading state through. In ordinary production code, there is no need to use the State Monad if a clear reducer suffices; the abstraction is useful when composing many computations that both produce results and thread state.

## 12. A Pure Reducer Is Not the Same as Event Sourcing

A system using `nextCart(state, action)` can recompute state from a sequence of actions. However, **event sourcing** is a broader architectural decision: storing the **sequence of domain events that occurred** as the primary data source, and building current state by applying those events.

Not every list of `CartAction` is an event log:

- `setQuantity` from the UI may be a **command requesting** a change, whereas the domain event may be `QuantityChanged` after validation and acceptance.
- If storing history, one must decide ordering, event identifiers, schema versioning, replay policies, and duplicate event handling.
- If replaying through functions that perform I/O, emails, payments, or notifications could be triggered again unintentionally.

A pure reducer **is a useful building block** for event sourcing, but it does not automatically make a system event-sourced. At a foundational level, it suffices to understand that **actions are inputs**, **the transition function holds business rules**, and **the new state is the output**.

## 13. Systematic Testing of State Transitions

A very practical advantage of this representation is that you do not need to start a UI or database to test state transition rules. You can tabulate test cases:

| Previous state | Action | Expected result |
| --- | --- | --- |
| Empty cart | Set `SKU-A` to `2` | One line `SKU-A: 2` |
| `SKU-A: 2` | Set `SKU-A` to `3` | `SKU-A: 3`; old data remains `2` |
| `SKU-A: 3` | Set `SKU-A` to `0` | Empty cart |
| Empty cart | `clear` | Cart remains empty |
| Empty cart | Set `SKU-A` to `-1` | `INVALID_QUANTITY`; no new state |
| Empty cart | Set whitespace-only SKU | `INVALID_SKU` |
| Empty cart | No action | State unchanged |

Simple TypeScript test example, with no framework dependencies:

~~~ts
const original: CartState = { lines: [] };

const invalidAction = nextCart(original, {
  type: "setQuantity",
  sku: "SKU-A",
  quantity: -1
});

console.log(invalidAction.ok); // false
console.log(original.lines.length); // 0

const changed = nextCart(original, {
  type: "setQuantity",
  sku: "SKU-A",
  quantity: 2
});

console.log(changed.ok); // true
console.log(original.lines.length); // 0

if (changed.ok) {
  console.log(changed.state.lines[0].quantity); // 2

  const unchanged = nextCart(changed.state, {
    type: "setQuantity",
    sku: "SKU-A",
    quantity: 2
  });

  console.log(unchanged.ok); // true
}
~~~

A thorough test suite should also check **general properties**:

- After every accepted action, there are no empty or duplicate `sku`s and all quantities are within the valid domain.
- The passed-in state is never mutated, even when an action is rejected.
- Same inputs produce the same business result.
- Zero actions are equivalent to keeping the state unchanged.
- Processing order of action sequences is preserved.
- Side effects such as database writes and notifications are only attempted in the orchestration layer.

**Property-based testing** can be used to generate many valid states/actions and verify invariants; however, finite testing does not replace reasoning or proofs across the whole domain.

## 14. Trade-offs Between Immutability and Performance

Creating new states can incur extra allocations. For an array of `N` lines, finding and updating a line in `nextCart` has **O(N)** scan cost and can allocate a new array of O(N) element references. For small carts, the clarity benefits of immutability usually outweigh this; for very large datasets, consider:

- Using an appropriate map structure for faster lookup.
- Using persistent immutable data structures with **structural sharing**.
- Batching multiple steps inside a function that owns a locally mutated buffer and emits an immutable snapshot at the boundary.
- Avoiding storing many full copies of state when history is unnecessary.
- Optimizing only after measuring memory and time in realistic usage scenarios.

**Structural sharing** means a new snapshot can reuse unchanged parts of the previous snapshot. Immutability does not require deep-copying every object. However, if a shared object is later mutated, all snapshots referencing it are affected; therefore shared components must be managed under immutability rules.

## 15. Common Misconceptions

| Claim | Clarification |
| --- | --- |
| "Immutable state means the application never changes." | The application moves through **many state values**; it just does not mutate old snapshots. |
| "A reducer must have side effects to update the UI." | The reducer computes data; the runtime/UI can decide to apply and render the result at the boundary. |
| "Returning a new object makes a function pure." | Not enough; the function could still read the clock, network, or mutate shared variables. |
| "Pure functions solve concurrent updates." | Not enough; synchronization or conditional writes are needed at the data store. |
| "Every action must change the state." | A no-op action can return the existing state itself. |
| "`Readonly` makes objects immutable at runtime." | No; it is primarily a TypeScript type constraint. |
| "You can reorder actions if they are all pure." | No; state transitions are generally non-commutative. |
| "Reducers and event sourcing are the same thing." | No; event sourcing requires designing domain event storage and replay. |
| "Derived counters or totals must be stored in state." | No; they can be computed from source data to avoid inconsistency. |
| "The State Monad is just a hidden global variable." | No; the `S -> (A,S)` model passes state through functions and can be pure. |

## 16. Practice Exercises

**Exercise 1 — Fixing mutating code.** Given `function addOne(s: {count:number}) { s.count += 1; return s; }`, rewrite it as `(s: Readonly<{count:number}>) => Readonly<{count:number}>` without mutating the input. Compare the before and after snapshot values.

**Exercise 2 — Extending a reducer.** Add a `decrease` action to `CounterAction`. If the system disallows negative `count`, should it return an error, clamp at `0`, or apply another rule? State the contract clearly and implement it.

**Exercise 3 — Cart invariants.** Given a `CartState` with `SKU-A: 3`, apply `setQuantity(SKU-A, 0)`. Why must the correct result **remove the line** instead of keeping `quantity: 0` under the defined contract?

**Exercise 4 — Errors and state.** Suppose `nextCart` receives quantity `1000`. What is the result type? Is the old state mutated? Why does `TransitionResult` help the caller avoid saving an invalid update?

**Exercise 5 — Action sequence.** Start from an empty cart. Apply `setQuantity(A,2)`, `setQuantity(B,1)`, `setQuantity(A,3)`, `setQuantity(B,0)` in order. What is the final result? If you swap the order of the two actions for A, does the result differ?

**Exercise 6 — Time as input.** Write a version of `nextSession` that returns an error when `occurredAtMs` is invalid instead of silently ignoring it. Explain why `Date.now()` should be called in the event-creation layer rather than inside the state transition function.

**Exercise 7 — Derived data.** A cart stores both `lines` and `totalUnits`. Give an example of an update bug that can cause the two values to diverge, and propose how to compute `totalUnits` from `lines`.

**Exercise 8 — Data dependency with the State Monad.** Given `State<S,A> = S -> [A,S]`, explain the role of the result pair. Use `flatMapState` to increment a counter and then read the new state without mutating a global variable.

**Exercise 9 — Concurrency.** Two requests both read cart version `v7`, and each adds a different item. Why does having both use a pure reducer still risk lost updates? Explain how to use `expectedVersion` at the storage layer.

**Answer Hints:** Exercise 1 returns `{...s,count:s.count+1}`. Exercise 2 needs an explicit business rule; either returning an error or clamping can be valid if it matches the contract. Exercise 3 uses `filter` to remove the line. Exercise 4 returns `{ok:false,error:{code:"INVALID_QUANTITY",...}}`; the old snapshot stays intact. Exercise 5 leaves only A with quantity `3`; swapping the order leaves A with quantity `2`. Exercise 6 picks time externally and passes it as data. Exercise 7 uses `reduce` over `lines`. Exercise 8 has `A` as the result and `S` as the new state. Exercise 9 performs a conditional write by version in the database and handles conflicts.

---

**Takeaway:** In functional programming, state updates can be viewed as **a pure computation from an old state and an action to a new state**. This lets you preserve old snapshots, test independently, compose steps via fold, and separate business rules from I/O. If a step can fail, return a `Result` instead of half-mutating; if a step both returns a value and threads state, the `State<S,A> = S -> (A,S)` model is a natural extension. Immutability aids reasoning, but **concurrency, persistence, task cancellation, and side effects still need to be managed at the system boundary**.
