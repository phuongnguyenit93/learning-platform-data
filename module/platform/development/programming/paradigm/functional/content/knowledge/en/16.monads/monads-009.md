# The `State` Context for Explicit State Threading

In **Functional Programming**, thinking in terms of pure functions and immutable data makes it easier to reason about a computation as a clear relationship between input and output. However, many problems require **state that changes over time**: issuing sequence numbers, tracking processing turns, computing balances, traversing a tree with a counter, or building a parser.

If every function quietly reads and mutates a global variable, results easily depend on call order and become hard to test. The **State Monad** turns that change into **explicit data**: each computation takes an initial state and produces a result value together with the next state. When chaining multiple computations, `State` threads the new state from the previous step into the next step without requiring the programmer to manually wire every pair of values.

This lesson belongs to the **Monad** chapter, focusing on the **State context** as a language model. We will implement a minimal version in TypeScript to observe type signatures, `map`/`flatMap` operations, the Monad laws, immutable state transitions, and trade-offs when applying it to software design.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **implicit mutable state** from **explicitly passed and returned state**.
2. Read and explain the type `State<S, A>` and the roles of `S` and `A`.
3. Implement `of`, `map`, `flatMap`, `get`, `put`, `modify`, and `gets` for `State`.
4. Build multi-step programs ensuring the new state from the previous step enters the next step.
5. State the three Monad laws and explain why they hold for pure `State`.
6. Identify cases where `State` does not automatically solve errors, side effects, rollbacks, concurrency, or performance.

## 1. The Problem: Hidden State Variables Make Reasoning Hard

Look at a counter using a global variable:

```ts
let nextNumber = 100;

function allocateHiddenId(): number {
  const current = nextNumber;
  nextNumber += 1;
  return current;
}

allocateHiddenId(); // 100
allocateHiddenId(); // 101
```

The `allocateHiddenId()` function takes no parameters, yet two calls can return different results. To know what the next call returns, we must know every prior operation that affected `nextNumber`.

This is an example of **implicit mutable state**. This style is not always wrong, but it introduces problems:

- Results depend on **execution history**, not only declared arguments.
- Tests must reset the environment and avoid interfering with one another.
- Reordering or composing computations becomes hard to reason about, especially with asynchrony.
- The function has a **side effect**: it modifies state outside its return value.

We can rewrite an ID-allocation step as a **pure** transition:

```ts
type Transition<S, A> = Readonly<{
  value: A;
  nextState: S;
}>;

function allocateId(state: number): Transition<number, number> {
  return {
    value: state,
    nextState: state + 1
  };
}

const first = allocateId(100);
// { value: 100, nextState: 101 }

const second = allocateId(first.nextState);
// { value: 101, nextState: 102 }
```

With the same input state `100`, `allocateId(100)` always produces the same result, provided valid integers are used and the function has no hidden dependencies. The old state is not mutated; the new state is **returned as data**.

The downside of manual passing is that as steps grow, we must constantly extract `nextState` and pass it into the next step. **`State`** expresses that chaining rule once and reuses it.

## 2. The `State<S, A>` Model

A `State` computation is represented by a function:

\[
\boxed{\mathrm{State}\ S\ A = S \rightarrow (A,S)}
\]

Where:

- `S` is the **state type** threaded across a chain of computations.
- `A` is the **result value type** produced by the computation.
- The input to the computation is a state `S`.
- The output consists of a **value `A`** and a **new state `S`**.

For example, `State<number, string>` takes a number as state and returns a string together with the post-processing state number.

In TypeScript, we can model this with a tuple pair:

```ts
type State<S, A> = (state: S) => readonly [value: A, nextState: S];
```

Here, **`State<S,A>` is itself a function**. Creating a `State`-typed function value only **describes the computation**; only when calling that function with an initial state does the computation run.

```ts
const nextId: State<number, string> = state =>
  ["ID-" + state, state + 1] as const;

const computation = nextId; // nextId has not run yet.
const [id, newCounter] = computation(10);
// id === "ID-10"
// newCounter === 11
```

Data flow diagram:

```text
          State<S, A> Program
                  │
Initial State S₀ ─┤ run
                  ▼
         [Value A₁, State S₁]
                           │
                           ▼
                Next State Step
                           │
                           ▼
         [Value A₂, State S₂]
```

