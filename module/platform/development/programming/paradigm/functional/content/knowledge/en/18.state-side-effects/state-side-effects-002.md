# Separating Business Results from Updated State

A withdrawal command can produce two very different things: a **withdrawal receipt** to return to the customer and a **new balance** to use for the next transaction. If a function only returns the receipt while silently mutating a global balance variable, readers must know the call history to predict the outcome. If a function only returns the new balance, business details such as the confirmation code and the actual withdrawn amount may get mixed into the storage model. **Separating the business result from the updated state** makes both roles explicit.

In **Functional Programming**, we can represent a processing step with a pure function:

\[
\operatorname{step}: S \longrightarrow (A,S).
\]

Here, \(S\) is the **state type**, and \(A\) is the **business result type**. The function takes the **previous state** and returns **a pair containing the result and the next state**; by itself, it does not need to mutate external data.

~~~text
                 step(command)
  State S0 ------------------------> (Result A, State S1)
     |                                        |
     |        do not mutate S0                |
     +------------------------------- S0 remains intact

Application layer:
  receive command -> read S0 -> compute (A, S1) -> save S1 -> return A
~~~

This lesson belongs to the **State and Side Effects** chapter in the **FUNCTIONAL_PROGRAMMING** module. The content connects **pure functions**, **immutable data**, **higher-order functions**, **composition**, the **State/Monad** model, and the trade-offs of bringing this approach into real-world systems.

After this lesson, you will be able to:

- Clearly distinguish **the result returned for business use**, **the state for processing the next step**, and **side effects that alter the outside world**.
- Write and compose `S -> (A, S)` steps without mutating input data.
- Explain how `State` and `StateT` model state-threading computation flows.
- Design error handling without accidentally persisting the state of a failed operation.
- Recognize the limits of pure models regarding **I/O, transactions, concurrency, retries**, and **consistency**.

## 1. Three Concepts to Separate from the Start

Suppose a shopping cart system receives a command to **add two items**. After this command, there may be:

1. **Business result:** `AddedItem(productId, quantity)` or the number of lines added; this is what the caller needs to know about the operation.
2. **New state:** the cart with updated quantities, updated total, and new version; this is the data needed to process subsequent commands.
3. **Side effect:** writing the cart to the database, emitting events, sending emails, or updating a cache; these are observable changes outside the computation.

These three things may be related, but they are **not identical**.

| Component | Answers the question | Examples |
| --- | --- | --- |
| Business result `A` | **What did the command just do?** | Receipt, order ID, calculated amount, confirmation message |
| Next state `S'` | **From what state will the system continue?** | New balance, new cart, new counter |
| Side effect | **What changed in the outside world?** | DB write, API call, log output, notification sent |

A function can **compute a new state** without persisting it itself. This is a crucial point: **a state value in memory** is not the same as committing a transaction to a data store.

## 2. The Imperative Approach: State Mutated Implicitly

A TypeScript example using an external variable and mutating it directly:

~~~typescript
let balanceCents = 10_000n;

function withdrawMutable(amountCents: bigint): string {
  if (amountCents <= 0n) return "Invalid amount";
  if (amountCents > balanceCents) return "Insufficient balance";

  balanceCents -= amountCents;
  return "Withdrawal succeeded";
}

console.log(withdrawMutable(3_000n)); // "Withdrawal succeeded"
console.log(balanceCents);            // 7000n
~~~

`withdrawMutable` depends on a global variable and modifies it. Given the same `amountCents`, the result can differ because a prior call changed the balance. A test must reset the external variable or carefully control call order.

The issue is not that **every assignment is bad**. Using a local variable inside a function does not automatically give the function external side effects. The issue is **state changing without being reflected in the function interface**, which makes reasoning about sequences of operations harder.

Especially when state is shared across multiple requests, implicit mutations increase the risk of **race conditions**, lost updates, and hard-to-reproduce bugs. Switching to immutable values helps test business logic, but **does not by itself solve data-store concurrency**; this distinction will be covered at the end of the lesson.

## 3. The Pure Model: State In, Pair of Result and State Out

Let us redesign this as a function taking the current balance and the withdrawal amount:

~~~typescript
type Withdrawal = Readonly<{
  amountCents: bigint;
  remainingCents: bigint;
}>;

type WithdrawalStep = Readonly<{
  result: Withdrawal;
  nextBalanceCents: bigint;
}>;

function withdraw(
  currentBalanceCents: bigint,
  amountCents: bigint
): WithdrawalStep {
  const nextBalanceCents = currentBalanceCents - amountCents;

  return {
    result: {
      amountCents,
      remainingCents: nextBalanceCents
    },
    nextBalanceCents
  };
}

