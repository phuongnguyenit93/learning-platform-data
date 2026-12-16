# Non-Commutative Operations and the Necessity of Preserving Order

## 1. Why Is Order Part of Program Meaning?

In **Functional Programming**, we typically write programs by **composing pure transformations** instead of mutating shared state directly. That makes it easier to reason about inputs, outputs, and side effects, yet **it does not mean transformations can be swapped arbitrarily**.

For example, starting with `5`, the two operations "add 10" and "multiply by 2" produce different results depending on order:

```text
Add 10 then multiply by 2:    (5 + 10) × 2 = 30
Multiply by 2 then add 10:    (5 × 2) + 10 = 20
```

Each individual operation can be a **pure function**. The difference still exists because **composition order carries information**. This is an algebraic and semantic fact, not necessarily tied to programming bugs or side effects.

This lesson belongs to the **Algebra and Laws** chapter, focusing on **non-commutativity**, distinguishing it from **associativity**, and showing when order must be preserved in `reduce`, function composition, data transformations, event processing, asynchronous programming, and optimization. Foundational concepts such as immutable data, recursion, lazy evaluation, Functor, and Monad are connected where they clarify the correctness of a transformation.

After this lesson, you should be able to explain:

1. Why `a ⋆ b` can differ from `b ⋆ a`, even when `⋆` is a pure operation.
2. Why we can **regroup parentheses** in an associative operation, yet **must not swap element order** if the operation is non-commutative.
3. Why a pipeline of pure functions can change results when reordered.
4. Which conditions allow safe reordering, batching, or parallel execution while preserving the contract.
5. How to represent and test order when designing real-world applications.

## 2. Distinguishing Commutativity, Associativity, and Identity Element

### 2.1. Commutativity

A binary operation `⋆` on a value set `S` is **commutative** when, for all `a, b ∈ S`:

```text
a ⋆ b = b ⋆ a
```

Mathematical examples:

```text
5 + 8 = 8 + 5
4 × 7 = 7 × 4

"ab" ++ "cd" = "abcd"
"cd" ++ "ab" = "cdab"
```

The symbol `++` here denotes **string concatenation**. It is **not commutative**, because reversing operand order yields a different string.

Likewise, subtraction is not commutative:

```text
10 - 3 = 7
3 - 10 = -7
```

When an operation is non-commutative, replacing `a ⋆ b` with `b ⋆ a` is **a change that can corrupt meaning**, unless a specific condition guarantees both sides agree in the case under consideration.

### 2.2. Associativity Does Not Mean Commutativity

An operation is **associative** when:

```text
(a ⋆ b) ⋆ c = a ⋆ (b ⋆ c)
```

Associativity allows **changing parenthesization** while **preserving the order** of `a, b, c`. It does not allow turning `a, b, c` into `b, a, c`.

String concatenation illustrates this clearly:

```text
("A" ++ "B") ++ "C" = "ABC"
"A" ++ ("B" ++ "C") = "ABC"

"B" ++ "A" ++ "C" = "BAC"   // Order has changed.
```

String concatenation is **associative but not commutative**. Similarly, list concatenation and function composition (under extensional equality of pure functions) are generally associative yet non-commutative.

Subtraction is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Three actions must be kept distinct:

| Action | Example | Which law is needed? |
| --- | --- | --- |
| Swap two operands | `a ⋆ b` to `b ⋆ a` | Commutativity |
| Regroup while preserving order | `(a ⋆ b) ⋆ c` to `a ⋆ (b ⋆ c)` | Associativity |
| Replace a group by a summary and combine groups | `fold(A ++ B)` as `fold(A) ⋆ fold(B)` | Associativity, identity element, matching combine operation, and preserving group order |

**Note on real numbers:** Idealized real-number addition is associative, whereas floating-point `number` addition in JavaScript can suffer rounding differences when parenthesization changes. Practical numeric optimizations must account for the number model, overflow, `NaN`, `Infinity`, and precision requirements; never blindly apply idealized real-number laws to arbitrary machine expressions.

### 2.3. Identity Element and Monoid

A value `e` is an **identity element** of `⋆` if:

```text
e ⋆ a = a
a ⋆ e = a
```

When an operation is **associative** and has an **identity element**, we have an algebraic structure called a **monoid**. A monoid **does not have to be commutative**.