**Key point:** `State` is not a global object mutating its value over time. It is a **convention on function types and function composition**. We actively supply `S₀` and receive `Sₙ` back.

### 2.1. `State` Differs from Merely Returning a New State

A function `S → S` can update state, yet does not separately represent a useful result `A`. A function `S → A` can read state to compute a result, yet does not pass state onward. `State` combines both:

| Type | Has result value? | Has next state? |
|---|---|---|
| `S → A` | Yes | No |
| `S → S` | The result is the state itself | Yes |
| `S → (A,S)` | Yes, kept separate | Yes |

Separating the two values `A` and `S` also prevents confusing **what the program produced** with **the data needed to keep running the program**.

## 3. Three Foundational Operations: `of`, `map`, and `flatMap`

For `State` to act as a Monad in the standard sense, we need ways to:

1. **Lift a pure value into the `State` context**.
2. **Transform the result value**, leaving state unchanged.
3. **Chain the next step based on the previous value**, while threading the new state.

### 3.1. `of`: Returning a Value Without Changing State

`of`, also called `pure` or `return` in other presentations, lifts a value `A` into `State`:

```ts
function of<S, A>(value: A): State<S, A> {
  return state => [value, state] as const;
}

const greeting = of<number, string>("Xin chào");
const output = greeting(42);

// output = ["Xin chào", 42]
```

The input state `42` is preserved untouched. Only the value `"Xin chào"` is packaged into the `State` computation type.

### 3.2. `map`: Transforming Only the Value `A`

`mapState` takes a `State` producing `A` and a pure function `A → B`, creating a `State` producing `B`. **The next state from the original step is not altered by `map`**:

```ts
function mapState<S, A, B>(
  program: State<S, A>,
  transform: (value: A) => B
): State<S, B> {
  return initial => {
    const [value, next] = program(initial);
    return [transform(value), next] as const;
  };
}

const description = mapState(
  nextId,
  id => "Đã tạo " + id
);

const [message, counter] = description(10);
// message === "Đã tạo ID-10"
// counter === 11
```

`mapState` does not interfere with the state transition of `nextId`. It simply turns `"ID-10"` into `"Đã tạo ID-10"`.

### 3.3. `flatMap`: Chaining Stateful Computations

The defining chaining operation of Monad is commonly called `bind`, `chain`, or `flatMap`:

\[
\operatorname{flatMap}:
\operatorname{State}<S,A>
\times (A\rightarrow\operatorname{State}<S,B>)
\rightarrow \operatorname{State}<S,B>.
\]

`flatMap` can choose the **next `State` step based on the result `A`** of the previous step. It ensures the new state `S₁`, rather than the old state `S₀`, is passed into the new step.

```ts
function flatMapState<S, A, B>(
  program: State<S, A>,
  nextProgram: (value: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value, nextState] = program(initial);
    return nextProgram(value)(nextState);
  };
}
```

Line-by-line explanation:

1. `program(initial)` returns `[value, nextState]`.
2. `nextProgram(value)` selects and creates a new `State` computation based on `value`.
3. Call that computation with `nextState` to obtain the final result.

**No step reads or writes a global variable**. The "state threading" is encoded directly inside `flatMapState`.

### 3.4. Issuing Two Sequential IDs

Chain `nextId` twice to obtain two distinct IDs:

```ts
const allocateTwo: State<number, readonly [string, string]> =
  flatMapState(
    nextId,
    firstId =>
      mapState(
        nextId,
        secondId => [firstId, secondId] as const
      )
  );

const [ids, finalCounter] = allocateTwo(10);

// ids = ["ID-10", "ID-11"]
// finalCounter === 12
```

If `nextState` were replaced with `initial` inside the `flatMapState` implementation, the second ID would also be `"ID-10"`. That is a common bug when passing state manually and is why **`State` composition semantics must be defined consistently**.

| Step | Incoming state | Generated value | Outgoing state |
|---|---:|---|---:|
| First `nextId` | `10` | `ID-10` | `11` |
| Second `nextId` | `11` | `ID-11` | `12` |
| Overall result | `10` | `[ID-10, ID-11]` | `12` |

## 4. Standard State Operations: `get`, `put`, `modify`, `gets`

