# Comparing Imperative and Functional Approaches to Solving a Problem

In programming, the same requirement can be expressed as **a sequence of statements that mutate state** (*imperative* style) or as **data transformations composed from small functions** (*functional* style). Both approaches can produce correct results. The key difference lies in how logic is organized, how state is managed, how side effects are controlled, and how we reason about the program.

This lesson belongs to the **Mental Model** chapter of the **FUNCTIONAL_PROGRAMMING** module. Through a concrete problem, we will connect comparative thinking to foundational concepts: pure functions, immutability, higher-order functions, function composition, and the trade-offs of applying functional style in real-world software.

## 1. The Problem: Aggregating Revenue by Customer

Suppose a system receives a list of payment transactions. Each transaction has an ID, customer, status, and amount. Build a revenue report according to these rules:

1. **Include only transactions with status `paid`.** `pending` and `refunded` transactions do not contribute to revenue in this example.
2. Sum the amounts of valid transactions for each customer.
3. Return a list **sorted descending by total revenue**; if totals are equal, sort customer IDs alphabetically so the output is deterministic.
4. Do not mutate the input list.

The examples are written in **TypeScript**. Money is represented as integer Vietnamese Dong (`VND`) to avoid decimal precision issues while illustrating; assume the data has already been validated and totals remain within JavaScript's safe integer range.

~~~ts
type Payment = Readonly<{
  id: string;
  customerId: string;
  status: "paid" | "pending" | "refunded";
  amountVnd: number;
}>;

type CustomerTotal = Readonly<{
  customerId: string;
  totalVnd: number;
}>;

const payments: readonly Payment[] = [
  { id: "P1", customerId: "Lan",  status: "paid",     amountVnd: 120_000 },
  { id: "P2", customerId: "Minh", status: "pending",  amountVnd: 90_000 },
  { id: "P3", customerId: "Lan",  status: "paid",     amountVnd: 80_000 },
  { id: "P4", customerId: "Minh", status: "paid",     amountVnd: 150_000 },
  { id: "P5", customerId: "Lan",  status: "refunded", amountVnd: 50_000 },
  { id: "P6", customerId: "An",   status: "paid",     amountVnd: 200_000 },
];

// Shared across both solutions.
const compareTotals = (a: CustomerTotal, b: CustomerTotal): number =>
  b.totalVnd - a.totalVnd ||
  a.customerId.localeCompare(b.customerId);
~~~

Expected result:

| Customer | Included Transactions | Total Revenue |
| --- | --- | ---: |
| An | P6 | 200,000 VND |
| Lan | P1, P3 | 200,000 VND |
| Minh | P4 | 150,000 VND |

Note: refund handling here simply **ignores transactions with status `refunded`**. In a real accounting system, a refund might be recorded as a separate negative transaction. In that case, the business rules must be redefined before applying any solution.

## 2. Approach 1 — Imperative Thinking: Controlling Steps and State

The imperative style answers the question: **"What steps must the machine execute, in what order, and what state does each step mutate?"**

~~~ts
function summarizeImperative(
  input: readonly Payment[]
): CustomerTotal[] {
  // Accumulator state exists only inside the function.
  const totals = new Map<string, number>();

  for (const payment of input) {
    if (payment.status !== "paid") {
      continue;
    }

    const previousTotal = totals.get(payment.customerId) ?? 0;
    totals.set(
      payment.customerId,
      previousTotal + payment.amountVnd
    );
  }

  const result: CustomerTotal[] = [];
  for (const [customerId, totalVnd] of totals) {
    result.push({ customerId, totalVnd });
  }

  result.sort(compareTotals);
  return result;
}
~~~

Evolution of the `totals` map on the sample dataset:

| Transaction Under Consideration | Action | `totals` After That Step |
| --- | --- | --- |
| P1: Lan, paid, 120,000 | Add to Lan | Lan: 120,000 |
| P2: Minh, pending | Skip | Lan: 120,000 |
| P3: Lan, paid, 80,000 | Add to Lan | Lan: 200,000 |
| P4: Minh, paid, 150,000 | Add to Minh | Lan: 200,000; Minh: 150,000 |
| P5: Lan, refunded | Skip | Unchanged |
| P6: An, paid, 200,000 | Add to An | Lan: 200,000; Minh: 150,000; An: 200,000 |

After the loop, we convert the `Map` into a list and sort it. This style has the advantage that the update process is shown directly, it is easy to place breakpoints to inspect each iteration, and it typically uses fewer memory allocations on large datasets.

However, as a workflow grows into many steps of filtering, normalizing, grouping, and transforming, the reader must track both **statement order** and **which variables are being mutated**. If an accumulator variable is shared with other code, state mutation can cause hard-to-predict side effects.

In this example, both the `totals` variable and the `result` array are newly created inside the function; they **do not mutate input data** and do not escape before processing completes. Therefore, using a loop and mutating local variables **does not automatically make the function have observable side effects**.

## 3. Approach 2 — Functional Thinking: Composing Transformations