| Structure | Operation | Identity | Associative? | Commutative? |
| --- | --- | --- | --- | --- |
| Mathematical integers | Addition | `0` | Yes | Yes |
| Strings | String concatenation | `""` | Yes | No |
| Lists | List concatenation | `[]` | Yes | No |
| Sets | Set union | Empty set | Yes | Yes |
| Functions `A → A` | Composition | Identity function | Yes | No, in general |
| Integers | Subtraction | No suitable two-sided identity | No | No |

*The table refers to the appropriate mathematical structures.* For machine arithmetic, value-range and rounding assumptions must be re-verified.

A **non-commutative monoid** is still very useful: it allows partial aggregation or changing parentheses, as long as element order is never reversed.

## 3. First Example: Joining Strings with `reduce`

Consider a list of processing stages in exact order of appearance:

```ts
const stages = ["validate", "price", "charge"] as const;

const pipelineName = stages.reduce(
  (text, stage) => text === "" ? stage : text + " -> " + stage,
  "",
);

// "validate -> price -> charge"
```

If we reverse the list:

```ts
const reversed = [...stages].reverse();

const reversedName = reversed.reduce(
  (text, stage) => text === "" ? stage : text + " -> " + stage,
  "",
);

// "charge -> price -> validate"
```

We used the same fold, same initial value, and same callback; **changing only input order** produced a different result.

### 3.1. Left Fold and Right Fold Are Not Automatically Equivalent

In TypeScript/JavaScript, `reduce` traverses left-to-right while `reduceRight` traverses right-to-left. Using string concatenation with the same `acc + item` order, traversal direction changes result order:

```ts
const letters = ["A", "B", "C"];

const left = letters.reduce((acc, item) => acc + item, "");
// "ABC"

const fromRight = letters.reduceRight((acc, item) => acc + item, "");
// "CBA"
```

However, `reduceRight` can reproduce the original order by swapping operands inside the callback:

```ts
const sameOrder = letters.reduceRight(
  (acc, item) => item + acc,
  "",
);
// "ABC"
```

Therefore, do not conclude mechanically that `reduceRight` always differs from `reduce`. One must examine **traversal direction**, **operand order inside the accumulator function**, **seed**, and the operation's **algebraic properties**.

### 3.2. The Seed Is Part of the Contract

For string concatenation, `""` is the natural identity element. For lists, `[]` is the identity for concatenation. Using an arbitrary seed alters the result:

```ts
const labels = ["A", "B"];

const withPrefix = labels.reduce(
  (acc, value) => acc + value,
  "PREFIX:",
);
// "PREFIX:AB"
```

This is no longer folding a list under a "pure" concatenation with its identity element, because the seed contains business data. Regrouping may still be valid under a specific argument, but `"PREFIX:"` must not be assumed to act as a neutral identity.

## 4. Function Composition: Associative, Yet Usually Not Commutative

One of the most important examples of a non-commutative operation in Functional Programming is **function composition**.

Given `f: A → B` and `g: B → C`, the composition `g ∘ f` is the function taking `x` and computing `g(f(x))`. The notation reads right-to-left:

```text
(g ∘ f)(x) = g(f(x))
```

Even when both have matching input and output types so they can be swapped, we still generally have:

```text
g ∘ f ≠ f ∘ g
```

### 4.1. Two Pure Functions, Two Different Results

```ts
type Transform = (n: number) => number;

const addTen: Transform = (n) => n + 10;
const double: Transform = (n) => n * 2;

const compose = (
  outer: Transform,
  inner: Transform,
): Transform => (value) => outer(inner(value));

const addThenDouble = compose(double, addTen);
const doubleThenAdd = compose(addTen, double);

addThenDouble(5); // 30
doubleThenAdd(5); // 20
```

Both component functions are pure, use no global variables, and have no side effects. Reversing their order still changes the output. Thus, **purity does not imply commutativity**.

### 4.2. Why Is Function Composition Associative?

For functions with composable types, under extensional equivalence of pure functions:

```text
(h ∘ g) ∘ f
= λx. h(g(f(x)))
= h ∘ (g ∘ f)
```

Parenthesization does not change the order: **f first, g second, h last**. This is the foundation for organizing pipelines into small segments and composing them.

The identity function serves as the identity element:

```ts
const identity: Transform = (n) => n;

compose(identity, addTen)(5); // 15
compose(addTen, identity)(5); // 15
```

For pure functions of the same type `A → A`, composition and the identity function form a monoid under **extensional equivalence**. In JavaScript, newly created wrapper functions may differ in **function object identity** even when producing identical results on every call; thus associativity here is a statement about **function application behavior**, not `Object.is`.

### 4.3. Order in a Function-Composing Reducer

An array of transformations can be folded into a single function:

```ts
const transforms: ReadonlyArray<Transform> = [
  addTen,
  double,
];

const applyLeftToRight = transforms.reduce<Transform>(
  (combined, next) => (value) => next(combined(value)),
  identity,
);

applyLeftToRight(5); // (5 + 10) * 2 = 30
```

Here the accumulator is **a function**, not a number. `next(combined(value))` ensures the next transformation runs after the accumulated transformations.

Changing it to `combined(next(value))` reverses the **application order**. Both versions compile and type-check identically while carrying opposite semantics. This is why descriptive names matter: `applyLeftToRight`, `composeRightToLeft`, or explicit documentation of execution order.

## 5. Data Transformations: Swapping `map` and `filter` Requires Proof

Learners often see pipelines of `map`, `filter`, and `reduce` and want to reorder steps to optimize. This is valid **only when conditions and types are preserved**.

Suppose orders have a status and an amount:

```ts
type Order = Readonly<{
  id: string;
  status: "paid" | "pending";
  amountVnd: number;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", status: "paid",    amountVnd: 100_000 },
  { id: "B", status: "pending", amountVnd: 200_000 },
  { id: "C", status: "paid",    amountVnd: 50_000 },
];
```

To get the **amounts of paid orders**, we can write:

```ts
const paidAmounts = orders
  .filter((order) => order.status === "paid")
  .map((order) => order.amountVnd);

// [100000, 50000]
```

Can we swap this to `map` first and `filter` second? After the `map` step above, only `number` remains; `status` information has been discarded. The following snippet no longer expresses the same problem:

```ts
const wrong = orders
  .map((order) => order.amountVnd)
  .filter((amountVnd) => amountVnd > 0);

// [100000, 200000, 50000] — does not filter by payment status.
```

To reorder, one needs **another transformation that preserves sufficient information** or an equivalent transformed filter predicate. In general, `filter(p).map(f)` does not commute freely with `map(f).filter(q)` unless one proves `q(f(x)) = p(x)` for all relevant `x` and all steps are pure, deterministic, and throw no unexpected errors.

### 5.1. Swapping Two `map` Steps

Two `map` passes can be **fused in their fixed order**, yet not necessarily swapped:

```ts
const prices = [5, 10];

const a = prices.map(addTen).map(double);
// [30, 40]

const b = prices.map(double).map(addTen);
// [20, 30]
```

The Functor law for arrays states:

```text
xs.map(f).map(g) = xs.map(x => g(f(x)))
```

for pure functions' results. This is the **composition law**, not a commutativity law:

```text
xs.map(f).map(g)  ≠  xs.map(g).map(f)
                     in the general case
```

Similarly, when using `flatMap` to chain transformations in a list context, step order affects both **values** and **element order** in the resulting list. The Monad laws govern **grouping and identity**, not swapping business steps arbitrarily.

### 5.2. An Example Where Order Can Be Swapped

There are **specific** operations that commute within a bounded scope. For mathematical integers:

```text
(x + 3) + 7 = (x + 7) + 3
```

Two "add constant" steps can swap on an integer domain free of overflow or effects. This conclusion follows after proving:

```text
add3(add7(x)) = x + 7 + 3
add7(add3(x)) = x + 3 + 7
```

Do not extend this conclusion to "add constant" and "multiply by constant," rounding operations, or operations with errors/side effects. **Being allowed to swap one pair of transformations does not imply every transformation in the same library commutes.**

## 6. Operations with Rounding: Mathematically Valid Does Not Guarantee Business-Correct

In quoting, invoicing, or inventory systems, order can alter results even when individual steps look simple.

Suppose an original price is `101 VND`, discounted by `10%`, and after the discount must be floored to an integer VND. We define:

```ts
const discountTenPercent = (amountVnd: number): number =>
  amountVnd * 0.9;

const floorVnd = (amountVnd: number): number =>
  Math.floor(amountVnd);

const discountThenRound = (price: number) =>
  floorVnd(discountTenPercent(price));

const roundThenDiscount = (price: number) =>
  discountTenPercent(floorVnd(price));

discountThenRound(101); // 90
roundThenDiscount(101); // 90.9
```

The first returns an **integer VND price**, while the second retains a fractional part and violates that contract. Even if rounded again afterward, some inputs may yield the same final number while **intermediate states, numeric types, and rounding points** still differ. Never move `floor` across an arbitrary calculation function.

A clear difference in results using `Math.floor` and multiplication by `1.1`:

```ts
const increaseTenPercent = (x: number) => x * 1.1;

Math.floor(increaseTenPercent(10.5)); // 11
increaseTenPercent(Math.floor(10.5)); // 11 (same value here)

Math.floor(increaseTenPercent(11.5)); // 12
increaseTenPercent(Math.floor(11.5)); // 12.100000000000001 (near 12.1)
```

From a policy standpoint, **whether shipping is calculated before or after discount**, **whether coupons apply before or after tax**, and **whether rounding occurs per line item or per order** must all be specified explicitly. Business transformations are not commutative in general; outputs must follow system policy, regulations, and data contracts.

For real money, use smallest-unit integers, safe-integer range checks, or exact decimal types as required; the floating-point values above merely illustrate that **changing order alters semantics**.

## 7. Business Ordering: A Final Result Can Mask Intermediate Failures

More important than a final total is **checking preconditions before updating**. Suppose an e-wallet holds `50,000 VND` and cannot go negative. There are two operations:

- Withdraw `70,000 VND`.
- Deposit `100,000 VND`.

If **withdraw first, deposit second**, the withdrawal must be rejected. If **deposit first, withdraw second**, both operations are valid and the final balance is `80,000 VND`.

Adding integer amounts may commute, yet **operations with precondition checks** do not commute. We must examine the entire state transition function, not just addition and subtraction.

### 7.1. Representing Operations as Immutable Values

```ts
type WalletOperation =
  | Readonly<{ kind: "deposit"; amountVnd: number }>
  | Readonly<{ kind: "withdraw"; amountVnd: number }>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

function applyWalletOperation(
  balanceVnd: number,
  operation: WalletOperation,
): Result<number> {
  if (
    !Number.isSafeInteger(balanceVnd) ||
    balanceVnd < 0 ||
    !Number.isSafeInteger(operation.amountVnd) ||
    operation.amountVnd < 0
  ) {
    return { ok: false, error: "Invalid balance or amount" };
  }

  if (operation.kind === "deposit") {
    const next = balanceVnd + operation.amountVnd;

    if (!Number.isSafeInteger(next)) {
      return { ok: false, error: "Exceeds safe integer range" };
    }
    return { ok: true, value: next };
  }

  if (operation.amountVnd > balanceVnd) {
    return { ok: false, error: "Insufficient balance" };
  }

  return { ok: true, value: balanceVnd - operation.amountVnd };
}
```

`applyWalletOperation` is a **pure function**: given the same `balanceVnd` and `operation`, it returns the same `Result` and mutates no external data. Precondition checks are written transparently as success or error branches.

### 7.2. Folding in Defined Order

```ts
function runWalletOperations(
  initialBalanceVnd: number,
  operations: ReadonlyArray<WalletOperation>,
): Result<number> {
  return operations.reduce<Result<number>>(
    (result, operation) => {
      if (!result.ok) return result;
      return applyWalletOperation(result.value, operation);
    },
    Number.isSafeInteger(initialBalanceVnd) && initialBalanceVnd >= 0
      ? { ok: true, value: initialBalanceVnd }
      : { ok: false, error: "Invalid initial balance" },
  );
}

const withdraw: WalletOperation = {
  kind: "withdraw",
  amountVnd: 70_000,
};

const deposit: WalletOperation = {
  kind: "deposit",
  amountVnd: 100_000,
};

runWalletOperations(50_000, [withdraw, deposit]);
// { ok: false, error: "Insufficient balance" }

runWalletOperations(50_000, [deposit, withdraw]);
// { ok: true, value: 80000 }
```