Thanks to `flatMapState`, we can combine small `State` operations. The following four operations appear very frequently in functional programming libraries.

### 4.1. `get`: Reading the Current State

`getState` returns the current state as the **result value** without changing the state:

```ts
function getState<S>(): State<S, S> {
  return state => [state, state] as const;
}

const inspect = getState<number>();
// inspect(5) = [5, 5]
```

### 4.2. `put`: Replacing the Entire State

`putState` sets a new state; the return value is `void` because the primary purpose is updating state:

```ts
function putState<S>(next: S): State<S, void> {
  return _current => [undefined, next] as const;
}

const overwrite = putState<number>(99);
// overwrite(5) = [undefined, 99]
```

Unlike assigning `globalState = 99`, this operation **returns a new state** when run; it does not mutate an external variable.

### 4.3. `modify`: Transforming State with a Function

`modifyState` describes updating `S → S` using a supplied function:

```ts
function modifyState<S>(
  update: (state: S) => S
): State<S, void> {
  return current => [undefined, update(current)] as const;
}

const increase = modifyState<number>(n => n + 1);
// increase(5) = [undefined, 6]
```

The `update` function should be **pure**: creating a new state rather than mutating the received state. If `update` has side effects, putting it inside `State` does not automatically make the program pure.

### 4.4. `gets`: Reading Only a Meaningful Part

`getsState` extracts a property or derived quantity from state **without changing** the state:

```ts
function getsState<S, A>(
  select: (state: S) => A
): State<S, A> {
  return mapState(getState<S>(), select);
}

type CounterState = Readonly<{
  nextId: number;
  issued: readonly string[];
}>;

const readNextId = getsState(
  (state: CounterState) => state.nextId
);

const [next, sameState] = readNextId({
  nextId: 100,
  issued: []
});
// next === 100
// sameState is still { nextId: 100, issued: [] }.
```

Signature summary:

| Operation | Signature | Meaning |
|---|---|---|
| `get` | `State<S,S>` | Return state as the value |
| `put(s)` | `State<S,void>` | Replace state with `s` |
| `modify(f)` | `State<S,void>` | Update using transformation `S → S` |
| `gets(f)` | `State<S,A>` | Read result `A` derived from `S` |

## 5. Business Example: Issuing IDs and Keeping Immutable History

Instead of just using a numeric counter, let us model the state of an ID issuer:

```ts
type IssuerState = Readonly<{
  nextId: number;
  issuedIds: readonly string[];
}>;

const initialIssuer: IssuerState = {
  nextId: 100,
  issuedIds: []
};
```

The state holds two distinct pieces of information:

- `nextId`: the next ID available to issue.
- `issuedIds`: the IDs already issued, in order.

An issuance step should follow an exact sequence: read the current `nextId`, build the ID string, produce a new state with the incremented counter, and record the newly issued ID.

```ts
function issueOne(): State<IssuerState, string> {
  return flatMapState(
    getsState((state: IssuerState) => state.nextId),
    number => {
      const issuedId = "ORD-" + number;

      return flatMapState(
        modifyState((state: IssuerState): IssuerState => ({
          ...state,
          nextId: state.nextId + 1,
          issuedIds: [...state.issuedIds, issuedId]
        })),
        () => of<IssuerState, string>(issuedId)
      );
    }
  );
}

const issueTwo = flatMapState(
  issueOne(),
  firstId =>
    mapState(
      issueOne(),
      secondId => [firstId, secondId] as const
    )
);

const [newIds, issuerAfter] = issueTwo(initialIssuer);

// newIds = ["ORD-100", "ORD-101"]
// issuerAfter = {
//   nextId: 102,
//   issuedIds: ["ORD-100", "ORD-101"]
// }
// initialIssuer is not mutated.
```

Note: `issueOne()` **constructs the `State` computation**. Calling `issueTwo(initialIssuer)` is what **runs the state transition chain**. Constructing the computation does not record history or issue IDs externally on its own.

### 5.1. Invariants Help Verify Correctness

With `IssuerState` initialized at `nextId = 100` and empty history, after `k` successful ID issuances, we expect:

\[
\begin{aligned}
\text{nextId} &= 100 + k,\\
\text{issuedIds.length} &= k,\\
\text{issuedIds}[i] &= \text{ORD-}(100+i)
\quad\text{for }0\le i<k.
\end{aligned}
\]

One `issueOne` step preserves these invariants, provided the counter remains within the **safe integer** range and is not updated via another path that breaks the rule. The initial state is never mutated, and each step returns a new state.

In real systems, `issuedIds` can grow very long. Appending `[...state.issuedIds, issuedId]` copies the history on every step; when issuing `n` IDs consecutively, total copying cost can grow to `O(n²)`. When high performance is required, we can store less data, use immutable data structures with **structural sharing**, or place efficient data construction behind a clear boundary. `State` **does not optimize data storage by default**.

### 5.2. Running and Extracting Only the Value or State

After describing a program, there are often two distinct needs: extracting only the computed value or extracting only the final state.

```ts
function evalState<S, A>(
  program: State<S, A>,
  initial: S
): A {
  return program(initial)[0];
}

function execState<S, A>(
  program: State<S, A>,
  initial: S
): S {
  return program(initial)[1];
}

const valueOnly = evalState(issueOne(), initialIssuer);
// "ORD-100"

const stateOnly = execState(issueOne(), initialIssuer);
// { nextId: 101, issuedIds: ["ORD-100"] }
```

The two calls above are **two separate runs** with the **same initial state**. They do not chain onto each other and do not create an automatically advancing counter. To continue running, you must take the returned state and pass it into the next program.

## 6. The Three Monad Laws on `State`

Having a function named `flatMap` is not enough for a structure to be a lawful Monad. `State` obeys the **three Monad laws** when `of` and `flatMap` have standard semantics and the state transitions under consideration are pure functions.

Using:

- `of(a)`: lifts `a` into `State` without changing state;
- `flatMap(m, f)`: runs `m` then uses its value to choose and run `f`;
- `m : State<S,A>`;
- `f : A → State<S,B>` and `g : B → State<S,C>`.

Two `State` computations are considered **equivalent** when, run with any identical valid state, they yield the same **result value and final state** under the agreed equality relation. Two TypeScript function values need not share the same reference.

### 6.1. Left Identity

\[
\operatorname{flatMap}(\operatorname{of}(a),f)
\;\equiv\; f(a).
\]

`of(a)` does not alter state; `flatMap` retrieves that exact `a` to choose `f(a)` and runs it with the initial state. Therefore, prepending `of` before a computation does not change its meaning.

### 6.2. Right Identity

\[
\operatorname{flatMap}(m,\operatorname{of})
\;\equiv\; m.
\]

After running `m` and obtaining `[a,s_1]`, `of(a)` returns `[a,s_1]`. No update step is added; both the value and final state match running `m`.

### 6.3. Associativity

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\;\equiv\;
\operatorname{flatMap}\left(
  m,\;
  a\mapsto\operatorname{flatMap}(f(a),g)
\right).
\]

Under both parenthesizations, the semantic execution chain is:

```text
m(s0)       -> [a, s1]
f(a)(s1)    -> [b, s2]
g(b)(s2)    -> [c, s3]

Final result: [c, s3]
```

Associativity allows **regrouping `State` chaining steps** while preserving step order. It **does not** say `m`, `f`, and `g` can be swapped; changing order can alter both the value and the state.

### 6.4. What Happens If You Forget to Thread the New State?

Suppose we implement it incorrectly:

```ts
function brokenFlatMap<S, A, B>(
  program: State<S, A>,
  nextProgram: (a: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value] = program(initial);
    return nextProgram(value)(initial); // WRONG: reuses initial
  };
}
```

`brokenFlatMap` discards the first step's output state. Two consecutive ID allocations therefore fail to increment the counter properly. This implementation also breaks **right identity** if `m` updates state. For instance, `brokenFlatMap(nextId, of)` returns the issued ID along with the old state, which is not equivalent to `nextId`.

The Monad laws are not just notational formality: they are **a contract for verifying program refactorability**.

## 7. `State` Is Explicit, Not "Automatically Pure"

The type `State<S,A>` only specifies **how state data flows through functions**. It cannot inspect whether a function body mutates the input object, logs, or reads external variables.

The following example is **not** a pure state transition despite having the right `State` signature:

```ts
type MutableCounter = { count: number };

const badIncrement: State<MutableCounter, number> = state => {
  state.count += 1; // Mutates the exact object passed in.
  return [state.count, state] as const;
};

const originalCounter = { count: 0 };
const firstRun = badIncrement(originalCounter);
const secondRun = badIncrement(originalCounter);

// originalCounter.count === 2
// Two runs with the same reference yield different results.
```

Version favoring immutable data:

```ts
type Counter = Readonly<{ count: number }>;

const goodIncrement: State<Counter, number> = state => {
  const next: Counter = { count: state.count + 1 };
  return [next.count, next] as const;
};

const original: Counter = { count: 0 };
const a = goodIncrement(original);
const b = goodIncrement(original);

// a and b both represent [1, { count: 1 }].
// original.count remains 0.
```

`Readonly<T>` in TypeScript assists type checking, yet **does not freeze objects at runtime**. With nested structures or shared references, ensuring old data is never mutated requires immutable update discipline and, when appropriate, runtime immutability tools.

### 7.1. When Does a `State` Computation Run?

When creating `issueOne()`, we receive a function representing the computation. Only when calling that function with an initial state, e.g., `issueOne()(initialIssuer)`, are the steps evaluated. This resembles a **describe-then-run** style of computation, though one should not equate `State` with a language's **default lazy evaluation**.

In particular, expressions constructing functions, arguments evaluated before creating `State`, and side effects living outside the `State` body can still run eagerly. To control when database or network interactions happen, you need a separate execution boundary design.

### 7.2. `State` Does Not Automatically Synchronize Concurrent Flows

Two runs:

```ts
const program = issueOne();

const left = program(initialIssuer);
const right = program(initialIssuer);

// Both left and right issue "ORD-100" in the pure model.
```

That is **not a bug in the State Monad**. We supplied the same input to two independent computations, so they produce the same result. If `State` models ID issuance in a service handling concurrent requests, you need **controlled state distribution and persistence** at the system boundary, such as transactions or atomic operations. `State` does not replace databases, synchronization locks, or cross-process consistency.

## 8. Combining `State` with Errors: Avoid Confusing Failure Results and Rollbacks

An application often both updates state and can fail. We can let the value `A` of `State` be a `Result` type:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

type Wallet = Readonly<{
  balanceCents: number;
}>;

function debit(
  amountCents: number
): State<Wallet, Result<number, string>> {
  return current => {
    if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {
      return [
        { ok: false, error: "Số tiền không hợp lệ" },
        current
      ] as const;
    }

    if (amountCents > current.balanceCents) {
      return [
        { ok: false, error: "Không đủ số dư" },
        current
      ] as const;
    }

    const nextBalance = current.balanceCents - amountCents;
    const next: Wallet = { balanceCents: nextBalance };

    return [
      { ok: true, value: nextBalance },
      next
    ] as const;
  };
}

const [outcome, after] = debit(300)({ balanceCents: 500 });

// outcome = { ok: true, value: 200 }
// after = { balanceCents: 200 }
```

Assume input balance is a non-negative integer within safe bounds and validated at the system boundary. On failure, **this `debit` function** actively returns the old state; that is a **policy we implemented**, not an automatic property of every `State`.

### 8.1. `flatMapState` Does Not Automatically Understand `Result`

If `State<Wallet, Result<A,E>>` is the type we choose, `flatMapState` only knows it receives some generic value `A`. It does not automatically know `{ ok: false }` means stopping the chain. To short-circuit early, write a conditional branch:

```ts
function debitTwo(
  firstAmount: number,
  secondAmount: number
): State<Wallet, Result<number, string>> {
  return flatMapState(
    debit(firstAmount),
    firstResult => {
      if (!firstResult.ok) {
        return of<Wallet, Result<number, string>>(firstResult);
      }

      return debit(secondAmount);
    }
  );
}

const [result, finalWallet] = debitTwo(300, 400)({
  balanceCents: 500
});