The functional style starts from the question: **"What transformations must the data go through to become the result?"**

We split the process into three transformations:

~~~text
List of transactions
       |
       v
Filter paid transactions
       |
       v
Group and sum revenue by customer
       |
       v
Convert to list and sort
       |
       v
Revenue report
~~~

Each step takes a value and produces a new value. `filter`, `reduce`, and `map` are **higher-order functions**: they take another function as an argument to specify how to filter, accumulate, or map elements.

~~~ts
const isPaidPayment = (payment: Payment): boolean =>
  payment.status === "paid";

// Version using an immutable accumulator.
// Each step returns a new Map without mutating the previous step's Map.
function sumByCustomer(
  input: readonly Payment[]
): ReadonlyMap<string, number> {
  return input.reduce<ReadonlyMap<string, number>>(
    (totals, payment) => {
      const nextTotals = new Map(totals);
      nextTotals.set(
        payment.customerId,
        (totals.get(payment.customerId) ?? 0) +
          payment.amountVnd
      );
      return nextTotals;
    },
    new Map<string, number>()
  );
}

function toSortedSummary(
  totals: ReadonlyMap<string, number>
): CustomerTotal[] {
  return [...totals.entries()]
    .map(([customerId, totalVnd]) => ({
      customerId,
      totalVnd
    }))
    .sort(compareTotals);
}

function summarizeFunctional(
  input: readonly Payment[]
): CustomerTotal[] {
  return toSortedSummary(
    sumByCustomer(input.filter(isPaidPayment))
  );
}
~~~

In `sumByCustomer`, `new Map(totals)` is the key point: it copies the accumulator before adding the new transaction. Thus, each call to the reducer creates an independent value; no step mutates the previous step's value.

The `toSortedSummary` function uses `map` to convert each `[customerId, totalVnd]` pair into a report object. `sort` in JavaScript **mutates the array it receives**, but that array was just newly created by `map`, so none of the caller's data is mutated. In an environment supporting ES2023, we could replace `sort` with `toSorted` to express immutable intent even more clearly.

Composition is visible directly in `summarizeFunctional`:

`input → filter(isPaidPayment) → sumByCustomer → toSortedSummary`.

Readers can examine each function individually and then combine them to understand the entire algorithm. Naming transformations shifts attention from *"which variable is changing?"* to *"what does this step's output mean?"*.

## 4. Verifying Equivalence of the Two Solutions

The same input must produce the same report:

~~~ts
const expected: CustomerTotal[] = [
  { customerId: "An", totalVnd: 200_000 },
  { customerId: "Lan", totalVnd: 200_000 },
  { customerId: "Minh", totalVnd: 150_000 }
];

const imperativeResult = summarizeImperative(payments);
const functionalResult = summarizeFunctional(payments);

console.assert(
  JSON.stringify(imperativeResult) === JSON.stringify(expected),
  "Imperative result does not match expected"
);

console.assert(
  JSON.stringify(functionalResult) === JSON.stringify(expected),
  "Functional result does not match expected"
);
~~~

Both functions implement **the exact same business rules** and both take `readonly Payment[]`. The imperative version updates a private `Map` transaction by transaction; the functional version expresses the transformation chain more clearly and copies the `Map` after each addition step.

Verifying equivalence does not mean the two approaches have the same computational cost. It only confirms that for the tested data, **the observable output behavior is identical**.

## 5. Differences in the Reasoning Model

| Aspect | Imperative Style | Functional Style in the Example |
| --- | --- | --- |
| Primary unit of thought | Statements, loops, execution order | Input data, transformations, output result |
| Revenue accumulation | Mutate local `Map` in place | `reduce` creates a new `Map` at each step |
| Logic presentation | `for`, `if`, `continue`, `set` | `filter`, `reduce`, `map`, function composition |
| Tracing | Track state at each loop iteration | Track inputs/outputs of each function |
| Extending business rules | Add conditions or steps inside the control flow | Add a transformation and compose into the pipeline |
| Point of attention | Who owns and is allowed to mutate state? | Are transformations clear and is copying overhead large? |

### 5.1. Mutation Differs from Side Effects

**Mutation** is modifying an existing value. A **side effect** is an interaction or change observable outside the scope of a pure computation, such as writing a file, updating a database, printing logs, sending a network request, or mutating an object held by calling code.

The two concepts are related but not identical:

- A function can use a mutable `Map` **within its private scope**, while still not changing the caller's state and returning a result determined solely by its inputs.
- A piece of code can use `map` and `filter` syntax yet still have side effects if its callbacks mutate external data.

The following example has the appearance of using `map`, yet the callback mutates a variable outside the function:

~~~ts
let processed = 0;

const ids = payments.map((payment) => {
  processed += 1; // Side effect: mutates state outside the callback.
  return payment.id;
});
~~~

Conversely, both `summarizeImperative` and `summarizeFunctional` above can be regarded as **pure functions at their usage boundary**: they read no external state, do not mutate inputs, and return the same result when called again with the same data. This assumes helper functions such as the comparator also have no side effects.