This reducer **halts state transitions on error** by carrying the error `Result` through remaining elements; `Array.reduce` still invokes the callback on those elements. That is an important difference between **skipping post-error steps** and **stopping loop execution**. If the input is very large and must stop iterating immediately, `for...of` expresses that more clearly.

In a real system, payments and ledger writes also require idempotency keys, authentication, transactional consistency, and concurrency protection. This lesson focuses strictly on the **pure decision model**: proving that the order passed into `runWalletOperations` is part of the business contract.

### 7.3. A Note on Errors and Associativity

Looking only at adding accepted deltas, someone might propose "sum everything first, then check the final balance." That approach misses an **intermediate negative balance**, violating the rule against overdrawing available funds.

Invariants must be checked **after every governed operation**, not just on the final total. This explains why an operation that looks commutative at the arithmetic level can become non-commutative when lifted into state updates with preconditions, errors, and ordering.

## 8. Associativity Permits Batching, Not Reordering

String concatenation and function composition allow flexible grouping because they are **associative**. We can leverage this when batching data while preserving the original order.

### 8.1. Concatenating Elements of Two Batches

Suppose we have a sequence of labels:

```ts
const firstBatch = ["validate", "price"];
const secondBatch = ["charge", "receipt"];

const firstText = firstBatch.join(" -> ");
const secondText = secondBatch.join(" -> ");

const all = [...firstBatch, ...secondBatch].join(" -> ");
// "validate -> price -> charge -> receipt"
```

We can keep each part as an array and join them in order:

```ts
const merged = firstBatch.concat(secondBatch);
// ["validate", "price", "charge", "receipt"]

const reversedBatches = secondBatch.concat(firstBatch);
// ["charge", "receipt", "validate", "price"]
```

`concat` is associative: `(A.concat(B)).concat(C)` has the same sequence of elements as `A.concat(B.concat(C))`. Yet `A.concat(B)` usually **differs** from `B.concat(A)`. Splitting batches for throughput does not permit merging batches in arbitrary completion order when data order carries meaning.

### 8.2. Merging Partial Transition Functions

If each batch represents a chain of pure state transitions, we can summarize each batch as **one function** and compose in batch order:

```ts
type Transition = (n: number) => number;

const add3: Transition = (n) => n + 3;
const times2: Transition = (n) => n * 2;
const minus4: Transition = (n) => n - 4;

function combineInOrder(
  first: Transition,
  second: Transition,
): Transition {
  return (state) => second(first(state));
}

const firstBatchTransform = combineInOrder(add3, times2);
const finalTransform = combineInOrder(firstBatchTransform, minus4);

finalTransform(5); // (5 + 3) * 2 - 4 = 12

const wrongOrder = combineInOrder(minus4, firstBatchTransform);
wrongOrder(5); // ((5 - 4) + 3) * 2 = 8
```

Here `combineInOrder` is **associative under pure-function behavior**, yet non-commutative. It can preserve event order in event sourcing or state-transition pipelines when every step is a total, type-compatible function with no externally observable side effects.

This does **not** mean arbitrary asynchronous processing can be batched safely. If batch outcomes depend on starting balances, per-step errors, I/O, or external constraints, retain sufficient information for proper merging or do not batch.

## 9. Parallel Processing: "Associative" Does Not Mean "Merge Arbitrarily"

In parallel processing, an associative combine lets us reshape the **computation tree** without necessarily changing the result:

```text
Elements preserving source order:  A, B, C, D

Pairwise grouping:
    (A ⋆ B) ⋆ (C ⋆ D)

Alternative tree grouping:
    A ⋆ (B ⋆ (C ⋆ D))

If ⋆ is associative, both give the same result.
```

With a **non-commutative** operation, however, the following can be wrong:

```text
(B ⋆ A) ⋆ (C ⋆ D)  // Swapped positions of A and B.
```

Therefore, if data is split into **ordered** batches, random batch arrival times must not automatically dictate **merge order**.

### 9.1. `Promise.all` Preserves Result Order, Not Effect Order

JavaScript has an important distinction:

```ts
const urls = ["/a", "/b", "/c"];

const results = await Promise.all(
  urls.map((url) => fetch(url)),
);

// results[0] corresponds to "/a"; results[1] to "/b"; ...
```