// result = { ok: false, error: "Không đủ số dư" }
// finalWallet = { balanceCents: 200 }
```

Why is the final balance still `200`? The first step succeeded and produced state `200`. The second step failed and **kept the state at the moment the second step started**, namely `200`. There is no rollback of the first step.

If business logic requires **either both debits succeed, or neither is applied**, we must design a transactional rule. In the pure model, we can restore the initial state if the overall computation fails:

```ts
function atomicDebitTwo(
  firstAmount: number,
  secondAmount: number
): State<Wallet, Result<number, string>> {
  return initial => {
    const [result, calculatedState] =
      debitTwo(firstAmount, secondAmount)(initial);

    return result.ok
      ? [result, calculatedState] as const
      : [result, initial] as const;
  };
}

const [atomicResult, atomicState] = atomicDebitTwo(300, 400)({
  balanceCents: 500
});

// atomicResult.ok === false
// atomicState.balanceCents === 500
```

This is a "rollback" **on pure state data**, not a database transaction. If those two steps actually sent money, called APIs, or wrote external logs, returning the `initial` object cannot undo those side effects.

Libraries often provide ways to combine `State` with `Either/Result` or **monad transformers**. **The order of context layers** affects observable semantics, such as whether state remains available when an error occurs. Therefore, determine error and rollback policies before choosing the combined structure.

## 9. Distinguishing `State`, `Reader`, `Writer`, and Global State

Three contexts in functional programming are easily confused with one another:

| Context | Simplified type model | Use when |
|---|---|---|
| **Reader** | `R → A` | Reading configuration or a shared environment **unchanged** across steps |
| **Writer** | `(A, W)` | Producing a value while accumulating auxiliary data `W` via a suitable combiner |
| **State** | `S → (A, S)` | Needing to both read and **thread updated state** across steps |
| **Mutable global variable** | State lives outside function signatures | Sharing mutable state; requires separate dependency and synchronization management |

If you only need to read a fixed config such as `currency` or `locale`, `Reader` can express intent more clearly than `State`. If each step only appends logs, `Writer` may fit better. When the next step must receive state **transformed** by the previous step, `State` is the natural candidate.

`State` is not the best choice for every case. For a simple transformation from one input object to an output object, **an ordinary pure function `S → S`** is usually more direct and readable.

## 10. Testing `State` and the Laws

An important benefit of `State` is its **explicit run point**: we can pass a sample state into the program and assert on the output pair.

```ts
const [allocated, updated] = issueOne()({
  nextId: 7,
  issuedIds: []
});

if (allocated !== "ORD-7") {
  throw new Error("ID sai");
}

if (updated.nextId !== 8) {
  throw new Error("Bộ đếm không tăng");
}

if (updated.issuedIds.join(",") !== "ORD-7") {
  throw new Error("Lịch sử không chính xác");
}
```

There is no need to reset global variables before each test case; initial state is passed directly. For pure programs, re-running with the same input must return the same value/state pair under the defined equality relation.

### 10.1. Testing Monad Laws via Observable State

Because two JavaScript functions with different references can represent the same `State` computation, we compare **outputs when run on sample states**, instead of using `===` to compare two functions.

```ts
const m: State<number, number> =
  state => [state * 2, state + 1] as const;

const f = (n: number): State<number, number> =>
  state => [n + state, state + 2] as const;

const g = (n: number): State<number, string> =>
  state => [String(n) + ":" + String(state), state + 3] as const;

const states = [0, 1, 5, 20];

function sameNumberState<A>(
  left: State<number, A>,
  right: State<number, A>,
  initial: number
): boolean {
  const a = left(initial);
  const b = right(initial);
  return Object.is(a[0], b[0]) && Object.is(a[1], b[1]);
}