const before = 10_000n;
const step = withdraw(before, 3_000n);

console.log(step.result);
// { amountCents: 3000n, remainingCents: 7000n }

console.log(step.nextBalanceCents); // 7000n
console.log(before);                // 10000n, unchanged
~~~

This snippet **only illustrates the mechanism of separating result and state**. It does not validate positive withdrawal amounts or sufficient balance yet, so it is not a complete business withdrawal function. Input validation and errors will be added in a later section.

The new function has important characteristics:

- Given the same **input state and command**, it returns the same result.
- It does not mutate the input state; `before` remains `10000n`.
- The caller can use `step.result` for display and `step.nextBalanceCents` as the state for the next step.
- Deciding **whether to persist the new state** is a separate responsibility; calling the function does not mean data has been written.

Mathematically, when the command `C` is also an input, the full signature is:

\[
\operatorname{transition}: (S,C)\rightarrow (A,S).
\]

If failure needs to be represented:

\[
\operatorname{transition}: (S,C)\rightarrow
\operatorname{Either}(E,(A,S)).
\]

**Only on success** is a new result/state pair proposed; the error branch holds information about the cause of failure.

## 4. Product of Two Types: Why Use the Pair `(A, S)`?

In type theory, the pair `(A, S)` is a **product type**: a value containing **both `A` and `S`**. It differs from a **sum type** like `Either E A`, which represents **one of several alternatives**.

| Type | Meaning |
| --- | --- |
| `(A, S)` | Has both result `A` and new state `S` at the same time |
| `Either E (A, S)` | Either error `E`, or both result `A` and new state `S` |
| `(Either E A, S)` | Always has new state `S`, while the result may be success or error |

The last two types **do not share the same failure policy**. With `Either E (A, S)`, returning `Left` gives the caller no `S'` from that function. With `(Either E A, S)`, the caller **still receives a state** in the error branch. This is a semantic choice, not merely a preference for where to place parentheses.

For example:

~~~text
Either Error (Receipt, Account)
  Left error                   -- no new Account returned
  Right (receipt, nextAccount) -- both values present

(Either Error Receipt, Account)
  (Left error, nextAccount)    -- even on error, a new Account exists
~~~

When designing business logic, decide explicitly: **is a failed operation allowed to modify internal state?** For example, a wrong command might increment a failed-login counter, whereas a rejected withdrawal **must not automatically deduct money**. This distinction should be expressed via types or a clearly documented state-transition policy.

## 5. Complete Example: Withdrawal with Business Validation

Let us expand the example into a pure function with success/failure branches:

~~~typescript
type Account = Readonly<{
  id: string;
  balanceCents: bigint;
  version: number;
}>;

type Receipt = Readonly<{
  accountId: string;
  withdrawnCents: bigint;
  remainingCents: bigint;
}>;