`Promise.all` returns a result array **in input Promise order**, even when individual Promises settle in a different order. However, requests can still be initiated and processed concurrently. Thus `Promise.all` **does not guarantee server-side effect order**, write order, or transaction completion timing.

Operations such as **reading independent pages** can run in parallel if the contract allows. Operations such as **deducting stock then confirming an order**, **appending versioned events**, **charging then refunding**, or **issuing commands dependent on prior outputs** normally require ordering constraints, transactions, or appropriate synchronization.

### 9.2. Data Dependencies Impose Ordering Constraints

For instance, running `validate` before `charge` is a business dependency. Even if both can be represented as functions, they must not be swapped:

```text
Input data
    ↓
validate
    ↓
price
    ↓
authorizePayment
    ↓
capturePayment
    ↓
persistReceipt
```

Side effects and errors make ordering even more critical. Moving `capturePayment` ahead of `validate` could charge invalid inputs. The design rule is to **make dependencies and preconditions explicit**, and parallelize only steps proved independent or having commutative updates under the required consistency model.

## 10. Ordered Data: Sorting, Grouping, and Event Replay

Some datasets have no inherent business order, whereas for others **order is an essential property**:

- Financial transaction logs.
- Versioned state-change events.
- Document editing commands.
- Authentication and authorization steps.
- Sequences of geometric transformations.
- Device control messages or workflows requiring strict sequencing.

Never equate **received order**, **processed order**, **completion order**, and **business order**. They can diverge across network transport, multiple workers, or retries.

### 10.1. "Set" and "Increment" Events Do Not Commute

Suppose initial state is `5`:

```ts
type CounterEvent =
  | Readonly<{ kind: "set"; value: number }>
  | Readonly<{ kind: "increment"; delta: number }>;

function applyCounter(
  state: number,
  event: CounterEvent,
): number {
  return event.kind === "set"
    ? event.value
    : state + event.delta;
}

const setTen: CounterEvent = { kind: "set", value: 10 };
const addThree: CounterEvent = { kind: "increment", delta: 3 };

const setThenAdd = [setTen, addThree].reduce(applyCounter, 5);
// 13

const addThenSet = [addThree, setTen].reduce(applyCounter, 5);
// 10
```

Even though `increment` alone is just addition, `set` and `increment` do not commute. Hence **event replay** must follow the exact committed event order, typically via aggregate sequence/version numbers or an ordered log mechanism.

Timestamps alone are not necessarily enough: two events can share the same timestamp or clocks across machines can drift. If business rules require a total order, use a reliable sequencing mechanism and rules for duplicates or out-of-order arrivals.

### 10.2. Grouping by Key Must Preserve Order Within Each Group

Suppose events belong to two accounts. Grouping by account enables independent processing **if** no cross-account constraints exist. Within each account, however, the `set -> increment` sequence must remain intact.

```ts
type SequencedEvent = Readonly<{
  accountId: string;
  sequence: number;
  event: CounterEvent;
}>;

function orderedAccountEvents(
  events: ReadonlyArray<SequencedEvent>,
  accountId: string,
): ReadonlyArray<SequencedEvent> {
  return events
    .filter((item) => item.accountId === accountId)
    .sort((a, b) => a.sequence - b.sequence);
}
```

In this example, `filter` creates a new array so `sort` does not mutate `events`. The function only illustrates sorting by `sequence`; it **does not verify** sequence uniqueness, absence of gaps, account validity, or missing/duplicated events. Those checks belong to the system contract.

If two events share the same `sequence`, define a conflict-resolution policy; never let an "accidental" array order decide financial state.

## 11. When Can Steps Be Reordered?

Not every operation is non-commutative. What matters is checking the **exact operation and data domain**.

### 11.1. Cases Where Reordering Is Often Valid

1. **Mathematical integer addition**: `a + b = b + a`.
2. **Set union**: `A ∪ B = B ∪ A` when only set membership matters, not iteration order.
3. **Adding two constants to the same variable**: `addA(addB(x)) = addB(addA(x))` in a numeric domain free of overflow or effects.
4. **Two updates to independent fields**: if each function updates only one field by returning a new state without reading or writing the other field, they can commute with respect to the final state value.

Example with immutable state:

```ts
type Preferences = Readonly<{
  darkMode: boolean;
  fontSize: number;
}>;

const enableDarkMode = (state: Preferences): Preferences => ({
  ...state,
  darkMode: true,
});

const setFontSize = (
  state: Preferences,
): Preferences => ({
  ...state,
  fontSize: 16,
});

const original: Preferences = { darkMode: false, fontSize: 12 };

const a = setFontSize(enableDarkMode(original));
const b = enableDarkMode(setFontSize(original));
// Both a and b have { darkMode: true, fontSize: 16 }.
```

Reason: each operation modifies a single property without depending on the other. If `setFontSize` later picks a different font size based on `darkMode`, that conclusion must be revisited.

### 11.2. Cases That Should Not Be Swapped Arbitrarily

| Pair of operations | Why can order matter? |
| --- | --- |
| `append("A")` and `append("B")` | Strings are ordered; `AB` differs from `BA` |
| `add(10)` and `multiply(2)` | The two compositions do not commute |
| `set(10)` and `increment(3)` | Assigning vs. adding has order-dependent effects |
| `validate` and `charge` | Later step has preconditions and side effects |
| `round` and `applyDiscount` | Rounding can alter the resulting amount |
| Arbitrary `filter` and `map` | Predicate may need information lost or altered by mapping |
| Updating the same field | Can yield different final results or lost updates |
| Writing logs/events | Log order is often observable business information |

The deciding factor is not "both are pure functions" or "both are inside `map`," but **proving the two operations commute under every observation the system must preserve**.

## 12. Connections to Lazy Evaluation, Functor, and Monad

Core functional programming topics all relate to order, each in a different way.

### 12.1. Lazy Evaluation

Lazy evaluation can defer or avoid computing unneeded expressions. For **pure** expressions, deferral often optimizes work while preserving demanded values under the chosen semantics. However, lazy evaluation **does not permit reordering non-commutative operations**.

For instance, a transformation chain `addTen -> double` must still preserve order even if elements are evaluated only on demand. With I/O, forcing time can also affect side effects, errors, and termination.

### 12.2. Functor

The composition law of `map` guarantees we can fuse **two consecutive transformations** into a single transformation with their composition:

```text
map(g, map(f, xs)) = map(g ∘ f, xs)
```

That grants permission to **fuse the expression** while keeping `f` before `g`. It does **not** say `map(g, map(f, xs))` always equals `map(f, map(g, xs))`.

### 12.3. Monad

When each step returns a value in a context (such as `Result` or a list), `flatMap`/`bind` chains dependent steps. The Monad associativity law lets us change **how chained steps are parenthesized**, yet **never reverses** business steps:

```text
(m >>= f) >>= g
   =
m >>= (x => f(x) >>= g)
```

This law preserves the order `m`, `f`, `g`; it does not claim `f` and `g` can be swapped. For a `Result` with errors, reordering can change which error occurs first. For an I/O task, reordering changes which action happens first.

Thus, **associativity** helps structure steps, while **commutativity** governs when steps may be swapped. Both require careful reasoning about data structure and relevant side effects.

## 13. Testing the Laws We Rely On

For a `combine` function, property checks can be written against sample values. First, however, one must know which laws hold in theory.

### 13.1. Checking Associativity and Detecting Non-Commutativity

```ts
const concat = (a: string, b: string): string => a + b;

const associativeLeft = concat(concat("A", "B"), "C");
const associativeRight = concat("A", concat("B", "C"));
// Both are "ABC".

const ab = concat("A", "B"); // "AB"
const ba = concat("B", "A"); // "BA"

// These two expressions MUST differ in the illustrative case:
console.assert(associativeLeft === associativeRight);
console.assert(ab !== ba);
```

These are **illustrative examples**, not a proof for all inputs. *Property-based testing* can generate many datasets and verify:

```text
Associativity:
combine(combine(a, b), c) == combine(a, combine(b, c))

Identity:
combine(e, a) == a
combine(a, e) == a

Commutativity, ONLY if this law has been assumed:
combine(a, b) == combine(b, a)
```

If structures contain objects, compare the **semantics** of result values rather than blindly using `===` on objects with equivalent contents. For floating-point numbers, specify an appropriate tolerance, or use exact integer domains if strict equality is required.

### 13.2. Testing Pipelines with Non-Commutative Inputs