for (const initial of states) {
  const leftUnit = flatMapState(
    of<number, number>(4),
    f
  );
  if (!sameNumberState(leftUnit, f(4), initial)) {
    throw new Error("Vi phạm left identity");
  }

  const rightUnit = flatMapState(
    m,
    value => of<number, number>(value)
  );
  if (!sameNumberState(rightUnit, m, initial)) {
    throw new Error("Vi phạm right identity");
  }

  const leftAssoc = flatMapState(flatMapState(m, f), g);
  const rightAssoc = flatMapState(
    m,
    value => flatMapState(f(value), g)
  );
  if (!sameNumberState(leftAssoc, rightAssoc, initial)) {
    throw new Error("Vi phạm associativity");
  }
}
```

The test snippet above covers only **the chosen states and functions**. It does not automatically prove the laws for all `S`, `A`, or every possible computation. Only formal reasoning based on the definitions of `of`/`flatMap` and state threading across three steps provides a general basis. For more complex data, comparison of output pairs must also match real semantics rather than always using `Object.is`.

## 11. Trade-offs When Introducing `State` into Design

**Advantages:**

- State is an **explicit input and output** of the computation.
- Small steps can be written and composed in order with `flatMap` without manually passing `S`.
- Pure functions and immutable data support testing, substitution reasoning, and **Monad law** analysis.
- Convenient for modeling parsers, compilers, state machines, in-memory ID allocators, or algorithms carrying temporary state.

**Limitations:**

- Multiple layers of `flatMap` can make code hard to read without helpers, `do` notation, or equivalent syntax.
- `State` holding large data can incur copying costs; consider **structural sharing** or a leaner state design.
- `State` **does not automatically handle errors**, rollbacks, I/O, durability, concurrency synchronization, or transactions.
- `State<S,A>` does not prevent code from arbitrarily mutating input objects; preserving purity depends on implementation discipline.
- For overly simple updates, a plain `S → S` function or a `reduce` with an explicit accumulator is often easier to understand.

Rule of thumb: choose `State` when **you need to chain multiple computations where the next step must receive the state after the previous step**, and you want state transitions to be testable data. If you only read a value or transform an object once, do not add an abstraction layer just because you can.

## 12. Review Questions and Exercises

**Question 1.** What does the type `State<S,A> = S → (A,S)` represent? How do the roles of `A` and `S` differ?

**Question 2.** Why does calling `issueOne()` not issue an ID yet, while calling `issueOne()(initialIssuer)` produces an ID value and a new state?

**Question 3.** Use `flatMapState(nextId, ...)` to issue two IDs. If the input state is `20`, what must the final value and final state be?

**Question 4.** Distinguish `getState`, `putState`, `modifyState`, and `getsState` by data read/write behavior and result type.

**Question 5.** Why does `brokenFlatMap` in Section 6 violate the Monad laws? Give a counterexample with a state update.

**Question 6.** A `State` returning `Result` fails in the second step. Why does the final state not necessarily revert to the initial state automatically?

**Question 7.** Is using `Readonly<T>` sufficient to prove `State<S,A>` is pure? Why or why not?

**Question 8.** Two processes concurrently call `issueOne()` with the same `initialIssuer`. Does `State` automatically guarantee two distinct IDs? If the application needs system-wide unique IDs, what else is required?

<details>
<summary>Suggested Answers</summary>

1. It is a computation taking state `S`, returning **value `A`** and **next state `S`**. `A` is the useful output of the step; `S` is the data for the next step to use.
2. `issueOne()` only creates a `State`-typed function. The second call supplies the state to **run** the function and produce the result pair.
3. The two values are `"ID-20"` and `"ID-21"`; the final state is `22`.
4. `get` reads all of `S`; `put` sets `S`; `modify` applies an `S→S` function; `gets` reads a value `A` derived from `S` without changing state.
5. It runs the next step with `initial` instead of the new state, losing updates. For example, `brokenFlatMap(nextId, of)` fails to preserve the state increment from `10` to `11`, violating right identity.
6. Because `flatMapState` does not understand `Result` or perform rollbacks automatically; the previous step may have already produced a new state. A separate transactional policy must be chosen and implemented.
7. No. `Readonly` is a type-system restriction and does not prevent all reference mutations at runtime, nor block I/O or reading external state.
8. No. The same initial state yields the same result in the pure model. The application needs synchronized access and atomic persistence at the system boundary, depending on consistency requirements.

</details>

## Key Takeaways

- The **State Monad** represents a computation as `S → (A,S)`: the result value and the next state are two explicit pieces of data.
- **`of`** returns a value without altering state; **`map`** transforms the value; **`flatMap`** threads the new state to the next computation and lets the next step depend on the produced value.
- **`get`, `put`, `modify`, and `gets`** are operations for constructing `State` programs from small behaviors.
- The three laws—**left identity, right identity, and associativity**—help reason about and compose `State` computations consistently.
- `State` makes **state explicit**, but **does not automatically create purity, immutability, rollbacks, transactions, or synchronization**; those properties must be designed and verified for the usage context.