type WithdrawalError =
  | Readonly<{ kind: "invalid-amount" }>
  | Readonly<{
      kind: "insufficient-funds";
      availableCents: bigint;
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type TransitionSuccess = Readonly<{
  result: Receipt;
  nextState: Account;
}>;

function withdrawAccount(
  account: Account,
  amountCents: bigint
): Result<TransitionSuccess, WithdrawalError> {
  if (amountCents <= 0n) {
    return { ok: false, error: { kind: "invalid-amount" } };
  }

  if (account.balanceCents < amountCents) {
    return {
      ok: false,
      error: {
        kind: "insufficient-funds",
        availableCents: account.balanceCents
      }
    };
  }

  const remainingCents = account.balanceCents - amountCents;

  const nextState: Account = {
    ...account,
    balanceCents: remainingCents,
    version: account.version + 1
  };

  const result: Receipt = {
    accountId: account.id,
    withdrawnCents: amountCents,
    remainingCents
  };

  return { ok: true, value: { result, nextState } };
}
~~~

Usage:

~~~typescript
const original: Account = {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
};

const accepted = withdrawAccount(original, 3_000n);
// {
//   ok: true,
//   value: {
//     result: {
//       accountId: "wallet-1",
//       withdrawnCents: 3000n,
//       remainingCents: 7000n
//     },
//     nextState: {
//       id: "wallet-1",
//       balanceCents: 7000n,
//       version: 4
//     }
//   }
// }

const declined = withdrawAccount(original, 12_000n);
// {
//   ok: false,
//   error: {
//     kind: "insufficient-funds",
//     availableCents: 10000n
//   }
// }

console.log(original.balanceCents); // 10000n
console.log(original.version);      // 3
~~~

**Key takeaway:** `result` is **the business confirmation the caller can use**, while `nextState` is **the proposed state value for subsequent processing**. This function does not claim that the withdrawal has been **committed in the database**; it has only **computed a valid state transition from the input snapshot**.

In practice, a real payment system requires stronger rules, such as duplicate-transaction prevention, an immutable ledger, authorization checks, and transactional atomicity. This example primarily illustrates the value model; **it should not be used directly as a real payment system**.

### 5.1. Why Can Result and State Share Some Fields?

`remainingCents` appears in both `Receipt` and `Account`, but that **does not mean** the two objects should be merged into one:

- The receipt is a **business record**, which may be displayed or archived as evidence.
- `Account` is **operational state**, which may have internal fields that should not be exposed to the caller.
- After another transaction, the current balance may change; the old receipt still describes **the balance immediately after the old transaction**.

Separating the two types allows changing how state is stored without forcing the user-facing API to depend completely on the storage model.

## 6. Composing Two State Transition Steps

When there are multiple commands, **the new state from the previous step** becomes **the input state of the next step**:

~~~text
S0 --step1--> (A1, S1)
                 |
                 +---- S1 --step2--> (A2, S2)

Final result: (A2, S2)
Result A1 can be retained separately if business logic needs the full history.
~~~

A small, error-free example to see the rule clearly:

~~~typescript
type Step<S, A> = (state: S) => Readonly<{
  value: A;
  nextState: S;
}>;

const increase: Step<number, number> = (state) => ({
  value: state + 1,   // business result of this step
  nextState: state + 1
});

const double: Step<number, string> = (state) => ({
  value: `Doubled ${state}`,
  nextState: state * 2
});

function chainSteps<S, A, B>(
  first: Step<S, A>,
  next: (value: A) => Step<S, B>
): Step<S, B> {
  return (state0) => {
    const step1 = first(state0);
    return next(step1.value)(step1.nextState);
  };
}

const workflow = chainSteps(increase, (_number) => double);
console.log(workflow(3));
// { value: "Doubled 4", nextState: 8 }
~~~

`chainSteps` follows the exact rule:

1. Run `first` on `S0`, obtaining `(A1, S1)`.
2. Use result `A1` to choose the next step if needed.
3. Run the next step on **S1**, not S0.
4. Return `(A2, S2)` without needing a global state variable.

In the example, the callback ignores `_number` because the second step is fixed. However, the callback can depend on the business value of the first step, making this pattern **a form of `bind` for state-threading computations**.

### 6.1. If You Want to Keep Both Business Results

Not every `bind` chain has to discard previous results. We can **bundle the earlier result into the final result**:

~~~typescript
function bothSteps<S, A, B>(
  first: Step<S, A>,
  second: Step<S, B>
): Step<S, readonly [A, B]> {
  return (initial) => {
    const a = first(initial);
    const b = second(a.nextState);
    return {
      value: [a.value, b.value] as const,
      nextState: b.nextState
    };
  };
}

console.log(bothSteps(increase, double)(3));
// { value: [4, "Doubled 4"], nextState: 8 }
~~~

**Which results to retain is a business decision**, while threading state between steps is a rule of composition.

## 7. The State Model in Haskell

In FP, there is a very familiar notation:

\[
\operatorname{State}\;s\;a \approx s\rightarrow(a,s).
\]

This is the model of a stateful computation: when supplied with an initial state `s`, it returns a **business value of type `a`** and a **final state of type `s`**.

A minimal data type can be defined as:

~~~haskell
newtype SimpleState s a =
  SimpleState { runSimpleState :: s -> (a, s) }
~~~

In Haskell application code, `State` from the `mtl` or `transformers` library is commonly used. Example with `Control.Monad.State.Strict`:

~~~haskell
import Control.Monad.State.Strict (State, get, put, runState)

incrementAndReturnOld :: State Int Int
incrementAndReturnOld = do
  old <- get
  put (old + 1)
  pure old

example :: (Int, Int)
example = runState incrementAndReturnOld 10
-- (10,11)
~~~

In `example`:

- `10` is the **initial state**.
- The returned value `10` is the **business result**: the count *before* incrementing.
- The final state `11` is the **count after incrementing**.

If we change the problem to return the new number:

~~~haskell
incrementAndReturnNew :: State Int Int
incrementAndReturnNew = do
  old <- get
  let next = old + 1
  put next
  pure next

runState incrementAndReturnNew 10
-- (11,11)
~~~

Both computations update the **state threaded through the State model**, yet choose **different business results**. Nothing forces `a` to equal `s`.

### 7.1. What Do `get`, `put`, and `modify` Mean?

In `State`:

~~~haskell
get    :: State s s
put    :: s -> State s ()
modify :: (s -> s) -> State s ()
~~~

`get` describes a computation returning the current state; `put` describes a computation **replacing the threaded state inside the computation** with a new state; `modify` transforms the state using a function. `State` **does not mutate a global variable or database** just because a function is named `put`.

~~~haskell
import Control.Monad.State.Strict
  (State, get, modify, runState)

takeTicket :: State Int String
takeTicket = do
  current <- get
  modify (+1)
  pure ("TICKET-" ++ show current)

runState takeTicket 100
-- ("TICKET-100",101)
~~~

The ticket example illustrates the separation: **the ticket code** is the business result, while **the next counter** is the threaded state. If unique ticket codes must be issued in a real distributed system, there must be an **atomic and durable allocation mechanism** at the boundary; `runState` in memory alone does not guarantee uniqueness across processes.

## 8. `State` Is a Monad: `bind` Threads State in Order

`State s` can be a Monad because it knows how to sequence two `s -> (a,s)` computations where the second step needs the value from the first.

Conceptual rules:

~~~text
runState (pure x) s0
    = (x, s0)

runState (m >>= f) s0:
    (a, s1) = runState m s0
    (b, s2) = runState (f a) s1
    result  = (b, s2)
~~~

This diagram shows that `pure` **does not change the state**; `>>=` passes **`s1` from the previous step** into the next step. This differs from having the programmer manually manage a mutable state variable shared across all functions.

### 8.1. Composition in `do` Notation

~~~haskell
import Control.Monad.State.Strict
  (State, get, put, runState)

issueTwoTickets :: State Int (String, String)
issueTwoTickets = do
  firstNumber <- get
  put (firstNumber + 1)

  secondNumber <- get
  put (secondNumber + 1)

  pure (
    "TICKET-" ++ show firstNumber,
    "TICKET-" ++ show secondNumber
    )

runState issueTwoTickets 100
-- (("TICKET-100","TICKET-101"),102)
~~~

`do` notation is simply structured syntax for chaining Monad steps. In `State`, `get`/`put` describe a **virtual state flow**; `firstNumber`/`secondNumber` are immutable value bindings in their respective scopes, not memory cells being reassigned.

### 8.2. Monad Laws Help Reason About Chaining

The three Monad laws:

~~~text
pure a >>= f         = f a
m >>= pure           = m
(m >>= f) >>= g      = m >>= (\x -> f x >>= g)
~~~

For `State`, equivalence means that when run with the **same initial state**, two expressions produce the **same result and final state** under the semantics of the computation. The associativity law allows **regrouping chained operations** without swapping the order of state transitions.

Do not confuse this with associativity of floating-point addition in a reducer; that is a different algebraic law with its own assumptions.

## 9. Why Must Result and State Sometimes Have Different Types?

An inventory system:

~~~text
State S:
  { items: Map<ProductId, Quantity>, version: Number }

Business result A:
  { accepted: Bool, movedQuantity: Quantity, requestId: Id }
~~~

A stock-transfer command may **return a transfer slip** to the caller while still needing to store **the entire updated inventory table**. The user does not need to see every product in the warehouse to confirm one transfer; nor should they be able to arbitrarily set the entire state from data in the slip.

Other examples:

| Problem | Result `A` | State `S'` |
| --- | --- | --- |
| Sequence generation | Newly issued sequence number | Next number to be issued |
| Order placement | Receipt or new order | Cart and inventory after reservation |
| Game play | Reward or action message | Updated map, score, and turn |
| Parsing | An AST node just read | New cursor position and parser state |
| Workflow execution | Routing decision | Progress state after step execution |
| Pure PRNG | Generated pseudo-random value | New generator seed/state |

The pseudo-random number example is especially useful for grasping the idea: a function **does not need to call a global random source**, instead taking a seed and returning `(sample, nextSeed)`. Given the seed and algorithm, the result is **reproducible**. However, a seed in an ordinary PRNG example **does not replace** a cryptographic random source needed for security keys or tokens.

## 10. Pitfalls When Using Mutable Objects

Changing only the return signature to `(A,S)` is **not enough** for purity if `S'` is the old object mutated in place.

~~~typescript
type Counter = { count: number };

function wrongStep(state: Counter) {
  state.count += 1; // mutates external state
  return {
    value: state.count,
    nextState: state
  };
}

const originalCounter = { count: 10 };
const output = wrongStep(originalCounter);
console.log(originalCounter.count); // 11: input was mutated
console.log(output.nextState === originalCounter); // true
~~~

Fix by **creating a new value**:

~~~typescript
type ImmutableCounter = Readonly<{ count: number }>;

function correctStep(state: ImmutableCounter) {
  const nextState: ImmutableCounter = {
    count: state.count + 1
  };

  return {
    value: nextState.count,
    nextState
  };
}

const beforeCounter: ImmutableCounter = { count: 10 };
const afterCounter = correctStep(beforeCounter);

console.log(beforeCounter.count);       // 10
console.log(afterCounter.nextState.count); // 11
~~~

`Readonly` helps TypeScript catch certain direct mutations at **type-check time**, but **does not automatically guarantee deep immutability at runtime**. For objects containing arrays, `Map`, or nested objects, watch out for shared references:

~~~typescript
type Basket = Readonly<{
  items: readonly string[];
}>;

function addItem(basket: Basket, item: string): Basket {
  return {
    ...basket,
    items: [...basket.items, item]
  };
}
~~~

The function returns a new array and leaves the original array untouched. If copying an entire large state on every update incurs significant cost, consider **persistent data structures** or structural updates that share unchanged parts while preserving immutability semantics.

## 11. From Pure Step to Persistence: Functional Core, Imperative Shell

The pure state-transition model does not mean a real application **cannot write to a database**. The goal is to **place writes at a clear boundary**, after business logic has been computed and validated.

A typical processing flow:

~~~text
        API / Command Handler
                |
                v
       Load state from DB
                |
                v
      Run pure transition function
           /           \
         error        success
          |             |
          v             v
   Return typed error  (A, S')
                        |
                        v
                 Check version /
                 save S' in transaction
                      /       \
                   error     success
                    |           |
                    v           v
           return system     return A
               error       + emit event
                           per policy
~~~

**Before commit**, `A` is usually only a **proposed result**. If saving `S'` fails, you should not confirm that the transaction completed just because the pure transition function computed a receipt.

### 11.1. Separating the Business Layer and I/O Layer

Suppose we have a repository with the contract:

~~~typescript
interface AccountRepository {
  load(id: string): Promise<Account | null>;

  saveIfVersionMatches(
    expectedVersion: number,
    nextState: Account
  ): Promise<boolean>;
}
~~~

`load` and `saveIfVersionMatches` are **effectful operations**. We can write the handler:

~~~typescript
type WithdrawOutcome =
  | Readonly<{ ok: true; receipt: Receipt }>
  | Readonly<{ ok: false; reason: string }>;

async function executeWithdrawal(
  repository: AccountRepository,
  accountId: string,
  amountCents: bigint
): Promise<WithdrawOutcome> {
  const before = await repository.load(accountId);
  if (before === null) {
    return { ok: false, reason: "account-not-found" };
  }

  const decision = withdrawAccount(before, amountCents);
  if (!decision.ok) {
    return { ok: false, reason: decision.error.kind };
  }

  const saved = await repository.saveIfVersionMatches(
    before.version,
    decision.value.nextState
  );
  if (!saved) {
    return { ok: false, reason: "version-conflict" };
  }

  return { ok: true, receipt: decision.value.result };
}
~~~

This example only illustrates the **layer-separation principle**:

- `withdrawAccount` is the **functional core**: same inputs yield the same decision.
- `executeWithdrawal` is the **imperative shell**: loads/saves data, decides when to return results to the outside.
- `saveIfVersionMatches` must be implemented so that **version checking and updating are atomic** at the storage layer; a well-named method that performs two separate operations can still suffer from race conditions.
- Exceptions from `load`/`saveIfVersionMatches` are not caught in this example; a real application needs infrastructure error policies, retries, timeouts, and monitoring.

**Do not treat this code as a complete financial transaction implementation.** A real design must handle idempotency, atomicity across multiple records, outcome confirmation on timeout, and authorization.

## 12. Immutable State Does Not Replace Atomic Transactions

Two concurrent requests can read the same state:

~~~text
DB: balance = 100, version = 7

Request A: load -> S0 (100, v7)
Request B: load -> S0 (100, v7)

A: withdraw 70 -> proposes S_A = (30, v8)
B: withdraw 70 -> proposes S_B = (30, v8)

If both overwrite without control:
  A may report success and B also report success
  while the DB only records one balance deduction
~~~

Both state transition functions can be **pure** and **not mutate shared objects**, yet the system is still wrong because **both callers used an old snapshot**. Solutions may include:

- **Optimistic concurrency control:** save only if `version` still matches; otherwise handle the conflict or reload and re-evaluate business rules.
- **Appropriate transactions/locks** to check and update within an atomic scope.
- **Idempotency keys** to handle repeated commands when responses are lost.
- **Event logs/ledgers** or dedicated accounting mechanisms when high correctness is required.

Being able to **re-run** the pure transition on a fresh snapshot is an advantage: the logic can be invoked again with new inputs without generating I/O inside the function itself. However, a withdrawal command might no longer be valid on the new state; **never assume a retry will always succeed**.

### 12.1. Committing and Emitting Events Are Also Two Separate Things

If saving `S'` succeeds but emitting an event fails, downstream consumers may miss the update. Conversely, if an event is emitted first and saving fails, the system may announce a change that was never committed.

A commonly considered design is the **transactional outbox**: write the new state and an outbox event record **in the same transaction**, then have a separate process publish events afterward. This technique does not automatically provide end-to-end exactly-once delivery; consumers should still handle duplicates appropriately.

Business result `A` and domain events need not be identical. `A` answers the current request; a **domain event** records a business fact confirmed by system rules, such as `FundsWithdrawn`.

## 13. On Failure: Should a New State Be Returned or Not?

This is a harder decision than using `Result` instead of `throw`. Consider two output types:

~~~text
Form 1:  S -> Either Error (A, S)
Form 2:  S -> (Either Error A, S)
~~~

**Form 1** fits when a failed operation **provides no new state to commit**. For example, an overdrawn withdrawal command: the caller receives `InsufficientFunds`, not an `Account` that was deducted.

**Form 2** can fit when a business error still **requires updating an allowed state**, such as incrementing a failed-authentication counter. For example:

~~~typescript
type LoginState = Readonly<{
  failedAttempts: number;
}>;

type LoginResult =
  | Readonly<{ ok: true; message: string }>
  | Readonly<{ ok: false; error: "wrong-password" }>;

function recordAttempt(
  state: LoginState,
  passwordMatches: boolean
): Readonly<{ result: LoginResult; nextState: LoginState }> {
  if (passwordMatches) {
    return {
      result: { ok: true, message: "Login valid" },
      nextState: { failedAttempts: 0 }
    };
  }

  return {
    result: { ok: false, error: "wrong-password" },
    nextState: { failedAttempts: state.failedAttempts + 1 }
  };
}
~~~

Even when the business result is **failure**, the counter state changes according to **business rules**. Therefore, one cannot say every error should roll back all state; we must distinguish **which state is allowed to change on the failure path**.

### 13.1. Effect of Composition Order in StateT/ExceptT

In Haskell, monad transformers can express both contracts:

~~~text
StateT s (Either e) a
  when run with s
  -> Either e (a, s)

ExceptT e (State s) a
  when run with s
  -> (Either e a, s)
~~~

These are the **conceptual signatures after running the wrapper layers**. The first form returns no new state on the `Left` branch; the second still produces a state after evaluation, even when the result is `Left`.

**Note:** choosing the transformer order only determines **the state-result semantics of the modeled computation**. It **does not automatically create a database rollback**, nor undo sent emails or executed HTTP calls. I/O actions require separate transaction boundaries or compensation mechanisms.

## 14. Business Results and Events: When to Use Event Sourcing?

Some systems choose to store a **sequence of business events** rather than only storing the final state snapshot. This can be modeled as:

\[
\operatorname{decide}: (S,C)\rightarrow \operatorname{Either}(E,(A,[Event])),
\]

and:

\[
\operatorname{evolve}: (S,Event)\rightarrow S.
\]

In this design:

- `decide` validates the command against the current state and produces **the business result and proposed events**.
- `evolve` transforms the state by **applying an event**.
- Infrastructure is responsible for **atomic event writes**, version control, duplicate handling, and rebuilding state when needed.

Example:

~~~text
S0: stock 10
Command: reserve 3 items

decide(S0, Reserve(3))
  -> (ReservationAccepted, [StockReserved(3)])

evolve(S0, StockReserved(3))
  -> S1: available stock 7
~~~

With event sourcing, `A` and events can have different meanings: `A` serves as the command response; events serve to record accepted historical facts and reconstruct state. **Not every application needs event sourcing**; using immutable state and pure transition functions is already beneficial even when storing regular snapshots.

An important note: **a proposed event is not yet a committed event**. Only when the event store accepts the write under consistency checks may the application treat those events as having occurred.

## 15. Testing State Transition Functions

The explicit `(A, S')` design enables testing **both result and state**, without mocking a database when testing business logic.

TypeScript example:

~~~typescript
import assert from "node:assert/strict";

const account: Account = {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
};

const accepted = withdrawAccount(account, 3_000n);
assert.equal(accepted.ok, true);

if (accepted.ok) {
  assert.deepEqual(accepted.value.result, {
    accountId: "wallet-1",
    withdrawnCents: 3_000n,
    remainingCents: 7_000n
  });

  assert.deepEqual(accepted.value.nextState, {
    id: "wallet-1",
    balanceCents: 7_000n,
    version: 4
  });
}

assert.deepEqual(account, {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
});

const rejected = withdrawAccount(account, 12_000n);
assert.deepEqual(rejected, {
  ok: false,
  error: {
    kind: "insufficient-funds",
    availableCents: 10_000n
  }
});
~~~

### 15.1. Invariants Worth Testing

For a successful withdrawal command with a valid amount:

1. **Do not mutate initial state**: `account` remains unchanged.
2. **Preserve monetary conservation**: previous balance equals withdrawn amount plus next balance.
3. **Non-negative**: `nextBalanceCents >= 0n`.
4. **Receipt matches new state**: `receipt.remainingCents === nextState.balanceCents`.
5. **Version updated per policy**: `nextState.version === previous.version + 1`.
6. **Failure case** does not return a `nextState` to commit.

Note that these invariants hold only within the **valid data domain** defined by the contract, such as non-negative initial balance and version within safe bounds. Using `bigint` provides exact integer arithmetic, but does not by itself verify that initial snapshot data is always valid.

### 15.2. Testing the I/O Layer Separately

The `executeWithdrawal` handler requires **different** tests from the pure function:

- Repository does not find the account.
- `saveIfVersionMatches` returns `false` due to version conflict.
- Connection errors or timeouts from the database.
- Does not report success if saving state has not completed.
- Does not emit duplicate events or falsely confirm on retry.

Separating the two layers makes business logic tests **fast, deterministic, and environment-independent**, while the I/O part is tested using repository fakes or an integration environment.

## 16. Performance, Laziness, and Managing Large State

Immutable state does not mean every update must copy the entire data tree. With data structures capable of sharing unchanged parts, many state versions can safely share branches.

However, keeping a long history has a cost:

~~~text
S0 -> S1 -> S2 -> S3 -> ... -> Sn
~~~

If **every** `Si` is retained, memory can grow with the number of versions and the size of changes; keeping only `Sn` usually requires less memory. Structural sharing does not automatically guarantee constant cost, especially when child objects remain mutable.

**Lazy evaluation** can defer creating or evaluating state until a consumer needs it. In Haskell, a chain of lazy updates can accumulate unevaluated expressions (**thunks**), so strict versions of `State` or strict data structures may suit large states better. However, strictness does not replace memory-bounding design.

When running a `State` pipeline over millions of events:

- Check whether the state grows in size at each step.
- Retain intermediate history only when needed for observation, auditing, or recovery.
- Measure allocation, copying, and garbage collection costs.
- Set bounds on loops, event streams, and I/O buffers.

Purity helps decouple optimizing **how state is represented** from business logic, though it does not automatically make every algorithm fast.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Returning `(A,S)` means the database has been updated." | It only produces a **new state value**; committing is a separate side effect. |
| "The business result is the new state." | `A` and `S` play different roles, even if they share some fields. |
| "Using `Readonly` guarantees no mutation." | TypeScript `Readonly` is a type check and mostly shallow; avoid mutating nested references at runtime. |
| "Pure functions eliminate all concurrency issues." | Two requests can still compute from a stale snapshot; persistence requires atomic control. |
| "The `State` Monad definitely has side effects." | `State s a` can simply be a pure function `s -> (a,s)`. |
| "`put` in State writes to shared memory." | `put` changes the **logical threaded state**, not a DB or global variable. |
| "If a command fails, all state must stay unchanged." | Some business rules require incrementing an error counter, logging a trace, or updating allowed state. |
| "Having `Either` automatically rolls back all performed changes." | `Either` only represents a value; external effects require transactions or compensation. |
| "If transition succeeds, we can immediately notify the customer." | For operations requiring durable storage, confirm successful commit first. |
| "`bind` allows reordering updates." | The associativity law changes grouping, **not the execution order** of dependent steps. |
| "Event sourcing is just saving all state snapshots." | Event sourcing stores accepted business events; snapshots are only a supporting technique. |
| "Immutability always hurts performance." | Cost depends on data structures, memory sharing, and consumption patterns. |

## 18. Practice Exercises with Solutions

### Exercise 1 — Distinguishing `A` and `S`

A ticket-issuing system uses an initial counter `200`. When issuing a ticket, it returns `"TICKET-200"` and the next counter `201`. Identify `A` and `S`.

**Solution:** `A` is the issued string `"TICKET-200"`; `S` is the counter, initially `200` and `201` after the step. A pure function can have the form `issueTicket(200) = ("TICKET-200",201)` without updating a database itself.

### Exercise 2 — Checking Two Composed Steps

Given:

~~~text
step1(s) = (s + 1, s + 1)
step2(s) = ("double", s * 2)
~~~

Compute `step1` then `step2` with `s = 3`, where step two uses the new state from step one.

**Solution:** `step1(3) = (4,4)`; then `step2(4) = ("double",8)`. If keeping only the final result, we get `("double",8)`; if keeping both, we get `((4,"double"),8)`. **Do not** run step two on the original state `3`.

### Exercise 3 — Choosing an Error Type

A `reserveStock` command, if the requested quantity exceeds inventory, must **not return a reduced-stock state**. Should we use `Either Error (Receipt, Stock)` or `(Either Error Receipt, Stock)`?

**Hint:** `Either Error (Receipt, Stock)` clearly expresses that **the failure branch has no new state to commit**. However, if business rules require recording a rejection counter in state, a different model or error-specific state policy is needed.

### Exercise 4 — Spotting Input State Mutation

~~~typescript
function addItemWrong(
  state: { items: string[] },
  item: string
) {
  state.items.push(item);
  return { value: item, nextState: state };
}
~~~

Why is this function impure under the immutable state model? Fix it.

**Solution:** `push` mutates the array held by the caller directly. Fixed version:

~~~typescript
function addItemCorrect(
  state: Readonly<{ items: readonly string[] }>,
  item: string
) {
  const nextState = {
    ...state,
    items: [...state.items, item]
  };
  return { value: item, nextState };
}
~~~

A new array is created and the input is untouched. If `item` is a mutable object, an immutability policy for that object itself is also needed.

### Exercise 5 — Concurrent Updates

Balance is `100`; two requests both read `100` and both want to withdraw `70`. Why can both pure computations produce `30`, yet the system must still enforce control at the persistence step?

**Solution:** Both functions see **a prior snapshot of the same version**. If both report success and overwrite `30`, the system has effectively confirmed two withdrawals while recording only one deduction. Version control or an atomic transaction is needed so at most one operation based on that snapshot commits; the other request must be re-evaluated against the new state.

### Exercise 6 — `State` in Haskell

Given:

~~~haskell
import Control.Monad.State.Strict (State, get, put, runState)

step :: State Int String
step = do
  old <- get
  put (old + 2)
  pure ("Before:" ++ show old)
~~~

Evaluate `runState step 10`.

**Answer:** `("Before:10",12)`. The string is the business result; `12` is the final state. The code does not write to files or global variables.

### Exercise 7 — Receipt Before or After Commit?

A pure `decide` function returns `Right (receipt,nextState)`, but the database returns an error when saving `nextState`. Should we reply that the transaction succeeded?

**Solution:** **No.** The pure decision only proves the operation is valid for the inspected snapshot. Durable commit must be confirmed per the system contract before sending a success receipt. If the error occurs at a stage where commit status is unknown (e.g., timeout), use an operation ID and proper verification/idempotency mechanisms rather than guessing failure or success.

## 19. Checklist for Applying This in Software Design

When writing a stateful processing step in Functional Programming style, ask yourself:

1. **What is the input state `S`?** Does it include unrelated data or references that could be implicitly mutated?
2. **What is the business result `A`?** What information does the caller genuinely need to process or display?
3. **What is the new state `S'`?** What invariants must it preserve, and how is it passed to the next step?
4. **How are errors represented?** Should the failure branch return `S'` or not?
5. **Are any side effects hidden in the transition?** Clock reads, random numbers, database calls, or event emissions should enter via input data or an explicit boundary layer.
6. **Is there any shared mutation?** Do both the original object and nested objects remain intact after the call?
7. **Does the step chain pass the new state properly?** Does the next step run on `S1` rather than `S0`?
8. **Has the result been committed?** Are we reporting success before durable persistence?
9. **How are concurrency and retries controlled?** Do optimistic locking, transactions, and idempotency match the contract?
10. **Do tests cover both `A` and `S'`?** Have immutability, error paths, and save conflicts been tested?

Separating **business results** from **updated state** is not about eliminating state from software. It turns state changes into **value transformations that can be read, tested, and composed**, while operations that truly alter the outside world sit at a boundary with clear responsibilities. The `S -> (A,S)` model, along with error-handling variants, the `State` Monad, and immutable data, supports reasoning about business logic; database transactions, monitoring, and concurrency control bring those decisions reliably into real systems.