A common mistake is writing tests using only inputs where swapping order **coincidentally yields the same result**. For instance, if the input is `0` or the function is identity, a broken pipeline may still pass tests.

Pick examples that force differences to surface:

```ts
const input = 5;

const expected = double(addTen(input)); // 30
const reordered = addTen(double(input)); // 20

console.assert(expected === 30);
console.assert(reordered !== expected);
```

For business logic, also test:

- Event orderings that produce different final states.
- Validation and update step orderings that produce different errors.
- Ordering within data groups preserved after batching.
- Operations permitted to run in parallel are genuinely independent by contract, even when they finish out of order.
- Empty arrays, seeds, duplicate records, late-arriving data, and rollback/retry cases.

Do not test commutativity for an inherently non-commutative operation; instead, test that **required ordering is preserved**.

## 14. Capstone Exercise: Designing an Event-Processing Pipeline

Suppose a system has integer events of kind `set` and `increment`. Validated data includes stream ID, sequence, and payload:

```ts
type StoredEvent = Readonly<{
  streamId: string;
  sequence: number;
  payload: CounterEvent;
}>;
```

Tasks:

1. Select a `streamId`, filter its events, sort by ascending `sequence`, and detect duplicate sequences.
2. Use a fold to compute from initial state `0` across the stream's events. You may reuse `applyCounter`.
3. Predict the outcomes for `set 10 -> increment 3 -> set 2` and the reversed sequence `set 2 -> increment 3 -> set 10`.
4. Explain why a stream must not be processed by merging events in **worker completion order**.
5. If splitting a stream into contiguous batches, propose how to merge batches while preserving order. Consider using a state-transition function as each batch's summary rather than storing only the batch's final number.
6. List additional information needed before deploying to a real system: sequence authority, duplicate events, missing events, transactions, idempotency, retry policy, and cross-stream constraints.

To self-check step 3:

```text
0 --set(10)--> 10 --increment(3)--> 13 --set(2)--> 2

0 --set(2)-->  2 --increment(3)-->  5 --set(10)--> 10
```

The same operations are used, yet the final results differ due to **non-commutativity**.

### Self-Assessment Questions

1. How does associativity allow changing parenthesization, and why does that not allow reordering elements?
2. Must a monoid be commutative? Give two examples of non-commutative monoids.
3. Why can `map(f).map(g)` be fused into `map(g ∘ f)` yet cannot automatically be swapped to `map(g).map(f)`?
4. Why can withdrawing 70,000 VND before depositing 100,000 VND be rejected, while depositing first then withdrawing succeeds?
5. Where does `Promise.all` preserve return-value order, and which ordering does it not guarantee?
6. What must be preserved when merging multiple batches with an **associative yet non-commutative** operation?
7. Which numeric transformations can rounding prevent from being freely swapped?
8. When can two immutable updates to different fields commute, and what condition invalidates that conclusion?
9. Why should tests for a non-commutative pipeline include cases where two orderings yield different results?
10. Can purity be used to deduce commutativity? Explain using the "add 10" and "multiply by 2" example.

## 15. Principles for Applying This in Software Design

When writing or optimizing a functional-style pipeline, follow this reasoning checklist:

1. **Define what is being computed:** numeric total, ordered string, state, list, error result, or effectful task.
2. **Document ordering contracts:** define business order, pre/postconditions, how concurrent events are resolved, and the source of sequence numbers.
3. **Identify the true algebraic laws:** is combining associative, does it have an identity, and is it genuinely commutative? Over **which data domain** do those laws hold?
4. **Distinguish regrouping from swapping:** reduction trees may be optimized while keeping order; swap elements only if commutativity is proved under all preserved observations.
5. **Isolate side effects:** with pure functions, laws are easier to test. For I/O and errors, preserve committed ordering and matching consistency mechanisms.
6. **Test discriminating cases:** choose inputs where reordering exposes differences; also test empty arrays, errors, machine numbers, and concurrency.

**Key takeaway:** *Associativity* permits changing **grouping**; *commutativity* is needed to change **order**. An operation can easily be **associative yet non-commutative**, such as string concatenation, list concatenation, and function composition. In Functional Programming, understanding this boundary lets you apply `reduce`, composition, Functor/Monad, parallel processing, and event replay faithfully to business meaning, while avoiding refactorings that look shorter yet cause the program to return different results.