### 5.2. How Does Immutability Help Reasoning?

When data is not modified after creation, we can rely on intermediate values to reason. For instance, when summing transaction P3, the accumulator before P3 still shows Lan: 120,000; the value after P3 is a different accumulator with Lan: 200,000.

This separation is particularly helpful when there are many processing steps, tests need to be written per step, or multiple parts of the system reference the same data. On the flip side, naively copying a `Map` can consume resources; immutability does not have to be implemented by copying the entire data structure at every step.

### 5.3. Pure Functions and Expression Substitution

For a pure function `f(x)`, under the same execution conditions, we can replace the call `f(x)` with its resulting value without changing the behavior of the rest of the program. That is the intuition behind **referential transparency**.

In this problem, `isPaidPayment(payments[0])` always evaluates to `true`; `sumByCustomer` given the same list of paid transactions always produces the same total-amount mapping by value. Because they do not depend on the clock, network data, or global variables, these transformations are easy to test independently and easy to combine.

## 6. Side Effects Should Sit at the Application Boundary

In practice, transaction data comes from an API or database; the report is displayed or persisted. Those operations are unavoidable side effects. The functional style encourages **separating pure processing** from interaction with the outside world:

~~~ts
async function printRevenueReport(
  loadPayments: () => Promise<readonly Payment[]>
): Promise<void> {
  const loaded = await loadPayments();      // I/O at the boundary.
  const report = summarizeFunctional(loaded); // Pure computation.
  console.table(report);                    // I/O at the boundary.
}
~~~

Thanks to this separation, we can test the computation with fixed data without needing a network or database. `printRevenueReport` still has side effects, but where they occur is clear.

## 7. Trade-offs in Performance and Maintainability

Suppose there are `n` transactions and `k` distinct customers among the paid transactions.

- **The imperative version** uses an in-place mutable `Map`, typically taking around `O(n)` average time for grouping, plus `O(k log k)` for sorting the report.
- **The functional version in this lesson** copies the `Map` after every valid transaction. With many customers, total copying cost can reach `O(n × k)`, in addition to `O(k log k)` for sorting. The copies also create allocation and garbage-collection pressure.

This is a **trade-off of implementing immutability by copying `Map`**, not an inherent limitation of all functional programs. Libraries using *persistent data structures* can share most of the structure across versions. Another pragmatic option is to use a local mutable `Map` inside a pure function and return only an independent result structure, like the imperative version in this lesson.

In software design, both can be combined: **use small functions with clear boundaries to organize logic; use local state mutation when performance requires it**. The evaluation criteria should be correctness, readability, testability, operational cost, and how well side effects are controlled.

## 8. Connections to Deeper Ideas in Functional Programming

The revenue problem primarily uses pure functions, immutability, higher-order functions, and composition. Other concepts in the module are related, though they do not need to be forced into every solution:

- **Recursion:** a way to describe accumulation by calling the function on the remaining data. In JavaScript, overly deep recursion can overflow the stack; `reduce` is usually more convenient for ordinary lists.
- **Lazy evaluation:** processes elements only on demand. `Array.filter`, `Array.map`, and `Array.reduce` in the example all evaluate **eagerly**; an iterator- or generator-based pipeline can defer processing, which is useful when data is huge or early termination is possible.
- **Functor:** models mapping a value inside a context while preserving the context's structure; `Array.map` is a familiar example.
- **Monad:** adds a way to chain computations that produce values already inside a context; for arrays, `flatMap` can express one element producing multiple elements and then flattening the result. This concept is particularly useful when learning how to compose computations that can fail, are asynchronous, or carry context.

These concepts broaden how we reason about data flow and side effects, yet **writing lots of `map`/`reduce` is not enough to conclude a design is good or completely pure**.

## 9. Self-Check Exercises

1. If we add the transaction `{ id: "P7", customerId: "Minh", status: "paid", amountVnd: 70_000 }`, what order will the new report have? Explain why.
2. If a callback in `filter` also logs to the console, is the pipeline still completely pure? Must the revenue result necessarily be wrong?
3. If the dataset grows to one million transactions with many distinct customers, which part of the functional version should be re-examined first?
4. Write a function `isLargePayment(payment)` that checks whether a transaction is 100,000 VND or more, then add this rule to both solutions. Do the two summary functions still produce identical results?

**Reference hints:** Question 1: Minh has 220,000 VND, ranking before An and Lan (both at 200,000 VND, An before Lan). Question 2: the callback has a logging side effect even though the filter result may still be right. Question 3: measure the cost of copying the `Map` inside `reduce`. Question 4: adding the same condition to both approaches keeps the results equivalent; with the initial data, P3 (80,000) is excluded.

---

**Key takeaway:** imperative programming describes how a program proceeds step by step and updates state; functional programming emphasizes composing transformations with clear inputs and outputs. Both can produce pure, testable solutions. The core skill is knowing how to place side-effect boundaries, manage state sensibly, and choose the expression style suited to the problem.
